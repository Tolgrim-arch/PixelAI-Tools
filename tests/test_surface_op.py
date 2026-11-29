"""Tests for the general-purpose procedural heightfield surface op."""

from __future__ import annotations

import unittest

from pixelai.runner import run_frames, run_spec


class TestSurfaceOp(unittest.TestCase):
    def test_surface_modes_render_cleanly(self) -> None:
        for mode in ("fbm", "voronoi", "ridges", "dunes", "water", "terrace", "rock"):
            with self.subTest(mode=mode):
                canvas = run_spec(
                    {
                        "width": 32,
                        "height": 32,
                        "ops": [
                            {
                                "op": "surface",
                                "mode": mode,
                                "scale": 0.1,
                                "relief": 2.4,
                                "seed": 42,
                            }
                        ],
                    }
                )
                self.assertFalse(canvas.warnings)
                self.assertTrue(all(px[3] == 255 for px in canvas.pixels))
                self.assertGreaterEqual(len(set(canvas.pixels)), 2)

    def test_surface_top_colors_and_water_animation(self) -> None:
        frames, _ = run_frames(
            {
                "width": 32,
                "height": 24,
                "frame_count": 4,
                "ops": [
                    {
                        "op": "surface",
                        "mode": "water",
                        "speed": 1.0,
                        "colors": ["#102048", "#1d4278", "#3472a8", "#6cb2d8"],
                        "top_colors": ["#d8f0ff", "#ffffff"],
                        "top_threshold": 0.65,
                    }
                ],
            }
        )
        self.assertEqual(len(frames), 4)
        self.assertNotEqual(frames[0].pixels, frames[1].pixels)
        has_foam = any(
            px in ((0xD8, 0xF0, 0xFF, 255), (0xFF, 0xFF, 0xFF, 255))
            for px in frames[0].pixels
        )
        self.assertTrue(has_foam)

    def test_surface_rock_mode_with_moss_and_ao(self) -> None:
        canvas = run_spec(
            {
                "width": 40,
                "height": 32,
                "ops": [
                    {
                        "op": "surface",
                        "mode": "rock",
                        "sx": 16,
                        "sy": 10,
                        "crack": 0.14,
                        "ao": 0.6,
                        "colors": ["#23262e", "#3d424f", "#646c7d", "#949eae"],
                        "top_colors": ["#3c6e3b", "#6aa84f"],
                        "top_threshold": 0.55,
                        "seed": 7,
                    }
                ],
            }
        )
        self.assertFalse(canvas.warnings)
        self.assertGreaterEqual(len(set(canvas.pixels)), 3)


if __name__ == "__main__":
    unittest.main()
