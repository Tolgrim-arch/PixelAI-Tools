"""Tests for the `pixelai unpack` CLI subcommand (GIF & spritesheet unpacking)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pixelai.canvas import Canvas
from pixelai.compose import pack_frames
from pixelai.exporter import export_gif, export_png


class TestUnpackCli(unittest.TestCase):
    def test_unpack_gif(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gif_path = root / "anim.gif"
            out_dir = root / "frames"
            meta_path = root / "frames.json"

            frames = []
            for i in range(4):
                c = Canvas(12, 12)
                c.set_pixel(2 + i, 5, (220, 120, 60, 255))
                frames.append(c)
            export_gif(frames, gif_path, durations_ms=[80, 100, 120, 80])

            proc = subprocess.run(
                [
                    sys.executable, "-m", "pixelai", "unpack", str(gif_path),
                    "-o", str(out_dir), "--meta", str(meta_path), "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["frames"], 4)
            self.assertEqual(data["width"], 12)
            self.assertEqual(data["height"], 12)
            self.assertEqual(len(list(out_dir.glob("frame_*.png"))), 4)
            self.assertTrue(meta_path.exists())

    def test_unpack_spritesheet_with_skip_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sheet_path = root / "sheet.png"
            out_dir = root / "sliced"

            f1 = Canvas(8, 8)
            f1.set_pixel(2, 2, (255, 0, 0, 255))
            f2 = Canvas(8, 8)
            f2.set_pixel(4, 4, (0, 255, 0, 255))
            f3 = Canvas(8, 8)
            f3.set_pixel(6, 6, (0, 0, 255, 255))
            sheet, _ = pack_frames([f1, f2, f3], cols=2, pad=2)
            export_png(sheet, sheet_path)

            proc = subprocess.run(
                [
                    sys.executable, "-m", "pixelai", "unpack", str(sheet_path),
                    "-o", str(out_dir), "--cell", "8x8", "--pad", "2", "--skip-empty", "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["frames"], 3)
            self.assertEqual(data["width"], 8)
            self.assertEqual(data["height"], 8)


if __name__ == "__main__":
    unittest.main()
