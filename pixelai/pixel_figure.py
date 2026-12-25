"""The ``pixel_figure`` op: a 16x16 character written as rows of letters.

At this size every pixel is a decision, so nothing is scaled or traced. The rows
hold the body (14x14 or less); the op colors it from material ramps and closes it
with one line of dark ink tinted by the material it borders.
"""

from __future__ import annotations

import re

from pixelai.cel_parts import STYLES, ink_tones, luma
from pixelai.color import parse_color
from pixelai.face import hair_ramp

LIMIT = 32
IDLES = ("breathe", "hover")
_TONE = re.compile(r"(.+?)([+-][12])?$")


def check_rows(rows, letters):
    if not isinstance(rows, list) or not rows or not all(isinstance(row, str) for row in rows):
        raise ValueError("pixel_figure requires 'rows': a list of equally long strings, '.' for empty")
    wide = len(rows[0])
    for index, row in enumerate(rows):
        if len(row) != wide:
            raise ValueError(f"pixel_figure row {index} has {len(row)} letters and row 0 has {wide}: {row!r}")
        unknown = set(row) - set(letters) - {"."}
        if unknown:
            raise ValueError(f"pixel_figure row {index} uses {sorted(unknown)[0]!r}, which is not in 'map'")
    if wide > LIMIT - 2 or len(rows) > LIMIT - 2:
        raise ValueError(f"pixel_figure is for sprites up to {LIMIT}x{LIMIT}: at most {LIMIT - 2} rows and columns plus the outline")


def draw_pixel_figure(canvas, x, y, palette, op, frame=0, total=1):
    rows, letters = op.get("rows"), op.get("map", {})
    check_rows(rows, letters)
    style = op.get("style", "cel")
    if style not in STYLES:
        raise ValueError(f"pixel_figure: unknown style {style!r}. Choose from {', '.join(STYLES)}")
    colors, accent, burn = op.get("colors", {}), op.get("accent"), set(op.get("burn", ""))

    def color(name):
        return parse_color(colors.get(name, name), palette)

    dark = ink_tones(color(op.get("tint", "#6a5a8c")))
    paint = {}
    for letter, value in letters.items():
        name, step = _TONE.match(value).groups()
        glow = name == "glow"
        ramp = hair_ramp(color(accent if glow and accent else name))
        tone, ink = ramp[3 + int(step or 0)], ramp[0]
        if style == "ink" and letter in burn:
            tone, ink = hair_ramp(color(accent or "#ff4060"))[3], dark[0]
        elif style == "ink" and not glow:
            base = 0 if luma(ramp[3]) < 70 or name == "skin" else 1 if luma(ramp[3]) < 165 else 2
            tone, ink = dark[max(0, min(3, base + int(step or 0)))], dark[0]
        paint[letter] = tone, color(op["line"]) if op.get("line") and style == "cel" else ink

    beat = 1 if op.get("idle") and total > 1 and frame % total >= total / 2 else 0
    idle = op.get("idle_kind", "breathe")
    if idle not in IDLES:
        raise ValueError(f"pixel_figure: unknown idle_kind {idle!r}. Choose from {', '.join(IDLES)}")
    waist = int(op.get("waist", max(1, len(rows) - 4)))
    left = x + int(op.get("dx", (canvas.width - len(rows[0])) // 2))
    top = y + int(op.get("dy", canvas.height - 1 - len(rows)))
    body = {}
    for r, row in enumerate(rows):
        if beat and idle == "breathe" and r == waist:
            continue  # the chest sinks one pixel onto the hips; the feet stay
        down = beat if idle == "breathe" and r < waist else -beat if idle == "hover" else 0
        for c, letter in enumerate(row):
            if letter != ".":
                body[left + c, top + r + down] = paint[letter]
    if op.get("outline", True):
        for (px, py), (_, ink) in body.items():
            for near in ((px, py + 1), (px + 1, py), (px - 1, py), (px, py - 1)):
                if near not in body and canvas.in_bounds(*near):
                    canvas.set_pixel(*near, ink)
    for key, (tone, _) in body.items():
        if canvas.in_bounds(*key):
            canvas.set_pixel(*key, tone)
