"""Unit tests for pixelai grid read / patch CLI."""

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from pixelai.cli import main
from pixelai.grid_cli import patch_grid, read_grid


class TestGridCLI(unittest.TestCase):
    def _make_sample_png(self, path: Path) -> None:
        img = Image.new("RGBA", (4, 4), (0, 0, 0, 0))
        px = img.load()
        px[1, 1] = (255, 0, 0, 255)
        px[2, 1] = (255, 0, 0, 255)
        px[1, 2] = (0, 255, 0, 255)
        px[2, 2] = (0, 0, 255, 255)
        img.save(path, format="PNG")

    def test_read_and_patch_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "sprite.png"
            out = Path(tmp) / "patched.png"
            self._make_sample_png(src)

            data = read_grid(str(src))
            self.assertEqual(data["width"], 4)
            self.assertEqual(data["height"], 4)
            self.assertEqual(len(data["rows"]), 4)
            self.assertEqual(data["rows"][0], "....")

            # Change pixel (2, 2) from blue to red
            red_sym = [k for k, v in data["legend"].items() if v == "#ff0000"][0]
            new_rows = list(data["rows"])
            row2 = list(new_rows[2])
            row2[2] = red_sym
            new_rows[2] = "".join(row2)

            res = patch_grid(str(src), new_rows, data["legend"], str(out))
            self.assertTrue(res["ok"])
            self.assertEqual(res["pixels_changed"], 1)

            patched_img = Image.open(out).convert("RGBA")
            self.assertEqual(patched_img.getpixel((2, 2)), (255, 0, 0, 255))
            self.assertEqual(patched_img.getpixel((1, 2)), (0, 255, 0, 255))

    def test_region_read_and_cli_patch_with_saved_palette(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "sprite.png"
            pal = Path(tmp) / "pal.json"
            grid_txt = Path(tmp) / "patch.txt"
            out = Path(tmp) / "out.png"
            self._make_sample_png(src)

            rc = main(["grid", "read", str(src), "--region", "1,1,2,2", "--save-palette", str(pal), "--json"])
            self.assertEqual(rc, 0)
            self.assertTrue(pal.exists())

            pal_data = json.loads(pal.read_text(encoding="utf-8"))
            self.assertIn("legend", pal_data)
            red_sym = [k for k, v in pal_data["legend"].items() if v == "#ff0000"][0]

            # Patch only (1,1,2,2) using keep_char '_'
            grid_txt.write_text(f"_{red_sym}\n{red_sym}_\n", encoding="utf-8")
            rc2 = main([
                "grid", "patch", str(src),
                "-o", str(out),
                "--region", "1,1,2,2",
                "--palette-file", str(pal),
                "--grid-file", str(grid_txt),
                "--keep-char", "_",
                "--json",
            ])
            self.assertEqual(rc2, 0)

            out_img = Image.open(out).convert("RGBA")
            self.assertEqual(out_img.getpixel((1, 1)), (255, 0, 0, 255))
            self.assertEqual(out_img.getpixel((1, 2)), (255, 0, 0, 255))
            self.assertEqual(out_img.getpixel((2, 2)), (0, 0, 255, 255))


if __name__ == "__main__":
    unittest.main()
