"""General-purpose preview sheet, spritesheet packing, and GIF assembly CLI commands."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.color import RGBA, parse_color
from pixelai.exporter import export_gif, export_png
from pixelai.filters import scale as scale_canvas
from pixelai.inspect_tool import load_frames_as_canvases
from pixelai.pixelate import resize_pixel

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
        getter = getattr(rgba, "get_flattened_data", rgba.getdata)
        canvas.pixels = list(getter())
        return canvas


def _draw_checker(canvas: Canvas, x0: int, y0: int, w: int, h: int, cell: int = 8) -> None:
    for y in range(h):
        for x in range(w):
            col = _CHECKER_A if ((x // cell) + (y // cell)) % 2 == 0 else _CHECKER_B
            canvas.set_pixel(x0 + x, y0 + y, col)


def compose_sheet(
    items: list[tuple[Canvas, str] | tuple[Canvas, str, int]],
    cols: int | None = None,
    scale: int = 0,
    fit: int = 192,
    gap: int = 8,
    cell_bg: RGBA | None = None,
) -> Canvas:
    """Compose labeled sprites onto a checkerboard (or solid-bg) preview contact sheet."""
    if not items:
        raise ValueError("At least one input image is required to build a sheet.")

    n = len(items)
    num_cols = max(1, int(cols)) if cols and cols > 0 else max(1, math.ceil(math.sqrt(n)))
    num_rows = math.ceil(n / num_cols)
    gap_px = max(0, int(gap))

    scaled_items: list[tuple[Canvas, str]] = []
    for entry in items:
        if len(entry) == 3:
            canvas, label, item_scale = entry
        else:
            canvas, label = entry
            item_scale = 0

        work = canvas
        if item_scale and item_scale > 0:
            s = int(item_scale)
        elif scale and scale > 0:
            s = int(scale)
        elif fit and fit > 0 and canvas.height > 0:
            if canvas.height > fit:
                new_w = max(1, int(round(canvas.width * fit / canvas.height)))
                work = resize_pixel(canvas, new_w, fit, mode=False)
                s = 1
            else:
                s = max(1, int(round(fit / canvas.height)))
        else:
            s = 1
        scaled = scale_canvas(work, s) if s > 1 else work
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
        if cell_bg is not None:
            out.draw_rect(sx, sy, sprite.width, sprite.height, cell_bg, filled=True)
        else:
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
    items: list[tuple[Canvas, str] | tuple[Canvas, str, int]] = []
    label_idx = 0
    for path_str in args.inputs:
        p = Path(path_str)
        if p.suffix.lower() == ".gif":
            gif_frames = load_frames_as_canvases(p)
            for f_idx, frame in enumerate(gif_frames):
                lbl = raw_labels[label_idx] if label_idx < len(raw_labels) else f"F{f_idx}"
                items.append((frame, "" if args.no_labels else lbl))
                label_idx += 1
        else:
            canvas = load_png_as_canvas(p)
            lbl = raw_labels[label_idx] if label_idx < len(raw_labels) else p.stem
            items.append((canvas, "" if args.no_labels else lbl))
            label_idx += 1

    all_items = list(items)
    sample_n = int(getattr(args, "sample", 0) or 0)
    if sample_n > 0 and len(items) > sample_n:
        if sample_n == 1:
            items = [items[0]]
        else:
            last_idx = len(items) - 1
            indices = [round(i * last_idx / (sample_n - 1)) for i in range(sample_n)]
            items = [items[idx] for idx in indices]

    consec_m = int(getattr(args, "consecutive", 0) or 0)
    if consec_m > 0 and all_items:
        for idx in range(min(consec_m, len(all_items))):
            c, lbl = all_items[idx][0], all_items[idx][1]
            step_lbl = "" if args.no_labels else (f"STEP {lbl}" if lbl else f"STEP {idx}")
            items.append((c, step_lbl))

    if args.loop_seam and len(all_items) >= 2:
        first_c = all_items[0][0]
        last_c = all_items[-1][0]
        items.append((last_c, "" if args.no_labels else "LAST"))
        items.append((first_c, "" if args.no_labels else "FIRST"))

    if args.compare_1x and items:
        expanded: list[tuple[Canvas, str] | tuple[Canvas, str, int]] = []
        if len(items) <= 4:
            for entry in items:
                c, lbl = entry[0], entry[1]
                expanded.append((c, "" if args.no_labels else (f"{lbl} 1X" if lbl else "1X"), 1))
                expanded.append(entry)
            items = expanded
        else:
            first_c, first_lbl = items[0][0], items[0][1]
            items.insert(0, (first_c, "" if args.no_labels else (f"{first_lbl} 1X" if first_lbl else "1X"), 1))

    ref_path = getattr(args, "ref", None)
    if ref_path:
        ref_canvas = load_png_as_canvas(ref_path)
        items.insert(0, (ref_canvas, "" if args.no_labels else "REF"))

    cell_bg = parse_color(args.plain_bg) if args.plain_bg else None
    sheet = compose_sheet(
        items,
        cols=args.cols,
        scale=args.scale,
        fit=args.fit,
        gap=args.gap,
        cell_bg=cell_bg,
    )
    export_png(sheet, args.output)
    payload = {
        "ok": True,
        "output": str(args.output),
        "count": len(items),
        "width": sheet.width,
        "height": sheet.height,
        "loop_seam": bool(args.loop_seam),
        "compare_1x": bool(args.compare_1x),
        "ref": str(ref_path) if ref_path else None,
        "sample": sample_n,
        "consecutive": consec_m,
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


def export_mp4(frames: list[Canvas], output_path: str | Path, fps: int = 24) -> int:
    """Export frames as a crisp nearest-neighbor H.264 MP4 using ffmpeg.

    Returns the resulting file size in bytes. Raises RuntimeError if ffmpeg is unavailable.
    """
    import shutil
    import subprocess
    import tempfile

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError(
            "ffmpeg is required for --mp4 export but was not found on PATH."
        )
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for idx, frame in enumerate(frames):
            export_png(frame, tmp_dir / f"frame_{idx:05d}.png")
        cmd = [
            ffmpeg,
            "-y",
            "-framerate",
            str(max(1, int(fps))),
            "-i",
            str(tmp_dir / "frame_%05d.png"),
            "-vf",
            "pad=ceil(iw/2)*2:ceil(ih/2)*2",
            "-sws_flags",
            "neighbor",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"ffmpeg failed ({res.returncode}): {res.stderr.strip()}")
    return out.stat().st_size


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
    gif_size = Path(args.output).stat().st_size
    payload: dict[str, Any] = {
        "ok": True,
        "output": str(args.output),
        "file_size_bytes": gif_size,
        "frames": len(frames),
        "width": frames[0].width,
        "height": frames[0].height,
        "durations_ms": durations,
        "ping_pong": bool(args.ping_pong),
        "loop": args.loop,
        "scale": args.scale,
    }
    if getattr(args, "mp4", None):
        avg_ms = sum(durations) / max(1, len(durations))
        mp4_fps = int(args.mp4_fps) if getattr(args, "mp4_fps", None) else max(1, round(1000.0 / max(1.0, avg_ms)))
        mp4_size = export_mp4(frames, args.mp4, fps=mp4_fps)
        payload["mp4_output"] = str(args.mp4)
        payload["mp4_fps"] = mp4_fps
        payload["mp4_size_bytes"] = mp4_size

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"Saved GIF ({len(frames)} frames, {frames[0].width}x{frames[0].height}, "
            f"{gif_size} bytes): {args.output}"
        )
    return 0


def unpack_frames(
    input_path: str | Path,
    out_dir: str | Path,
    *,
    cell: tuple[int, int] | None = None,
    cols: int = 0,
    rows: int = 0,
    pad: int = 0,
    prefix: str = "frame_",
    skip_empty: bool = False,
) -> dict[str, Any]:
    """Unpack an animated GIF or grid spritesheet PNG into individual PNG frame files."""
    from pixelai.filter_cli import load_image_frames
    from pixelai import filters as flt

    in_path = Path(input_path)
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)

    frames, durations, loop = load_image_frames(in_path)
    extracted: list[Canvas] = []
    out_durations: list[int] = []

    if len(frames) > 1 and cell is None and cols <= 0 and rows <= 0:
        extracted = frames
        out_durations = durations
    else:
        sheet = frames[0]
        if cell is not None:
            cw, ch = cell
            step_x = cw + pad
            step_y = ch + pad
            grid_cols = max(1, (sheet.width + pad) // step_x)
            grid_rows = max(1, (sheet.height + pad) // step_y)
        elif cols > 0 or rows > 0:
            grid_cols = max(1, cols or 1)
            grid_rows = max(1, rows or 1)
            cw = (sheet.width - pad * (grid_cols - 1)) // grid_cols
            ch = (sheet.height - pad * (grid_rows - 1)) // grid_rows
            if cw <= 0 or ch <= 0:
                raise ValueError(f"Invalid grid {grid_cols}x{grid_rows} for image {sheet.width}x{sheet.height}")
            step_x = cw + pad
            step_y = ch + pad
        else:
            extracted = [sheet]
            out_durations = [durations[0] if durations else 100]
            grid_cols = grid_rows = 0
            cw = ch = step_x = step_y = 0

        if grid_cols > 0 and grid_rows > 0:
            for r in range(grid_rows):
                for c in range(grid_cols):
                    x0 = c * step_x
                    y0 = r * step_y
                    if x0 + cw > sheet.width or y0 + ch > sheet.height:
                        continue
                    tile = flt.crop(sheet, x0, y0, cw, ch)
                    if skip_empty and not any(px[3] > 0 for px in tile.pixels):
                        continue
                    extracted.append(tile)
                    out_durations.append(100)

    written: list[str] = []
    for idx, frame in enumerate(extracted):
        fp = dest / f"{prefix}{idx:03d}.png"
        export_png(frame, fp)
        written.append(str(fp))

    return {
        "ok": True,
        "input": str(in_path),
        "output_dir": str(dest),
        "frames": len(written),
        "width": extracted[0].width if extracted else 0,
        "height": extracted[0].height if extracted else 0,
        "durations_ms": out_durations,
        "loop": loop,
        "files": written,
    }


def _cmd_unpack(args: Any) -> int:
    cell: tuple[int, int] | None = None
    if args.cell:
        parts = args.cell.lower().replace("×", "x").split("x")
        if len(parts) != 2:
            raise ValueError(f"Expected WxH for --cell, got {args.cell!r}")
        cell = (int(parts[0]), int(parts[1]))

    payload = unpack_frames(
        args.input,
        args.output_dir,
        cell=cell,
        cols=args.cols,
        rows=args.rows,
        pad=args.pad,
        prefix=args.prefix,
        skip_empty=args.skip_empty,
    )
    if args.meta:
        Path(args.meta).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Unpacked {payload['frames']} frame(s) ({payload['width']}x{payload['height']}) -> {args.output_dir}")
    return 0


def register(subparsers: Any) -> None:
    """Register `sheet`, `pack-frames`, `gif`, and `unpack` CLI subcommands."""
    sheet_p = subparsers.add_parser(
        "sheet",
        help="Arrange PNG images or unpacked GIF frames into a labeled preview contact sheet.",
    )
    sheet_p.add_argument("inputs", nargs="+", help="Input PNG/GIF image files to arrange.")
    sheet_p.add_argument("-o", "--output", required=True, help="Output contact sheet PNG path.")
    sheet_p.add_argument("--labels", help="Comma-separated labels (defaults to filenames or F0..Fn for GIFs).")
    sheet_p.add_argument("--no-labels", action="store_true", help="Omit text labels above cells.")
    sheet_p.add_argument("--cols", type=int, default=0, help="Number of columns (default: auto square grid).")
    sheet_p.add_argument("--scale", type=int, default=0, help="Fixed integer upscale factor (overrides --fit).")
    sheet_p.add_argument("--fit", type=int, default=192, help="Auto-scale each item to ~fit pixels tall (default: 192).")
    sheet_p.add_argument("--gap", type=int, default=8, help="Gap between cells in pixels (default: 8).")
    sheet_p.add_argument("--loop-seam", action="store_true", help="Append LAST and FIRST frames side-by-side to inspect loop continuity.")
    sheet_p.add_argument("--compare-1x", action="store_true", help="Include a native 1x cell alongside zoomed previews to verify 1x readability.")
    sheet_p.add_argument("--ref", default=None, help="Pin a reference image labeled REF as the first cell on the review sheet.")
    sheet_p.add_argument("--sample", type=int, default=0, help="Evenly sample N frames across a long animation (0 = include all).")
    sheet_p.add_argument("--consecutive", type=int, default=0, help="Append M consecutive frames from the start to inspect fine step motion.")
    sheet_p.add_argument("--plain-bg", default=None, help="Solid hex background color for cells instead of checkerboard (e.g. '#222226').")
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
    gif_p.add_argument("--mp4", default=None, help="Optional crisp nearest-neighbor H.264 MP4 output path (requires ffmpeg).")
    gif_p.add_argument("--mp4-fps", type=int, default=None, help="Override FPS for --mp4 export (default: derived from --delay).")
    gif_p.add_argument("--json", action="store_true", help="Print JSON summary.")
    gif_p.set_defaults(func=_cmd_gif)

    unpack_p = subparsers.add_parser(
        "unpack",
        help="Unpack an animated GIF or grid spritesheet PNG into individual PNG frame files.",
    )
    unpack_p.add_argument("input", help="Input animated GIF or spritesheet PNG file.")
    unpack_p.add_argument("-o", "--output-dir", required=True, help="Destination directory for extracted PNG frames.")
    unpack_p.add_argument("--cell", help="Cell size WxH for slicing a spritesheet (e.g. 32x32).")
    unpack_p.add_argument("--cols", type=int, default=0, help="Grid columns for slicing a spritesheet.")
    unpack_p.add_argument("--rows", type=int, default=0, help="Grid rows for slicing a spritesheet.")
    unpack_p.add_argument("--pad", type=int, default=0, help="Padding between spritesheet cells in pixels (default: 0).")
    unpack_p.add_argument("--prefix", default="frame_", help="Output filename prefix (default: frame_).")
    unpack_p.add_argument("--skip-empty", action="store_true", help="Skip fully transparent cells when slicing a spritesheet.")
    unpack_p.add_argument("--meta", help="Optional JSON path to write extracted frame metadata and durations.")
    unpack_p.add_argument("--json", action="store_true", help="Print JSON summary.")
    unpack_p.set_defaults(func=_cmd_unpack)
