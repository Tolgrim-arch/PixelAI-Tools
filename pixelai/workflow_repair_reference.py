"""Strict geometry-first entry point for repairing enlarged references."""

from argparse import Namespace
from pathlib import Path

from PIL import Image

from pixelai import workflow_animation_split, workflow_reference


def run(args):
    if not Path(args.image).is_file():
        raise ValueError("repair-reference needs a local image file")
    with Image.open(args.image) as source:
        animated = getattr(source, "is_animated", False)
        fmt = source.format
    if animated:
        if fmt != "GIF":
            raise ValueError("repair-reference supports animated GIF sources only")
        if args.frame is None or args.regions is None:
            raise ValueError("for an animated GIF, choose --frame and --regions with a verified native_size per crop")
        if args.crop or args.native_size:
            raise ValueError("put crop and native_size for a GIF in --regions")
        return workflow_animation_split.run(Namespace(
            image=args.image, output=args.output, json=args.json, regions=args.regions,
            still=args.frame, still_colors=args.output_colors, clean_matte_fringe=True,
            require_reconstructed_grid=True, compare_matte=args.compare_matte, review_grid=args.review_grid,
        ))
    if args.compare_matte:
        raise ValueError("--compare-matte requires an animated GIF with --frame and --regions")
    if args.review_grid:
        raise ValueError("--review-grid is for animated GIFs; still repairs already produce grid.png")
    if args.frame is not None or args.regions is not None:
        raise ValueError("--frame and --regions are for animated GIFs; use --crop for a still")
    return workflow_reference.run(Namespace(
        image=args.image, output=args.output, json=args.json, crop=args.crop,
        native_size=args.native_size, keep_grid=False, output_colors=args.output_colors,
        palette_file=None, reserve_background=True, compare_background=False, extract_sprite=True,
        repair_pixels=False, require_reconstructed_grid=True,
    ))


def register(sub):
    command = sub.add_parser("repair-reference",
                             help="Reconstruct enlarged pixel art before cleaning color; never export at source scale.")
    command.add_argument("image", help="Still image or animated GIF reference.")
    command.add_argument("-o", "--output", required=True, help="New directory for the reconstructed files.")
    command.add_argument("--crop", type=int, nargs=4, metavar=("X", "Y", "W", "H"), help="Crop one motif from a still.")
    command.add_argument("--native-size", type=int, nargs=2, metavar=("W", "H"),
                         help="Verified grid for a still. If omitted, require a credible automatic estimate.")
    command.add_argument("--frame", type=int, metavar="N", help="Zero-based representative frame from an animated GIF.")
    command.add_argument("--regions", help="GIF crop definitions with a verified native_size for each motif.")
    command.add_argument("--output-colors", type=int, metavar="N", default=48,
                         help="Maximum visible palette colors after reconstruction (2-64, default: 48).")
    command.add_argument("--compare-matte", action="store_true",
                         help="For GIF references, show where an exact-color matte variant changes the repaired PNG.")
    command.add_argument("--review-grid", action="store_true",
                         help="For GIF references, save the sampled grid and a source/PNG review for each crop.")
    command.add_argument("--json", action="store_true", help="Print the report as JSON.")
    command.set_defaults(func=run)
