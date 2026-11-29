import unittest

from pixelai.runner import run_spec
from pixelai.schema import OP_SPECS, lint_op_fields


class TestIkLimbOp(unittest.TestCase):
    def test_ik_limb_schema_and_validation(self):
        self.assertIn("ik_limb", OP_SPECS)
        op = {"op": "ik_limb", "hx": 24, "hy": 12, "fx": 24, "fy": 40, "l1": 18, "l2": 18, "dir": 1}
        self.assertEqual(lint_op_fields(op), [])

    def test_ik_limb_bend_direction_flips_knee_side(self):
        base_op = {
            "op": "ik_limb",
            "hx": 24,
            "hy": 10,
            "fx": 24,
            "fy": 38,
            "l1": 18,
            "l2": 18,
            "w0": 3.0,
            "w1": 1.5,
            "colors": ["#281c18", "#5c4034", "#9c7460"],
        }
        c_pos = run_spec({"width": 48, "height": 48, "style": "lineless", "ops": [{**base_op, "dir": 1}]})
        c_neg = run_spec({"width": 48, "height": 48, "style": "lineless", "ops": [{**base_op, "dir": -1}]})

        # Compute horizontal center of mass at mid-height (y=24)
        xs_pos = [x for x in range(48) if c_pos.get_pixel(x, 24)[3] > 0]
        xs_neg = [x for x in range(48) if c_neg.get_pixel(x, 24)[3] > 0]
        self.assertTrue(xs_pos)
        self.assertTrue(xs_neg)
        mean_pos = sum(xs_pos) / len(xs_pos)
        mean_neg = sum(xs_neg) / len(xs_neg)
        # Opposite bend directions must bend to opposite sides of x=24
        self.assertGreater(abs(mean_pos - mean_neg), 10.0)
        self.assertNotEqual(mean_pos > 24.0, mean_neg > 24.0)


if __name__ == "__main__":
    unittest.main()
