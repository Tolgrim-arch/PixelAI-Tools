"""Tests for HSL ramp extraction and the `pixelai palette` CLI subcommand."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.color import color_usage, hsl_to_rgba, hue_ramp_from, rgba_to_hex, rgba_to_hsl
from pixelai.exporter import export_png


def test_rgba_to_hsl_roundtrip() -> None:
    for h_in, s_in, l_in in [(0.0, 0.8, 0.5), (120.0, 0.6, 0.4), (240.0, 0.7, 0.55)]:
        rgba = hsl_to_rgba(h_in, s_in, l_in)
        h_out, s_out, l_out = rgba_to_hsl(rgba)
        assert abs(h_out - h_in) < 2.0 or abs(abs(h_out - h_in) - 360.0) < 2.0
        assert abs(s_out - s_in) < 0.03
        assert abs(l_out - l_in) < 0.03


def test_hue_ramp_from_preserves_order_and_count() -> None:
    greens = [
        (20, 60, 30, 255),
        (40, 120, 50, 255),
        (80, 180, 70, 255),
        (130, 210, 90, 255),
    ]
    ramp = hue_ramp_from(greens, n=6)
    assert len(ramp) == 6
    # Lightness should strictly increase along the ramp
    lights = [rgba_to_hsl(c)[2] for c in ramp]
    assert lights == sorted(lights)
    assert lights[-1] > lights[0] + 0.1


def test_color_usage_sorts_descending() -> None:
    pixels = [
        (255, 0, 0, 255),
        (255, 0, 0, 255),
        (255, 0, 0, 255),
        (0, 255, 0, 255),
        (0, 0, 0, 0),
    ]
    usage = color_usage(pixels)
    assert len(usage) == 2
    assert usage[0]["hex"] == "#ff0000"
    assert usage[0]["count"] == 3
    assert usage[0]["share"] == 0.75
    assert usage[1]["hex"] == "#00ff00"
    assert usage[1]["count"] == 1


def test_cli_palette_ramp_and_swatch(tmp_path: Path, capsys) -> None:
    swatch_path = tmp_path / "swatch.png"
    rc = main(["palette", "ramp", "--hue", "120", "-n", "5", "-o", str(swatch_path), "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True
    assert len(data["ramp"]) == 5
    assert swatch_path.exists()
    with Image.open(swatch_path) as img:
        assert img.size == (24 * 5, 24)


def test_cli_palette_from_image_and_count(tmp_path: Path, capsys) -> None:
    sprite_path = tmp_path / "sprite.png"
    canvas = Canvas(8, 8)
    canvas.draw_rect(0, 0, 8, 4, (30, 90, 180, 255), filled=True)
    canvas.draw_rect(0, 4, 8, 4, (100, 170, 235, 255), filled=True)
    export_png(canvas, sprite_path)

    rc = main(["palette", "from-image", str(sprite_path), "-n", "4", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True
    assert len(data["ramp"]) == 4

    rc2 = main(["palette", "count", str(sprite_path), "--json"])
    assert rc2 == 0
    cnt = json.loads(capsys.readouterr().out)
    assert cnt["ok"] is True
    assert cnt["unique_colors"] == 2
    assert cnt["opaque_pixels"] == 64
    assert rgba_to_hex((30, 90, 180, 255)) in {c["hex"] for c in cnt["colors"]}


import tempfile
import unittest


class TestPaletteCliDitherStrip(unittest.TestCase):
    def test_palette_ramp_dither_strip_and_save_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            swatch_path = tmp_dir / "swatch_dither.png"
            json_path = tmp_dir / "ramp.json"
            rc = main(
                [
                    "palette",
                    "ramp",
                    "--hue",
                    "110",
                    "-n",
                    "5",
                    "-o",
                    str(swatch_path),
                    "--dither-strip",
                    "--save-json",
                    str(json_path),
                    "--swatch-size",
                    "20",
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue(swatch_path.exists())
            self.assertTrue(json_path.exists())
            saved = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(len(saved), 5)
            with Image.open(swatch_path) as img:
                self.assertEqual(img.size, (20 * 5, 20 + 10))


class TestPaletteCliSwap(unittest.TestCase):
    def test_palette_swap_exact_map_and_hue_shift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "ruby.png"
            out_map = root / "emerald.png"
            out_hue = root / "sapphire.png"

            c = Canvas(8, 8)
            c.draw_rect(1, 1, 6, 6, (220, 40, 40, 255), filled=True)
            export_png(c, src)

            rc = main([
                "palette", "swap", str(src),
                "-o", str(out_map),
                "--map", "#dc2828:#28dc50",
            ])
            self.assertEqual(rc, 0)
            with Image.open(out_map) as im:
                self.assertEqual(im.convert("RGBA").getpixel((2, 2)), (40, 220, 80, 255))
                self.assertEqual(im.convert("RGBA").getpixel((0, 0))[3], 0)

            rc2 = main([
                "palette", "swap", str(src),
                "-o", str(out_hue),
                "--hue-shift", "220",
            ])
            self.assertEqual(rc2, 0)
            with Image.open(out_hue) as im2:
                r, g, b, a = im2.convert("RGBA").getpixel((2, 2))
                self.assertEqual(a, 255)
                self.assertGreater(b, r)

