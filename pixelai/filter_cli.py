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


def _parse_xy(raw: str, flag: str) -> tuple[int, int]:
    parts = [int(v.strip()) for v in raw.split(",")]
    if len(parts) != 2:
        raise ValueError(f"Expected dx,dy for {flag}, got {raw!r}")
    return parts[0], parts[1]


def _parse_seeds(raw: str | None) -> list[tuple[int, int]] | None:
    if not raw:
        return None
    seeds: list[tuple[int, int]] = []
    for item in raw.split(";"):
        item = item.strip()
        if not item:
            continue
        seeds.append(_parse_xy(item, "--bg-seeds"))
    return seeds or None


def _load_palette_arg(args: Any) -> list[tuple[int, int, int, int]] | None:
    pal_file = getattr(args, "palette_file", None)
    if pal_file:
        data = json.loads(Path(pal_file).read_text(encoding="utf-8"))
        if isinstance(data, dict) and "palette" in data:
            data = data["palette"]
        return [parse_color(c) for c in data]
    pal_name = getattr(args, "palette", None)
    if pal_name:
        from pixelai.palettes import get_palette

        pal = get_palette(pal_name)
        return [parse_color(c) for c in pal.values()] if isinstance(pal, dict) else [parse_color(c) for c in pal]
    return None


def _flip_canvas(canvas: Canvas, flip_h: bool = False, flip_v: bool = False) -> Canvas:
    out = Canvas(canvas.width, canvas.height)
    for y in range(canvas.height):
        sy = (canvas.height - 1 - y) if flip_v else y
        for x in range(canvas.width):
            sx = (canvas.width - 1 - x) if flip_h else x
            out.set_pixel(x, y, canvas.get_pixel(sx, sy))
    return out


def _rotate_canvas(canvas: Canvas, degrees: int) -> Canvas:
    deg = degrees % 360
    if deg == 0:
        return canvas
    w, h = canvas.width, canvas.height
    if deg == 90:
        out = Canvas(h, w)
        for y in range(h):
            for x in range(w):
                out.set_pixel(h - 1 - y, x, canvas.get_pixel(x, y))
        return out
    if deg == 180:
        return _flip_canvas(canvas, flip_h=True, flip_v=True)
    if deg == 270:
        out = Canvas(h, w)
        for y in range(h):
            for x in range(w):
                out.set_pixel(y, w - 1 - x, canvas.get_pixel(x, y))
        return out
    raise ValueError(f"Unsupported --rotate angle: {degrees} (expected 90, 180, or 270)")


def _shift_canvas(canvas: Canvas, dx: int, dy: int, wrap: bool = False) -> Canvas:
    w, h = canvas.width, canvas.height
    out = Canvas(w, h)
    for y in range(h):
        for x in range(w):
            sx = x - dx
            sy = y - dy
            if wrap:
                sx %= w
                sy %= h
                out.set_pixel(x, y, canvas.get_pixel(sx, sy))
            elif 0 <= sx < w and 0 <= sy < h:
                out.set_pixel(x, y, canvas.get_pixel(sx, sy))
    return out


def apply_filter_pipeline(canvas: Canvas, args: Any) -> Canvas:
    """Apply requested post-processing filters to a single Canvas in deterministic order."""
    from pixelai.pixelate import quantize_canvas, remove_bg as pix_remove_bg

    out = canvas

    if getattr(args, "remove_bg", False):
        out = pix_remove_bg(
            out,
            tol=float(getattr(args, "bg_tol", 28.0)),
            flood=not bool(getattr(args, "no_flood", False)),
            seeds=_parse_seeds(getattr(args, "bg_seeds", None)),
        )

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
    target_pal = _load_palette_arg(args)
    if q_colors > 0 or target_pal is not None:
        out, _pal = quantize_canvas(
            out,
            n=q_colors if q_colors > 0 else len(target_pal or []),
            palette=target_pal,
            dither=bool(getattr(args, "dither", False)),
            dither_width=float(getattr(args, "dither_width", 0.35)),
        )

    band_n = int(getattr(args, "band_dither", 0) or 0)
    if band_n > 1:
        out = flt.band_dither(out, bands=band_n, strip=float(getattr(args, "band_strip", 0.33)))

    if getattr(args, "pixel_perfect", False):
        out = flt.pixel_perfect(out)

    if getattr(args, "smooth_edge", False):
        out = flt.smooth_edge(out, fill=True)

    light_dir_raw = getattr(args, "light_dir", None)
    light_dir = _parse_xy(light_dir_raw, "--light-dir") if light_dir_raw else (-1, -1)

    if getattr(args, "rim_light", False):
        out = flt.rim_light(out, direction=light_dir)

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

    rotate_deg = int(getattr(args, "rotate", 0) or 0)
    if rotate_deg:
        out = _rotate_canvas(out, rotate_deg)

    shift_raw = getattr(args, "shift", None)
    if shift_raw:
        sdx, sdy = _parse_xy(shift_raw, "--shift")
        out = _shift_canvas(out, sdx, sdy, wrap=bool(getattr(args, "wrap", False)))

    pad_n = int(getattr(args, "pad", 0) or 0)
    if pad_n > 0:
        out = flt.pad(out, size=pad_n)

    text_str = getattr(args, "text", None)
    if text_str:
        tx, ty = _parse_xy(getattr(args, "text_pos", "2,2") or "2,2", "--text-pos")
        tcol = parse_color(getattr(args, "text_color", "#ffffff") or "#ffffff")
        tscale = max(1, int(getattr(args, "text_scale", 1) or 1))
        out.draw_bitmap_text(tx, ty, str(text_str), tcol, scale=tscale)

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

    result: dict[str, Any] = {
        "ok": True,
        "input": str(in_path),
        "output": str(out_path),
        "frames": len(processed),
        "width": processed[0].width,
        "height": processed[0].height,
    }

    compare_out = getattr(args, "compare_outlines", None)
    if compare_out:
        from pixelai.compose import compose_sheet

        base = processed[0]
        ld_raw = str(getattr(args, "light_dir", "-1,-1") or "-1,-1").split(",")
        ld = (int(float(ld_raw[0])), int(float(ld_raw[1]))) if len(ld_raw) >= 2 else (-1, -1)
        out_col = parse_color(args.outline) if getattr(args, "outline", None) else (26, 18, 24, 255)
        lit_col = parse_color(args.selout_lit) if getattr(args, "selout_lit", None) else None
        shade_col = parse_color(args.selout_shade) if getattr(args, "selout_shade", None) else None

        sel_v = flt.outline(
            base,
            color=out_col,
            selout=True,
            directional_selout=True,
            selout_lit=lit_col,
            selout_shade=shade_col,
            auto_pad=True,
        )
        rim_base = flt.rim_light(base, direction=ld)
        rim_sel_v = flt.outline(
            rim_base,
            color=out_col,
            selout=True,
            directional_selout=True,
            selout_lit=lit_col,
            selout_shade=shade_col,
            auto_pad=True,
        )
        sheet = compose_sheet(
            [(base, "LINELESS"), (sel_v, "SELOUT"), (rim_sel_v, "RIM+SELOUT")],
            cols=3,
            fit=192,
            gap=8,
        )
        export_png(sheet, compare_out)
        result["compare_outlines"] = str(compare_out)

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
            "resize, quantize/palette, cleanup, pixel-perfect, smooth-edge, rim-light, outline/selout, "
            "drop-shadow, flip, rotate, shift/wrap, pad, scale) directly on an existing PNG or animated GIF."
        ),
    )
    p.add_argument("input", help="Input PNG or animated GIF file.")
    p.add_argument("-o", "--output", required=True, help="Output PNG or animated GIF path.")
    p.add_argument("--remove-bg", action="store_true", help="Flood-fill remove solid background from border.")
    p.add_argument("--bg-tol", type=float, default=28.0, help="Background color tolerance (default: 28.0).")
    p.add_argument("--bg-seeds", help="Explicit flood-fill seed coordinates 'x1,y1;x2,y2' for interior background holes.")
    p.add_argument("--no-flood", action="store_true", help="Remove matching background color everywhere (including interior holes).")
    p.add_argument("--erode", type=int, default=0, help="Erode silhouette alpha by N pixels.")
    p.add_argument("--crop", help="Crop region as x,y,w,h.")
    p.add_argument("--trim", action="store_true", help="Trim transparent border to tight bounding box.")
    p.add_argument("--trim-pad", type=int, default=0, help="Extra padding around --trim (default: 0).")
    p.add_argument("--resize", help="Resize canvas to WxH (e.g. 64x64).")
    p.add_argument("--resize-mode", choices=["mode", "nearest", "box"], default="mode", help="Downscale sampling mode (default: mode).")
    p.add_argument("--quantize", type=int, default=0, help="Quantize palette to N colors (0 = off).")
    p.add_argument("--palette", help="Map colors to a named palette (e.g. cozy24, sweetie16, endesga32).")
    p.add_argument("--palette-file", help="Load hex palette from a JSON file for consistent multi-frame quantization.")
    p.add_argument("--dither", action="store_true", help="Enable band-edge Bayer 4x4 dithering during --quantize/--palette.")
    p.add_argument("--dither-width", type=float, default=0.35, help="Band-edge Bayer dither strip width in [0.0..1.0] (default: 0.35).")
    p.add_argument("--band-dither", type=int, default=0, help="Apply banded luminance posterization with N bands and Bayer dither strips at band boundaries (0 = off).")
    p.add_argument("--band-strip", type=float, default=0.33, help="Boundary dither strip width in [0.0..1.0] for --band-dither (default: 0.33).")
    p.add_argument("--cleanup", action="store_true", help="Remove stray 1px speckles and smooth isolated outliers.")
    p.add_argument("--cleanup-tol", type=float, default=60.0, help="Color tolerance for --cleanup (default: 60.0).")
    p.add_argument("--keep-lone", action="store_true", help="Keep isolated single pixels during --cleanup.")
    p.add_argument("--pixel-perfect", action="store_true", help="Remove L-shaped stair-step jaggies on 1px strokes.")
    p.add_argument("--smooth-edge", action="store_true", help="Smooth jagged silhouette edges.")
    p.add_argument("--rim-light", action="store_true", help="Brighten light-facing silhouette edge pixels.")
    p.add_argument("--light-dir", default="-1,-1", help="Light direction 'dx,dy' for --rim-light (default: -1,-1).")
    p.add_argument("--outline", help="Add 1px external outline with hex color (e.g. #1a1218).")
    p.add_argument("--selout", action="store_true", help="Use selective tinted outline (selout) with --outline.")
    p.add_argument("--directional-selout", action="store_true", help="Use light-directional selout with --outline.")
    p.add_argument("--selout-lit", help="Explicit lit-side selout hex color.")
    p.add_argument("--selout-shade", help="Explicit shaded-side selout hex color.")
    p.add_argument("--auto-pad", action="store_true", help="Auto-pad 1px before outlining if sprite touches edge.")
    p.add_argument("--drop-shadow", action="store_true", help="Add subtle ground drop shadow.")
    p.add_argument("--flip-h", action="store_true", help="Flip sprite horizontally.")
    p.add_argument("--flip-v", action="store_true", help="Flip sprite vertically.")
    p.add_argument("--rotate", type=int, choices=[90, 180, 270], default=0, help="Rotate sprite clockwise by 90, 180, or 270 degrees.")
    p.add_argument("--shift", help="Shift pixels by 'dx,dy' (e.g. '4,-2'). Combine with --wrap for seamless tile offset.")
    p.add_argument("--wrap", action="store_true", help="Wrap pixels around edges when using --shift (ideal for seamless tiles).")
    p.add_argument("--pad", type=int, default=0, help="Add N pixels of transparent padding on all sides.")
    p.add_argument("--text", help="Stamp crisp 3x5 bitmap pixel text onto the sprite.")
    p.add_argument("--text-pos", default="2,2", help="Text position 'x,y' (default: 2,2).")
    p.add_argument("--text-color", default="#ffffff", help="Text hex color (default: #ffffff).")
    p.add_argument("--text-scale", type=int, default=1, help="Integer pixel scale for --text (default: 1).")
    p.add_argument("--scale", type=int, default=1, help="Nearest-neighbor integer upscale factor (default: 1).")
    p.add_argument(
        "--compare-outlines",
        default=None,
        help="Optional PNG path to export a 3-up review sheet comparing LINELESS, SELOUT, and RIM+SELOUT.",
    )
    p.add_argument("--json", action="store_true", help="Print JSON summary to stdout.")
    p.set_defaults(func=_cmd_filter)
