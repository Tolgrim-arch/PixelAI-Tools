"""Tilled earth: one ridge of loose clods for each row of crops, with a furrow between them, dry or just watered.

A field is the background of its crops, so it is darker than the path, close in its tones and calm. The
furrows run from side to side, because a plant that grows upward then crosses them and stands out. A ridge
is made of clods that touch each other: with straight lines in their place, earth turns into boards.
Watering changes the tones and nothing else. The same clods lie in the same place, only darker.
"""

from __future__ import annotations

import math

from pixelai.color import RGBA
from pixelai.terrain import Domain, Edge, _hash2d, squared
from pixelai.turf import of, sow

RIDGE = 16  # rows from one furrow to the next, the height of a cell: every row of plants has a ridge of its own
STEP = 6.2  # from one clod to the next
LANES = ((0.24, 2.6, 0.70), (0.49, 3.4, 0.16), (0.73, 2.7, 0.0))  # clods across a ridge: place, half height, chance of sun on top
_CRUMBS = (("m",), ("mm",), ("l",), ("ll",), ("m.", ".m"))
_FINDS = ((".s", "sd"), ("s",), ("h.", ".h"), ("hh.",))  # a pebble or a bit of straw


def _ridge(dom: Domain) -> tuple[int, float]:
    """How many ridges close on a tile (0 on a map, which has no end) and how tall they are."""
    return dom._grid(RIDGE)


def _clods(dom: Domain, row: int):
    """The clods of one ridge as (x, y, half width, half height, sunny, low). In a tile, those that touch a side are the same in every version and stay plain."""
    count, step = dom._grid(STEP)
    ridges, tall = _ridge(dom)
    for lane, (place, half, sun) in enumerate(LANES):
        for k in range(-2, math.ceil(dom.w / step) + 3):
            inner = bool(count) and 0 <= k < count - lane % 2 and count > 2
            key, line, code = (k % count if count else k) + 1000 * lane, row % ridges if ridges else row, 211 + (7919 * dom.variant if inner else 0)

            def luck(n, key=key, line=line, code=code):
                return _hash2d(key + 57 * n, line + 13 * n, dom.seed * 131 + code)
            x, wide = (k + 0.5 + 0.5 * (lane % 2) + 0.7 * (luck(1) - 0.5)) * step, 3.4 + 2.0 * luck(3)
            if inner:  # it keeps off the sides, which belong to its neighbors too
                wide = min(wide, 0.5 * dom.w - 1)
                x = min(dom.w - wide, max(wide, x))
            yield x, (row + place) * tall + 1.4 * (luck(2) - 0.5), wide, half + 0.9 * luck(4), luck(5) < sun and (inner or not count), lane == 2


def paint_tilled(scene, c: dict[str, RGBA]) -> list[RGBA]:
    dom = scene.dom
    out = [c["dark"]] * (dom.w * dom.h)
    _, tall = _ridge(dom)
    for row in range(-1, math.ceil(dom.h / tall) + 1):
        for x0, y0, rx, ry, sunny, low in _clods(dom, row):
            for y in range(max(0, math.floor(y0 - ry)), min(dom.h, math.ceil(y0 + ry) + 2)):
                for x in range(max(0, math.floor(x0 - rx)), min(dom.w, math.ceil(x0 + rx) + 1)):
                    u, v = (x + 0.5 - x0) / rx, (y + 0.5 - y0) / ry
                    i = y * dom.w + x
                    if u * u + v * v <= 1:
                        lean = v + 0.35 * u
                        out[i] = c["lit" if sunny and lean < -0.42 else "mid" if lean > (0.10 if low else 0.86) else "base"]
                    elif low and v > 0 and u * u + (v - 0.45) ** 2 <= 1 and out[i] == c["dark"]:
                        out[i] = c["deep"]  # the shade that a ridge throws into its furrow
    tones = {"l": c["lit"], "m": c["mid"], "d": c["dark"], "s": c["stone"], "h": c["straw"]}
    sow(scene, out, 5.0, 223, lambda x, y, luck: of(_CRUMBS, luck, 6) if luck(4) < 0.26 else None, tones, inner_only=bool(dom.period), reach=3)
    if scene.rich:
        sow(scene, out, 15.0, 227, lambda x, y, luck: of(_FINDS, luck, 6) if luck(4) < 0.30 else None, tones, margin=3, inner_only=bool(dom.period), reach=3)
    return out


def shape_tilled(dom: Domain, cover, edge: Edge, salt: int) -> list[float]:
    """A bed ends where its cells end, and its side crumbles a little."""
    built = squared(cover)
    return [built(x + 0.5, y + 0.5) + 2.6 * (dom.noise(x, y, 5, salt) - 0.5) for y in range(dom.h) for x in range(dom.w)]
