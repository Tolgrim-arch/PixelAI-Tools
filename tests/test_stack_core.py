import unittest

from PIL import Image

from pixelai.stack_core import (
    MAT_CHROME,
    MAT_GLASS,
    VoxelVolume,
    carve_views_to_voxels,
    extract_four_views,
    generate_ortho_sheet,
    remove_background_flood,
)


class TestStackCore(unittest.TestCase):
    def test_voxel_volume_primitives_and_strips(self):
        vol = VoxelVolume(10, 10, 8)
        vol.rrect_prism(1, 1, 0, 9, 9, 6, radius=1.5, color=(180, 90, 50, 255))
        vol.engrave(4, 1, 2, 6, 3, 4)
        vol.fill_box(4, 8, 3, 6, 9, 5, (255, 240, 140, 255), material=MAT_GLASS, emissive=True)
        self.assertGreater(vol.solid_count(), 100)

        removed = vol.bevel_edges(passes=1)
        self.assertGreater(removed, 0)

        strip = vol.to_slice_strip()
        self.assertEqual(strip.size, (10 * 8, 10))
        self.assertIsNotNone(strip.getbbox())

        normals = vol.compute_normal_strip()
        self.assertEqual(normals.size, strip.size)
        self.assertIsNotNone(normals.getbbox())

        emissive = vol.compute_emissive_strip(auto_detect=False)
        self.assertEqual(emissive.size, strip.size)
        self.assertIsNotNone(emissive.getbbox())

    def test_generate_ortho_and_extract_carve_roundtrip(self):
        for preset in ("crate", "barrel", "car", "house", "tree", "pillar", "sailboat"):
            sheet = generate_ortho_sheet(preset=preset, width=12, depth=14, height=10, scale=2)
            views = extract_four_views(sheet, bg_tol=28, dark_thresh=0, order="auto")
            self.assertGreater(views.top.width, 0)
            self.assertGreater(views.side.height, 0)

            vol = carve_views_to_voxels(
                views,
                slices=10,
                round_slices=(preset == "barrel"),
                bevel=1 if preset == "crate" else 0,
                shade=0.2,
                colors=16,
            )
            self.assertEqual(vol.height, 10)
            self.assertGreater(vol.solid_count(), 20)
            strip = vol.to_slice_strip()
            self.assertEqual(strip.size, (vol.width * vol.height, vol.depth))

    def test_remove_background_flood_flat_white(self):
        img = Image.new("RGBA", (20, 20), (250, 250, 250, 255))
        for y in range(6, 14):
            for x in range(6, 14):
                img.putpixel((x, y), (200, 40, 40, 255))
        cleaned = remove_background_flood(img, bg_tol=20)
        self.assertEqual(cleaned.getpixel((0, 0))[3], 0)
        self.assertEqual(cleaned.getpixel((10, 10)), (200, 40, 40, 255))

    def test_extract_four_views_invalid_count(self):
        blank = Image.new("RGBA", (64, 64), (255, 255, 255, 255))
        with self.assertRaises(ValueError):
            extract_four_views(blank)

    def test_material_strip_tube_and_shade_surface(self):
        from pixelai.stack_core import MAT_CHROME, MAT_GLASS, MATERIAL_LUT

        vol = VoxelVolume(10, 10, 10)
        vol.tube((2, 2, 2), (7, 7, 7), radius=1.5, color=(180, 180, 190, 255), material=MAT_CHROME)
        vol.set(5, 5, 9, (120, 200, 240, 255), material=MAT_GLASS)
        self.assertGreater(vol.solid_count(), 10)

        mat_strip = vol.compute_material_strip()
        self.assertEqual(mat_strip.size, (100, 10))
        self.assertEqual(mat_strip.getpixel((9 * 10 + 5, 5))[:3], MATERIAL_LUT[MAT_GLASS])

        before_top = vol.get(5, 5, 9)
        vol.shade_surface()
        after_top = vol.get(5, 5, 9)
        self.assertIsNotNone(after_top)
        self.assertGreaterEqual(after_top[0], before_top[0])

    def test_detect_thin_runs_and_top_nose_auto(self):
        from pixelai.stack_core import detect_thin_runs, detect_top_nose

        # 1px-wide vertical antenna across 5 slices should trigger a thin-run warning
        vol = VoxelVolume(8, 8, 8)
        vol.fill_box(1, 1, 0, 7, 7, 2, (120, 120, 120, 255))
        for z in range(2, 7):
            vol.set(4, 4, z, (200, 200, 200, 255))
        runs = detect_thin_runs(vol, min_run=3)
        self.assertEqual(runs, [(2, 6)])

        # TOP nose auto-detection: red front, blue back
        top_down = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
        side_left = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
        for y in range(8):
            for x in range(8):
                top_down.putpixel((x, y), (220, 30, 30, 255) if y >= 4 else (30, 60, 220, 255))
                side_left.putpixel((x, y), (220, 30, 30, 255) if x < 4 else (30, 60, 220, 255))
        self.assertEqual(detect_top_nose(top_down, side_left), "down")
        top_up = top_down.rotate(180, resample=Image.Resampling.NEAREST)
        self.assertEqual(detect_top_nose(top_up, side_left), "up")

    def test_foliage_tuft_and_apply_patina(self):
        vol = VoxelVolume(12, 12, 12)
        vol.foliage_tuft(6.0, 6.0, 6.0, 4.0, 4.0, 3.5, (60, 140, 70, 255), seed=42)
        self.assertGreater(vol.solid_count(), 40)
        # Ensure multiple tones (highlight/base/shadow) were sculpted
        colors = {vol.get(x, y, z) for z in range(12) for y in range(12) for x in range(12) if vol.is_solid(x, y, z)}
        self.assertGreaterEqual(len(colors), 3)

        # Emissive voxel should remain untouched by apply_patina
        vol.set(6, 6, 10, (255, 220, 80, 255), emissive=True)
        before_non_emis = vol.get(6, 6, 6)
        vol.apply_patina(strength=0.15, edge_wear=0.1, seed=7)
        self.assertEqual(vol.get(6, 6, 10), (255, 220, 80, 255))
        self.assertIsNotNone(before_non_emis)

    def test_sphere_compensated_and_validate_slice_strip(self):
        from pixelai.stack_core import VoxelVolume, validate_slice_strip

        vol = VoxelVolume(16, 16, 16)
        r_z = vol.sphere_compensated(7.5, 7.5, 7.5, r_xy=5.0, color=(90, 160, 230, 255), squash=0.5, spacing=1.0)
        self.assertAlmostEqual(r_z, 5.0 * (0.75 ** 0.5), places=3)
        self.assertGreater(vol.solid_count(), 100)

        strip = vol.to_slice_strip()
        reloaded = VoxelVolume.from_slice_strip(strip, slice_count=16)
        self.assertEqual(reloaded.solid_count(), vol.solid_count())

        # Centered sphere should pass QA with near-zero centroid drift
        report = validate_slice_strip(strip, slice_count=16)
        self.assertTrue(report["ok"])
        self.assertLess(abs(report["centroid_offset"]["dx"]), 0.5)
        self.assertLess(abs(report["centroid_offset"]["dy"]), 0.5)

        # Misaligned width should fail QA
        bad_report = validate_slice_strip(strip, slice_count=7)
        self.assertFalse(bad_report["ok"])
        self.assertTrue(bad_report["issues"])

        # Off-center volume should trigger centroid drift warning
        off = VoxelVolume(16, 16, 8)
        off.fill_box(0, 0, 0, 4, 4, 8, (200, 80, 80, 255))
        off_report = validate_slice_strip(off.to_slice_strip(), slice_count=8, max_centroid_offset=1.5)
        self.assertTrue(off_report["ok"])
        self.assertTrue(any("centroid drift" in w for w in off_report["warnings"]))


if __name__ == "__main__":
    unittest.main()

