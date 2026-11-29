"""Tests for pixelai filter CLI parity flags and geometric transforms."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from pixelai import cli, exporter
from pixelai.canvas import Canvas


class TestFilterCliParity(unittest.TestCase):
    def test_remove_bg_seeds_and_no_flood(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            # White background with a red ring enclosing a white interior hole
            src = Canvas(16, 16)
            src.draw_rect(0, 0, 16, 16, (255, 255, 255, 255), filled=True)
            src.draw_rect(3, 3, 10, 10, (200, 40, 40, 255), filled=True)
            src.draw_rect(6, 6, 4, 4, (255, 255, 255, 255), filled=True)
            in_path = tmp / "ring.png"
            exporter.export_png(src, in_path)

            out_seeds = tmp / "seeds.png"
            rc = cli.main(
                [
                    "filter",
                    str(in_path),
                    "-o",
                    str(out_seeds),
                    "--remove-bg",
                    "--bg-seeds",
                    "7,7",
                ]
            )
            self.assertEqual(rc, 0)
            with Image.open(out_seeds).convert("RGBA") as im:
                self.assertEqual(im.getpixel((0, 0))[3], 0)
                self.assertEqual(im.getpixel((7, 7))[3], 0)
                self.assertEqual(im.getpixel((4, 4))[3], 255)

            out_no_flood = tmp / "no_flood.png"
            rc2 = cli.main(
                [
                    "filter",
                    str(in_path),
                    "-o",
                    str(out_no_flood),
                    "--remove-bg",
                    "--no-flood",
                ]
            )
            self.assertEqual(rc2, 0)
            with Image.open(out_no_flood).convert("RGBA") as im:
                self.assertEqual(im.getpixel((7, 7))[3], 0)

    def test_palette_file_dither_width_and_light_dir(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            src = Canvas(16, 16)
            for y in range(2, 14):
                for x in range(2, 14):
                    src.set_pixel(x, y, (40 + x * 12, 80 + y * 8, 120, 255))
            in_path = tmp / "grad.png"
            exporter.export_png(src, in_path)

            pal_path = tmp / "pal.json"
            pal_path.write_text(json.dumps(["#1a1c2c", "#5d275d", "#b13e53", "#ef7d57"]), encoding="utf-8")

            out_path = tmp / "mapped.png"
            rc = cli.main(
                [
                    "filter",
                    str(in_path),
                    "-o",
                    str(out_path),
                    "--palette-file",
                    str(pal_path),
                    "--dither",
                    "--dither-width",
                    "0.4",
                    "--rim-light",
                    "--light-dir",
                    "1,-1",
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue(out_path.exists())

    def test_rotate_and_shift_wrap(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            src = Canvas(8, 4)
            src.set_pixel(0, 0, (255, 0, 0, 255))
            in_path = tmp / "marker.png"
            exporter.export_png(src, in_path)

            out_rot = tmp / "rot90.png"
            rc = cli.main(["filter", str(in_path), "-o", str(out_rot), "--rotate", "90"])
            self.assertEqual(rc, 0)
            with Image.open(out_rot).convert("RGBA") as im:
                self.assertEqual(im.size, (4, 8))
                self.assertEqual(im.getpixel((3, 0)), (255, 0, 0, 255))

            out_wrap = tmp / "wrap.png"
            rc2 = cli.main(["filter", str(in_path), "-o", str(out_wrap), "--shift=-1,0", "--wrap"])
            self.assertEqual(rc2, 0)
            with Image.open(out_wrap).convert("RGBA") as im:
                self.assertEqual(im.size, (8, 4))
                self.assertEqual(im.getpixel((7, 0)), (255, 0, 0, 255))


if __name__ == "__main__":
    unittest.main()
