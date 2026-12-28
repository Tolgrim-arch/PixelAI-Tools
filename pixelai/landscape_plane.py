"""The surface that landscape shapes are painted on: a transparent layer that closes on itself from left to right."""

from __future__ import annotations

import math

from pixelai.color import RGBA
from pixelai.organic import _hash2d, leafy_mass
from pixelai.terrain import Domain

Tones = tuple[RGBA, ...]  # deep, shade, base, lit, sun
Line = list[float]  # one height per column


class Plane:
    """A transparent layer as wide as the picture. Whatever leaves by one side comes back by the other."""

    def __init__(self, w: int, h: int, seed: int, salt: int):
        self.w, self.h, self.seed, self.salt = w, h, seed, salt
        self.px: dict[tuple[int, int], RGBA] = {}
        self.dom = Domain(w, h, seed * 7 + salt, period=w)

    def recolored(self, table: dict[RGBA, RGBA]) -> Plane:
        """A copy with other colors."""
        copy = Plane(self.w, self.h, self.seed, self.salt)
        copy.px = {spot: table.get(color, color) for spot, color in self.px.items()}
        return copy

    def luck(self, a: int, b: int = 0) -> float:
        return _hash2d(a, b, self.seed * 977 + self.salt)

    def noise(self, x: float, gap: float, salt: int, y: float = 0.5) -> float:
        return self.dom.noise(x, y, gap, salt)

    def get(self, x: float, y: float) -> RGBA | None:
        return self.px.get((math.floor(x) % self.w, math.floor(y)))

    def put(self, x: float, y: float, color: RGBA, only=None) -> None:
        spot = math.floor(x) % self.w, math.floor(y)
        if 0 <= spot[1] < self.h and (only is None or self.px.get(spot) in only):
            self.px[spot] = color

    def span(self, left: float, right: float, y: float, color: RGBA, only=None) -> None:
        for x in range(math.floor(left + 0.5), math.floor(right + 0.5)):
            self.put(x, y, color, only)

    def disc(self, cx: float, cy: float, rx: float, ry: float, color: RGBA, only=None, floor: float | None = None) -> None:
        for y in range(math.floor(cy - ry), math.ceil(cy + ry) + 1):
            inside = 1 - ((y + 0.5 - cy) / max(ry, 0.5)) ** 2
            if inside > 0 and (floor is None or y <= floor):
                half = rx * math.sqrt(inside)
                self.span(cx - half, cx + half, y, color, only)

    mass = leafy_mass

    def pixels(self) -> list[RGBA | None]:
        """Row by row, with None where the plane is empty."""
        out: list[RGBA | None] = [None] * (self.w * self.h)
        for (x, y), color in self.px.items():
            out[y * self.w + x] = color
        return out

    def crest(self, level: float, rise: float, gap: float, salt: int, rough: float = 0.3) -> Line:
        """A skyline around ``level`` that climbs up to ``rise`` above it."""
        return [level - rise * ((1 - rough) * self.noise(x, gap, salt) + rough * self.noise(x, gap / 2.6, salt + 1)) for x in range(self.w)]

    def tidy(self) -> None:
        """Give each lone pixel the color around it."""
        for (x, y), color in list(self.px.items()):
            near = [self.px.get(((x + a) % self.w, y + b)) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
            if color in near or None in near:
                continue
            if any(self.px.get(((x + a) % self.w, y + b)) == color for a in (-1, 1) for b in (-1, 1)):
                continue
            self.px[x, y] = max(near, key=near.count)
