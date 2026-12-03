import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.exporter import export_gif, export_png


class TestSheetEnhancements(unittest.TestCase):
    def test_sheet_ref_sample_consecutive_and_loop_seam(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ref_path = root / "ref.png"
            gif_path = root / "anim.gif"
            out_path = root / "review.png"

            ref = Canvas(16, 16)
            ref.draw_rect(2, 2, 12, 12, (200, 80, 60, 255))
            export_png(ref, ref_path)

            frames = []
            for i in range(12):
                c = Canvas(16, 16)
                c.draw_rect(2 + (i % 4), 4, 8, 8, (80, 140 + i * 5, 200, 255))
                frames.append(c)
            export_gif(frames, gif_path)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main([
                    "sheet",
                    str(gif_path),
                    "-o",
                    str(out_path),
                    "--ref",
                    str(ref_path),
                    "--sample",
                    "4",
                    "--consecutive",
                    "3",
                    "--loop-seam",
                    "--scale",
                    "2",
                    "--json",
                ])
            self.assertEqual(rc, 0)
            self.assertTrue(out_path.exists())
            payload = json.loads(buf.getvalue())
            # 1 (REF) + 4 (sampled) + 3 (consecutive) + 2 (LAST, FIRST) = 10 items
            self.assertEqual(payload["count"], 10)
            self.assertEqual(payload["sample"], 4)
            self.assertEqual(payload["consecutive"], 3)
            self.assertEqual(payload["ref"], str(ref_path))
            self.assertTrue(payload["loop_seam"])


if __name__ == "__main__":
    unittest.main()
