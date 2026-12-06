"""Reference normalization bundles for visual review, not source recovery."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw

from pixelai.normalize_cli import prepare_reference
from pixelai.reference_palette import read_palette
from pixelai.reference_repair import propose_repairs


_PANEL = (250, 176)
_PAD = 14
_INK = "#22242e"
_PAPER = "#eeeadd"


def _write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _guide(result, keep_grid):
    decision = result["grid_decision"]
    if result["grid_hold_reason"]:
        return (
            "palette_only_uncertain_grid",
            "Use the palette as a study, not as a restored sprite. Crop one motif or give --native-size W H if known.",
        )
    if decision == "kept":
        return (
            "palette_only_requested" if keep_grid else "palette_only_source_grid",
            "Compare colors and accents on the unchanged grid. Use --palette-file if you have trustworthy swatches.",
        )
    return (
        "review_manual_grid" if decision == "manual" else "review_estimated_grid",
        "Open grid.png to check the cell boundaries. Compare silhouette and thin details at 1x before using the study.",
    )


def _fit(image, zoom):
    w, h = _PANEL
    factor = min(8, w // image.width, h // image.height) if zoom else 1
    if factor > 1:
        return image.resize((image.width * factor, image.height * factor), Image.Resampling.NEAREST), f"{factor}x"
    preview = image.copy()
    preview.thumbnail(_PANEL, Image.Resampling.NEAREST)
    return preview, "1x" if preview.size == image.size else "overview (reduced)"


def _mark_background(base, mask):
    """Tint only the opaquely assigned pixels, without moving the mask."""
    tint = Image.new("RGBA", base.size, "#00d5ee")
    tint.putalpha(mask.point([0] * 255 + [112]))
    return Image.alpha_composite(base, tint)


def _review(source, result, palette, status, metrics, destination, *, marked=None, marked_base=None):
    previews = (_fit(source, False), _fit(result, True))
    row_h = 36 + max(image.height for image, _ in previews)
    create_native = previews[1][1].endswith("x") and previews[1][1] != "1x"
    native_height = result.height + 27 if create_native else 0
    marked_preview = _fit(marked, True) if marked is not None else None
    second_height = max(native_height, marked_preview[0].height + 27 if marked_preview else 0)
    swatch_cols = 16
    swatch_rows = (len(palette) + swatch_cols - 1) // swatch_cols
    width = _PANEL[0] * 2 + 3 * _PAD
    height = row_h + second_height + _PAD * 3 + 20 + swatch_rows * 15
    sheet = Image.new("RGBA", (width, height), _INK)
    draw = ImageDraw.Draw(sheet)
    labels = {
        "palette_only_uncertain_grid": "Grid uncertain | palette only",
        "palette_only_requested": "Source grid kept | palette only",
        "palette_only_source_grid": "Source grid kept | palette cleanup",
        "review_manual_grid": "Manual grid | check thin details",
        "review_estimated_grid": "Estimated grid | check boundaries",
    }
    draw.text((_PAD, 8), labels[status], fill=_PAPER)
    boxes = {}
    for i, ((fitted, factor), label) in enumerate(zip(previews, ("Source selection", "Cleaned reference"), strict=True)):
        x, y = _PAD + i * (_PANEL[0] + _PAD), 36
        draw.text((x, 21), f"{label} | {factor}", fill=_PAPER)
        sheet.alpha_composite(fitted, (x, y))
        boxes["source" if i == 0 else "cleaned"] = {"scale": factor, "rect": [x, y, *fitted.size]}
    if create_native:
        x, y = _PAD + _PANEL[0] + _PAD, row_h + _PAD + 16
        draw.text((x, y - 14), "Cleaned reference | 1x", fill=_PAPER)
        sheet.alpha_composite(result, (x, y))
        boxes["native"] = {"scale": "1x", "rect": [x, y, *result.size]}
    if marked_preview:
        fitted, factor = marked_preview
        x, y = _PAD, row_h + _PAD + 16
        label = "Source" if marked_base == "source" else "Cleaned"
        draw.text((x, y - 14), f"{label}: cyan background | {factor}", fill=_PAPER)
        sheet.alpha_composite(fitted, (x, y))
        boxes["background"] = {"scale": factor, "rect": [x, y, *fitted.size], "base": marked_base}
    y = row_h + second_height + _PAD * 2
    summary = f"Visible RGB colors: {metrics['before']} to {metrics['after']}"
    if background := metrics.get("background"):
        summary += (f" | Background: {background['color']}" if background["status"] == "applied"
                    else " | No flat background reserved")
    draw.text((_PAD, y), summary, fill=_PAPER)
    for i, color in enumerate(palette):
        x = _PAD + (i % swatch_cols) * 22
        top = y + 15 + (i // swatch_cols) * 15
        draw.rectangle((x, top, x + 19, top + 11), fill=color)
    sheet.save(destination, "PNG")
    return boxes


def _palette_regions(image, mask):
    colors = (set(), set())
    raw = image.tobytes()
    for i, is_background in enumerate(mask.tobytes()):
        offset = i * 4
        if raw[offset + 3]:
            colors[bool(is_background)].add(raw[offset:offset + 3])
    subject, background = colors
    return {"outside_mask": len(subject), "inside_mask": len(background), "total": len(subject | background)}


def _compare_palettes(regular, reserved, mask, destination, limit):
    variants = (("Regular palette", regular), ("Background reserved", reserved))
    panels = [_fit(image, True) for _, image in variants]
    height = 70 + max(preview.height for preview, _ in panels)
    sheet = Image.new("RGBA", (_PANEL[0] * 2 + 3 * _PAD, height), _INK)
    draw = ImageDraw.Draw(sheet)
    draw.text((_PAD, 7), f"Same grid and color limit ({limit})", fill=_PAPER)
    result = {}
    for i, ((label, image), (preview, factor)) in enumerate(zip(variants, panels, strict=True)):
        x, y = _PAD + i * (_PANEL[0] + _PAD), 38
        draw.text((x, 23), f"{label} | {factor}", fill=_PAPER)
        sheet.alpha_composite(preview, (x, y))
        counts = _palette_regions(image, mask)
        draw.text((x, y + preview.height + 8),
                  f"Colors outside / in mask: {counts['outside_mask']} / {counts['inside_mask']}", fill=_PAPER)
        result["regular" if i == 0 else "reserved"] = counts
    sheet.save(destination, "PNG")
    return result


def _write_sprite_review(sprite, destination):
    preview, scale = _fit(sprite, True)
    zoomed = scale.endswith("x") and scale != "1x"
    rows = [(preview, scale)]
    if zoomed:
        rows.insert(0, (sprite, "1x"))
    width = 2 * _PANEL[0] + 3 * _PAD
    sheet = Image.new("RGBA", (width, 34 + sum(im.height + 30 for im, _ in rows)), _INK)
    draw = ImageDraw.Draw(sheet)
    draw.text((_PAD, 7), "Sprite proposal | check the edge on both backgrounds", fill=_PAPER)
    y = 23
    for image, factor in rows:
        for col, (name, color) in enumerate((("Light", "#eeeadd"), ("Dark", "#141b26"))):
            x = _PAD + col * (_PANEL[0] + _PAD)
            draw.text((x, y), f"{name} | {factor}", fill=_PAPER)
            panel = Image.new("RGBA", image.size, color)
            panel.alpha_composite(image)
            sheet.paste(panel, (x, y + 16))
        y += image.height + 30
    sheet.save(destination, "PNG")


def _extract_sprite(base, mask, sprite_path, sheet_path, *, base_name="cleaned.png"):
    sprite = base.copy()
    sprite.paste((0, 0, 0, 0), (0, 0, *sprite.size), mask)
    sprite.save(sprite_path, "PNG")
    _write_sprite_review(sprite, sheet_path)
    return {"status": "review_required", "cleared_pixels": mask.histogram()[255], "base": base_name}


def run(args):
    source = Path(args.image)
    if not source.is_file():
        raise ValueError("workflow reference needs one still input image")
    destination = Path(args.output).absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError("workflow reference output directory already exists")
    limit = args.output_colors if args.output_colors is not None else 16
    if not 2 <= limit <= 64:
        raise ValueError("--output-colors needs an integer from 2 to 64")
    if args.reserve_background and args.palette_file:
        raise ValueError("--reserve-background derives colors and cannot be used with --palette-file")
    if args.compare_background and not args.reserve_background:
        raise ValueError("--compare-background requires --reserve-background")
    if args.extract_sprite and not args.reserve_background:
        raise ValueError("--extract-sprite requires --reserve-background")
    swatches = read_palette(args.palette_file) if args.palette_file else None
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".pixelai-reference-", dir=destination.parent) as temp:
        temp = Path(temp)
        bundle = temp / "bundle"
        bundle.mkdir()
        cropped = temp / "working.png"
        cleaned_path, palette, overlay, review = (bundle / name for name in ("cleaned.png", "palette.json", "grid.png", "review.png"))
        background_mask = bundle / "background.png"
        regular_palette = bundle / "cleaned-regular.png"
        comparison_sheet = bundle / "palette-comparison.png"
        info = prepare_reference(
            source, cleaned_path, overlay, palette, cropped,
            crop=args.crop, native_size=args.native_size, keep_grid=args.keep_grid,
            output_colors=None if swatches else limit, swatches=swatches,
            background_mask_path=background_mask if args.reserve_background else None,
            regular_palette_path=regular_palette if args.compare_background else None,
        )
        if args.require_reconstructed_grid and info["grid_decision"] == "kept":
            raise ValueError("no smaller grid was reconstructed; review the crop or supply a verified --native-size")
        status, next_step = _guide(info, args.keep_grid)
        colors = json.loads(palette.read_text(encoding="utf-8"))
        colors["source"] = source.name
        _write_json(palette, colors)
        background_review = bundle / "background-review.png"
        marked = None
        marked_base = None
        repairs = None
        native_grid = args.native_size is not None or info["grid_decision"] == "estimate"
        sprite_path, sprite_sheet = bundle / "sprite.png", bundle / "sprite-review.png"
        repaired_sprite = bundle / "sprite-repaired.png"
        repaired_sprite_sheet = bundle / "sprite-repaired-review.png"
        extraction = None
        if args.extract_sprite:
            extraction = {"status": "no_reserved_background" if native_grid else "grid_not_confirmed"}
        repair_image, repair_sheet = bundle / "repaired.png", bundle / "repair-review.png"
        comparison = {"status": "no_reserved_background"} if args.compare_background else None
        with Image.open(cropped) as original, Image.open(cleaned_path) as cleaned:
            original, cleaned = original.convert("RGBA"), cleaned.convert("RGBA")
            if background_mask.is_file():
                # The mask is defined on the output grid, never a rescaled source mask.
                same_grid = info["grid_decision"] == "kept"
                marked_base = "source" if same_grid else "cleaned"
                with Image.open(background_mask) as mask:
                    marked = _mark_background(original if same_grid else cleaned, mask)
                    if args.extract_sprite and native_grid:
                        extraction = _extract_sprite(cleaned, mask, sprite_path, sprite_sheet)
                    if args.compare_background:
                        with Image.open(regular_palette) as regular:
                            counts = _compare_palettes(regular, cleaned, mask, comparison_sheet, limit)
                        comparison = {"status": "compared", **counts}
                marked.save(background_review, "PNG")
            if args.repair_pixels:
                if native_grid:
                    repairs = propose_repairs(cleaned, background_mask, repair_image, repair_sheet)
                    if sprite_path.is_file() and repair_image.is_file():
                        with Image.open(repair_image) as repaired, Image.open(background_mask) as mask:
                            variant = _extract_sprite(repaired, mask, repaired_sprite, repaired_sprite_sheet,
                                                      base_name=repair_image.name)
                        extraction["repaired_variant"] = variant
                else:
                    repairs = {"status": "grid_not_confirmed", "changed_pixels": 0}
            boxes = _review(original, cleaned, colors["colors"], status, info["palette_cleanup"],
                            review, marked=marked, marked_base=marked_base)
        files = {"review": "review.png", "cleaned": "cleaned.png", "palette": "palette.json", "report": "report.json"}
        if marked is not None:
            files["background"] = background_mask.name
            files["background_review"] = background_review.name
            next_step += " Cyan in the review marks the assigned background. Inspect background-review.png at full size."
        elif args.reserve_background:
            next_step += " No separate background was reserved; review the regular palette or crop one motif with a flat margin on all sides."
        if comparison is not None and comparison["status"] == "compared":
            files["regular_palette_image"] = regular_palette.name
            files["palette_comparison"] = comparison_sheet.name
            next_step += " Compare both palettes in palette-comparison.png at the same grid and color limit."
        if repair_image.is_file():
            files["repair_proposal"] = repair_image.name
            if repair_sheet.is_file():
                files["repair_review"] = repair_sheet.name
            next_step += " Review the proposed pixel changes before accepting repaired.png; cleaned.png is unchanged."
        elif repairs is not None and repairs["status"] == "grid_not_confirmed":
            next_step += " Pixel repair did not run without a native grid; give --native-size W H only if supported by the reference."
        if sprite_path.is_file():
            files["sprite_proposal"] = sprite_path.name
            files["sprite_review"] = sprite_sheet.name
            next_step += " Check sprite-review.png on both backgrounds for fringes or missing edge pixels."
            if repaired_sprite.is_file():
                files["repaired_sprite_proposal"] = repaired_sprite.name
                files["repaired_sprite_review"] = repaired_sprite_sheet.name
                next_step += " If the repair is accepted, use sprite-repaired.png; sprite.png remains the unretouched baseline."
        elif extraction is not None:
            next_step += " No transparent sprite was exported; it requires a credible native grid and a reserved background."
        if info["overlay_marked"]:
            files["grid"] = "grid.png"
        else:
            overlay.unlink()
        del info["input"], info["output"], info["overlay"], info["palette"], info["detect_s"], info["recon_s"]
        report = {
            "schema_version": 1, "status": status, "source": source.name,
            "next_step": next_step, "files": files, "review_panels": boxes,
            "normalize": info, "artistic_approval": False,
            "review_steps": [
                {"id": "native_grid", "status": "manual", "image": files.get("grid", "review.png"),
                 "inspect": "Verify cell size and phase before repairing colors or extracting sprites.",
                 "revise": "Crop to one intact motif or use --native-size only when supported by the source.",
                 "verify": "Compare thin details and the silhouette at 1X; do not call palette cleanup a grid recovery."},
                {"id": "palette", "status": "manual", "image": "review.png",
                 "inspect": ("After confirming the grid, compare foreground colors and check for accidental color loss."
                             if native_grid else "Use colors as a study only; a native grid was not reconstructed.")},
            ],
        }
        if comparison is not None:
            report["palette_comparison"] = comparison
        if repairs is not None:
            report["pixel_repair"] = repairs
        if extraction is not None:
            report["sprite_extraction"] = extraction
        _write_json(bundle / "report.json", report)
        if destination.exists() or destination.is_symlink():
            raise ValueError("workflow reference output directory already exists")
        bundle.rename(destination)
    if args.json:
        print(json.dumps({**report, "directory": str(destination)}))
    else:
        print(f"Reference review: {destination / 'review.png'}")
        print(next_step)
    return 0


def register(sub):
    command = sub.add_parser("reference", help="Prepare a still reference, clean its palette and build a visual review bundle.")
    command.add_argument("image", help="Local PNG, JPEG, or WebP reference.")
    command.add_argument("-o", "--output", required=True, help="New directory for the review bundle.")
    command.add_argument("--crop", nargs=4, type=int, metavar=("X", "Y", "W", "H"),
                         help="Inspect only one region, in original image coordinates.")
    geometry = command.add_mutually_exclusive_group()
    geometry.add_argument("--keep-grid", action="store_true", help="Keep source pixel dimensions and clean only colors.")
    geometry.add_argument("--native-size", nargs=2, type=int, metavar=("W", "H"), help="Use a known native grid.")
    palette = command.add_mutually_exclusive_group()
    palette.add_argument("--output-colors", type=int, metavar="N", help="Maximum final colors, without dithering (default: 16).")
    palette.add_argument("--palette-file", help="Use a known JSON palette instead of deriving colors.")
    command.add_argument("--reserve-background", action="store_true",
                         help="Use one palette color for a flat opaque backdrop if all four borders agree; save its mask.")
    command.add_argument("--compare-background", action="store_true",
                         help="Compare both palettes on the same grid and color limit; requires --reserve-background.")
    command.add_argument("--repair-pixels", action="store_true",
                         help="Propose isolated interior color fixes on an estimated or specified native grid.")
    command.add_argument("--extract-sprite", action="store_true",
                         help="Propose a transparent PNG on a native grid using a reserved background mask.")
    command.add_argument("--require-reconstructed-grid", action="store_true",
                         help="Reject source-scale cleanup if a smaller grid could not be reconstructed.")
    command.add_argument("--json", action="store_true", help="Print the report as JSON.")
    command.set_defaults(func=run)
