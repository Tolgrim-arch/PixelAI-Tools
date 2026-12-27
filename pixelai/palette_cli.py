"""CLI subcommand for hue-shifted palette ramp generation and image color analysis."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.color import (
    RGBA,
    color_usage,
    hsl_to_rgba,
    hue_ramp,
    hue_ramp_from,
    parse_color,
    rgba_to_hex,
    rgba_to_hsl,
)
from pixelai.exporter import export_gif, export_png
from pixelai.filter_cli import load_image_frames
from pixelai.palettes import get_palette


def _image_pixels(img: Image.Image) -> list[Any]:
    if hasattr(img, "get_flattened_data"):
        return list(img.get_flattened_data())
    return list(img.getdata())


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
        return _image_pixels(rgba)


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


def _parse_color_map(raw: str) -> dict[tuple[int, int, int], tuple[int, int, int]]:
    mapping: dict[tuple[int, int, int], tuple[int, int, int]] = {}
    for pair in raw.split(","):
        item = pair.strip()
        if not item:
            continue
        if ":" not in item:
            raise ValueError(f"Invalid --map entry '{item}'. Expected '#old:#new'.")
        src_hex, dst_hex = item.split(":", 1)
        sr, sg, sb, _ = parse_color(src_hex.strip())
        dr, dg, db, _ = parse_color(dst_hex.strip())
        mapping[(sr, sg, sb)] = (dr, dg, db)
    return mapping


def _nearest_rgb(rgb: tuple[int, int, int], palette: list[RGBA]) -> tuple[int, int, int]:
    r, g, b = rgb
    best = palette[0]
    best_d = 10**9
    for c in palette:
        dr = r - c[0]
        dg = g - c[1]
        db = b - c[2]
        d = dr * dr + dg * dg + db * db
        if d < best_d:
            best_d = d
            best = c
    return (best[0], best[1], best[2])


def swap_canvas_palette(
    canvas: Canvas,
    *,
    color_map: dict[tuple[int, int, int], tuple[int, int, int]] | None = None,
    hue_shift: float = 0.0,
    target_palette: list[RGBA] | None = None,
) -> Canvas:
    """Return a copy of ``canvas`` with exact color swaps, hue shifting, and/or palette remapping."""
    out = Canvas(canvas.width, canvas.height)
    new_pixels: list[RGBA] = []
    for px in canvas.pixels:
        r, g, b, a = px
        if a == 0:
            new_pixels.append((0, 0, 0, 0))
            continue
        rgb = (r, g, b)
        if color_map and rgb in color_map:
            rgb = color_map[rgb]
        if hue_shift != 0.0:
            h, s, l = rgba_to_hsl((rgb[0], rgb[1], rgb[2], 255))
            if s > 1e-4:
                nr, ng, nb, _ = hsl_to_rgba((h + hue_shift) % 360.0, s, l)
                rgb = (nr, ng, nb)
        if target_palette:
            rgb = _nearest_rgb(rgb, target_palette)
        new_pixels.append((rgb[0], rgb[1], rgb[2], a))
    out.pixels = new_pixels
    return out


def _cmd_palette_swap(args: Any) -> int:
    color_map = _parse_color_map(args.map) if args.map else None
    target_palette: list[RGBA] | None = None
    if args.palette:
        target_palette = list(get_palette(args.palette).values())
    elif args.palette_file:
        raw_pal = json.loads(Path(args.palette_file).read_text(encoding="utf-8"))
        if isinstance(raw_pal, dict):
            target_palette = [parse_color(v) for v in raw_pal.values()]
        elif isinstance(raw_pal, list):
            target_palette = [parse_color(v) for v in raw_pal]
        else:
            raise ValueError("--palette-file must contain a JSON list or dict of hex colors.")

    if not color_map and args.hue_shift == 0.0 and not target_palette:
        raise ValueError("Provide at least one of --map, --hue-shift, --palette, or --palette-file.")

    frames, durations, _ = load_image_frames(args.input)
    swapped = [
        swap_canvas_palette(
            frame,
            color_map=color_map,
            hue_shift=args.hue_shift,
            target_palette=target_palette,
        )
        for frame in frames
    ]

    out_path = Path(args.output)
    if out_path.suffix.lower() == ".gif" or len(swapped) > 1:
        fps = max(1, int(round(1000.0 / max(1, durations[0]))))
        export_gif(swapped, out_path, fps=fps)
    else:
        export_png(swapped[0], out_path)

    payload = {
        "ok": True,
        "command": "palette swap",
        "input": str(args.input),
        "output": str(out_path),
        "frame_count": len(swapped),
        "hue_shift": args.hue_shift,
        "mapped_colors": len(color_map) if color_map else 0,
        "target_palette_size": len(target_palette) if target_palette else 0,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Swapped palette on {len(swapped)} frame(s) -> {out_path}")
    return 0


def register(subparsers: Any) -> None:
    """Register the `pixelai palette` subcommand group."""
    pal_p = subparsers.add_parser(
        "palette",
        help="Generate hue-shifted color ramps, extract ramps from images, count colors, or swap sprite palettes.",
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

    from pixelai.palette_check import register as register_check_ramp
    register_check_ramp(pal_sub)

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

    swap_p = pal_sub.add_parser(
        "swap",
        help="Recolor a PNG sprite or animated GIF via exact color mapping, hue shift, or target palette.",
    )
    swap_p.add_argument("input", help="Input PNG sprite or animated GIF.")
    swap_p.add_argument("-o", "--output", required=True, help="Output PNG or animated GIF path.")
    swap_p.add_argument("--map", default=None, help="Exact color swaps '#old:#new,#old2:#new2'.")
    swap_p.add_argument("--hue-shift", type=float, default=0.0, help="Rotate opaque pixel hues by degrees (e.g. 120).")
    swap_p.add_argument("--palette", default=None, help="Remap to nearest colors in a named palette (e.g. sweetie16).")
    swap_p.add_argument("--palette-file", default=None, help="Remap to nearest colors in a JSON palette file.")
    swap_p.add_argument("--json", action="store_true", help="Print JSON output.")
    swap_p.set_defaults(func=_cmd_palette_swap)

    from pixelai.color_economy import register as register_share

    register_share(pal_sub)

    list_p = pal_sub.add_parser("list", help="List all built-in curated palettes with color counts and tags.")
    list_p.add_argument("--json", action="store_true", help="Print JSON output.")
    list_p.set_defaults(func=_cmd_palette_list)

    search_p = pal_sub.add_parser("search", help="Search built-in palettes by name or style tag (e.g. cozy, dungeon, 16-color).")
    search_p.add_argument("query", help="Search keyword.")
    search_p.add_argument("--json", action="store_true", help="Print JSON output.")
    search_p.set_defaults(func=_cmd_palette_search)


def _cmd_palette_list(args: Any) -> int:
    from pixelai.palettes import search_palettes

    items = search_palettes("")
    if args.json:
        print(json.dumps({"palettes": items}, indent=2))
    else:
        for item in items:
            tags = ", ".join(item["tags"])
            print(f"- {item['name']} ({item['count']} colors) [{tags}]")
    return 0


def _cmd_palette_search(args: Any) -> int:
    from pixelai.palettes import search_palettes

    items = search_palettes(args.query)
    if args.json:
        print(json.dumps({"query": args.query, "matches": items}, indent=2))
    else:
        if not items:
            print(f"No palettes matched {args.query!r}.")
        for item in items:
            tags = ", ".join(item["tags"])
            print(f"- {item['name']} ({item['count']} colors) [{tags}]")
    return 0
