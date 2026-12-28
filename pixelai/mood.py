"""The same drawing at another hour: every color moves together, so a set stays a set.

Mark Ferrari painted a scene once and gave it the hours and the weather with other palettes.
This module does that to any finished picture. Each color goes to one new color, so nothing is
drawn again, no gradient appears and the number of colors never grows.

A light has a color and leaves a shade of the opposite temperature. Light tones take the first,
dark tones the second, and the middle keeps enough of its own hue to say what it is made of.
Lamps are pools of light with hard steps, warm (fire) or cool (crystals) in the middle and closer to the night at each step.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math
from typing import Any, Iterable

from pixelai.color import RGBA, _srgb_to_linear, gray_from_relative_y, parse_color
from pixelai.tone_ramp import _from_oklch, shared_colors, to_oklab, to_oklch

Lab = tuple[float, float, float]


@dataclass(frozen=True)
class Mood:
    key: str  # color of the light
    shade: str  # color of what the light does not reach
    force: float  # how much both of them tint a surface
    reach: tuple[float, float]  # lightness where the shade ends and where the light is complete
    span: tuple[float, float]  # the darkest and the lightest tone that this hour allows
    gamma: float  # over 1 sinks the middle tones, under 1 lifts them
    color: float  # share of its own color that a surface keeps
    pull: float  # color added to everything, which is what ties the picture together
    cap: float  # chroma from which color is held back, so nothing turns into neon
    words: str  # how people ask for it, without accents
    lamps: float = 0.0  # how much a lamp changes what it lights: nothing at noon, everything at night
    sun: tuple[float, float] = (0.0, 0.0)  # where a cast shadow falls, in pixels, for something 16 tall


MOODS = {
    "dawn": Mood("#ffdccf", "#a3a8de", 0.62, (0.35, 0.92), (0.32, 0.95), 0.95, 0.76, 0.016, 0.110,
                 "amanecer alba dawn sunrise aurora madrugada", sun=(-9, 2)),
    "noon": Mood("#ffffff", "#ffffff", 0.0, (0.0, 1.0), (0.0, 1.0), 1.0, 1.0, 0.0, 1.0,
                 "mediodia dia noon day daylight soleado sunny", sun=(3, 2)),
    "sunset": Mood("#ffc58a", "#7468b6", 0.70, (0.36, 0.86), (0.17, 0.93), 1.10, 0.88, 0.020, 0.120,
                   "atardecer ocaso sunset tarde", 0.25, (10, 2)),
    "dusk": Mood("#d9a2c4", "#4d5fae", 0.72, (0.55, 0.97), (0.17, 0.72), 1.05, 0.64, 0.022, 0.090,
                 "anochecer crepusculo dusk twilight", 0.7),
    "night": Mood("#9cc4f2", "#34489a", 0.80, (0.40, 0.97), (0.14, 0.63), 1.08, 0.58, 0.034, 0.092,
                  "noche nocturno nocturna night midnight medianoche luna moonlight", 1.0),
    "overcast": Mood("#dfe6ec", "#8796b4", 0.80, (0.30, 0.92), (0.22, 0.84), 1.0, 0.66, 0.010, 0.120,
                     "nublado lluvia lluvioso lluviosa overcast cloudy rain rainy tormenta storm", 0.3),
    "fog": Mood("#e8eef0", "#b9c6d2", 0.80, (0.30, 0.92), (0.46, 0.92), 0.90, 0.44, 0.012, 0.065,
                "niebla neblina bruma fog foggy mist misty haze", 0.35),
    "cave": Mood("#a9b0cc", "#413f78", 0.75, (0.40, 0.95), (0.13, 0.52), 1.12, 0.42, 0.022, 0.065,
                 "cueva caverna cripta cave cavern crypt underground subterraneo subterranea", 1.0),
    "hearth": Mood("#ffcf95", "#6d4a78", 0.72, (0.25, 0.85), (0.15, 0.86), 1.12, 0.80, 0.024, 0.105,
                   "chimenea taberna hogar hearth tavern candlelight fireside velas", 0.4),
    "deep": Mood("#a6f0e2", "#2b5c9c", 0.85, (0.35, 0.95), (0.17, 0.78), 1.02, 0.60, 0.040, 0.105,
                 "submarino submarina underwater undersea profundidades"),
}
WORDS = {word: name for name, mood in MOODS.items() for word in mood.words.split()}
HOURS = ("dawn", "noon", "sunset", "dusk", "night")
# What a lamp does to the things it lights. It is a mood of its own, seen only inside the pool.
LAMPS = {"warm": Mood("#ffcf8e", "#7b4f78", 0.78, (0.20, 0.78), (0.15, 0.84), 1.05, 0.78, 0.022, 0.095, "fire"),
         "cool": Mood("#9ff0ea", "#3a5794", 0.80, (0.22, 0.82), (0.15, 0.80), 1.05, 0.66, 0.030, 0.095, "crystal"),
         "ember": Mood("#ff9d62", "#6e3353", 0.82, (0.20, 0.80), (0.14, 0.74), 1.10, 0.74, 0.034, 0.110, "lava")}
RINGS = ((0.45, 3), (0.74, 2), (1.0, 1))  # border of each step of a pool, as a share of its radius, and its level
WARMTH = (0.0, 0.26, 0.60, 1.0)  # how far each level goes from the hour to the lamp
# Colors that give light: flames, windows and lanterns are drawn with these and stay as they are at any hour.
GLOW = ("#fff3c4", "#ffd36b", "#ff9a3d")
LOOKALIKE = 0.02  # OKLab distance under which two tones of one picture are the same tone
OPPOSED = 0.35  # share of a color that a light of the opposite hue takes away
FLAT = 0.78  # a round pool of light seen from above at an angle
UNLIT = (0.22, 0.36)  # lightness under which a lamp changes nothing, and from which it does all it can: the dark inside of a wall gives no light back


def mood_name(name: Any) -> str:
    """The mood called ``name``, by its own name or by any word people use for it."""
    text = str(name).strip().lower()
    text = WORDS.get(text, text)
    if text not in MOODS:
        raise ValueError(f"mood must be one of {', '.join(MOODS)}, not {name!r}")
    return text


_JOINERS = set("a al de del en con por la el durante bajo at by in on with under during the".split())


def split_mood(words: list[str], places: Iterable[str] = ()) -> tuple[list[str], str | None]:
    """Take the hour out of a request: "pueblo al atardecer" is a village, and sunset. A word of ``places`` stays, because a cave is a place first."""
    found = [k for k, word in enumerate(words) if word in WORDS and word not in places]
    if not found:
        return words, None
    rest = list(words)
    for k in reversed(found):  # with the words that joined it: "al", "de", "at"
        first = k
        while first and rest[first - 1] in _JOINERS:
            first -= 1
        del rest[first:k + 1]
    while rest and rest[0] in _JOINERS:  # "noche en el bosque"
        rest.pop(0)
    return rest, WORDS[words[found[0]]]


def _from_lab(light: float, a: float, b: float, alpha: int = 255) -> RGBA:
    return (*_from_oklch(light, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360)[:3], alpha)


def _step(low: float, high: float, value: float) -> float:
    t = max(0.0, min(1.0, (value - low) / (high - low)))
    return t * t * (3 - 2 * t)


@lru_cache(maxsize=64)
def _light(code: str, force: float) -> tuple[float, float, float]:
    """RGB multipliers of a colored light that neither brightens nor darkens a gray."""
    r, g, b = (_srgb_to_linear(channel) for channel in parse_color(code)[:3])
    whole = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return tuple(1 + (channel / whole - 1) * force for channel in (r, g, b))


@lru_cache(maxsize=64)
def _direction(code: str) -> tuple[float, float]:
    _, a, b = to_oklab(parse_color(code))
    size = math.hypot(a, b) or 1.0
    return a / size, b / size


@lru_cache(maxsize=65536)
def _graded(color: RGBA, mood: Mood) -> RGBA:
    level = to_oklch(color)[0]
    near = _step(*mood.reach, level)  # 1 where the light falls, 0 in the shade
    tint = [lit * near + dark * (1 - near) for lit, dark in zip(_light(mood.key, mood.force), _light(mood.shade, mood.force))]
    linear = [_srgb_to_linear(channel) * amount for channel, amount in zip(color[:3], tint)]
    top = max(1.0, *linear)
    seen, a, b = to_oklab((*(gray_from_relative_y(channel / top) for channel in linear), 255))
    dark, bright = mood.span
    # A red roof under a blue moon loses more light than a blue one: half of that difference stays.
    light = dark + (bright - dark) * max(0.0, 0.55 * level + 0.45 * seen) ** mood.gamma
    (lit_a, lit_b), (low_a, low_b) = _direction(mood.key), _direction(mood.shade)
    way_a, way_b = lit_a * near + low_a * (1 - near), lit_b * near + low_b * (1 - near)
    against = min(0.0, a * way_a + b * way_b) * OPPOSED * mood.force  # sand cannot stay yellow under a blue moon: it would end in gray
    a = a * mood.color + (mood.pull - against) * way_a
    b = b * mood.color + (mood.pull - against) * way_b
    chroma = math.hypot(a, b)
    if chroma > mood.cap:
        held = (mood.cap + 0.3 * (chroma - mood.cap)) / chroma
        a, b = a * held, b * held
    return _from_lab(light, a, b, color[3])


def mix(one: RGBA, other: RGBA, share: float) -> RGBA:
    """The color a painter gets between two others: straight across OKLab, so the middle is never muddy."""
    return _from_lab(*(p + (q - p) * share for p, q in zip(to_oklab(one), to_oklab(other))), one[3])


def grade(color: RGBA, name: str, strength: float = 1.0) -> RGBA:
    """One color as it looks at that hour. Transparent pixels stay transparent."""
    mood = MOODS[mood_name(name)]
    if not color[3] or not mood.force or strength <= 0:
        return color
    done = _graded(color, mood)
    return done if strength >= 1 else mix(color, done, strength)


def lamp_levels(w: int, h: int, lamps: Iterable[dict], flat: float = FLAT) -> list[tuple[int, str]]:
    """How much light reaches each pixel, from 3 beside the lamp to 0 outside its pool, and the color of that light."""
    levels = [(0, "warm")] * (w * h)
    for number, lamp in enumerate(lamps):
        cx, cy, reach, tint = lamp["x"] + 0.5, lamp["y"] + 0.5, lamp["r"], lamp.get("tint", "warm")
        for y in range(max(0, math.floor(cy - 1.2 * reach * flat)), min(h, math.ceil(cy + 1.2 * reach * flat))):
            for x in range(max(0, math.floor(cx - 1.2 * reach)), min(w, math.ceil(cx + 1.2 * reach))):
                dx, dy = x + 0.5 - cx, (y + 0.5 - cy) / flat
                turn = math.atan2(dy, dx) + number
                # A few soft lobes: a perfect ellipse belongs to a drawing program, not to a flame.
                far = math.hypot(dx, dy) / reach * (1 + 0.035 * math.sin(5 * turn) + 0.03 * math.sin(9 * turn + 1.7))
                level = next((step for border, step in RINGS if far < border), 0)
                if level > levels[y * w + x][0]:
                    levels[y * w + x] = (level, tint)
    return levels


def read_mood(value: Any) -> dict[str, Any]:
    """The ``mood`` field of a spec, a name or an object, as {hour, strength, keep, lamps, flat}."""
    fields = {"hour": value} if isinstance(value, str) else value
    if not isinstance(fields, dict) or "hour" not in fields:
        raise ValueError('mood must be a name such as "night", or an object such as {"hour": "night", "strength": 0.8}')
    unknown = sorted(set(fields) - {"hour", "strength", "keep", "lamps", "flat"})
    if unknown:
        raise ValueError(f"mood has no field {unknown[0]!r}. Use hour, strength, keep, lamps and flat")
    strength, flat = fields.get("strength", 1.0), fields.get("flat", FLAT)
    if isinstance(strength, bool) or not isinstance(strength, (int, float)) or not 0 <= strength <= 1:
        raise ValueError(f"mood strength must be a number from 0 to 1, not {strength!r}")
    if isinstance(flat, bool) or not isinstance(flat, (int, float)) or not 0.3 <= flat <= 1:
        raise ValueError(f"mood flat must be a number from 0.3 (seen from above) to 1 (seen from the side), not {flat!r}")
    lamps = []
    for lamp in fields.get("lamps", []):
        if not isinstance(lamp, dict) or not all(isinstance(lamp.get(key), (int, float)) and not isinstance(lamp.get(key), bool) for key in "xyr") or lamp["r"] < 4:
            raise ValueError('each lamp of a mood needs x, y and r (4 or more), such as {"x": 120, "y": 80, "r": 40}')
        if lamp.get("tint", "warm") not in LAMPS:
            raise ValueError(f"the tint of a lamp must be one of {', '.join(LAMPS)}, not {lamp['tint']!r}")
        lamps.append(lamp)
    return {"hour": mood_name(fields["hour"]), "strength": float(strength), "keep": list(fields.get("keep", [])), "lamps": lamps, "flat": float(flat)}


def _pool(color: RGBA, light: tuple[int, str], hour: str, strength: float) -> RGBA:
    dark, (level, tint) = grade(color, hour, strength), light
    if not level or not color[3]:
        return dark
    return mix(dark, _graded(color, LAMPS[tint]), WARMTH[level] * MOODS[hour].lamps * strength * _step(*UNLIT, to_oklab(color)[0]))


def light_over(counts: dict[RGBA, int], hour: str, tint: str | None = None) -> tuple[float, float, float]:
    """The light that a game engine multiplies a picture by, from 0 to 1 in each channel, to get ``hour``, or what a lamp of ``tint`` lights at that hour.

    An engine cannot give each color its own answer, so this is the one that misses least over the ``counts`` of the picture.
    """
    pairs = [(color, grade(color, hour) if tint is None else _pool(color, (3, tint), hour, 1.0), count) for color, count in counts.items() if color[3]]
    return tuple(min(1.0, sum(count * day[k] * done[k] for day, done, count in pairs) / max(1, sum(count * day[k] ** 2 for day, _, count in pairs))) for k in range(3))


def kept_colors(value: Any, names=None) -> set[tuple[int, int, int]]:
    """What a mood never changes: the colors that give light, and those that the spec keeps."""
    mood = read_mood(value)
    return {parse_color(code, names)[:3] for code in (*GLOW, *mood["keep"])} if MOODS[mood["hour"]].force else set()


def _shining(frames) -> set[tuple[int, int, int]]:
    """The colors of what gives light in a picture, such as lava. Its op leaves them in ``frame.attachments``."""
    return {tuple(color[:3]) for frame in frames for item in frame.attachments if item.get("type") == "glow" for color in item["colors"]}


def palette_at(colors: Iterable[RGBA], hour: str | None) -> list[RGBA]:
    """A palette at another hour, for a picture that is already drawn at that hour. Lamps, the sun and the moon keep their light."""
    if not hour or not MOODS[hour].force:
        return list(colors)
    return list(dict.fromkeys([grade(color, hour) for color in colors] + [parse_color(code) for code in GLOW]))


def apply_mood(frames, value: Any, palette=None) -> None:
    """Recolor every frame of a sprite, a tileset or a scene in place.

    Ops that draw a lamp or something that shines leave it in ``frame.attachments``, so a village at night is lit without being told where.
    """
    mood = read_mood(value)
    hour, strength = mood["hour"], mood["strength"]
    if not MOODS[hour].force:
        return
    keep = kept_colors(value, palette) | _shining(frames)
    done: list[list[RGBA]] = []
    used: dict[RGBA, int] = {}
    for number, frame in enumerate(frames):
        placed = ({"x": item["at"][0], "y": item["at"][1], "r": item["radius"], "tint": item.get("tint", "warm")} for item in frame.attachments if item.get("type") == "lamp")
        lamps = [*mood["lamps"], *placed] if MOODS[hour].lamps else []
        if len(frames) > 1:  # a flame breathes, and each one in its own time
            lamps = [{**lamp, "r": lamp["r"] * (1 + 0.035 * math.sin(math.tau * (number / len(frames) + 0.37 * k)))} for k, lamp in enumerate(lamps)]
        levels = lamp_levels(frame.width, frame.height, lamps, mood["flat"]) if lamps else [(0, "warm")] * len(frame.pixels)
        table = {pair: pair[0] if pair[0][:3] in keep else _pool(*pair, hour, strength) for pair in set(zip(frame.pixels, levels))}
        done.append([table[pair] for pair in zip(frame.pixels, levels)])
        for color in done[-1]:
            used[color] = used.get(color, 0) + 1
    # At night two tones often become one. Keeping both would only spend colors that nobody sees.
    same = shared_colors({color: count for color, count in used.items() if color[3] == 255 and color[:3] not in keep}, LOOKALIKE)
    for frame, pixels in zip(frames, done):
        frame.pixels = [same.get(color, color) for color in pixels]
