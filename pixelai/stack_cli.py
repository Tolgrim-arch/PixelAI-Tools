"""CLI subcommand `pixelai stack` for volumetric sprite stacking (fake-3D)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Optional

from PIL import Image

from pixelai import stack_perfect
from pixelai.stack_core import (
    carve_views_to_voxels,
    detect_thin_runs,
    extract_four_views,
    generate_ortho_sheet,
    validate_slice_strip,
)
from pixelai.stack_render import (
    OUTLINE_MODES,
    bake_directions_sheet,
    generate_interactive_viewer_html,
    render_check_sheet,
    render_turntable_gif,
)
from pixelai.stack_rig import (
    bake_rig_directions_sheet,
    build_articulated_preset,
    export_articulated_rig,
    generate_rig_viewer_html_from_manifest,
    render_rig_turntable_gif,
)


def _ensure_parent(path: str) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)


def _cmd_stack_ortho(args: argparse.Namespace) -> int:
    sheet = generate_ortho_sheet(
        preset=args.preset,
        width=args.width,
        depth=args.depth,
        height=args.height,
        scale=args.scale,
    )
    _ensure_parent(args.output)
    sheet.save(args.output)
    if args.json:
        print(
            json.dumps(
                {
                    "ok": True,
                    "preset": args.preset,
                    "width": sheet.width,
                    "height": sheet.height,
                    "output": args.output,
                },
                indent=2,
            )
        )
    else:
        print(f"Generated 4-view ortho sheet ({args.preset}, {sheet.width}x{sheet.height}) -> {args.output}")
    return 0


def _cmd_stack_carve(args: argparse.Namespace) -> int:
    perfect = stack_perfect.start(args)
    img = Image.open(args.input)
    views = extract_four_views(
        img,
        bg_tol=args.bg_tol,
        dark_thresh=args.dark_thresh,
        order=args.order,
    )
    vol = carve_views_to_voxels(
        views,
        slices=args.slices,
        round_slices=args.round,
        bevel=args.bevel,
        side_nose=args.side_nose,
        top_nose=args.top_nose,
        shade=args.shade,
        colors=args.colors,
    )
    strip = vol.to_slice_strip()
    _ensure_parent(args.output)
    strip.save(args.output)

    normal_strip: Optional[Image.Image] = None
    if args.normals:
        normal_strip = vol.compute_normal_strip()
        _ensure_parent(args.normals)
        normal_strip.save(args.normals)

    emissive_strip: Optional[Image.Image] = None
    if args.emissive:
        emissive_strip = vol.compute_emissive_strip()
        _ensure_parent(args.emissive)
        emissive_strip.save(args.emissive)

    if args.materials:
        mat_strip = vol.compute_material_strip()
        _ensure_parent(args.materials)
        mat_strip.save(args.materials)

    thin_runs = detect_thin_runs(vol)
    thin_warnings = [
        f"slices {z0}..{z1} contain 1px-thin geometry that may blink during rotation; widen to >=2px"
        for z0, z1 in thin_runs
    ]
    if thin_warnings and not args.json:
        for w in thin_warnings:
            print(f"Warning: {w}", file=sys.stderr)

    style = "lineless" if args.lineless else "ext_outline"

    if args.preview:
        check = render_check_sheet(views, strip, slice_count=vol.height, style=style, outline=args.outline, perfect=perfect)
        _ensure_parent(args.preview)
        check.save(args.preview)

    if args.html:
        html = generate_interactive_viewer_html(
            strip,
            slice_count=vol.height,
            normal_strip=normal_strip,
            emissive_strip=emissive_strip,
            title=args.title,
        )
        _ensure_parent(args.html)
        with open(args.html, "w", encoding="utf-8") as fh:
            fh.write(html)

    bake_meta = None
    if args.bake:
        baked, bake_meta = bake_directions_sheet(
            strip,
            slice_count=vol.height,
            directions=args.directions,
            squash=args.squash,
            spacing=args.spacing,
            scale=args.scale,
            style=style,
            outline=args.outline,
            perfect=perfect,
            normal_strip=normal_strip,
            emissive_strip=emissive_strip,
        )
        _ensure_parent(args.bake)
        baked.save(args.bake)

    if args.gif:
        _ensure_parent(args.gif)
        render_turntable_gif(
            strip,
            slice_count=vol.height,
            out_path=args.gif,
            frames=args.gif_frames,
            fps=args.gif_fps,
            squash=args.squash,
            spacing=args.spacing,
            scale=max(2, args.scale),
            style=style,
            outline=args.outline,
            perfect=perfect,
            normal_strip=normal_strip,
            emissive_strip=emissive_strip,
        )

    result = {
        "ok": True,
        "output": args.output,
        "slice_width": vol.width,
        "slice_depth": vol.depth,
        "slices": vol.height,
        "solid_voxels": vol.solid_count(),
        "normals": args.normals,
        "emissive": args.emissive,
        "materials": args.materials,
        "thin_run_warnings": thin_warnings,
        "preview": args.preview,
        "html": args.html,
        "bake": args.bake,
        "bake_meta": bake_meta,
        "gif": args.gif,
    }
    if perfect:
        perfect.finish(result, args)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(
            f"Carved {vol.width}x{vol.depth}x{vol.height} ({vol.solid_count()} voxels) -> {args.output}"
        )
    return 0


def _cmd_stack_bake(args: argparse.Namespace) -> int:
    perfect = stack_perfect.start(args)
    strip = Image.open(args.input).convert("RGBA")
    normal_strip = Image.open(args.normals).convert("RGBA") if args.normals else None
    emissive_strip = Image.open(args.emissive).convert("RGBA") if args.emissive else None
    material_strip = Image.open(args.materials).convert("RGBA") if args.materials else None
    style = "lineless" if args.lineless else "ext_outline"
    light_dir = (0.55, -0.45, 0.75) if normal_strip is not None else None

    sheet, meta = bake_directions_sheet(
        strip,
        slice_count=args.slices,
        directions=args.directions,
        cols=args.cols,
        squash=args.squash,
        spacing=args.spacing,
        scale=args.scale,
        style=style,
        outline=args.outline,
        perfect=perfect,
        normal_strip=normal_strip,
        emissive_strip=emissive_strip,
        material_strip=material_strip,
        light_dir=light_dir,
    )
    _ensure_parent(args.output)
    sheet.save(args.output)

    if args.gif:
        _ensure_parent(args.gif)
        render_turntable_gif(
            strip,
            slice_count=args.slices,
            out_path=args.gif,
            frames=args.gif_frames,
            fps=args.gif_fps,
            squash=args.squash,
            spacing=args.spacing,
            scale=max(2, args.scale),
            style=style,
            outline=args.outline,
            perfect=perfect,
            normal_strip=normal_strip,
            emissive_strip=emissive_strip,
            material_strip=material_strip,
            light_dir=light_dir,
        )

    if args.html:
        html = generate_interactive_viewer_html(
            strip,
            slice_count=args.slices,
            normal_strip=normal_strip,
            emissive_strip=emissive_strip,
            material_strip=material_strip,
            title=args.title,
        )
        _ensure_parent(args.html)
        with open(args.html, "w", encoding="utf-8") as fh:
            fh.write(html)

    if perfect:
        perfect.finish(meta, args)
    if args.meta:
        _ensure_parent(args.meta)
        with open(args.meta, "w", encoding="utf-8") as fh:
            json.dump(meta, fh, indent=2)

    if args.json:
        print(json.dumps({"ok": True, "output": args.output, "meta": meta}, indent=2))
    else:
        print(
            f"Baked {meta['directions']}-direction sheet ({sheet.width}x{sheet.height}, "
            f"frame {meta['frame_width']}x{meta['frame_height']}) -> {args.output}"
        )
    return 0


def _cmd_stack_view(args: argparse.Namespace) -> int:
    strip = Image.open(args.input).convert("RGBA")
    normal_strip = Image.open(args.normals).convert("RGBA") if args.normals else None
    emissive_strip = Image.open(args.emissive).convert("RGBA") if args.emissive else None
    material_strip = Image.open(args.materials).convert("RGBA") if args.materials else None
    html = generate_interactive_viewer_html(
        strip,
        slice_count=args.slices,
        normal_strip=normal_strip,
        emissive_strip=emissive_strip,
        material_strip=material_strip,
        title=args.title,
    )
    _ensure_parent(args.output)
    with open(args.output, "w", encoding="utf-8") as fh:
        fh.write(html)
    if args.json:
        print(json.dumps({"ok": True, "output": args.output, "slices": args.slices}, indent=2))
    else:
        print(f"Generated interactive sprite-stack viewer -> {args.output}")
    return 0


def _outline_options(parser: argparse.ArgumentParser, *, rig: bool = False) -> None:
    stack_perfect.options(parser)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--outline", choices=OUTLINE_MODES, default=None if rig else "classic",
        help="1px PNG/GIF border. Neutral, warm and cool shade local colors. "
             "Classic uses fixed ink. Raw strips and HTML are unchanged.",
    )
    group.add_argument("--lineless", action="store_true", help="Omit the PNG/GIF border.")


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register the `pixelai stack` subcommand group."""
    p_stack = subparsers.add_parser(
        "stack",
        help="Volumetric sprite stacking (fake-3D): 4-view ortho carving, slice strips, 16-dir baking, and HTML viewers.",
        description=(
            "Volumetric sprite-stacking toolkit for rotating/isometric fake-3D pixel art assets. "
            "Generate or carve 4-view orthographic sheets (TOP, SIDE, FRONT, BACK) into voxel slice strips "
            "with normal/emissive maps, bake multi-directional spritesheets (e.g. 16 angles), turntable GIFs, "
            "and standalone interactive HTML5 viewers."
        ),
    )
    stack_sub = p_stack.add_subparsers(dest="stack_action", required=True)
    from pixelai import stack_map

    stack_map.register(stack_sub, p_stack)

    # pixelai stack ortho
    p_ortho = stack_sub.add_parser(
        "ortho",
        help="Generate a clean 4-view orthographic sheet (TOP, SIDE, FRONT, BACK) from a built-in preset.",
    )
    p_ortho.add_argument("preset", choices=["crate", "barrel", "car", "house", "tree", "pillar", "sailboat"])
    p_ortho.add_argument("-o", "--output", required=True, help="Output 4-view PNG path.")
    p_ortho.add_argument("--width", type=int, default=16, help="Native X width in voxels (default: 16).")
    p_ortho.add_argument("--depth", type=int, default=16, help="Native Y depth in voxels (default: 16).")
    p_ortho.add_argument("--height", type=int, default=16, help="Native Z height in voxels (default: 16).")
    p_ortho.add_argument("--scale", type=int, default=4, help="Nearest-neighbor upscale factor (default: 4).")
    p_ortho.add_argument("--json", action="store_true", help="Print JSON summary.")
    p_ortho.set_defaults(func=_cmd_stack_ortho)

    # pixelai stack carve
    p_carve = stack_sub.add_parser(
        "carve",
        help="Carve a 4-view orthographic sheet into a horizontal voxel slice-strip PNG (+ optional normals, emissive, preview, bake, GIF, HTML viewer).",
    )
    p_carve.add_argument("input", help="Input 4-view orthographic sheet PNG (1x4 row or 2x2 grid).")
    p_carve.add_argument("-o", "--output", required=True, help="Output horizontal slice-strip PNG path.")
    p_carve.add_argument("--slices", type=int, default=None, help="Target slice count (default: auto; 0 keeps raw height).")
    p_carve.add_argument("--order", choices=["auto", "reading"], default="auto", help="View assignment order (default: auto).")
    p_carve.add_argument("--round", action="store_true", help="Clip each slice to the ellipse described by SIDE/FRONT spans.")
    p_carve.add_argument("--bevel", type=int, default=0, help="Chamfer 3-axis outer box corners N passes (default: 0).")
    p_carve.add_argument("--side-nose", choices=["left", "right"], default="left", help="Direction SIDE view faces (default: left).")
    p_carve.add_argument("--top-nose", choices=["auto", "down", "up"], default="down", help="Direction TOP view faces (default: down; auto matches SIDE).")
    p_carve.add_argument("--shade", type=float, default=0.2, help="Height shading strength 0..0.5 (default: 0.2).")
    p_carve.add_argument("--colors", type=int, default=24, help="Shared palette size; 0 keeps all colors (default: 24).")
    p_carve.add_argument("--bg-tol", type=int, default=28, help="Background flood-fill tolerance (default: 28).")
    p_carve.add_argument("--dark-thresh", type=int, default=70, help="1px dark outline strip threshold; 0 disables (default: 70).")
    p_carve.add_argument("--normals", default=None, help="Optional output path for smoothed 3D normal-map slice strip PNG.")
    p_carve.add_argument("--emissive", default=None, help="Optional output path for auto-detected emissive mask slice strip PNG.")
    p_carve.add_argument("--materials", default=None, help="Optional output path for PBR material slice strip PNG (id/roughness/metallic).")
    p_carve.add_argument("--preview", default=None, help="Optional output path for QA check sheet PNG.")
    p_carve.add_argument("--html", default=None, help="Optional output path for standalone interactive HTML viewer.")
    p_carve.add_argument("--bake", default=None, help="Optional output path to also bake a multi-directional spritesheet PNG.")
    p_carve.add_argument("--directions", type=int, default=16, help="Direction count when --bake is set (default: 16).")
    p_carve.add_argument("--gif", default=None, help="Optional output path for 360-degree turntable GIF.")
    p_carve.add_argument("--gif-frames", type=int, default=24, help="Frame count for --gif (default: 24).")
    p_carve.add_argument("--gif-fps", type=int, default=12, help="FPS for --gif (default: 12).")
    p_carve.add_argument("--squash", type=float, default=0.5, help="Camera pitch squash factor (default: 0.5).")
    p_carve.add_argument("--spacing", type=float, default=1.0, help="Vertical slice lift spacing (default: 1.0).")
    p_carve.add_argument("--scale", type=int, default=1, help="Pixel scale factor for baked/preview outputs (default: 1).")
    _outline_options(p_carve)
    p_carve.add_argument("--title", default="PixelAI Sprite Stack Viewer", help="Title for --html viewer.")
    p_carve.add_argument("--json", action="store_true", help="Print JSON summary.")
    p_carve.set_defaults(func=_cmd_stack_carve)

    # pixelai stack bake
    p_bake = stack_sub.add_parser(
        "bake",
        help="Bake a slice-strip PNG into a multi-directional game-ready spritesheet (e.g. 16 angles).",
    )
    p_bake.add_argument("input", help="Input horizontal slice-strip PNG.")
    p_bake.add_argument("--slices", type=int, required=True, help="Number of horizontal slices in the strip.")
    p_bake.add_argument("-o", "--output", required=True, help="Output spritesheet PNG path.")
    p_bake.add_argument("--directions", type=int, default=16, help="Number of rotation angles (default: 16).")
    p_bake.add_argument("--cols", type=int, default=None, help="Grid columns (default: auto square grid).")
    p_bake.add_argument("--squash", type=float, default=0.5, help="Camera pitch squash factor (default: 0.5).")
    p_bake.add_argument("--spacing", type=float, default=1.0, help="Vertical slice lift spacing (default: 1.0).")
    p_bake.add_argument("--scale", type=int, default=1, help="Nearest-neighbor upscale factor (default: 1).")
    p_bake.add_argument("--normals", default=None, help="Optional normal-map slice strip PNG for directional lighting.")
    p_bake.add_argument("--emissive", default=None, help="Optional emissive mask slice strip PNG.")
    p_bake.add_argument("--materials", default=None, help="Optional PBR material slice strip PNG (id/roughness/metallic).")
    _outline_options(p_bake)
    p_bake.add_argument("--meta", default=None, help="Optional JSON metadata output path.")
    p_bake.add_argument("--gif", default=None, help="Optional 360-degree turntable GIF output path.")
    p_bake.add_argument("--gif-frames", type=int, default=24, help="Frame count for --gif (default: 24).")
    p_bake.add_argument("--gif-fps", type=int, default=12, help="FPS for --gif (default: 12).")
    p_bake.add_argument("--html", default=None, help="Optional interactive HTML viewer output path.")
    p_bake.add_argument("--title", default="PixelAI Sprite Stack Viewer", help="Title for --html viewer.")
    p_bake.add_argument("--json", action="store_true", help="Print JSON summary.")
    p_bake.set_defaults(func=_cmd_stack_bake)

    # pixelai stack view
    p_view = stack_sub.add_parser(
        "view",
        help="Generate a standalone self-contained HTML5 interactive sprite-stack viewer.",
    )
    p_view.add_argument("input", help="Input horizontal slice-strip PNG.")
    p_view.add_argument("--slices", type=int, required=True, help="Number of horizontal slices in the strip.")
    p_view.add_argument("-o", "--output", required=True, help="Output HTML file path.")
    p_view.add_argument("--normals", default=None, help="Optional normal-map slice strip PNG.")
    p_view.add_argument("--emissive", default=None, help="Optional emissive mask slice strip PNG.")
    p_view.add_argument("--materials", default=None, help="Optional PBR material slice strip PNG.")
    p_view.add_argument("--title", default="PixelAI Sprite Stack Viewer", help="Viewer page title.")
    p_view.add_argument("--json", action="store_true", help="Print JSON summary.")
    p_view.set_defaults(func=_cmd_stack_view)

    from pixelai.stack_motion import animate

    motion = stack_sub.add_parser("animate", help="Create a rigged humanoid or replay an editable rig.json clip into PNG + GIF + JSON.")
    source = motion.add_mutually_exclusive_group(required=True)
    source.add_argument("--preset", choices=["compact", "mannequin", "humanoid"])
    source.add_argument("--from-manifest", metavar="RIG.JSON")
    motion.add_argument("-o", "--out-dir", required=True)
    stack_perfect.options(motion)
    motion.add_argument("--outline", choices=OUTLINE_MODES, help="Override rig outline for this export. Neutral, warm and cool follow local colors.")
    from pixelai.stack_face import EXPRESSIONS
    motion.add_argument("--face", choices=["classic","anime"], help="Face style for the compact mannequin.")
    motion.add_argument("--iris", help="Anime iris color as six hex digits (default 238aff).")
    motion.add_argument("--expression", choices=EXPRESSIONS, help="Anime expression.")
    motion.add_argument("--blink", action=argparse.BooleanOptionalAction, default=None, help="Blink once per clip cycle.")
    motion.add_argument("--clip", default="walk", help="Named cycle in rig.json (built-in: walk, idle, plus run, jump, ascent and descent for mannequins)")
    motion.add_argument("--frames", type=int, help="Frames per cycle (rig timing or 8)")
    motion.add_argument("--fps", type=int, help="Playback rate (rig timing or 10)")
    motion.add_argument("--angle", type=float, default=35, help="First view in degrees")
    motion.add_argument("--directions", type=int, default=1, help="One sheet row per view, GIF previews first row")
    motion.add_argument("--slot", type=int, help="Fit all poses and views in a shared square cell (minimum 16 px), then outline at 1x.")
    motion.add_argument("--compact-detail", action="store_true", help="Use hand-pixelled detail for stock compact idle at angle 0 in 16, 32 or 64 px slots.")
    motion.add_argument("--scale", type=int, default=5, help="GIF zoom only")
    motion.add_argument("--json", action="store_true")
    motion.set_defaults(func=animate)

    # pixelai stack rig
    p_rig = stack_sub.add_parser(
        "rig",
        help="Build, view, or bake a multi-part articulated sprite-stack rig (slice strips + rig.json + HTML viewer).",
    )
    p_rig.add_argument("preset", nargs="?", choices=["tank", "chest", "rotorcraft"], help="Built-in articulated rig preset.")
    p_rig.add_argument("--from-manifest", default=None, help="Existing rig.json manifest path to view or bake.")
    p_rig.add_argument("-o", "--out-dir", default=None, help="Output directory for part strips and rig.json (required with preset).")
    p_rig.add_argument("--html", default=None, help="Optional standalone interactive HTML5 rig viewer output path.")
    p_rig.add_argument("--bake", default=None, help="Optional output path to bake a depth-buffered multi-directional rig spritesheet PNG.")
    p_rig.add_argument("--directions", type=int, default=16, help="Direction count when --bake is set (default: 16).")
    p_rig.add_argument("--gif", default=None, help="Optional output path for a 360-degree depth-buffered rig turntable GIF.")
    p_rig.add_argument("--gif-frames", type=int, default=24, help="Frame count for --gif (default: 24).")
    p_rig.add_argument("--gif-fps", type=int, default=12, help="FPS for --gif (default: 12).")
    p_rig.add_argument("--animate-hinges", action="store_true", help="Smoothly oscillate hinged parts across --gif frames.")
    p_rig.add_argument("--squash", type=float, default=0.5, help="Camera pitch squash factor for --bake/--gif (default: 0.5).")
    p_rig.add_argument("--spacing", type=float, default=1.0, help="Vertical slice lift spacing for --bake/--gif (default: 1.0).")
    p_rig.add_argument("--scale", type=int, default=1, help="Nearest-neighbor upscale factor for --bake/--gif (default: 1).")
    _outline_options(p_rig, rig=True)
    p_rig.add_argument("--title", default=None, help="Optional HTML viewer title.")
    p_rig.add_argument("--json", action="store_true", help="Print JSON summary.")
    p_rig.set_defaults(func=_cmd_stack_rig)

    # pixelai stack qa
    p_qa = stack_sub.add_parser(
        "qa",
        help="Audit a horizontal slice-strip PNG for width divisibility, off-axis centroid drift, empty slices, and 1px blinking runs.",
    )
    p_qa.add_argument("input", help="Input horizontal slice-strip PNG.")
    p_qa.add_argument("--slices", type=int, required=True, help="Expected number of horizontal slices in the strip.")
    p_qa.add_argument(
        "--max-centroid-offset",
        type=float,
        default=1.5,
        help="Maximum allowed XY centroid offset in pixels before warning (default: 1.5).",
    )
    p_qa.add_argument("--strict", action="store_true", help="Exit with code 1 if any warnings are found.")
    p_qa.add_argument("--json", action="store_true", help="Print JSON report.")
    p_qa.set_defaults(func=_cmd_stack_qa)


def _cmd_stack_qa(args: argparse.Namespace) -> int:
    strip = Image.open(args.input).convert("RGBA")
    report = validate_slice_strip(
        strip,
        slice_count=args.slices,
        max_centroid_offset=args.max_centroid_offset,
    )
    report["input"] = args.input
    passed = bool(report.get("ok")) and (not args.strict or not report.get("warnings"))
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        status = "PASS" if passed else "FAIL"
        sw = report.get("slice_width", "?")
        sd = report.get("slice_depth", "?")
        sh = report.get("slices", args.slices)
        print(f"Stack QA [{status}]: {args.input} ({sw}x{sd}x{sh}, {report.get('solid_voxels', 0)} voxels)")
        for issue in report.get("issues", []):
            print(f"  ERROR: {issue}", file=sys.stderr)
        for warning in report.get("warnings", []):
            print(f"  WARN: {warning}", file=sys.stderr)
    return 0 if passed else 1



def _cmd_stack_rig(args: argparse.Namespace) -> int:
    perfect = stack_perfect.start(args)
    if args.from_manifest:
        rig_json_path = args.from_manifest
        result: dict = {"ok": True, "rig_json": rig_json_path, "html": args.html}
        if args.html:
            html = generate_rig_viewer_html_from_manifest(rig_json_path, title=args.title)
            _ensure_parent(args.html)
            with open(args.html, "w", encoding="utf-8") as fh:
                fh.write(html)
    else:
        if not args.preset or not args.out_dir:
            raise SystemExit("pixelai stack rig requires either a preset + -o OUT_DIR or --from-manifest PATH.")
        parts = build_articulated_preset(args.preset)
        result = export_articulated_rig(
            name=args.preset,
            parts=parts,
            out_dir=args.out_dir,
            motion={"outline": args.outline} if args.outline else None,
            html_path=args.html,
            title=args.title,
        )
        rig_json_path = str(result["rig_json"])

    style = "lineless" if args.lineless else "ext_outline"
    if args.bake:
        sheet, bake_meta = bake_rig_directions_sheet(
            rig_json_path,
            directions=args.directions,
            squash=args.squash,
            spacing=args.spacing,
            scale=args.scale,
            style=style,
            outline=args.outline,
            perfect=perfect,
        )
        _ensure_parent(args.bake)
        sheet.save(args.bake)
        result["bake"] = args.bake
        result["bake_meta"] = bake_meta

    if args.gif:
        gif_info = render_rig_turntable_gif(
            rig_json_path,
            out_path=args.gif,
            frames=args.gif_frames,
            fps=args.gif_fps,
            squash=args.squash,
            spacing=args.spacing,
            scale=max(1, args.scale),
            style=style,
            outline=args.outline,
            perfect=perfect,
            animate_hinges=args.animate_hinges,
        )
        result["gif"] = args.gif
        result["gif_meta"] = gif_info

    if perfect:
        perfect.finish(result, args)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        if args.from_manifest:
            print(f"Processed articulated rig manifest -> {rig_json_path}")
        else:
            print(
                f"Exported articulated rig ({args.preset}, {len(result['parts'])} parts) -> {rig_json_path}"
            )
    return 0

