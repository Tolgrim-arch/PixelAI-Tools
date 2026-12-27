"""The cell that map props are painted on, and the woods, stones and leaves that all of them share.

One wood, one stone and one way of darkening a leaf hold a village together: a fence, a trunk and a
door are the same tree. Add tones here and never inside a prop.
"""

from __future__ import annotations

import math

from pixelai.color import RGBA, parse_color
from pixelai.greenery import foliage_ramp
from pixelai.mood import GLOW
from pixelai.organic import _hash2d, leafy_mass
from pixelai.tone_ramp import shift_family

Paint = dict[tuple[int, int], RGBA]
WOOD = ("#38222d", "#583540", "#7c4c48", "#a06d57", "#d3a87c", "#b08058")  # K darkest, D dark, B base, L lit, C cut, R ring
STONE = ("#4f4658", "#7a7386", "#a59f9f", "#c9c3b4", "#ece9dc")  # 1 darkest to 5 lightest


class Brush:
    """A transparent cell. What falls outside of it is lost."""

    def __init__(self, w: int, h: int, seed: int):
        self.w, self.h, self.seed, self.paint = w, h, seed, {}

    def luck(self, a: int, b: int = 0) -> float:
        return _hash2d(a, b, self.seed * 131 + 7)

    def get(self, x: float, y: float) -> RGBA | None:
        return self.paint.get((math.floor(x), math.floor(y)))

    def put(self, x, y, color, only=None):
        x, y = math.floor(x), math.floor(y)
        if 0 <= x < self.w and 0 <= y < self.h and (only is None or self.paint.get((x, y)) in only):
            self.paint[x, y] = color

    def span(self, left, right, y, color, only=None):
        for x in range(math.floor(left + 0.5), math.floor(right + 0.5)):
            self.put(x, y, color, only)

    def rect(self, x, y, w, h, color):
        for row in range(round(h)):
            self.span(x, x + w, y + row, color)

    def polygon(self, points, color, only=None):
        for y in range(math.floor(min(p[1] for p in points)), math.ceil(max(p[1] for p in points)) + 1):
            cuts = []
            for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
                if (ay <= y + 0.5) != (by <= y + 0.5):
                    cuts.append(ax + (y + 0.5 - ay) * (bx - ax) / (by - ay))
            cuts.sort()
            for left, right in zip(cuts[::2], cuts[1::2]):
                self.span(left, right, y, color, only)

    def stamp(self, rows, x, y, tones):
        for dy, row in enumerate(rows):
            for dx, mark in enumerate(row):
                if mark != ".":
                    self.put(x + dx, y + dy, tones[mark])

    def stand(self, rows, tones, lift=0):
        """Stamp a drawing in the middle of the cell, with its feet on the ground line."""
        self.stamp(rows, (self.w - len(rows[0])) // 2, self.h - len(rows) - lift, tones)

    def disc(self, cx, cy, rx, ry, color, only=None):
        for y in range(math.floor(cy - ry), math.ceil(cy + ry) + 1):
            for x in range(math.floor(cx - rx), math.ceil(cx + rx) + 1):
                if ((x + 0.5 - cx) / max(rx, 0.5)) ** 2 + ((y + 0.5 - cy) / max(ry, 0.5)) ** 2 <= 1:
                    self.put(x, y, color, only)

    mass = leafy_mass

    def tidy(self):
        """Give each lone pixel the color around it. One pixel of shade inside a crown is a hole, not a leaf."""
        for (x, y), color in list(self.paint.items()):
            near = [self.paint.get((x + a, y + b)) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
            if None in near or color in near or any(self.paint.get((x + a, y + b)) == color for a in (-1, 1) for b in (-1, 1)):
                continue
            self.paint[x, y] = max(near, key=near.count)


def family(tones: tuple[str, ...], lead: int, color: RGBA) -> list[RGBA]:
    """A hand-picked ramp, moved as a whole when ``color`` replaces its leading tone."""
    ramp = [parse_color(tone) for tone in tones]
    return ramp if color[:3] == ramp[lead][:3] else shift_family(ramp, ramp[lead], color)


def greens(color: RGBA, light: str) -> list[RGBA]:
    deep, shade, middle, base, sun = foliage_ramp(color, light)
    return [sun, base, middle, shade, deep]


def woods(color: RGBA, cut: RGBA | None = None) -> dict[str, RGBA]:
    tones = dict(zip("KDBLCR", family(WOOD, 2, color)))
    if cut and cut[:3] != parse_color(WOOD[4])[:3]:
        tones["C"] = cut
    return tones


def stones(color: RGBA) -> dict[str, RGBA]:
    return dict(zip("12345", family(STONE, 3, color)))


def leaves(color: RGBA, light: str) -> dict[str, RGBA]:
    return dict(zip("ygmsv", greens(color, light)))


IRON = {"i": parse_color("#353047"), "j": parse_color("#5f5a78")}
FIRE = dict(zip("XYZ", map(parse_color, GLOW)))
