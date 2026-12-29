"""Where a floor of flagstones ends at a canal or a pit: its kerb, the side of the floor and the shade at its foot.

It is the rule of walls turned over. What is lower than the floor shows the side of the floor in its own first rows, and the
kerb lies there too. So a cell of floor is floor to its last pixel, and nothing that somebody walks on is ever covered.
"""

from __future__ import annotations

from typing import Iterator

from pixelai.color import RGBA
from pixelai.ground import GROUNDS
from pixelai.terrain import Sides, _hash2d, away, sides_of
from pixelai.walls import SHADE, bond

FLOOR = "flagstones"
DOWN = {"water": 6, "swamp": 6, "lava": 6, "ice": 4, "sea": 6, "pit": 16}  # pixels of the side of the floor that can be seen
WIDE = GROUNDS[FLOOR].ledge  # of the kerb
NO_SHADE = {"pit", "lava"}  # one is dark already, and the other gives light
SHADOW = (28, 20, 40, 90)
Spot = tuple[int, int, RGBA]


def _under(u: int, n: int, floor: Sides) -> bool:
    """Whether the floor, or the corner of its kerb, is right above this column."""
    return (0, -1) in floor or (-1, -1) in floor and u < WIDE or (1, -1) in floor and u >= n - WIDE


def bank(name: str, floor: Sides, n: int, tones: dict[str, RGBA], wall: dict[str, RGBA], *, at=(0, 0), wide: int = 0, loop: int = 0, seed: int = 0) -> Iterator[Spot]:
    """What the floor shows on one lower cell, as (x, y, color) inside of the cell. ``at`` is its place on a map ``wide`` pixels long.

    ``tones`` paint the kerb and ``wall`` the side of the floor, which in a pit fades into the dark.
    """
    a, b = at
    tall = min(n - WIDE, DOWN[name])

    def stones(code: int, short: int = 8, more: int = 6):
        return bond(max(wide, n), code + seed, short, more, loop)

    def kerb(u, v, far, way):
        i, j = way
        place, long, number = stones(12000 + 2 * bool(j) + (b + j if j else a + i), 9, 6)[a * n + u if j else b * n + v]
        if far == 1 or place == long - 1:
            return tones["dark"]
        return tones["lit"] if far == WIDE or _hash2d(number, a + b, seed) > 0.75 else tones["warm"]

    def side(u, v):
        course, line = divmod(v - 1, 5)
        place, long, number = stones(15000 + 31 * b + course)[a * n + u]
        deep = v / tall if name == "pit" else 0.0
        if v == 0 or line == 4 or place == long - 1:
            return wall["joint" if deep < 0.5 else "void"]
        if deep > 0.3:
            return wall["joint" if deep < 0.65 else "deep" if deep < 0.9 else "void"]
        return wall["dark" if v == tall - 1 or _hash2d(number, course, seed + 5) < 0.4 else "base"]

    for v in range(n):
        for u in range(n):
            far, way = away(u, v, n, floor)
            if far <= WIDE:
                yield u, v, kerb(u, v, far, way)
            elif v < WIDE + tall and _under(u, n, floor):
                yield u, v, side(u, v - WIDE)
            elif name not in NO_SHADE and _shaded(u, v, n, tall, floor):
                yield u, v, SHADOW


def _shaded(u: int, v: int, n: int, tall: int, floor: Sides) -> bool:
    """The shade of the floor on what lies lower: under its side, and beside its left bank."""
    under, beside = SHADE
    return _under(u, n, floor) and v < WIDE + tall + under or (-1, 0) in floor and u < WIDE + beside


def lay_kerbs(canvas, x: int, y: int, rows: list[list[str]], n: int, tones: dict[str, RGBA], wall: dict[str, RGBA], seed: int = 0) -> None:
    """Finish every border between flagstones and something lower. ``tones`` and ``wall`` are the colors of both materials."""
    before, canvas.mark_no_outline = canvas.mark_no_outline, True
    for b, row in enumerate(rows):
        for a, name in enumerate(row):
            floor = sides_of(rows, a, b, FLOOR) if name in DOWN else frozenset()
            for u, v, color in bank(name, floor, n, tones, wall, at=(a, b), wide=max(len(row), len(rows)) * n, seed=seed) if floor else ():
                if color == SHADOW:
                    canvas.cast_shadow(x + a * n + u, y + b * n + v, SHADOW)
                elif canvas.in_bounds(x + a * n + u, y + b * n + v):
                    canvas.set_pixel(x + a * n + u, y + b * n + v, color)
    canvas.mark_no_outline = before
