from __future__ import annotations

import unittest

from pixelai.canvas import Canvas
from pixelai.runner import run_frames
from pixelai.scene_ops import blit_scaled, wrap_blit


class TestParallaxAndField(unittest.TestCase):
    def test_wrap_blit_and_blit_scaled_subpixel(self) -> None:
        src = Canvas(4, 2)
        red = (220, 40, 40, 255)
        blue = (40, 80, 220, 255)
        src.set_pixel(0, 0, red)
        src.set_pixel(2, 0, blue)

        dst = Canvas(8, 2)
        wrap_blit(dst, src, shift_x=1, y_offset=0)
        self.assertEqual(dst.get_pixel(1, 0), red)
        self.assertEqual(dst.get_pixel(5, 0), red)
        self.assertEqual(dst.get_pixel(3, 0), blue)

        # Sub-pixel shift at scale=2: shift_x=0.5 moves by 1 destination pixel
        dst_s = Canvas(16, 4)
        blit_scaled(dst_s, src, shift_x=0.5, scale=2, y_offset=0)
        self.assertEqual(dst_s.get_pixel(1, 0), red)
        self.assertEqual(dst_s.get_pixel(2, 0), red)
        self.assertEqual(dst_s.get_pixel(1, 1), red)

    def test_field_op_modes_and_parallax_blit_spec(self) -> None:
        for mode in ("radial", "linear", "wave", "rings", "fbm", "voronoi"):
            spec = {
                "width": 24,
                "height": 24,
                "style": "lineless",
                "ops": [{"op": "field", "mode": mode}],
            }
            frames, _ = run_frames(spec)
            unique = {px for px in frames[0].pixels if px[3] > 0}
            self.assertGreaterEqual(len(unique), 2, f"field mode {mode} produced too few colors")

        parallax_spec = {
            "width": 32,
            "height": 16,
            "style": "lineless",
            "defs": {
                "strip": {
                    "width": 8,
                    "height": 4,
                    "ops": [{"op": "rect", "x": 0, "y": 0, "w": 3, "h": 4, "color": "#44aa66"}],
                }
            },
            "frames": [
                {"ops": [{"op": "parallax_blit", "def": "strip", "speed_x": 0.5, "scale": 2, "y": 4}]},
                {"ops": [{"op": "parallax_blit", "def": "strip", "speed_x": 0.5, "scale": 2, "y": 4}]},
            ],
        }
        frames, _ = run_frames(parallax_spec)
        self.assertEqual(len(frames), 2)
        self.assertNotEqual(frames[0].pixels, frames[1].pixels)


if __name__ == "__main__":
    unittest.main()
