"""CLI for seamless multi-layer parallax scrolling animations."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pixelai.canvas import Canvas, RGBA
from pixelai.color import parse_color
from pixelai.compose import compose_sheet, load_png_as_canvas, pack_frames
from pixelai.exporter import export_gif, export_png
from pixelai.scene_ops import blit_scaled, wrap_blit


@dataclass(frozen=True)
class ParallaxLayerSpec:
    """Parsed CLI specification for one parallax layer."""

    path: Path
    speed: float = 1.0
    y_offset: int = 0


def parse_parallax_layer(raw: str) -> ParallaxLayerSpec:
    """Parse ``PATH[:SPEED[:Y_OFFSET]]`` into a :class:`ParallaxLayerSpec`."""
    parts = raw.rsplit(":", 2)
    if len(parts) == 1:
        return ParallaxLayerSpec(path=Path(parts[0]))
    if len(parts) == 2:
        try:
            speed = float(parts[1])
            return ParallaxLayerSpec(path=Path(parts[0]), speed=speed)
        except ValueError:
            return ParallaxLayerSpec(path=Path(raw))
    # 3 parts: check if last two are numeric
    try:
        speed = float(parts[1])
        y_offset = int(parts[2])
        return ParallaxLayerSpec(path=Path(parts[0]), speed=speed, y_offset=y_offset)
    except ValueError:
        try:
            speed = float(parts[2])
            return ParallaxLayerSpec(path=Path(f"{parts[0]}:{parts[1]}"), speed=speed)
        except ValueError:
            return ParallaxLayerSpec(path=Path(raw))


def render_parallax_frames(
    layers: list[ParallaxLayerSpec],
    *,
    width: int | None = None,
    height: int | None = None,
    frames: int = 16,
    scale: int = 1,
    bg: RGBA | None = None,
) -> list[Canvas]:
    """Render ``frames`` of seamless multi-layer parallax scrolling."""
    if not layers:
        raise ValueError("At least one --layer is required.")
    if frames < 1:
        raise ValueError("--frames must be >= 1.")
    s = max(1, int(scale))

    loaded = [(spec, load_png_as_canvas(spec.path)) for spec in layers]
    base_w = width if width is not None else loaded[0][1].width
    base_h = height if height is not None else loaded[0][1].height
    if base_w <= 0 or base_h <= 0:
        raise ValueError("Output dimensions must be positive.")

    out_w = base_w * s
    out_h = base_h * s
    result: list[Canvas] = []

    for frame_idx in range(frames):
        canvas = Canvas(out_w, out_h)
        if bg is not None:
            canvas.pixels = [bg] * (out_w * out_h)
        for spec, src in loaded:
            shift = -spec.speed * frame_idx
            if s == 1 and float(shift).is_integer():
                wrap_blit(canvas, src, shift_x=int(shift), y_offset=spec.y_offset)
            else:
                blit_scaled(
                    canvas,
                    src,
                    shift_x=shift,
                    scale=s,
                    y_offset=spec.y_offset * s,
                )
        result.append(canvas)
    return result


def _cmd_parallax(args: Any) -> int:
    layer_specs = [parse_parallax_layer(item) for item in args.layer]
    bg_rgba = parse_color(args.bg) if args.bg else None
    frames = render_parallax_frames(
        layer_specs,
        width=args.width,
        height=args.height,
        frames=args.frames,
        scale=args.scale,
        bg=bg_rgba,
    )

    outputs: dict[str, Any] = {
        "ok": True,
        "command": "parallax",
        "frame_count": len(frames),
        "width": frames[0].width,
        "height": frames[0].height,
        "scale": max(1, int(args.scale)),
        "layers": [
            {"path": str(spec.path), "speed": spec.speed, "y_offset": spec.y_offset}
            for spec in layer_specs
        ],
    }

    if args.output:
        out_path = Path(args.output)
        if out_path.suffix.lower() == ".gif":
            export_gif(frames, out_path, fps=args.fps)
        else:
            export_png(frames[0], out_path)
        outputs["output"] = str(out_path)

    if args.sheet:
        sheet_path = Path(args.sheet)
        items = [(frame, f"F{i}") for i, frame in enumerate(frames)]
        sheet_canvas = compose_sheet(items, cols=args.cols, scale=1)
        export_png(sheet_canvas, sheet_path)
        outputs["sheet"] = str(sheet_path)

    if args.pack:
        pack_path = Path(args.pack)
        packed, meta = pack_frames(frames, cols=args.cols)
        export_png(packed, pack_path)
        outputs["pack"] = str(pack_path)
        outputs["pack_meta"] = meta

    if not (args.output or args.sheet or args.pack):
        raise ValueError("Specify at least one output: -o/--output, --sheet, or --pack.")

    if args.json:
        print(json.dumps(outputs, indent=2))
    else:
        target = args.output or args.sheet or args.pack
        print(
            f"Saved {len(frames)} parallax frame(s) ({frames[0].width}x{frames[0].height}) -> {target}"
        )
    return 0


def register(subparsers: Any) -> None:
    """Register the ``parallax`` subcommand."""
    p = subparsers.add_parser(
        "parallax",
        help="Render a seamless multi-layer parallax scrolling GIF or spritesheet from PNG layers.",
        description=(
            "Compose multiple horizontally tileable PNG layers into a smooth parallax scrolling "
            "animation. With --scale > 1, sub-pixel scrolling keeps pixel blocks crisp while "
            "moving layers smoothly."
        ),
    )
    p.add_argument(
        "--layer",
        action="append",
        required=True,
        help=(
            "Layer spec 'PATH[:SPEED[:Y_OFFSET]]' (repeatable, back-to-front). "
            "Positive speed scrolls left (camera moving right); negative scrolls right."
        ),
    )
    p.add_argument("-o", "--output", help="Output GIF (animated) or PNG (first frame) path.")
    p.add_argument("--sheet", help="Optional output PNG path for a labeled contact sheet.")
    p.add_argument("--pack", help="Optional output PNG path for a transparent game spritesheet.")
    p.add_argument("--cols", type=int, default=None, help="Column count for --sheet or --pack.")
    p.add_argument("--width", type=int, default=None, help="Base viewport width in native pixels.")
    p.add_argument("--height", type=int, default=None, help="Base viewport height in native pixels.")
    p.add_argument("--frames", type=int, default=16, help="Number of animation frames (default: 16).")
    p.add_argument("--fps", type=int, default=12, help="GIF frames per second (default: 12).")
    p.add_argument(
        "--scale",
        type=int,
        default=1,
        help="Integer upscale factor; enables smooth sub-pixel parallax scrolling (default: 1).",
    )
    p.add_argument("--bg", default=None, help="Optional solid background hex color (e.g. '#1a1c2c').")
    p.add_argument("--json", action="store_true", help="Print JSON summary to stdout.")
    p.set_defaults(func=_cmd_parallax)
