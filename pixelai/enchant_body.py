"""A finished sprite as the marks of an element see it: which part holds the element, and where that part meets the air."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
import math

from pixelai.canvas import Canvas
from pixelai.color import RGBA
from pixelai.effect_marks import Mask
from pixelai.tone_ramp import to_oklch

NEAR = ((1, 0), (-1, 0), (0, 1), (0, -1))
AROUND = ((-1, 0), (-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1))  # clockwise
LARGE = 20  # sprites from this size on have room for the marks of 32 pixels


@dataclass(frozen=True)
class Shore:
    """One pixel of the contour, and the direction from it to the air."""

    x: int
    y: int
    nx: float
    ny: float

    def out(self, far: float) -> tuple[float, float]:
        return self.x + 0.5 + self.nx * far, self.y + 0.5 + self.ny * far


@dataclass(frozen=True)
class Body:
    """``solid`` is the whole sprite with its border. ``matter`` is the part that holds the element."""

    width: int
    height: int
    solid: frozenset
    matter: frozenset

    @cached_property
    def k(self) -> float:
        """The scale of the marks: 1 on a sprite of 32 pixels and a half on one of 16."""
        xs, ys = [x for x, _ in self.solid], [y for _, y in self.solid]
        return 1.0 if max(max(xs) - min(xs), max(ys) - min(ys)) >= LARGE else 0.5

    def holds(self, spot) -> bool:
        return 0 <= spot[0] < self.width and 0 <= spot[1] < self.height

    def sides(self, way: int) -> dict[int, int]:
        """Column -> the last pixel of the sprite between the matter and the air above it (-1) or below it (1).

        A border lets the element out, and so does a thin rim on a large sprite. Behind something thicker, such as the neck of a bottle, it stays in.
        """
        far: dict[int, int] = {}
        for x, y in self.matter:
            far[x] = y if x not in far else min(far[x], y) if way < 0 else max(far[x], y)
        out = {}
        for x, y in sorted(far.items()):
            last = y
            while (x, last + way) in self.solid:
                last += way
            if abs(last - y) <= (4 if self.k == 1 else 1):
                out[x] = last
        return out

    def room(self, x: int, y: int, way: int) -> int:
        """Empty pixels above or below a pixel of the contour."""
        free = 0
        while 0 <= y + way * (free + 1) < self.height and (x, y + way * (free + 1)) not in self.solid:
            free += 1
        return free

    @cached_property
    def heading(self) -> tuple[float, float]:
        """The long direction of the matter, away from the rest of the item: from the hilt to the tip."""
        mx, my = (sum(axis) / len(self.matter) for axis in zip(*self.matter))
        xx, yy, xy = (sum(f(x - mx, y - my) for x, y in self.matter) for f in (lambda a, b: a * a, lambda a, b: b * b, lambda a, b: a * b))
        angle = 0.5 * math.atan2(2 * xy, xx - yy)
        ax, ay = math.cos(angle), math.sin(angle)
        sx, sy = (sum(axis) / len(self.solid) for axis in zip(*self.solid))
        way = (mx - sx) * ax + (my - sy) * ay
        return (ax, ay) if way > 0.2 or abs(way) <= 0.2 and ay <= 0 else (-ax, -ay)

    @property
    def shut(self) -> bool:
        """Whether something thick covers the matter, as the neck of a bottle covers its potion. Nothing gets out of there."""
        return len(self.sides(-1)) < 0.3 * len({x for x, _ in self.matter})

    @cached_property
    def border(self) -> frozenset:
        """The line that an outline drew around the matter, without the rims and handles of another color."""
        return frozenset((x, y) for x, y in contour(self.solid) if (x, y) not in self.matter
                         and any((x + dx, y + dy) in self.matter for dx, dy in AROUND))

    @cached_property
    def shore(self) -> tuple[Shore, ...]:
        """The contour of the sprite along its matter, in order, clockwise. All of it when the matter is locked inside."""
        ring = contour(self.solid)
        reach = math.ceil(4 * self.k)
        disc = [(dx, dy) for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1) if math.hypot(dx, dy) <= 4 * self.k]
        return tuple(self._shore(spot) for spot in _longest([(spot, any((spot[0] + dx, spot[1] + dy) in self.matter for dx, dy in disc)) for spot in ring]) or ring)

    def _shore(self, spot) -> Shore:
        x, y = spot
        air = [(dx, dy) for dx in range(-3, 4) for dy in range(-3, 4) if dx * dx + dy * dy <= 10 and (x + dx, y + dy) not in self.solid]
        nx, ny = sum(dx for dx, _ in air), sum(dy for _, dy in air)
        length = math.hypot(nx, ny)
        return Shore(x, y, nx / length, ny / length) if length else Shore(x, y, 0.0, -1.0)


def _longest(marked: list[tuple[tuple[int, int], bool]]) -> list[tuple[int, int]]:
    """The longest stretch of a closed line whose spots are marked. Gaps of two pixels do not break it."""
    count = len(marked)
    keep = [any(marked[(k + step) % count][1] for step in range(-1, 2)) for k in range(count)]
    if all(keep):
        return [spot for spot, _ in marked]
    first = keep.index(False)
    best: list = []
    run: list = []
    for k in range(first, first + count + 1):
        if keep[k % count]:
            run.append(marked[k % count][0])
        else:
            best, run = max(best, run, key=len), []
    return best


def contour(solid) -> list[tuple[int, int]]:
    """The outer pixels of a shape, one after the other, clockwise."""
    state = (min(solid, key=lambda spot: (spot[1], spot[0])), 0)  # a pixel, and the place in AROUND of the air beside it
    ring, seen = [], {}
    while state not in seen:
        (x, y), air = state
        seen[state] = len(ring)
        ring.append((x, y))
        turn = next((turn for turn in range(air + 1, air + 9) if (x + AROUND[turn % 8][0], y + AROUND[turn % 8][1]) in solid), None)
        if turn is None:  # one pixel alone
            return ring
        (dx, dy), (ax, ay) = AROUND[turn % 8], AROUND[(turn - 1) % 8]
        state = ((x + dx, y + dy), AROUND.index((ax - dx, ay - dy)))
    return ring[seen[state]:]


def body_of(canvas: Canvas, tones: set[RGBA], like: RGBA | None = None) -> Body | None:
    """The sprite and the part of it that holds the element: the part whose color is ``like``, or what has ``tones`` already, or the main matter."""
    from pixelai.fx import surface

    solid = {(k % canvas.width, k // canvas.width) for k, pixel in enumerate(canvas.pixels)
             if pixel[3] and k not in canvas.shadow_pixels and k not in canvas.no_outline}
    if not solid:
        return None
    matter: Mask = set()
    if like is None:
        matter = clusters({(x, y) for x, y in solid if canvas.pixels[y * canvas.width + x] in tones}, max(2, len(solid) // 40))
        if len({canvas.pixels[y * canvas.width + x] for x, y in matter}) < 2:  # wood may share one tone with an element
            matter = set()
    matter = matter or _matter(canvas, surface(canvas, "all" if like else "shiny"), like)
    return Body(canvas.width, canvas.height, frozenset(solid), frozenset(matter)) if matter else None


def _matter(canvas: Canvas, spots, like: RGBA | None) -> Mask:
    """Steel and the gold of its guard are two matters: tones of one hue belong together, and grays with grays.

    The element goes to the matter that looks like a color, or to the largest one. A saturated matter counts for more, because the red
    of a potion says more than its glass.
    """
    counts: dict[RGBA, int] = {}
    for x, y in spots:
        color = canvas.pixels[y * canvas.width + x]
        counts[color] = counts.get(color, 0) + 1
    known = {color: to_oklch(color) for color in counts}
    families: list[tuple[float | None, list[RGBA]]] = []  # hue, or None for a gray, and its colors
    for color in sorted(counts, key=lambda one: (-counts[one], one)):
        own = known[color][2] if known[color][1] >= 0.05 else None
        home = next((colors for other, colors in families if (other is None) == (own is None)
                     and (own is None or abs((own - other + 180) % 360 - 180) < 40)), None)
        if home is None:
            families.append((own, [color]))
        else:
            home.append(color)
    if not families:
        return set()

    def size(colors) -> float:
        return sum(counts[color] * (1 + 4 * known[color][1]) for color in colors)

    def distance(colors) -> float:
        light, chroma, hue = to_oklch(like)
        return min(math.dist((0.3 * light, chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))),
                             (0.3 * one, own * math.cos(math.radians(turn)), own * math.sin(math.radians(turn)))) for one, own, turn in map(known.get, colors))

    best = max((colors for _, colors in families), key=size) if like is None else min((colors for _, colors in families), key=distance)
    return {(x, y) for x, y in spots if canvas.pixels[y * canvas.width + x] in best}


def clusters(mask: Mask, least: int = 2) -> Mask:
    """The groups of connected pixels that are not crumbs."""
    left, kept = set(mask), set()
    while left:
        stack = [left.pop()]
        area = set(stack)
        while stack:
            x, y = stack.pop()
            near = {(x + dx, y + dy) for dx, dy in AROUND} & left
            left -= near
            area |= near
            stack.extend(near)
        if len(area) >= least:
            kept |= area
    return kept
