import os
import tempfile
import unittest

from pixelai.stack_core import carve_views_to_voxels, extract_four_views, generate_ortho_sheet
from pixelai.stack_render import (
    bake_directions_sheet,
    generate_interactive_viewer_html,
    render_check_sheet,
    render_stack_angle,
    render_turntable_gif,
)


class TestStackRender(unittest.TestCase):
    def setUp(self):
        sheet = generate_ortho_sheet(preset="car", width=12, depth=16, height=10, scale=2)
        self.views = extract_four_views(sheet, dark_thresh=0)
        self.vol = carve_views_to_voxels(self.views, slices=10, shade=0.15, colors=16)
        self.strip = self.vol.to_slice_strip()
        self.normals = self.vol.compute_normal_strip()
        self.emissive = self.vol.compute_emissive_strip()

    def test_render_stack_angle_ext_outline_and_lineless(self):
        img_outline = render_stack_angle(
            self.strip,
            slice_count=self.vol.height,
            angle_deg=35.0,
            style="ext_outline",
            normal_strip=self.normals,
            emissive_strip=self.emissive,
            light_dir=(0.6, -0.5, 0.8),
        )
        img_lineless = render_stack_angle(
            self.strip,
            slice_count=self.vol.height,
            angle_deg=35.0,
            style="lineless",
        )
        self.assertEqual(img_outline.size, img_lineless.size)
        self.assertIsNotNone(img_outline.getbbox())
        self.assertIsNotNone(img_lineless.getbbox())

    def test_bake_16_directions_sheet(self):
        sheet, meta = bake_directions_sheet(
            self.strip,
            slice_count=self.vol.height,
            directions=16,
            cols=4,
            scale=1,
        )
        self.assertEqual(meta["directions"], 16)
        self.assertEqual(meta["cols"], 4)
        self.assertEqual(meta["rows"], 4)
        self.assertEqual(sheet.size, (meta["frame_width"] * 4, meta["frame_height"] * 4))

    def test_turntable_gif_check_sheet_and_html_viewer(self):
        with tempfile.TemporaryDirectory() as tmp:
            gif_path = os.path.join(tmp, "spin.gif")
            info = render_turntable_gif(
                self.strip,
                slice_count=self.vol.height,
                out_path=gif_path,
                frames=8,
                fps=10,
                scale=1,
            )
            self.assertTrue(os.path.exists(gif_path))
            self.assertEqual(info["frames"], 8)

        check = render_check_sheet(self.views, self.strip, slice_count=self.vol.height)
        self.assertIsNotNone(check.getbbox())

        html = generate_interactive_viewer_html(
            self.strip,
            slice_count=self.vol.height,
            normal_strip=self.normals,
            emissive_strip=self.emissive,
        )
        self.assertIn("<!DOCTYPE html>", html)
        self.assertIn("data:image/png;base64,", html)
        self.assertIn("Export 16-Dir PNG", html)
        self.assertIn("Record 360° WebM", html)
        self.assertIn("modeWind", html)
        self.assertIn("modeShatter", html)
        self.assertIn("modeDrive", html)
        self.assertIn("modeScene", html)
        self.assertIn("addPropBtn", html)
        self.assertIn("driveState", html)
        self.assertIn('id="weather"', html)
        self.assertIn('id="dropZone"', html)
        self.assertIn('"hasNormals": true', html)

    def test_material_strip_specular_render_and_viewer(self):
        mat_strip = self.vol.compute_material_strip()
        frame = render_stack_angle(
            self.strip,
            slice_count=self.vol.height,
            angle_deg=35.0,
            normal_strip=self.normals,
            emissive_strip=self.emissive,
            material_strip=mat_strip,
            light_dir=(0.55, -0.45, 0.75),
        )
        self.assertIsNotNone(frame.getbbox())
        html = generate_interactive_viewer_html(
            self.strip,
            slice_count=self.vol.height,
            normal_strip=self.normals,
            emissive_strip=self.emissive,
            material_strip=mat_strip,
        )
        self.assertIn('"hasMaterials": true', html)
        self.assertIn("MATERIAL_URI = \"data:image/png;base64,", html)
        self.assertIn("NORMAL_URI = \"data:image/png;base64,", html)


if __name__ == "__main__":
    unittest.main()

