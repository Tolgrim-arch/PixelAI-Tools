"""Measured critique of a palette, before anything is drawn with it.

Artists who publish palettes agree on what one needs: the whole range of values, tones that can be told apart, few colors
that are pure and bright at once, calm tones that tie the ramps together, and a darker and a lighter partner for every
color. The limits lie between palettes by known artists and careless ones (random, rainbow, web, pastel), as
tests/test_palette_critique.py does again. They cannot tell whether a palette has character: look at the review sheet.
"""

from __future__ import annotations

import math
from typing import Any, Iterable

from pixelai.color import RGBA
from pixelai.mood import mix
from pixelai.picture_critique import Finding, Limit, judged
from pixelai.tone_ramp import material_ramp, to_oklab, to_oklch

TWIN = 0.035  # OKLab distance under which two tones of a sprite read as one
BLACK = 0.15  # lightness under which a tone is only ink: the step from it to the next color is no hole
LOUD_LIGHT, LOUD_CHROMA = 0.62, 0.21
CALM = 0.075  # chroma of a tone that can stand beside any other
STEP, FAMILY = (0.05, 0.30), 0.11  # how much lighter or darker a partner is, and how far its hue and chroma may be
END = 0.12  # lightness next to both ends of the palette, where nobody needs a further partner
FEW, TINY = 8, 6  # colors under which a palette has no room for calm tones and ramps, and up to which its steps must be long
LONG_STEPS = {"value_range": 0.4, "value_gap": 0.4}
LIMITS = {
    "value_range": Limit("min", 0.55, "From its darkest color to its lightest there are only {value:.2f} of lightness: whatever is drawn will be a wash.", "{hint}"),
    "value_gap": Limit("max", 0.26, "Nothing lies between {colors}, {value:.2f} of lightness apart, so ramps have to jump.", "Add a middle tone such as {hint}."),
    "twin_colors": Limit("max", 0.34, "{value:.0%} of the colors have a twin that the eye cannot tell apart, such as {colors}.",
                         "Keep one color of each pair, and give the free place to a tone that is missing."),
    "loud_colors": Limit("max", 0.15, "{value:.0%} of the colors are pure and bright at once ({colors}), so everything shouts.",
                         "Make light tones paler and pure tones darker. Keep one of them, for what emits light."),
    "calm_colors": Limit("min", 0.07, "No color is calm, so large areas will shout and neighbors will fight.",
                         "Add two or three grays that lean to the hue of the shade, such as {hint}."),
    "lone_tones": Limit("max", 0.38, "{value:.0%} of the tones have no darker or lighter partner of their family, such as {colors}: nothing can be shaded with them.",
                        "Build ramps instead of single colors. Around the first one: {hint}."),
}


class Tones:
    """The different colors of a palette with their numbers, from dark to light."""

    def __init__(self, colors: Iterable[RGBA]):
        self.colors = sorted(dict.fromkeys((*color[:3], 255) for color in colors if color[3]), key=lambda color: (to_oklab(color)[0], color))
        if len(self.colors) < 2:
            raise ValueError("A palette has 2 colors or more")
        self.labs = [to_oklab(color) for color in self.colors]
        self.light = [lab[0] for lab in self.labs]
        self.chroma = [math.hypot(*lab[1:]) for lab in self.labs]

    def finding(self, numbers: list[int], hint: str = "") -> Finding:
        """The share of the palette that these colors are."""
        return Finding(len(numbers) / len(self.colors), [self.colors[k] for k in numbers], hint=hint)


def _code(color: RGBA) -> str:
    return "#%02x%02x%02x" % color[:3]


def _value_range(tones: Tones) -> Finding:
    dark, light = tones.light[0], tones.light[-1]
    missing = [*(["a dark tone with a hue, such as #1d1a33"] if dark > 0.32 else []), *(["a light one, such as #fff3df"] if light < 0.86 else [])]
    return Finding(light - dark, [tones.colors[0], tones.colors[-1]], hint=f"Add {' and '.join(missing or ['darker and lighter tones'])}.")


def _value_gap(tones: Tones) -> Finding:
    light = [max(BLACK, value) for value in tones.light]
    k = max(range(1, len(light)), key=lambda one: light[one] - light[one - 1])
    return Finding(light[k] - light[k - 1], tones.colors[k - 1:k + 1], hint=_code(mix(tones.colors[k - 1], tones.colors[k], 0.5)))


def _twins(tones: Tones) -> Finding:
    near = {k: min((math.dist(tones.labs[k], lab), other) for other, lab in enumerate(tones.labs) if other != k) for k in range(len(tones.labs))}
    twins = sorted((k for k in near if near[k][0] < TWIN), key=lambda k: near[k])
    pairs = list(dict.fromkeys(one for k in twins for one in (k, near[k][1])))
    return Finding(len(twins) / len(near), [tones.colors[k] for k in pairs])


def _loud(tones: Tones) -> Finding:
    return tones.finding([k for k, chroma in enumerate(tones.chroma) if chroma > LOUD_CHROMA and tones.light[k] > LOUD_LIGHT])


def _calm(tones: Tones) -> Finding:
    middle = tones.colors[len(tones.colors) // 2]
    grays = [_code(mix(middle, gray, 0.75)) for gray in ((74, 76, 104, 255), (146, 150, 172, 255))]
    return tones.finding([k for k, chroma in enumerate(tones.chroma) if chroma < CALM], hint=" and ".join(grays))


def _has_partner(tones: Tones, k: int, way: int) -> bool:
    return any(STEP[0] <= (lab[0] - tones.light[k]) * way <= STEP[1] and math.dist(lab[1:], tones.labs[k][1:]) <= FAMILY for lab in tones.labs)


def _lone(tones: Tones) -> Finding:
    """Of all partners that a tone needs, one darker and one lighter unless it is an end, the share that is missing."""
    low, high = tones.light[0] + END, tones.light[-1] - END
    needed = [(k, way) for k, value in enumerate(tones.light) for way in (-1, 1) if (value > low if way < 0 else value < high)]
    missing = [k for k, way in needed if not _has_partner(tones, k, way)]
    lone = sorted(dict.fromkeys(missing), key=lambda k: (-missing.count(k), -tones.chroma[k]))
    ramp = [_code(color) for color in material_ramp(tones.colors[lone[0]])[1:5]] if lone else []
    return Finding(len(missing) / max(1, len(needed)), [tones.colors[k] for k in lone], hint=" ".join(ramp))


MEASURES = {"value_range": _value_range, "value_gap": _value_gap, "twin_colors": _twins, "loud_colors": _loud, "calm_colors": _calm, "lone_tones": _lone}
_NEED_ROOM = {"loud_colors", "calm_colors", "lone_tones"}


def _limits_for(count: int) -> dict[str, Limit]:
    """A palette of a few colors gives up some things on purpose."""
    found = {name: limit for name, limit in LIMITS.items() if count >= FEW or name not in _NEED_ROOM}
    return found if count > TINY else {**found, **{name: found[name]._replace(value=value) for name, value in LONG_STEPS.items()}}


def critique(colors: Iterable[RGBA]) -> dict[str, Any]:
    """Measures plus one entry for each failed limit, with the edit that repairs it."""
    tones = Tones(colors)
    limits = _limits_for(len(tones.colors))
    return judged(limits, {name: MEASURES[name](tones) for name in limits})
