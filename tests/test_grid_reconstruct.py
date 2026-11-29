"""Unit tests for two-stage pixel grid reconstruction and overlay rendering."""

from __future__ import annotations

import unittest

from PIL import Image

from pixelai.grid_detect import GridDetectionResult, detect_grid
from pixelai.grid_reconstruct import render_grid_overlay, two_stage_reconstruct


class TestGridReconstruct(unittest.TestCase):
    def test_two_stage_preserves_rare_highlight_color(self) -> None:
        # 16x16 sprite with a single rare bright gold highlight pixel
        native = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        px = native.load()
        for y in range(2, 14):
            for x in range(2, 14):
                px[x, y] = (40, 120, 80, 255)
        rare_gold = (255, 232, 84, 255)
        px[7, 7] = rare_gold

        up = native.resize((16 * 6, 16 * 6), Image.Resampling.NEAREST)
        grid = GridDetectionResult(
            step_x=6.0, step_y=6.0, cols=16, rows=16,
            offset_x=0.0, offset_y=0.0, consensus="forced", confidence="high",
        )
        rec = two_stage_reconstruct(up, grid, k_colors=6, palette_snap=False)
        self.assertEqual(rec.size, (16, 16))
        # Rare highlight preserved accurately
        r, g, b, a = rec.getpixel((7, 7))
        self.assertEqual(a, 255)
        self.assertAlmostEqual(r, rare_gold[0], delta=2)
        self.assertAlmostEqual(g, rare_gold[1], delta=2)
        self.assertAlmostEqual(b, rare_gold[2], delta=2)
        # Transparent border stays transparent
        self.assertEqual(rec.getpixel((0, 0))[3], 0)

    def test_dark_stroke_preservation_and_overlay(self) -> None:
        native = Image.new("RGBA", (20, 20), (220, 220, 230, 255))
        px = native.load()
        for x in range(4, 16):
            px[x, 10] = (18, 16, 28, 255)
        up = native.resize((20 * 5, 20 * 5), Image.Resampling.BILINEAR)
        grid = detect_grid(up, force_step=5.0)
        rec = two_stage_reconstruct(up, grid, dark_stroke=True)
        self.assertEqual(rec.size, (20, 20))
        # Dark stroke pixel should remain dark
        r, g, b, a = rec.getpixel((10, 10))
        self.assertLess(0.299 * r + 0.587 * g + 0.114 * b, 70.0)

        overlay = render_grid_overlay(up, grid, snap_cuts=True)
        self.assertEqual(overlay.size, up.size)
        self.assertEqual(overlay.mode, "RGB")

    def test_compute_snapped_cuts_tracks_shifted_gradient_and_avoids_slivers(self) -> None:
        from pixelai.grid_reconstruct import compute_snapped_cuts

        # 4 cells of nominal width 8 (extent 32), but interior boundaries sit at 9, 17, 25
        profile = [1.0] * 31
        profile[8] = 100.0   # cut at 9
        profile[16] = 100.0  # cut at 17
        profile[24] = 100.0  # cut at 25
        cuts = compute_snapped_cuts(profile, step=8.0, offset=0.0, extent=32, n_cells=4)
        self.assertEqual(cuts, [0, 9, 17, 25, 32])
        # Verify no slivers
        for a, b in zip(cuts, cuts[1:]):
            self.assertGreaterEqual(b - a, 4)

    def test_center_weight_and_color_modes(self) -> None:
        # 8x8 cell where border pixels are contaminated with bleed, center is pure blue
        img = Image.new("RGBA", (16, 16), (240, 60, 60, 255))
        px = img.load()
        for y in range(2, 6):
            for x in range(2, 6):
                px[x, y] = (30, 90, 220, 255)
        grid = GridDetectionResult(
            step_x=8.0, step_y=8.0, cols=2, rows=2,
            offset_x=0.0, offset_y=0.0, consensus="forced", confidence="high",
        )
        rec_center = two_stage_reconstruct(
            img, grid, snap_cuts=False, center_weight=True, color_mode="center"
        )
        self.assertEqual(rec_center.size, (2, 2))
        r, g, b, a = rec_center.getpixel((0, 0))
        self.assertEqual((r, g, b, a), (30, 90, 220, 255))

        rec_mode = two_stage_reconstruct(
            img, grid, snap_cuts=False, center_weight=True, color_mode="mode"
        )
        self.assertEqual(rec_mode.size, (2, 2))


if __name__ == "__main__":
    unittest.main()
