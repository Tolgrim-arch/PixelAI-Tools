"""Hand-placed pixels by tone: the way to draw an item at 16x16.

Shapes scaled down to 16 pixels round to lumps, so a small sprite is typed pixel
by pixel. Each letter names a tone of a material, never a color: the recipe can
be recolored, and every material keeps the same hue-shifted steps.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from pixelai.canvas import Canvas
from pixelai.color import RGBA, parse_color
from pixelai.tone_ramp import COOL_HUE, LIGHTS, WARM_HUE, _tinted, lit_levels, to_oklch

TONES = 5  # deep shadow, shadow, base, light, glint
KEYS = ("12345", "abcde", "vwxyz", "ABCDE", "VWXYZ")  # one set per color, in order
INK, EMPTY = "#", ". "


@lru_cache(maxsize=512)
def small_ramp(base: RGBA, light: str = "warm") -> tuple[RGBA, ...]:
    """Five tones with wide steps: at this size a tone that is only a little different is lost."""
    if light not in LIGHTS:
        raise ValueError(f"Unknown light {light!r}. Choose from {LIGHTS}")
    lit, dark = {"warm": (WARM_HUE, COOL_HUE), "cool": (COOL_HUE - 60, 30.0), "neutral": (None, None)}[light]
    level, chroma, hue = to_oklch(base)
    first, glint = lit_levels(level, 0.36, 0.76)
    return (
        _tinted(level * 0.56, chroma * 0.72, hue, dark, 38),
        _tinted(level * 0.77, chroma * 0.92, hue, dark, 20),
        (*base[:3], 255),
        _tinted(first, chroma * 0.92, hue, lit, 14),
        _tinted(glint, chroma * 0.5, hue, lit, 24),
    )


def chosen_tones(name: str, value: Any, palette: dict[str, RGBA]) -> tuple[RGBA, ...] | None:
    """The five tones that an author picked for one color, or None when it is a single color and the engine builds them."""
    if not isinstance(value, (list, tuple)) or not any(isinstance(one, str) for one in value):
        return None
    if len(value) != TONES:
        raise ValueError(f"colors.{name} is one color, or a list of {TONES} tones from dark to light; it has {len(value)}")
    return tuple(parse_color(one, palette) for one in value)


def tone_keys(op: dict[str, Any]) -> dict[str, str]:
    """The five characters of each color, dark to light."""
    colors, given = op["colors"], op.get("tones", {})
    unknown = sorted(set(given) - set(colors))
    if unknown:
        raise ValueError(f"tone_rows: tones names {', '.join(unknown)}, which is not in colors")
    free = [keys for keys in KEYS if keys not in given.values()]
    keys = {name: given.get(name) or (free.pop(0) if free else "") for name in colors}
    for name, text in keys.items():
        if len(text) != TONES:
            raise ValueError(f"tone_rows: color {name!r} needs {TONES} characters in tones, dark to light, such as {KEYS[0]!r}")
    letters = "".join(keys.values())
    if len(set(letters)) < len(letters) or set(letters) & set(INK + EMPTY):
        raise ValueError(f"tone_rows: every tone needs its own character, and {INK!r}, '.' and space are taken")
    return keys


def check_rows(op: dict[str, Any], width: int, height: int) -> dict[str, tuple[str, int]]:
    """Return character -> (color name, tone), or say which row and column to fix."""
    rows = op.get("rows")
    if not isinstance(rows, list) or not rows or not all(isinstance(row, str) for row in rows):
        raise ValueError("tone_rows requires 'rows', a list of strings with one character per pixel")
    if not isinstance(op.get("colors"), dict) or not op["colors"]:
        raise ValueError("tone_rows requires 'colors', such as {\"blade\": \"#8f9bb0\"}")
    names = {letter: (name, tone) for name, keys in tone_keys(op).items() for tone, letter in enumerate(keys)}
    wide = max(map(len, rows))
    for index, row in enumerate(rows):
        if len(row) != wide:
            raise ValueError(f"tone_rows: rows[{index}] has {len(row)} characters and the longest row has {wide}; "
                             "pad it with '.' so that columns line up")
        for column, letter in enumerate(row):
            if letter not in names and letter not in INK + EMPTY:
                raise ValueError(f"tone_rows: rows[{index}][{column}] is {letter!r}; use '.', {INK!r} or one of {' '.join(tone_keys(op).values())}")
    if wide > width or len(rows) > height:
        raise ValueError(f"tone_rows: the drawing is {wide}x{len(rows)} and does not fit {width}x{height}; redraw it smaller, do not scale it")
    return names


def draw_tone_rows(canvas: Canvas, palette: dict[str, RGBA], op: dict[str, Any]) -> None:
    names = check_rows(op, canvas.width, canvas.height)
    rows, light = op["rows"], op.get("light", "warm")
    left = int(op["x"]) if "x" in op else (canvas.width - len(rows[0])) // 2
    top = int(op["y"]) if "y" in op else (canvas.height - len(rows)) // 2
    ramps = {name: chosen_tones(name, value, palette) or small_ramp(parse_color(value, palette), light) for name, value in op["colors"].items()}
    ink = _ink_of(ramps, rows, names)
    for y, row in enumerate(rows):
        for x, letter in enumerate(row):
            if letter in names:
                name, tone = names[letter]
                canvas.set_pixel(left + x, top + y, ramps[name][tone])
            elif letter == INK:
                canvas.set_pixel(left + x, top + y, ink)
    if "grip" in op:
        canvas.attachments.append({"type": "item", "grip": [left + int(op["grip"][0]), top + int(op["grip"][1])]})


def _ink_of(ramps, rows, names) -> RGBA:
    """Holes and eyes take a near-black tint of the main color, so they match the border."""
    text = "".join(rows)
    main = max(ramps, key=lambda name: sum(text.count(letter) for letter, (one, _) in names.items() if one == name))
    _, chroma, hue = to_oklch(ramps[main][2])
    return _tinted(0.2, min(0.035, 0.4 * chroma), hue, COOL_HUE, 24)
