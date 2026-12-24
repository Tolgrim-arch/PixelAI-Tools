"""Walkable test fixtures, Blob47 connectivity and projected cell coordinates."""

import math
from collections import deque

MODES = ("blob47", "iso", "hex", "city", "interior", "dungeon")
# Clockwise from north. A diagonal only connects across two filled edges.
RING = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))


def normalize(bits):
    for i in (1, 3, 5, 7):
        if not (bits & (1 << (i - 1)) and bits & (1 << ((i + 1) % 8))):
            bits &= ~(1 << i)
    return bits


MASKS = sorted({normalize(i) for i in range(256)})


def blob(grid, x, y):
    bits = sum(
        1 << i
        for i, (u, v) in enumerate(RING)
        if 0 <= y + v < len(grid)
        and 0 <= x + u < len(grid[0])
        and grid[y + v][x + u] != "~"
    )
    return MASKS.index(normalize(bits))


# . floor, = walkway, ~ water, # wall, * lamp, + planting, D door, B furniture, : accent, O pillar
KEY = ".=~#*+DB:O"
BLOCKED = "~#*+BO"
PLANS = {
    "blob47": """
~~~~~~~~~~~~~~~~~
~~...~~~~...~~~~~
~.....~~.....~..~
~...............~
~~..~...~~...~..~
~~..~~.~~~..~~.~~
~...~~..~...~~..~
~...............~
~~....~....~...~~
~~~..~~~..~~~.~~~
~~~~~~~~~~~~~~~~~
""",
    "iso": """
~~~~~~~~~~~
~~...++..~~
~.+......+~
~..=====..~
~..=...=+.~
~+.=.O.=..~
~..=...=..~
~..=====.+~
~.+..+....~
~~..+....~~
~~~~~~~~~~~
""",
    "hex": """
~~~~~....~~~~
~~..+....+.~~
~..=======..~
~..=.+..+.=.~
~..=.~~~..=.~
~~.=..~~+.=.~
~..=......=.~
~..=======..~
~~.+....+..~~
~~~~~...~~~~~
""",
    "city": """
####*...*########
#DD#.....##DD##D#
.....===.........
..+..===..+...+..
=====:::=========
=====:::=========
=====:::=========
..*..===...*...*.
.....===.........
#DD#.===.###D####
####.===.########
""",
    "interior": """
#################
#B*....B#..*...B#
#.......#.......#
#..:::..D...::..#
#..:B:..#...::..#
##D###########D##
#..:....#..::::.#
#..::...D..:BB:.#
#.......#.......#
#+...*BB#B*....+#
#################
""",
    "dungeon": """
#################
#*....#...#....*#
#..O..D...D..O..#
#.....#...#.....#
##D####...####D##
#...#*..:..*#...#
#...###...###...#
#..~..#...#..~..#
#.....D...D.....#
#*....#...#....*#
#################
""",
}
STOPS = {
    "blob47": [(2, 3), (14, 3), (14, 7), (2, 7)],
    "iso": [(3, 3), (7, 3), (7, 7), (3, 7)],
    "hex": [(3, 2), (9, 2), (10, 6), (4, 7)],
    "city": [(2, 5), (6, 5), (6, 2), (6, 5), (14, 5), (14, 8), (2, 8)],
    "interior": [(2, 3), (14, 3), (14, 8), (2, 8)],
    "dungeon": [(2, 2), (14, 2), (14, 8), (2, 8)],
}


class Course:
    def __init__(self, mode, n, layout=None):
        self.mode, self.n = mode, n
        layout = layout or {}
        self.grid = layout.get("rows", PLANS[mode].strip().splitlines())
        if (
            not self.grid
            or not all(
                isinstance(r, str)
                and 1 <= len(r) <= 48
                and len(r) == len(self.grid[0])
                and set(r) <= set(KEY)
                for r in self.grid
            )
            or len(self.grid) > 48
        ):
            raise ValueError("Use a rectangular course up to 48×48 with tokens " + KEY)
        self.w, self.h = len(self.grid[0]), len(self.grid)
        self.stops = [tuple(p) for p in layout.get("stops", STOPS[mode])]
        self.cells = [(x, y) for y in range(self.h) for x in range(self.w)]
        self.z = {p: 0 for p in self.cells}
        if mode == "iso" and not layout:
            for x, y in self.cells:
                self.z[x, y] = (
                    min(2, max(0, min(x - 3, 9 - x))) if self.grid[y][x] != "~" else 0
                )
        if "heights" in layout:
            heights = layout["heights"]
            if len(heights) != self.h or any(
                len(r) != self.w or any(type(i) != int or not 0 <= i <= 5 for i in r)
                for r in heights
            ):
                raise ValueError("Supply an integer height from 0 to 5 for every cell")
            self.z = {p: heights[p[1]][p[0]] for p in self.cells}
        self.ids = {
            p: (
                (47 if self.token(p) == "~" else blob(self.grid, *p))
                if mode == "blob47"
                else KEY.index(self.token(p))
            )
            for p in self.cells
        }
        self.links = {
            p: list(self.neighbors(p))
            for p in self.cells
            if self.token(p) not in BLOCKED
        }
        if len(self.stops) < 2 or any(p not in self.links for p in self.stops):
            raise ValueError("Choose at least two walkable course stops")
        self.path = []
        for start, end in zip(self.stops, self.stops[1:] + self.stops[:1]):
            parents = {start: None}
            queue = deque([start])
            while queue:
                pos = queue.popleft()
                for other in self.links[pos]:
                    if other not in parents:
                        parents[other] = pos
                        queue.append(other)
            if end not in parents:
                raise ValueError(f"No walkable path from {start} to {end}")
            segment = []
            while end != start:
                end = parents[end]
                segment.append(end)
            self.path.extend(reversed(segment))
        if not self.path:
            raise ValueError("Choose distinct stops")
        self.tw, self.th = (2 * n, n) if mode == "iso" else (n, n)
        self.pad = n * 2
        self.size = (
            max(self.center(p)[0] for p in self.cells) + self.tw // 2,
            max(self.center(p)[1] for p in self.cells) + self.th // 2 + n // 2,
        )

    def token(self, p):
        return self.grid[p[1]][p[0]]

    def neighbors(self, p):
        x, y = p
        delta = RING[::2]
        if self.mode == "hex":
            k = y % 2
            delta = ((1, 0), (-1, 0), (k - 1, -1), (k, -1), (k - 1, 1), (k, 1))
        for dx, dy in delta:
            q = x + dx, y + dy
            if (
                q in self.z
                and self.token(q) not in BLOCKED
                and abs(self.z[q] - self.z[p]) <= 1
            ):
                yield q

    def center(self, p):
        x, y = p
        n = self.n
        if self.mode == "iso":
            return (x - y + self.h) * n, (x + y + 1) * n // 2 + self.pad
        if self.mode == "hex":
            return x * n + (1 + y % 2) * n // 2, y * 3 * n // 4 + n // 2 + self.pad
        return x * n + n // 2, y * n + n // 2 + self.pad

    def lift(self, p):
        return self.z[p] * (self.n // 4)

    def point(self, p):
        x, y = self.center(p)
        return x, y - self.lift(p)

    def pose(self, t):
        progress = t * len(self.path)
        step = math.floor(progress)
        a, b = self.path[step % len(self.path)], self.path[(step + 1) % len(self.path)]
        f = progress - step
        x, y = self.point(a)
        u, v = self.point(b)
        depth = round(self.center(a)[1] * (1 - f) + self.center(b)[1] * f)
        return (
            round(x + (u - x) * f),
            round(y + (v - y) * f),
            math.degrees(math.atan2(y - v, u - x)),
            depth,
        )
