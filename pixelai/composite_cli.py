"""CLI for compositing PNG and animated GIF layers into scenes or sprites."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pixelai import filters
from pixelai.canvas import Canvas, RGBA
from pixelai.color import parse_color
from pixelai.compose import compose_sheet, pack_frames
from pixelai.exporter import export_gif, export_png
from pixelai.filter_cli import load_image_frames


@dataclass(frozen=True)
class CompositeLayerSpec:
    """Parsed CLI specification for one composited layer."""

    path: Path
    x: int = 0
    y: int = 0
    alpha: float = 1.0
    flip_h: bool = False
    flip_v: bool = False
    align: str = "top-left"


def parse_composite_layer(raw: str) -> CompositeLayerSpec:
    """Parse ``PATH[:key=val...]`` into a :class:`CompositeLayerSpec`.

    Supported keys: ``x``, ``y``, ``alpha`` (0..1), ``flip`` (``h``, ``v``, ``hv``),
    ``align`` (``top-left``, ``center``, ``bottom-center``).
    """
    parts = raw.split(":")
    path_parts: list[str] = []
    opts: dict[str, str] = {}
    for part in parts:
        if "=" in part:
            k, v = part.split("=", 1)
            k_low = k.strip().lower()
            if k_low in {"x", "y", "alpha", "flip", "align"}:
                opts[k_low] = v.strip()
                continue
        path_parts.append(part)

    path = Path(":".join(path_parts))
    x = int(opts.get("x", "0"))
    y = int(opts.get("y", "0"))
    alpha = max(0.0, min(1.0, float(opts.get("alpha", "1.0"))))
    flip_raw = opts.get("flip", "").lower()
    flip_h = "h" in flip_raw
    flip_v = "v" in flip_raw
    align = opts.get("align", "top-left").lower()
    if align not in {"top-left", "center", "bottom-center"}:
        raise ValueError(f"Unsupported align '{align}'. Use top-left, center, or bottom-center.")
    return CompositeLayerSpec(
        path=path,
        x=x,
        y=y,
        alpha=alpha,
        flip_h=flip_h,
        flip_v=flip_v,
        align=align,
    )


def _blend_over(dst: RGBA, src: RGBA, opacity: float) -> RGBA:
    sa = (src[3] / 255.0) * opacity
    if sa <= 0.0:
        return dst
    da = dst[3] / 255.0
    out_a = sa + da * (1.0 - sa)
    if out_a <= 0.0:
        return (0, 0, 0, 0)
    r = int(round((src[0] * sa + dst[0] * da * (1.0 - sa)) / out_a))
    g = int(round((src[1] * sa + dst[1] * da * (1.0 - sa)) / out_a))
    b = int(round((src[2] * sa + dst[2] * da * (1.0 - sa)) / out_a))
    return (
        max(0, min(255, r)),
        max(0, min(255, g)),
        max(0, min(255, b)),
        max(0, min(255, int(round(out_a * 255.0)))),
    )


def _blit_layer(dst: Canvas, src: Canvas, spec: CompositeLayerSpec) -> None:
    if spec.align == "center":
        ox = (dst.width - src.width) // 2 + spec.x
        oy = (dst.height - src.height) // 2 + spec.y
    elif spec.align == "bottom-center":
        ox = (dst.width - src.width) // 2 + spec.x
        oy = (dst.height - src.height) + spec.y
    else:
        ox = spec.x
        oy = spec.y

    sw, sh = src.width, src.height
    for sy in range(sh):
        dy = oy + sy
        if dy < 0 or dy >= dst.height:
            continue
        src_y = (sh - 1 - sy) if spec.flip_v else sy
        for sx in range(sw):
            dx = ox + sx
            if dx < 0 or dx >= dst.width:
                continue
            src_x = (sw - 1 - sx) if spec.flip_h else sx
            px = src.get_pixel(src_x, src_y)
            if px[3] == 0:
                continue
            if px[3] == 255 and spec.alpha >= 1.0:
                dst.set_pixel(dx, dy, px)
            else:
                dst.set_pixel(dx, dy, _blend_over(dst.get_pixel(dx, dy), px, spec.alpha))


def render_composite_frames(
    layers: list[CompositeLayerSpec],
    *,
    width: int | None = None,
    height: int | None = None,
    frames: int | None = None,
    bg: RGBA | None = None,
    scale: int = 1,
) -> tuple[list[Canvas], list[int]]:
    """Composite ``layers`` (PNG or animated GIF) back-to-front."""
    if not layers:
        raise ValueError("At least one --layer is required.")

    loaded: list[tuple[CompositeLayerSpec, list[Canvas], list[int]]] = []
    for spec in layers:
        layer_frames, durations, _ = load_image_frames(spec.path)
        loaded.append((spec, layer_frames, durations))

    out_w = width if width is not None else max(fs[0].width for _, fs, _ in loaded)
    out_h = height if height is not None else max(fs[0].height for _, fs, _ in loaded)
    if out_w <= 0 or out_h <= 0:
        raise ValueError("Output dimensions must be positive.")

    total_frames = frames if frames is not None else max(len(fs) for _, fs, _ in loaded)
    if total_frames < 1:
        raise ValueError("--frames must be >= 1.")

    # Use durations from the first animated layer if available
    ref_durations = next((durs for _, fs, durs in loaded if len(fs) > 1), [100])
    durations_out = [ref_durations[i % len(ref_durations)] for i in range(total_frames)]

    s = max(1, int(scale))
    result: list[Canvas] = []
    for i in range(total_frames):
        canvas = Canvas(out_w, out_h)
        if bg is not None:
            canvas.pixels = [bg] * (out_w * out_h)
        for spec, layer_frames, _ in loaded:
            src = layer_frames[i % len(layer_frames)]
            _blit_layer(canvas, src, spec)
        if s > 1:
            canvas = filters.scale(canvas, s)
        result.append(canvas)

    return result, durations_out


def _cmd_composite(args: Any) -> int:
    specs = [parse_composite_layer(item) for item in args.layer]
    bg_rgba = parse_color(args.bg) if args.bg else None
    frames, durations = render_composite_frames(
        specs,
        width=args.width,
        height=args.height,
        frames=args.frames,
        bg=bg_rgba,
        scale=args.scale,
    )

    outputs: dict[str, Any] = {
        "ok": True,
        "command": "composite",
        "frame_count": len(frames),
        "width": frames[0].width,
        "height": frames[0].height,
        "layers": len(specs),
    }

    if args.output:
        out_path = Path(args.output)
        if out_path.suffix.lower() == ".gif" or len(frames) > 1 and out_path.suffix.lower() == ".gif":
            fps = args.fps if args.fps is not None else max(1, int(round(1000.0 / max(1, durations[0]))))
            export_gif(frames, out_path, fps=fps)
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
            f"Composited {len(specs)} layer(s) into {len(frames)} frame(s) "
            f"({frames[0].width}x{frames[0].height}) -> {target}"
        )
    return 0


def register(subparsers: Any) -> None:
    """Register the ``composite`` subcommand."""
    p = subparsers.add_parser(
        "composite",
        help="Stack and alpha-blend PNG or animated GIF layers into a single PNG, GIF, or spritesheet.",
        description=(
            "Composite multiple PNG or animated GIF layers back-to-front with per-layer offsets, "
            "alignment, opacity, and flips. Static PNG layers hold across animated GIF frames."
        ),
    )
    p.add_argument(
        "--layer",
        action="append",
        required=True,
        help=(
            "Layer spec 'PATH[:x=0:y=0:alpha=1.0:flip=h|v|hv:align=top-left|center|bottom-center]' "
            "(repeatable, back-to-front)."
        ),
    )
    p.add_argument("-o", "--output", help="Output PNG or animated GIF path.")
    p.add_argument("--sheet", help="Optional output PNG path for a labeled contact sheet.")
    p.add_argument("--pack", help="Optional output PNG path for a transparent game spritesheet.")
    p.add_argument("--cols", type=int, default=None, help="Column count for --sheet or --pack.")
    p.add_argument("--width", type=int, default=None, help="Output canvas width (defaults to widest layer).")
    p.add_argument("--height", type=int, default=None, help="Output canvas height (defaults to tallest layer).")
    p.add_argument("--frames", type=int, default=None, help="Override total frame count.")
    p.add_argument("--fps", type=int, default=None, help="GIF frames per second (defaults to source GIF timing).")
    p.add_argument("--bg", default=None, help="Optional solid background hex color (e.g. '#141824').")
    p.add_argument("--scale", type=int, default=1, help="Nearest-neighbor integer upscale factor (default: 1).")
    p.add_argument("--json", action="store_true", help="Print JSON summary to stdout.")
    p.set_defaults(func=_cmd_composite)
