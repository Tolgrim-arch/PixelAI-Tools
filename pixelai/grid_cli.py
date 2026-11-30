"""Surgical character-grid reading and patching CLI for pixel-level edits.

Allows AI agents to read any PNG (or region of a PNG) as a deterministic
palette-mapped character grid and patch individual pixels back without
regenerating the entire asset.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image

from pixelai.color import parse_color

# Deterministic symbol alphabet (excludes '.' and space, which denote transparent)
_GRID_SYMBOLS = (
    "abcdefghijklmnopqrstuvwxyz"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "0123456789"
    "!@#$%^&*-+=;:<>?/~"
)


def _rgba_to_hex(rgba: Tuple[int, int, int, int]) -> str:
    r, g, b, a = rgba
    if a == 255:
        return f"#{r:02x}{g:02x}{b:02x}"
    return f"#{r:02x}{g:02x}{b:02x}{a:02x}"


def _parse_region(region_str: Optional[str], img_w: int, img_h: int) -> Tuple[int, int, int, int]:
    if not region_str:
        return (0, 0, img_w, img_h)
    parts = [p.strip() for p in region_str.split(",")]
    if len(parts) != 4:
        raise ValueError(f"Invalid --region '{region_str}': expected 'x,y,w,h'")
    x, y, w, h = (int(p) for p in parts)
    if w <= 0 or h <= 0:
        raise ValueError(f"Region width and height must be positive, got {w}x{h}")
    if x < 0 or y < 0 or x + w > img_w or y + h > img_h:
        raise ValueError(
            f"Region ({x},{y},{w},{h}) exceeds image bounds ({img_w}x{img_h})"
        )
    return (x, y, w, h)


def _load_legend(palette_file: Optional[str]) -> Dict[str, str]:
    if not palette_file:
        return {}
    data = json.loads(Path(palette_file).read_text(encoding="utf-8"))
    if isinstance(data, dict) and "legend" in data and isinstance(data["legend"], dict):
        raw = data["legend"]
    elif isinstance(data, dict):
        raw = data
    else:
        raise ValueError("Palette file must be a JSON object mapping symbols to hex colors.")
    legend: Dict[str, str] = {}
    for sym, hex_col in raw.items():
        if sym in (".", " "):
            continue
        if len(sym) != 1:
            raise ValueError(f"Palette symbol must be a single character, got {sym!r}")
        rgba = parse_color(hex_col)
        legend[sym] = _rgba_to_hex(rgba)
    return legend


def read_grid(
    image_path: str,
    region: Optional[Tuple[int, int, int, int]] = None,
    existing_legend: Optional[Dict[str, str]] = None,
) -> dict:
    """Read an image (or sub-region) into a deterministic character grid."""
    img = Image.open(image_path).convert("RGBA")
    img_w, img_h = img.size
    rx, ry, rw, rh = region if region is not None else (0, 0, img_w, img_h)

    legend: Dict[str, str] = dict(existing_legend or {})
    color_to_sym: Dict[str, str] = {col: sym for sym, col in legend.items()}
    used_syms = set(legend.keys())

    # Collect unique opaque/semi-transparent colors in deterministic scanline order
    pixels = img.load()
    sym_iter = (c for c in _GRID_SYMBOLS if c not in used_syms)

    rows: List[str] = []
    for y in range(ry, ry + rh):
        row_chars: List[str] = []
        for x in range(rx, rx + rw):
            r, g, b, a = pixels[x, y]
            if a == 0:
                row_chars.append(".")
                continue
            hx = _rgba_to_hex((r, g, b, a))
            sym = color_to_sym.get(hx)
            if sym is None:
                try:
                    sym = next(sym_iter)
                except StopIteration:
                    raise ValueError(
                        f"Image region has more than {len(_GRID_SYMBOLS)} unique colors; "
                        "quantize palette first or read a smaller region."
                    )
                legend[sym] = hx
                color_to_sym[hx] = sym
                used_syms.add(sym)
            row_chars.append(sym)
        rows.append("".join(row_chars))

    return {
        "width": img_w,
        "height": img_h,
        "region": [rx, ry, rw, rh],
        "legend": legend,
        "rows": rows,
    }


def patch_grid(
    image_path: str,
    rows: List[str],
    legend: Dict[str, str],
    output_path: str,
    origin: Tuple[int, int] = (0, 0),
    keep_char: Optional[str] = None,
) -> dict:
    """Patch pixels of an image from a character grid and save to output_path."""
    img = Image.open(image_path).convert("RGBA")
    img_w, img_h = img.size
    ox, oy = origin

    sym_to_rgba: Dict[str, Tuple[int, int, int, int]] = {
        sym: parse_color(hex_col) for sym, hex_col in legend.items()
    }

    pixels = img.load()
    changed = 0
    for dy, row in enumerate(rows):
        y = oy + dy
        if y < 0 or y >= img_h:
            raise ValueError(f"Patch row {dy} (y={y}) is out of image bounds (height={img_h})")
        for dx, ch in enumerate(row):
            x = ox + dx
            if x < 0 or x >= img_w:
                raise ValueError(f"Patch col {dx} (x={x}) is out of image bounds (width={img_w})")
            if keep_char is not None and ch == keep_char:
                continue
            if ch in (".", " "):
                new_rgba = (0, 0, 0, 0)
            elif ch in sym_to_rgba:
                new_rgba = sym_to_rgba[ch]
            else:
                raise ValueError(
                    f"Unknown grid symbol {ch!r} at ({x},{y}); not found in palette legend."
                )
            if pixels[x, y] != new_rgba:
                pixels[x, y] = new_rgba
                changed += 1

    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_p, format="PNG")
    return {
        "ok": True,
        "output": str(out_p),
        "width": img_w,
        "height": img_h,
        "origin": [ox, oy],
        "patch_size": [max((len(r) for r in rows), default=0), len(rows)],
        "pixels_changed": changed,
    }


def _cmd_grid_read(args: argparse.Namespace) -> int:
    img = Image.open(args.image)
    region = _parse_region(args.region, img.width, img.height)
    existing = _load_legend(args.palette_file)
    result = read_grid(args.image, region=region, existing_legend=existing)

    if args.save_palette:
        pal_path = Path(args.save_palette)
        pal_path.parent.mkdir(parents=True, exist_ok=True)
        pal_path.write_text(
            json.dumps({"legend": result["legend"]}, indent=2) + "\n",
            encoding="utf-8",
        )

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        rx, ry, rw, rh = result["region"]
        print(f"# {args.image} ({result['width']}x{result['height']}) region={rx},{ry},{rw},{rh}")
        print("# Legend (. = transparent):")
        for sym, hx in result["legend"].items():
            print(f"#   {sym} = {hx}")
        for idx, row in enumerate(result["rows"]):
            if args.coords:
                print(f"{ry + idx:3d}: {row}")
            else:
                print(row)
    return 0


def _cmd_grid_patch(args: argparse.Namespace) -> int:
    legend = _load_legend(args.palette_file)

    raw_text = ""
    if args.grid_file:
        raw_text = Path(args.grid_file).read_text(encoding="utf-8")
    elif args.stdin:
        raw_text = sys.stdin.read()
    else:
        raise ValueError("Provide either --grid-file <path> or --stdin for patch data.")

    stripped = raw_text.strip()
    rows: List[str] = []
    origin = (0, 0)

    if stripped.startswith("{"):
        payload = json.loads(stripped)
        if "legend" in payload and isinstance(payload["legend"], dict):
            for sym, hx in payload["legend"].items():
                if sym not in (".", " "):
                    legend[sym] = _rgba_to_hex(parse_color(hx))
        rows = payload.get("rows", [])
        if "region" in payload and len(payload["region"]) >= 2 and not args.region:
            origin = (int(payload["region"][0]), int(payload["region"][1]))
    else:
        for line in raw_text.splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            rows.append(s)

    if args.region:
        img = Image.open(args.image)
        rx, ry, _rw, _rh = _parse_region(args.region, img.width, img.height)
        origin = (rx, ry)

    if not rows:
        raise ValueError("No grid rows found in patch input.")

    result = patch_grid(
        image_path=args.image,
        rows=rows,
        legend=legend,
        output_path=args.output,
        origin=origin,
        keep_char=args.keep_char,
    )

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Patched {result['pixels_changed']} pixel(s) -> {result['output']}")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register `pixelai grid` subcommands."""
    grid_p = subparsers.add_parser(
        "grid",
        help="Read and surgically patch PNG pixels using a palette-mapped character grid.",
    )
    grid_sub = grid_p.add_subparsers(dest="grid_command", required=True)

    read_p = grid_sub.add_parser(
        "read",
        help="Read an image (or region) as a deterministic character grid with palette legend.",
    )
    read_p.add_argument("image", help="Input PNG image path.")
    read_p.add_argument("--region", default=None, help="Optional sub-region 'x,y,w,h'.")
    read_p.add_argument(
        "--palette-file",
        default=None,
        help="Existing palette legend JSON to keep character mappings stable across reads.",
    )
    read_p.add_argument(
        "--save-palette",
        default=None,
        help="Save the character-to-hex legend JSON for subsequent grid patches.",
    )
    read_p.add_argument("--coords", action="store_true", help="Prefix each row with its Y coordinate.")
    read_p.add_argument("--json", action="store_true", help="Output grid and legend as JSON.")
    read_p.set_defaults(func=_cmd_grid_read)

    patch_p = grid_sub.add_parser(
        "patch",
        help="Apply a character grid patch to an image and write the updated PNG.",
    )
    patch_p.add_argument("image", help="Input PNG image path.")
    patch_p.add_argument("-o", "--output", required=True, help="Output patched PNG path.")
    patch_p.add_argument("--region", default=None, help="Target origin/region 'x,y,w,h' (uses x,y as origin).")
    patch_p.add_argument("--palette-file", default=None, help="Palette legend JSON file.")
    patch_p.add_argument("--grid-file", default=None, help="Text or JSON file containing patched grid rows.")
    patch_p.add_argument("--stdin", action="store_true", help="Read patched grid rows (text or JSON) from stdin.")
    patch_p.add_argument(
        "--keep-char",
        default=None,
        help="Optional single character that leaves existing pixels unchanged (e.g. '_').",
    )
    patch_p.add_argument("--json", action="store_true", help="Output patch summary as JSON.")
    patch_p.set_defaults(func=_cmd_grid_patch)
