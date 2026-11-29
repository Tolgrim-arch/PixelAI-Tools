"""Tests for pixelate CLI, bone_rig, 3D gem, VFX, and scene ops."""

from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image

from pixelai import cli, exporter, pixelate, runner
from pixelai.canvas import Canvas


def _opaque_count(canvas: Canvas) -> int:
    return sum(1 for px in canvas.pixels if px[3] > 0)


def test_pixelate_pipeline_remove_bg_trim_resize_quantize_smooth():
    c = Canvas(32, 32, fill=(255, 255, 255, 255))
    # Draw a colored subject in the middle with a 1px bump and a 1px hole
    for y in range(8, 24):
        for x in range(8, 24):
            col = (200, 40, 50, 255) if x < 16 else (40, 120, 210, 255)
            c.set_pixel(x, y, col)
    c.set_pixel(12, 12, (255, 255, 255, 255))  # interior hole
    c.set_pixel(24, 15, (200, 40, 50, 255))  # 1px bump on right edge

    no_bg = pixelate.remove_bg(c, tol=20.0, flood=True)
    assert no_bg.get_pixel(0, 0)[3] == 0
    assert no_bg.get_pixel(10, 10)[3] == 255

    trimmed = pixelate.trim_canvas(no_bg, pad=1)
    assert trimmed.width < c.width and trimmed.height < c.height

    smoothed = pixelate.smooth_edge(trimmed)
    assert _opaque_count(smoothed) > 0

    small_avg = pixelate.resize_pixel(smoothed, 12, 12, mode=False)
    small_mode = pixelate.resize_pixel(smoothed, 12, 12, mode=True)
    assert small_avg.width == 12 and small_mode.width == 12
    assert _opaque_count(small_avg) > 0 and _opaque_count(small_mode) > 0

    q, pal = pixelate.quantize_canvas(small_avg, n=4, dither=True)
    assert len(pal) <= 4
    assert _opaque_count(q) == _opaque_count(small_avg)

    ramp = pixelate.hue_ramp_from(pal, n=5)
    assert len(ramp) == 5
    assert all(h.startswith("#") and len(h) == 7 for h in ramp)


def test_pixelate_cli_end_to_end(tmp_path: Path, capsys):
    src = tmp_path / "ref.png"
    out = tmp_path / "pixelated.png"
    img = Image.new("RGBA", (40, 40), (255, 255, 255, 255))
    for y in range(10, 30):
        for x in range(10, 30):
            img.putpixel((x, y), (40 + x * 4, 80 + y * 3, 180, 255))
    img.save(src)

    rc = cli.main([
        "pixelate", str(src), "-o", str(out),
        "--remove-bg", "--trim", "--width", "16",
        "--colors", "6", "--smooth-edge", "--outline", "#181425", "--json",
    ])
    assert rc == 0
    assert out.exists()
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True
    assert data["unique_colors"] <= 7
    assert len(data["hue_ramp_5"]) == 5


def test_bone_rig_dsl_and_owner_map():
    spec = {
        "width": 32,
        "height": 32,
        "palette": "cozy24",
        "defs": {
            "bot": {
                "width": 24,
                "height": 24,
                "ops": [
                    {"op": "rect", "x": 8, "y": 4, "w": 8, "h": 8, "color": "#e07050"},
                    {"op": "rect", "x": 8, "y": 12, "w": 8, "h": 10, "color": "#4080c0"},
                ],
            }
        },
        "ops": [
            {
                "op": "bone_rig",
                "def": "bot",
                "x": 4,
                "y": 4,
                "bones": [
                    {"name": "body", "parent": None, "x": 12, "y": 20, "end_x": 12, "end_y": 12},
                    {"name": "head", "parent": "body", "x": 12, "y": 12, "end_x": 12, "end_y": 5},
                ],
                "paint": {"head": [[7, 3], [17, 3], [17, 12], [7, 12]]},
                "pose": {"body": {"a": 0.0, "dy": -1}, "head": 0.25},
                "draw_bones": True,
            }
        ],
    }
    canvas = runner.run_spec(spec)
    assert _opaque_count(canvas) > 50

    spec["ops"][0]["debug_owners"] = True
    owner_canvas = runner.run_spec(spec)
    assert _opaque_count(owner_canvas) > 50


def test_vfx_and_gem_ops():
    for op in [
        {"op": "gem", "size": 24, "tilt": 22},
        {"op": "hellfire", "w": 24, "h": 24, "power": 1.0},
        {"op": "fire_breath", "hx": 4, "hy": 16, "length": 24},
        {"op": "nova_smoke", "x": 16, "ground": 30, "scale": 0.35, "te": 0.8},
        {"op": "beams", "count": 2, "width": 3, "t": 0.55},
    ]:
        spec = {"width": 32, "height": 32, "palette": "cozy24", "ops": [op]}
        canvas = runner.run_spec(spec)
        assert _opaque_count(canvas) > 10, f"Op {op['op']} produced empty canvas"


def test_scene_ops_and_post_ops():
    spec = {
        "width": 32,
        "height": 32,
        "palette": "cozy24",
        "defs": {
            "t1": {"width": 12, "height": 12, "ops": [{"op": "circle", "cx": 6, "cy": 6, "r": 4, "color": "#40a050"}]},
            "t2": {"width": 12, "height": 12, "ops": [{"op": "circle", "cx": 7, "cy": 6, "r": 4, "color": "#50b060"}]},
        },
        "ops": [
            {"op": "sky", "y0": 0, "y1": 18},
            {"op": "clouds", "base": 14, "h": 10},
            {"op": "rock_surface", "x": 0, "y": 14, "w": 16, "h": 6, "moss": ["#508840", "#70b050"]},
            {"op": "leaf_flicker", "still": "t1", "moved": "t2", "x": 18, "y": 6},
            {"op": "reflect", "y0": 18, "y1": 32},
            {"op": "mist", "x": 0, "y": 14, "w": 32, "h": 8},
        ],
        "post": [
            {"op": "quantize", "n": 12, "dither": True},
            {"op": "smooth_edge"},
        ],
    }
    canvas = runner.run_spec(spec)
    assert _opaque_count(canvas) == 32 * 32
