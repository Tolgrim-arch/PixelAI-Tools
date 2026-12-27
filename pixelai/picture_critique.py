"""Measured critique of a whole picture: a map, a landscape or a battle background.

A sprite stands on transparency and has its own measures (critique.py). A picture has no outline and no empty canvas, so
it is asked what docs/color-and-light.md asks before delivery: values, pure color, shadows with a hue, a calm part, pixels
with a job and colors that repeat. The limits lie between finished scenes and the same scenes broken on purpose, as
tests/test_picture_critique.py does again. They cannot tell whether a place is worth visiting.
"""

from __future__ import annotations

from collections import Counter
from functools import cached_property
import math
from typing import Any, Iterable, NamedTuple

from pixelai.canvas import Canvas
from pixelai.color import RGBA
from pixelai.tone_ramp import to_oklab

LEAST = 96  # smaller pictures are tiles or props
CELL = 16  # the piece of a picture that is called calm or noisy
CALM = 0.02  # mean OKLab step between neighbors in a calm cell
PURE = 0.65  # saturation times value from which a color shouts
GRAY = 0.02  # OKLab chroma under which nobody can name the hue
TWIN = 0.02  # OKLab distance under which two colors are one, in a picture that uses at least FULL of the values
FULL = 0.35


class Finding(NamedTuple):
    """The value of a measure, the colors to blame and where it is worst, as [x, y, width, height]."""

    value: float
    colors: list[RGBA] = []
    area: list[int] | None = None


class Limit(NamedTuple):
    side: str  # "min" or "max"
    value: float
    problem: str  # {value} is the measure and {colors} the ones to blame
    fix: str


LIMITS = {
    "value_range": Limit("min", 0.16, "Light and dark are almost the same: the picture is a gray wash.",
                         "Darken what lies in shadow and lighten what the light hits, or choose an hour with a wide range (noon, sunset). Only fog may stay this flat."),
    "loud_area": Limit("max", 0.20, "{value:.0%} of the picture is pure and bright at once ({colors}), so nothing can stand out.",
                       "Mute or darken the large areas. Keep pure color for the one thing that the player must see."),
    "gray_shadow": Limit("max", 0.50, "The darkest tones have no hue ({colors}): the shadows look dirty.",
                         "Turn them to the hue opposite to the light, violet or blue by day. An hour in \"mood\" does it for the whole picture."),
    "quiet_area": Limit("min", 0.15, "Only {value:.0%} of the picture is calm, so the eye finds no place to rest and no actor will stand out.",
                        "Take marks away from the ground and leave at least a third of it almost empty."),
    "lone_pixels": Limit("max", 0.05, "{value:.0%} of the pixels touch none of their color: it looks like noise.",
                         "Join them in clusters of two or more, or remove them. Gradients, blur and scaling leave them too."),
    "twin_colors": Limit("max", 0.35, "{value:.0%} of the colors have a twin that the eye cannot tell apart (such as {colors}).",
                         "Set \"color_limit\": 64 in the spec, or run pixelai palette share on the finished PNG."),
}


def _loudness(color: RGBA) -> float:
    """Saturation times value, which is the distance between the strongest and the weakest channel."""
    return (max(color[:3]) - min(color[:3])) / 255


def _hexes(colors: Iterable[RGBA]) -> list[str]:
    return ["#%02x%02x%02x" % color[:3] for color in colors]


class Picture:
    """An opaque canvas, with what the measures share worked out once for each color."""

    def __init__(self, canvas: Canvas) -> None:
        self.width, self.height, self.pixels = canvas.width, canvas.height, canvas.pixels
        self.counts = Counter(self.pixels)
        self.labs = {color: to_oklab(color) for color in self.counts}

    def light_at(self, share: float) -> float:
        """Lightness under which that share of the picture lies."""
        left = share * len(self.pixels)
        for color in sorted(self.counts, key=lambda one: self.labs[one][0]):
            left -= self.counts[color]
            if left < 0:
                return self.labs[color][0]
        return max(lab[0] for lab in self.labs.values())

    @cached_property
    def values(self) -> float:
        return self.light_at(0.95) - self.light_at(0.05)


def is_picture(canvas: Canvas) -> bool:
    return min(canvas.width, canvas.height) >= LEAST and all(color[3] == 255 for color in canvas.pixels)


def _share(picture: Picture, colors: Iterable[RGBA]) -> float:
    return sum(picture.counts[color] for color in colors) / len(picture.pixels)


def _most_used(picture: Picture, colors: Iterable[RGBA]) -> list[RGBA]:
    return sorted(colors, key=lambda color: (-picture.counts[color], color))


def _loud(picture: Picture) -> Finding:
    loud = [color for color in picture.counts if _loudness(color) > PURE]
    return Finding(_share(picture, loud), _most_used(picture, loud))


def _gray_shadow(picture: Picture) -> Finding:
    """Share of the darkest fifth that has no hue."""
    edge = picture.light_at(0.20)
    dark = [color for color, lab in picture.labs.items() if lab[0] <= edge]
    gray = [color for color in dark if math.hypot(*picture.labs[color][1:]) < GRAY]
    return Finding(_share(picture, gray) / _share(picture, dark), _most_used(picture, gray))


def _lone(picture: Picture) -> Finding:
    w, pixels = picture.width, picture.pixels
    around = (-1, 1, -w, w, -w - 1, -w + 1, w - 1, w + 1)
    alone = [(x // CELL, y // CELL) for y in range(1, picture.height - 1) for x in range(1, w - 1)
             if all(pixels[y * w + x + step] != pixels[y * w + x] for step in around)]
    if not alone:
        return Finding(0.0)
    cells = Counter(alone)
    column, row = min(cells, key=lambda cell: (-cells[cell], cell))
    return Finding(len(alone) / len(pixels), area=[column * CELL, row * CELL, CELL, CELL])


def _quiet(picture: Picture) -> Finding:
    """Share of cells where neighbors hardly differ."""
    w, pixels, labs, known = picture.width, picture.pixels, picture.labs, {}

    def step(at: int, other: int) -> float:
        pair = pixels[at], pixels[other]
        if pair[0] == pair[1]:
            return 0.0
        if pair not in known:
            known[pair] = math.dist(labs[pair[0]], labs[pair[1]])
        return known[pair]

    cells = [(x, y) for y in range(0, picture.height - CELL + 1, CELL) for x in range(0, w - CELL + 1, CELL)]
    calm = 0
    for left, top in cells:
        rows = [(top + y) * w + left for y in range(CELL)]
        total = sum(step(at, at + 1) for row in rows for at in range(row, row + CELL - 1))
        total += sum(step(at, at + w) for row in rows[:-1] for at in range(row, row + CELL))
        calm += total / (2 * CELL * (CELL - 1)) < CALM
    return Finding(calm / len(cells))


def _twins(picture: Picture) -> Finding:
    """Share of colors with another one that looks the same. A night has few values, so its tones may lie closer."""
    near = TWIN * min(1.0, picture.values / FULL)
    ordered = sorted(picture.labs.items(), key=lambda one: one[1])
    twins, closest = set(), (near, ())
    for at, (color, lab) in enumerate(ordered):
        for other, spot in ordered[at + 1:]:
            if spot[0] - lab[0] >= near:
                break
            apart = math.dist(lab, spot)
            if apart < near:
                twins |= {color, other}
                closest = min(closest, (apart, (color, other)))
    return Finding(len(twins) / len(ordered), list(closest[1]))


MEASURES = {"value_range": lambda picture: Finding(picture.values), "loud_area": _loud, "gray_shadow": _gray_shadow,
            "quiet_area": _quiet, "lone_pixels": _lone, "twin_colors": _twins}


def critique(canvas: Canvas) -> dict[str, Any] | None:
    """Measures plus one entry for each failed limit, with the edit that repairs it. None for what is not a whole picture."""
    if not is_picture(canvas):
        return None
    picture, measures, issues = Picture(canvas), {}, []
    for name, limit in LIMITS.items():
        found = MEASURES[name](picture)
        measures[name] = round(found.value, 3)
        if found.value >= limit.value if limit.side == "min" else found.value <= limit.value:
            continue
        named = _hexes(found.colors[:3])
        issues.append({"measure": name, "value": measures[name], "limit": limit.value,
                       "problem": limit.problem.format(value=found.value, colors=", ".join(named)), "fix": limit.fix,
                       **({"colors": named} if named else {}), **({"area": found.area} if found.area else {})})
    return {"measures": measures, "issues": issues}
