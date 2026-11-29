import unittest

from pixelai.runner import run_spec
from pixelai.schema import OP_SPECS, lint_op_fields


class TestLimbOp(unittest.TestCase):
    def test_limb_schema_and_validation(self):
        self.assertIn("limb", OP_SPECS)
        op = {"op": "limb", "x0": 24, "y0": 42, "x1": 24, "y1": 8, "w0": 5.0, "w1": 1.5}
        warnings = lint_op_fields(op)
        self.assertEqual(warnings, [])

    def test_limb_tapers_and_shades_cylindrically(self):
        spec = {
            "width": 48,
            "height": 48,
            "style": "lineless",
            "ops": [
                {
                    "op": "limb",
                    "x0": 24,
                    "y0": 40,
                    "x1": 24,
                    "y1": 10,
                    "w0": 6.0,
                    "w1": 1.5,
                    "colors": ["#201410", "#503020", "#8c5838", "#c88c60"],
                    "light_dir": [-1, 0],
                }
            ],
        }
        canvas = run_spec(spec)
        # Count opaque pixels near base (y=38) vs near tip (y=12)
        base_width = sum(1 for x in range(48) if canvas.get_pixel(x, 38)[3] > 0)
        tip_width = sum(1 for x in range(48) if canvas.get_pixel(x, 12)[3] > 0)
        self.assertGreater(base_width, tip_width)
        self.assertGreaterEqual(base_width, 9)
        self.assertLessEqual(tip_width, 5)

        # Left side (x=20) should be brighter than right side (x=28) with light_dir=[-1, 0]
        left_px = canvas.get_pixel(20, 36)
        right_px = canvas.get_pixel(28, 36)
        self.assertGreater(left_px[0] + left_px[1] + left_px[2], right_px[0] + right_px[1] + right_px[2])


if __name__ == "__main__":
    unittest.main()
