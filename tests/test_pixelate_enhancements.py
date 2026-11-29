from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from pixelai.canvas import Canvas
from pixelai import exporter, filters


class TestPixelateEnhancements(unittest.TestCase):
    def test_two_tone_directional_selout_filter(self) -> None:
        c = Canvas(7, 7)
        body = (100, 150, 200, 255)
        for y in range(2, 5):
            for x in range(2, 5):
                c.set_pixel(x, y, body)

        lit = (220, 230, 255, 255)
        shade = (20, 25, 45, 255)
        out = filters.outline(
            c,
            shade,
            selout_lit=lit,
            selout_shade=shade,
            light_dir=(-1, -1),
        )
        # Top and left edges face top-left light -> lit
        self.assertEqual(out.get_pixel(3, 1), lit)
        self.assertEqual(out.get_pixel(1, 3), lit)
        # Bottom and right edges face away from light -> shade
        self.assertEqual(out.get_pixel(3, 5), shade)
        self.assertEqual(out.get_pixel(5, 3), shade)

    def test_pixelate_cli_palette_file_keep_lone_and_selout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src_png = tmp_dir / "src.png"
            out1_png = tmp_dir / "out1.png"
            out2_png = tmp_dir / "out2.png"
            pal_json = tmp_dir / "pal.json"

            # Create a 16x16 sprite with a body and a lone floating spark pixel
            c = Canvas(16, 16)
            for y in range(4, 12):
                for x in range(4, 12):
                    c.set_pixel(x, y, (80 + x * 10, 120 + y * 5, 160, 255))
            c.set_pixel(1, 1, (255, 255, 180, 255))  # lone spark
            exporter.export_png(c, src_png)

            res1 = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pixelai",
                    "pixelate",
                    str(src_png),
                    "-o",
                    str(out1_png),
                    "--colors",
                    "4",
                    "--cleanup",
                    "--keep-lone",
                    "--save-palette",
                    str(pal_json),
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            data1 = json.loads(res1.stdout)
            self.assertTrue(data1["ok"])
            self.assertTrue(pal_json.exists())
            saved_pal = json.loads(pal_json.read_text(encoding="utf-8"))
            self.assertIn("palette", saved_pal)
            self.assertGreaterEqual(len(saved_pal["palette"]), 2)

            # Verify lone spark survived when --keep-lone is set
            img1 = Image.open(out1_png).convert("RGBA")
            self.assertGreater(img1.getpixel((1, 1))[3], 0)

            # Reuse saved palette file and apply two-tone directional selout
            res2 = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pixelai",
                    "pixelate",
                    str(src_png),
                    "-o",
                    str(out2_png),
                    "--palette-file",
                    str(pal_json),
                    "--selout-lit",
                    "#aaccff",
                    "--selout-shade",
                    "#182030",
                    "--light-dir=-1,-1",
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            data2 = json.loads(res2.stdout)
            self.assertTrue(data2["ok"])
            self.assertTrue(out2_png.exists())


if __name__ == "__main__":
    unittest.main()
