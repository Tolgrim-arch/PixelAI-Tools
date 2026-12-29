"""Painted ground: flat color masses with uneven borders, seamless in a Wang atlas and free of repetition in a map.

Two ideas hold everything together:

* A border is a signed distance ``sd`` in pixels, positive inside the upper
  ground. Lobes are whole discs added to it, so rims, foam and shadows are just
  thresholds of the same number and never drift apart.
* In a tile, whatever touches a side may only depend on the two corners of that
  side. ``Domain.lock`` enforces it, so any legal pair of tiles meets.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math
from typing import Callable, Iterator

from pixelai.organic import _hash2d as _slow_hash

Tile = tuple[bool, bool, bool, bool]  # NW, NE, SE, SW belong to the upper ground
FAR = 99.0
_hash2d = lru_cache(maxsize=1 << 17)(_slow_hash)  # lattice points are read hundreds of times each


@dataclass(frozen=True)
class Domain:
    """A rectangle of pixels: a tile that repeats every ``period`` pixels, or a map when ``period`` is 0."""

    w: int
    h: int
    seed: int = 0
    period: int = 0
    variant: int = 0

    def _grid(self, gap: float) -> tuple[int, float]:
        if not self.period:
            return 0, gap
        count = max(1, round(self.period / gap))
        return count, self.period / count

    def noise(self, x: float, y: float, gap: float, salt: int) -> float:
        """Smooth noise from 0 to 1 that closes on itself in a tile."""
        count, gap = self._grid(gap)
        fx, fy = x / gap, y / gap
        i, j = math.floor(fx), math.floor(fy)
        u, v = fx - i, fy - j
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)

        def at(a, b):
            return _hash2d(a % count if count else a, b % count if count else b, self.seed * 131 + salt)
        top = at(i, j) + (at(i + 1, j) - at(i, j)) * u
        low = at(i, j + 1) + (at(i + 1, j + 1) - at(i, j + 1)) * u
        return top + (low - top) * v

    def sites(self, gap: float, salt: int, reach: float, squash: float = 1.0, jitter: float = 0.8,
              stagger: bool = False) -> Iterator[tuple]:
        """Scattered points as (x, y, luck, inner). ``luck(n)`` is the n-th random number of that point.

        ``inner`` points stay ``reach`` away from the sides; only those change with ``variant``.
        """
        kx, gx = self._grid(gap)
        ky, gy = self._grid(gap * squash)
        for j in range(math.floor(-reach / gy) - 1, math.ceil((self.h + reach) / gy) + 1):
            for i in range(math.floor(-reach / gx) - 1, math.ceil((self.w + reach) / gx) + 1):
                inner = (i * gx >= reach and (i + 1) * gx <= self.w - reach
                         and j * gy >= reach and (j + 1) * gy <= self.h - reach)
                key = (i % kx if kx else i, j % ky if ky else j)
                code = self.seed * 131 + salt + (7919 * self.variant if inner else 0)

                def luck(n, key=key, code=code):
                    return _hash2d(key[0] + 57 * n, key[1] + 13 * n, code)
                yield ((i + 0.5 + (0.5 * (j % 2) if stagger else 0) + jitter * (luck(1) - 0.5)) * gx, (j + 0.5 + jitter * (luck(2) - 0.5)) * gy, luck, inner)

    def ring_sites(self, gap: float, salt: int, jitter: float, squash: float = 1.0) -> Iterator[tuple]:
        """Points of a tile for cell patterns: a fixed row on each side, free ones in the middle.

        The fixed rows own every border pixel, so the middle can change with ``variant`` and still meet its neighbors.
        """
        n, count = self.period, max(2, round(self.period / gap))
        rows = max(2, round(count / squash))
        code = self.seed * 131 + salt
        step = n / count

        def lucky(a, b, extra=0):
            return lambda t: _hash2d(a + 57 * t, b + 13 * t, code + extra)
        for k in range(count):  # on the horizontal border, away from the corner
            luck = lucky(900 + k, 0)
            x, y = (k + 0.5 + jitter * 0.45 * (luck(1) - 0.5)) * step, jitter * 0.5 * step * (luck(2) - 0.5)
            for a in (-n, 0, n):
                for b in (-n, 0, n, 2 * n):
                    yield x + a, y + b, luck, False
        for k in range(1, rows):  # on the vertical border, between the horizontal ones
            luck = lucky(900 + k, 1)
            x, y = jitter * 0.5 * step * (luck(2) - 0.5), (k + jitter * 0.45 * (luck(1) - 0.5)) * n / rows
            for a in (-n, 0, n, 2 * n):
                for b in (-n, 0, n):
                    yield x + a, y + b, luck, False
        low, high = min(0.5 * n, 0.8 * step), n - min(0.5 * n, 0.8 * step)
        placed: list[tuple[float, float]] = []
        for k in range(40 * count):  # best effort dart throwing: uneven sizes, no rows
            luck = lucky(300 + k, 7, 7919 * (self.variant + 1))
            x, y = low + (high - low) * luck(1), low * squash + (n - 2 * low * squash) * luck(2)
            if all(math.hypot(x - a, (y - b) / squash) > step * (0.72 + 0.35 * luck(3)) for a, b in placed):
                placed.append((x, y))
                yield x, y, luck, True

    def lock(self, x: float, y: float, reach: float) -> tuple[float, float]:
        """Move a point whose mark can cross a side onto that side, where both tiles read the same border."""
        if not self.period:
            return x, y
        x = 0 if x < reach else self.w if x > self.w - reach else x
        y = 0 if y < reach else self.h if y > self.h - reach else y
        return x, y


@dataclass(frozen=True)
class Edge:
    """How the upper ground ends: lobe spacing and radius, slow wobble, and how far loose lobes stray."""

    gap: float = 5.0
    radius: tuple[float, float] = (2.0, 4.2)
    wobble: float = 2.0
    stray: float = 0.0


LEAFY = Edge(4.6, (1.7, 3.9), 2.0, 0.04)
CRUMBLED = Edge(5.4, (2.0, 4.4), 2.6, 0.07)
DUNE = Edge(10.0, (0.0, 0.0), 5.5)  # no lobes: one slow curve
PAVED = Edge(5.0, (2.2, 3.6), 1.2)


def bilinear(corners: Tile, n: int) -> Callable[[float, float], float]:
    """Signed distance to the ideal border of one Wang tile."""
    nw, ne, se, sw = (float(c) for c in corners)

    def cover(x, y):
        u, v = min(1, max(0, x / n)), min(1, max(0, y / n))
        return ((nw + (ne - nw) * u) * (1 - v) + (sw + (se - sw) * u) * v - 0.5) * n
    cover.lattice = (n, 0.0)
    return cover


def _steps(rows: list[list[bool]]) -> list[list[float]]:
    """For each cell, how many cells away the other ground begins: positive inside, negative outside."""
    tall, wide, reach = len(rows), len(rows[0]), 3

    def measure(a, b):
        found = [math.hypot(x - a, y - b) for y in range(max(0, b - reach), min(tall, b + reach + 1))
                 for x in range(max(0, a - reach), min(wide, a + reach + 1)) if rows[y][x] != rows[b][a]]
        return (min(found, default=reach + 1) - 0.5) * (1 if rows[b][a] else -1)
    return [[measure(a, b) for a in range(wide)] for b in range(tall)]


def cells(rows: list[list[bool]], n: int) -> Callable[[float, float], float]:
    """Signed distance to the border of a painted map, one value per cell. It keeps growing away from the border,
    so foam and wet sand measured in pixels stay on the shore however small the cells are."""
    tall, wide, steps = len(rows), len(rows[0]), _steps(rows)

    def cover(x, y):
        fx, fy = x / n - 0.5, y / n - 0.5
        i, j = math.floor(fx), math.floor(fy)
        u, v = fx - i, fy - j

        def at(a, b):
            return steps[min(tall - 1, max(0, b))][min(wide - 1, max(0, a))]
        return ((at(i, j) * (1 - u) + at(i + 1, j) * u) * (1 - v)
                + (at(i, j + 1) * (1 - u) + at(i + 1, j + 1) * u) * v) * n
    cover.lattice = (n, 0.5)
    return cover


AROUND = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))
Sides = frozenset[tuple[int, int]]  # some of the eight neighbors of a cell


def sides_of(rows: list[list[str]], a: int, b: int, wanted: str) -> Sides:
    """Which neighbors of a cell are ``wanted``."""
    return frozenset((i, j) for i, j in AROUND if 0 <= b + j < len(rows) and 0 <= a + i < len(rows[0]) and rows[b + j][a + i] == wanted)


def away(u: int, v: int, n: int, sides: Sides) -> tuple[int, tuple[int, int]]:
    """Whole pixels from a pixel of a cell to the nearest of the neighbors in ``sides``, and which one it is."""
    def reach(place, way):
        return n - place if way > 0 else place + 1 if way < 0 else 0
    return min(((max(reach(u, i), reach(v, j)), (i, j)) for i, j in sides), default=(n, (0, 0)))


def squared(cover: Callable[[float, float], float], sharp: float = 3.0) -> Callable[[float, float], float]:
    """The same border with straight sides and square corners, for things people build."""
    n, shift = cover.lattice
    full = 0.5 * n / sharp

    def snap(value):
        t = value / n - shift
        cell = math.floor(t)
        return (cell + shift + min(1, max(0, 0.5 + (t - cell - 0.5) * sharp))) * n

    def built(x, y):
        near = cover(snap(x), snap(y)) / sharp
        return near if abs(near) < full - 0.01 else math.copysign(max(full, abs(cover(x, y))), near)
    return built


def splat(grid: list[float], dom: Domain, x: float, y: float, r: float, squash: float = 1.0) -> None:
    """Join a disc to a signed-distance grid."""
    halo = r + 5
    for py in range(max(0, math.floor(y - halo)), min(dom.h, math.ceil(y + halo))):
        for px in range(max(0, math.floor(x - halo)), min(dom.w, math.ceil(x + halo))):
            value = r - math.hypot(px + 0.5 - x, (py + 0.5 - y) / squash)
            if value > grid[py * dom.w + px]:
                grid[py * dom.w + px] = value


def region(dom: Domain, cover: Callable[[float, float], float], edge: Edge, salt: int, stray: bool = True) -> list[float]:
    """Signed distance to the uneven border: positive inside the upper ground."""
    size = max(0.45, min(1.0, dom.period / 32)) if dom.period else 1.0  # small tiles need finer lobes
    wobble, reach = edge.wobble * size, edge.radius[1] * size + 0.5
    core = edge.radius[0] * size * 0.8

    def slow(x, y):
        depth = cover(x, y)
        if abs(depth) > 13 + wobble:  # far from any border: the wobble cannot matter
            return depth
        return depth + 2 * wobble * (dom.noise(x, y, 11 * size + 2, salt + 1) - 0.5)
    whole = dom.period and all(cover(x, y) > 0 for x in (0, dom.w) for y in (0, dom.h))
    empty = dom.period and all(cover(x, y) < 0 for x in (0, dom.w) for y in (0, dom.h))
    if whole or empty:
        return [FAR if whole else -FAR] * (dom.w * dom.h)
    grid = [slow(x + 0.5, y + 0.5) - core for y in range(dom.h) for x in range(dom.w)]
    if not edge.radius[1]:
        return grid
    for x, y, luck, _ in dom.sites(edge.gap * size, salt, reach):
        depth = slow(*dom.lock(x, y, reach))
        r = (edge.radius[0] + (edge.radius[1] - edge.radius[0]) * luck(3)) * size
        if depth > r + 14:
            continue
        if depth > -0.4 * r:
            splat(grid, dom, x, y, r)
        elif depth > -9 * size and stray and luck(4) < edge.stray:  # a loose clump that broke away
            splat(grid, dom, x, y, max(1.4, r * 0.5))
    return grid


def tidy(tones: list, w: int, h: int, keep=frozenset()) -> None:
    """Give each lone pixel the color of its surroundings. The outer ring is left alone so tiles still meet."""
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            i = y * w + x
            near = [tones[i - 1], tones[i + 1], tones[i - w], tones[i + w]]
            if tones[i] in near or tones[i] in keep:
                continue
            if any(tones[i + d] == tones[i] for d in (-w - 1, 1 - w, w - 1, w + 1)):
                continue
            tones[i] = max(near, key=near.count)
