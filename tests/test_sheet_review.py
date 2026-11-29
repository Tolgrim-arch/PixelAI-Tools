"""Unit tests for pixelai sheet GIF unpacking, --loop-seam, --compare-1x, and --plain-bg."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.exporter import export_gif, export_png


class TestSheetReview(unittest.TestCase):
    def test_sheet_gif_loop_seam_and_compare_1x(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gif_path = Path(tmp) / "loop.gif"
            out_path = Path(tmp) / "review.png"
            frames = []
            for i in range(4):
                c = Canvas(16, 16)
                c.draw_rect(2 + i * 2, 6, 4, 4, (80, 200, 120, 255), filled=True)
                frames.append(c)
            export_gif(frames, gif_path, fps=8)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main([
                    "sheet",
                    str(gif_path),
                    "-o",
                    str(out_path),
                    "--loop-seam",
                    "--compare-1x",
                    "--plain-bg",
                    "#202028",
                    "--scale",
                    "4",
                    "--json",
                ])
            self.assertEqual(rc, 0)
            self.assertTrue(out_path.exists())
            data = json.loads(buf.getvalue())
            # 4 frames + 2 seam cells (LAST, FIRST) + 1 prepended 1x cell = 7 items
            self.assertEqual(data["count"], 7)
            self.assertTrue(data["loop_seam"])
            self.assertTrue(data["compare_1x"])

    def test_sheet_compare_1x_single_png(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            png_path = Path(tmp) / "icon.png"
            out_path = Path(tmp) / "icon_sheet.png"
            c = Canvas(16, 16)
            c.draw_rect(4, 4, 8, 8, (240, 180, 60, 255), filled=True)
            export_png(c, png_path)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["sheet", str(png_path), "-o", str(out_path), "--compare-1x", "--scale", "4", "--json"])
            self.assertEqual(rc, 0)
            data = json.loads(buf.getvalue())
            self.assertEqual(data["count"], 2)


if __name__ == "__main__":
    unittest.main()
