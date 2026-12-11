"""CLI subcommand `pixelai normalize` for recovering native 1:1 pixel art.

Estimates a pixel grid when evidence survives rescaling and compression.
Reference mode can preserve the input grid and clean the output palette
separately; it does not claim to recover lost original pixels.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from collections import Counter
from pathlib import Path

from PIL import Image, ImageOps

from pixelai.grid_detect import GridDetectionResult, detect_grid
from pixelai.grid_reconstruct import (
    clean_flat_background,
    consolidate_near_colors,
    render_grid_overlay,
    two_stage_reconstruct,
)

from pixelai.reference_palette import (
    clean_palette,
    clean_palette_reserving_background,
    read_palette,
    parse_inline_palette,
    visible_rgb_count,
)

SUPPORTED_EXTS = {".png", ".jpg", ".jpeg", ".jfif", ".webp"}


def _extract_native_palette(img: Image.Image, max_colors: int = 16) -> dict[str, object]:
    """Extract dominant visible RGB hex colors from a 1:1 native RGBA image."""
    rgba = img.convert("RGBA")
    counts: Counter[tuple[int, int, int]] = Counter()
    for r, g, b, a in rgba.getdata():
        if a > 0:
            counts[(r, g, b)] += 1

    limit = max(1, min(64, max_colors if max_colors > 0 else 16))
    top_rgb = [rgb for rgb, _ in counts.most_common(limit)]
    # Sort from darkest to lightest by perceived luminance
    top_rgb.sort(key=lambda c: 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2])
    hex_colors = [f"#{r:02x}{g:02x}{b:02x}" for r, g, b in top_rgb]
    named = {f"c{i:02d}": hx for i, hx in enumerate(hex_colors)}
    return {
        "count": len(hex_colors),
        "colors": hex_colors,
        "palette": hex_colors,
        "named": named,
    }


def _fitted_grid(size, native, label):
    width, height = size
    cols, rows = native
    if not (0 < cols <= width and 0 < rows <= height):
        raise ValueError("--native-size must be positive and no larger than the input crop")
    confidence = "unverified" if label == "reference_kept" else "manual"
    return GridDetectionResult(width/cols, height/rows, cols, rows, 0, 0, label, confidence)


def _reference_hold(grid, fmt):
    if grid.confidence != "high":
        return "weak_grid_evidence"
    if max(grid.step_x, grid.step_y) > 1.12 * min(grid.step_x, grid.step_y):
        return "inconsistent_axis_steps"
    if fmt == "JPEG" and any(abs(step - 8 * round(step / 8)) <= .3 for step in (grid.step_x, grid.step_y)):
        return "possible_jpeg_block_period"
    signal = grid.detectors.get("autocorr", {})
    if signal and max(signal["score_x"], signal["score_y"]) < .06:
        return "weak_periodic_signal"
    return None


def _grid_step_options(grid, size):
    """Offer plausible square-grid scales for inspection, never auto-approval."""
    if max(grid.step_x, grid.step_y) > 1.12 * min(grid.step_x, grid.step_y):
        return []
    width, height = size
    center = (grid.step_x + grid.step_y) / 2.0
    options = []
    seen = set()
    for ratio in (0.5, 1.0, 2.0):
        step = center * ratio
        if not 2.0 <= step <= min(width, height) / 2.0:
            continue
        native_size = (max(1, round(width / step)), max(1, round(height / step)))
        if native_size not in seen:
            options.append({"step": round(step, 3), "native_size": list(native_size),
                            "verified": False})
            seen.add(native_size)
    return options


def _no_source_overwrite(sources, destinations):
    occupied = {path.resolve() for path in sources}
    for dest in filter(None, destinations):
        resolved = dest.resolve()
        if resolved in occupied or (dest.exists() and any(path.exists() and path.samefile(dest) for path in occupied)):
            raise ValueError("normalize artifacts may not overwrite a source or each other")
        occupied.add(resolved)


def _process_single(
    src_path: Path,
    out_path: Path | None,
    overlay_path: Path | None,
    palette_path: Path | None,
    *,
    mode: str,
    force_step: float | None,
    min_step: float,
    max_step: float,
    square: bool,
    colors: int,
    palette_snap: bool,
    dark_stroke: bool,
    snap_cuts: bool,
    center_weight: bool,
    color_mode: str,
    clean_bg: bool,
    bg_tol: float,
    remove_bg: bool,
    denoise: float,
    trim: bool,
    scale: int,
    reference: bool,
    crop: tuple[int, int, int, int] | None,
    native_size: tuple[int, int] | None,
    keep_grid: bool,
    output_colors: int | None,
    swatches: dict | None,
    working_image: Path | None = None,
    background_mask_path: Path | None = None,
    regular_palette_path: Path | None = None,
    palette_method: str | None = None,
) -> dict[str, object]:
    with Image.open(src_path) as original:
        if reference and getattr(original, "is_animated", False):
            raise ValueError("normalize --reference requires a still image; export an individual frame first")
        fmt = original.format
        im = ImageOps.exif_transpose(original) if reference or crop else original
        source_size = list(im.size)
        if crop is not None:
            x, y, w, h = crop
            if x < 0 or y < 0 or w <= 0 or h <= 0 or x+w > im.width or y+h > im.height:
                raise ValueError("--crop must be a positive rectangle inside the input image")
            im = im.crop((x, y, x+w, y+h))
        if im.width * im.height > 4_000_000 and (reference or output_colors or swatches):
            raise ValueError("reference processing exceeds 4 million pixels; use --crop first")
        im.load()
        if working_image is not None:
            im.convert("RGBA").save(working_image, "PNG")
        t0 = time.perf_counter()
        candidate = None
        step_options = []
        hold = None
        if keep_grid:
            grid = _fitted_grid(im.size, im.size, "kept")
        elif native_size is not None:
            grid = _fitted_grid(im.size, native_size, "native_size")
            snap_cuts = False
        else:
            grid = detect_grid(im, mode=mode, force_step=force_step, square=square,
                               min_step=min_step, max_step=max_step)
            if reference and force_step is None:
                hold = _reference_hold(grid, fmt)
                if hold:
                    candidate = grid.to_dict()
                    step_options = _grid_step_options(grid, im.size)
                    grid = _fitted_grid(im.size, im.size, "reference_kept")
        detect_s = time.perf_counter() - t0

        t1 = time.perf_counter()
        grid_unchanged = im.size == (grid.cols, grid.rows)
        if grid_unchanged and (reference or keep_grid or native_size is not None):
            native = im.convert("RGBA")
        else:
            native = two_stage_reconstruct(
                im,
                grid,
                k_colors=colors,
                palette_snap=palette_snap,
                dark_stroke=dark_stroke,
                snap_cuts=snap_cuts,
                center_weight=center_weight,
                color_mode=color_mode,
            )
        bg_rgb: tuple[int, int, int] | None = None
        bg_cleaned_px = 0
        if clean_bg or remove_bg:
            native, bg_rgb, bg_cleaned_px = clean_flat_background(
                native,
                tolerance=bg_tol,
                remove_bg=remove_bg,
            )
        denoised_colors = 0
        if denoise > 0.0 and not swatches and not output_colors:
            native, denoised_colors = consolidate_near_colors(native, tolerance=denoise)

        palette_metrics = None
        if output_colors is not None or swatches:
            chosen_method = palette_method or ("coverage" if reference else "median")
            before = visible_rgb_count(native)
            background = None
            if background_mask_path is not None:
                unquantized = native
                native, background, mask = clean_palette_reserving_background(
                    unquantized, output_colors, method=chosen_method)
                if mask is not None:
                    mask.save(background_mask_path, "PNG")
                    if regular_palette_path is not None:
                        clean_palette(unquantized, output_colors, None, method=chosen_method).save(regular_palette_path, "PNG")
            else:
                native = clean_palette(native, output_colors, swatches, method=chosen_method)
            palette_metrics = {"mode": "fixed" if swatches else "reduced", "before": before,
                               "after": visible_rgb_count(native), "limit": len(swatches) if swatches else output_colors,
                               "method": "fixed" if swatches else chosen_method}
            if background is not None:
                palette_metrics["background"] = background

        trimmed = False
        if trim:
            bbox = native.getbbox()
            if bbox is not None and bbox != (0, 0, native.width, native.height):
                native = native.crop(bbox)
                trimmed = True
        if (reference or output_colors or swatches) and native.width * native.height * scale**2 > 16_000_000:
            raise ValueError("reference output exceeds 16 million pixels; reduce --scale")
        reconstructed = (
            native.resize((native.width * scale, native.height * scale), Image.Resampling.NEAREST)
            if scale > 1
            else native
        )
        recon_s = time.perf_counter() - t1

        if out_path is not None:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            reconstructed.save(out_path, "PNG")

        if overlay_path is not None:
            overlay_path.parent.mkdir(parents=True, exist_ok=True)
            overlay_img = im.convert("RGB") if grid_unchanged else render_grid_overlay(im, grid, snap_cuts=snap_cuts)
            overlay_img.save(overlay_path, "PNG")

        palette_data: dict[str, object] | None = None
        if palette_path is not None:
            palette_data = _extract_native_palette(native, max_colors=palette_metrics["limit"] if palette_metrics else (colors or 16))
            palette_data["source"] = str(src_path)
            palette_path.parent.mkdir(parents=True, exist_ok=True)
            palette_path.write_text(json.dumps(palette_data, indent=2) + "\n", encoding="utf-8")

        info = grid.to_dict()
        info.update({
            "input": str(src_path),
            "source_size": source_size,
            "crop": list(crop) if crop else None,
            "working_size": list(im.size),
            "grid_decision": "kept" if grid_unchanged else ("manual" if native_size or force_step else "estimate"),
            "overlay_marked": overlay_path is not None and not grid_unchanged,
            "grid_hold_reason": hold,
            "candidate_grid": candidate,
            "grid_step_options": step_options,
            "palette_cleanup": palette_metrics,
            "output_size": [reconstructed.width, reconstructed.height],
            "snap_cuts": snap_cuts,
            "center_weight": center_weight,
            "color_mode": color_mode,
            "bg_cleaned_px": bg_cleaned_px,
            "denoised_colors": denoised_colors,
            "trimmed": trimmed,
            "detect_s": round(detect_s, 3),
            "recon_s": round(recon_s, 3),
        })
        if bg_rgb is not None:
            info["bg_color"] = f"#{bg_rgb[0]:02x}{bg_rgb[1]:02x}{bg_rgb[2]:02x}"
        if out_path is not None:
            info["output"] = str(out_path)
        if overlay_path is not None:
            info["overlay"] = str(overlay_path)
        if palette_path is not None and palette_data is not None:
            info["palette"] = str(palette_path)
            info["palette_colors"] = palette_data["count"]
        return info


def prepare_reference(
    source: Path, output: Path, grid_overlay: Path, palette_output: Path, working_image: Path,
    *, crop=None, native_size=None, keep_grid=False, output_colors=16, swatches=None,
    background_mask_path: Path | None = None,
    regular_palette_path: Path | None = None,
) -> dict[str, object]:
    """Run the conservative normalize pipeline for a single review bundle."""
    if regular_palette_path is not None and background_mask_path is None:
        raise ValueError("comparing palettes requires background reservation")
    if background_mask_path is not None and (swatches or output_colors is None):
        raise ValueError("background reservation requires a derived palette")
    return _process_single(
        source, output, grid_overlay, palette_output, working_image=working_image,
        mode="full", force_step=None, min_step=2.0, max_step=32.0, square=False,
        colors=0, palette_snap=False, dark_stroke=False, snap_cuts=True,
        center_weight=True, color_mode="median", clean_bg=False, bg_tol=22,
        remove_bg=False, denoise=0, trim=False, scale=1,
        reference=True, crop=crop, native_size=native_size, keep_grid=keep_grid,
        output_colors=output_colors, swatches=swatches, background_mask_path=background_mask_path,
        regular_palette_path=regular_palette_path,
    )


def cmd_normalize(args: argparse.Namespace) -> int:
    src = Path(args.input)
    if not src.exists():
        raise FileNotFoundError(f"Input path not found: {src}")

    scale = max(1, int(args.scale))
    snap_cuts = not bool(args.no_snap_cuts)
    center_weight = not bool(args.no_center_weight)
    clean_bg = not (args.no_clean_bg or args.reference)
    if args.step is not None and (not math.isfinite(args.step) or args.step < 1):
        raise ValueError("--step needs a finite cell size of at least 1")
    if args.output_colors is not None and not 2 <= args.output_colors <= 256:
        raise ValueError("--output-colors needs an integer from 2 to 256")
    if args.palette_snap and (args.output_colors is not None or args.palette_file or args.palette_colors):
        raise ValueError("choose either --palette-snap or final palette cleanup, not both")
    swatches = (read_palette(args.palette_file) if args.palette_file else
                parse_inline_palette(args.palette_colors) if args.palette_colors else None)
    reference_options = dict(reference=args.reference, crop=args.crop, native_size=args.native_size,
                             keep_grid=args.keep_grid, output_colors=args.output_colors, swatches=swatches,
                             palette_method=args.palette_method)

    if src.is_dir():
        files = sorted(
            p for p in src.iterdir()
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS
        )
        if not files:
            raise ValueError(f"No supported image files found in directory: {src}")
        out_dir = Path(args.output) if args.output else None
        overlay_dir = Path(args.overlay) if args.overlay else None
        palette_dir = Path(args.extract_palette) if args.extract_palette else None

        _no_source_overwrite(files + ([Path(args.palette_file)] if args.palette_file else []), (
            dest for p in files for dest in (
                out_dir / f"{p.stem}_native.png" if out_dir else None,
                overlay_dir / f"{p.stem}_grid.png" if overlay_dir else None,
                palette_dir / f"{p.stem}_palette.json" if palette_dir else None,
            )
        ))
        results: list[dict[str, object]] = []
        for p in files:
            out_p = (out_dir / f"{p.stem}_native.png") if out_dir else None
            ov_p = (overlay_dir / f"{p.stem}_grid.png") if overlay_dir else None
            pal_p = (palette_dir / f"{p.stem}_palette.json") if palette_dir else None
            res = _process_single(
                p,
                out_p,
                ov_p,
                pal_p,
                mode=args.mode,
                force_step=args.step,
                min_step=args.min_step,
                max_step=args.max_step,
                square=args.square,
                colors=args.colors,
                palette_snap=args.palette_snap,
                dark_stroke=args.dark_stroke,
                snap_cuts=snap_cuts,
                center_weight=center_weight,
                color_mode=args.color_mode,
                clean_bg=clean_bg,
                bg_tol=args.bg_tol,
                remove_bg=args.remove_bg,
                denoise=args.denoise,
                trim=args.trim,
                scale=scale,
                **reference_options,
            )
            results.append(res)
            if not args.json:
                print(
                    f"{p.name:36s} {res['cols']}x{res['rows']} "
                    f"(step {res['step_x']:.2f}x{res['step_y']:.2f}, {res['grid_hold_reason'] or res['confidence']})"
                )
        if args.json:
            print(json.dumps({"ok": True, "count": len(results), "results": results}, indent=2))
        return 0

    out_path = Path(args.output) if args.output else None
    overlay_path = Path(args.overlay) if args.overlay else None
    palette_path = Path(args.extract_palette) if args.extract_palette else None
    _no_source_overwrite([src] + ([Path(args.palette_file)] if args.palette_file else []),
                         (out_path, overlay_path, palette_path))
    res = _process_single(
        src,
        out_path,
        overlay_path,
        palette_path,
        mode=args.mode,
        force_step=args.step,
        min_step=args.min_step,
        max_step=args.max_step,
        square=args.square,
        colors=args.colors,
        palette_snap=args.palette_snap,
        dark_stroke=args.dark_stroke,
        snap_cuts=snap_cuts,
        center_weight=center_weight,
        color_mode=args.color_mode,
        clean_bg=clean_bg,
        bg_tol=args.bg_tol,
        remove_bg=args.remove_bg,
        denoise=args.denoise,
        trim=args.trim,
        scale=scale,
        **reference_options,
    )
    if args.json:
        print(json.dumps({"ok": True, **res}, indent=2))
    else:
        print(
            f"Normalized {src.name}: {res['source_size'][0]}x{res['source_size'][1]} -> "
            f"{res['cols']}x{res['rows']} (step {res['step_x']:.3f}x{res['step_y']:.3f}, "
            f"consensus={res['consensus']}, confidence={res['confidence']})"
        )
        if res["grid_hold_reason"]:
            print(f"Source grid kept ({res['grid_hold_reason']}); crop a single motif or give --native-size W H.")
            for option in res["grid_step_options"]:
                width, height = option["native_size"]
                print(f"Unverified option: --step {option['step']} (about {width}x{height} native pixels). Inspect before using.")
        if res["palette_cleanup"]:
            colors_info = res["palette_cleanup"]
            print(f"Visible RGB colors: {colors_info['before']} -> {colors_info['after']}.")
        if out_path:
            print(f"Saved: {out_path}")
        if overlay_path:
            print(f"Overlay: {overlay_path}")
        if palette_path:
            print(f"Palette: {palette_path}")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser(
        "normalize",
        help=(
            "Estimate the grid and clean the palette of rescaled or compressed pixel art."
        ),
        description="Estimate and clean the grid and palette independently. Lost detail cannot be recovered exactly.",
    )
    p.add_argument(
        "input",
        help="Path to an image file (PNG/JPG/JFIF/WEBP) or a directory of images.",
    )
    p.add_argument(
        "-o", "--output",
        help="Output PNG path (single image) or output directory (batch folder mode).",
    )
    p.add_argument(
        "--overlay",
        help="Optional output PNG path (or directory) for a magenta detected-grid diagnostic overlay.",
    )
    p.add_argument(
        "--extract-palette",
        help="Optional output JSON path (or directory in batch mode) for the recovered native color palette.",
    )
    p.add_argument(
        "--mode",
        choices=("full", "fast"),
        default="full",
        help="Grid detection mode: 'full' (consensus + arbitration, default) or 'fast' (Stage 1 only).",
    )
    p.add_argument("--reference", action="store_true",
                   help="Hold uncertain grids, do not auto-clean the background, and report any rejected estimate.")
    p.add_argument("--crop", nargs=4, type=int, metavar=("X", "Y", "W", "H"),
                   help="Select one reference region before grid inference (source pixel coordinates).")
    grid_opts = p.add_mutually_exclusive_group()
    grid_opts.add_argument("--native-size", nargs=2, type=int, metavar=("W", "H"),
                           help="Use a known grid size with uniform cuts inside the input crop.")
    grid_opts.add_argument("--keep-grid", action="store_true",
                           help="Skip resampling. Use for palette-only cleanup of small or uncertain references.")
    palette_opts = p.add_mutually_exclusive_group()
    palette_opts.add_argument("--output-colors", type=int, metavar="N",
                              help="Reduce the final output to at most N visible RGB colors, without dithering (2-256).")
    palette_opts.add_argument("--palette-file", help="Map final colors to a JSON palette, leaving alpha unchanged.")
    palette_opts.add_argument("--palette-colors", metavar="HEX,...",
                              help="Map final colors to 1-256 comma-separated RGB hex colors, leaving alpha unchanged.")
    p.add_argument("--palette-method", choices=("coverage", "median"),
                   help="Color reduction method: coverage preserves distinct accents (default for --reference); median favors common colors (default otherwise).")
    grid_opts.add_argument(
        "--step", "--pixel-size",
        dest="step",
        type=float,
        default=None,
        help="Manual cell size in pixels (skips auto-detection). '--pixel-size' is an equivalent alias.",
    )
    p.add_argument(
        "--min-step",
        type=float,
        default=2.0,
        help="Minimum candidate cell size in pixels for auto-detection (default: 2.0).",
    )
    p.add_argument(
        "--max-step",
        type=float,
        default=32.0,
        help="Maximum candidate cell size in pixels for auto-detection (default: 32.0).",
    )
    p.add_argument(
        "--square",
        action="store_true",
        help="Enforce square logical pixels (step_x == step_y).",
    )
    p.add_argument(
        "--colors",
        type=int,
        default=0,
        help="Number of structural quantization clusters / max extracted palette colors (default: 0 = auto).",
    )
    p.add_argument(
        "--palette-snap",
        action="store_true",
        help="Snap output pixels to the quantized structural palette instead of recovering original un-quantized colors.",
    )
    p.add_argument(
        "--dark-stroke",
        action="store_true",
        help="Preserve thin 1px dark outlines on blurred or fractional grids.",
    )
    p.add_argument(
        "--color-mode",
        choices=("median", "mode", "center", "majority"),
        default="median",
        help="Stage B color recovery: 'median' (default), 'mode' (weighted mean), 'center' (detail-preserving), or 'majority' (most frequent source color).",
    )
    p.add_argument(
        "--no-snap-cuts",
        action="store_true",
        help="Disable adaptive gradient cut-snapping and use a strictly uniform lattice.",
    )
    p.add_argument(
        "--no-center-weight",
        action="store_true",
        help="Disable triangular center-weighting inside cells during structural voting.",
    )
    p.add_argument(
        "--no-clean-bg",
        action="store_true",
        help="Disable automatic flat-background JPEG halo/ringing cleanup.",
    )
    p.add_argument(
        "--bg-tol",
        type=float,
        default=22.0,
        help="RGB Euclidean distance tolerance for flat-background halo cleanup (default: 22.0).",
    )
    p.add_argument(
        "--remove-bg",
        action="store_true",
        help="Convert a detected flat outer background (and its halos) to full transparency.",
    )
    p.add_argument(
        "--denoise",
        type=float,
        default=8.0,
        help="RGB Euclidean tolerance for consolidating near-duplicate JPEG speckle colors (default: 8.0, 0 = off).",
    )
    p.add_argument(
        "--trim",
        action="store_true",
        help="Auto-trim transparent outer margins around the reconstructed native 1:1 sprite.",
    )
    p.add_argument(
        "--scale",
        type=int,
        default=1,
        help="Optional integer nearest-neighbor upscale factor for output (default: 1 = native 1:1).",
    )
    p.add_argument(
        "--json",
        action="store_true",
        help="Print detection and reconstruction metrics as JSON.",
    )
    p.set_defaults(func=cmd_normalize)
