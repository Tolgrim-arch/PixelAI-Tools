"""CLI subcommand `pixelai sdf` for deterministic 3D SDF multi-direction pixel art."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from pixelai.exporter import export_gif, export_png, export_spritesheet
from pixelai.inspect_tool import render_contact_sheet
from pixelai.sdf3d import (
    render_sdf_animation,
    render_sdf_directions,
    render_sdf_multidir_animation,
)


def _cmd_sdf(args: argparse.Namespace) -> int:
    spec_path = Path(args.spec)
    spec: dict[str, Any] = json.loads(spec_path.read_text(encoding="utf-8"))
    if args.lineless:
        spec["style"] = "lineless"

    artifacts: dict[str, str] = {}
    if args.frames and args.frames > 1 and args.all_dirs:
        rows_by_dir, dir_names = render_sdf_multidir_animation(
            spec,
            directions=args.directions,
            frames=args.frames,
            pitch_deg=args.pitch,
        )
        flat_frames = [f for row in rows_by_dir for f in row]
        if args.output:
            out = export_spritesheet(flat_frames, args.output, columns=args.frames)
            artifacts["image"] = str(out.resolve())
        if args.contact_sheet:
            cs = render_contact_sheet(
                flat_frames,
                names=[f"{d}_{i}" for d in dir_names for i in range(args.frames)],
                scale=args.contact_scale,
                cols=args.frames,
            )
            cs_out = export_png(cs, args.contact_sheet)
            artifacts["contact_sheet"] = str(cs_out.resolve())
        if args.gif:
            # Build an animated showcase GIF where all directions animate simultaneously
            grid_cols = args.columns or min(4, len(dir_names))
            gif_frames = [
                render_contact_sheet(
                    [rows_by_dir[d][fi] for d in range(len(dir_names))],
                    names=dir_names,
                    scale=args.contact_scale,
                    cols=grid_cols,
                )
                for fi in range(args.frames)
            ]
            gif_out = export_gif(gif_frames, args.gif, fps=args.fps)
            artifacts["gif"] = str(gif_out.resolve())

        result = {
            "ok": True,
            "directions": len(dir_names),
            "frames_per_direction": args.frames,
            "total_frames": len(flat_frames),
            "names": dir_names,
            "width": flat_frames[0].width,
            "height": flat_frames[0].height,
            "artifacts": artifacts,
        }
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(
                f"Rendered {len(dir_names)}x{args.frames} animated SDF spritesheet "
                f"({flat_frames[0].width}x{flat_frames[0].height}) -> {artifacts}"
            )
        return 0

    if args.frames and args.frames > 1:
        frames, names = render_sdf_animation(
            spec,
            frames=args.frames,
            yaw_deg=args.yaw,
            pitch_deg=args.pitch,
        )
    else:
        frames, names = render_sdf_directions(
            spec,
            directions=args.directions,
            pitch_deg=args.pitch,
        )

    if args.output:
        if len(frames) == 1:
            out = export_png(frames[0], args.output)
        else:
            cols = args.columns or min(4, len(frames))
            out = export_spritesheet(frames, args.output, columns=cols)
        artifacts["image"] = str(out.resolve())

    if args.contact_sheet:
        cs = render_contact_sheet(
            frames,
            names=names,
            scale=args.contact_scale,
            cols=args.columns or min(4, len(frames)),
        )
        cs_out = export_png(cs, args.contact_sheet)
        artifacts["contact_sheet"] = str(cs_out.resolve())

    if args.gif:
        gif_out = export_gif(frames, args.gif, fps=args.fps)
        artifacts["gif"] = str(gif_out.resolve())

    result = {
        "ok": True,
        "frames": len(frames),
        "names": names,
        "width": frames[0].width,
        "height": frames[0].height,
        "artifacts": artifacts,
    }
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(
            f"Rendered {len(frames)}-frame SDF sprite "
            f"({frames[0].width}x{frames[0].height}) -> {artifacts}"
        )
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register `pixelai sdf` subcommand."""
    p = subparsers.add_parser(
        "sdf",
        help="Render consistent 4/8/16-direction top-down pixel art or looping animations from a 3D SDF JSON model.",
    )
    p.add_argument("spec", help="Path to 3D SDF model JSON spec.")
    p.add_argument("-o", "--output", default=None, help="Output spritesheet PNG path.")
    p.add_argument(
        "--directions",
        type=int,
        default=8,
        help="Number of turnaround directions (4, 8, or 16; default: 8).",
    )
    p.add_argument(
        "--frames",
        type=int,
        default=1,
        help="If >1, render an N-frame looping procedural animation (at --yaw, or all directions with --all-dirs).",
    )
    p.add_argument(
        "--all-dirs",
        action="store_true",
        help="When --frames > 1, animate ALL --directions (e.g. 8x6 or 16x6 spritesheet + multi-dir animated GIF).",
    )
    p.add_argument(
        "--yaw",
        type=float,
        default=45.0,
        help="Camera yaw angle in degrees when using --frames without --all-dirs (default: 45 = down_right).",
    )
    p.add_argument(
        "--pitch",
        type=float,
        default=None,
        help="Camera top-down pitch angle in degrees (overrides spec pitch, default: 35).",
    )
    p.add_argument("--columns", type=int, default=None, help="Columns in spritesheet/contact sheet.")
    p.add_argument("--contact-sheet", default=None, help="Optional labeled contact-sheet PNG path.")
    p.add_argument("--contact-scale", type=int, default=4, help="Upscale factor for contact sheet / multi-dir GIF (default: 4).")
    p.add_argument("--gif", default=None, help="Optional GIF output path.")
    p.add_argument("--fps", type=int, default=8, help="FPS for --gif output (default: 8).")
    p.add_argument("--lineless", action="store_true", help="Disable 1px external silhouette outline.")
    p.add_argument("--json", action="store_true", help="Print JSON summary.")
    p.set_defaults(func=_cmd_sdf)
