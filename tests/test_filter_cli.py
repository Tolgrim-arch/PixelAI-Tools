"""Tests for the standalone `pixelai filter` CLI subcommand."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.exporter import export_gif, export_png


class TestFilterCli(unittest.TestCase):
    def test_filter_png_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "sprite.png"
            out = root / "filtered.png"

            c = Canvas(16, 16)
            for y in range(4, 12):
                for x in range(4, 12):
                    c.set_pixel(x, y, (80, 180, 90, 255))
            # Add a lone stray pixel to test --cleanup
            c.set_pixel(1, 1, (255, 0, 0, 255))
            export_png(c, src)

            proc = subprocess.run(
                [
                    sys.executable, "-m", "pixelai", "filter", str(src),
                    "-o", str(out),
                    "--cleanup", "--trim", "--trim-pad", "1",
                    "--rim-light", "--outline", "#18141c", "--selout",
                    "--flip-h", "--scale", "2", "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["frames"], 1)
            # 8x8 square + 1px trim-pad on each side = 10x10 -> scaled 2x = 20x20
            self.assertEqual(data["width"], 20)
            self.assertEqual(data["height"], 20)
            self.assertTrue(out.exists())
            with Image.open(out) as img:
                self.assertEqual(img.size, (20, 20))

    def test_filter_gif_preserves_frames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "anim.gif"
            out = root / "anim_out.gif"

            frames = []
            for dx in (0, 2, 4):
                c = Canvas(16, 16)
                for y in range(4, 10):
                    for x in range(2 + dx, 8 + dx):
                        c.set_pixel(x, y, (200, 90, 60, 255))
                frames.append(c)
            export_gif(frames, src, durations_ms=[80, 120, 80])

            proc = subprocess.run(
                [
                    sys.executable, "-m", "pixelai", "filter", str(src),
                    "-o", str(out),
                    "--smooth-edge", "--outline", "#1a1218", "--scale", "2", "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["frames"], 3)
            self.assertEqual(data["width"], 32)
            self.assertEqual(data["height"], 32)
            with Image.open(out) as img:
                self.assertEqual(getattr(img, "n_frames", 1), 3)

    def test_band_dither_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            src = Path(tmpdir) / "grad.png"
            out = Path(tmpdir) / "banded.png"
            c = Canvas(32, 16)
            for y in range(16):
                for x in range(32):
                    v = int((x / 31.0) * 255)
                    c.set_pixel(x, y, (v, v, v, 255))
            export_png(c, src)

            proc = subprocess.run(
                [
                    sys.executable, "-m", "pixelai", "filter", str(src),
                    "-o", str(out), "--band-dither", "4", "--band-strip", "0.33", "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            with Image.open(out) as img:
                colors = {color for _, color in img.convert("RGBA").getcolors(img.width * img.height)}
            self.assertLessEqual(len(colors), 4)

    def test_text_stamp_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            src = Path(tmpdir) / "blank.png"
            out = Path(tmpdir) / "labeled.png"
            export_png(Canvas(32, 16), src)

            proc = subprocess.run(
                [
                    sys.executable, "-m", "pixelai", "filter", str(src),
                    "-o", str(out), "--text", "HP 9", "--text-pos", "2,2",
                    "--text-color", "#ff0000", "--text-scale", "1", "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            with Image.open(out) as img:
                rgba = img.convert("RGBA")
                red_pixels = sum(count for count, color in rgba.getcolors(rgba.width * rgba.height)
                                 if color == (255, 0, 0, 255))
            self.assertGreater(red_pixels, 10)


if __name__ == "__main__":
    unittest.main()
