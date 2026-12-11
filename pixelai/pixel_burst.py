"""Pixel-perfect, reusable drawing op for the crafted pixel burst."""

from functools import lru_cache
import json

from pixelai.canvas import Canvas
from pixelai.color import TRANSPARENT, parse_color
from pixelai.filters import scale as scale_canvas
from pixelai.resources import library_root


@lru_cache(maxsize=1)
def _template():
    return json.loads((library_root() / "effects" / "pixel-burst.json").read_text(encoding="utf-8"))


def _integer(value, field, minimum=None, maximum=None):
    if type(value) is not int:
        raise ValueError(f"pixel_burst.{field} must be an integer")
    if (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
        bounds = f"{minimum}–{maximum}" if maximum is not None else f">= {minimum}"
        raise ValueError(f"pixel_burst.{field} must be {bounds}")
    return value


def draw(canvas: Canvas, op: dict, palette: dict, frame_index: int) -> None:
    """Draw one stage without erasing destination pixels in transparent areas."""
    x = _integer(op["x"], "x")
    y = _integer(op["y"], "y")
    factor = _integer(op.get("scale", 1), "scale", 1, 8)
    if "age" in op and "start" in op:
        raise ValueError("pixel_burst: choose age or start, not both")
    age = (_integer(op["age"], "age", 0) if "age" in op
           else frame_index - _integer(op.get("start", 0), "start", 0))
    template = _template()
    overrides = op.get("colors", {})
    if not isinstance(overrides, dict):
        raise ValueError("pixel_burst.colors must be an object")
    unknown = overrides.keys() - template["colors"].keys()
    if unknown:
        raise ValueError(f"pixel_burst.colors has unknown roles: {', '.join(sorted(unknown))}")
    colors = {k: parse_color(v) for k, v in template["colors"].items()}
    colors.update({k: parse_color(v, palette) for k, v in overrides.items()})
    if any(c[3] != 255 or any(not 0 <= v <= 255 for v in c[:3]) for c in colors.values()):
        raise ValueError("pixel_burst.colors must be opaque RGB colors")
    if not 0 <= age < len(template["frames"]):
        return

    tile = Canvas(template["width"], template["height"])
    for item in template["frames"][age]:
        color = TRANSPARENT if item["color"] == "transparent" else colors[item["color"]]
        match item["op"]:
            case "polygon":
                tile.draw_polygon(item["points"], color, filled=True)
            case "rect":
                tile.draw_rect(item["x"], item["y"], item["w"], item["h"], color, filled=True)
            case "line":
                tile.draw_line(item["x0"], item["y0"], item["x1"], item["y1"], color)
            case _:
                raise ValueError(f"Unknown pixel_burst template op: {item['op']!r}")
    ox, oy = template["origin"]
    canvas.blit(scale_canvas(tile, factor), x - ox * factor, y - oy * factor)
