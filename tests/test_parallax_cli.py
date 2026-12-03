"""Tests for the pixelai parallax CLI subcommand."""

from __future__ import annotations

import json
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.exporter import export_png
from pixelai.parallax_cli import parse_parallax_layer, render_parallax_frames


class TestParallaxCLI(unittest.TestCase):
    def _make_layer(self, path: Path, w: int, h: int, color: tuple[int, int, int, int], stripe_x: int) -> None:
        c = Canvas(w, h)
        for y in range(h):
            c.set_pixel(stripe_x % w, y, color)
        export_png(c, path)

    def test_parse_parallax_layer(self) -> None:
        a = parse_parallax_layer("sky.png")
        self.assertEqual(a.path, Path("sky.png"))
        self.assertEqual(a.speed, 1.0)
        self.assertEqual(a.y_offset, 0)

        b = parse_parallax_layer("hills.png:0.5")
        self.assertEqual(b.path, Path("hills.png"))
        self.assertAlmostEqual(b.speed, 0.5)
        self.assertEqual(b.y_offset, 0)

        c = parse_parallax_layer("trees.png:2.0:4")
        self.assertEqual(c.path, Path("trees.png"))
        self.assertAlmostEqual(c.speed, 2.0)
        self.assertEqual(c.y_offset, 4)

    def test_render_parallax_gif_and_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sky = root / "sky.png"
            fg = root / "fg.png"
            out_gif = root / "scroll.gif"
            out_sheet = root / "sheet.png"
            out_pack = root / "pack.png"

            self._make_layer(sky, 16, 12, (60, 120, 200, 255), stripe_x=4)
            self._make_layer(fg, 16, 12, (40, 180, 70, 255), stripe_x=8)

            buf = StringIO()
            with patch("sys.stdout", buf):
                rc = main([
                    "parallax",
                    "--layer", f"{sky}:0.5",
                    "--layer", f"{fg}:1.5",
                    "--frames", "6",
                    "--fps", "10",
                    "--scale", "2",
                    "--bg", "#101420",
                    "-o", str(out_gif),
                    "--sheet", str(out_sheet),
                    "--pack", str(out_pack),
                    "--cols", "3",
                    "--json",
                ])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["frame_count"], 6)
            self.assertEqual(payload["width"], 32)
            self.assertEqual(payload["height"], 24)

            self.assertTrue(out_gif.exists())
            self.assertTrue(out_sheet.exists())
            self.assertTrue(out_pack.exists())

            with Image.open(out_gif) as im:
                self.assertEqual(getattr(im, "n_frames", 1), 6)
                self.assertEqual(im.size, (32, 24))

    def test_subpixel_scroll_moves_between_frames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            layer = root / "layer.png"
            self._make_layer(layer, 16, 8, (255, 200, 40, 255), stripe_x=6)
            frames = render_parallax_frames(
                [parse_parallax_layer(f"{layer}:0.5")],
                frames=3,
                scale=2,
            )
            self.assertEqual(len(frames), 3)
            # Frame 0 stripe at x=12..13, frame 1 shifted left by 0.5*2 = 1px -> x=11..12
            self.assertNotEqual(frames[0].pixels, frames[1].pixels)
            self.assertNotEqual(frames[1].pixels, frames[2].pixels)


if __name__ == "__main__":
    unittest.main()
