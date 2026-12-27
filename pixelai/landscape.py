"""The ``landscape`` op: a side view made of planes, for platform games, battles and title screens.

Each plane has one number, its distance. The farther it is, the more haze it takes and the slower it scrolls, so that
number gives depth twice: in the still picture and in motion. Places are in ``landscape_biomes``, hours in ``landscape_sky``.
"""

from __future__ import annotations

from dataclasses import replace
from functools import lru_cache
import math
from typing import Any, Sequence

from pixelai.canvas import Canvas
from pixelai.color import RGBA
from pixelai.color_economy import share_colors
from pixelai.landscape_biomes import BIOMES
from pixelai.landscape_plane import Plane
from pixelai.landscape_sky import AIRS
from pixelai.landscape_view import FLOOR, SEASONS, Layer, View
from pixelai.mood import WORDS as HOUR_WORDS, palette_at
from pixelai.repaint import repaint_map
from pixelai.world_ops import LOOPS, place

SIZE = (320, 180)  # six times this is 1080p, and twelve times is 4K
SMALLEST, LARGEST = (128, 72), (640, 360)
COLORS = 36  # for the whole picture; see docs/color-and-light.md
FRAMES = LOOPS["landscape"]  # one trip of the camera, there and back
Pixels = list[RGBA | None]


@lru_cache(maxsize=8)
def layers_of(biome: str, hour: str, w: int, h: int, seed: int, season: str = "summer", floor: float = FLOOR, colors: int = COLORS) -> tuple[Layer, ...]:
    """The finished planes, from the sky to the front, with one short palette for all of them."""
    view = View(w, h, seed, hour, season, floor)
    BIOMES[biome].draw(view)
    for layer in view.layers:
        _share([layer.plane], layer.colors)
    _share([layer.plane for layer in view.layers], colors)
    return tuple(view.layers)


def _share(planes: Sequence[Plane], colors: int) -> None:
    same = share_colors([([color or (0, 0, 0, 0) for color in plane.pixels()], plane.w) for plane in planes], colors)
    for plane in planes:
        plane.px = {spot: same[color] for spot, color in plane.px.items()}


def repainted(layers: Sequence[Layer], palette: list[RGBA], hour: str) -> list[Layer]:
    """The same planes with another palette, moved to their hour. The picture they make decides, so a plane never melts into the one behind it."""
    colors = {color for layer in layers for color in layer.plane.px.values()}
    done = repaint_map([(flatten(layers), layers[0].plane.w)], palette_at(palette, hour), colors)
    return [replace(layer, plane=layer.plane.recolored(done)) for layer in layers]


def flatten(layers: Sequence[Layer], camera: float = 0.0) -> Pixels:
    """What the player sees when the camera has moved ``camera`` pixels to the right."""
    w, h = layers[0].plane.w, layers[0].plane.h
    seen: Pixels = [None] * (w * h)
    for layer in layers:
        pixels, shift = layer.plane.pixels(), round(camera * layer.speed) % w
        if shift:
            pixels = [color for y in range(0, w * h, w) for color in pixels[y + shift:y + w] + pixels[y:y + shift]]
        seen = [new or old for new, old in zip(pixels, seen)]
    return seen


def camera_at(frame: int, frames: int, pan: float) -> float:
    """A trip that leaves slowly, turns round and comes back, so any distance loops."""
    return pan * (1 - math.cos(math.tau * (frame % frames) / frames)) / 2


def _choice(op: dict[str, Any], field: str, known, default: str) -> str:
    value = str(op.get(field, default)).strip().lower()
    value = HOUR_WORDS.get(value, value) if field == "hour" else value
    if value not in known:
        raise ValueError(f"landscape {field} must be one of {', '.join(known)}, not {op.get(field)!r}")
    return value


def _number(op: dict[str, Any], field: str, default, low, high, kind=int):
    value = op.get(field, default)
    if isinstance(value, bool) or not isinstance(value, (int, float) if kind is float else int) or not low <= value <= high:
        raise ValueError(f"landscape {field} must be a {'number' if kind is float else 'whole number'} from {low} to {high}, not {value!r}")
    return kind(value)


def read_landscape(op: dict[str, Any], w: int, h: int) -> tuple:
    """The fields of the op as the arguments of ``layers_of``."""
    w, h = _number(op, "w", w, SMALLEST[0], LARGEST[0]), _number(op, "h", h, SMALLEST[1], LARGEST[1])
    if not 1.2 <= w / h <= 4:
        raise ValueError(f"a landscape is wider than tall: {w}x{h} does not fit. Use for example {SIZE[0]}x{SIZE[1]}, 256x144 or 480x270")
    return (_choice(op, "biome", BIOMES, "mountains"), _choice(op, "hour", AIRS, "noon"), w, h, _number(op, "seed", 1, 0, 2 ** 31),
            _choice(op, "season", SEASONS, "summer"), _number(op, "floor", FLOOR, 0, 0.45, float), _number(op, "colors", COLORS, 16, 96))


def draw_landscape(canvas: Canvas, x: int, y: int, op: dict[str, Any], frame: int = 0, frames: int = 1) -> None:
    fields = read_landscape(op, canvas.width - x, canvas.height - y)
    layers, canvas.hour = layers_of(*fields), canvas.hour or fields[1]
    names = [layer.name for layer in layers]
    for field in ("only", "skip"):
        unknown = [name for name in op.get(field, []) if name not in names]
        if unknown:
            raise ValueError(f"landscape {field} names {unknown[0]!r}, which is not a plane of this one: {', '.join(names)}")
    shown = [layer for layer in layers if layer.name in op.get("only", names) and layer.name not in op.get("skip", [])]
    if not shown:
        raise ValueError("landscape only and skip leave no plane to draw")
    w = layers[0].plane.w
    pan = _number(op, "pan", w / 3 if op.get("animate") else 0.0, 0, 4 * w, float)
    camera = camera_at(frame, frames, pan) if op.get("animate") else pan
    place(canvas, x, y, flatten(shown, camera), w)
