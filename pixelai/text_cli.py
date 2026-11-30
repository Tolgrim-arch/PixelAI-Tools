"""Crisp pixel-perfect bitmap font renderer CLI for UI, signs, and showcase banners."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image

from pixelai.color import RGBA, parse_color

# 3x5 compact pixel font (uppercase, digits, common punctuation)
FONT_3X5: Dict[str, List[str]] = {
    "A": [".#.", "#.#", "###", "#.#", "#.#"],
    "B": ["##.", "#.#", "##.", "#.#", "##."],
    "C": [".##", "#..", "#..", "#..", ".##"],
    "D": ["##.", "#.#", "#.#", "#.#", "##."],
    "E": ["###", "#..", "##.", "#..", "###"],
    "F": ["###", "#..", "##.", "#..", "#.."],
    "G": [".##", "#..", "#.#", "#.#", ".##"],
    "H": ["#.#", "#.#", "###", "#.#", "#.#"],
    "I": ["###", ".#.", ".#.", ".#.", "###"],
    "J": ["..#", "..#", "..#", "#.#", ".#."],
    "K": ["#.#", "#.#", "##.", "#.#", "#.#"],
    "L": ["#..", "#..", "#..", "#..", "###"],
    "M": ["#.#", "###", "###", "#.#", "#.#"],
    "N": ["##.", "#.#", "#.#", "#.#", "#.#"],
    "O": [".#.", "#.#", "#.#", "#.#", ".#."],
    "P": ["##.", "#.#", "##.", "#..", "#.."],
    "Q": [".#.", "#.#", "#.#", ".##", "..#"],
    "R": ["##.", "#.#", "##.", "#.#", "#.#"],
    "S": [".##", "#..", ".#.", "..#", "##."],
    "T": ["###", ".#.", ".#.", ".#.", ".#."],
    "U": ["#.#", "#.#", "#.#", "#.#", "###"],
    "V": ["#.#", "#.#", "#.#", "#.#", ".#."],
    "W": ["#.#", "#.#", "###", "###", "#.#"],
    "X": ["#.#", "#.#", ".#.", "#.#", "#.#"],
    "Y": ["#.#", "#.#", ".#.", ".#.", ".#."],
    "Z": ["###", "..#", ".#.", "#..", "###"],
    "0": ["###", "#.#", "#.#", "#.#", "###"],
    "1": [".#.", "##.", ".#.", ".#.", "###"],
    "2": ["##.", "..#", ".#.", "#..", "###"],
    "3": ["##.", "..#", ".#.", "..#", "##."],
    "4": ["#.#", "#.#", "###", "..#", "..#"],
    "5": ["###", "#..", "##.", "..#", "##."],
    "6": [".##", "#..", "###", "#.#", "###"],
    "7": ["###", "..#", ".#.", ".#.", ".#."],
    "8": ["###", "#.#", "###", "#.#", "###"],
    "9": ["###", "#.#", "###", "..#", "##."],
    "!": [".#.", ".#.", ".#.", "...", ".#."],
    "?": ["##.", "..#", ".#.", "...", ".#."],
    ".": ["...", "...", "...", "...", ".#."],
    ",": ["...", "...", "...", ".#.", "#.."],
    ":": ["...", ".#.", "...", ".#.", "..."],
    "-": ["...", "...", "###", "...", "..."],
    "+": ["...", ".#.", "###", ".#.", "..."],
    "/": ["..#", "..#", ".#.", "#..", "#.."],
    "(": [".#.", "#..", "#..", "#..", ".#."],
    ")": [".#.", "..#", "..#", "..#", ".#."],
    "$": [".##", "##.", ".#.", ".##", "##."],
    " ": ["...", "...", "...", "...", "..."],
}

# 5x7 display bitmap font for titles and banners
FONT_5X7: Dict[str, List[str]] = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#..##", "#...#", "#...#", ".####"],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#...#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#..##", "#.#.#", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"],
    "3": ["####.", "....#", "....#", ".###.", "....#", "....#", "####."],
    "4": ["#...#", "#...#", "#...#", "#####", "....#", "....#", "....#"],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "####.", "#...#", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    "?": [".###.", "#...#", "....#", "..##.", "..#..", ".....", "..#.."],
    ".": [".....", ".....", ".....", ".....", ".....", "..#..", "..#.."],
    ":": [".....", "..#..", "..#..", ".....", "..#..", "..#..", "....."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    "+": [".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."],
    " ": [".....", ".....", ".....", ".....", ".....", ".....", "....."],
}

FONTS: Dict[str, Tuple[Dict[str, List[str]], int, int]] = {
    "3x5": (FONT_3X5, 3, 5),
    "5x7": (FONT_5X7, 5, 7),
}


def render_bitmap_text(
    text: str,
    font: str = "5x7",
    color: str = "#ffffff",
    outline: Optional[str] = None,
    shadow: Optional[str] = None,
    bg: Optional[str] = None,
    scale: int = 1,
    padding: int = 2,
    letter_spacing: int = 1,
    line_spacing: int = 2,
) -> Image.Image:
    """Render multi-line crisp bitmap pixel text to a PIL RGBA Image."""
    if font not in FONTS:
        raise ValueError(f"Unknown font {font!r}. Available: {', '.join(sorted(FONTS))}")
    if scale < 1:
        raise ValueError("scale must be >= 1")

    glyphs, gw, gh = FONTS[font]
    fg_rgba: RGBA = parse_color(color)
    out_rgba: Optional[RGBA] = parse_color(outline) if outline else None
    sh_rgba: Optional[RGBA] = parse_color(shadow) if shadow else None
    bg_rgba: RGBA = parse_color(bg) if bg and bg.lower() != "transparent" else (0, 0, 0, 0)

    lines = text.upper().splitlines() or [""]
    max_cols = max((len(line) for line in lines), default=1)
    text_w = max(1, max_cols * gw + max(0, max_cols - 1) * letter_spacing)
    text_h = max(1, len(lines) * gh + max(0, len(lines) - 1) * line_spacing)

    extra_border = (1 if out_rgba else 0) + (1 if sh_rgba else 0)
    w = text_w + padding * 2 + extra_border * 2
    h = text_h + padding * 2 + extra_border * 2

    img = Image.new("RGBA", (w, h), bg_rgba)
    px = img.load()

    # Collect foreground pixel coordinates
    fg_coords: set[Tuple[int, int]] = set()
    ox = padding + (1 if out_rgba else 0)
    oy = padding + (1 if out_rgba else 0)

    for li, line in enumerate(lines):
        cy = oy + li * (gh + line_spacing)
        for ci, ch in enumerate(line):
            cx = ox + ci * (gw + letter_spacing)
            bitmap = glyphs.get(ch, glyphs[" "])
            for gy, row in enumerate(bitmap):
                for gx, bit in enumerate(row):
                    if bit == "#":
                        fg_coords.add((cx + gx, cy + gy))

    # 1. Drop shadow (offset +1, +1)
    if sh_rgba is not None:
        for x, y in fg_coords:
            sx, sy = x + 1, y + 1
            if 0 <= sx < w and 0 <= sy < h:
                px[sx, sy] = sh_rgba

    # 2. 1px external outline (4-connected)
    if out_rgba is not None:
        for x, y in fg_coords:
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in fg_coords:
                    px[nx, ny] = out_rgba

    # 3. Foreground glyphs
    for x, y in fg_coords:
        if 0 <= x < w and 0 <= y < h:
            px[x, y] = fg_rgba

    if scale > 1:
        img = img.resize((w * scale, h * scale), Image.Resampling.NEAREST)
    return img


def _cmd_text(args: argparse.Namespace) -> int:
    img = render_bitmap_text(
        text=args.text,
        font=args.font,
        color=args.color,
        outline=args.outline,
        shadow=args.shadow,
        bg=args.bg,
        scale=args.scale,
        padding=args.padding,
        letter_spacing=args.letter_spacing,
        line_spacing=args.line_spacing,
    )
    out_p = Path(args.output)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_p, format="PNG")
    result = {
        "ok": True,
        "output": str(out_p),
        "font": args.font,
        "width": img.width,
        "height": img.height,
        "scale": args.scale,
    }
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Rendered bitmap text ({img.width}x{img.height}) -> {out_p}")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register `pixelai text` subcommand."""
    txt_p = subparsers.add_parser(
        "text",
        help="Render crisp pixel-perfect bitmap font labels for UI, signs, and showcase banners.",
    )
    txt_p.add_argument("text", help="Text string to render (use \\n for multiple lines).")
    txt_p.add_argument("-o", "--output", required=True, help="Output PNG path.")
    txt_p.add_argument("--font", choices=sorted(FONTS), default="5x7", help="Bitmap font preset (default: 5x7).")
    txt_p.add_argument("--color", default="#ffffff", help="Foreground hex color (default: #ffffff).")
    txt_p.add_argument("--outline", default=None, help="Optional 1px external outline hex color (e.g. #21181b).")
    txt_p.add_argument("--shadow", default=None, help="Optional 1px drop-shadow hex color (e.g. #140c1c).")
    txt_p.add_argument("--bg", default="transparent", help="Background hex color or 'transparent'.")
    txt_p.add_argument("--scale", type=int, default=1, help="Integer nearest-neighbor scale factor (default: 1).")
    txt_p.add_argument("--padding", type=int, default=2, help="Outer padding in native pixels (default: 2).")
    txt_p.add_argument("--letter-spacing", type=int, default=1, help="Horizontal spacing between glyphs (default: 1).")
    txt_p.add_argument("--line-spacing", type=int, default=2, help="Vertical spacing between lines (default: 2).")
    txt_p.add_argument("--json", action="store_true", help="Output result as JSON.")
    txt_p.set_defaults(func=_cmd_text)
