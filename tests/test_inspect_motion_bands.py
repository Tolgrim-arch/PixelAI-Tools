"""Unit tests for inspect regional motion-speed bands and loop-seam diagnostics."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.exporter import export_gif
from pixelai.inspect_tool import analyze_image_file, band_motion_metrics


class TestInspectMotionBands(unittest.TestCase):
    def test_band_motion_metrics_detects_boiling_band(self) -> None:
        frames: list[Canvas] = []
        for idx in range(4):
            c = Canvas(16, 16, fill=(20, 30, 50, 255))
            # Top half stays static; bottom half alternates color every frame (100% change -> boiling)
            col = (200, 50, 50, 255) if idx % 2 == 0 else (50, 200, 50, 255)
            c.draw_rect(0, 8, 16, 8, col, filled=True)
            frames.append(c)

        metrics = band_motion_metrics(frames, [("sky", 0, 8), ("water", 8, 16)])
        self.assertEqual(len(metrics), 2)
        self.assertEqual(metrics[0]["name"], "sky")
        self.assertEqual(metrics[0]["avg_delta"], 0.0)
        self.assertFalse(metrics[0]["boiling"])
        self.assertEqual(metrics[1]["name"], "water")
        self.assertEqual(metrics[1]["avg_delta"], 1.0)
        self.assertTrue(metrics[1]["boiling"])

    def test_cli_inspect_bands_and_loop_seam(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gif_path = Path(tmp) / "anim.gif"
            frames: list[Canvas] = []
            for idx in range(4):
                c = Canvas(16, 16, fill=(10, 10, 14, 255))
                # Moving 2x2 dot in lower half
                c.draw_rect(2 + idx * 3, 10, 2, 2, (240, 200, 80, 255), filled=True)
                frames.append(c)
            export_gif(frames, gif_path, fps=8)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["inspect", str(gif_path), "--band", "top=0:8", "--band", "bot=8:16"])
            self.assertEqual(rc, 0)
            data = json.loads(buf.getvalue())
            self.assertIn("loop_seam_delta", data)
            self.assertIn("motion_bands", data)
            self.assertEqual(len(data["motion_bands"]), 2)
            self.assertEqual(data["motion_bands"][0]["avg_delta"], 0.0)
            self.assertGreater(data["motion_bands"][1]["avg_delta"], 0.0)

            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = main(["inspect", str(gif_path), "--bands", "2"])
            self.assertEqual(rc2, 0)
            data2 = json.loads(buf2.getvalue())
            self.assertEqual(len(data2["motion_bands"]), 2)


if __name__ == "__main__":
    unittest.main()
