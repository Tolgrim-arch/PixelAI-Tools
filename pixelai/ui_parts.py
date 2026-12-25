"""The ``ui_part`` op: beveled, stateful interface pieces drawn at their final size.

Every piece is built the same way. A mask is peeled into one-pixel rings, the rings
become border, rail and well according to the look, and what is left holds the content.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
import math
from typing import Any

from pixelai.color import RGBA, lerp_rgba, parse_color
from pixelai.tone_ramp import to_oklch
from pixelai.ui_look import Look, deepest, faded, make_look, ramp, text_colors
from pixelai.ui_shapes import SHAPES, Mask, bounds, facing, peel, rounded, shape_mask
from pixelai.ui_text import text_pixels

Grid = dict[tuple[int, int], RGBA]

BUTTON_STATES = ("normal", "hover", "pressed", "focus", "disabled")
SLOT_STATES = ("normal", "selected", "disabled")
PART_STATES = {"button": BUTTON_STATES, "slot": SLOT_STATES, "tab": ("active", "inactive"), "checkbox": ("on", "off")}
BAR_LAYERS = ("all", "under", "progress", "tip")
PATTERN_TILE = 32  # every pattern repeats at this distance, so centers can be tiled
FOCUS = (255, 246, 190, 255)

ICONS = {
    "check": ".......#|......##|#....##.|##..##..|.####...|..##....",
    "cross": "##...##|###.###|.#####.|..###..|.#####.|###.###|##...##",
    "plus": "..###..|..###..|#######|#######|#######|..###..|..###..",
    "minus": "#######|#######|#######",
    "left": "...##.|..###.|.#####|######|.#####|..###.|...##.",
    "right": ".##...|.###..|#####.|######|#####.|.###..|.##...",
    "up": "...#...|..###..|.#####.|#######|..###..|..###..",
    "down": "..###..|..###..|#######|.#####.|..###..|...#...",
    "menu": "########|########|........|########|########|........|########|########",
    "pause": "###.###|###.###|###.###|###.###|###.###|###.###|###.###",
    "play": "##....|####..|#####.|######|#####.|####..|##....",
    "gear": "...##...|.######.|.######.|###..###|###..###|.######.|.######.|...##...",
    "home": "....#....|...###...|..#####..|.#######.|#########|.#######.|.###.###.|.###.###.",
    "lock": "..####..|.##..##.|.##..##.|########|###..###|###..###|########",
}


# ---------------------------------------------------------------- frame

def _rail(mask: Mask, spot, frame, outer: bool) -> RGBA:
    """Metal turns from white to dark in few hard steps as it leaves the light."""
    f = facing(mask, *spot)
    if outer:
        return frame[4 if f > 0.7 else 3 if f > 0.2 else 2]
    return frame[3 if f > 0.7 else 2 if f > -0.6 else 1]


def _line(mask: Mask, spot, frame) -> RGBA:
    return frame[4 if facing(mask, *spot) > 0.25 else 3 if facing(mask, *spot) > -0.6 else 2]


def _glints(grid: Grid, mask: Mask, ring: Mask, frame, start: int) -> None:
    """Break the long rails near the corners: polished metal reflects in runs, not evenly."""
    x0, y0, x1, y1 = bounds(mask)
    if x1 - x0 < 23 + 2 * start:
        return
    top = min(y for _, y in ring)
    low = max(y for _, y in ring)
    left, right = min(x for x, _ in ring) + start, max(x for x, _ in ring) - start
    for x, tone in ((2, 2), (3, 2), (4, 3), (5, 3)):
        if (left + x, top) in ring:
            grid[left + x, top] = frame[tone]
    for x in (3, 4, 6):
        if (right - x, low) in ring:
            grid[right - x, low] = frame[3]


def _frame(grid: Grid, mask: Mask, look: Look, kinds, content: RGBA, *, border: RGBA | None = None, glint: int | None = 0) -> Mask:
    """Paint the rings of a look and return the mask left for the content."""
    rings, inside = peel(mask, len(kinds))
    frame, tones = look.frame, ramp(content)
    rails = [i for i, kind in enumerate(kinds) if kind == "rail"]
    area = set(mask)
    for index, (kind, ring) in enumerate(zip(kinds, rings)):
        for spot in ring:
            if kind == "ink":
                grid[spot] = border or frame[0]
            elif kind == "white":
                grid[spot] = frame[4]
            elif kind == "well":
                grid[spot] = deepest(tones)
            elif kind == "line":
                grid[spot] = _line(area, spot, frame)
            elif kind == "trim":
                x0, y0, x1, y1 = bounds(ring)
                along = spot[0] - x0 if spot[1] in (y0, y1) else spot[1] - y0
                span = x1 - x0 if spot[1] in (y0, y1) else y1 - y0
                # Solid brackets at the corners: the stitches in between can repeat at any size.
                solid = min(along, span - along) < 5
                grid[spot] = frame[3 if solid else 2 if along % 4 < 2 else 0]
            else:
                grid[spot] = _rail(area, spot, frame, index == rails[0])
        if kind == "rail" and index == rails[0] and glint is not None:
            _glints(grid, mask, ring, frame, glint)
        area -= ring
    return inside


def _plate(grid: Grid, x: int, y: int, size: int, look: Look) -> None:
    """A riveted corner plate holding a small stone in the accent color."""
    mask = rounded(size, size, 1, x, y)
    rings, middle = peel(mask, 2)
    for spot in rings[0]:
        grid[spot] = look.frame[0]
    for spot in rings[1]:
        grid[spot] = _rail(mask - rings[0], spot, look.frame, True)
    stone = ramp(look.accent)
    x0, y0, x1, y1 = bounds(middle)
    for px, py in middle:
        level = (px - x0) + (py - y0)
        grid[px, py] = stone[5 if level == 0 else 1 if level >= (x1 - x0) + (y1 - y0) - 1 else 3]


# ---------------------------------------------------------------- content

_CLOUDS = ((6, 8, 3.6), (11, 6, 4.6), (17, 8, 3.6), (14, 9, 3.6), (24, 23, 3.2), (28, 21, 4.4), (33, 23, 3.2))


def _in_cloud(x: float, y: float) -> bool:
    return any(math.hypot((x - cx + 16) % 32 - 16, ((y - cy + 16) % 32 - 16) * 1.25) < r for cx, cy, r in _CLOUDS)


def _pattern(name: str, x: int, y: int) -> float:
    """Tone offset at a pixel, small enough to keep white text readable."""
    x, y = x % PATTERN_TILE, y % PATTERN_TILE
    if name == "clouds":
        if _in_cloud(x, y):
            return 0.6
        return -0.6 if _in_cloud(x - 3, y - 4) else 0.0  # each cloud drags its shade behind it
    if name == "stars":  # small marks: a resize never shows half a drawing
        if (x, y) in ((7, 9), (24, 22)):
            return 2.0
        if min(abs(x - 7) + abs(y - 9), abs(x - 24) + abs(y - 22)) == 1:
            return 0.9
        return 0.9 if (x, y) in ((17, 4), (28, 11), (13, 18), (4, 26), (17, 29)) else 0.0
    if name == "plaid":
        warp, weft = x % 16, y % 16
        tone = (-0.45 if 7 <= warp <= 12 else 0) + (-0.45 if 7 <= weft <= 12 else 0)
        return tone + (0.7 if warp == 2 else 0) + (0.7 if weft == 2 else 0)
    if name == "lattice":
        a, b = (x + y) % 8, (x - y) % 8
        return 0.6 if a == 0 and b == 0 else -0.45 if a == 0 or b == 0 else 0.0
    return 0.0


def _tone(tones, level: float) -> RGBA:
    level = max(0.0, min(6.0, level))
    low = int(level)
    return tones[low] if level == low else lerp_rgba(tones[low], tones[low + 1], level - low)


def _sunk(grid: Grid, area: Mask, color: RGBA, pattern: str, margin: int = 0) -> None:
    """A recessed surface: the frame shades its top and left, light returns at the bottom."""
    if not area:
        return
    tones = ramp(color)
    x0, y0, x1, y1 = bounds(area)
    light = to_oklch(color)[0] > 0.8
    for x, y in area:
        level = 3.0
        if min(x - x0, x1 - x, y - y0, y1 - y) >= margin:
            level += _pattern(pattern, x - x0, y - y0) * (0.55 if light else 0.75)
        if y == y0:
            level = 2.0
        elif x == x0:
            level = 2.4
        elif y == y1:
            level = 3.0 if light else 3.6
        grid[x, y] = _tone(tones, level)


def _raised(grid: Grid, area: Mask, color: RGBA, look: Look, *, shift: float = 0.0, flat: bool = False) -> None:
    """A button face: light along the top, body, then a shaded foot."""
    if not area:
        return
    tones = ramp(color)
    x0, y0, x1, y1 = bounds(area)
    height, volume = y1 - y0 + 1, look.style.volume
    foot = max(1, round(height * 0.22))
    for x, y in area:
        level = 3 + (_pattern(look.pattern, x - x0, y - y0) if volume == "glass" else 0)
        if not flat and volume == "glass" and look.pattern == "none":
            if y == y0:
                level = 4.4 if x1 - x > 1 and x > x0 else 3
            elif y > y1 - foot:
                level = 2
        elif not flat and volume == "soft" and y > y1 - foot:
            level = 2.2
        elif not flat and volume == "flat":
            level = 4.2 if y == y0 else 2 if y == y1 else 3
        grid[x, y] = _tone(tones, level + shift)


def _tube(grid: Grid, area: Mask, color: RGBA, level: float, look: Look, segments: int) -> int:
    """Horizontal fill of a bar. Returns the first column that is empty."""
    x0, y0, x1, y1 = bounds(area)
    width, height = x1 - x0 + 1, y1 - y0 + 1
    lit = round(width * level)
    if level > 0 and lit == 0:
        lit = 1  # one point of health must be visible
    if level < 1 and lit == width:
        lit = width - 1
    tones, volume = ramp(color), look.style.volume
    foot = 0 if height < 3 else max(1, round(height * 0.28))
    joints = {x0 + round((width + 1) * i / segments) - 1 for i in range(1, segments)}
    edge = x0 + lit - 1
    for x, y in area:
        row = y - y0
        full = x <= edge
        if full:
            tone = 4 if row == 0 and height > 1 else 2 if row >= height - foot else 3
            if volume == "flat" and row == 0:
                tone = 3
            if volume == "glass" and x == x0 and height > 2:
                tone = min(tone, 2)
        else:
            tone = 1 if row < max(1, round(height * 0.34)) else 0
        if x in joints:
            tone = 1 if full else 0
        grid[x, y] = tones[tone]
        if x in joints and not full:
            grid[x, y] = deepest(tones)
    if 0 < lit < width and volume != "flat":
        _meniscus(grid, area, tones, x0, y0, edge, height, joints)
    elif lit == width and volume == "glass" and width > 12:
        for dx in (5, 4, 3):
            grid[x1 - dx, y0] = tones[6 if dx == 4 else 5]
    if volume == "soft" and lit > 6 and height > 3:
        for x in range(x0 + 1, x0 + 4):
            grid[x, y0 + 1] = tones[6]
    return x0 + lit


def _meniscus(grid: Grid, area: Mask, tones, x0, y0, edge, height, joints) -> None:
    """The bright front of the fill: a wedge that narrows from the top down."""
    for row in range(height):
        reach = max(1, round((height - row) * 0.5))
        for back in range(reach):
            spot = (edge - back, y0 + row)
            if spot[0] < x0 or spot not in area or spot[0] in joints:
                continue
            last = height > 2 and row == height - 1
            grid[spot] = tones[(4 if last else 6) if back == 0 else 5 if back == 1 and not last else 4]


def _reflect(grid: Grid, mask: Mask, inside: Mask, color: RGBA, until: int, rings: int) -> None:
    """Polished metal under a fill picks up its color as far as the fill reaches."""
    _, _, _, low = bounds(inside)
    x0 = bounds(inside)[0]
    body = ramp(color)[2]
    y = low + 2
    if rings < 3 or y >= bounds(mask)[3]:
        return
    for x in range(x0 + 1, until):
        if (x, y) in grid and (x, y) in mask:
            grid[x, y] = lerp_rgba(grid[x, y], body, 0.5)


def _vessel(grid: Grid, area: Mask, color: RGBA, level: float, look: Look, axis: str, facets: bool) -> None:
    """Fill a heart, orb, gem, drop or shield; ``axis`` y is a liquid, x empties sideways."""
    x0, y0, x1, y1 = bounds(area)
    w, h = x1 - x0 + 1, y1 - y0 + 1
    tones, volume = ramp(color), look.style.volume
    rim = peel(area, 1)[0][0]
    cut = (x0 + level * w) if axis == "x" else (y1 + 1 - round(level * h))
    if axis == "y" and 0 < level < 1:
        cut = min(max(cut, y0 + 1), y1)
    big = min(w, h) >= 14
    for x, y in area:
        u, v = (2 * (x - x0) + 1) / w - 1, (2 * (y - y0) + 1) / h - 1
        full = x + 0.5 < cut if axis == "x" else y >= cut
        if level <= 0:
            full = False
        elif level >= 1:
            full = True
        away = math.hypot(u + 0.34, v + 0.38)
        if not full:
            tone = 1 if v < 0.15 and (x, y) not in rim else 0
        elif facets:
            tone = _facet(u, v)
        elif volume == "flat":
            tone = 2 if 0.45 * u + 0.9 * v > 0.5 else 3
        else:
            tone = 3 if away < 0.98 else 2 if away < 1.36 or not big else 1
            if big and away < 0.46:
                tone = 4
            if (x, y) in rim and tone == 3 and facing(area, x, y) < -0.1:
                tone = 2
            # Light crosses the body and returns on the far side.
            if big and 0.62 < math.hypot(u, v) < 0.84 and u * 0.6 + v * 0.8 > 0.94 * math.hypot(u, v):
                tone = 3
        grid[x, y] = tones[tone]
    if facets:
        return
    if axis == "y" and 0 < level < 1:
        surface = sorted(x for x, y in area if y == cut)
        for index, x in enumerate(surface):
            ends = index in (0, len(surface) - 1)
            grid[x, cut] = tones[4 if ends else 6 if len(surface) * 0.24 < index < len(surface) * 0.45 else 5]
            if (x, cut + 1) in area and not ends and big:
                grid[x, cut + 1] = tones[4 if index % 7 else 3]
    if volume == "flat":
        if level > 0:
            _dab(grid, area, x0 + round(w * 0.24), y0 + round(h * 0.22), ((0, 0, 5),), tones, cut, axis)
        return
    gx, gy = x0 + round(w * 0.24), y0 + round(h * 0.2)
    if not big:
        dab = ((0, 0, 6), (1, 0, 4), (0, 1, 4)) if w < 11 else ((0, 0, 6), (1, 0, 6), (0, 1, 5), (2, 0, 4), (1, 1, 4), (0, 2, 4))
    else:
        dab = ((0, 0, 6), (1, 0, 6), (0, 1, 6), (1, 1, 6), (2, -1, 5), (3, -1, 5), (-1, 1, 5), (-1, 2, 5), (-1, 3, 4), (4, -1, 4))
    wet = level >= 1 or (axis == "x" and level > 0)
    if wet:
        _dab(grid, area, gx, gy, dab, (*tones[:6], lerp_rgba(tones[6], (255, 255, 255, 255), 0.5)), cut, axis)
    elif look.style.volume == "glass" and axis == "y":
        # Empty glass keeps its glint, in the color of the frame light.
        glass = (tones[1], tones[1], tones[2], tones[2], look.frame[2], look.frame[3], look.frame[4])
        _dab(grid, area, gx, gy, dab, glass, None, axis)


def _dab(grid, area, gx, gy, marks, tones, cut, axis) -> None:
    for dx, dy, tone in marks:
        spot = (gx + dx, gy + dy)
        if spot in area and (cut is None or axis == "y" or spot[0] + 0.5 < cut):
            grid[spot] = tones[tone]


def _facet(u: float, v: float) -> int:
    """Cut stone: a table, a lit left side and a dark right side with a hard edge between."""
    if v < -0.5:
        return 6 if u < -0.35 else 5 if u < 0.3 else 4
    if abs(u) < 0.34 * (1 - v) * 0.8:
        return 4 if u < 0 else 3
    return 3 if u < 0 else 1


# ---------------------------------------------------------------- text and icons

def _center_text(grid: Grid, text: str, area: Mask, face: RGBA, look: Look, disabled: bool) -> None:
    pixels, width = text_pixels(text)
    x0, y0, x1, y1 = bounds(area)
    if width > x1 - x0 + 1 or y1 - y0 + 1 < 7:
        raise ValueError(f"The label {text!r} needs {width}x7 pixels inside the part and there are {x1 - x0 + 1}x{y1 - y0 + 1}; "
                         f"make it {width - (x1 - x0 + 1) + 4} pixels wider or shorten the text" if width > x1 - x0 + 1 else
                         f"A label needs 7 rows inside the part and there are {y1 - y0 + 1}; increase h")
    _stamp(grid, pixels, x0 + (x1 - x0 + 1 - width) // 2, y0 + (y1 - y0 + 1 - 7) // 2, face, look, disabled)


def _stamp(grid: Grid, pixels, ox: int, oy: int, face: RGBA, look: Look, disabled: bool, room=None) -> None:
    color, shadow = text_colors(face, look.frame[0])
    if disabled:
        color, shadow = lerp_rgba(color, face, 0.5), None
    for layer, shift in ((shadow, 1), (color, 0)):
        if layer:
            for x, y in pixels:
                spot = (ox + x + shift, oy + y + shift)
                if spot in grid:
                    grid[spot] = layer


def icon_pixels(name: str) -> tuple[set[tuple[int, int]], int, int]:
    if name not in ICONS:
        raise ValueError(f"Unknown icon {name!r}. Choose from {', '.join(ICONS)}")
    rows = ICONS[name].split("|")
    return {(x, y) for y, row in enumerate(rows) for x, bit in enumerate(row) if bit == "#"}, len(rows[0]), len(rows)


def _center_icon(grid, name, area, face, look, disabled) -> None:
    pixels, w, h = icon_pixels(name)
    x0, y0, x1, y1 = bounds(area)
    if w > x1 - x0 + 1 or h > y1 - y0 + 1:
        raise ValueError(f"The icon {name!r} needs {w}x{h} pixels inside the part; increase w and h")
    _stamp(grid, pixels, x0 + (x1 - x0 + 1 - w + 1) // 2, y0 + (y1 - y0 + 1 - h) // 2, face, look, disabled)


# ---------------------------------------------------------------- parts

def _panel(op, look: Look, w: int, h: int) -> tuple[Grid, dict]:
    grid: Grid = {}
    style = look.style
    plates = bool(op.get("corners", style.plates))
    out = 2 if plates else 0
    mask = rounded(w - 2 * out, h - 2 * out, style.corner, out, out)
    plain = look.panel_pattern == "none"
    # Whatever is not uniform must stay inside the fixed corners, or a resize would repeat it.
    glint = None if not plain or "trim" in style.rings else 7 if plates else 0
    inside = _frame(grid, mask, look, style.rings, look.content, glint=glint)
    _need(inside, op, 4)
    size = 9
    _sunk(grid, inside, look.content, look.panel_pattern, (8 if plates else 6) if style.inlay else 3)
    inlay = style.inlay and min(w, h) >= 36
    if inlay:
        _inlay(grid, inside, look.content, 4 if plates else 2)
    if style.lip and not plates:
        _lip(grid, mask, look, style.lip, ramp(look.accent)[4] if style.volume == "glass" else look.frame[1])
    if plates:
        for x, y in ((0, 0), (w - size, 0), (0, h - size), (w - size, h - size)):
            _plate(grid, x, y, size, look)
    x0, y0, x1, y1 = bounds(inside)
    end = out + len(style.rings) + ((8 if plates else 6) if style.inlay else 3)  # up to where the pattern may start
    if glint is not None:
        end = max(end, 9)
    end = max(end, size) if plates else end
    side = max(end, 18) if plates and plain else end
    cap = {"left": side, "top": end, "right": side, "bottom": end}
    return grid, {"slice": cap, "content": _inner(inside, (6 if plates else 4) if inlay else 2)}


def _inner(area: Mask, by: int) -> list[int]:
    x0, y0, x1, y1 = bounds(area)
    return [x0 + by, y0 + by, x1 - x0 + 1 - 2 * by, y1 - y0 + 1 - 2 * by]


def _inlay(grid: Grid, area: Mask, color: RGBA, gap: int) -> None:
    """A thin engraved line with notched corners, close in tone to the surface."""
    x0, y0, x1, y1 = bounds(area)
    line = _tone(ramp(color), 2.3 if to_oklch(color)[0] > 0.75 else 3.9)
    left, top, right, low = x0 + gap, y0 + gap, x1 - gap, y1 - gap
    for x in range(left + 3, right - 2):
        grid[x, top] = grid[x, low] = line
    for y in range(top + 3, low - 2):
        grid[left, y] = grid[right, y] = line
    for cx, cy, sx, sy in ((left, top, 1, 1), (right, top, -1, 1), (left, low, 1, -1), (right, low, -1, -1)):
        for dx, dy in ((2, 1), (2, 2), (1, 2)):
            grid[cx + sx * dx, cy + sy * dy] = line


_ORNAMENTS = {  # offset from the ornament center: tone of the mark
    "stud": {(0, -1): 6, (-1, 0): 5, (0, 0): 5, (1, 0): 2, (0, 1): 2},
    "star": {(0, -1): 5, (-1, 0): 5, (0, 0): 6, (1, 0): 5, (0, 1): 5},
}


def _ornaments(grid: Grid, inside: Mask, name: str, tones, state: str, room: int) -> None:
    """Marks at both ends of a wide button, left out when the label needs the space."""
    x0, y0, x1, y1 = bounds(inside)
    if x1 - x0 < 39 or room < 9:
        return
    middle = (y0 + y1) // 2
    if name == "pointer":
        if state in ("hover", "focus", "pressed"):
            for x in range(4):
                for y in range(x - 3, 4 - x):
                    grid[x0 + 3 + x, middle + y] = deepest(tones)
        return
    dim = 2 if state in ("pressed", "disabled") else 0
    for cx in (x0 + 4, x1 - 4):
        for (dx, dy), tone in _ORNAMENTS[name].items():
            grid[cx + dx, middle + dy] = tones[max(1, tone - dim)]


def _lip(grid: Grid, mask: Mask, look: Look, rows: int, color: RGBA) -> None:
    """Thicken the lower edge: the part gets weight without a drop shadow."""
    _, _, _, low = bounds(mask)
    for x, y in mask:
        if low - rows <= y < low and (x - 1, y) in mask and (x + 1, y) in mask:
            grid[x, y] = color


def _button(op, look: Look, w: int, h: int) -> tuple[Grid, dict]:
    state = op.get("state", "normal")
    grid: Grid = {}
    style = look.style
    lip = style.lip
    face = look.accent
    frame_look = look
    border = None
    kinds = style.button_rings if h >= 14 else tuple(k for k in style.button_rings if k != "well")
    if state == "disabled":
        frame_look = replace(look, frame=(look.frame[0], *(faded(c, look.content, 0.5) for c in look.frame[1:])))
        face = faded(face, look.content)
    elif state == "focus":
        border = FOCUS
        kinds = ("ink", *kinds) if style.volume != "flat" else ("ink", "well")
    if style.volume == "flat":
        if state in ("normal", "disabled"):
            kinds, face = (), lerp_rgba(ramp(look.content)[4], look.content, 0.15 if state == "normal" else 0.7)
        elif state != "focus":
            kinds = ("ink",)
    drop = max(lip, 1) if state == "pressed" else 0
    mask = rounded(w, h - drop, style.corner, 0, drop)
    if state == "focus" and style.volume != "flat":
        rings, inner = peel(mask, 1)
        for spot in rings[0]:
            grid[spot] = border
        target, kinds = inner, kinds[1:]
    else:
        target = mask
    foot = 0 if state == "pressed" else lip
    x0, y0, x1, y1 = bounds(target)
    body = {(x, y) for x, y in target if y <= y1 - foot}
    # The front edge is the same outline, moved down and filled with the shaded side.
    if foot:
        for x, y in target:
            grid[x, y] = frame_look.frame[0]
        side = ramp(face)[1] if style.volume != "glass" or look.pattern == "none" else ramp(face)[4]
        if look.pattern == "none" and style.volume == "glass":
            side = frame_look.frame[1]
        for x, y in peel(target, 1)[1]:
            if y > y1 - foot - 1:
                grid[x, y] = side
        body = rounded(x1 - x0 + 1, y1 - y0 + 1 - foot, style.corner, x0, y0)
    inside = _frame(grid, body, frame_look, kinds, face, border=border if style.volume == "flat" else None,
                    glint=0 if look.pattern == "none" else None) if kinds else body
    _need(inside, op, 5)
    if foot and look.pattern != "none":
        # One continuous line and a colored edge, not two stacked borders.
        for x, y in body:
            if y == y1 - foot and (x, y - 1) in body:
                grid[x, y] = side if 0 < x - x0 < x1 - x0 else frame_look.frame[0]
    shift = {"hover": 0.5, "focus": 0.25, "pressed": -0.8}.get(state, 0.0)
    _raised(grid, inside, face, look, shift=shift, flat=state in ("pressed", "disabled"))
    if state == "pressed" and style.volume != "flat":
        top = bounds(inside)[1]
        for x, y in inside:
            if y == top:
                grid[x, y] = ramp(face)[1]
    if style.ornament != "none" and look.pattern == "none" and not op.get("icon"):
        spare = bounds(inside)[2] - bounds(inside)[0] + 1 - (text_pixels(str(op["label"]))[1] if op.get("label") else 0)
        _ornaments(grid, inside, style.ornament, ramp(face), state, spare // 2)
    shown = face  # one label color for all states: a press must not invert it
    if op.get("label"):
        _center_text(grid, str(op["label"]), inside, shown, look, state == "disabled")
    elif op.get("icon"):
        _center_icon(grid, op["icon"], inside, shown, look, state == "disabled")
    x0, y0, x1, y1 = bounds(inside)
    return grid, {"slice": {"left": 14, "right": 14 if look.pattern == "none" or style.volume != "glass" else w - 1 - x1, "top": 0, "bottom": 0},
                  "content": [x0, y0, x1 - x0 + 1, y1 - y0 + 1], "press_offset": drop}


def _slot(op, look: Look, w: int, h: int) -> tuple[Grid, dict]:
    state = op.get("state", "normal")
    grid: Grid = {}
    style = look.style
    kinds = ("ink", "rail", "well") if style.volume != "soft" else ("ink", "white")
    if style.rings == ("ink", "line"):
        kinds = ("ink", "line")
    tones = ramp(look.content)
    look = replace(look, content=tones[2] if to_oklch(look.content)[0] < 0.75 else lerp_rgba(tones[3], tones[2], 0.4))
    content = look.content if state != "disabled" else (faded(look.content, look.frame[0], 0.14) if to_oklch(look.content)[0] < 0.75 else tones[2])
    mask = rounded(w, h, max(1, style.corner), 0, 0)
    inside = _frame(grid, mask, look, kinds, content)
    _need(inside, op, 6)
    if state == "selected":
        content = lerp_rgba(content, look.accent, 0.35)
    _sunk(grid, inside, content, "none")
    x0, y0, x1, y1 = bounds(inside)
    if state == "selected":
        for x, y in peel(mask, 1)[0][0]:
            grid[x, y] = FOCUS if style.volume != "soft" else ramp(look.accent)[1]
        reach = max(3, (x1 - x0) // 4)
        glow = FOCUS if to_oklch(content)[0] < 0.75 else ramp(look.accent)[1]
        for cx, cy, sx, sy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
            for step in range(reach):
                grid[cx + sx * step, cy] = grid[cx, cy + sy * step] = glow
    elif state == "disabled":
        for x, y in inside:
            if (x - x0 + y - y0) % 6 == 0:
                grid[x, y] = ramp(content)[2]
    return grid, {"content": [x0, y0, x1 - x0 + 1, y1 - y0 + 1]}


def _bar(op, look: Look, w: int, h: int) -> tuple[Grid, dict]:
    grid: Grid = {}
    color = look.accent
    style = look.style
    rails = 2 if h >= 13 else 1
    kinds = {"soft": ("ink", "white"), "flat": ("white", "ink")}.get(style.volume, ("ink", *("rail",) * rails, "well"))
    if style.rings == ("ink", "line"):
        kinds = ("ink", "line", "well") if h >= 9 else ("ink", "line")
    mask = rounded(w, h, min(style.corner, 1 if h < 8 else style.corner))
    inside = _frame(grid, mask, look, kinds, color)
    _need(inside, op, 1)
    level = _level(op)
    segments = op.get("segments", 1)
    x0, y0, x1, y1 = bounds(inside)
    if type(segments) is not int or not 1 <= segments <= (x1 - x0 + 2) // 3:
        raise ValueError(f"segments must be an integer from 1 to {(x1 - x0 + 2) // 3} for a bar {w} pixels wide")
    layer = op.get("layer", "all")
    if layer not in BAR_LAYERS:
        raise ValueError(f"layer must be one of {', '.join(BAR_LAYERS)}")
    if layer == "tip":
        return _bar_tip(op, look, w, h)
    until = _tube(grid, inside, color, 0.0 if layer == "under" else 1.0 if layer == "progress" else level, look, segments)
    if style.volume == "glass" and layer != "under":
        _reflect(grid, mask, inside, color, until, len(kinds))
    if layer == "progress":  # only what a full bar adds to an empty one
        empty = _bar({**op, "layer": "under"}, look, w, h)[0]
        grid = {spot: value for spot, value in grid.items() if empty[spot] != value or spot in inside}
    if op.get("label") and layer == "all":
        _center_text(grid, str(op["label"]), inside, ramp(color)[2], look, False)
    info: dict = {"fill": [x0, y0, x1 - x0 + 1, y1 - y0 + 1]}
    if segments == 1:  # divided bars must be rendered at each width, or their cells would differ
        info["slice"] = {"left": 10, "right": 10, "top": 0, "bottom": 0}
    return grid, info


def _bar_tip(op, look: Look, w: int, h: int) -> tuple[Grid, dict]:
    """The bright front alone: a game draws it with its right side on the end of the fill."""
    half, info = _bar({**op, "level": 0.5, "layer": "all", "segments": 1, "label": None}, look, w, h)
    full, _ = _bar({**op, "layer": "progress", "segments": 1}, look, w, h)
    x0, y0, width, height = info["fill"]
    end = x0 + round(width * 0.5)
    front = {(x, y): half[x, y] for x in range(end - max(1, round(height * 0.5)), end) for y in range(y0, y0 + height) if half[x, y] != full[x, y]}
    if not front:
        front = {(end - 1, y): ramp(look.accent)[4] for y in range(y0, y0 + height)}
    left = min(x for x, _ in front)
    return {(x - left, y): color for (x, y), color in front.items()}, {"size": [end - left, h]}


def _level(op) -> float:
    level = op.get("level", 1.0)
    if isinstance(level, bool) or not isinstance(level, (int, float)) or not 0 <= level <= 1:
        raise ValueError("level must be a number from 0 (empty) to 1 (full)")
    return float(level)


def _gauge(op, look: Look, w: int, h: int) -> tuple[Grid, dict]:
    """Heart, orb, gem, drop or shield with a frame ring and any fill level."""
    grid: Grid = {}
    shape = op.get("shape", "heart")
    mask = shape_mask(shape, w)
    ring = op.get("ring", "thin" if w >= 12 else "none")
    if ring not in ("none", "thin", "thick"):
        raise ValueError("ring must be none, thin or thick")
    tones = ramp(look.accent)
    if ring == "none" or look.style.volume in ("soft", "flat") and w < 16:
        inside = _frame(grid, mask, look, ("ink",), look.accent, border=deepest(tones))
    else:
        kinds = ("ink", *("rail",) * (2 if ring == "thick" else 1), "well")
        if look.style.volume == "soft":
            kinds = ("ink", "white")
        elif look.style.rings == ("ink", "line"):
            kinds = ("ink", "line", "well")
        inside = _frame(grid, mask, look, kinds, look.accent)
    if len(inside) < 9:
        raise ValueError(f"A {shape} {w} pixels wide has no room for a fill with ring {ring!r}; use ring none or a larger w")
    axis = op.get("fill", "liquid" if len(inside) >= 90 else "side")
    if axis not in ("liquid", "side"):
        raise ValueError("fill must be liquid or side")
    _vessel(grid, inside, look.accent, _level(op), look, "y" if axis == "liquid" else "x", shape == "gem")
    return grid, {}


def _banner(op, look: Look, w: int, h: int) -> tuple[Grid, dict]:
    """A ribbon with folded tails; ``curve`` bows it by whole pixel steps."""
    grid: Grid = {}
    curve = op.get("curve", 2)
    if type(curve) is not int or not 0 <= curve <= 8:
        raise ValueError("curve must be an integer from 0 to 8")
    tail, fall = max(7, h // 2), 3
    body_h = h - fall - curve
    if w < 2 * tail + 24 or body_h < 9:
        raise ValueError(f"A banner needs w >= {2 * tail + 24} and h >= {12 + curve}")
    cloth = ramp(look.accent)
    ink = look.frame[0]
    overlap = 4
    for side in (0, 1):
        mask = set()
        for y in range(body_h):
            notch = min(y, body_h - 1 - y) // 2
            mask.update((x, y + fall) for x in range(notch, tail + overlap))
        rings, rest = peel(mask, 1)
        for paint, spots in ((ink, rings[0]), (None, rest)):
            for x, y in spots:
                tone = 1 if x >= tail - 1 else 3 if y == fall + 1 else 2 if y < fall + body_h - 3 else 1
                grid[(x if side == 0 else w - 1 - x), y] = paint or cloth[tone]
        fold = {(tail + i, body_h + j) for j in range(fall) for i in range(overlap) if i >= j}
        for x, y in fold:
            grid[(x if side == 0 else w - 1 - x), y] = ink if y == body_h + fall - 1 or x - tail == y - body_h else cloth[0]
    mask = rounded(w - 2 * tail, body_h, 0, tail, 0)
    kinds = ("ink", "line") if look.style.volume == "glass" else ("ink",)
    inside = _frame(grid, mask, look, kinds, look.accent)
    _raised(grid, inside, look.accent, look)
    left, top, right, low = bounds(inside)
    for x in range(left + 2, right - 1):  # stitches along both hems
        if (x - left) % 3 != 1 and low - top >= 10:
            grid[x, top + 1] = cloth[5]
            grid[x, low - 1] = cloth[1]
    if op.get("label"):
        _center_text(grid, str(op["label"]), inside, cloth[3], look, False)
    x0, y0, x1, y1 = bounds(inside)
    if curve:
        bowed: Grid = {}
        for (x, y), color in grid.items():
            u = (2 * x + 1) / w - 1
            bowed[x, y + round(curve * u * u)] = color
        grid = bowed
    return grid, {"content": [x0, y0, x1 - x0 + 1, y1 - y0 + 1]}


def _tab(op, look: Look, w: int, h: int) -> tuple[Grid, dict]:
    active = op.get("state", "active") == "active"
    grid: Grid = {}
    drop = 0 if active else 2
    color = look.content if active else faded(look.accent, look.frame[0], 0.25)
    kinds = tuple(k for k in look.style.rings if k not in ("trim", "well"))[:2]
    mask = {(x, y) for x, y in rounded(w, h + 8, max(1, look.style.corner), 0, drop)}
    inside = _frame(grid, mask, look, kinds, color)
    tones = ramp(color)
    top = bounds(inside)[1]
    for x, y in inside:
        grid[x, y] = tones[4 if y == top and active else 3]
        if not active and y >= h - 2:
            grid[x, y] = tones[2]
    grid = {spot: value for spot, value in grid.items() if spot[1] < h}
    inside = {spot for spot in inside if spot[1] < h}
    _need(inside, op, 7)
    if op.get("label"):
        _center_text(grid, str(op["label"]), inside, color, look, not active)
    x0, y0, x1, y1 = bounds(inside)
    return grid, {"content": [x0, y0, x1 - x0 + 1, y1 - y0 + 1]}


def _checkbox(op, look: Look, w: int, h: int) -> tuple[Grid, dict]:
    grid, info = _slot({**op, "state": "normal"}, look, w, h)
    if op.get("state", "on") == "on":
        pixels, iw, ih = icon_pixels("check")
        tones = ramp(look.accent)
        dark = to_oklch(look.content)[0] < 0.7
        ox, oy = (w - iw + 1) // 2, (h - ih) // 2
        for x, y in sorted(pixels):
            grid[ox + x, oy + y] = tones[6 if (x, y - 1) not in pixels else 5] if dark else tones[1]
    return grid, info


def _knob(op, look: Look, w: int, h: int) -> tuple[Grid, dict]:
    grid: Grid = {}
    mask = shape_mask("orb", w)
    inside = _frame(grid, mask, look, ("ink", "rail" if look.style.volume == "glass" else "white"), look.accent)
    _vessel(grid, inside, look.accent, 1.0, look, "y", False)
    return grid, {}


_VOLUTE = ("....###.......", "...#...#......", "...#.#.#..###.", "....##.#.#...#", "..#....##....#", "...####......#")


def _crest(op, look: Look, w: int, h: int) -> tuple[Grid, dict]:
    """A centered ornament for the top edge of a panel or bar."""
    metal, middle = set(), w // 2
    for y, row in enumerate(_VOLUTE):
        for x, bit in enumerate(row):
            if bit == "#":
                metal |= {(middle + 4 + x, y + 3), (middle - 4 - x, y + 3)}
    grid: Grid = {}
    for x, y in metal:
        for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            grid[x + dx, y + dy] = look.frame[0]
    for x, y in metal:
        grid[x, y] = look.frame[4 if (x, y - 1) not in metal and y <= 5 else 3 if y <= 6 else 2]
    stone: Grid = {}
    inside = _frame(stone, shape_mask("gem", 11), look, ("ink", "rail"), look.accent)
    _vessel(stone, inside, look.accent, 1.0, look, "y", True)
    grid.update({(x + middle - 5, y): color for (x, y), color in stone.items()})
    return grid, {}


def _divider(op, look: Look, w: int, h: int) -> tuple[Grid, dict]:
    grid: Grid = {}
    middle, y = w // 2, h // 2
    for x in range(1, w - 1):
        near = min(x, w - 1 - x)
        grid[x, y] = look.frame[2 if near < 6 else 3]
        grid[x, y + 1] = look.frame[0]
    stone: Grid = {}
    inside = _frame(stone, {(x, yy) for x in range(7) for yy in range(7) if abs(x - 3) + abs(yy - 3) <= 3},
                    look, ("ink",), look.accent)
    _vessel(stone, inside, look.accent, 1.0, look, "y", True)
    grid.update({(px + middle - 3, py + y - 3): color for (px, py), color in stone.items()})
    return grid, {}


_POINTER = ("#..........", "##.........", "#o#........", "#oo#.......", "#ooo#......", "#oooo#.....", "#ooooo#....",
            "#oooooo#...", "#ooooooo#..", "#oooooooo#.", "#ooooo#####", "#oo#oo#....", "#o#.#oo#...", "##..#oo#...", ".....##....")


def _cursor(op, look: Look, w: int, h: int) -> tuple[Grid, dict]:
    grid: Grid = {}
    warm = ramp(look.accent)
    for y, row in enumerate(_POINTER):
        for x, bit in enumerate(row):
            if bit == "#":
                grid[x, y] = look.frame[0]
            elif bit == "o":
                shade = (x + 1 < len(row) and row[x + 1] == "#") or y >= 10
                grid[x, y] = warm[4] if shade else (255, 252, 244, 255)
    return grid, {"hotspot": [0, 0]}


def _label(op, look: Look, w: int, h: int) -> tuple[Grid, dict]:
    pixels, _ = text_pixels(str(op.get("label", "")))
    light = parse_color(op["color"]) if "color" in op else (255, 252, 244, 255)
    grid: Grid = {}
    if op.get("on", "scene") not in ("scene", "panel"):
        raise ValueError("on must be scene (outlined, for any background) or panel (plain, for the content color)")
    if op.get("on") == "panel":
        color, shadow = text_colors(look.content, look.frame[0])
        for x, y in pixels if shadow else ():
            grid[x + 2, y + 4] = shadow
        return {**grid, **{(x + 1, y + 3): light if "color" in op else color for x, y in pixels}}, {}
    for x, y in pixels:
        for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1)):
            grid[x + 1 + dx, y + 3 + dy] = look.frame[0]
    for x, y in pixels:
        grid[x + 1, y + 3] = light
    return grid, {}


_PARTS: Mapping[str, tuple[Any, tuple[int, int], tuple[int, int]]] = {
    # part: painter, default size, smallest size
    "panel": (_panel, (72, 56), (24, 24)), "button": (_button, (56, 20), (14, 12)), "slot": (_slot, (24, 24), (14, 14)),
    "bar": (_bar, (72, 14), (16, 5)), "gauge": (_gauge, (17, 17), (7, 7)), "banner": (_banner, (112, 22), (40, 14)),
    "tab": (_tab, (48, 16), (16, 12)), "checkbox": (_checkbox, (16, 16), (14, 14)), "knob": (_knob, (11, 11), (9, 9)),
    "crest": (_crest, (37, 10), (37, 10)), "divider": (_divider, (56, 7), (24, 7)), "cursor": (_cursor, (11, 15), (11, 15)),
    "label": (_label, (1, 1), (1, 1)),
}
PARTS = tuple(_PARTS)
_LOOK_FIELDS = {"style", "frame", "content", "accent", "pattern"}
_PART_FIELDS = {
    "panel": {"corners"}, "button": {"state", "label", "icon"}, "slot": {"state"},
    "bar": {"level", "segments", "layer", "label"}, "gauge": {"shape", "level", "ring", "fill"},
    "banner": {"label", "curve"}, "tab": {"state", "label"}, "checkbox": {"state"}, "knob": set(),
    "crest": set(), "divider": set(), "cursor": set(), "label": {"label", "color", "on"},
}


def _need(inside: Mask, op, rows: int) -> None:
    height = 0 if not inside else bounds(inside)[3] - bounds(inside)[1] + 1
    if height < rows:
        raise ValueError(f"This {op.get('part', 'part')} has {height} rows left inside its frame and needs {rows}: increase h or w")


def paint_part(op: Mapping[str, Any], palette=None) -> tuple[Grid, int, int, dict]:
    """Return pixels, width, height and layout data (content box, slice margins) of one part."""
    from pixelai.schema import UNIVERSAL_OP_FIELDS

    part = op.get("part", "panel")
    if part not in _PARTS:
        raise ValueError(f"Unknown interface part {part!r}. Choose from {', '.join(PARTS)}")
    allowed = {"part", "x", "y", "w", "h"} | _LOOK_FIELDS | _PART_FIELDS[part]
    extra = sorted(set(op) - allowed - set(UNIVERSAL_OP_FIELDS))
    if extra:
        raise ValueError(f"{part} does not use {', '.join(extra)}. It accepts {', '.join(sorted(allowed))}")
    states = PART_STATES.get(part)
    if states and op.get("state", states[0]) not in states:
        raise ValueError(f"Unknown {part} state {op['state']!r}. Choose from {', '.join(states)}")
    look = make_look(**{key: op.get(key) for key in _LOOK_FIELDS - {"style"}}, style=op.get("style", "metal"), palette=palette)
    painter, size, least = _PARTS[part]
    if part == "gauge" and "w" in op:
        size = (op["w"], op["w"])
    if part == "knob" and "w" in op:
        size = (op["w"], op["w"])
    w, h = op.get("w", size[0]), op.get("h", size[1])
    if type(w) is not int or type(h) is not int or w < least[0] or h < least[1]:
        raise ValueError(f"{part} needs whole pixel sizes of at least {least[0]}x{least[1]}, got {w}x{h}")
    grid, info = painter({"part": part, **op}, look, w, h)
    if "size" in info:
        w, h = info.pop("size")
    if part in ("gauge", "label") and grid:
        _, _, right, low = bounds(set(grid))
        w, h = right + 1, low + 1
    return grid, w, h, info


def draw_ui_part(canvas, x: int, y: int, palette, op) -> None:
    grid, _, _, _ = paint_part({k: v for k, v in op.items() if k != "op"}, palette)
    for (px, py), color in sorted(grid.items()):
        canvas.set_pixel(x + px, y + py, color)
