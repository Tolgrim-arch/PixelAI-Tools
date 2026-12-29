"""The cell that map props are painted on, and the woods, stones and leaves that all of them share.

One wood, one stone and one way of darkening a leaf hold a village together: a fence, a trunk and a
door are the same tree. Add tones here and never inside a prop.
"""

from __future__ import annotations

import math
from typing import Callable, NamedTuple

from pixelai.color import RGBA, parse_color
from pixelai.greenery import foliage_ramp
from pixelai.mood import GLOW
from pixelai.organic import _hash2d, leafy_mass
from pixelai.tone_ramp import material_ramp, shift_family

Paint = dict[tuple[int, int], RGBA]
WOOD = ("#38222d", "#583540", "#7c4c48", "#a06d57", "#d3a87c", "#b08058")  # K darkest, D dark, B base, L lit, C cut, R ring
STONE = ("#4f4658", "#7a7386", "#a59f9f", "#c9c3b4", "#ece9dc")  # 1 darkest to 5 lightest
WHITE, BLUE = parse_color("#f6fbfd"), parse_color("#b3cae6")  # snow and its shade


class Moment(NamedTuple):
    """When a prop is drawn: windows are lit after sunset, flames move along the loop."""

    dark: bool = False
    phase: float = 0.0


class Lamp(NamedTuple):
    """What gives light, inside the cell of a prop: its place, how far it reaches and the color of its light."""

    x: int
    y: int
    radius: int
    tint: str = "warm"


Lamps = list[Lamp]


class Prop(NamedTuple):
    """One kind of map prop. ``draw`` takes a brush, the two colors, the light, the fields of the op and the moment."""

    size: tuple[int, int]
    color: str
    accent: str
    draw: Callable
    foot: tuple[float, float] = (0, 0)  # half width and depth of the dark spot where it touches the ground
    cast: str = "round"  # how its shadow falls: round, star, tower (only its foot counts), box, or none for what lies flat
    builds: tuple[str, ...] = ()  # its versions by name
    wild: int = 1  # how many of them the seed picks from when no build is given; 1 is always the first
    place: str = "stands"  # or "lies" flat under everything else, or "hangs" on the front of a wall
    moves: bool = False  # it has a flame, which ``animate`` moves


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


def pick(b: Brush, drawings):
    return drawings[b.seed % len(drawings)]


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


def gold(color: RGBA = parse_color("#e8b04a")) -> dict[str, RGBA]:
    return dict(zip("oOe", family(("#a8693a", "#e8b04a", "#fbe58c"), 1, color)))


def cloth(color: RGBA, light: str) -> dict[str, RGBA]:
    """Shade, base and light of cloth, glass or crystal."""
    return dict(zip("tun", material_ramp(color, light)[1:4]))


IRON = {"i": parse_color("#353047"), "j": parse_color("#5f5a78")}
FIRE = dict(zip("XYZ", map(parse_color, GLOW)))


def flame(b: Brush, left: int, base: int, wide: int, tall: float, phase: float) -> None:
    """Three tongues that swell in turn, so the last frame meets the first."""
    for x in range(wide):
        side = (x + 0.5 - wide / 2) / (wide / 2 + 0.2)
        top = 0.0
        for k, (mid, width, high) in enumerate(((-0.35, 0.55, 0.684), (0.12, 0.62, 1.0), (0.52, 0.42, 0.579))):
            beat = 1 + 0.18 * math.sin(math.tau * (phase * (1 + k % 2) + 0.31 * k))
            top = max(top, tall * high * beat * max(0.0, 1 - abs(side - mid) / width) ** 0.7)
        for step in range(round(top)):
            share = (step + 1) / top
            b.put(left + x, base - step, FIRE["Z"] if share > 0.72 or abs(side) > 0.72 else FIRE["Y"] if share > 0.36 or abs(side) > 0.40 else FIRE["X"])
