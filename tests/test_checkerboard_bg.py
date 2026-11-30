"""Unit tests for 2-color checkerboard background auto-detection in remove_bg."""

import unittest

from pixelai.canvas import Canvas
from pixelai.pixelate import remove_bg


class TestCheckerboardRemoveBg(unittest.TestCase):
    def test_removes_two_tone_checkerboard_preserving_sprite(self) -> None:
        w, h = 16, 16
        c = Canvas(w, h)
        light = (192, 192, 192, 255)
        dark = (128, 128, 128, 255)
        sprite = (220, 40, 40, 255)

        for y in range(h):
            for x in range(w):
                # 4x4 checkerboard pattern
                is_light = ((x // 4) + (y // 4)) % 2 == 0
                c.pixels[y * w + x] = light if is_light else dark

        # Draw a 6x6 red sprite in the center
        for y in range(5, 11):
            for x in range(5, 11):
                c.pixels[y * w + x] = sprite

        cleaned = remove_bg(c, tol=20.0, flood=True)

        # All border pixels must be transparent
        self.assertEqual(cleaned.pixels[0][3], 0)
        self.assertEqual(cleaned.pixels[4][3], 0)
        self.assertEqual(cleaned.pixels[(h - 1) * w + (w - 1)][3], 0)

        # Center sprite must remain intact (36 opaque pixels)
        opaque = sum(1 for px in cleaned.pixels if px[3] > 0)
        self.assertEqual(opaque, 36)


if __name__ == "__main__":
    unittest.main()
