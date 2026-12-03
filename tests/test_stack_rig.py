"""Unit tests for multi-part articulated sprite-stack rigs (`pixelai stack rig`)."""

import json
import os
import tempfile
import unittest

from pixelai.cli import main as cli_main
from pixelai.stack_rig import build_articulated_preset, export_articulated_rig


class TestStackRig(unittest.TestCase):
    def test_build_and_export_all_presets(self):
        with tempfile.TemporaryDirectory() as tmp:
            for preset in ("tank", "chest", "rotorcraft"):
                out_dir = os.path.join(tmp, preset)
                html_path = os.path.join(out_dir, f"{preset}_rig.html")
                parts = build_articulated_preset(preset)
                self.assertEqual(len(parts), 2)
                res = export_articulated_rig(preset, parts, out_dir, html_path=html_path)
                self.assertTrue(res["ok"])
                self.assertTrue(os.path.exists(res["rig_json"]))
                self.assertTrue(os.path.exists(html_path))
                with open(res["rig_json"], "r", encoding="utf-8") as fh:
                    manifest = json.load(fh)
                self.assertEqual(manifest["schema"], "pixelai.stack_rig.v1")
                self.assertEqual(len(manifest["parts"]), 2)
                for p in manifest["parts"]:
                    self.assertTrue(os.path.exists(os.path.join(out_dir, p["slices_path"])))
                    self.assertTrue(os.path.exists(os.path.join(out_dir, p["normals_path"])))
                    self.assertTrue(os.path.exists(os.path.join(out_dir, p["emissive_path"])))
                    self.assertTrue(os.path.exists(os.path.join(out_dir, p["materials_path"])))

    def test_cli_stack_rig_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = os.path.join(tmp, "tank_out")
            html_path = os.path.join(tmp, "tank_viewer.html")
            rc = cli_main(["stack", "rig", "tank", "-o", out_dir, "--html", html_path])
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.exists(os.path.join(out_dir, "rig.json")))
            self.assertTrue(os.path.exists(html_path))

    def test_decals_and_manifest_viewer_and_bake(self):
        from PIL import Image
        from pixelai.stack_rig import DecalSpec

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = os.path.join(tmp, "tank_decals")
            parts = build_articulated_preset("tank")
            decal_img = Image.new("RGBA", (6, 6), (255, 220, 60, 255))
            res = export_articulated_rig(
                "tank",
                parts,
                out_dir,
                decals=[DecalSpec(name="emblem", image=decal_img, part="hull", position=(0.0, 4.0, 2.0))],
            )
            self.assertEqual(len(res["decals"]), 1)
            self.assertTrue(os.path.exists(os.path.join(out_dir, "emblem_decal.png")))

            manifest_path = os.path.join(out_dir, "rig.json")
            viewer_path = os.path.join(tmp, "from_manifest.html")
            bake_path = os.path.join(tmp, "tank_8dir.png")
            gif_path = os.path.join(tmp, "tank_spin.gif")
            rc = cli_main([
                "stack",
                "rig",
                "--from-manifest",
                manifest_path,
                "--html",
                viewer_path,
                "--bake",
                bake_path,
                "--directions",
                "8",
                "--gif",
                gif_path,
                "--gif-frames",
                "6",
                "--animate-hinges",
            ])
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.exists(viewer_path))
            self.assertTrue(os.path.exists(bake_path))
            self.assertTrue(os.path.exists(gif_path))
            with Image.open(bake_path) as baked:
                self.assertIsNotNone(baked.getbbox())
            with Image.open(gif_path) as anim:
                self.assertEqual(getattr(anim, "n_frames", 1), 6)


if __name__ == "__main__":
    unittest.main()

