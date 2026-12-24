"""Join two or more grounds: one Wang tile, a whole atlas, or a map painted in one piece."""

from __future__ import annotations

from pixelai.color import RGBA
from pixelai.ground import GROUNDS, WET, Scene, tones_of
from pixelai.terrain import FAR, PAVED, Domain, Tile, bilinear, cells, region, tidy

CORNERS = ((1, 0, 0), (2, 1, 0), (4, 1, 1), (8, 0, 1))  # bit, x, y of NW, NE, SE, SW
SIZES = (16, 24, 32, 48, 64)
ALTERNATES = 4  # interchangeable versions of each full tile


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


def _outside(rows, name, x, y, n, slack=0.4) -> bool:
    """True when no cell of ``name`` is within reach of a pixel."""
    reach = slack * n
    return all(rows[min(len(rows) - 1, max(0, int((y + b) // n)))][min(len(rows[0]) - 1, max(0, int((x + a) // n)))] != name
               for a in (-reach, 0, reach) for b in (-reach, 0, reach))


def paint_map(rows: list[list[str]], n: int, *, seed=0, phase=0.0, tones=None) -> tuple[list[RGBA], int, int]:
    """A whole map in one piece: marks and stones ignore the cells, so nothing repeats."""
    tones = tones or {}
    tall, wide = len(rows), len(rows[0])
    w, h = wide * n, tall * n
    dom = Domain(w, h, seed)
    names = sorted({name for row in rows for name in row}, key=lambda name: (GROUNDS[name].rank, name))
    far = [FAR] * (w * h)
    if len(names) == 1:
        out = GROUNDS[names[0]].paint(Scene(dom, far, far, phase=phase), tones.get(names[0]) or tones_of(names[0]))
        tidy(out, w, h)
        return out, w, h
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
        grids[name] = shaped
    for i in range(w * h):  # whatever no border claimed belongs to its own cell
        if all(grid[i] <= 0 for grid in grids.values()):
            token = rows[i // w // n][i % w // n]
            if token in grids and max(grid[i] for grid in grids.values()) > -FAR and _outside(rows, names[0], i % w, i // w, n):
                grids[token][i] = 0.5
    out: list[RGBA] = []
    for name in names:
        outside = [-max((grids[other][i] for other in names if place[other] > place[name]), default=-FAR) for i in range(w * h)]
        own = grids.get(name, far)
        below = [other for other in names if place[other] < place[name]]
        touching = [other for other in below if any(rows[y][x] == other and beside(x, y, name) for y in range(tall) for x in range(wide))]
        # Water wins: its bank is the border that needs the extra drawing.
        neighbor = next((other for other in touching if other in WET), touching[0] if touching else "")
        seen = [a > 0 and b > 0 for a, b in zip(own, outside)]
        layer = GROUNDS[name].paint(Scene(dom, own, outside, neighbor, phase, cover=covers.get(name), seen=seen), tones.get(name) or tones_of(name))
        out = layer if not out else [a if v > 0 else b for a, b, v in zip(layer, out, own)]
    tidy(out, w, h)
    return out, w, h
