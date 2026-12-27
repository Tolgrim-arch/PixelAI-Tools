"""Grass seen from above at game size: 16px cells first, 32px at most.

Three rules make it read as grass and not as green paint:

* Every tone change is made of whole tufts. A sunny or shaded patch is a crowd
  of small stamps, so its border is blades, never a smooth blob.
* Neighboring tones stay close. The strong contrast is kept for the front edge,
  where the turf ends and shows its thickness.
* A tuft is 3 to 5 pixels in every tile size. A bigger tile holds more grass,
  not bigger grass.
"""

from __future__ import annotations

import math
from typing import Callable

from pixelai.color import RGBA
from pixelai.terrain import FAR, Domain, Edge, _hash2d, region

# m: soft shade, d: shade, l: light, b: base. Rows go from the tips to the root.
_TICKS = (("m.m", ".m."), ("m..", "mm."), ("..m", ".mm"), ("m.m.", ".mm."), ("mm",), ("l.m", ".m."))
_TUFTS = (("l..l", "ml.m", ".mm."), (".l.l", "l.lm", ".mm."), ("l.l", "lmm", ".m."))
_CROWD = ((".x.x.", "xxxxx", ".xxx."), ("x..x", "xx.x", ".xxx"), (".x.x", "xxxx", "xxx."), ("x.x", "xxx", ".x."))
_LIT = tuple(tuple(row.replace("x", "l") for row in stamp) for stamp in _CROWD)
_DARK = tuple(tuple(row.replace("x", "m") for row in stamp) for stamp in _CROWD)
_GLINTS = (("l.l", ".l."), ("l..", "ll."), (".l.l", ".ll."), ("..l", ".ll"))
_ON_LIT = (("b.b", ".b."), ("b..", "bb."), ("..b", ".bb"), ("bb",))  # quiet marks inside a sunny patch
_ON_DARK = (("d.d", ".d."), ("d..", "dd."), ("..d", ".dd"), ("dd",))
# A flower is one light pixel over its stem. Bigger ones look like sparkles; what reads as flowers is the company.
_FLOWERS = (("f", "m"), ("f", "m"), ("f...", "m..f", "...m"), ("..f", "f.m", "m.."), ("c", "m"))


def _rows(dom: Domain, cell: float) -> tuple[float, float]:
    """Lattice (gap, squash) of tufts whose staggered rows close on a tile."""
    if not dom.period:
        return cell, 0.75
    across = dom.period / max(1, round(dom.period / cell))
    down = dom.period / (2 * max(1, round(dom.period / (1.5 * cell))))
    return across, down / across


def sow(scene, out, cell, salt, pick: Callable, tones, *, margin=1.5, inner_only=False, reach=4) -> None:
    """Set tufts on a loose lattice. ``pick(x, y, luck)`` returns the stamp for a spot, or None.

    In a tile, the tufts that cross a side depend only on that side, so both tiles draw the same halves.
    """
    dom = scene.dom
    gap, squash = _rows(dom, cell)
    for x, y, luck, inner in dom.sites(gap, salt, reach, squash, 0.7, stagger=True):
        if inner_only and not inner:
            continue
        rows = pick(x, y, luck)
        if not rows:
            continue
        left, top = round(x - len(rows[0]) / 2), round(y - len(rows) / 2)
        if not dom.period and not (0 <= left <= dom.w - len(rows[0]) and 0 <= top <= dom.h - len(rows)):
            continue  # half a flower at the side of a map is only a stray pixel
        for dy, row in enumerate(rows):
            for dx, mark in enumerate(row):
                px, py = left + dx, top + dy
                if mark != "." and 0 <= px < dom.w and 0 <= py < dom.h:
                    i = py * dom.w + px
                    if scene.inside[i] > margin and scene.outside[i] > 0:
                        out[i] = tones[mark]


def drift(dom: Domain, salt: int, step: int = 4) -> Callable[[float, float], float]:
    """Smooth 0..1 field for patches on a map, read on a tilted grid so no patch follows the cells."""
    def value(x, y):
        u, v = 0.83 * x + 0.70 * y, 0.70 * y - 0.45 * x
        return 0.58 * dom.noise(u, 1.3 * v, 34, salt) + 0.42 * dom.noise(v + 91, u + 17, 13, salt + 1)
    knots = [[value(i * step, j * step) for i in range(dom.w // step + 4)] for j in range(dom.h // step + 4)]

    def at(x, y):  # patches are wide, so a coarse lattice is enough and four times faster
        fx, fy = min(dom.w + step, max(0, x)) / step, min(dom.h + step, max(0, y)) / step
        i, j = int(fx), int(fy)
        u, v = fx - i, fy - j
        top = knots[j][i] * (1 - u) + knots[j][i + 1] * u
        # Its straight pieces would show along a border, so every border also gets small lobes.
        return top + (knots[j + 1][i] * (1 - u) + knots[j + 1][i + 1] * u - top) * v + 0.07 * (dom.noise(x, y, 5.0, salt + 2) - 0.5)
    return at


def shape_turf(dom: Domain, cover, edge: Edge, salt: int) -> list[float]:
    """The border of the turf, with single blades of uneven length along it."""
    grid = region(dom, cover, edge, salt, stray=False)
    if abs(grid[0]) == FAR and grid.count(grid[0]) == len(grid):
        return grid
    period, calm = dom.period, list(grid)
    for x in range(dom.w):
        for y in range(dom.h):
            i = y * dom.w + x
            up, down = calm[max(0, y - 1) * dom.w + x], calm[min(dom.h - 1, y + 1) * dom.w + x]
            if abs(calm[i]) < 3 and abs(up - down) > 0.9:  # blades stand up: only borders that run across show their tips
                u, v = (x % period, y % period) if period else (x, y // 16)
                blade = _hash2d(u // 2 if u % 5 else u, 3 if period else v, dom.seed * 131 + salt + 9)
                grid[i] += 1.6 * blade - 0.8
    return grid


def paint_turf(scene, c: dict[str, RGBA]) -> list[RGBA]:
    dom = scene.dom
    w, h = dom.w, dom.h
    out = [c["base"]] * (w * h)
    tones = {"b": c["base"], "m": c["mid"], "d": c["dark"], "l": c["lit"], "f": c["flower"], "c": c["heart"]}
    if dom.period:
        _tile_marks(scene, out, tones)
    else:
        _map_marks(scene, out, tones)
    _front(scene, out, c)
    return out


def of(options, luck, n):
    return options[int(luck(n) * len(options)) % len(options)]


def _masses(scene, out, tones):
    """Lay the sunny and shaded patches of a map and return both fields: above zero inside a patch."""
    dom = scene.dom
    sun, shade = drift(dom, 11), drift(dom, 23)

    def sunny(x, y):
        return sun(x, y) - 0.61

    def shady(x, y):  # light and shade never touch: plain ground runs between them
        return min(shade(x, y) - 0.62, -sunny(x, y) - 0.10)
    for y in range(dom.h):
        for x in range(dom.w):
            i = y * dom.w + x
            if scene.inside[i] > 2 and scene.outside[i] > 0:
                if sunny(x, y) > 0.035:
                    out[i] = tones["l"]
                elif shady(x, y) > 0.035:
                    out[i] = tones["m"]
    return sunny, shady


def _map_marks(scene, out, tones) -> None:
    life = drift(scene.dom, 47)
    sunny, shady = _masses(scene, out, tones)

    def fringe(field, stamps):  # the heart of a patch is one calm tone; its border thins out tuft by tuft
        return lambda x, y, luck: of(stamps, luck, 6) if 0.055 > field(x, y) > 0.05 * (luck(5) - 0.7) else None
    sow(scene, out, 4.4, 13, fringe(shady, _DARK), tones, margin=2)
    sow(scene, out, 4.4, 17, fringe(sunny, _LIT), tones, margin=2)

    def loose(x, y, luck):
        light, dark = sunny(x, y), shady(x, y)
        if max(light, dark) > 0.02:
            return of(_ON_LIT if light > dark else _ON_DARK, luck, 6) if luck(4) < 0.42 else None
        if max(light, dark) > -0.05 or luck(4) > 0.12 + 0.5 * life(x, y):
            return None
        return of(_TUFTS if luck(7) < 0.22 else _TICKS, luck, 6)
    sow(scene, out, 6.0, 31, loose, tones, margin=2)
    bed = drift(scene.dom, 59)  # flowers grow in company: thick in a few places, none in the rest
    sow(scene, out, 6.4, 41, lambda x, y, luck: of(_FLOWERS, luck, 6) if luck(4) < 5.0 * (bed(x, y) - 0.61) else None,
         tones, margin=3)


def _tile_marks(scene, out, tones) -> None:
    dom = scene.dom
    # What crosses a side is the same in every version, so it is sparse. What lies inside changes with the version.
    sow(scene, out, 5.4, 31, lambda x, y, luck: of(_TICKS, luck, 6) if luck(4) < 0.20 else None, tones)
    sow(scene, out, 5.4, 33, lambda x, y, luck: of(_TICKS, luck, 6) if luck(4) < 0.50 else None, tones, inner_only=True, reach=3)
    if scene.rich:
        n = dom.period
        kind = dom.variant % 3

        def near(x, y, luck):
            return math.hypot(x - n / 2, (y - n / 2) / 0.8) < n * (0.26 + 0.16 * luck(8))
        if kind == 1:
            sow(scene, out, 4.6, 17, lambda x, y, luck: of(_GLINTS, luck, 6) if near(x, y, luck) else None, tones, inner_only=True, reach=3)
        elif kind == 2:
            sow(scene, out, 5.0, 19, lambda x, y, luck: of(_TUFTS, luck, 6) if near(x, y, luck) else None, tones, inner_only=True, reach=3)
        else:
            sow(scene, out, 5.0, 41, lambda x, y, luck: of(_FLOWERS, luck, 6) if near(x, y, luck) and luck(4) < 0.6 else None,
                 tones, inner_only=True, reach=3)


def _front(scene, out, c) -> None:
    """The turf has thickness: blades in shade hang over whatever lies below it, and lit tips rise at the back."""
    dom = scene.dom
    w, h = dom.w, dom.h

    def spot(x, y):
        return min(h - 1, max(0, y)) * w + min(w - 1, max(0, x))

    def gone(x, y):
        return scene.inside[spot(x, y)] <= 0
    for y in range(h):
        for x in range(w):
            i = y * w + x
            if not 0 < scene.inside[i] <= 7:
                continue
            drop = next((k for k in range(1, 5) if gone(x, y + k)), 9)
            long = _hash2d(x % dom.period if dom.period else x, 5, dom.seed * 131 + 71) < 0.45
            if scene.turf_below and drop <= 4 and scene.turf_below[spot(x, y + drop)]:
                if drop == 1 or drop == 2 and long:  # grass against grass has no step, only blades that lean over
                    out[i] = c["mid"]
                continue
            if drop <= 4 and gone(x - 1, y) and gone(x + 1, y):  # a lone blade stays thin and dark
                out[i] = c["dark"]
            elif drop == 1:
                out[i] = c["deep"]
            elif drop == 2 or drop == 3 and long:
                out[i] = c["dark"]
            elif drop == 3 or drop == 4 and long:
                out[i] = c["mid"]
            elif gone(x, y - 1) and long:
                out[i] = c["lit"]


def mingle(scene, out, c: dict[str, RGBA]) -> None:
    """Where two kinds of grass meet, tufts of the upper one run out into the lower one, fewer the farther they are."""
    dom = scene.dom
    for x, y, luck, _ in dom.sites(4.4, 87, 4, 0.75, 0.8, stagger=True):
        i = min(dom.h - 1, max(0, int(y))) * dom.w + min(dom.w - 1, max(0, int(x)))
        away = -scene.inside[i]
        if not 0 < away < 13 or not scene.turf_below[i] or luck(4) > 0.75 * (1 - away / 13) ** 1.4:
            continue
        rows = of(_CROWD if away < 7 else _TICKS, luck, 6)
        left, top = round(x - len(rows[0]) / 2), round(y - len(rows) / 2)
        if not dom.period and not (0 <= left <= dom.w - len(rows[0]) and 0 <= top <= dom.h - len(rows)):
            continue  # half a flower at the side of a map is only a stray pixel
        for dy, row in enumerate(rows):
            for dx, mark in enumerate(row):
                px, py = left + dx, top + dy
                if mark != "." and 0 <= px < dom.w and 0 <= py < dom.h and scene.turf_below[py * dom.w + px]:
                    out[py * dom.w + px] = c["mid" if dy == len(rows) - 1 else "base"]


_DENTS = (("mm",), (".mm", "m.."), ("mmm",), ("l.", ".l"))


def paint_snow(scene, c: dict[str, RGBA]) -> list[RGBA]:
    """Snow is smooth: soft drifts with whole borders, a few dents, and a thin blue front."""
    dom = scene.dom
    out = [c["base"]] * (dom.w * dom.h)
    tones = {"m": c["mid"], "l": c["lit"]}
    if not dom.period:
        _masses(scene, out, tones)
    chance = 0.30 if scene.rich else 0.12
    sow(scene, out, 8.0, 31, lambda x, y, luck: of(_DENTS, luck, 6) if luck(4) < chance else None, tones, margin=3,
         inner_only=bool(dom.period), reach=3)
    for y in range(dom.h):
        for x in range(dom.w):
            i = y * dom.w + x
            if scene.inside[i] > 0:
                if scene.under(scene.inside, x, y, 1) <= 0:
                    out[i] = c["deep"]
                elif scene.under(scene.inside, x, y, 2) <= 0:
                    out[i] = c["dark"]
    return out
