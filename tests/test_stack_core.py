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
        for preset in ("crate", "barrel", "car", "house", "tree", "pillar"):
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


if __name__ == "__main__":
    unittest.main()
