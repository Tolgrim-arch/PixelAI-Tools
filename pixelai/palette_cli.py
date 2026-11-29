"""CLI subcommand for hue-shifted palette ramp generation and image color analysis."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.color import RGBA, color_usage, hue_ramp, hue_ramp_from, rgba_to_hex
from pixelai.exporter import export_png


def render_swatch(colors: list[RGBA], cell_size: int = 24, dither_strip: bool = False) -> Canvas:
    """Render a horizontal palette swatch strip, optionally with a banded-dither gradient preview below."""
    if not colors:
        return Canvas(cell_size, cell_size)
    size = max(1, int(cell_size))
    width = size * len(colors)
    strip_h = max(8, size // 2) if dither_strip else 0
    canvas = Canvas(width, size + strip_h)
    for idx, color in enumerate(colors):
        canvas.draw_rect(idx * size, 0, size, size, color, filled=True)
    if dither_strip and len(colors) >= 2:
        from pixelai.scene_ops import _band_index

        for y in range(size, size + strip_h):
            for x in range(width):
                u = x / max(1.0, float(width - 1))
                cidx = _band_index(u, len(colors), x, y, strip=0.33)
                canvas.set_pixel(x, y, colors[cidx])
    return canvas


def _load_rgba_pixels(path: str | Path) -> list[RGBA]:
    with Image.open(path) as img:
        rgba = img.convert("RGBA")
        return list(rgba.getdata())


def _cmd_palette_ramp(args: Any) -> int:
    ramp = hue_ramp(
        n=args.count,
        hue=args.hue,
        shift=args.shift,
        sat=args.sat,
        sat_drop=args.sat_drop,
        light=(args.light_min, args.light_max),
    )
    hex_ramp = [rgba_to_hex(c) for c in ramp]
    if args.out:
        swatch = render_swatch(ramp, cell_size=args.swatch_size, dither_strip=args.dither_strip)
        export_png(swatch, args.out)
    if args.save_json:
        Path(args.save_json).write_text(json.dumps(hex_ramp, indent=2), encoding="utf-8")
    payload = {
        "ok": True,
        "count": len(ramp),
        "hue": args.hue,
        "shift": args.shift,
        "sat": args.sat,
        "light": [args.light_min, args.light_max],
        "ramp": hex_ramp,
        "rgba": [list(c) for c in ramp],
        **({"out": str(args.out)} if args.out else {}),
        **({"save_json": str(args.save_json)} if args.save_json else {}),
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(" ".join(hex_ramp))
        if args.out:
            print(f"Saved swatch: {args.out}")
        if args.save_json:
            print(f"Saved palette JSON: {args.save_json}")
    return 0


def _cmd_palette_from_image(args: Any) -> int:
    pixels = _load_rgba_pixels(args.input)
    ramp = hue_ramp_from(
        pixels,
        n=args.count,
        shift=args.shift,
        sat_drop=args.sat_drop,
    )
    hex_ramp = [rgba_to_hex(c) for c in ramp]
    if args.out:
        swatch = render_swatch(ramp, cell_size=args.swatch_size, dither_strip=args.dither_strip)
        export_png(swatch, args.out)
    if args.save_json:
        Path(args.save_json).write_text(json.dumps(hex_ramp, indent=2), encoding="utf-8")
    payload = {
        "ok": True,
        "input": str(args.input),
        "count": len(ramp),
        "ramp": hex_ramp,
        "rgba": [list(c) for c in ramp],
        **({"out": str(args.out)} if args.out else {}),
        **({"save_json": str(args.save_json)} if args.save_json else {}),
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(" ".join(hex_ramp))
        if args.out:
            print(f"Saved swatch: {args.out}")
        if args.save_json:
            print(f"Saved palette JSON: {args.save_json}")
    return 0


def _cmd_palette_count(args: Any) -> int:
    pixels = _load_rgba_pixels(args.input)
    usage = color_usage(pixels)
    top_usage = usage[: args.limit] if args.limit and args.limit > 0 else usage
    payload = {
        "ok": True,
        "input": str(args.input),
        "unique_colors": len(usage),
        "opaque_pixels": sum(int(item["count"]) for item in usage),
        "colors": top_usage,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Unique opaque colors: {len(usage)} ({payload['opaque_pixels']} px)")
        for item in top_usage:
            print(f"  {item['hex']}  {int(item['count']):>6d} px  ({float(item['share']) * 100:5.1f}%)")
    return 0


def register(subparsers: Any) -> None:
    """Register the `pixelai palette` subcommand group."""
    pal_p = subparsers.add_parser(
        "palette",
        help="Generate hue-shifted color ramps, extract ramps from images, or count sprite colors.",
    )
    pal_sub = pal_p.add_subparsers(dest="palette_command", required=True)

    ramp_p = pal_sub.add_parser("ramp", help="Generate a hue-shifted pixel-art color ramp.")
    ramp_p.add_argument("--hue", type=float, default=110.0, help="Middle hue in degrees (default: 110).")
    ramp_p.add_argument("--count", "-n", type=int, default=5, help="Number of ramp steps (default: 5).")
    ramp_p.add_argument("--shift", type=float, default=60.0, help="Max hue shift toward blue/yellow in degrees (default: 60).")
    ramp_p.add_argument("--sat", type=float, default=0.55, help="Peak middle saturation in [0, 1] (default: 0.55).")
    ramp_p.add_argument("--sat-drop", type=float, default=0.35, help="Saturation drop at ramp ends (default: 0.35).")
    ramp_p.add_argument("--light-min", type=float, default=0.12, help="Darkest step lightness in [0, 1] (default: 0.12).")
    ramp_p.add_argument("--light-max", type=float, default=0.62, help="Lightest step lightness in [0, 1] (default: 0.62).")
    ramp_p.add_argument("-o", "--out", help="Optional output PNG path for a visual swatch strip.")
    ramp_p.add_argument("--dither-strip", action="store_true", help="Include a banded-dither gradient preview strip below the swatches.")
    ramp_p.add_argument("--save-json", help="Optional output JSON path for the hex palette list (reusable with pixelai pixelate --palette-file).")
    ramp_p.add_argument("--swatch-size", type=int, default=24, help="Swatch square size in pixels (default: 24).")
    ramp_p.add_argument("--json", action="store_true", help="Print JSON output.")
    ramp_p.set_defaults(func=_cmd_palette_ramp)

    from_p = pal_sub.add_parser("from-image", help="Derive a hue-shifted pixel-art ramp from a reference image.")
    from_p.add_argument("input", help="Path to reference image (PNG/JPG/WEBP).")
    from_p.add_argument("--count", "-n", type=int, default=5, help="Number of ramp steps (default: 5).")
    from_p.add_argument("--shift", type=float, default=60.0, help="Max hue shift in degrees (default: 60).")
    from_p.add_argument("--sat-drop", type=float, default=0.35, help="Saturation drop at ramp ends (default: 0.35).")
    from_p.add_argument("-o", "--out", help="Optional output PNG path for a visual swatch strip.")
    from_p.add_argument("--dither-strip", action="store_true", help="Include a banded-dither gradient preview strip below the swatches.")
    from_p.add_argument("--save-json", help="Optional output JSON path for the hex palette list.")
    from_p.add_argument("--swatch-size", type=int, default=24, help="Swatch square size in pixels (default: 24).")
    from_p.add_argument("--json", action="store_true", help="Print JSON output.")
    from_p.set_defaults(func=_cmd_palette_from_image)

    cnt_p = pal_sub.add_parser("count", help="List opaque colors, pixel counts, and percentage share in an image.")
    cnt_p.add_argument("input", help="Path to PNG/sprite image.")
    cnt_p.add_argument("--limit", type=int, default=0, help="Optional max number of colors to display (0 = all).")
    cnt_p.add_argument("--json", action="store_true", help="Print JSON output.")
    cnt_p.set_defaults(func=_cmd_palette_count)
