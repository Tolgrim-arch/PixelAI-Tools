"""Grass and leaves drawn blade by blade.

Every blade is a small whole stamp that takes ONE tone, read from the light at
its center; the gaps between blades sit one tone lower. That single rule gives
the look of hand-made foliage: where the light is strong, blades and gaps share
the top tone and read as a calm lit plane; as it fades, lit blades separate over
a darker gap, then dark blades over deep shade. Tone borders and silhouettes are
therefore always broken by whole blades, never by noise.

This module knows nothing about specs or colors: it turns a mask and a light
field into tone indexes (0 deep shade, 1 shade, 2 middle, 3 light, and an optional 4 for sunlit blades).
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Callable, Iterable

from pixelai.organic import _hash2d as _hash

Point = tuple[int, int]
Light = Callable[[float, float], float]  # tone units: 0 deep shade ... 3 light, above 3.5 a solid lit plane
TOP = 3
_NEAR = ((1, 0), (-1, 0), (0, 1), (0, -1))
_NUDGES = ((0, 0), *_NEAR, (1, 1), (-1, -1), (1, -1), (-1, 1))


@dataclass(frozen=True)
class Blade:
    """Size of one stamp in pixels, and the room it takes in the weave."""

    width: int
    length: int
    gap: float = 1.2
    round: bool = False

    @property
    def pitch(self) -> tuple[float, float]:
        return self.width + self.gap, self.length + self.gap * 0.8


def blade_for(kind: str, size: int, scale: float = 1.0) -> Blade:
    """Stamps grow slower than the sprite: big foliage has more leaves, not giant ones."""
    grow = max(0.8, (size / 32) ** (0.62 if kind == "leaves" else 0.5)) * scale
    if kind == "leaves":
        side = max(3, round(3.7 * grow))
        return Blade(side, side, 0.8, round=True)
    return Blade(max(1, round(2 * grow)), max(3, round(3.2 * grow)), 1.1)


def stamp(blade: Blade, lean: int, longer: int = 0) -> list[Point]:
    """Pixels of one blade around its center. ``lean`` -1 falls to the left, 1 to the right."""
    w, n = blade.width, max(2, blade.length + longer)
    cells = []
    for k in range(n):
        if blade.round:
            t = (k + 0.5) / n * 2 - 1
            # Round shoulders and a tighter tip, so big leaves do not turn into balls.
            span = max(1, w - math.ceil(max(0.0, abs(t) - (0.5 if t < 0 or w < 5 else 0.25)) * w * (0.95 if t > 0 else 0.7)))
            start = math.floor(-lean * t * w * 0.14 - span / 2 + 0.5 + (0.01 if lean >= 0 else -0.01))
        else:
            # A broad top that falls to one side and ends in a point.
            span = max(1, math.ceil(w * min(1.0, 1.7 * (n - k) / n))) if n > 3 else w
            fall = lean * ((k * w) // 4 if n > 3 else k // 2)
            start = fall - w // 2 + (w - span if lean > 0 else 0)
        cells += [(start + i, k - n // 2) for i in range(span)]
    return cells


def _anchors(box, blade: Blade, seed: int, wrap: tuple[bool, bool]) -> Iterable[tuple[float, float, int]]:
    """Staggered columns with a little disorder; with ``wrap`` the weave closes on itself."""
    left, top, right, bottom = box
    w, h = right - left, bottom - top
    px, py = blade.pitch
    columns, rows = math.ceil(w / px) + 1, math.ceil(h / py) + 2
    if wrap[0]:
        columns = max(2, 2 * round(w / px / 2))
        px = w / columns
    else:
        left -= px / 2
    if wrap[1]:
        rows = max(1, round(h / py))
        py = h / rows
    else:
        top -= py
    for col in range(columns):
        slide = 0.5 * (col % 2) + 0.36 * (_hash(col, 11, seed) - 0.5)
        for row in range(rows):
            code = col * 977 + row
            x = left + (col + 0.5 + 0.44 * (_hash(col, row, seed + 1) - 0.5)) * px
            y = top + (row + 0.5 + slide + 0.5 * (_hash(col, row, seed + 2) - 0.5)) * py
            yield x, y, code


def _pack(anchors, shape, taken: set[Point], fold, inside) -> list[tuple[Point, int, set[Point]]]:
    """Set stamps down one by one, nudging each a pixel to keep a gap around it.

    Blades that touch merge into stains, so a stamp that cannot find room is dropped.
    """
    placed = []
    for x, y, code in anchors:
        home = (math.floor(x), math.floor(y))
        cells = shape(x, y, code)
        best = None
        for dx, dy in _NUDGES:
            cell = fold(home[0] + dx, home[1] + dy)
            if cell not in inside:
                continue
            spot = {fold(home[0] + dx + a, home[1] + dy + b) for a, b in cells}
            if spot & taken:
                continue
            # Side contact fuses two blades; corner contact only strings them into diagonal lines.
            touch = sum(3 if i == 0 or j == 0 else 1 for a, b in spot for i, j in _NUDGES[1:] if fold(a + i, b + j) in taken)
            if best is None or touch < best[0]:
                best = (touch, cell, spot)
                if not touch:
                    break
        if best and best[0] <= 3:
            taken |= best[2]
            placed.append((best[1], code, best[2]))
    return placed


def _holes(inside: set[Point], taken: set[Point]):
    """Places the lattice left bare, so the weave stays even."""
    return [(x + 0.5, y + 0.5, 100003 + x * 613 + y) for x, y in sorted(inside - taken, key=lambda p: (p[1], p[0]))]


def weave(
    mask: set[Point], light: Light, blade: Blade, *, seed: int = 0, flow: Callable[[float, float], float] | None = None,
    depth: float = 1.0, fray: float = 0.0, wrap: tuple[int, int] = (0, 0), sway: float | None = None,
    stretch: Callable[[float, float], int] | None = None, core: set[Point] | None = None,
) -> dict[Point, int]:
    """Cover ``mask`` with blades and return a tone per pixel.

    flow: lean of the blades at a point, -1..1 (default: mostly one way, as combed grass).
    stretch: extra length of the blades at a point.
    fray: 0..1, how many border blades may grow past the mask.
    wrap: period of a seamless tile along x and y; 0 leaves that side open.
    core: when given, gaps outside it stay empty, so the border is made of blades only.
    sway: position in a wind loop, 0..1.
    """
    if not mask:
        return {}
    xs, ys = [x for x, _ in mask], [y for _, y in mask]
    box = (min(xs), min(ys), max(xs) + 1, max(ys) + 1)

    def fold(x, y):
        return (x % wrap[0] if wrap[0] else x, y % wrap[1] if wrap[1] else y)

    def shape(x, y, code):
        turn, dice = flow(x, y) if flow else -0.75, _hash(code, 7, seed)
        lean = 0 if dice < 0.16 else (1 if turn > 0 else -1) * (1 if _hash(code, 8, seed) < 0.5 + abs(turn) / 2 else -1)
        extra = (stretch(x, y) if stretch else 0) + (dice > 0.7)
        return stamp(blade, lean, extra)

    taken: set[Point] = set()
    blades = _pack(_anchors(box, blade, seed, (bool(wrap[0]), bool(wrap[1]))), shape, taken, fold, mask)
    blades += _pack(_holes(mask, taken), shape, taken, fold, mask)
    out: dict[Point, int] = {}
    marks: set[Point] = set()
    for (x, y), code, cells in blades:
        tone = _step(light(x + 0.5, y + 0.5) + 0.5 * (_hash(code, 9, seed) - 0.5))
        push = round(math.sin(math.tau * (sway + 0.07 * x + 0.04 * y))) if sway is not None else 0
        top = min(b for _, b in cells)
        free = _hash(code, 10, seed) < fray
        for a, b in cells:
            # Wind moves the tips; the root stays put, so the weave does not swim.
            key = (a + push, b) if push and b - top >= blade.length // 2 else (a, b)
            key = fold(*key)
            if key in mask or free:
                out[key] = tone
    for (_, code, cells) in blades:
        # A few blades cast shade even in full light; without them a big lit plane looks like plastic.
        if _hash(code, 14, seed) < 0.24:
            a, b = max(cells, key=lambda p: (p[1], p[0]))
            marks.add(fold(a + 1, b))
            marks.add(fold(a + 1, b - 1))
    body = set(out)
    for x, y in (mask if core is None else mask & core) - body:
        # Blades throw a shadow away from the light, and uneven gaps keep tone borders from ruling a line.
        shaded = fold(x - 1, y - 1) in body
        slip = blade.length * 1.6 * (_hash(x // max(1, blade.width - 1), 13, seed) - 0.5)
        level = light(x + 0.5, y + 0.5 + slip) if (x, math.floor(y + 0.5 + slip)) in mask else light(x + 0.5, y + 0.5)
        tone = _step(level - depth * (1.7 if shaded else 1.0))
        out[x, y] = min(tone, TOP - 1) if (x, y) in marks else tone
    return out


def _step(level: float) -> int:
    return max(0, min(TOP, math.floor(level + 0.5)))


def light_by_share(values: dict[Point, float], stops=((0, 0.3), (0.2, 1.1), (0.4, 1.8), (0.55, 2.5), (0.78, 3.6), (1, 5))) -> Light:
    """Light field from any brightness order, giving each tone a fixed share of the area."""
    order = sorted(values, key=lambda key: (values[key], key))
    level = {}
    for index, key in enumerate(order):
        q = index / max(1, len(order) - 1)
        (a, low), (b, high) = next((p, n) for p, n in zip(stops, stops[1:]) if q <= n[0])
        level[key] = low + (high - low) * (q - a) / (b - a)

    def at(x, y):
        key = (math.floor(x), math.floor(y))
        if key not in level:
            near = [level[key[0] + dx, key[1] + dy] for dx, dy in _NEAR if (key[0] + dx, key[1] + dy) in level]
            return sum(near) / len(near) if near else 0.0
        return level[key]
    return at


def masses(mask: set[Point], seed: int = 0):
    """Light of the rounded masses a big crown is made of; a small one is a single mass and gets none."""
    xs, ys = [x for x, _ in mask], [y for _, y in mask]
    left, top, w, h = min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
    if min(w, h) < 28:
        return None
    pitch = max(16.0, 0.46 * min(w, h))
    puffs = []
    for row in range(math.ceil(h / (0.72 * pitch)) + 1):
        for col in range(math.ceil(w / pitch) + 1):
            cx = left + (col + 0.5 * (row % 2) + 0.3 * (_hash(col, row, seed + 61) - 0.5)) * pitch
            cy = top + (row + 0.45 + 0.3 * (_hash(col, row, seed + 62) - 0.5)) * 0.72 * pitch
            if (math.floor(cx), math.floor(cy)) in mask:
                puffs.append((cx, cy, 0.68 * pitch, 0.62 * pitch))
    return puff_mass(puffs)[1]


def puff_mass(puffs, floor: float | None = None):
    """Union of ellipses (cx, cy, rx, ry), back to front, and the light each one adds: lit above, shaded below."""
    owner: dict[Point, tuple] = {}
    for puff in puffs:
        cx, cy, rx, ry = puff
        for y in range(math.floor(cy - ry), math.ceil(cy + ry) + 1):
            for x in range(math.floor(cx - rx), math.ceil(cx + rx) + 1):
                if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 < 1 and (floor is None or y < floor):
                    owner[x, y] = puff

    def local(x, y):
        puff = owner.get((math.floor(x), math.floor(y)))
        return 0.0 if puff is None else -0.75 * (x - puff[0]) / puff[2] - 1.25 * (y - puff[1]) / puff[3]
    return set(owner), local


def _cluster(blade: Blade, code: int, seed: int, lobes: int) -> list[Point]:
    """Leaves fused side by side: a flat crown and a scalloped hem."""
    unit, cells = blade.width, set()
    for k in range(lobes):
        off = k - (lobes - 1) / 2
        middle = lobes > 2 and off == 0
        drop = round(0.12 * unit) if middle else round(0.4 * (_hash(code, 24 + k, seed) - 0.5) * unit)
        lean = 0 if middle else 1 if off > 0 else -1
        # The middle leaf is the longest: the crown swells and its tip hangs lowest.
        cells |= {(math.floor(off * unit * 0.95 + 0.5) + dx, drop + dy)
                  for dx, dy in stamp(blade, lean, round(0.5 * unit) if middle else 0)}
    dents = {(x + dx, y + dy) for x, y in cells for dx, dy in _NEAR} - cells
    return sorted(cells | {(x, y) for x, y in dents if (x, y + 1) in cells and (x, y - 1) in cells})


def clumps(mask: set[Point], light: Light, blade: Blade, *, seed: int = 0, sway: float | None = None,
           fray: float = 0.85, depth: float = 1.4, glow: bool = False) -> dict[Point, int]:
    """Bush or tree crown: big clusters that hang forward and catch the light, loose leaves around them.

    glow: leaves in the strongest light take tone 4. Big crowns need it; small ones have no room.
    """
    if not mask:
        return {}
    xs, ys = [x for x, _ in mask], [y for _, y in mask]
    left, top, w, h = min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
    unit = blade.width
    rows = max(1, round(h / (blade.length * 2.6)))
    anchors = []
    for row in range(rows):
        y = top + h * (0.33 + 0.34 * row / max(1, rows - 1))
        half = w * 0.25
        count = max(1, round(2 * half / (unit * 3.4)) + 1 - row % 2)
        for col in range(count):
            code = row * 31 + col
            # A lone cluster centered under a pair reads as a face, so it always hangs to one side.
            alone = 0.85 * half * (1 if _hash(row, 27, seed) < 0.5 else -1) if rows > 1 else 0
            x = left + w / 2 + (alone if count == 1 else half * (2 * col / (count - 1) - 1))
            anchors.append((x + unit * 0.6 * (_hash(code, 21, seed) - 0.5), y + unit * 0.6 * (_hash(code, 22, seed) - 0.5), code))

    def same(x, y):
        return x, y

    taken: set[Point] = set()
    big = _pack(anchors, lambda x, y, code: _cluster(blade, code, seed, 3 if _hash(code, 23, seed) < 0.5 else 2), taken, same, mask)

    def leaf(x, y, code):
        return stamp(blade, int(_hash(code, 7, seed) * 3) - 1, int(3 * _hash(code, 6, seed)) - 1 if unit > 4 else 0)

    box = (left, top, left + w, top + h)
    loose = _pack(_anchors(box, blade, seed + 5, (False, False)), leaf, taken, same, mask)
    loose += _pack(_holes(mask, taken), leaf, taken, same, mask)
    out = {(x, y): _step(light(x + 0.5, y + 0.5) - depth) for x, y in mask}
    for group, lift, spread in ((loose, 0.0, 0.8), (big, 1.1, 0.0)):
        for (x, y), code, cells in group:
            tone = _step(light(x + 0.5, y + 0.5) + lift + spread * (_hash(code, 9, seed) - 0.5))
            if glow and tone == TOP and light(x + 0.5, y + 0.5) + 0.8 * (_hash(code, 16, seed) - 0.5) > (3.2 if lift else 4.1):
                tone = TOP + 1
            push = round(0.8 * math.sin(math.tau * (sway + 0.05 * x + 0.03 * y))) if sway is not None else 0
            free = _hash(code, 10, seed) < fray
            for a, b in cells:
                if (a + push, b) in mask or free:
                    out[a + push, b] = tone
    return out
