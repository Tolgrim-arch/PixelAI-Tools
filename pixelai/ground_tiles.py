"""Join two or more grounds: one Wang tile, a whole atlas, or a map painted in one piece."""

from __future__ import annotations

from dataclasses import replace
from functools import lru_cache

from pixelai.color import RGBA
from pixelai.ground import GROUNDS, WET, Scene, tones_of
from pixelai.terrain import FAR, PAVED, Domain, Tile, away, bilinear, cells, region, sides_of, tidy
from pixelai.turf import mingle

CORNERS = ((1, 0, 0), (2, 1, 0), (4, 1, 1), (8, 0, 1))  # bit, x, y of NW, NE, SE, SW
SIZES = (16, 24, 32)
ALTERNATES = 4  # interchangeable versions of each full tile
BLOCK = 4  # tiles on each side of a ground that repeats as a whole, which hides its repetition better than loose tiles
TURF = {"grass", "forest", "autumn"}
LOWEST = {name for name, ground in GROUNDS.items() if ground.rank == 0}  # water, lava, a pit: what a kerb can look down on
LEGEND = {"g": "grass", "f": "forest", "a": "autumn", "n": "snow", "s": "sand", "d": "dirt", "w": "water", "~": "sea", "m": "swamp",
          "i": "ice", "v": "lava", "c": "cobble", "p": "pebbles", "l": "slabs", "b": "brick", "k": "flagstones", "o": "pit", "=": "planks",
          "t": "tilled", "T": "watered"}


def corners_of(mask: int) -> Tile:
    return tuple(bool(mask & bit) for bit, _, _ in CORNERS)


def order(first: str, second: str) -> tuple[str, str]:
    """Upper ground first. The one that lies on top in nature gets the uneven border."""
    for name in (first, second):
        if name not in GROUNDS:
            raise ValueError(f"unknown ground {name!r}; choose from {', '.join(GROUNDS)}")
    if first == second:
        raise ValueError("a transition needs two different grounds")
    return (first, second) if GROUNDS[first].rank >= GROUNDS[second].rank else (second, first)


def _soft(name: str) -> bool:
    """Loose clumps suit soil and turf; on water or paving they look like litter."""
    return name not in WET and GROUNDS[name].edge is not PAVED


def _shape(dom, name, cover, salt, stray=True):
    ground = GROUNDS[name]
    if ground.shape:
        return ground.shape(dom, cover, ground.edge, salt)
    return region(dom, cover, ground.edge, salt, stray)


def paint_tile(upper: str, lower: str | None, n: int, mask: int = 15, *, seed=0, variant=0, phase=0.0, tones=None) -> list[RGBA]:
    """One seamless tile. Bits 1, 2, 4 and 8 of ``mask`` are the NW, NE, SE and SW corners of the upper ground."""
    tones = tones or {}
    dom = Domain(n, n, seed, n, variant)
    far = [FAR] * (n * n)
    if lower is None or mask == 15 or mask == 0:
        name = upper if lower is None or mask == 15 else lower
        out = GROUNDS[name].paint(Scene(dom, far, far, phase=phase), tones.get(name) or tones_of(name))
        tidy(out, n, n)
        return out
    cover = bilinear(corners_of(mask), n)
    dom = Domain(n, n, seed, n, 10 + mask + 16 * variant)  # every tile lays its own stones in the middle
    top = _shape(dom, upper, cover, 500, _soft(lower))
    over = GROUNDS[upper].paint(Scene(dom, top, far, lower, phase, cover=cover, plain=True), tones.get(upper) or tones_of(upper))
    down = GROUNDS[lower].paint(Scene(dom, far, [-v for v in top], phase=phase, plain=True), tones.get(lower) or tones_of(lower))
    out = [a if v > 0 else b for a, b, v in zip(over, down, top)]
    tidy(out, n, n)
    return out


def paint_block(name: str, n: int, wide: int = BLOCK, *, seed=0, phase=0.0, tones=None) -> list[RGBA]:
    """``wide`` x ``wide`` tiles of one ground, painted in one piece that closes on itself."""
    side = wide * n
    dom, far = Domain(side, side, seed, side, 1), [FAR] * (side * side)
    out = GROUNDS[name].paint(Scene(dom, far, far, phase=phase), (tones or {}).get(name) or tones_of(name))
    tidy(out, side, side)
    return out


def _outside(rows, name, x, y, n) -> bool:
    """True when no cell of ``name`` is within reach of a pixel."""
    reach = 0.4 * n
    return all(rows[min(len(rows) - 1, max(0, int((y + b) // n)))][min(len(rows[0]) - 1, max(0, int((x + a) // n)))] != name
               for a in (-reach, 0, reach) for b in (-reach, 0, reach))


@lru_cache(maxsize=4)
def _plan(rows: tuple[tuple[str, ...], ...], n: int, seed: int):
    """Borders of a map: for each ground, bottom to top, its distances, its neighbor below and what shows of it."""
    tall, wide = len(rows), len(rows[0])
    w, h = wide * n, tall * n
    dom = Domain(w, h, seed)
    names = sorted({name for row in rows for name in row}, key=lambda name: (GROUNDS[name].rank, name))
    far = [FAR] * (w * h)
    place = {name: k for k, name in enumerate(names)}

    def beside(x, y, name):
        return any(rows[b][a] == name for b in range(max(0, y - 1), min(tall, y + 2)) for a in range(max(0, x - 1), min(wide, x + 2)))
    grids, covers = {}, {}
    for name in names[1:]:
        # A ground also runs a little under the higher ones beside it, so no gap can open between them.
        inside = [[row[x] == name or (place[row[x]] > place[name] and beside(x, y, name)) for x in range(wide)]
                  for y, row in enumerate(rows)]
        covers[name] = cells(inside, n)
        slack = min(7, 0.4 * n)
        own = cells([[token == name for token in row] for row in rows], n)
        shaped = _shape(dom, name, covers[name], 500 + 37 * GROUNDS[name].rank, _soft(names[0]))
        if name != names[-1]:  # but it may not surface away from its own cells
            shaped = [min(v, own(i % w + 0.5, i // w + 0.5) + slack) if v > 0 else v for i, v in enumerate(shaped)]
        grids[name] = _with_kerb(rows, n, name, shaped) if GROUNDS[name].ledge else shaped
    for i in range(w * h if grids else 0):  # whatever no border claimed belongs to its own cell
        if all(grid[i] <= 0 for grid in grids.values()):
            token = rows[i // w // n][i % w // n]
            if token in grids and _outside(rows, names[0], i % w, i // w, n):
                grids[token][i] = 0.5
    layers = []
    for name in names:
        outside = [-max((grids[other][i] for other in names if place[other] > place[name]), default=-FAR) for i in range(w * h)]
        own = grids.get(name, far)
        touching = [other for other in names if place[other] < place[name]
                    and any(rows[y][x] == other and beside(x, y, name) for y in range(tall) for x in range(wide))]
        # Water wins: its bank is the border that needs the extra drawing.
        neighbor = next((other for other in touching if other in WET), touching[0] if touching else "")
        seen = [a > 0 and b > 0 for a, b in zip(own, outside)]
        turf = _turf_under(name, touching, layers) if name in TURF else None
        layers.append((name, Scene(dom, own, outside, neighbor, cover=covers.get(name), seen=seen, turf_below=turf)))
    return layers


def _with_kerb(rows, n: int, name: str, shaped: list[float]) -> list[float]:
    """A floor that people laid fills its cells to the corners, and its kerb lies on the lower ones: the shore of a pool begins where it ends."""
    ledge, w, out = GROUNDS[name].ledge, len(rows[0]) * n, list(shaped)
    for b, row in enumerate(rows):
        for a, other in enumerate(row):
            lower = other in LOWEST
            sides = sides_of(rows, a, b, name) if lower else frozenset()
            for i in ((b * n + v) * w + a * n + u for v in range(n) for u in range(n)) if lower or other == name else ():
                far = away(i % w % n, i // w % n, n, sides)[0] if sides else n
                out[i] = max(0.5, shaped[i]) if other == name else ledge + 0.5 - far if far < n else shaped[i] + ledge
    return out


def _turf_under(name: str, touching: list[str], layers) -> list[bool] | None:
    """Where the ground that shows next to a kind of grass is another kind of grass."""
    if not TURF & set(touching):
        return None
    top = [None] * len(layers[0][1].inside)
    for other, scene in layers:  # from the bottom up, so the last one that covers a pixel is the one that shows
        top = [other if v > 0 else before for v, before in zip(scene.inside, top)]
    return [other in TURF for other in top]


@lru_cache(maxsize=64)
def _still(rows, n, seed, name, tones):
    """Dry ground is the same in every frame of an animated map."""
    scene = next(scene for other, scene in _plan(rows, n, seed) if other == name)
    return GROUNDS[name].paint(scene, dict(tones))


def paint_map(rows: list[list[str]], n: int, *, seed=0, phase=0.0, tones=None) -> tuple[list[RGBA], int, int]:
    """A whole map in one piece: marks and stones ignore the cells, so nothing repeats."""
    fixed = tuple(tuple(row) for row in rows)
    if not any(GROUNDS[name].animated for row in fixed for name in row):
        phase = 0.0  # nothing moves, so every frame of a loop is the same map
    pixels = _map_frame(fixed, n, seed, phase, tuple((name, tuple(colors.items())) for name, colors in sorted((tones or {}).items())))
    return list(pixels), len(rows[0]) * n, len(rows) * n


@lru_cache(maxsize=16)
def _map_frame(fixed, n, seed, phase, own_tones) -> tuple[RGBA, ...]:
    """One frame of a map. Checking a spec renders it several times, so finished frames are kept."""
    tones = {name: dict(colors) for name, colors in own_tones}
    w, h = len(fixed[0]) * n, len(fixed) * n
    out: list[RGBA] = []
    for name, scene in _plan(fixed, n, seed):
        colors = tones.get(name) or tones_of(name)
        layer = (GROUNDS[name].paint(replace(scene, phase=phase), colors) if GROUNDS[name].animated
                 else _still(fixed, n, seed, name, tuple(colors.items())))
        out = list(layer) if not out else [a if v > 0 else b for a, b, v in zip(layer, out, scene.inside)]
        if scene.turf_below:
            mingle(scene, out, colors)
    tidy(out, w, h)
    return tuple(out)
