"""Tests for 3D SDF multi-direction and procedural animation renderer (pixelai sdf)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from pixelai.sdf3d import (
    render_sdf_animation,
    render_sdf_directions,
    render_sdf_multidir_animation,
    render_sdf_view,
)


def _mini_sdf_spec() -> dict:
    return {
        "width": 16,
        "height": 16,
        "extent": 1.2,
        "pitch": 35.0,
        "style": "ext_outline",
        "outline_color": "#13203d",
        "materials": {
            "body": ["#1d3f7a", "#4aa3eb", "#7ed4ff"],
            "wing": ["#cbe4ff", "#ffffff"],
            "eye": ["#13203d"],
        },
        "parts": [
            {
                "kind": "capsule",
                "op": "union",
                "material": "body",
                "a": [0.0, 0.0, 0.4],
                "b": [0.0, 0.0, -0.5],
                "r0": 0.28,
                "r1": 0.14,
            },
            {
                "kind": "ellipsoid",
                "op": "smooth_union",
                "k": 0.08,
                "mirror_x": True,
                "material": "wing",
                "center": [0.45, 0.1, 0.0],
                "radii": [0.35, 0.06, 0.18],
                "rot": [0, 0, 15],
                "animate": {"offset": [0.0, 0.15, 0.0], "rot": [0, 0, 25], "phase": 0.0},
            },
            {
                "kind": "ellipsoid",
                "op": "paint",
                "mirror_x": True,
                "material": "eye",
                "center": [0.18, 0.06, 0.45],
                "radii": [0.08, 0.08, 0.08],
            },
        ],
    }


def test_render_sdf_view_and_directions() -> None:
    spec = _mini_sdf_spec()
    c = render_sdf_view(spec, yaw_deg=0.0, pitch_deg=35.0)
    assert c.width == 16 and c.height == 16
    assert any(px[3] > 0 for px in c.pixels)

    frames, names = render_sdf_directions(spec, directions=8)
    assert len(frames) == 8
    assert names[0] == "down" and names[2] == "right"


def test_render_sdf_animation_and_multidir_animation() -> None:
    spec = _mini_sdf_spec()
    anim_frames, anim_names = render_sdf_animation(spec, frames=4, yaw_deg=45.0)
    assert len(anim_frames) == 4
    assert anim_names == ["f0", "f1", "f2", "f3"]
    # Wing flap should change pixels between frame 0 and frame 1
    assert anim_frames[0].pixels != anim_frames[1].pixels

    rows_by_dir, dir_names = render_sdf_multidir_animation(spec, directions=4, frames=3)
    assert len(rows_by_dir) == 4
    assert dir_names == ["down", "right", "up", "left"]
    assert all(len(row) == 3 for row in rows_by_dir)


def test_sdf_cli_all_dirs_animation(tmp_path: Path) -> None:
    spec_path = tmp_path / "mini_sdf.json"
    spec_path.write_text(json.dumps(_mini_sdf_spec()), encoding="utf-8")
    sheet_path = tmp_path / "sheet.png"
    gif_path = tmp_path / "anim.gif"

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pixelai",
            "sdf",
            str(spec_path),
            "--directions",
            "4",
            "--frames",
            "3",
            "--all-dirs",
            "-o",
            str(sheet_path),
            "--gif",
            str(gif_path),
            "--contact-scale",
            "2",
            "--json",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(proc.stdout)
    assert data["ok"] is True
    assert data["directions"] == 4
    assert data["frames_per_direction"] == 3
    assert data["total_frames"] == 12
    assert sheet_path.exists()
    assert gif_path.exists()
