"""Direct CLI subcommands for generating procedural VFX and faceted gems.

Exposes ``pixelai vfx <effect>`` so agents and users can generate static PNGs
or animated GIFs for gems, hellfire, fire breath, nova smoke, beam volleys,
flames, and smoke plumes in a single command without authoring a JSON spec.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from . import exporter, filters
from .canvas import Canvas
from .organic import draw_flame, draw_smoke
from .vfx_gem import (
    draw_beams,
    draw_fire_breath,
    draw_gem,
    draw_hellfire,
    draw_nova_smoke,
)


def _export_frames(frames: list[Canvas], output: str, fps: int, scale: int) -> None:
    out_path = Path(output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    scaled = [filters.scale_nearest(f, scale) if scale > 1 else f for f in frames]
    if out_path.suffix.lower() == ".gif" or len(scaled) > 1:
        exporter.export_gif(scaled, str(out_path), fps=max(1, fps))
    else:
        exporter.export_png(scaled[0], str(out_path))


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
    _export_frames(frames, args.output, args.fps, args.scale)
    print(f"Saved {len(frames)} gem frame(s) -> {args.output}")
    return 0


def _cmd_hellfire(args: argparse.Namespace) -> int:
    w, h = args.width, args.height
    spec: dict[str, Any] = {
        "x": w // 2,
        "y": int(h * 0.8),
        "radius": args.radius,
        "height": args.flame_height,
        "seed": args.seed,
    }
    frames = _render_sequence(
        w, h, args.frames,
        lambda c, i, n: draw_hellfire(c, spec, {}, frame_idx=i, total_frames=n),
    )
    _export_frames(frames, args.output, args.fps, args.scale)
    print(f"Saved {len(frames)} hellfire frame(s) -> {args.output}")
    return 0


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
    _export_frames(frames, args.output, args.fps, args.scale)
    print(f"Saved {len(frames)} fire-breath frame(s) -> {args.output}")
    return 0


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
    _export_frames(frames, args.output, args.fps, args.scale)
    print(f"Saved {len(frames)} nova-smoke frame(s) -> {args.output}")
    return 0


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
    _export_frames(frames, args.output, args.fps, args.scale)
    print(f"Saved {len(frames)} beams frame(s) -> {args.output}")
    return 0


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
    _export_frames(frames, args.output, args.fps, args.scale)
    print(f"Saved {len(frames)} flame frame(s) -> {args.output}")
    return 0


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
    _export_frames(frames, args.output, args.fps, args.scale)
    print(f"Saved {len(frames)} smoke frame(s) -> {args.output}")
    return 0


def _add_common_args(p: argparse.ArgumentParser, default_w: int = 64, default_h: int = 64) -> None:
    p.add_argument("-o", "--output", required=True, help="Output .png (static) or .gif (animated) path.")
    p.add_argument("--width", type=int, default=default_w, help=f"Canvas width in pixels (default: {default_w}).")
    p.add_argument("--height", type=int, default=default_h, help=f"Canvas height in pixels (default: {default_h}).")
    p.add_argument("--frames", type=int, default=1, help="Number of frames to render (default: 1).")
    p.add_argument("--fps", type=int, default=12, help="Animation FPS when exporting GIF (default: 12).")
    p.add_argument("--scale", type=int, default=1, help="Nearest-neighbor output scale factor (default: 1).")
    p.add_argument("--seed", type=int, default=1, help="Deterministic RNG seed (default: 1).")


def register(sub: argparse._SubParsersAction) -> None:
    """Register the ``vfx`` subcommand tree on the main CLI parser."""
    vfx_p = sub.add_parser(
        "vfx",
        help="Generate procedural VFX and faceted gems (gem, hellfire, fire-breath, nova-smoke, beams, flame, smoke) directly as PNG or GIF.",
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
    p_sm.add_argument("--smoke-width", type=float, default=18.0, help="Plume base width (default: 18).")
    p_sm.add_argument("--smoke-height", type=float, default=38.0, help="Plume height (default: 38).")
    p_sm.set_defaults(func=_cmd_smoke)
