"""End-to-end CLI tests for `pixelai normalize`."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from tests.test_grid_detect import _make_synthetic_pixel_art


class TestNormalizeCli(unittest.TestCase):
    def test_single_image_normalize_overlay_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            native = _make_synthetic_pixel_art(24, 24, seed=11)
            src = td / "upscaled.png"
            out = td / "native.png"
            ov = td / "overlay.png"
            native.resize((24 * 6, 24 * 6), Image.Resampling.BILINEAR).save(src)

            proc = subprocess.run(
                [
                    sys.executable, "-m", "pixelai", "normalize",
                    str(src), "-o", str(out), "--overlay", str(ov),
                    "--dark-stroke", "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(proc.stdout)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["cols"], 24)
            self.assertEqual(payload["rows"], 24)
            self.assertTrue(out.exists())
            self.assertTrue(ov.exists())
            with Image.open(out) as im_out:
                self.assertEqual(im_out.size, (24, 24))
            with Image.open(ov) as im_ov:
                self.assertEqual(im_ov.size, (144, 144))

    def test_batch_folder_and_scale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            in_dir = td / "in"
            out_dir = td / "out"
            in_dir.mkdir()
            for idx in (1, 2):
                native = _make_synthetic_pixel_art(20, 20, seed=idx + 20)
                native.resize((100, 100), Image.Resampling.NEAREST).save(in_dir / f"s{idx}.png")

            proc = subprocess.run(
                [
                    sys.executable, "-m", "pixelai", "normalize",
                    str(in_dir), "-o", str(out_dir), "--scale", "2", "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(proc.stdout)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["count"], 2)
            for idx in (1, 2):
                out_file = out_dir / f"s{idx}_native.png"
                self.assertTrue(out_file.exists())
                with Image.open(out_file) as im_out:
                    self.assertEqual(im_out.size, (40, 40))

    def test_extract_palette_and_color_mode_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            native = _make_synthetic_pixel_art(16, 16, seed=33)
            src = td / "ref.png"
            out = td / "ref_native.png"
            pal = td / "ref_palette.json"
            native.resize((16 * 5, 16 * 5), Image.Resampling.NEAREST).save(src)

            proc = subprocess.run(
                [
                    sys.executable, "-m", "pixelai", "normalize",
                    str(src), "-o", str(out),
                    "--extract-palette", str(pal),
                    "--color-mode", "center",
                    "--no-snap-cuts",
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(proc.stdout)
            self.assertTrue(payload["ok"])
            self.assertFalse(payload["snap_cuts"])
            self.assertEqual(payload["color_mode"], "center")
            self.assertTrue(pal.exists())
            pal_json = json.loads(pal.read_text(encoding="utf-8"))
            self.assertGreaterEqual(pal_json["count"], 2)
            self.assertEqual(len(pal_json["colors"]), pal_json["count"])
            self.assertTrue(all(c.startswith("#") and len(c) == 7 for c in pal_json["colors"]))

    def test_trim_and_step_bounds_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            # Build a 20x20 transparent canvas with a 12x12 sprite centered inside, upscaled 4x
            canvas = Image.new("RGBA", (20, 20), (0, 0, 0, 0))
            sprite = _make_synthetic_pixel_art(12, 12, seed=41).convert("RGBA")
            canvas.paste(sprite, (4, 4))
            src = td / "padded.png"
            out = td / "trimmed.png"
            canvas.resize((80, 80), Image.Resampling.NEAREST).save(src)

            proc = subprocess.run(
                [
                    sys.executable, "-m", "pixelai", "normalize",
                    str(src), "-o", str(out),
                    "--min-step", "3",
                    "--max-step", "8",
                    "--trim",
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(proc.stdout)
            self.assertTrue(payload["ok"])
            self.assertTrue(payload["trimmed"])
            with Image.open(out) as trimmed_im:
                self.assertEqual(trimmed_im.size, (12, 12))

    def test_pixel_size_is_an_alias_for_manual_step(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            src = td / "source.png"
            out = td / "native.png"
            Image.new("RGBA", (12, 8), (255, 0, 0, 255)).save(src)

            proc = subprocess.run(
                [
                    sys.executable, "-m", "pixelai", "normalize",
                    str(src), "--pixel-size", "2", "-o", str(out), "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["step_x"], 2.0)
            self.assertEqual(payload["step_y"], 2.0)
            self.assertEqual(payload["cols"], 6)
            self.assertEqual(payload["rows"], 4)
            self.assertTrue(out.exists())


if __name__ == "__main__":
    unittest.main()
