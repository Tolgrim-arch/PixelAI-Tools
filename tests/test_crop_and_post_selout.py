"""Tests for crop filter/post-op, pixelate --crop/--pixel-perfect, and outline post selout_lit/selout_shade."""

from __future__ import annotations

from pathlib import Path

from pixelai import cli, exporter, filters
from pixelai.canvas import Canvas
from pixelai.runner import run_spec


def test_filters_crop_basic_and_oob() -> None:
    c = Canvas(16, 16)
    c.draw_rect(4, 5, 6, 6, (200, 80, 40, 255), filled=True)
    cropped = filters.crop(c, 4, 5, 6, 6)
    assert (cropped.width, cropped.height) == (6, 6)
    assert cropped.get_pixel(0, 0) == (200, 80, 40, 255)
    assert cropped.get_pixel(5, 5) == (200, 80, 40, 255)

    # Out-of-bounds crop keeps OOB pixels transparent
    oob = filters.crop(c, -2, -2, 8, 8)
    assert (oob.width, oob.height) == (8, 8)
    assert oob.get_pixel(0, 0)[3] == 0
    assert oob.get_pixel(6, 7) == (200, 80, 40, 255)


def test_post_crop_and_directional_selout_colors() -> None:
    spec = {
        "width": 16,
        "height": 16,
        "palette": {
            "body": "#55aa66",
            "lit": "#99ddaa",
            "shade": "#112233",
        },
        "ops": [
            {"op": "rect", "x": 4, "y": 4, "w": 8, "h": 8, "color": "body", "filled": True},
        ],
        "post": [
            {
                "op": "outline",
                "color": "shade",
                "selout_lit": "lit",
                "selout_shade": "shade",
                "light_dir": [-1, -1],
            },
            {"op": "crop", "x": 3, "y": 3, "width": 10, "height": 10},
        ],
    }
    canvas = run_spec(spec)
    assert (canvas.width, canvas.height) == (10, 10)
    # Top edge (facing light_dir=[-1,-1]) should use selout_lit
    assert canvas.get_pixel(5, 0) == (0x99, 0xDD, 0xAA, 255)
    # Bottom edge (facing away from light_dir) should use selout_shade
    assert canvas.get_pixel(5, 9) == (0x11, 0x22, 0x33, 255)
    assert not canvas.warnings


def test_pixelate_cli_crop_and_pixel_perfect(tmp_path: Path) -> None:
    src = Canvas(20, 20)
    # Draw an L-shaped staircase inside region (4,4,10,10)
    for i in range(6):
        src.set_pixel(6 + i, 6 + i, (220, 120, 60, 255))
        if i < 5:
            src.set_pixel(6 + i + 1, 6 + i, (220, 120, 60, 255))
    src_path = tmp_path / "src.png"
    out_path = tmp_path / "out.png"
    exporter.export_png(src, src_path)

    rc = cli.main(
        [
            "pixelate",
            str(src_path),
            "-o",
            str(out_path),
            "--crop",
            "4,4,10,10",
            "--pixel-perfect",
        ]
    )
    assert rc == 0
    assert out_path.exists()
    from pixelai.pixelate import load_image_canvas

    out = load_image_canvas(out_path)
    assert (out.width, out.height) == (10, 10)
    # Pixel-perfect pass should have thinned the L-shaped double corners
    opaque_before = sum(1 for px in filters.crop(src, 4, 4, 10, 10).pixels if px[3] > 0)
    opaque_after = sum(1 for px in out.pixels if px[3] > 0)
    assert opaque_after < opaque_before
