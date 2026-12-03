import unittest

from pixelai.canvas import WrapCanvas
from pixelai.scene_ops import tile_2d, tile_x


class TestSeamlessTiling(unittest.TestCase):
    def test_wrap_canvas_horizontal_wrapping(self):
        c = WrapCanvas(16, 8)
        red = (255, 0, 0, 255)
        blue = (0, 0, 255, 255)

        c.set_pixel(-1, 3, red)
        self.assertEqual(c.get_pixel(15, 3), red)
        self.assertEqual(c.get_pixel(-1, 3), red)
        self.assertEqual(c.get_pixel(31, 3), red)

        # Drawing a rect across the right edge wraps seamlessly to the left edge
        c.draw_rect(14, 1, 4, 2, blue, filled=True)
        self.assertEqual(c.get_pixel(14, 1), blue)
        self.assertEqual(c.get_pixel(15, 1), blue)
        self.assertEqual(c.get_pixel(0, 1), blue)
        self.assertEqual(c.get_pixel(1, 1), blue)
        # Vertical out-of-bounds still clips safely
        self.assertEqual(c.get_pixel(0, -1), (0, 0, 0, 0))
        self.assertEqual(c.get_pixel(0, 8), (0, 0, 0, 0))

    def test_tile_x_periodicity_and_seam_continuity(self):
        fn = lambda x: x * 0.1 + 3.0
        period = 64.0
        # Exact periodicity
        for x in [0.0, 5.5, 42.0, 63.9]:
            self.assertAlmostEqual(
                tile_x(fn, x, period, margin=16.0),
                tile_x(fn, x + period, period, margin=16.0),
                places=6,
            )
        # Smooth continuity across seam x = period - eps -> x = 0
        left = tile_x(fn, period - 1e-4, period, margin=16.0)
        right = tile_x(fn, 0.0, period, margin=16.0)
        self.assertAlmostEqual(left, right, places=3)

    def test_tile_2d_horizontal_periodicity(self):
        fn2 = lambda x, y: (x * 0.25) - (y * 0.1)
        wrapped = tile_2d(fn2, period=32.0, margin=8.0)
        self.assertAlmostEqual(wrapped(3.0, 7.0), wrapped(35.0, 7.0), places=6)
        self.assertAlmostEqual(wrapped(31.9999, 7.0), wrapped(0.0, 7.0), places=3)


if __name__ == "__main__":
    unittest.main()
