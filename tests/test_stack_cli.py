import json
import os
import tempfile
import unittest

from PIL import Image

from pixelai.cli import main


class TestStackCLI(unittest.TestCase):
    def test_sailboat_ortho_preset_is_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = os.path.join(tmp, "sailboat_views.png")
            rc = main([
                "stack", "ortho", "sailboat", "-o", output,
                "--width", "16", "--depth", "24", "--height", "20", "--scale", "2",
            ])
            self.assertEqual(rc, 0)
            with Image.open(output) as sheet:
                self.assertEqual(sheet.mode, "RGBA")
                self.assertGreater(sheet.width, sheet.height)

    def test_ortho_carve_bake_view_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            ortho_path = os.path.join(tmp, "car_views.png")
            slices_path = os.path.join(tmp, "car_slices.png")
            normals_path = os.path.join(tmp, "car_normals.png")
            emissive_path = os.path.join(tmp, "car_emissive.png")
            preview_path = os.path.join(tmp, "car_check.png")
            viewer_path = os.path.join(tmp, "car_viewer.html")
            baked_path = os.path.join(tmp, "car_16dir.png")
            meta_path = os.path.join(tmp, "car_16dir.json")
            gif_path = os.path.join(tmp, "car_spin.gif")
            view2_path = os.path.join(tmp, "car_viewer2.html")

            # 1. Generate 4-view ortho sheet
            rc = main(["stack", "ortho", "car", "-o", ortho_path, "--width", "12", "--depth", "16", "--height", "10", "--scale", "2"])
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.exists(ortho_path))

            # 2. Carve into slice strip + normals + emissive + check sheet + HTML viewer
            rc = main(
                [
                    "stack",
                    "carve",
                    ortho_path,
                    "-o",
                    slices_path,
                    "--slices",
                    "10",
                    "--dark-thresh",
                    "0",
                    "--bevel",
                    "1",
                    "--normals",
                    normals_path,
                    "--emissive",
                    emissive_path,
                    "--preview",
                    preview_path,
                    "--html",
                    viewer_path,
                ]
            )
            self.assertEqual(rc, 0)
            for p in (slices_path, normals_path, emissive_path, preview_path, viewer_path):
                self.assertTrue(os.path.exists(p), f"Missing output: {p}")

            # 3. Bake 16-direction spritesheet + metadata + turntable GIF
            rc = main(
                [
                    "stack",
                    "bake",
                    slices_path,
                    "--slices",
                    "10",
                    "-o",
                    baked_path,
                    "--directions",
                    "16",
                    "--cols",
                    "4",
                    "--normals",
                    normals_path,
                    "--emissive",
                    emissive_path,
                    "--meta",
                    meta_path,
                    "--gif",
                    gif_path,
                    "--gif-frames",
                    "8",
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.exists(baked_path))
            self.assertTrue(os.path.exists(gif_path))
            with open(meta_path, "r", encoding="utf-8") as fh:
                meta = json.load(fh)
            self.assertEqual(meta["directions"], 16)
            self.assertEqual(meta["cols"], 4)
            with Image.open(baked_path) as baked_im:
                self.assertEqual(baked_im.size, (meta["frame_width"] * 4, meta["frame_height"] * 4))

            # 4. Standalone HTML viewer subcommand
            rc = main(["stack", "view", slices_path, "--slices", "10", "-o", view2_path, "--emissive", emissive_path])
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.exists(view2_path))

            # 5. Strip QA audit subcommand
            rc = main(["stack", "qa", slices_path, "--slices", "10", "--json"])
            self.assertEqual(rc, 0)
            rc_bad = main(["stack", "qa", slices_path, "--slices", "7"])
            self.assertEqual(rc_bad, 1)


if __name__ == "__main__":
    unittest.main()
