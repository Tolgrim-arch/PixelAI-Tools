"""General-purpose preview sheet, spritesheet packing, and GIF assembly CLI commands."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.color import RGBA
from pixelai.exporter import export_gif, export_png
from pixelai.filters import scale as scale_canvas

_CHECKER_A: RGBA = (44, 48, 56, 255)
_CHECKER_B: RGBA = (56, 60, 70, 255)
_BG_SHEET: RGBA = (24, 26, 32, 255)
_LABEL_FG: RGBA = (232, 236, 244, 255)


def load_png_as_canvas(path: str | Path) -> Canvas:
    """Load any raster image file into an RGBA Canvas."""
    with Image.open(path) as img:
        rgba = img.convert("RGBA")
        w, h = rgba.size
        canvas = Canvas(w, h)
        pixels = list(rgba.getdata())
        for y in range(h):
            row = y * w
            for x in range(w):
                canvas.set_pixel(x, y, pixels[row + x])
        return canvas


def _draw_checker(canvas: Canvas, x0: int, y0: int, w: int, h: int, cell: int = 8) -> None:
    for y in range(h):
        for x in range(w):
            col = _CHECKER_A if ((x // cell) + (y // cell)) % 2 == 0 else _CHECKER_B
            canvas.set_pixel(x0 + x, y0 + y, col)


def compose_sheet(
    items: list[tuple[Canvas, str]],
    cols: int | None = None,
    scale: int = 0,
    fit: int = 192,
    gap: int = 8,
) -> Canvas:
    """Compose labeled sprites onto a checkerboard preview contact sheet."""
    if not items:
        raise ValueError("At least one input image is required to build a sheet.")

    n = len(items)
    num_cols = max(1, int(cols)) if cols and cols > 0 else max(1, math.ceil(math.sqrt(n)))
    num_rows = math.ceil(n / num_cols)
    gap_px = max(0, int(gap))

    scaled_items: list[tuple[Canvas, str]] = []
    for canvas, label in items:
        if scale and scale > 0:
            s = int(scale)
        elif fit and fit > 0 and canvas.height > 0:
            s = max(1, int(round(fit / canvas.height)))
        else:
            s = 1
        scaled = scale_canvas(canvas, s) if s > 1 else canvas
        scaled_items.append((scaled, label))

    has_labels = any(bool(lbl) for _, lbl in scaled_items)
    label_h = 14 if has_labels else 0
    cell_w = max(c.width for c, _ in scaled_items)
    cell_h = max(c.height for c, _ in scaled_items) + label_h

    total_w = gap_px + num_cols * (cell_w + gap_px)
    total_h = gap_px + num_rows * (cell_h + gap_px)
    out = Canvas(total_w, total_h)
    out.draw_rect(0, 0, total_w, total_h, _BG_SHEET, filled=True)

    for idx, (sprite, label) in enumerate(scaled_items):
        col_i = idx % num_cols
        row_i = idx // num_cols
        ox = gap_px + col_i * (cell_w + gap_px)
        oy = gap_px + row_i * (cell_h + gap_px)
        if label:
            out.draw_bitmap_text(ox, oy + 2, label.upper(), _LABEL_FG, scale=2)
        sy = oy + label_h
        sx = ox + (cell_w - sprite.width) // 2
        _draw_checker(out, sx, sy, sprite.width, sprite.height, cell=8)
        out.blit(sprite, sx, sy)

    return out


def pack_frames(
    frames: list[Canvas],
    cols: int | None = None,
    pad: int = 0,
) -> tuple[Canvas, dict[str, int]]:
    """Pack same-size frames onto a transparent game spritesheet grid with metadata."""
    if not frames:
        raise ValueError("At least one frame is required to pack a spritesheet.")
    fw, fh = frames[0].width, frames[0].height
    for idx, frame in enumerate(frames[1:], start=1):
        if frame.width != fw or frame.height != fh:
            raise ValueError(
                f"Frame {idx} size ({frame.width}x{frame.height}) does not match frame 0 ({fw}x{fh})."
            )

    n = len(frames)
    num_cols = max(1, int(cols)) if cols and cols > 0 else n
    num_rows = math.ceil(n / num_cols)
    pad_px = max(0, int(pad))

    total_w = num_cols * fw + max(0, num_cols - 1) * pad_px
    total_h = num_rows * fh + max(0, num_rows - 1) * pad_px
    out = Canvas(total_w, total_h)

    for idx, frame in enumerate(frames):
        c = idx % num_cols
        r = idx // num_cols
        out.blit(frame, c * (fw + pad_px), r * (fh + pad_px))

    meta = {
        "frame_w": fw,
        "frame_h": fh,
        "cols": num_cols,
        "rows": num_rows,
        "count": n,
        "pad": pad_px,
        "sheet_w": total_w,
        "sheet_h": total_h,
    }
    return out, meta


def _cmd_sheet(args: Any) -> int:
    raw_labels = [s.strip() for s in args.labels.split(",")] if args.labels else []
    items: list[tuple[Canvas, str]] = []
    for idx, path_str in enumerate(args.inputs):
        canvas = load_png_as_canvas(path_str)
        label = raw_labels[idx] if idx < len(raw_labels) else Path(path_str).stem
        items.append((canvas, "" if args.no_labels else label))

    sheet = compose_sheet(items, cols=args.cols, scale=args.scale, fit=args.fit, gap=args.gap)
    export_png(sheet, args.output)
    payload = {
        "ok": True,
        "output": str(args.output),
        "count": len(items),
        "width": sheet.width,
        "height": sheet.height,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Saved preview sheet ({sheet.width}x{sheet.height}, {len(items)} items): {args.output}")
    return 0


def _cmd_pack_frames(args: Any) -> int:
    frames = [load_png_as_canvas(p) for p in args.inputs]
    sheet, meta = pack_frames(frames, cols=args.cols, pad=args.pad)
    export_png(sheet, args.output)
    if args.meta:
        Path(args.meta).write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    payload = {"ok": True, "output": str(args.output), **meta}
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"Packed {meta['count']} frames ({meta['frame_w']}x{meta['frame_h']}, "
            f"{meta['cols']}x{meta['rows']}) -> {args.output}"
        )
    return 0


def _cmd_gif(args: Any) -> int:
    frames = [load_png_as_canvas(p) for p in args.inputs]
    if args.scale and args.scale > 1:
        frames = [scale_canvas(f, args.scale) for f in frames]

    if args.delays:
        durations = [int(v.strip()) for v in args.delays.split(",") if v.strip()]
        if len(durations) != len(frames):
            raise ValueError(
                f"--delays count ({len(durations)}) must match input frame count ({len(frames)})."
            )
    else:
        durations = [args.delay] * len(frames)

    if args.ping_pong and len(frames) > 2:
        frames = frames + frames[-2:0:-1]
        durations = durations + durations[-2:0:-1]

    export_gif(frames, args.output, durations_ms=durations, loop=args.loop)
    payload = {
        "ok": True,
        "output": str(args.output),
        "frames": len(frames),
        "width": frames[0].width,
        "height": frames[0].height,
        "durations_ms": durations,
        "ping_pong": bool(args.ping_pong),
        "loop": args.loop,
        "scale": args.scale,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Saved GIF ({len(frames)} frames, {frames[0].width}x{frames[0].height}): {args.output}")
    return 0


def register(subparsers: Any) -> None:
    """Register `sheet`, `pack-frames`, and `gif` CLI subcommands."""
    sheet_p = subparsers.add_parser(
        "sheet",
        help="Arrange arbitrary PNG images into a labeled checkerboard preview contact sheet.",
    )
    sheet_p.add_argument("inputs", nargs="+", help="Input PNG/image files to arrange.")
    sheet_p.add_argument("-o", "--output", required=True, help="Output contact sheet PNG path.")
    sheet_p.add_argument("--labels", help="Comma-separated labels (defaults to filenames).")
    sheet_p.add_argument("--no-labels", action="store_true", help="Omit text labels above cells.")
    sheet_p.add_argument("--cols", type=int, default=0, help="Number of columns (default: auto square grid).")
    sheet_p.add_argument("--scale", type=int, default=0, help="Fixed integer upscale factor (overrides --fit).")
    sheet_p.add_argument("--fit", type=int, default=192, help="Auto-scale each item to ~fit pixels tall (default: 192).")
    sheet_p.add_argument("--gap", type=int, default=8, help="Gap between cells in pixels (default: 8).")
    sheet_p.add_argument("--json", action="store_true", help="Print JSON summary.")
    sheet_p.set_defaults(func=_cmd_sheet)

    pack_p = subparsers.add_parser(
        "pack-frames",
        help="Pack equal-size PNG frames into a clean transparent game spritesheet grid.",
    )
    pack_p.add_argument("inputs", nargs="+", help="Input PNG frame files.")
    pack_p.add_argument("-o", "--output", required=True, help="Output spritesheet PNG path.")
    pack_p.add_argument("--cols", type=int, default=0, help="Columns per row (default: single horizontal strip).")
    pack_p.add_argument("--pad", type=int, default=0, help="Transparent padding between cells in pixels (default: 0).")
    pack_p.add_argument("--meta", help="Optional JSON path to write frame grid metadata.")
    pack_p.add_argument("--json", action="store_true", help="Print JSON summary.")
    pack_p.set_defaults(func=_cmd_pack_frames)

    gif_p = subparsers.add_parser(
        "gif",
        help="Assemble an animated GIF directly from a sequence of PNG frame files.",
    )
    gif_p.add_argument("inputs", nargs="+", help="Input PNG frame files in playback order.")
    gif_p.add_argument("-o", "--output", required=True, help="Output animated GIF path.")
    gif_p.add_argument("--delay", type=int, default=100, help="Uniform frame duration in milliseconds (default: 100).")
    gif_p.add_argument("--delays", default=None, help="Comma-separated per-frame durations in ms (overrides --delay).")
    gif_p.add_argument("--ping-pong", action="store_true", help="Append reversed interior frames for a bounce loop.")
    gif_p.add_argument("--scale", type=int, default=1, help="Integer nearest-neighbor upscale factor (default: 1).")
    gif_p.add_argument("--loop", type=int, default=0, help="GIF loop count (0 = infinite, default: 0).")
    gif_p.add_argument("--json", action="store_true", help="Print JSON summary.")
    gif_p.set_defaults(func=_cmd_gif)
