"""The shapes of a pixel effect: flat clusters that are born, move fast, cool down and break up.

Animators draw an effect one particle at a time: each has its own birth, its own
travel and its own way to disappear. So a mark here is one of those particles, or
a small group of them, and never a filter over the whole picture.

Coordinates use a 32 grid on every canvas size. Heat is a step of a color ramp:
1 is its darkest tone and the last step is white hot.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from random import Random

from pixelai.lineart import line_points
from pixelai.shaded_parts import Mask, _fill

GRID = 32.0
_NEAR = ((1, 0), (-1, 0), (0, 1), (0, -1))
_LIGHT = (-0.62, -0.78)  # upper left, as in every other drawing of the tool


@dataclass(frozen=True)
class Moment:
    """Where a mark is in its life: ``t`` goes from 0 at its birth to 1 on its last frame."""

    age: int
    life: int
    t: float
    frame: int
    frames: int


class Stage:
    """One frame, painted in ramp steps. ``cut`` counts what fell outside, to warn about clipped effects."""

    def __init__(self, size: int, ramps: dict[str, list], at=(16.0, 16.0)) -> None:
        self.size, self.k, self.ramps = size, size / GRID, ramps
        self.pixels: dict[tuple[int, int], tuple[str, int]] = {}
        self.cut = 0
        self.shift = ((at[0] - 16.0) * self.k, (at[1] - 16.0) * self.k)

    def place(self, x: float, y: float) -> tuple[float, float]:
        return x * self.k + self.shift[0], y * self.k + self.shift[1]

    def paint(self, mask: Mask, ramp: str, heat: float) -> None:
        step = max(1, min(len(self.ramps[ramp]), math.floor(heat + 0.5)))
        for x, y in mask:
            if 0 <= x < self.size and 0 <= y < self.size:
                self.pixels[x, y] = (ramp, step)
            else:
                self.cut += 1


def along(value, t: float) -> float:
    """One number, or a list read along the life of the mark: [2, 6, 5] grows and settles."""
    if not isinstance(value, (list, tuple)):
        return float(value)
    if len(value) == 1:
        return float(value[0])
    spot = max(0.0, min(1.0, t)) * (len(value) - 1)
    k = min(int(spot), len(value) - 2)
    return value[k] + (value[k + 1] - value[k]) * (spot - k)


def fast_then_slow(t: float, power: float = 2.4) -> float:
    """Blasts leave at full speed and stop in the air."""
    return 1 - (1 - max(0.0, min(1.0, t))) ** power


def disc(cx: float, cy: float, d: float) -> Mask:
    """A round disc ``d`` pixels wide. The center snaps to the grid, so no side gets a one-pixel nub."""
    d = max(1, int(d + 0.5))
    if d == 3:  # a full square looks like a block, and a plus like a star
        left, top = math.floor(cx - 1), math.floor(cy - 1)
        return {(left + i, top + j) for i in range(3) for j in range(3)} - {(left + 2, top + 2), (left, top)}
    left, top, half = math.floor(cx - d / 2 + 0.5), math.floor(cy - d / 2 + 0.5), d / 2
    return {(left + i, top + j) for i in range(d) for j in range(d)
            if (i + 0.5 - half) ** 2 + (j + 0.5 - half) ** 2 <= half * half + 0.01}


def oval(cx: float, cy: float, rx: float, ry: float, size: int) -> Mask:
    if min(rx, ry) <= 0:
        return set()
    if abs(rx - ry) < 0.01:
        return disc(cx, cy, 2 * rx)
    w, h = max(1, int(2 * rx + 0.5)), max(1, int(2 * ry + 0.5))
    left, top = math.floor(cx - w / 2 + 0.5), math.floor(cy - h / 2 + 0.5)
    return {(left + i, top + j) for i in range(w) for j in range(h)
            if ((i + 0.5 - w / 2) / (w / 2)) ** 2 + ((j + 0.5 - h / 2) / (h / 2)) ** 2 <= 1.01}


def ribbon(points: list[tuple[float, float, float]]) -> Mask:
    """A stroke whose half width changes along the way. Thin stretches are clean one-pixel lines."""
    mask: Mask = set()
    for (ax, ay, ar), (bx, by, br) in zip(points, points[1:] or points):
        if max(ar, br) < 0.72:
            mask |= set(line_points(math.floor(ax), math.floor(ay), math.floor(bx), math.floor(by)))
            continue
        steps = max(1, math.ceil(2 * math.hypot(bx - ax, by - ay)))
        for step in range(steps + 1):
            f = step / steps
            x, y, r = ax + (bx - ax) * f, ay + (by - ay) * f, max(0.72, ar + (br - ar) * f)
            inside = {(i, j) for i in range(math.floor(x - r), math.ceil(x + r)) for j in range(math.floor(y - r), math.ceil(y + r))
                      if (i + 0.5 - x) ** 2 + (j + 0.5 - y) ** 2 <= r * r}
            mask |= inside or {(math.floor(x), math.floor(y))}
    return mask


def tidy(mask: Mask) -> Mask:
    """Close the one-pixel bites of a contour and drop crumbs, which on a moving shape read as noise."""
    around = {(x + dx, y + dy) for x, y in mask for dx, dy in _NEAR} - mask
    mask = mask | {(x, y) for x, y in around if sum((x + dx, y + dy) in mask for dx, dy in _NEAR) >= 3}
    return {(x, y) for x, y in mask if any((x + dx, y + dy) in mask for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)}


def _join_rows(mask: Mask, upright: bool, keep) -> Mask:
    """Fill the narrow slits between two tongues of one flame."""
    lines: dict[int, list[int]] = {}
    for x, y in mask:
        lines.setdefault(y if upright else x, []).append(x if upright else y)
    out = set(mask)
    for line, spots in lines.items():
        spots.sort()
        for a, b in zip(spots, spots[1:]):
            if 1 < b - a <= 4:
                out |= {spot for k in range(a + 1, b) if keep(*(spot := (k, line) if upright else (line, k)))}
    return out


def _heading(degrees: float) -> tuple[float, float]:
    """Degrees run clockwise on screen: 0 right, 90 down, 180 left, 270 up."""
    return math.cos(math.radians(degrees)), math.sin(math.radians(degrees))


def _travel(m, t):
    dx, dy = m.get("go", (0, 0))
    f = fast_then_slow(t, float(m.get("pace", 2.4)))
    x, y = m["at"][0] + dx * f, m["at"][1] + dy * f
    if "orbit" in m:
        rx, ry, turns, start = (*m["orbit"], 0)[:4]
        hx, hy = _heading(start + 360 * turns * t)
        x, y = x + rx * hx, y + ry * hy
    return x, y


# ---------------------------------------------------------------- one drawing function per mark


def draw_disc(stage: Stage, m: dict, now: Moment) -> None:
    x, y = stage.place(*_travel(m, now.t))
    r = along(m.get("r", 6), now.t) * stage.k
    ramp, heat = m["ramp"], along(m["heat"], now.t)
    squash = float(m.get("squash", 1))
    stage.paint(oval(x, y, r, r * squash, stage.size), ramp, heat)
    if m.get("core") and r > 2:  # a hotter middle, for bullets and orbs
        lx, ly = m.get("lean", (0, 0))
        stage.paint(oval(x + lx * r * 0.2, y + ly * r * 0.2, r * 0.72, r * 0.72 * squash, stage.size), ramp, heat + 1)
        stage.paint(oval(x + lx * r * 0.36, y + ly * r * 0.36, r * 0.42, r * 0.42 * squash, stage.size), ramp, heat + 2)


def draw_star(stage: Stage, m: dict, now: Moment) -> None:
    rng = Random(int(m.get("seed", 1)))
    count, inner, uneven = int(m.get("points", 7)), float(m.get("inner", 0.42)), float(m.get("uneven", 0.35))
    turn, r = float(m.get("turn", 0)), along(m.get("r", 12), now.t) * stage.k
    squash = float(m.get("squash", 1))
    x, y = stage.place(*_travel(m, now.t))
    corners = []
    for i in range(count):
        length = 1 - uneven * rng.random() if i else 1.0
        off = (rng.random() - 0.5) * 0.35 * uneven * 360 / count
        corners += [(turn + 360 * i / count + off, length), (turn + 360 * (i + 0.5) / count, inner)]
    heat, ramp = along(m["heat"], now.t), m["ramp"]
    empty = along(m.get("hole", 0), now.t) * r  # it opens from the middle, and only the points are left
    hole = oval(x, y, empty, empty * squash, stage.size) if empty >= 1 else set()
    for scale, blunt, hotter in ((1.0, 0.0, -1), (0.8, 0.25, 0), (0.6, 0.6, 1)):  # the hot middle has softer points
        points = []
        for angle, far in corners:
            far = (far + (inner * 1.25 - far) * blunt) * r * scale
            points.append((x + _heading(angle)[0] * far, y + _heading(angle)[1] * far * squash))
        stage.paint(_fill(points, stage.size) - hole, ramp, heat + hotter)


_PUFF_SIZES = (1.0, 0.74, 0.92, 0.66, 0.84)


def draw_cloud(stage: Stage, m: dict, now: Moment) -> None:
    """Bubbles of fire or smoke. Each one swells, then is eaten from one side until a crescent is left."""
    rng = Random(int(m.get("seed", 1)))
    count, stagger = int(m.get("count", 1)), float(m.get("stagger", 0))
    turn, wide = float(m.get("turn", 0)), float(m.get("fan", 360))
    hollow, eat = float(m.get("hollow", 0.45)), m.get("eat", "center")
    squash, lit = float(m.get("squash", 1)), m.get("lit", "core")
    own = max(1.0, now.life - stagger * (count - 1))
    puffs = []
    for i in range(count):
        spin = turn + (wide * i / count if wide >= 360 else wide * ((i + 0.5) / count - 0.5))
        spin += (rng.random() - 0.5) * 0.4 * min(wide, 360) / count
        reach = 0.8 + 0.4 * rng.random()
        size = _PUFF_SIZES[i % len(_PUFF_SIZES)] if count > 1 else 1.0
        q = (now.age - stagger * i) / own if now.life > 1 else 0.0
        if not -1e-6 <= q < 1 - 1e-6:
            continue
        hx, hy = _heading(spin)
        x, y = _travel(m, q)
        reach *= along(m.get("spread", 0), fast_then_slow(q))
        x, y = stage.place(x + hx * reach, y + hy * reach * squash - float(m.get("rise", 0)) * q)
        r = along(m.get("r", 5), q) * size * stage.k
        gone = (q - hollow) / (1 - hollow) if hollow < 1 else 0.0
        hole: Mask = set()
        if gone > 0:
            ex, ey = {"center": (-hx, -hy), "below": (0.6, 0.8), "above": (0.3, -0.95)}.get(eat) or _heading(float(eat))
            hole = disc(x + ex * r * (1.15 - 0.95 * gone), y + ey * r * (1.15 - 0.95 * gone), 2 * r * (0.35 + 0.78 * gone))
            if gone > 0.8:  # a hair-thin arc looks like a wire: it breaks into short pieces instead
                hole |= {(px, py) for px, py in disc(x, y, 2 * r) - hole
                         if int(math.degrees(math.atan2(py + 0.5 - y, px + 0.5 - x)) % 360 / 50 + i) % 2}
        puffs.append((x, y, r, hole, q))
    heat, ramp = m["heat"], m["ramp"]
    layers = ((1.0, 0.0, -1), (0.8, 0.12, 0), (0.5, 0.36, 1)) if lit == "top" else ((1.0, 0.0, -1), (0.76, 0.0, 0), (0.46, 0.0, 1))

    def tone(puff, layer):
        x, y, r, hole, q = puff
        scale, shift, hotter = layer
        if scale < 1 and 2 * r < 3:
            return
        stage.paint(disc(x + _LIGHT[0] * r * shift, y + _LIGHT[1] * r * shift, 2 * r * scale) - hole, ramp, along(heat, q) + hotter)

    if m.get("merge", lit == "core"):  # flames melt into each other; smoke keeps its lumps
        for layer in layers:
            for puff in puffs:
                tone(puff, layer)
    else:
        for puff in puffs:
            for layer in layers:
                tone(puff, layer)


def draw_ring(stage: Stage, m: dict, now: Moment) -> None:
    x, y = stage.place(*_travel(m, now.t))
    r, width = along(m.get("r", [4, 13]), fast_then_slow(now.t)) * stage.k, max(1.0, along(m.get("width", [3, 1]), now.t) * stage.k)
    squash = float(m.get("squash", 1))
    band = oval(x, y, r, r * squash, stage.size) - oval(x, y, r - width, r * squash - max(1.0, width * squash), stage.size)
    gaps, broken = int(m.get("gaps", 0)), max(0.0, (now.t - 0.5) * 1.5)
    if gaps and broken:
        turn = float(m.get("turn", 20 if squash > 0.7 else -25))  # on the ground the corners go last: a flat dash reads as a line

        def keep(px, py):
            angle = math.degrees(math.atan2((py + 0.5 - y) / squash, px + 0.5 - x)) - turn
            return (angle % (360 / gaps)) / (360 / gaps) > broken

        band = {(px, py) for px, py in band if keep(px, py)}
    heat = along(m["heat"], now.t)
    stage.paint(band, m["ramp"], heat)
    if width >= 2.5:
        inside = oval(x, y, r - 1, (r - 1) * squash, stage.size) - oval(x, y, r - width + 1, (r - width + 1) * squash, stage.size)
        stage.paint(inside & band, m["ramp"], heat + 1)


def draw_sparks(stage: Stage, m: dict, now: Moment) -> None:
    """Chips and drops that fly away and leave a short trail; gravity bends them."""
    rng = Random(int(m.get("seed", 1)))
    count, fan, turn = int(m.get("count", 6)), float(m.get("fan", 360)), float(m.get("turn", 0))
    reach, start, length = float(m.get("reach", 12)), float(m.get("start", 2)), float(m.get("length", 4))
    gravity, squash = float(m.get("gravity", 0)), float(m.get("squash", 1))
    t, heat = now.t if now.life > 1 else 0.35, along(m["heat"], now.t)
    thick = along(m.get("r", 0.5), now.t) * stage.k
    ax, ay = _travel(m, now.t)
    for i in range(count):
        spin = turn + (fan * i / count if fan >= 360 else fan * ((i + 0.5) / count - 0.5)) + (rng.random() - 0.5) * 0.6 * min(fan, 360) / count
        speed = 0.65 + 0.45 * rng.random()
        hx, hy = _heading(spin)

        def spot(q):
            far = start + reach * speed * fast_then_slow(q, 1.8)
            return stage.place(ax + hx * far, ay + hy * far * squash + gravity * q * q)

        head = spot(t)
        far = math.dist(head, spot(max(0.0, t - 0.3))) or 1e-6
        tail_length = min(length * stage.k * (1 - 0.8 * now.t), max(far, length * stage.k * 0.5 if now.age == 0 else far))
        back = spot(max(0.0, t - 0.3))
        way = ((back[0] - head[0]) / far, (back[1] - head[1]) / far) if far > 0.01 else (-hx, -hy)
        if tail_length < 1.2:
            tail_length = 0.0
        tail = (head[0] + way[0] * tail_length, head[1] + way[1] * tail_length)
        stage.paint(ribbon([(*head, thick), (*tail, thick * 0.4)]), m["ramp"], heat)
        if tail_length >= 2:
            stage.paint(ribbon([(*head, thick * 0.8), (head[0] + way[0] * tail_length * 0.4, head[1] + way[1] * tail_length * 0.4, thick * 0.5)]),
                        m["ramp"], heat + 1)


def draw_arc(stage: Stage, m: dict, now: Moment) -> None:
    """A crescent: the smear of a blade, or one arm of a whirl. It is hottest on the outer edge and thin at both ends."""
    x, y = stage.place(*_travel(m, now.t))
    r, width = along(m.get("r", 13), now.t) * stage.k, along(m.get("width", 6), now.t) * stage.k
    first, last = along(m.get("from", 200), now.t), along(m.get("to", 340), now.t)
    head, squash = min(0.95, max(0.05, float(m.get("head", 0.65)))), float(m.get("squash", 1))
    tilt = math.radians(float(m.get("tilt", 0)))
    sweep, heat = last - first, along(m["heat"], now.t)
    if not sweep or r <= 0:
        return
    bands: dict[int, Mask] = {1: set(), 0: set(), -1: set()}
    reach = math.ceil(r + 1)
    for j in range(math.floor(y - reach), math.ceil(y + reach)):
        for i in range(math.floor(x - reach), math.ceil(x + reach)):
            dx, dy = i + 0.5 - x, j + 0.5 - y
            dx, dy = dx * math.cos(tilt) + dy * math.sin(tilt), (-dx * math.sin(tilt) + dy * math.cos(tilt)) / squash
            far = math.hypot(dx, dy)
            if far > r + 0.02:
                continue
            u = ((math.degrees(math.atan2(dy, dx)) - first) * math.copysign(1, sweep) % 360) / abs(sweep)
            if u > 1:
                continue
            thick = max(0.95, width * ((u / head) ** 0.8 if u < head else ((1 - u) / (1 - head)) ** 0.65))
            depth = (r - far) / thick
            if depth <= 1:
                bands[1 if depth < 0.36 and thick > 1.6 else 0 if depth < 0.72 else -1].add((i, j))
    for hotter, mask in bands.items():
        stage.paint(mask, m["ramp"], heat + hotter)


def draw_bolt(stage: Stage, m: dict, now: Moment) -> None:
    """Lightning: straight pieces with sharp turns, another shape on every frame."""
    rng = Random(int(m.get("seed", 1)) * 101 + (0 if m.get("hold") else now.age))
    a, b = m["at"], m["to"]
    bends, sway = int(m.get("bends", 4)), float(m.get("sway", 4))
    length = math.dist(a, b) or 1.0
    nx, ny = -(b[1] - a[1]) / length, (b[0] - a[0]) / length
    side = 1 if rng.random() < 0.5 else -1
    points = [tuple(a)]
    for k in range(1, bends + 1):
        f = (k + (rng.random() - 0.5) * 0.5) / (bends + 1)
        off = side * sway * (0.45 + 0.75 * rng.random())
        side = -side
        points.append((a[0] + (b[0] - a[0]) * f + nx * off, a[1] + (b[1] - a[1]) * f + ny * off))
    points.append(tuple(b))
    width, heat = along(m.get("width", 3), now.t) * stage.k, along(m["heat"], now.t)
    lines = [(points, width)]
    for branch in range(int(m.get("branches", 0))):
        root = points[1 + branch % max(1, len(points) - 2)]
        way = 1 if branch % 2 else -1
        far = length * (0.2 + 0.14 * rng.random())
        dx, dy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        mid = (root[0] + dx * far * 0.4 + nx * way * far * 0.7, root[1] + dy * far * 0.4 + ny * way * far * 0.7)
        lines.append(([root, mid, (mid[0] + dx * far * 0.7, mid[1] + dy * far * 0.7)], width * 0.5))
    broken = float(m.get("broken", 0)) * now.t
    for path, thick in lines:
        placed = [stage.place(*p) for p in path]
        for share, hotter in ((1.0, -1), (0.5, 1)) if thick >= 3 else ((1.0, 0),):
            r = thick * share / 2
            mask = ribbon([(*p, max(0.1, r * (1 - 0.4 * k / len(placed)))) for k, p in enumerate(placed)])
            if broken:  # it dies in pieces, not in dots
                mask = {(px, py) for px, py in mask if (py // 3 * 7 % 11) / 11 >= broken}
            stage.paint(mask, m["ramp"], heat + hotter)


def draw_glint(stage: Stage, m: dict, now: Moment) -> None:
    """A star of light with four points: a dot, a cross, a long cross and a dot again."""
    x, y = stage.place(*_travel(m, now.t))
    x, y = math.floor(x), math.floor(y)
    arm, heat, ramp = int(along(m.get("r", [0, 3, 1]), now.t) * stage.k + 0.5), along(m["heat"], now.t), m["ramp"]
    for d in range(arm, 0, -1):
        stage.paint({(x + dx * d, y + dy * d) for dx, dy in _NEAR}, ramp, heat if d <= arm * 0.5 else heat - 1)
    if arm >= 3:
        stage.paint({(x + dx, y + dy) for dx in (-1, 1) for dy in (-1, 1)}, ramp, heat - 1)
    stage.paint({(x, y)}, ramp, heat + 1)


def draw_spikes(stage: Stage, m: dict, now: Moment) -> None:
    """Pointed pieces that shoot out of one place: ice, rock, thorns. One side lit, one side dark."""
    rng = Random(int(m.get("seed", 1)))
    count, fan, turn = int(m.get("count", 5)), float(m.get("fan", 110)), float(m.get("turn", 270))
    base, width = float(m.get("base", 12)), float(m.get("width", 5)) * stage.k
    grow = along(m.get("grow", [0.5, 1.08, 1]), now.t)
    heat, ramp = along(m["heat"], now.t), m["ramp"]
    cx, cy = _travel(m, now.t)
    order = sorted(range(count), key=lambda i: -abs(i - (count - 1) / 2))  # the tall ones stand in front
    lengths = [0.78 + 0.3 * rng.random() for _ in range(count)]
    for i in order:
        side = (i - (count - 1) / 2) / max(1, (count - 1) / 2) if count > 1 else 0.0
        length = float(m.get("length", 16)) * lengths[i] * (1 - 0.42 * abs(side)) * grow * stage.k
        hx, hy = _heading(turn + side * fan / 2)
        bx, by = stage.place(cx - hy * 0 + side * base / 2 * abs(_heading(turn)[1]), cy + side * base / 2 * abs(_heading(turn)[0]))
        half = width / 2 * (1 - 0.25 * abs(side))
        nx, ny = -hy, hx
        tip = (bx + hx * length, by + hy * length)
        belly = (bx + hx * length * 0.32, by + hy * length * 0.32)
        left, right = (belly[0] + nx * half, belly[1] + ny * half), (belly[0] - nx * half, belly[1] - ny * half)
        foot_l, foot_r = (bx + nx * half * 0.7, by + ny * half * 0.7), (bx - nx * half * 0.7, by - ny * half * 0.7)
        whole = _fill([foot_l, left, tip, right, foot_r], stage.size)
        lit_left = (nx * _LIGHT[0] + ny * _LIGHT[1]) > 0
        if m.get("lit", "top") == "core":  # a burst of light instead of a solid: hot inside, cooler at the edges
            stage.paint(whole, ramp, heat - 1)
            for scale, hotter in ((0.72, 0), (0.4, 1)):
                inner = [(bx + (px - bx) * scale, by + (py - by) * scale) for px, py in (foot_l, left, tip, right, foot_r)]
                stage.paint(_fill(inner, stage.size) if half * scale > 0.5 else set(), ramp, heat + hotter)
            continue
        ridge = (bx, by)
        near = _fill([foot_l, left, tip, ridge] if lit_left else [foot_r, right, tip, ridge], stage.size)
        stage.paint(whole, ramp, heat - 1)
        stage.paint(near & whole, ramp, heat + 1)
        edge = {(px, py) for px, py in whole - near if (px + (-1 if lit_left else 1), py) not in whole}
        stage.paint((whole - near) - edge if length > 8 else set(), ramp, heat)


def draw_beam(stage: Stage, m: dict, now: Moment) -> None:
    """A column of light: wide on impact, a thread at the end."""
    x, y = stage.place(*_travel(m, now.t))
    width, length = along(m.get("width", [4, 10, 2]), now.t) * stage.k, along(m.get("length", 28), now.t) * stage.k
    hx, hy = _heading(float(m.get("turn", 270)))
    heat, ramp = along(m["heat"], now.t), m["ramp"]
    end = (x + hx * length, y + hy * length)
    for share, hotter in ((1.0, -1), (0.64, 0), (0.3, 1)):
        half = width * share / 2
        if share < 1 and half < 0.5:
            continue
        nx, ny = -hy * half, hx * half
        far = float(m.get("taper", 1))
        stage.paint(_fill([(x + nx, y + ny), (end[0] + nx * far, end[1] + ny * far), (end[0] - nx * far, end[1] - ny * far), (x - nx, y - ny)], stage.size),
                    ramp, heat + hotter)


def draw_flame(stage: Stage, m: dict, now: Moment) -> None:
    """Fire is flow: tongues are born wide at the base, wave as they rise, let go and end in a point."""
    rng = Random(int(m.get("seed", 1)))
    count, beat = int(m.get("tongues", 3)), int(m.get("beat", now.frames))
    height, width = along(m.get("height", 22), now.t), along(m.get("width", 12), now.t)
    sway, span = float(m.get("sway", 2.4)), float(m.get("span", 1.3)) * beat
    hx, hy = _heading(float(m.get("turn", 270)))
    ax, ay = _travel(m, now.t)
    heat, ramp = along(m["heat"], now.t), m["ramp"]

    def spot(up, side):
        return stage.place(ax + hx * up - hy * side, ay + hy * up + hx * side)

    tongues = []
    for i in range(count):
        birth, phase = i * beat / count, rng.random() * 0.4 + 0.5 * (i % 2)
        age = (now.frame - birth) % beat
        while age < span:
            tongues.append((age / span, (-1, 1, 0.2)[i % 3], phase))
            age += beat
    tongues.sort(reverse=True)

    def tongue(p, side, phase, wide, tall):
        rise = max(0.0, (p - 0.45) / 0.55)
        low = height * (0.12 + 0.7 * rise ** 1.2)
        top = height * (0.34 + 0.7 * fast_then_slow(p, 1.5))
        body = width / 2 * along([0.55, 0.72, 0.7, 0.56, 0.42, 0.28], p) * wide
        high = low + (top - low) * tall
        free = min(1.0, rise * 2.5)
        out = []
        for step in range(17):
            u = step / 16
            up = low + (high - low) * u
            level = up / height
            wave = math.sin(math.tau * (0.7 * level - p + phase)) * sway * (0.2 + level)
            shift = side * width * 0.24 * (1 - 0.55 * level)
            belly = (1 - u) ** 0.7 * (1 - free * (1 - min(1.0, (3.2 * u + 0.2)) ** 0.5))
            out.append((*spot(up, shift + wave), max(0.05, body * belly) * stage.k))
        return ribbon(out)

    pulse = 0.5 + 0.5 * math.sin(math.tau * now.frame / beat)
    upright = abs(hy) > abs(hx)
    neck = spot(height * 0.5, 0)

    def low_half(x, y):
        return (y - neck[1]) * hy < 0 if upright else (x - neck[0]) * hx < 0

    for wide, tall, until, hotter in ((1.0, 1.0, 1.01, 0), (0.64, 0.76, 0.84, 1), (0.36, 0.52, 0.58, 2)):
        mask: Mask = set()
        for p, side, phase in tongues:
            if p < until:
                mask |= tongue(p, side, phase, wide, tall)
        round_ = width * 0.3 * wide
        base = [(*spot(width * 0.3, s * (width * 0.2) * (1.15 if (s > 0) == (pulse > 0.5) else 0.95)), round_ * stage.k) for s in (-1, 1)]
        mask |= ribbon(base)
        mask = _join_rows(mask, upright, low_half)
        stage.paint(tidy(mask), ramp, heat + hotter)
    heart = spot(width * 0.32, width * 0.07 * (1 if pulse > 0.5 else -1))
    long, short = width * 0.2 * stage.k, width * (0.1 + 0.05 * pulse) * stage.k
    stage.paint(oval(*heart, *((long, short) if upright else (short, long)), stage.size), ramp, heat + 3)


def _curve(points, step: float = 0.5) -> list[tuple[float, float]]:
    """A smooth line through the points, cut at even distances."""
    dense = []
    for k in range(len(points) - 1):
        a, b, c, d = (points[max(0, min(len(points) - 1, k + i))] for i in (-1, 0, 1, 2))
        for part in range(12):
            u = part / 12
            dense.append(tuple(0.5 * (2 * q + (r - p) * u + (2 * p - 5 * q + 4 * r - s) * u * u + (3 * q - p - 3 * r + s) * u ** 3)
                               for p, q, r, s in zip(a, b, c, d)))
    dense.append(tuple(points[-1]))
    even, left = [dense[0]], step
    for a, b in zip(dense, dense[1:]):
        far = math.dist(a, b)
        while far >= left > 0:
            f = left / far
            a = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            even.append(a)
            far, left = far - left, step
        left -= far
    return even


def draw_trail(stage: Stage, m: dict, now: Moment) -> None:
    """A stroke that runs along a path and lets go of its start: wind, a whip, a ribbon of magic."""
    path = _curve(m["path"])
    dx, dy = _travel(m, now.t)
    long, width = float(m.get("long", 0.5)), along(m.get("width", 2), now.t) * stage.k
    head = (1 + long) * (fast_then_slow(now.t, float(m.get("pace", 1))) if now.life > 1 else 0.6)
    heat, last = along(m["heat"], now.t), len(path) - 1
    inside = [(k / last - head + long) / long for k in range(last + 1)]  # 0 at the tail, 1 at the head
    for share, hotter in ((1.0, -1 if width >= 2 else 0), (0.55, 0)):
        stroke = [(*stage.place(x + dx - GRID / 2, y + dy - GRID / 2), max(0.1, width * share / 2 * ((s / 0.7) ** 0.7 if s < 0.7 else ((1 - s) / 0.3) ** 0.5)))
                  for (x, y), s in zip(path, inside) if 0 <= s <= 1]
        if len(stroke) > 1 and (share == 1 or width >= 2):
            stage.paint(ribbon(stroke), m["ramp"], heat + hotter)


def draw_rows(stage: Stage, m: dict, now: Moment) -> None:
    """Typed pixels, for what no shape can say: a skull, a rune, a log. Digits are heat steps of the ramp."""
    rows = m["rows"]
    if isinstance(rows[0], list):  # one drawing per frame of its life
        rows = rows[min(now.age, len(rows) - 1)]
    x, y = stage.place(*_travel(m, now.t))
    left, top = math.floor(x - len(rows[0]) / 2 + 0.5), math.floor(y - len(rows) / 2 + 0.5)
    for j, row in enumerate(rows):
        for i, letter in enumerate(row):
            if letter.isdigit():
                stage.paint({(left + i, top + j)}, m["ramp"], int(letter))


def mirrored(m: dict) -> dict:
    """The same mark on the other side of the middle, with its own randomness. The light does not move."""
    out = {**m, "at": [GRID - m["at"][0], m["at"][1]], "seed": int(m.get("seed", 1)) + 1}
    if "go" in m:
        out["go"] = [-m["go"][0], m["go"][1]]
    if "to" in m and isinstance(m["to"], (list, tuple)) and m["mark"] == "bolt":
        out["to"] = [GRID - m["to"][0], m["to"][1]]
    for field in ("turn", "from", "to"):
        if field in m and not (field == "to" and m["mark"] == "bolt"):
            out[field] = [180 - v for v in m[field]] if isinstance(m[field], (list, tuple)) else 180 - m[field]
    if "tilt" in m:
        out["tilt"] = -m["tilt"]
    if "path" in m:
        out["path"] = [[GRID - x, y] for x, y in m["path"]]
    if "orbit" in m:
        rx, ry, turns, start = (*m["orbit"], 0)[:4]
        out["orbit"] = [rx, ry, -turns, 180 - start]
    return out


MARKS = {
    "disc": draw_disc, "star": draw_star, "cloud": draw_cloud, "ring": draw_ring, "sparks": draw_sparks, "arc": draw_arc,
    "bolt": draw_bolt, "glint": draw_glint, "spikes": draw_spikes, "beam": draw_beam, "flame": draw_flame, "trail": draw_trail,
    "rows": draw_rows,
}
