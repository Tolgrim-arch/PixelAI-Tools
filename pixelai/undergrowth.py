"""``nature_rig`` bushes and grass, drawn by the ``greenery`` op with the rig's own default sizes."""

from typing import Any

from pixelai.canvas import Canvas
from pixelai.color import RGBA
from pixelai.greenery import draw_greenery

# nature_rig kind or grass variant: greenery kind, default width and height
_KINDS = {"bush": ("bush", 64, 52), "tuft": ("tuft", 24, 16), "patch": ("island", 64, 40)}


def draw_undergrowth(canvas: Canvas, x: int, y: int, palette: dict[str, RGBA], op: dict[str, Any], frame: int = 0) -> None:
    name = "bush" if op.get("kind") == "bush" else str(op.get("variant", "tuft")).lower()
    if name not in _KINDS:
        raise ValueError(f"Unknown grass variant: {name!r}; choose tuft or patch, or use the greenery op for tiles and edges")
    kind, w, h = _KINDS[name]
    draw_greenery(canvas, x, y, palette, {"w": w, "h": h, **op, "kind": kind}, frame)
