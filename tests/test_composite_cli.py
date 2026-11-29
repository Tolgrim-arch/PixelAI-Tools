"""Tests for the pixelai composite CLI subcommand."""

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
from pixelai.composite_cli import parse_composite_layer, render_composite_frames
from pixelai.exporter import export_gif, export_png


class TestCompositeCLI(unittest.TestCase):
    def test_parse_composite_layer(self) -> None:
        spec = parse_composite_layer("hero.png:x=4:y=-2:alpha=0.5:flip=h:align=bottom-center")
        self.assertEqual(spec.path, Path("hero.png"))
        self.assertEqual(spec.x, 4)
        self.assertEqual(spec.y, -2)
        self.assertAlmostEqual(spec.alpha, 0.5)
        self.assertTrue(spec.flip_h)
        self.assertFalse(spec.flip_v)
        self.assertEqual(spec.align, "bottom-center")

    def test_composite_static_and_animated_gif(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bg_path = root / "bg.png"
            fx_path = root / "fx.gif"
            out_gif = root / "scene.gif"

            bg = Canvas(16, 16)
            bg.pixels = [(20, 40, 80, 255)] * (16 * 16)
            export_png(bg, bg_path)

            fx_frames = []
            for i in range(4):
                c = Canvas(8, 8)
                c.set_pixel(i, 4, (255, 220, 40, 255))
                fx_frames.append(c)
            export_gif(fx_frames, fx_path, fps=8)

            buf = StringIO()
            with patch("sys.stdout", buf):
                rc = main([
                    "composite",
                    "--layer", str(bg_path),
                    "--layer", f"{fx_path}:align=center",
                    "-o", str(out_gif),
                    "--scale", "2",
                    "--json",
                ])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["frame_count"], 4)
            self.assertEqual(payload["width"], 32)
            self.assertEqual(payload["height"], 32)
            self.assertTrue(out_gif.exists())

            with Image.open(out_gif) as im:
                self.assertEqual(getattr(im, "n_frames", 1), 4)
                self.assertEqual(im.size, (32, 32))

    def test_alpha_blending_and_flip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a_path = root / "a.png"
            b_path = root / "b.png"

            a = Canvas(4, 4)
            a.pixels = [(0, 0, 200, 255)] * 16
            export_png(a, a_path)

            b = Canvas(4, 4)
            b.set_pixel(0, 0, (200, 0, 0, 255))
            export_png(b, b_path)

            frames, _ = render_composite_frames([
                parse_composite_layer(str(a_path)),
                parse_composite_layer(f"{b_path}:alpha=0.5:flip=h"),
            ])
            # Flipped horizontally: (0,0) lands at (3,0) blended 50% red over blue
            r, g, bl, al = frames[0].get_pixel(3, 0)
            self.assertEqual(al, 255)
            self.assertGreater(r, 80)
            self.assertGreater(bl, 80)


if __name__ == "__main__":
    unittest.main()
