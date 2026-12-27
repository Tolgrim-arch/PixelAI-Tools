"""The picture while a landscape is being built: planes, each with its distance, and tones that already have its air."""

from __future__ import annotations

from dataclasses import dataclass

from pixelai.color import RGBA, parse_color
from pixelai.landscape_plane import Line, Plane, Tones
from pixelai.landscape_sky import AIRS, paint_clouds, paint_sky, sun_of
from pixelai.mood import grade, mix

FLOOR = 0.155  # share of the picture that the ground takes when nobody asks for more
# Five tones per material at noon, dark to light. Shades turn toward blue and lights toward yellow.
MATERIALS = {
    "grass": ("#1e4a40", "#2f6f47", "#569a47", "#8dbd4f", "#cbdc6a"),
    "dry_grass": ("#6b3f3a", "#96603c", "#c28f45", "#dfb95c", "#f3dd8d"),
    "pine": ("#15343d", "#1e4f4a", "#2f7050", "#549659", "#93bb68"),
    "leaf": ("#1b4240", "#2b6447", "#4b8c49", "#7fb350", "#bcd566"),
    "autumn": ("#5a2b3c", "#8f3f38", "#c8643a", "#e79a48", "#f7cd6c"),
    "frost": ("#456585", "#6890ae", "#94b9d0", "#c6dfee", "#f6fbff"),
    "rock": ("#3b3b58", "#57567a", "#7c7a92", "#a9a5ab", "#d8d2c4"),
    "red_rock": ("#5b2d42", "#87413f", "#b8624a", "#dc8f5f", "#f3bd84"),
    "snow": ("#5470a2", "#86a5cd", "#b5cde6", "#dfeaf5", "#ffffff"),
    "sand": ("#8a5240", "#b87650", "#dba066", "#f0c585", "#fbe3ac"),
    "beach": ("#9c6b57", "#c99a72", "#eccb98", "#f8e4b8", "#fff6dc"),
    "wood": ("#38222d", "#583540", "#7c4c48", "#a06d57", "#d3a87c"),
    "sea": ("#1c4a7d", "#2a6fa3", "#3f97bd", "#73c3d0", "#c4ecdf"),
    "cactus": ("#1c4746", "#2b6a4f", "#4b9156", "#83b761", "#c3d97a"),
}
SOFT = {"snow": 0.6}  # snow takes only part of the color of the hour, or at sunset it turns to sand
SEASONS = {
    "summer": {},
    "autumn": {"leaf": "autumn", "grass": "dry_grass"},
    "winter": {"leaf": "frost", "grass": "snow"},
}


@dataclass(frozen=True)
class Layer:
    name: str
    far: float  # 1 is the sky, 0 is the ground of the game, and below 0 it is between the game and the eye
    plane: Plane
    colors: int  # few per plane, so tones join their own kind before they join another plane

    @property
    def speed(self) -> float:
        """How much it scrolls when the camera moves one pixel."""
        return round((1 - self.far) ** 1.6 if self.far > 0 else 1 - self.far, 2)


class View:
    """What a biome draws on. Heights are shares of the picture over the ground of the game."""

    def __init__(self, w: int, h: int, seed: int, hour: str, season: str, floor: float):
        self.w, self.h, self.seed, self.hour, self.floor = w, h, seed, hour, floor
        self.air, self.swap, self.winter = AIRS[hour], SEASONS[season], season == "winter"
        self.dark, self.clear = bool(self.air.stars), self.air.thick <= 1 and not self.air.stars
        self.haze, self.sky_tones = parse_color(self.air.haze), tuple(parse_color(code) for code in self.air.sky)
        self.sun: tuple[float, float, float] | None = None
        self.layers: list[Layer] = []

    def y(self, up: float) -> float:
        return self.h * (1 - self.floor - up)

    def plane(self, name: str, far: float, colors: int = 6) -> Plane:
        plane = Plane(self.w, self.h, self.seed, 2 * len(self.layers) + 1)
        self.layers.append(Layer(name, far, plane, colors))
        return plane

    def tones(self, material: str, far: float | None = None) -> Tones:
        """The tones of a material in the last plane, or at another distance."""
        far = self.layers[-1].far if far is None else far
        share = 1 - (1 - max(0.0, far)) ** self.air.thick
        name = self.swap.get(material, material)
        return tuple(self.lit(code, share, SOFT.get(name, 1.0)) for code in MATERIALS[name])

    def lit(self, code: str, share: float = 0.0, strength: float = 1.0) -> RGBA:
        """One color at this hour, with some haze over it."""
        return mix(grade(parse_color(code), self.hour, strength), self.haze, share)

    def toward(self, material: str, light: RGBA, share: float) -> Tones:
        """Tones of a plane inside a wood, where distance goes to the light of the clearing and not to the haze."""
        return tuple(mix(tone, light, 0.86 * share) for tone in self.tones(material, 0.0))

    def crest(self, up: float, rise: float, gap: float, salt: int, rough: float = 0.3) -> Line:
        """The skyline of the last plane: ``up`` over the ground, climbing ``rise`` more. ``gap`` is pixels at 320 of width."""
        return self.layers[-1].plane.crest(self.y(up), rise * self.h, gap * self.w / 320, salt, rough)

    def fog(self, up: float, depth: float, steps: tuple[float, float] = (0.30, 0.55)) -> None:
        """Haze gathers at the foot of the last plane, in two steps with a wavy border."""
        plane, known, foot, depth = self.layers[-1].plane, {}, self.y(up), depth * self.h
        for (x, y), color in list(plane.px.items()):
            edge = depth * (0.75 + 0.6 * plane.dom.noise(x, y * 3.0, 26, 31)) if foot - y < 1.35 * depth else 0.0
            level = 0 if foot - y > edge else 1 if foot - y > 0.45 * edge else 2
            if level:
                if (color, level) not in known:
                    known[color, level] = mix(color, self.haze, steps[level - 1])
                plane.px[x, y] = known[color, level]

    def sun_color(self) -> RGBA:
        """The color of light on water: the disc, or the low sky when no disc is in view."""
        return parse_color(self.air.sun) if self.air.sun else self.sky_tones[5]

    def sky(self, up: float, clouds, sun_at: float = 0.27) -> None:
        """Sky down to a horizon ``up`` over the ground. ``clouds``: x, floor, width, height and whether each one is far."""
        scale = (1 - self.floor) / (1 - FLOOR)  # a taller ground pushes the sky up
        placed = [(x, y * scale, wide, tall, far) for x, y, wide, tall, far in clouds]
        self.sun = sun_of(self.air, self.w, self.h, scale, placed, sun_at)
        paint_sky(self.plane("sky", 1.0, 8), self.air, self.y(up), self.sun)
        paint_clouds(self.plane("clouds", 0.80), self.air, placed, scale)
