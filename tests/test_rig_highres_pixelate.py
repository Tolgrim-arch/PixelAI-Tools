"""Tests for high-res rig-then-pixelate pipeline and ruler bone overlay."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.exporter import export_png


def _make_highres_sprite(path: Path) -> None:
    c = Canvas(64, 64)
    # Torso
    c.draw_rect(22, 24, 20, 22, (60, 110, 190, 255))
    # Head
    c.draw_rect(24, 8, 16, 14, (235, 195, 160, 255))
    # Eyes (small high-contrast detail)
    c.draw_rect(27, 13, 3, 3, (25, 25, 35, 255))
    c.draw_rect(34, 13, 3, 3, (25, 25, 35, 255))
    # Arm
    c.draw_rect(42, 26, 14, 7, (80, 130, 210, 255))
    export_png(c, str(path))


def _make_rig_json(path: Path) -> None:
    rig = {
        "bones": [
            {"name": "body", "parent": None, "x": 32, "y": 44, "ex": 32, "ey": 24},
            {"name": "head", "parent": "body", "x": 32, "y": 22, "ex": 32, "ey": 8},
            {"name": "arm", "parent": "body", "x": 42, "y": 29, "ex": 55, "ey": 29},
        ],
        "joint": 2.0,
        "poses": [
            {"arm": 0.0},
            {"arm": -0.35},
            {"arm": 0.35},
        ],
    }
    path.write_text(json.dumps(rig), encoding="utf-8")


def test_rig_highres_pixelate_shared_palette_and_outline(tmp_path: Path, capsys) -> None:
    sprite_path = tmp_path / "hero_hi.png"
    rig_path = tmp_path / "hero_rig.json"
    out_gif = tmp_path / "hero_anim.gif"
    out_owner = tmp_path / "owner_ruler.png"

    _make_highres_sprite(sprite_path)
    _make_rig_json(rig_path)

    rc = main(
        [
            "rig",
            str(sprite_path),
            "--rig",
            str(rig_path),
            "--owner-map",
            str(out_owner),
            "--ruler",
            "--pixelate-width",
            "24",
            "--pixelate-colors",
            "6",
            "--pixelate-mode",
            "--outline",
            "#1a1218",
            "--selout",
            "--scale",
            "1",
            "-o",
            str(out_gif),
            "--json",
        ]
    )
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["frame_count"] == 3
    assert payload["palette_colors"] <= 6
    assert out_owner.exists()
    assert out_gif.exists()

    with Image.open(out_gif) as im:
        assert getattr(im, "n_frames", 1) == 3
        # 24x24 downscaled (plus optional 2px auto-pad if touching edge)
        assert im.width <= 26
        assert im.height <= 26
