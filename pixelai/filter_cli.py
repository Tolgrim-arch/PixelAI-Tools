"""Standalone CLI post-processing filter pipeline for PNG sprites and animated GIFs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageSequence

from pixelai import filters as flt
from pixelai.canvas import Canvas
from pixelai.color import parse_color
from pixelai.exporter import export_gif, export_png
from pixelai.pixelate import resize_pixel


def load_image_frames(path: str | Path) -> tuple[list[Canvas], list[int], int]:
    """Load a PNG or animated GIF into Canvas frames with per-frame durations (ms) and loop count."""
    p = Path(path)
    frames: list[Canvas] = []
    durations: list[int] = []
    with Image.open(p) as img:
        loop = int(img.info.get("loop", 0))
        is_animated = bool(getattr(img, "is_animated", False)) and getattr(img, "n_frames", 1) > 1
        if is_animated:
            for frame in ImageSequence.Iterator(img):
                rgba = frame.convert("RGBA")
                c = Canvas(rgba.width, rgba.height)
                c.pixels = list(rgba.get_flattened_data()) if hasattr(rgba, "get_flattened_data") else list(rgba.getdata())
                frames.append(c)
                durations.append(max(20, int(frame.info.get("duration", img.info.get("duration", 100)))))
        else:
            rgba = img.convert("RGBA")
            c = Canvas(rgba.width, rgba.height)
            c.pixels = list(rgba.get_flattened_data()) if hasattr(rgba, "get_flattened_data") else list(rgba.getdata())
            frames.append(c)
            durations.append(100)
    return frames, durations, loop


def _parse_wh(raw: str) -> tuple[int, int]:
    parts = raw.lower().replace("×", "x").split("x")
    if len(parts) != 2:
        raise ValueError(f"Expected WxH (e.g. 64x64), got {raw!r}")
    w, h = int(parts[0]), int(parts[1])
    if w <= 0 or h <= 0:
        raise ValueError(f"Dimensions must be positive, got {raw!r}")
    return w, h


def _parse_crop(raw: str) -> tuple[int, int, int, int]:
    parts = [int(v.strip()) for v in raw.split(",")]
    if len(parts) != 4:
        raise ValueError(f"Expected x,y,w,h for --crop, got {raw!r}")
    return parts[0], parts[1], parts[2], parts[3]


def _flip_canvas(canvas: Canvas, flip_h: bool = False, flip_v: bool = False) -> Canvas:
    out = Canvas(canvas.width, canvas.height)
    for y in range(canvas.height):
        sy = (canvas.height - 1 - y) if flip_v else y
        for x in range(canvas.width):
            sx = (canvas.width - 1 - x) if flip_h else x
            out.set_pixel(x, y, canvas.get_pixel(sx, sy))
    return out


def apply_filter_pipeline(canvas: Canvas, args: Any) -> Canvas:
    """Apply requested post-processing filters to a single Canvas in deterministic order."""
    out = canvas

    if getattr(args, "remove_bg", False):
        out = flt.remove_bg(out, tol=float(getattr(args, "bg_tol", 28.0)))

    erode_n = int(getattr(args, "erode", 0) or 0)
    if erode_n > 0:
        out = flt.erode(out, n=erode_n)

    crop_raw = getattr(args, "crop", None)
    if crop_raw:
        cx, cy, cw, ch = _parse_crop(crop_raw)
        out = flt.crop(out, cx, cy, cw, ch)

    if getattr(args, "cleanup", False):
        out = flt.cleanup(
            out,
            tol=float(getattr(args, "cleanup_tol", 60.0)),
            keep_lone=bool(getattr(args, "keep_lone", False)),
        )

    if getattr(args, "trim", False):
        out = flt.trim(out, pad=int(getattr(args, "trim_pad", 0) or 0))

    resize_raw = getattr(args, "resize", None)
    if resize_raw:
        rw, rh = _parse_wh(resize_raw)
        out = resize_pixel(out, rw, rh, mode=str(getattr(args, "resize_mode", "mode")))

    q_colors = int(getattr(args, "quantize", 0) or 0)
    if q_colors > 0:
        out = flt.quantize(out, n=q_colors, dither=bool(getattr(args, "dither", False)))

    if getattr(args, "pixel_perfect", False):
        out = flt.pixel_perfect(out)

    if getattr(args, "smooth_edge", False):
        out = flt.smooth_edge(out, fill=True)

    if getattr(args, "rim_light", False):
        out = flt.rim_light(out)

    outline_hex = getattr(args, "outline", None)
    selout_lit_hex = getattr(args, "selout_lit", None)
    selout_shade_hex = getattr(args, "selout_shade", None)
    if outline_hex or (selout_lit_hex and selout_shade_hex):
        base_color = parse_color(outline_hex) if outline_hex else parse_color(selout_shade_hex)
        out = flt.outline(
            out,
            color=base_color,
            selout=bool(getattr(args, "selout", False)),
            directional_selout=bool(getattr(args, "directional_selout", False)),
            selout_lit=parse_color(selout_lit_hex) if selout_lit_hex else None,
            selout_shade=parse_color(selout_shade_hex) if selout_shade_hex else None,
            auto_pad=bool(getattr(args, "auto_pad", False)),
        )

    if getattr(args, "drop_shadow", False):
        out = flt.drop_shadow(out)

    if getattr(args, "flip_h", False) or getattr(args, "flip_v", False):
        out = _flip_canvas(out, flip_h=bool(getattr(args, "flip_h", False)), flip_v=bool(getattr(args, "flip_v", False)))

    pad_n = int(getattr(args, "pad", 0) or 0)
    if pad_n > 0:
        out = flt.pad(out, size=pad_n)

    scale_n = int(getattr(args, "scale", 1) or 1)
    if scale_n > 1:
        out = flt.scale(out, scale_n)

    return out


def _cmd_filter(args: Any) -> int:
    in_path = Path(args.input)
    out_path = Path(args.output)
    frames, durations, loop = load_image_frames(in_path)
    processed = [apply_filter_pipeline(f, args) for f in frames]

    # Normalize frame sizes if --trim produced varying dimensions across GIF frames
    if len(processed) > 1:
        max_w = max(f.width for f in processed)
        max_h = max(f.height for f in processed)
        normalized: list[Canvas] = []
        for f in processed:
            if f.width == max_w and f.height == max_h:
                normalized.append(f)
            else:
                c = Canvas(max_w, max_h)
                ox = (max_w - f.width) // 2
                oy = max_h - f.height
                c.blit(f, ox, oy)
                normalized.append(c)
        processed = normalized

    if out_path.suffix.lower() == ".gif" or len(processed) > 1:
        export_gif(processed, out_path, durations_ms=durations, loop=loop)
    else:
        export_png(processed[0], out_path)

    result = {
        "ok": True,
        "input": str(in_path),
        "output": str(out_path),
        "frames": len(processed),
        "width": processed[0].width,
        "height": processed[0].height,
    }
    if getattr(args, "json", False):
        print(json.dumps(result, indent=2))
    else:
        print(f"Filtered {len(processed)} frame(s) ({processed[0].width}x{processed[0].height}) -> {out_path}")
    return 0


def register(subparsers: Any) -> None:
    p = subparsers.add_parser(
        "filter",
        help="Apply composable pixel-art post-processing filters to any PNG sprite or animated GIF.",
        description=(
            "Run one or more pixel-art post-processing operations (remove-bg, erode, crop, trim, "
            "resize, quantize, cleanup, pixel-perfect, smooth-edge, rim-light, outline/selout, "
            "drop-shadow, flip, pad, scale) directly on an existing PNG or animated GIF."
        ),
    )
    p.add_argument("input", help="Input PNG or animated GIF file.")
    p.add_argument("-o", "--output", required=True, help="Output PNG or animated GIF path.")
    p.add_argument("--remove-bg", action="store_true", help="Flood-fill remove solid background from border.")
    p.add_argument("--bg-tol", type=float, default=28.0, help="Background color tolerance (default: 28.0).")
    p.add_argument("--erode", type=int, default=0, help="Erode silhouette alpha by N pixels.")
    p.add_argument("--crop", help="Crop region as x,y,w,h.")
    p.add_argument("--trim", action="store_true", help="Trim transparent border to tight bounding box.")
    p.add_argument("--trim-pad", type=int, default=0, help="Extra padding around --trim (default: 0).")
    p.add_argument("--resize", help="Resize canvas to WxH (e.g. 64x64).")
    p.add_argument("--resize-mode", choices=["mode", "nearest", "box"], default="mode", help="Downscale sampling mode (default: mode).")
    p.add_argument("--quantize", type=int, default=0, help="Quantize palette to N colors (0 = off).")
    p.add_argument("--dither", action="store_true", help="Enable Bayer dithering during --quantize.")
    p.add_argument("--cleanup", action="store_true", help="Remove stray 1px speckles and smooth isolated outliers.")
    p.add_argument("--cleanup-tol", type=float, default=60.0, help="Color tolerance for --cleanup (default: 60.0).")
    p.add_argument("--keep-lone", action="store_true", help="Keep isolated single pixels during --cleanup.")
    p.add_argument("--pixel-perfect", action="store_true", help="Remove L-shaped stair-step jaggies on 1px strokes.")
    p.add_argument("--smooth-edge", action="store_true", help="Smooth jagged silhouette edges.")
    p.add_argument("--rim-light", action="store_true", help="Brighten light-facing silhouette edge pixels.")
    p.add_argument("--outline", help="Add 1px external outline with hex color (e.g. #1a1218).")
    p.add_argument("--selout", action="store_true", help="Use selective tinted outline (selout) with --outline.")
    p.add_argument("--directional-selout", action="store_true", help="Use light-directional selout with --outline.")
    p.add_argument("--selout-lit", help="Explicit lit-side selout hex color.")
    p.add_argument("--selout-shade", help="Explicit shaded-side selout hex color.")
    p.add_argument("--auto-pad", action="store_true", help="Auto-pad 1px before outlining if sprite touches edge.")
    p.add_argument("--drop-shadow", action="store_true", help="Add subtle ground drop shadow.")
    p.add_argument("--flip-h", action="store_true", help="Flip sprite horizontally.")
    p.add_argument("--flip-v", action="store_true", help="Flip sprite vertically.")
    p.add_argument("--pad", type=int, default=0, help="Add N pixels of transparent padding on all sides.")
    p.add_argument("--scale", type=int, default=1, help="Nearest-neighbor integer upscale factor (default: 1).")
    p.add_argument("--json", action="store_true", help="Print JSON summary to stdout.")
    p.set_defaults(func=_cmd_filter)
