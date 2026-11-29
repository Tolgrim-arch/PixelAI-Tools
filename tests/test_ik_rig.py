import math
import unittest

from pixelai.bone_rig import BoneRig, solve_ik
from pixelai.canvas import Canvas


class TestInverseKinematics(unittest.TestCase):
    def test_solve_ik_exact_reach(self):
        hx, hy = 10.0, 10.0
        fx, fy = 22.0, 18.0
        l1, l2 = 10.0, 10.0
        jx_pos, jy_pos = solve_ik(hx, hy, fx, fy, l1, l2, bend_dir=1.0)
        jx_neg, jy_neg = solve_ik(hx, hy, fx, fy, l1, l2, bend_dir=-1.0)

        self.assertAlmostEqual(math.hypot(jx_pos - hx, jy_pos - hy), l1, places=4)
        self.assertAlmostEqual(math.hypot(fx - jx_pos, fy - jy_pos), l2, places=4)
        self.assertAlmostEqual(math.hypot(jx_neg - hx, jy_neg - hy), l1, places=4)
        self.assertAlmostEqual(math.hypot(fx - jx_neg, fy - jy_neg), l2, places=4)
        # Opposite bend directions produce distinct knee/elbow positions.
        self.assertGreater(math.hypot(jx_pos - jx_neg, jy_pos - jy_neg), 1.0)

    def test_solve_ik_clamps_unreachable_and_degenerate(self):
        # Target beyond max reach
        jx, jy = solve_ik(0.0, 0.0, 100.0, 0.0, 5.0, 5.0, bend_dir=1.0)
        self.assertAlmostEqual(math.hypot(jx, jy), 5.0, places=3)
        self.assertGreater(jx, 4.9)

        # Zero-distance target
        jx0, jy0 = solve_ik(4.0, 4.0, 4.0, 4.0, 6.0, 6.0, bend_dir=1.0)
        self.assertTrue(math.isfinite(jx0) and math.isfinite(jy0))
        self.assertAlmostEqual(math.hypot(jx0 - 4.0, jy0 - 4.0), 6.0, places=3)

    def test_bone_rig_ik_target_lands_end_effector(self):
        sprite = Canvas(48, 48)
        sprite.draw_rect(14, 8, 20, 32, (180, 120, 90, 255), filled=True)
        rig = BoneRig(sprite)
        rig.add_bone("torso", None, 24, 12, 24, 22)
        rig.add_bone("thigh", "torso", 24, 22, 24, 32)
        rig.add_bone("shin", "thigh", 24, 32, 24, 42)
        rig.bind()

        # Rotate torso slightly and plant foot at (32, 36)
        tx, ty = 32.0, 36.0
        pose = {
            "torso": 0.2,
            "ik": [{"upper": "thigh", "lower": "shin", "target": [tx, ty], "dir": 1.0}],
        }
        xforms = rig._world_transforms(pose)
        # shin is index 2 -> (wx, wy, wa, ewx, ewy, sx, sy)
        _, _, _, ewx, ewy, _, _ = xforms[2]
        self.assertAlmostEqual(ewx, tx, places=2)
        self.assertAlmostEqual(ewy, ty, places=2)

        # Render should succeed without error
        out = Canvas(48, 48)
        rig.draw(out, pose=pose, draw_bones=True)
        self.assertGreater(sum(1 for p in out.pixels if p[3] > 0), 0)

    def test_bone_color_lookup(self):
        sprite = Canvas(16, 16)
        rig = BoneRig(sprite)
        rig.add_bone("root", None, 8, 8, 8, 12)
        col = rig.bone_color("root")
        self.assertEqual(len(col), 4)
        self.assertEqual(col[3], 255)


if __name__ == "__main__":
    unittest.main()
