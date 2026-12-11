"""Unit tests for two-stage pixel grid reconstruction and overlay rendering."""

from __future__ import annotations

import unittest

from PIL import Image

from pixelai.grid_detect import GridDetectionResult, detect_grid
from pixelai.grid_reconstruct import _axis_gradient_profile, compute_snapped_cuts, render_grid_overlay, two_stage_reconstruct


class TestGridReconstruct(unittest.TestCase):
    def test_majority_color_preserves_checkerboard_under_pixel_noise(self) -> None:
        native = Image.new("RGBA", (6, 6))
        pixels = native.load()
        colors = ((30, 45, 70, 255), (225, 185, 75, 255))
        for y in range(6):
            for x in range(6):
                pixels[x, y] = colors[(x + y) % 2]
        enlarged = native.resize((36, 36), Image.Resampling.NEAREST)
        for y in range(6):
            for x in range(6):
                enlarged.putpixel((x * 6, y * 6), (130, 120, 105, 255))
        grid = GridDetectionResult(6, 6, 6, 6, 0, 0, "forced", "high")
        restored = two_stage_reconstruct(enlarged, grid, color_mode="majority")
        self.assertEqual(restored.tobytes(), native.tobytes())

    def test_cut_snapping_detects_equal_luminance_color_edges(self) -> None:
        image = Image.new("RGBA", (40, 8), (100, 100, 100, 255))
        # Similar luma: red 255 -> 76.2; green 130 -> 76.3.
        colors = ((255, 0, 0, 255), (0, 130, 0, 255))
        for x in range(40):
            for y in range(8):
                image.putpixel((x, y), colors[sum(x >= cut for cut in (9, 19, 29)) % 2])
        profile = _axis_gradient_profile(image, "x")
        self.assertEqual(compute_snapped_cuts(profile, 10.0, 0.0, 40, 4), [0, 9, 19, 29, 40])

    def test_cut_snapping_detects_black_silhouette_on_transparency(self) -> None:
        image = Image.new("RGBA", (8, 40), (0, 0, 0, 0))
        for y in range(40):
            for x in range(8):
                image.putpixel((x, y), (0, 0, 0, 255 if sum(y >= cut for cut in (9, 19, 29)) % 2 else 0))
        profile = _axis_gradient_profile(image, "y")
        self.assertEqual(compute_snapped_cuts(profile, 10.0, 0.0, 40, 4), [0, 9, 19, 29, 40])

    def test_cut_snapping_follows_progressive_grid_drift(self) -> None:
        profile = [1.0] * 79
        expected = [9, 20, 31, 42, 53, 64, 75]
        for cut in expected:
            profile[cut - 1] = 100.0
        self.assertEqual(compute_snapped_cuts(profile, 10.0, 0.0, 80, 8), [0, *expected, 80])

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

    def test_clean_flat_background_removes_jpeg_halo_without_touching_interior(self) -> None:
        from pixelai.grid_reconstruct import clean_flat_background

        # 10x10 flat gray background (150, 150, 160) with a dark-outlined sprite
        # in the center, a noisy halo ring around it, and a gray interior highlight.
        bg = (150, 150, 160, 255)
        halo = (142, 144, 155, 255)
        outline = (20, 20, 25, 255)
        interior_gray = (148, 148, 158, 255)
        img = Image.new("RGBA", (10, 10), bg)
        px = img.load()
        # Halo around (3..6, 3..6)
        for y in range(2, 8):
            for x in range(2, 8):
                px[x, y] = halo
        # Sprite outline
        for y in range(3, 7):
            for x in range(3, 7):
                px[x, y] = outline
        # Interior gray pixel (must NOT be touched by border flood-fill)
        px[4, 4] = interior_gray

        cleaned, bg_rgb, n_cleaned = clean_flat_background(img, tolerance=20.0)
        self.assertEqual(bg_rgb, (150, 150, 160))
        self.assertGreater(n_cleaned, 0)
        # Halo pixel snapped to exact flat background
        self.assertEqual(cleaned.getpixel((2, 2)), bg)
        # Interior gray pixel preserved untouched
        self.assertEqual(cleaned.getpixel((4, 4)), interior_gray)

        # remove_bg=True makes background + halo transparent
        trans, _, _ = clean_flat_background(img, tolerance=20.0, remove_bg=True)
        self.assertEqual(trans.getpixel((0, 0))[3], 0)
        self.assertEqual(trans.getpixel((2, 2))[3], 0)
        self.assertEqual(trans.getpixel((4, 4)), interior_gray)

    def test_consolidate_near_colors_merges_speckle_and_keeps_distinct_accent(self) -> None:
        from pixelai.grid_reconstruct import consolidate_near_colors

        img = Image.new("RGBA", (8, 8), (100, 120, 140, 255))
        px = img.load()
        # Add 2 noisy near-duplicate pixels and 1 distinct bright accent
        px[1, 1] = (103, 121, 138, 255)
        px[2, 2] = (98, 118, 142, 255)
        px[5, 5] = (255, 240, 80, 255)

        out, merged = consolidate_near_colors(img, tolerance=8.0)
        self.assertEqual(merged, 2)
        self.assertEqual(out.getpixel((1, 1)), (100, 120, 140, 255))
        self.assertEqual(out.getpixel((2, 2)), (100, 120, 140, 255))
        self.assertEqual(out.getpixel((5, 5)), (255, 240, 80, 255))


if __name__ == "__main__":
    unittest.main()
