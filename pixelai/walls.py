"""Walls and rock: cells that stand higher than the floor, with a top, a front and a shade under it.

Seen from above at an angle a wall is two things: its top, and its front where the front looks at us. One rule keeps maps,
doors and torches together: what is raised shows its front in its own last rows, and never hides a cell of floor. The top is
drawn beside its borders only. Farther in it is dark, because nobody goes there, and that dark is the mass that holds the picture.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Callable, NamedTuple

from pixelai.color import RGBA, parse_color
from pixelai.terrain import Domain, Edge, _hash2d, cells, region
from pixelai.tone_ramp import shift_family
from pixelai.wear_art import MOSS, WALL_MARKS

RIM = 5  # pixels of the top that are drawn, from its border inward
SHADE = (4, 3)  # how far the shade reaches on the floor: under a front, and to the right of a side
LOW = 6  # a front lower than this is only the edge of a stone
ENDLESS = 10 ** 6
Tones = dict[str, RGBA]
Painter = Callable[[int], RGBA]


class Look(NamedTuple):
    """The raised pixels of a map, row by row."""

    w: int
    h: int
    n: int  # side of a cell
    kind: tuple[str, ...]  # "" on the floor
    down: tuple[int, ...]  # rows to the floor below, counting this one; ENDLESS when the wall leaves the picture
    front: tuple[int, ...]  # height of the front in this column, 0 on the top
    depth: tuple[float, ...]  # distance to the border of the top
    tile: bool = False  # its stones close on the sides of a cell; on a map nothing repeats
    variant: int = 0  # version of the tile

    def is_top(self, x: int, y: int) -> bool:
        i = y * self.w + x
        return bool(self.kind[i]) and not self.front[i]

    def shaded(self, x: int, y: int, reach: int) -> bool:
        """Whether a wall comes forward on the left, so its shade falls on this front."""
        return any(self.is_top(x - step, y) for step in range(1, min(reach, x) + 1))

    def stones(self, code: int, short: int = 8, more: int = 6) -> tuple[tuple[int, int, int], ...]:
        return bond(max(self.w, self.h), code, short, more, self.n if self.tile else 0)

    def row(self, y: int) -> int:
        """The place of a wall on its map, which gives it stones of its own. A tile does not know its place."""
        return 0 if self.tile else y

    def luck(self, number: int, code: int, salt: int, shared: bool = False) -> float:
        """A random number of one stone. Whatever crosses the side of a tile is ``shared`` by all its versions."""
        return _hash2d(number, code, salt + (0 if shared or not number else 7919 * self.variant))


@dataclass(frozen=True)
class Raised:
    """One kind of wall. ``front`` and ``top`` take the look of the map, the tones and a seed, and return what paints one pixel."""

    tones: dict[str, str]
    tall: float  # height of the front, in cells
    front: Callable[[Look, Tones, int], Painter]
    top: Callable[[Look, Tones, int], Painter]
    words: str = ""
    edge: Edge | None = None  # None for what people build, which is straight


# --- which pixels are raised -------------------------------------------------------------------------------------------

def _runs(mask: list[bool], w: int, h: int, step: int) -> list[int]:
    """Raised pixels from each one to the floor, downward (step 1) or upward (-1). Outside of the map the wall goes on."""
    out = [0] * (w * h)
    for x in range(w):
        count = ENDLESS
        for y in range(h - 1, -1, -1) if step == 1 else range(h):
            count = count + 1 if mask[y * w + x] else 0
            out[y * w + x] = count
    return out


def _depth(inside: list[bool], w: int, h: int) -> list[float]:
    """Distance of each pixel to the outside, by two sweeps. The side of the picture is no border."""
    wide = w + 2
    far = [ENDLESS] * wide
    d = far + [value for y in range(h) for value in (ENDLESS, *(ENDLESS if inside[y * w + x] else 0 for x in range(w)), ENDLESS)] + far
    order = [(y + 1) * wide + x + 1 for y in range(h) for x in range(w)]
    for spots, sign in ((order, -1), (reversed(order), 1)):
        side, below = sign, sign * wide
        for i in spots:
            if d[i]:
                d[i] = min(d[i], d[i + side] + 3, d[i + below] + 3, d[i + below + 1] + 4, d[i + below - 1] + 4)
    return [d[i] / 3 for i in order]


@lru_cache(maxsize=8)
def look(rows: tuple[tuple[str, ...], ...], n: int, seed: int) -> Look:
    """Which pixels of a map are raised, and what each one shows."""
    w, h = len(rows[0]) * n, len(rows) * n
    kind = [name if (name := rows[y // n][x // n]) in RAISED else "" for y in range(h) for x in range(w)]
    for name, one in RAISED.items():
        if one.edge and any(name in row for row in rows):  # rock has no straight side
            cover = cells([[mark in RAISED for mark in row] for row in rows], n)
            for i, value in enumerate(region(Domain(w, h, seed), cover, one.edge, 700, stray=False)):
                if kind[i] in ("", name):
                    kind[i] = name if value > 0 else ""
    mask = [bool(one) for one in kind]
    down, up = _runs(mask, w, h, 1), _runs(mask, w, h, -1)
    front = []
    for i, name in enumerate(kind):
        tall = min(round(RAISED[name].tall * n), down[i] + up[i] - 1 - RIM) if name else 0
        front.append(tall if tall >= LOW and down[i] <= tall else 0)
    return Look(w, h, n, tuple(kind), tuple(down), tuple(front), tuple(_depth([on and not tall for on, tall in zip(mask, front)], w, h)))


# --- what people build -------------------------------------------------------------------------------------------------

COURSE = 6  # a row of stones and its joint
QUOIN = 6  # width of the big stones that close a front where the wall turns away
WORN = 0.22  # share of the cells of a front with moss or a crack


def _closed(w: int, loop: int, code: int) -> tuple[tuple[int, int, int], ...]:
    """A course that begins again every ``loop`` pixels. Stone 0 is the one that crosses the side; odd courses start half a stone later."""
    count = max(2, round(loop / 8))
    step = loop / count
    starts = [int(2 + k * step + step / 2 * (code % 2) + 1.9 * _hash2d(k, code, 17)) for k in range(count)]
    course = {}
    for k, start in enumerate(starts):
        long = (starts[k + 1] if k + 1 < count else starts[0] + loop) - start
        course.update({(start + u) % loop: (u, long, (k + 1) % count) for u in range(long)})
    return tuple(course[x % loop] for x in range(w))


@lru_cache(maxsize=4096)
def bond(w: int, code: int, short: int = 8, more: int = 6, loop: int = 0) -> tuple[tuple[int, int, int], ...]:
    """The stones of one course as (place in the stone, its length, its number), for every x."""
    if loop:
        return _closed(w, loop, code)
    out, x, number = [], -int(9 * _hash2d(code, 3, 17)), 0
    while x < w:
        long = short + int(more * _hash2d(number, code, 29))
        out += [(u, long, number) for u in range(long) if 0 <= x + u < w]
        x, number = x + long, number + 1
    return tuple(out[:w])


def _corner(seen: Look, x: int, y: int, way: int) -> int:
    """Pixels from here to the floor on one side, up to the width of a corner stone. 0 when the wall goes on there."""
    for step in range(1, QUOIN + 1):
        if not 0 <= x + way * step < seen.w:
            return 0
        if not seen.kind[y * seen.w + x + way * step]:
            return step
    return 0


def _whole(seen: Look, a: int, y: int) -> bool:
    """Whether cell ``a`` of a row is all front, and the wall goes on at both sides of it."""
    start, foot = a * seen.n, y * seen.w
    return all(seen.down[foot + x] == 1 and seen.front[foot + x] for x in range(start, start + seen.n)) and all(
        not 0 <= x < seen.w or seen.kind[foot + x] for x in (start - 1, start + seen.n))


def _wear(seen: Look, c: Tones, seed: int) -> Callable[[int, int, int, int], RGBA | None]:
    """The color that moss or a crack puts on a pixel of a front, or None. A few cells of a map have one; a tile has the mark of its version."""
    tones = {"k": c["joint"], "d": c["dark"], "b": c["base"], "l": c["lit"], "v": c["void"], **{key: parse_color(value) for key, value in MOSS.items()}}
    marks, margin = (WALL_MARKS[:2], WALL_MARKS[2:]), (seen.n - len(WALL_MARKS[0].rows[0])) // 2

    @lru_cache(maxsize=None)
    def chosen(a, y):
        if seen.tile:
            return [kind[seen.variant - 2] for kind in marks] if 2 <= seen.variant < 4 else []
        luck = _hash2d(a, y, seed + 61)
        return [WALL_MARKS[int(luck / WORN * len(WALL_MARKS))]] if luck < WORN and _whole(seen, a, y) else []

    def worn(x, y, foot, t):
        for mark in chosen(x // seen.n, y + foot):
            v, u = t if mark.hangs else len(mark.rows) - 1 - foot, x % seen.n - margin
            if 0 <= v < len(mark.rows) and 0 <= u < len(mark.rows[v]) and mark.rows[v][u] != ".":
                return tones[mark.rows[v][u]]
        return None
    return worn


def _brick_front(seen: Look, c: Tones, seed: int) -> Painter:
    """Courses of stones under a crown, darker at the foot, with corner stones that are long and short in turns."""
    worn = _wear(seen, c, seed)

    def crown(x, y, t):
        u, long, _ = seen.stones(7 * seen.row(y - t) + seed, 9, 5)[x]
        return c["sun"] if t == 0 else c["joint"] if t == 3 or u == long - 1 else c["top"] if t == 1 else c["lit"]

    def corner(left, right, big, foot, v):
        if v == COURSE - 1 or (left or right) == big:
            return c["joint"]
        return c["top"] if v == COURSE - 2 or left == 1 else c["dark"] if foot == 0 or right == 1 else c["lit"]

    def paint(i):
        x, y, foot = i % seen.w, i // seen.w, seen.down[i] - 1  # foot is 0 in the last row
        t = seen.front[i] - 1 - foot  # 0 in the first one
        age = worn(x, y, foot, t)
        if age or t <= 3:
            return age or crown(x, y, t)
        course, v = divmod(foot, COURSE)
        left, right, big = _corner(seen, x, y, -1), _corner(seen, x, y, 1), QUOIN - 2 * (course % 2)
        if 0 < left <= big or 0 < right <= big:
            return corner(left if left <= big else 0, right, big, foot, v)
        u, long, number = seen.stones(1000 + 31 * seen.row(y + foot) + 5 * course + seed)[x]
        cut = seen.tile and course * COURSE // seen.n != (course * COURSE + COURSE - 1) // seen.n  # half of it is in the next tile
        luck = seen.luck(number, course + 131 * seen.row(y + foot), seed + 41, cut)
        if v == COURSE - 1 or u == long - 1:
            return c["joint"]
        if course == 1 and number and long > 6 and (seen.variant == 4 if seen.tile else seen.luck(number, y + foot, seed + 67) < 0.03):
            return c["void"] if v == COURSE - 2 else c["lit"] if v == 0 else c["deep"]  # a stone fell out
        if foot == 0 or t == 4 or seen.shaded(x, y, 3):
            return c["dark"]
        if v == COURSE - 2 and luck > 0.45 and 0 < u < long - 3:
            return c["lit"]
        return c["dark"] if luck < 0.22 else c["base"]
    return paint


def _along(seen: Look, x: int, y: int) -> tuple[int, int]:
    """Where a pixel of the rim is along its wall, and whether that wall runs up and down (1) or sideways (2)."""
    for step in range(1, RIM + 1):
        for way in (-step, step):
            if 0 <= x + way < seen.w and not seen.is_top(x + way, y):
                return y, 1
            if 0 <= y + way < seen.h and not seen.is_top(x, y + way):
                return x, 2
    return x, 3


def _brick_top(seen: Look, c: Tones, seed: int) -> Painter:
    """A rim of cut stones, a few courses that fade and then nothing."""
    def paint(i):
        x, y, deep = i % seen.w, i // seen.w, seen.depth[i]
        if deep > RIM:
            row, v = divmod(y % seen.n if seen.tile else y, COURSE)
            u, long, number = seen.stones(5000 + row + seed)[x]
            whole = number or not seen.tile  # a mark that crossed the side of a tile would come back in all of them
            shows = v == COURSE - 1 and 1 < u < long - 2 and whole and seen.luck(number, row, seed + 43) > 0.45 + 0.055 * (deep - RIM)
            return c["deep"] if shows else c["void"]
        if deep > RIM - 1:
            return c["joint"]
        if deep <= 1:
            return c["top"]
        place, way = _along(seen, x, y)
        u, long, number = seen.stones(9000 + way + seed, 9, 6)[place]
        if u == long - 1:
            return c["dark"]
        return c["base"] if deep > RIM - 2 or seen.luck(number, way, seed + 47) < 0.18 else c["lit"]
    return paint


# --- rock --------------------------------------------------------------------------------------------------------------

LUMP, STRETCH = 9.0, 1.35  # width of the lumps of a rock face, and how much taller than wide they are


def _rock_front(seen: Look, c: Tones, seed: int) -> Painter:
    """Lumps with a lit side and a dark one, under a broken edge that takes the light."""
    from pixelai.ground import cellular

    lumps = cellular(Domain(seen.w, seen.h, seed), LUMP, 711, squash=STRETCH, jitter=0.9, soft=0.9, seen=[bool(one) for one in seen.front])

    def paint(i):
        x, y, foot = i % seen.w, i // seen.w, seen.down[i] - 1
        t = seen.front[i] - 1 - foot
        if t <= 1:
            return c["lit"] if t else c["top"]
        if lumps.depth[i] < 0.75:
            return c["joint"]
        if foot < 2 or seen.shaded(x, y, 2):
            return c["dark"]
        px, py, luck, _ = lumps.points[lumps.owner[i]]
        slope = (px - x - 0.5) / LUMP + 0.8 * (py - y - 0.5) / (LUMP * STRETCH) + 0.25 * (luck(3) - 0.5)
        return c["lit"] if slope > 0.24 else c["base"] if slope > -0.16 else c["dark"]
    return paint


def _rock_top(seen: Look, c: Tones, seed: int) -> Painter:
    """The edge of the rock, which crumbles into the dark in steps of uneven width."""
    steps = ((2.6, "lit"), (4.4, "base"), (6.0, "dark"), (7.4, "joint"))

    def paint(i):
        x, y, deep = i % seen.w, i // seen.w, seen.depth[i]
        if deep <= 1:
            return c["top"]
        deep += 2.6 * (_hash2d(x // 3, y // 3, seed + 53) - 0.5)
        return next((c[tone] for border, tone in steps if deep < border), c["void"])
    return paint


STONE = {"void": "#241b2c", "deep": "#33283d", "joint": "#4f4658", "dark": "#665e71", "base": "#7a7386", "lit": "#a59f9f", "top": "#c9c3b4", "sun": "#ece9dc"}
RAISED: dict[str, Raised] = {
    "wall": Raised(STONE, 1.5, _brick_front, _brick_top, "wall walls muro muros pared paredes"),
    "rock": Raised(STONE, 1.25, _rock_front, _rock_top, "cliff cliffs", Edge(6.0, (2.4, 4.4), 2.4)),
}


MARKS = {"#": "wall", "%": "rock"}  # their letters on a map


def wall_tones(name: str, color: str | None = None, palette=None) -> Tones:
    """The colors of a wall, moved as a family when ``color`` replaces its main tone. Its inside is as dark in white stone as in black."""
    tones = {key: parse_color(value) for key, value in RAISED[name].tones.items()}
    if not color:
        return tones
    moved = dict(zip(tones, shift_family(list(tones.values()), tones["base"], parse_color(color, palette))))
    return {**moved, "void": tones["void"], "deep": tones["deep"]}


# --- on the map --------------------------------------------------------------------------------------------------------

def floor_under(rows: list[list[str]]) -> list[list[str]]:
    """The same map without its walls: each raised cell takes the ground of the nearest floor."""
    if not any(name in RAISED for row in rows for name in row):
        return rows
    floor = [(a, b) for b, row in enumerate(rows) for a, name in enumerate(row) if name not in RAISED]
    if not floor:
        raise ValueError("a terrain map needs some floor between its walls")

    def under(a, b):
        near, far = min(floor, key=lambda spot: (spot[0] - a) ** 2 + (spot[1] - b) ** 2)
        return rows[far][near]
    return [[under(a, b) if name in RAISED else name for a, name in enumerate(row)] for b, row in enumerate(rows)]


@lru_cache(maxsize=8)
def _painted(rows, n: int, seed: int, own) -> tuple[tuple[RGBA | None, ...], tuple[tuple[int, int], ...]]:
    seen, given = look(rows, n, seed), {name: dict(colors) for name, colors in own}
    paint = {}
    for name in set(seen.kind) - {""}:
        tones = given.get(name) or wall_tones(name)
        paint[name, True], paint[name, False] = RAISED[name].front(seen, tones, seed), RAISED[name].top(seen, tones, seed)
    pixels = tuple(paint[name, seen.front[i] > 0](i) if name else None for i, name in enumerate(seen.kind))
    under, beside = SHADE
    shade = tuple((i % seen.w, i // seen.w) for i, name in enumerate(seen.kind) if not name and (
        any(i >= k * seen.w and seen.kind[i - k * seen.w] for k in range(1, under + 1)) or any(i % seen.w >= k and seen.kind[i - k] for k in range(1, beside + 1))))
    return pixels, shade


def raise_walls(canvas, x: int, y: int, rows: list[list[str]], n: int, *, seed: int = 0, tones: dict[str, Tones] | None = None) -> None:
    """Paint every raised cell of a map over its floor, with the shade it leaves there."""
    fixed = tuple(tuple(row) for row in rows)
    if not any(name in RAISED for row in fixed for name in row):
        return
    own = tuple((name, tuple(colors.items())) for name, colors in sorted((tones or {}).items()) if name in RAISED)
    pixels, shade = _painted(fixed, n, seed, own)
    before, canvas.mark_no_outline = canvas.mark_no_outline, True
    for px, py in shade:
        canvas.cast_shadow(x + px, y + py, (28, 20, 40, 90))
    w = len(fixed[0]) * n
    for i, color in enumerate(pixels):
        if color and canvas.in_bounds(x + i % w, y + i // w):
            canvas.set_pixel(x + i % w, y + i // w, color)
    canvas.mark_no_outline = before
