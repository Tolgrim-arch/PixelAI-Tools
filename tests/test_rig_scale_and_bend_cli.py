"""Tests for BoneRig per-bone sx/sy scaling and the pixelai bend CLI subcommand."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from pixelai import cli, exporter
from pixelai.bone_rig import BoneRig
from pixelai.canvas import Canvas


def test_bone_rig_per_bone_scale_sx_sy() -> None:
    src = Canvas(24, 24)
    src.draw_rect(8, 8, 8, 8, (220, 100, 60, 255), filled=True)
    rig = BoneRig(src)
    rig.add_bone("root", None, 12, 12, 12, 8)
    rig.bind()

    base = Canvas(24, 24)
    rig.draw(base, 0, 0, {"root": {"a": 0.0, "sx": 1.0, "sy": 1.0}})
    stretched = Canvas(24, 24)
    rig.draw(stretched, 0, 0, {"root": {"a": 0.0, "sx": 1.5, "sy": 0.75}})

    base_px = sum(1 for px in base.pixels if px[3] > 0)
    stretched_px = sum(1 for px in stretched.pixels if px[3] > 0)
    assert base_px > 0
    assert stretched_px > 0
    # Stretched horizontally: pixel at x=7, y=12 should now be opaque (was empty in 8..15)
    assert base.get_pixel(6, 12)[3] == 0
    assert stretched.get_pixel(6, 12)[3] == 255


def test_bend_cli_static_png_and_wave_gif(tmp_path: Path) -> None:
    src = Canvas(32, 16)
    src.draw_rect(4, 6, 24, 4, (80, 200, 120, 255), filled=True)
    src_path = tmp_path / "ribbon.png"
    exporter.export_png(src, src_path)

    # Static pose PNG
    out_png = tmp_path / "bent.png"
    rc = cli.main(
        [
            "bend",
            str(src_path),
            "--rest",
            "[[4,8],[16,8],[28,8]]",
            "--pose",
            "[[4,8],[16,4],[28,10]]",
            "-o",
            str(out_png),
        ]
    )
    assert rc == 0
    assert out_png.exists()

    # Animated wave GIF
    out_gif = tmp_path / "wave.gif"
    rc = cli.main(
        [
            "bend",
            str(src_path),
            "--rest",
            "[[4,8],[12,8],[20,8],[28,8]]",
            "--frames",
            "4",
            "--amp",
            "2.5",
            "--scale",
            "2",
            "-o",
            str(out_gif),
        ]
    )
    assert rc == 0
    assert out_gif.exists()
    with Image.open(out_gif) as im:
        assert getattr(im, "n_frames", 1) == 4
        assert im.size == (64, 32)


def test_bend_cli_sheet_pack_and_draw_spine(tmp_path: Path, capsys) -> None:
    import json

    src = Canvas(32, 16)
    src.draw_rect(4, 6, 24, 4, (80, 200, 120, 255), filled=True)
    src_path = tmp_path / "ribbon.png"
    exporter.export_png(src, src_path)

    sheet_path = tmp_path / "wave_sheet.png"
    pack_path = tmp_path / "wave_pack.png"
    rc = cli.main(
        [
            "bend",
            str(src_path),
            "--rest",
            "[[4,8],[12,8],[20,8],[28,8]]",
            "--frames",
            "4",
            "--cols",
            "2",
            "--draw-spine",
            "--sheet",
            str(sheet_path),
            "--pack",
            str(pack_path),
            "--json",
        ]
    )
    assert rc == 0
    assert sheet_path.exists()
    assert pack_path.exists()

    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["frames"] == 4
    assert payload["sheet"] == str(sheet_path)
    assert payload["pack"] == str(pack_path)

    with Image.open(pack_path) as im:
        assert im.size == (64, 32)
        # Verify spine debug overlay drew cyan/red pixels
        px = im.convert("RGBA").getpixel((4, 8))
        assert px == (255, 70, 70, 255)

