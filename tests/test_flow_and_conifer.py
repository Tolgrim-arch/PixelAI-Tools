from __future__ import annotations

import unittest

from pixelai.runner import run_frames


class TestFlowAndConifer(unittest.TestCase):
    def test_conifer_op_renders_and_supports_haze_and_wind(self) -> None:
        spec = {
            "width": 64,
            "height": 64,
            "style": "lineless",
            "ops": [
                {"op": "conifer", "x": 32, "base": 60, "height": 46, "rx": 14, "wind": 1.5, "haze": 0.25},
            ],
        }
        frames, _ = run_frames(spec)
        self.assertEqual(len(frames), 1)
        opaque = sum(1 for px in frames[0].pixels if px[3] > 0)
        self.assertGreater(opaque, 200)

    def test_flow_op_presets_animate_across_frames(self) -> None:
        for preset in ("waterfall", "steam", "aura", "geyser"):
            spec = {
                "width": 48,
                "height": 64,
                "style": "lineless",
                "frames": [
                    {"ops": [{"op": "flow", "preset": preset, "x": 24, "ground": 60, "height": 44, "width": 12}]},
                    {"ops": [{"op": "flow", "preset": preset, "x": 24, "ground": 60, "height": 44, "width": 12}]},
                    {"ops": [{"op": "flow", "preset": preset, "x": 24, "ground": 60, "height": 44, "width": 12}]},
                ],
            }
            frames, _ = run_frames(spec)
            self.assertEqual(len(frames), 3)
            opaque0 = sum(1 for px in frames[0].pixels if px[3] > 0)
            self.assertGreater(opaque0, 50, f"preset {preset} rendered too few pixels")
            self.assertNotEqual(frames[0].pixels, frames[1].pixels, f"preset {preset} did not animate")


if __name__ == "__main__":
    unittest.main()
