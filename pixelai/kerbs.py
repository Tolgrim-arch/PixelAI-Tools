"""Where a floor of flagstones ends at a canal or a pit: its kerb, the front that goes down and the shade at its foot.

It is the rule of walls turned over. What is lower than the floor shows the side of the floor in its own first rows,
so nothing that somebody walks on is ever covered.
"""

from __future__ import annotations

from typing import Iterator

from pixelai.color import RGBA
from pixelai.terrain import _hash2d
from pixelai.walls import SHADE, bond

FLOOR = "flagstones"
DOWN = {"water": 6, "swamp": 6, "lava": 6, "ice": 4, "sea": 6, "pit": 16}  # pixels of the side of the floor that can be seen
WIDE = 3  # of the kerb
NO_SHADE = {"pit", "lava"}  # one is dark already, and the other gives light
Spot = tuple[int, int, RGBA]


def _is(rows, a: int, b: int, names) -> bool:
    return 0 <= b < len(rows) and 0 <= a < len(rows[0]) and rows[b][a] in names


def _reach(u: int, way: int, n: int) -> int:
    """Pixels from place ``u`` of a cell to the next cell on that side, or 0 along the same column or row."""
    return n - u if way > 0 else u + 1 if way < 0 else 0


def _kerb(rows, n: int, c: dict[str, RGBA], seed: int) -> Iterator[Spot]:
    """Three pixels of cut stone around everything that is lower."""
    for b, row in enumerate(rows):
        for a, name in enumerate(row):
            sides = [(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1) if (i or j) and _is(rows, a + i, b + j, DOWN)] if name == FLOOR else []
            for v in range(n if sides else 0):
                for u in range(n):
                    far, (i, j) = min((max(_reach(u, i, n), _reach(v, j, n)), (i, j)) for i, j in sides)
                    if far > WIDE:
                        continue
                    x, y = a * n + u, b * n + v
                    place, long, number = bond(max(len(row), len(rows)) * n, 12000 + seed + 2 * bool(j) + (b if j else a), 9, 6)[x if j else y]
                    joint = far == WIDE or place == long - 1
                    yield x, y, c["dark"] if joint else c["lit"] if far == 1 or _hash2d(number, a + b, seed) > 0.75 else c["warm"]


def _front(rows, n: int, w: dict[str, RGBA], seed: int) -> Iterator[Spot]:
    """The side of the floor, seen where the floor is above on the picture. In a pit it fades into the dark."""
    for b, row in enumerate(rows):
        for a, name in enumerate(row):
            if name not in DOWN or not _is(rows, a, b - 1, (FLOOR,)):
                continue
            tall = min(n, DOWN[name])
            for v in range(tall):
                for u in range(n):
                    x, y = a * n + u, b * n + v
                    course, line = divmod(v - 1, 5)
                    place, long, number = bond(len(row) * n, 15000 + 31 * b + course + seed)[x]
                    deep = v / tall if name == "pit" else 0.0
                    if v == 0 or line == 4 or place == long - 1:
                        tone = "joint" if deep < 0.5 else "void"
                    elif deep > 0.3:
                        tone = "joint" if deep < 0.65 else "deep" if deep < 0.9 else "void"
                    else:
                        tone = "dark" if v == tall - 1 or _hash2d(number, course, seed + 5) < 0.4 else "base"
                    yield x, y, w[tone]


def _shade(rows, n: int) -> Iterator[tuple[int, int]]:
    """The shade of the floor on what lies lower: under its front, and beside its left bank."""
    under, beside = SHADE
    for b, row in enumerate(rows):
        for a, name in enumerate(row):
            if name not in DOWN or name in NO_SHADE:
                continue
            top = min(n, DOWN[name]) if _is(rows, a, b - 1, (FLOOR,)) else 0
            left = _is(rows, a - 1, b, (FLOOR,))
            for v in range(n):
                for u in range(n):
                    if top <= v < top + under and top or left and u < beside and v >= top:
                        yield a * n + u, b * n + v


def lay_kerbs(canvas, x: int, y: int, rows: list[list[str]], n: int, floor: dict[str, RGBA], wall: dict[str, RGBA], seed: int = 0) -> None:
    """Finish every border between flagstones and something lower. ``floor`` and ``wall`` are the tones of both materials."""
    if not (any(FLOOR in row for row in rows) and any(name in DOWN for row in rows for name in row)):
        return
    before, canvas.mark_no_outline = canvas.mark_no_outline, True
    for px, py in _shade(rows, n):
        canvas.cast_shadow(x + px, y + py, (28, 20, 40, 90))
    for px, py, color in (*_front(rows, n, wall, seed), *_kerb(rows, n, floor, seed)):
        if canvas.in_bounds(x + px, y + py):
            canvas.set_pixel(x + px, y + py, color)
    canvas.mark_no_outline = before
