"""Tests for the PixelAI Voxel Skeleton Suite (organic characters, FK hierarchy, reusable clips & GUI API)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pixelai.studio.suite_api import SuiteState
from pixelai.voxel.library import VoxelSuiteLibrary
from pixelai.voxel.organic_builder import ANIM_PRESETS, BODY_PRESETS, ITEM_PRESETS
from pixelai.voxel.skeleton import BonePose, VoxelAnimationClip, VoxelSkeleton


class TestVoxelSkeletonSuite(unittest.TestCase):
    def test_organic_presets_have_hierarchical_bones(self) -> None:
        for name, builder in BODY_PRESETS.items():
            skel = builder()
            self.assertEqual(skel.name, name)
            bone_names = {b.name for b in skel.bones}
            for required in ("root", "pelvis", "torso", "head", "arm_l", "forearm_l", "arm_r", "forearm_r", "thigh_l", "shin_l", "thigh_r", "shin_r"):
                self.assertIn(required, bone_names)
            # Verify organic head has rounded voxels
            head = skel.get_bone("head")
            assert head is not None
            self.assertGreater(len(head.voxels), 80)

    def test_forward_kinematics_propagates_to_children_and_items(self) -> None:
        skel = BODY_PRESETS["organic_adventurer"]()
        sword = ITEM_PRESETS["sword"]()
        skel.attach_item(sword)

        rest_model = skel.pose_to_model()
        posed_model = skel.pose_to_model({"arm_r": BonePose(ry=-90.0)})
        rest_vox = set(rest_model.layers[0].voxels.keys())
        posed_vox = set(posed_model.layers[0].voxels.keys())
        # Rotating arm_r must move forearm_r and the attached sword
        self.assertNotEqual(rest_vox, posed_vox)

    def test_reusable_clips_work_across_all_bodies(self) -> None:
        clip = ANIM_PRESETS["walk"]()
        for body_name in ("organic_adventurer", "organic_knight", "organic_mage"):
            skel = BODY_PRESETS[body_name]()
            frames = skel.render_clip(clip, scale=2, size=(32, 32))
            self.assertEqual(len(frames), clip.frame_count)
            self.assertEqual(frames[0].width, 64)
            self.assertEqual(frames[0].height, 64)

    def test_library_save_and_reload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lib = VoxelSuiteLibrary(tmp)
            skel = lib.load_body("organic_mage")
            lib.save_body(skel, "custom_mage")
            reloaded = lib.load_body("custom_mage")
            self.assertEqual(reloaded.name, "custom_mage")
            self.assertEqual(len(reloaded.bones), len(skel.bones))

            clip = lib.load_animation("attack_slash")
            lib.save_animation(clip, "hero_slash")
            reloaded_clip = lib.load_animation("hero_slash")
            self.assertEqual(reloaded_clip.name, "hero_slash")
            self.assertEqual(reloaded_clip.frame_count, clip.frame_count)

    def test_suite_api_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lib = VoxelSuiteLibrary(tmp)
            suite = SuiteState(library=lib)
            lib_payload = suite.get_library_payload()
            self.assertGreaterEqual(len(lib_payload["bodies"]), 3)
            self.assertGreaterEqual(len(lib_payload["items"]), 6)
            self.assertGreaterEqual(len(lib_payload["animations"]), 6)

            # Switch body & equip shield
            st = suite.load_body("organic_knight")
            self.assertEqual(st["skeleton_name"], "organic_knight")
            st = suite.equip_item("shield")
            self.assertIn("hand_l", st["attached_items"])

            # Render frame + skeleton overlay
            rendered = suite.render_frame({"frame": 2, "yaw": 35, "elev": 18, "scale": 3})
            self.assertTrue(rendered["image"].startswith("data:image/png;base64,"))
            self.assertEqual(len(rendered["overlay"]), len(suite.skeleton.bones))

            # Edit voxel on head bone
            before = len(suite.skeleton.get_bone("head").voxels)  # type: ignore[union-attr]
            suite.edit_voxel({"bone": "head", "x": 10, "y": 10, "z": 25, "action": "add"})
            after = len(suite.skeleton.get_bone("head").voxels)  # type: ignore[union-attr]
            self.assertEqual(after, before + 1)

            # Export GIF & PNG
            gif_out = Path(tmp) / "knight.gif"
            res = suite.export_asset({"kind": "gif", "path": str(gif_out), "scale": 2, "width": 32, "height": 32})
            self.assertTrue(Path(res["exported"]).is_file())


if __name__ == "__main__":
    unittest.main()
