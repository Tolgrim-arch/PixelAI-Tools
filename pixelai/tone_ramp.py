"""Warm/cool material ramps and the adaptive outline inks shared by every renderer."""

from __future__ import annotations

from collections.abc import Iterable
from functools import lru_cache
import math

from pixelai.color import RGBA

# RGB multipliers preserve local shading. Warm and cool have similar luma.
OUTLINE_RAMPS = {
    "neutral": (0.59, 0.59, 0.59),
    "warm": (0.61, 0.46, 0.40),
    "cool": (0.39, 0.49, 0.64),
}
OUTLINE_MODES = ("classic", *OUTLINE_RAMPS, "ink")
LIGHTS = ("warm", "cool", "neutral")
LEVELS = 6  # deep shadow, shadow, base, light, highlight, glint
TEXTURE_TONES = LEVELS + 1  # joint ink, then the tones of the material
WARM_HUE, COOL_HUE = 85.0, 285.0
SUN_HUE = 104.0  # the yellow that is lightest of all colors: near white, only there is room for a strong one
VIVID = 0.075  # chroma of a light that still has to look yellow; the lights of bread, bone and paper have less
BLUR = 0.07  # OKLab distance under which two tones look like one soft tone at 1x
STEP = 0.08  # OKLab lightness from a color to its first light
WHITE = 0.985
GRAY = 0.045  # chroma under which the main tone of a family has no hue of its own, such as stone and snow
RARE = 0.005  # share of a drawing under which a color is a detail
Oklch = tuple[float, float, float]


def check_outline_mode(tone: str) -> str:
    if tone not in OUTLINE_MODES:
        raise ValueError(f"Unknown outline {tone!r}. Choose from {OUTLINE_MODES}")
    return tone


def outline_ink(touching: list[RGBA], tone: str, lit: bool = False) -> RGBA:
    """Darken the darkest touching surface, so the border follows local color.

    ``ink`` is the near-black, faintly tinted border of commercial icon packs. It
    opens to a dark local color where ``lit`` says the edge faces the light.
    """
    r, g, b = min((54 * c[0] + 183 * c[1] + 19 * c[2], *c[:3]) for c in touching)[1:]
    if tone == "ink":
        return _ink((r, g, b, 255), lit)
    return (*(round(v * f) for v, f in zip((r, g, b), OUTLINE_RAMPS[tone])), 255)


def to_oklab(color: RGBA) -> tuple[float, float, float]:
    """Lightness, green to red and blue to yellow. The distance between two colors is how different they look."""
    r, g, b = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
               for v in (c / 255 for c in color[:3]))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    bb = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s, a, bb


def to_oklch(color: RGBA) -> tuple[float, float, float]:
    """Lightness, chroma and hue in degrees."""
    light, a, b = to_oklab(color)
    return light, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def _linear_rgb(light: float, chroma: float, hue: float) -> tuple[float, float, float]:
    a, b = chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))
    l = (light + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (light - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (light - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def _fits(light: float, chroma: float, hue: float) -> bool:
    return all(-0.0005 <= v <= 1.0005 for v in _linear_rgb(light, chroma, hue))


def _from_oklch(light: float, chroma: float, hue: float) -> RGBA:
    light = max(0.0, min(1.0, light))
    while chroma > 0.002 and not _fits(light, chroma, hue):
        chroma *= 0.94  # leave the gamut by losing color, never by changing hue
    out = []
    for v in _linear_rgb(light, chroma, hue):
        v = max(0.0, min(1.0, v))
        out.append(round(255 * (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055)))
    return (*out, 255)


@lru_cache(maxsize=1024)
def _ink(base: RGBA, lit: bool) -> RGBA:
    level, chroma, hue = to_oklch(base)
    if lit and level > 0.5:
        return _tinted(0.36, min(chroma, 0.09), hue, COOL_HUE, 14)
    return _tinted(0.17, min(0.035, 0.4 * chroma), hue, COOL_HUE, 24)


def _turn(hue: float, target: float, degrees: float) -> float:
    """Rotate toward a warm or cool target along the path painters use."""
    diff = (target - hue + 180) % 360 - 180
    if target == COOL_HUE and 45 <= hue <= 115:
        diff = -120  # gold darkens through orange and red, not through green
    return (hue + max(-degrees, min(degrees, diff))) % 360


def _tinted(light: float, chroma: float, hue: float, target: float | None, degrees: float) -> RGBA:
    if target is None:
        return _from_oklch(light, chroma, hue)
    # Grays have no hue to rotate, and gold or blue rotate alike under both lights:
    # blend in a little of the light's own color as well.
    gray = max(0.4, 1 - chroma / 0.06)
    turned = _turn(hue, target, degrees)
    tint = 0.0016 * degrees * gray
    a = chroma * math.cos(math.radians(turned)) + tint * math.cos(math.radians(target))
    b = chroma * math.sin(math.radians(turned)) + tint * math.sin(math.radians(target))
    return _from_oklch(light, math.hypot(a, b), math.degrees(math.atan2(b, a)))


def lit_tone(base: Oklch, light: float, kept: float, target: float | None, degrees: float) -> RGBA:
    """A tone above its base, with the share of the color that it keeps and its turn to the light.

    A strong yellow or gold has no room up there at its own hue. It turns to the sun before it fades: a banana in the light stays yellow, not cream.
    """
    chroma, hue = base[1] * kept, base[2]
    turned = hue if target is None else _turn(hue, target, degrees)
    if chroma < VIVID or not 60 <= hue <= 125 or _fits(light, 0.85 * chroma, turned):  # a small loss does not show, and a turn does
        return _tinted(light, chroma, hue, target, degrees)
    while turned < SUN_HUE and not _fits(light, chroma, turned):
        turned += 2
    return _from_oklch(light, chroma, turned)


def lit_tones(base: Oklch, target: float | None, steps: Iterable[tuple[float, float, float]]) -> tuple[RGBA, ...]:
    """The lights above a base. A step is its share of the way to white, the share of the color that it keeps and its turn to the light.

    Bread, horn, paper and other pale materials have little room, so their lights used to be too close to be seen. The first step is never smaller
    than ``STEP``, and a later one that would blur into it repeats it: fewer tones, not a white glare.
    """
    level = last = base[0]
    tones: list[RGBA] = []
    for share, kept, turn in steps:
        light = level + (1 - level) * share
        if not tones:
            light = max(level, min(WHITE, max(light, level + STEP)))
        tone = lit_tone(base, light, kept, target, turn)
        if tones and light - last < STEP / 2 and (light <= last or math.dist(to_oklab(tone), to_oklab(tones[-1])) < BLUR):
            tone = tones[-1]
        else:
            last = light
        tones.append(tone)
    return tuple(tones)


@lru_cache(maxsize=512)
def material_ramp(base: RGBA, light: str = "warm", contrast: float = 1.0) -> tuple[RGBA, ...]:
    """Six tones around ``base``. A warm light gives cool shadows, and the reverse."""
    if light not in LIGHTS:
        raise ValueError(f"Unknown light {light!r}. Choose from {LIGHTS}")
    lit, dark = {"warm": (WARM_HUE, COOL_HUE), "cool": (COOL_HUE - 60, 30.0), "neutral": (None, None)}[light]
    level, chroma, hue = own = to_oklch(base)
    lights = lit_tones(own, lit, ((0.24 * contrast, 0.92, 10), (min(0.85, 0.52 * contrast), 0.72, 20)))
    # Shadows lose color as they lose light; saturated darks look like ink stains.
    return (
        _tinted(level * (1 - 0.40 * contrast), chroma * 0.56, hue, dark, 24),
        _tinted(level * (1 - 0.20 * contrast), chroma * 0.78, hue, dark, 12),
        (*base[:3], 255),
        *lights,
        _tinted(max(0.95, to_oklch(lights[-1])[0]), min(chroma, 0.03), hue, lit, 30),
    )


@lru_cache(maxsize=4096)
def in_shade(color: RGBA) -> RGBA:
    """The same surface in a cast shadow under a clear sky: darker, a little cooler, and never gray."""
    level, chroma, hue = to_oklch(color)
    return (*_tinted(level * 0.84, chroma * 0.86, hue, COOL_HUE, 10)[:3], color[3])


def _dyed(light: float, new: RGBA, drift: tuple[float, float]) -> RGBA:
    """A tone of a gray thing in a new color. Lights and darks lose some of it, as in ``material_ramp``, and keep ``drift``, what the hand-picked tone had of its own."""
    level, chroma, hue = to_oklch(new)
    far = (light - level) / max(0.05, 1 - level) if light > level else (light - level) / max(0.05, level)
    color = _tinted(light, chroma * (1 - 0.6 * far if far > 0 else max(0.25, 1 + 1.1 * far)), hue, WARM_HUE if far > 0 else COOL_HUE, 40 * abs(far))
    _, a, b = to_oklab(color)
    a, b = a + drift[0], b + drift[1]
    return _from_oklch(light, math.hypot(a, b), math.degrees(math.atan2(b, a)))


def shift_family(tones: list[RGBA], old: RGBA, new: RGBA) -> list[RGBA]:
    """Move hand-picked tones together so that ``old`` becomes ``new`` and the steps between them survive.

    A gray has no hue to turn: turned with it, the warm light of a stone ended cyan on red bricks. So a gray family is dyed instead.
    """
    level, chroma, hue = to_oklch(old)
    goal, vivid, turn = to_oklch(new)
    gain, moved = min(2.5, vivid / max(0.02, chroma)), []
    _, gray_a, gray_b = to_oklab(old)
    for tone in tones:
        light, color, angle = to_oklch(tone)
        _, a, b = to_oklab(tone)
        light += (goal - level) * (1 - abs(light - level))
        moved.append(_dyed(light, new, ((a - gray_a) / 2, (b - gray_b) / 2)) if chroma < GRAY else _from_oklch(light, color * gain, angle + turn - hue))
    return moved


@lru_cache(maxsize=512)
def texture_ramp(base: RGBA, light: str = "warm") -> tuple[RGBA, ...]:
    """Seven tones for a surface with relief: joint ink, then richer and wider steps than ``material_ramp``.

    Neighboring tones must read as different at native size, so the steps are
    large, and shadows keep their color so a dark joint never looks like dirt.
    """
    if light not in LIGHTS:
        raise ValueError(f"Unknown light {light!r}. Choose from {LIGHTS}")
    lit, dark = {"warm": (WARM_HUE, COOL_HUE), "cool": (COOL_HUE - 60, 30.0), "neutral": (None, None)}[light]
    level, chroma, hue = own = to_oklch(base)
    room = 1 - level
    return (
        *(_tinted(level * k, chroma * c, hue, dark, turn) for k, c, turn in ((0.47, 0.66, 36), (0.62, 0.8, 27), (0.80, 0.93, 14))),
        (*base[:3], 255),
        *(lit_tone(own, level + room * k, c, lit, turn) for k, c, turn in ((0.25, 1.0, 12), (0.50, 0.85, 20), (0.78, 0.5, 26))),
    )


def shared_colors(used: dict[RGBA, int], reach: float = 0.035, rare_reach: float | None = None) -> dict[RGBA, RGBA]:
    """Map rare colors to a common one the eye cannot tell apart, so neighboring materials share a short palette.

    A color that covers less than ``RARE`` of the pixels may join from ``rare_reach``: over a large area the eye sees a smaller change.
    """
    spots = {color: to_oklab(color) for color in used}
    few = RARE * sum(used.values())
    kept: list[RGBA] = []
    same = {}
    for color in sorted(used, key=lambda one: (-used[one], one)):
        near = min(kept, key=lambda one: math.dist(spots[one], spots[color]), default=None)
        if near is not None and math.dist(spots[near], spots[color]) < (rare_reach if rare_reach and used[color] < few else reach):
            same[color] = near
        else:
            kept.append(color)
    return same
