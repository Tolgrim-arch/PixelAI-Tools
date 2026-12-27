"""Proportional mixed-case interface lettering, with the accents Spanish needs."""

from __future__ import annotations

import unicodedata

from pixelai.text_cli import FONT_5X7

ASCENT, HEIGHT, DESCENT = 2, 7, 2  # accents over capitals, capital height, tails

# Rows start at capital height; rows 8 and 9 hang below the baseline.
_LOWER = {
    "a": "|| ###|   #| ####|#   #| ####", "b": "#|#|# ##|##  #|#   #|#   #|####",
    "c": "|| ###|#   #|#|#   #| ###", "d": "    #|    #| ## #|#  ##|#   #|#   #| ####",
    "e": "|| ###|#   #|#####|#| ####", "f": "  ##| #|####| #| #| #| #",
    "g": "|| ####|#   #|#   #|#   #| ####|    #| ###", "h": "#|#|# ##|##  #|#   #|#   #|#   #",
    "i": "#||#|#|#|#|#", "j": "  #||  #|  #|  #|  #|  #|# #| #", "k": "#|#|#  #|# #|##|# #|#  #",
    "l": "#|#|#|#|#|#| #", "m": "||## #|# # #|# # #|# # #|# # #", "n": "||####|#   #|#   #|#   #|#   #",
    "o": "|| ###|#   #|#   #|#   #| ###", "p": "||# ##|##  #|#   #|#   #|####|#|#",
    "q": "|| ## #|#  ##|#   #|#   #| ####|    #|    #", "r": "||# ##|##  #|#|#|#",
    "s": "|| ####|#| ###|    #|####", "t": " #| #|####| #| #| #|  ##", "u": "||#   #|#   #|#   #|#  ##| ## #",
    "v": "||#   #|#   #|#   #| # #|  #", "w": "||#   #|#   #|# # #|# # #| # #", "x": "||#   #| # #|  #| # #|#   #",
    "y": "||#   #|#   #|#   #|#   #| ####|    #| ###", "z": "||#####|   #|  #| #|#####",
    ",": "||||| #| #|#", "'": "#|#", "/": "    #|   #|   #|  #| #| #|#", "%": "##  #|## #|   #|  #| #|# ##|#  ##",
    "(": " #|#|#|#|#|#| #", ")": "#| #| #| #| #| #|#", "¿": "||  #||  #| #|#|#   #| ###", "¡": "||#||#|#|#|#|#",
    "×": "||# #| #|# #",
}
_MARKS = {"\u0301": ((1, 0), (0, 1)), "\u0303": ((1, 0), (3, 0), (0, 1), (2, 1)), "\u0308": ((0, 1), (2, 1))}


def _glyph(char: str) -> tuple[set[tuple[int, int]], int]:
    """Pixels of one character and its advance width. Row 0 is the top of a capital."""
    if char == " ":
        return set(), 3
    base, *marks = unicodedata.normalize("NFD", char)
    rows = _LOWER[base].split("|") if base in _LOWER else FONT_5X7.get(base)
    if rows is None:
        raise ValueError(f"The interface font has no glyph for {char!r}")
    pixels = {(x, y) for y, row in enumerate(rows) for x, bit in enumerate(row) if bit == "#"}
    left = min(x for x, _ in pixels)
    pixels = {(x - left, y) for x, y in pixels}
    width = max(x for x, _ in pixels) + 1
    for mark in marks:
        if mark not in _MARKS:
            raise ValueError(f"The interface font has no glyph for {char!r}")
        shape = _MARKS[mark]
        if base == "i":
            pixels -= {(0, 0)}
        span = max(x for x, _ in shape) + 1
        shift = max(0, (width - span + 1) // 2)
        top = (2 if base in _LOWER else 0) - 2
        if mark == "\u0303" and base in _LOWER:
            top -= 1  # a tilde lies flat: without a gap it closes the letter
        pixels |= {(x + shift, y + top) for x, y in shape}
        width = max(width, shift + span)
    return pixels, width


def text_pixels(text: str) -> tuple[set[tuple[int, int]], int]:
    """Pixels of one line and its width. Rows run from -2 (accents) to 8 (tails)."""
    out, x = set(), 0
    for char in text:
        pixels, width = _glyph(char)
        out |= {(x + px, py) for px, py in pixels}
        x += width + 1
    return out, max(0, x - 1)
