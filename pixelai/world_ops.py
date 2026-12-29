"""The ``terrain`` op: read its fields, then paint a seamless tile, a Wang atlas or a whole map."""

from __future__ import annotations

from typing import Any

from pixelai.canvas import Canvas
from pixelai.color import RGBA
from pixelai.ground import GROUNDS, tones_of
from pixelai.ground_tiles import ALTERNATES, LEGEND, SIZES, order, paint_map, paint_tile
from pixelai.kerbs import FLOOR, lay_kerbs
from pixelai.scenery_brush import Lamp
from pixelai.walls import MARKS, RAISED, floor_under, raise_walls, wall_tones

KINDS = ("tile", "atlas", "map")
FRAMES = 8  # one loop of water or of a moving backdrop
LOOPS = {"terrain": FRAMES, "scenery": FRAMES, "backdrop": FRAMES, "landscape": 24}  # a camera needs more steps than water
MAX_MAP = 640


def loop_frames(op: dict[str, Any]) -> int:
    """Frames of the loop that an op of this family asks for, or 0 when it is still."""
    return LOOPS.get(str(op.get("op")), 0) if op.get("animate") else 0


def _whole(op, field, default, low, high) -> int:
    value = op.get(field, default)
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"terrain {field} must be a whole number from {low} to {high}, not {value!r}")
    return value


def _ground(name, field="ground") -> str:
    if name not in GROUNDS:
        raise ValueError(f"terrain {field} must be one of {', '.join(GROUNDS)}, not {name!r}")
    return name


def _cell(name, field: str) -> str:
    """What a cell of a map may be: a ground, or something that stands higher than it."""
    return name if name in RAISED else _ground(name, field)


def _colors(op: dict[str, Any], palette: dict[str, RGBA]) -> dict[str, dict[str, RGBA]]:
    return {name: (wall_tones if name in RAISED else tones_of)(_cell(name, "colors"), color, palette) for name, color in op.get("colors", {}).items()}


def read_map(op: dict[str, Any]) -> list[list[str]]:
    legend = {**LEGEND, **MARKS, **op.get("legend", {})}
    rows = op.get("rows")
    if not isinstance(rows, list) or not rows or not all(isinstance(row, str) and row for row in rows):
        raise ValueError('terrain map needs rows, one letter per cell, such as ["ggg", "gww"]')
    if len({len(row) for row in rows}) != 1:
        raise ValueError("terrain rows must all have the same length")
    unknown = sorted({mark for row in rows for mark in row} - set(legend))
    if unknown:
        raise ValueError(f"terrain rows use {unknown[0]!r}, which is not in the legend: "
                         + ", ".join(f"{mark} {name}" for mark, name in legend.items()))
    return [[_cell(legend[mark], "legend") for mark in row] for row in rows]


def shining(rows: list[list[str]]) -> list[str]:
    """The grounds of a map that give light, such as lava."""
    return sorted({name for row in rows for name in row if name in GROUNDS and GROUNDS[name].glows})


def shore_lamps(rows: list[list[str]], n: int) -> list[Lamp]:
    """Every second cell of the shore of what gives light, because it lights what is around it."""
    lamps = []
    for name in shining(rows):
        cells = {(a, b) for b, row in enumerate(rows) for a, cell in enumerate(row) if cell == name}
        shore = [(a, b) for a, b in sorted(cells) if (a + b) % 2 == 0 and any(
            0 <= a + i < len(rows[0]) and 0 <= b + j < len(rows) and (a + i, b + j) not in cells for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        lamps += [Lamp(a * n + n // 2, b * n + n // 2, round(1.9 * n), "ember") for a, b in shore]
    return lamps


def _shine(canvas: Canvas, x: int, y: int, rows: list[list[str]], n: int, tones: dict[str, dict[str, RGBA]]) -> None:
    """What gives light keeps its colors in the dark, and lights its shore."""
    canvas.attachments += [{"type": "glow", "colors": [list(color) for color in (tones.get(name) or tones_of(name)).values()]} for name in shining(rows)]
    canvas.attachments += [{"type": "lamp", "at": [x + lamp.x, y + lamp.y], "radius": lamp.radius, "tint": lamp.tint} for lamp in shore_lamps(rows, n)]


def draw_terrain(canvas: Canvas, x: int, y: int, palette: dict[str, RGBA], op: dict[str, Any], frame: int = 0, frames: int = 1) -> None:
    kind = op.get("kind", "tile")
    if kind not in KINDS:
        raise ValueError(f"terrain kind must be one of {', '.join(KINDS)}, not {kind!r}")
    n, seed = _whole(op, "tile_size", 16, 16, 32), _whole(op, "seed", 0, -(2 ** 31), 2 ** 31)
    if n not in SIZES:
        raise ValueError(f"terrain tile_size must be one of {', '.join(map(str, SIZES))}, not {n}")
    tones = _colors(op, palette)
    phase = (frame % frames) / frames if op.get("animate") else 0.0
    look = {"seed": seed, "phase": phase, "tones": tones}
    if kind == "map":
        rows = read_map(op)
        if max(len(rows), len(rows[0])) * n > MAX_MAP:
            raise ValueError(f"a terrain map can be up to {MAX_MAP} pixels on each side; use fewer cells or a smaller tile_size")
        pixels, w, _ = paint_map(floor_under(rows), n, seed=seed, phase=phase, tones={name: own for name, own in tones.items() if name not in RAISED})
        place(canvas, x, y, pixels, w)
        lay_kerbs(canvas, x, y, rows, n, tones.get(FLOOR) or tones_of(FLOOR), tones.get("wall") or wall_tones("wall"), seed)
        raise_walls(canvas, x, y, rows, n, seed=seed, tones=tones)
        _shine(canvas, x, y, rows, n, tones)
        return
    ground = _ground(op.get("ground", "grass"))
    if kind == "tile":
        upper, lower, mask = ground, None, 15
        if "on" in op:
            upper, lower = order(ground, _ground(op["on"], "on"))
            mask = _whole(op, "mask", 15, 0, 15)
        elif "mask" in op:
            raise ValueError('terrain mask needs a second ground, such as "on": "water"')
        place(canvas, x, y, paint_tile(upper, lower, n, mask, variant=_whole(op, "variant", 0, 0, ALTERNATES - 1), **look), n)
        return
    if "on" not in op:
        raise ValueError('a terrain atlas needs a second ground, such as "on": "water"')
    upper, lower = order(ground, _ground(op["on"], "on"))
    for mask in range(16):
        place(canvas, x + mask % 4 * n, y + mask // 4 * n, paint_tile(upper, lower, n, mask, **look), n)


def place(canvas: Canvas, x: int, y: int, pixels, w: int) -> None:
    """Paint finished rows of pixels. None leaves what is behind."""
    if (x, y, w, len(pixels)) == (0, 0, canvas.width, len(canvas.pixels)) and canvas.is_plain() and None not in pixels:
        canvas.pixels[:] = pixels  # a whole picture at once: a scene of eight frames would spend a second here
        canvas.no_outline.update(range(len(pixels)))
        canvas.shadow_pixels.clear()
        canvas.shaded.clear()
        return
    before = canvas.mark_no_outline
    canvas.mark_no_outline = True  # ground meets ground: an outline would draw the grid
    for i, color in enumerate(pixels):
        if color and canvas.in_bounds(x + i % w, y + i // w):
            canvas.set_pixel(x + i % w, y + i // w, color)
    canvas.mark_no_outline = before
