import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.exporter import export_png


class TestOutlineCompare(unittest.TestCase):
    def test_filter_compare_outlines_generates_3up_sheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src_path = root / "clover.png"
            out_path = root / "filtered.png"
            cmp_path = root / "compare.png"

            c = Canvas(20, 20)
            c.draw_circle(10, 10, 6, (70, 155, 78, 255))
            export_png(c, src_path)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main([
                    "filter",
                    str(src_path),
                    "-o",
                    str(out_path),
                    "--compare-outlines",
                    str(cmp_path),
                    "--json",
                ])
            self.assertEqual(rc, 0)
            self.assertTrue(out_path.exists())
            self.assertTrue(cmp_path.exists())
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["compare_outlines"], str(cmp_path))

            with Image.open(cmp_path) as img:
                # 3 columns wide -> width must be significantly larger than height
                self.assertGreater(img.width, img.height * 2)


if __name__ == "__main__":
    unittest.main()
