"""Reference normalization bundles for visual review, not source recovery."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw

from pixelai.normalize_cli import prepare_reference
from pixelai.reference_palette import read_palette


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


def _review(source, result, palette, status, metrics, destination):
    previews = (_fit(source, False), _fit(result, True))
    row_h = 36 + max(image.height for image, _ in previews)
    create_native = previews[1][1].endswith("x") and previews[1][1] != "1x"
    native_height = result.height + 27 if create_native else 0
    swatch_cols = 16
    swatch_rows = (len(palette) + swatch_cols - 1) // swatch_cols
    width = _PANEL[0] * 2 + 3 * _PAD
    height = row_h + native_height + _PAD * 3 + 20 + swatch_rows * 15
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
    y = row_h + native_height + _PAD * 2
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
    swatches = read_palette(args.palette_file) if args.palette_file else None
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".pixelai-reference-", dir=destination.parent) as temp:
        temp = Path(temp)
        bundle = temp / "bundle"
        bundle.mkdir()
        cropped = temp / "working.png"
        cleaned_path, palette, overlay, review = (bundle / name for name in ("cleaned.png", "palette.json", "grid.png", "review.png"))
        background_mask = bundle / "background.png"
        info = prepare_reference(
            source, cleaned_path, overlay, palette, cropped,
            crop=args.crop, native_size=args.native_size, keep_grid=args.keep_grid,
            output_colors=None if swatches else limit, swatches=swatches,
            background_mask_path=background_mask if args.reserve_background else None,
        )
        status, next_step = _guide(info, args.keep_grid)
        colors = json.loads(palette.read_text(encoding="utf-8"))
        colors["source"] = source.name
        _write_json(palette, colors)
        with Image.open(cropped) as original, Image.open(cleaned_path) as cleaned:
            boxes = _review(original.convert("RGBA"), cleaned.convert("RGBA"), colors["colors"],
                            status, info["palette_cleanup"], review)
        files = {"review": "review.png", "cleaned": "cleaned.png", "palette": "palette.json", "report": "report.json"}
        if background_mask.exists():
            files["background"] = "background.png"
            next_step += " Check background.png: white marks the pixels assigned to the background swatch."
        elif args.reserve_background:
            next_step += " No separate background was reserved; review the regular palette or crop one motif with a flat margin on all sides."
        if info["overlay_marked"]:
            files["grid"] = "grid.png"
        else:
            overlay.unlink()
        del info["input"], info["output"], info["overlay"], info["palette"], info["detect_s"], info["recon_s"]
        report = {
            "schema_version": 1, "status": status, "source": source.name,
            "next_step": next_step, "files": files, "review_panels": boxes,
            "normalize": info, "artistic_approval": False,
        }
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
    command.add_argument("--json", action="store_true", help="Print the report as JSON.")
    command.set_defaults(func=run)
