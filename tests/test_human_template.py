"""Tests for modular top-down human paper-doll template support."""

import json
import unittest
from pathlib import Path

from pixelai.canvas import Canvas
from pixelai.human import draw_topdown_human
from pixelai.palettes import get_palette
from pixelai.runner import run_spec
from pixelai.schema import validate_managed_fields


TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "specs" / "templates" / "human_topdown_32"


class HumanTemplateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.palette = get_palette("cozy24")

    def test_base_outfit_and_bald_head_render_all_directions(self) -> None:
        for direction in ("down", "up", "left", "right"):
            for pose in ("idle", "walk"):
                canvas = Canvas(32, 32)
                draw_topdown_human(
                    canvas, 0, 0, 32, direction, pose, 0, self.palette,
                    {"outfit": "base", "hair_style": "none", "emit_anchors": True},
                )
                non_empty = sum(1 for y in range(32) for x in range(32) if canvas.get_pixel(x, y)[3] > 0)
                self.assertGreater(non_empty, 80, f"Expected visible pixels for {direction}/{pose}")
                anchors = [a for a in canvas.attachments if a.get("type") == "human_anchors"]
                self.assertEqual(len(anchors), 1)
                pts = anchors[0]["anchors"]
                for key in ("ground", "legs", "torso", "neck", "head", "hair", "hat", "hand_far", "hand_near"):
                    self.assertIsInstance(pts[key], list)
                    self.assertEqual(len(pts[key]), 2)
                if direction == "up":
                    self.assertIsNone(pts["face"])
                else:
                    self.assertIsInstance(pts["face"], list)

    def test_isolated_layers_and_aliases(self) -> None:
        body = Canvas(32, 32)
        draw_topdown_human(
            body, 0, 0, 32, "down", "idle", 0, self.palette,
            {"outfit": "base", "hair_style": "none", "layers": ["body"], "shadow": False},
        )
        face = Canvas(32, 32)
        draw_topdown_human(
            face, 0, 0, 32, "down", "idle", 0, self.palette,
            {"outfit": "base", "hair_style": "none", "layers": ["face"], "shadow": False},
        )
        body_px = sum(1 for y in range(32) for x in range(32) if body.get_pixel(x, y)[3] > 0)
        face_px = sum(1 for y in range(32) for x in range(32) if face.get_pixel(x, y)[3] > 0)
        self.assertGreater(body_px, face_px)
        self.assertGreater(face_px, 0)
        self.assertLess(face_px, 40)

        with self.assertRaises(ValueError):
            draw_topdown_human(
                Canvas(32, 32), 0, 0, 32, "down", "idle", 0, self.palette,
                {"outfit": "base", "hair_style": "none", "layers": ["wings"]},
            )

    def test_template_specs_validate_and_render(self) -> None:
        for name in (
            "human_base_sheet.json",
            "layer_body.json",
            "layer_face.json",
            "layer_hair_sample.json",
            "layer_torso_sample.json",
            "layer_legs_sample.json",
        ):
            spec = json.loads((TEMPLATE_DIR / name).read_text())
            validate_managed_fields(spec)
        base_spec = json.loads((TEMPLATE_DIR / "human_base_sheet.json").read_text())
        canvas = run_spec(base_spec)
        self.assertEqual((canvas.width, canvas.height), (128, 256))


if __name__ == "__main__":
    unittest.main()
