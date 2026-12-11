"""Tests for pixelai bend --poses multi-frame keyframes and post-bend polish flags."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from pixelai import cli, exporter
from pixelai.canvas import Canvas


class TestBendPosesAndPostpasses(unittest.TestCase):
    def _make_ribbon(self, tmp_dir: Path) -> Path:
        src = Canvas(32, 16)
        src.draw_rect(4, 6, 24, 4, (80, 200, 120, 255), filled=True)
        path = tmp_dir / "ribbon.png"
        exporter.export_png(src, path)
        return path

    def test_bend_custom_poses_array_and_file(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            src_path = self._make_ribbon(tmp)
            poses = [
                [[4, 8], [16, 6], [28, 8]],
                [[4, 8], [16, 10], [28, 6]],
                [[4, 8], [16, 8], [28, 10]],
            ]
            poses_file = tmp / "poses.json"
            poses_file.write_text(json.dumps(poses), encoding="utf-8")

            out_gif = tmp / "custom_poses.gif"
            rc = cli.main(
                [
                    "bend",
                    str(src_path),
                    "--rest",
                    "[[4,8],[16,8],[28,8]]",
                    "--poses",
                    str(poses_file),
                    "-o",
                    str(out_gif),
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue(out_gif.exists())
            with Image.open(out_gif) as im:
                self.assertEqual(getattr(im, "n_frames", 1), 3)
                self.assertEqual(im.size, (32, 16))

    def test_bend_postpasses_cleanup_smooth_outline_selout_flip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            src_path = self._make_ribbon(tmp)
            out_plain = tmp / "plain.png"
            out_polished = tmp / "polished.png"

            rc1 = cli.main(
                [
                    "bend",
                    str(src_path),
                    "--rest",
                    "[[4,8],[16,8],[28,8]]",
                    "--pose",
                    "[[4,8],[16,5],[28,9]]",
                    "-o",
                    str(out_plain),
                ]
            )
            self.assertEqual(rc1, 0)

            rc2 = cli.main(
                [
                    "bend",
                    str(src_path),
                    "--rest",
                    "[[4,8],[16,8],[28,8]]",
                    "--pose",
                    "[[4,8],[16,5],[28,9]]",
                    "--cleanup",
                    "--smooth-edge",
                    "--outline",
                    "#1a1218",
                    "--selout",
                    "--flip",
                    "--draw-spine",
                    "-o",
                    str(out_polished),
                ]
            )
            self.assertEqual(rc2, 0)
            self.assertTrue(out_polished.exists())

            with Image.open(out_plain).convert("RGBA") as im1, Image.open(out_polished).convert("RGBA") as im2:
                self.assertEqual(im1.size, im2.size)
                # Outline + selout + flip should add opaque pixels and differ from plain
                opaque1 = im1.width * im1.height - im1.getchannel("A").histogram()[0]
                opaque2 = im2.width * im2.height - im2.getchannel("A").histogram()[0]
                self.assertGreater(opaque2, opaque1)


if __name__ == "__main__":
    unittest.main()
