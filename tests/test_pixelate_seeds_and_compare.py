"""Unit tests for pixelai pixelate --bg-seeds and --compare-outlines."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.exporter import export_png
from pixelai.inspect_tool import load_png_as_canvas


class TestPixelateSeedsAndCompare(unittest.TestCase):
    def test_bg_seeds_removes_interior_hole_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src_path = Path(tmp) / "ring.png"
            out_path = Path(tmp) / "out.png"
            cmp_path = Path(tmp) / "compare.png"

            # White background with a solid green hollow square (donut) containing a white hole at (8,8)
            c = Canvas(16, 16, fill=(255, 255, 255, 255))
            c.draw_rect(3, 3, 10, 10, (40, 180, 60, 255), filled=True)
            c.draw_rect(6, 6, 4, 4, (255, 255, 255, 255), filled=True)
            export_png(c, src_path)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main([
                    "pixelate",
                    str(src_path),
                    "-o",
                    str(out_path),
                    "--remove-bg",
                    "--bg-seeds",
                    "7,7",
                    "--compare-outlines",
                    str(cmp_path),
                    "--json",
                ])
            self.assertEqual(rc, 0)
            self.assertTrue(out_path.exists())
            self.assertTrue(cmp_path.exists())
            data = json.loads(buf.getvalue())
            self.assertEqual(data["compare_outlines"], str(cmp_path))

            res = load_png_as_canvas(out_path)
            # Outer corner and interior hole should both be transparent
            self.assertEqual(res.get_pixel(0, 0)[3], 0)
            self.assertEqual(res.get_pixel(7, 7)[3], 0)
            # Green ring pixel should remain opaque
            self.assertEqual(res.get_pixel(4, 4)[3], 255)


if __name__ == "__main__":
    unittest.main()
