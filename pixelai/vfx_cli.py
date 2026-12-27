"""Direct CLI subcommands for generating procedural VFX and faceted gems.

Exposes ``pixelai vfx <effect>`` so agents and users can generate static PNGs
or animated GIFs for gems, hellfire, fire breath, nova smoke, beam volleys,
flames, and smoke plumes in a single command without authoring a JSON spec.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from . import compose, exporter, filters
from .canvas import Canvas
from .organic import draw_flame, draw_smoke
from .scene_ops import draw_flow
from .vfx_gem import (
    draw_beams,
    draw_fire_breath,
    draw_gem,
    draw_hellfire,
    draw_nova_smoke,
)


def _composite_with_bg(
    vfx_frames: list[Canvas],
    bg_path: str,
    bg_x: int = 0,
    bg_y: int = 0,
    behind: bool = False,
) -> list[Canvas]:
    from .filter_cli import load_image_frames

    bg_frames, _durations, _loop = load_image_frames(bg_path)
    out: list[Canvas] = []
    for idx, vfx in enumerate(vfx_frames):
        bg = bg_frames[idx % len(bg_frames)]
        comp = Canvas(vfx.width, vfx.height)
        if behind:
            comp.blit(vfx, 0, 0)
            comp.blit(bg, bg_x, bg_y)
        else:
            comp.blit(bg, bg_x, bg_y)
            comp.blit(vfx, 0, 0)
        out.append(comp)
    return out


def _export_frames(
    frames: list[Canvas],
    args: argparse.Namespace,
    effect_name: str,
) -> int:
    if not args.output and not args.sheet and not args.pack:
        raise ValueError("Specify at least one of -o/--output, --sheet, or --pack.")

    if getattr(args, "bg", None):
        frames = _composite_with_bg(
            frames,
            str(args.bg),
            bg_x=int(getattr(args, "bg_x", 0) or 0),
            bg_y=int(getattr(args, "bg_y", 0) or 0),
            behind=bool(getattr(args, "behind", False)),
        )

    scale = max(1, int(args.scale))
    scaled = [filters.scale(f, scale) if scale > 1 else f for f in frames]

    out_path = str(args.output) if args.output else None
    if out_path:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.suffix.lower() == ".gif" or len(scaled) > 1:
            exporter.export_gif(scaled, str(p), fps=max(1, args.fps))
        else:
            exporter.export_png(scaled[0], str(p))

    sheet_path = str(args.sheet) if args.sheet else None
    if sheet_path:
        sheet_items = [(f, f"f{i}") for i, f in enumerate(scaled)]
        sheet_canvas = compose.compose_sheet(sheet_items, cols=args.cols, scale=1)
        exporter.export_png(sheet_canvas, sheet_path)

    pack_path = str(args.pack) if args.pack else None
    if pack_path:
        pack_canvas, _meta = compose.pack_frames(scaled, cols=args.cols)
        exporter.export_png(pack_canvas, pack_path)

    if args.json:
        summary: dict[str, Any] = {
            "ok": True,
            "effect": effect_name,
            "frames": len(scaled),
            "width": scaled[0].width,
            "height": scaled[0].height,
        }
        if out_path:
            summary["output"] = out_path
        if sheet_path:
            summary["sheet"] = sheet_path
        if pack_path:
            summary["pack"] = pack_path
        print(json.dumps(summary, indent=2))
    else:
        dest = out_path or sheet_path or pack_path
        print(f"Saved {len(scaled)} {effect_name} frame(s) -> {dest}")
    return 0


def _render_sequence(
    width: int,
    height: int,
    frames: int,
    draw_fn,
) -> list[Canvas]:
    total = max(1, int(frames))
    out: list[Canvas] = []
    for idx in range(total):
        c = Canvas(width, height)
        draw_fn(c, idx, total)
        out.append(c)
    return out


def _cmd_gem(args: argparse.Namespace) -> int:
    w, h = args.width, args.height
    spec: dict[str, Any] = {
        "x": w // 2,
        "y": h // 2,
        "size": args.size,
        "tilt": args.tilt,
        "lean": args.lean,
        "spin": args.spin,
    }
    if args.preset:
        spec["preset"] = args.preset
    frames = _render_sequence(
        w, h, args.frames,
        lambda c, i, n: draw_gem(c, spec, {}, frame_idx=i, total_frames=n),
    )
    return _export_frames(frames, args, "gem")


def _cmd_hellfire(args: argparse.Namespace) -> int:
    w, h = args.width, args.height
    half, tall = max(2, round(args.radius)), max(4, round(args.flame_height))
    spec: dict[str, Any] = {
        "x": w // 2 - half, "w": 2 * half, "h": tall, "ground": round(h * 0.9),
        "cool": 11 / tall,  # each row loses this much heat, so the flames reach the height asked for
        "seed": args.seed,
    }
    frames = _render_sequence(
        w, h, args.frames,
        lambda c, i, n: draw_hellfire(c, {**spec, "steps": tall + 8 + 3 * i}, {}, frame_idx=i, total_frames=n),
    )
    return _export_frames(frames, args, "hellfire")


def _cmd_fire_breath(args: argparse.Namespace) -> int:
    w, h = args.width, args.height
    spec: dict[str, Any] = {
        "x": int(w * 0.15),
        "y": h // 2,
        "angle": args.angle,
        "length": args.length,
        "spread": args.spread,
        "seed": args.seed,
    }
    frames = _render_sequence(
        w, h, args.frames,
        lambda c, i, n: draw_fire_breath(c, spec, {}, frame_idx=i, total_frames=n),
    )
    return _export_frames(frames, args, "fire-breath")


def _cmd_nova_smoke(args: argparse.Namespace) -> int:
    w, h = args.width, args.height
    spec: dict[str, Any] = {
        "x": w // 2,
        "y": h // 2,
        "radius": args.radius,
        "seed": args.seed,
    }
    frames = _render_sequence(
        w, h, args.frames,
        lambda c, i, n: draw_nova_smoke(c, spec, {}, frame_idx=i, total_frames=n),
    )
    return _export_frames(frames, args, "nova-smoke")


def _cmd_beams(args: argparse.Namespace) -> int:
    w, h = args.width, args.height
    spec: dict[str, Any] = {
        "count": args.count,
        "seed": args.seed,
        "x0": int(w * 0.1),
        "x1": int(w * 0.9),
        "y0": int(h * 0.1),
        "y1": int(h * 0.9),
    }
    frames = _render_sequence(
        w, h, args.frames,
        lambda c, i, n: draw_beams(c, spec, {}, frame_idx=i, total_frames=n),
    )
    return _export_frames(frames, args, "beams")


def _cmd_flame(args: argparse.Namespace) -> int:
    w, h = args.width, args.height
    frames = _render_sequence(
        w, h, args.frames,
        lambda c, i, n: draw_flame(
            c,
            x=w / 2.0,
            ground=h * 0.85,
            t=i / max(1, n),
            height=args.flame_height,
            width=args.flame_width,
            seed=args.seed,
        ),
    )
    return _export_frames(frames, args, "flame")


def _cmd_smoke(args: argparse.Namespace) -> int:
    w, h = args.width, args.height
    frames = _render_sequence(
        w, h, args.frames,
        lambda c, i, n: draw_smoke(
            c,
            x=w / 2.0,
            ground=h * 0.85,
            t=i / max(1, n),
            height=args.smoke_height,
            width=args.smoke_width,
            seed=args.seed,
        ),
    )
    return _export_frames(frames, args, "smoke")


def _cmd_flow(args: argparse.Namespace) -> int:
    w, h = args.width, args.height
    spec: dict[str, Any] = {
        "preset": args.preset,
        "x": w // 2,
        "ground": int(h * 0.9),
        "width": args.flow_width,
        "height": args.flow_height,
        "seed": args.seed,
    }
    frames = _render_sequence(
        w, h, args.frames,
        lambda c, i, n: draw_flow(c, spec, {}, frame_idx=i, total_frames=n),
    )
    return _export_frames(frames, args, "flow")


def _add_common_args(p: argparse.ArgumentParser, default_w: int = 64, default_h: int = 64) -> None:
    p.add_argument("-o", "--output", default=None, help="Optional output .png (static) or .gif (animated) path.")
    p.add_argument("--sheet", default=None, help="Optional output PNG path for a labeled contact sheet of all frames.")
    p.add_argument("--pack", default=None, help="Optional output PNG path for a transparent game spritesheet.")
    p.add_argument("--cols", type=int, default=0, help="Column count for --sheet or --pack.")
    p.add_argument("--width", type=int, default=default_w, help=f"Canvas width in pixels (default: {default_w}).")
    p.add_argument("--height", type=int, default=default_h, help=f"Canvas height in pixels (default: {default_h}).")
    p.add_argument("--frames", type=int, default=1, help="Number of frames to render (default: 1).")
    p.add_argument("--fps", type=int, default=12, help="Animation FPS when exporting GIF (default: 12).")
    p.add_argument("--scale", type=int, default=1, help="Nearest-neighbor output scale factor (default: 1).")
    p.add_argument("--bg", default=None, help="Optional PNG sprite or animated GIF to composite the VFX with.")
    p.add_argument("--bg-x", type=int, default=0, help="Horizontal offset for --bg placement (default: 0).")
    p.add_argument("--bg-y", type=int, default=0, help="Vertical offset for --bg placement (default: 0).")
    p.add_argument("--behind", action="store_true", help="Render the VFX behind --bg instead of in front.")
    p.add_argument("--seed", type=int, default=1, help="Deterministic RNG seed (default: 1).")
    p.add_argument("--json", action="store_true", help="Print JSON summary to stdout.")


def register(sub: argparse._SubParsersAction) -> None:
    """Register the ``vfx`` subcommand tree on the main CLI parser."""
    vfx_p = sub.add_parser(
        "vfx",
        help="Older noise-based effects at 64px and spinning gems (gem, hellfire, fire-breath, nova-smoke, beams, flame, smoke, flow). "
             "For 16 and 32px use pixelai effects.",
        description="Noise and heat simulations for big canvases, as PNG, GIF or spritesheet. Game effects at 16x16 or 32x32 (explosions, fire, "
                    "magic, hits, smoke) are drawn mark by mark instead: pixelai effects, or pixelai new \"ice explosion\" -o x/.",
    )
    vfx_sub = vfx_p.add_subparsers(dest="vfx_cmd", required=True)

    p_gem = vfx_sub.add_parser("gem", help="Render a faceted refractive/reflective gem (static PNG or spinning GIF).")
    _add_common_args(p_gem, 64, 64)
    p_gem.add_argument("--size", type=int, default=44, help="Gem diameter in pixels (default: 44).")
    p_gem.add_argument("--tilt", type=float, default=28.0, help="Tilt angle in degrees (default: 28).")
    p_gem.add_argument("--lean", type=float, default=-35.0, help="Lean angle in degrees (default: -35).")
    p_gem.add_argument("--spin", type=float, default=1.0, help="Full rotations across the animation (default: 1.0).")
    p_gem.add_argument("--preset", default=None, help="Optional color preset (ruby, sapphire, emerald, amethyst, topaz, diamond).")
    p_gem.set_defaults(func=_cmd_gem)

    p_hf = vfx_sub.add_parser("hellfire", help="Render procedural hellfire ember stream.")
    _add_common_args(p_hf, 64, 64)
    p_hf.add_argument("--radius", type=float, default=14.0, help="Base ember radius (default: 14).")
    p_hf.add_argument("--flame-height", type=float, default=36.0, help="Vertical reach in pixels (default: 36).")
    p_hf.set_defaults(func=_cmd_hellfire)

    p_fb = vfx_sub.add_parser("fire-breath", help="Render a directed fire breath cone.")
    _add_common_args(p_fb, 96, 64)
    p_fb.add_argument("--angle", type=float, default=0.0, help="Direction angle in degrees (default: 0).")
    p_fb.add_argument("--length", type=float, default=64.0, help="Cone length in pixels (default: 64).")
    p_fb.add_argument("--spread", type=float, default=24.0, help="Cone spread angle in degrees (default: 24).")
    p_fb.set_defaults(func=_cmd_fire_breath)

    p_ns = vfx_sub.add_parser("nova-smoke", help="Render an expanding nova smoke burst.")
    _add_common_args(p_ns, 64, 64)
    p_ns.add_argument("--radius", type=float, default=22.0, help="Burst radius in pixels (default: 22).")
    p_ns.set_defaults(func=_cmd_nova_smoke)

    p_bm = vfx_sub.add_parser("beams", help="Render an animated beam volley.")
    _add_common_args(p_bm, 96, 64)
    p_bm.add_argument("--count", type=int, default=6, help="Number of beams in the volley (default: 6).")
    p_bm.set_defaults(func=_cmd_beams)

    p_fl = vfx_sub.add_parser("flame", help="Render a rising procedural flame.")
    _add_common_args(p_fl, 48, 64)
    p_fl.add_argument("--flame-width", type=float, default=16.0, help="Flame base width (default: 16).")
    p_fl.add_argument("--flame-height", type=float, default=36.0, help="Flame height (default: 36).")
    p_fl.set_defaults(func=_cmd_flame)

    p_sm = vfx_sub.add_parser("smoke", help="Render a rising procedural smoke plume.")
    _add_common_args(p_sm, 48, 64)
    p_sm.add_argument("--smoke-width", type=float, default=3.0, help="Plume base width; it opens as it rises (default: 3).")
    p_sm.add_argument("--smoke-height", type=float, default=38.0, help="Plume height (default: 38).")
    p_sm.set_defaults(func=_cmd_smoke)

    p_fw = vfx_sub.add_parser("flow", help="Render a procedural flow effect (waterfall, steam, aura, geyser).")
    _add_common_args(p_fw, 48, 64)
    p_fw.add_argument("--preset", default="waterfall", choices=["waterfall", "steam", "aura", "geyser"], help="Flow preset (default: waterfall).")
    p_fw.add_argument("--flow-width", type=float, default=16.0, help="Flow width in pixels (default: 16).")
    p_fw.add_argument("--flow-height", type=float, default=44.0, help="Flow height in pixels (default: 44).")
    p_fw.set_defaults(func=_cmd_flow)
