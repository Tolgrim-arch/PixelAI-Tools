"""Review legal Wang crosses without treating an alpha hint as a verdict."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

from pixelai.tile_junctions import _legal_crossings
from pixelai.tileqa import diagnose_tiles, legal_neighbor


class WangCornerReviewTest(unittest.TestCase):
    def test_all_legal_and_unique_crossings(self):
        masks = list(_legal_crossings())
        self.assertEqual(len(masks), 512)
        self.assertEqual(len(set(masks)), 512)
        for a, b, c, d in masks:
            self.assertTrue(legal_neighbor(a, b, "horizontal"))
            self.assertTrue(legal_neighbor(c, d, "horizontal"))
            self.assertTrue(legal_neighbor(a, c, "vertical"))
            self.assertTrue(legal_neighbor(b, d, "vertical"))

    def test_corner_hole_reports_source_pixel_and_leaves_art_unmarked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "tiles.png"
            atlas = Image.new("RGBA", (32, 32), (41, 99, 70, 255))
            atlas.putpixel((15, 23), (199, 20, 50, 0))  # Bottom-right of mask 9.
            atlas.save(source)
            data = source.read_bytes()
            output = root / "review"
            result = subprocess.run(
                [sys.executable, "-m", "pixelai", "tilecheck", str(source), "--mode", "wang16",
                 "--tile-size", "8", "--corner-focus", "1", "--output", str(output), "--json"],
                capture_output=True, text=True, timeout=20, check=True,
            )
            report = json.loads(result.stdout)
            self.assertEqual(report["status"], "needs_visual_review")
            corner = report["corner_focus"]
            self.assertEqual(corner["legal_arrangements"], 512)
            self.assertEqual(corner["flagged_arrangements"], 32)
            self.assertEqual(corner["distinct_atlas_pixels"], 1)
            hole, = corner["findings"]
            self.assertEqual((hole["kind"], hole["tile"]), ("hole", 9))
            self.assertEqual(hole["atlas_pixel"], [15, 23])
            self.assertEqual(hole["junction_offset"], [-1, -1])
            self.assertEqual(hole["masks"][0], 9)
            with Image.open(output / corner["image"]) as sheet:
                x, y, w, h = hole["zoom_rect"]
                self.assertEqual(sheet.getpixel((x + 29, y + 29)), (235, 228, 214, 255))
                self.assertEqual(sheet.getpixel((x + 33, y + 29)), (41, 99, 70, 255))
                self.assertEqual(sheet.getpixel((x + 30, y + h + 4)), (246, 212, 108, 255))
            again = diagnose_tiles(source, root / "other", "wang16", 8, seed=13, corner_focus=1)
            self.assertEqual(again["corner_focus"], corner)
            self.assertEqual((root / "other" / corner["image"]).read_bytes(), (output / corner["image"]).read_bytes())
            self.assertEqual(source.read_bytes(), data)

    def test_speck_and_non_isolated_or_translucent_corners(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "tiles.png"
            for name, alpha, adjacent, expected in (
                ("speck", 255, False, ["speck"]), ("larger", 255, True, []), ("glass", 128, False, []),
            ):
                atlas = Image.new("RGBA", (16, 16))
                atlas.putpixel((0, 12), (200, 40, 90, alpha))
                if adjacent:
                    atlas.putpixel((1, 12), (200, 40, 90, alpha))
                atlas.save(source)
                report = diagnose_tiles(source, root / name, "wang16", 4, corner_focus=2)
                findings = report["corner_focus"]["findings"]
                self.assertEqual([f["kind"] for f in findings], expected)
                if findings:
                    self.assertEqual(findings[0]["atlas_pixel"], [0, 12])
                    self.assertEqual(findings[0]["junction_offset"], [0, 0])
            with self.assertRaisesRegex(ValueError, "requires --mode wang16"):
                diagnose_tiles(source, root / "invalid", corner_focus=1)

    def test_color_mode_flags_a_spot_but_not_an_opaque_material_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "opaque.png"
            base_color = (68, 104, 94, 255)
            other_material = (180, 114, 50, 255)
            atlas = Image.new("RGBA", (32, 32), base_color)
            atlas.putpixel((15, 23), (224, 192, 107, 255))  # One contrasting point on tile 9.
            # The right half of tile 5 is a continuous second material.
            atlas.paste(other_material, (12, 8, 16, 16))
            atlas.save(source)
            original = source.read_bytes()
            alpha = diagnose_tiles(source, root / "alpha", "wang16", 8, corner_focus=4)
            self.assertEqual(alpha["corner_focus"]["findings"], [])
            output = root / "color"
            result = subprocess.run(
                [sys.executable, "-m", "pixelai", "tilecheck", str(source), "--mode", "wang16",
                 "--tile-size", "8", "--corner-focus", "4", "--corner-color", "--output", str(output), "--json"],
                capture_output=True, text=True, timeout=20, check=True,
            )
            report = json.loads(result.stdout)
            check = report["corner_focus"]
            finding, = check["findings"]
            self.assertEqual(finding["kind"], "color_outlier")
            self.assertEqual(finding["atlas_pixel"], [15, 23])
            evidence = finding["color_evidence"]
            self.assertGreaterEqual(evidence["nearest_color_delta"], check["color_rule"]["min_center_delta"])
            self.assertLessEqual(evidence["ring_color_delta"], check["color_rule"]["max_ring_delta"])
            self.assertGreater(check["flagged_arrangements"], 0)
            self.assertEqual(report["status"], "needs_visual_review")
            with Image.open(output / check["image"]) as sheet:
                x, y, w, h = finding["zoom_rect"]
                self.assertEqual(sheet.getpixel((x + 29, y + 29)), (224, 192, 107, 255))
                self.assertEqual(sheet.getpixel((x + 30, y + h + 4)), (123, 228, 255, 255))
            self.assertEqual(source.read_bytes(), original)

    def test_color_detector_accepts_tight_variation_but_not_translucency_or_shading(self):
        from pixelai.tile_junctions import _color_evidence

        dark = (50, 50, 50, 255)
        light = (155, 155, 155, 255)
        ring = [dark] * 7 + [(54, 54, 54, 255)]
        self.assertIsNotNone(_color_evidence(light, ring))
        self.assertIsNone(_color_evidence((60, 60, 60, 255), ring))
        self.assertIsNone(_color_evidence(light, [dark] * 7 + [(90, 90, 90, 255)]))
        self.assertIsNone(_color_evidence(light, [dark] * 7 + [(54, 54, 54, 128)]))
        with self.assertRaisesRegex(ValueError, "requires --corner-focus"):
            diagnose_tiles("not-opened.png", "not-created", "wang16", 8, corner_color=True)

    def test_compare_reports_resolved_and_introduced_even_when_sheet_is_limited(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            prior, current = root / "before.png", root / "after.png"
            terrain = (41, 99, 70, 255)
            before = Image.new("RGBA", (32, 32), terrain)
            before.putpixel((15, 23), (0, 0, 0, 0))
            after = Image.new("RGBA", (32, 32), terrain)
            after.putpixel((31, 31), (0, 0, 0, 0))
            before.save(prior)
            after.save(current)
            originals = [p.read_bytes() for p in (prior, current)]
            output = root / "review"
            result = subprocess.run(
                [sys.executable, "-m", "pixelai", "tilecheck", str(current), "--mode", "wang16",
                 "--tile-size", "8", "--corner-focus", "1", "--corner-against", str(prior),
                 "--output", str(output), "--json"], capture_output=True, text=True, timeout=20, check=True,
            )
            report = json.loads(result.stdout)
            comparison = report["corner_focus"]["comparison"]
            self.assertEqual(comparison["counts"], {"resolved": 1, "introduced": 1, "scope_changed": 0, "unchanged": 0})
            self.assertEqual((comparison["flagged_before"], comparison["flagged_after"]), (32, 32))
            self.assertEqual(comparison["examples_shown"], 1)
            new, resolved = comparison["changes"]
            self.assertEqual((new["atlas_pixel"], new["new_cases"]), ([31, 31], 32))
            self.assertEqual((resolved["atlas_pixel"], resolved["cleared_cases"]), ([15, 23], 32))
            with Image.open(output / comparison["image"]) as sheet:
                for label, expected in (("before", terrain), ("after", (235, 228, 214, 255))):
                    x, y, w, h = new["example_zoom_rects"][label]
                    self.assertEqual(sheet.getpixel((x + w // 2 - 2, y + h // 2 - 2)), expected)
            self.assertEqual([p.read_bytes() for p in (prior, current)], originals)
            same = diagnose_tiles(current, root / "same", "wang16", 8, corner_focus=1, corner_against=current)
            self.assertEqual(same["corner_focus"]["comparison"]["counts"]["unchanged"], 1)
            self.assertEqual(same["corner_focus"]["comparison"]["changes"], [])

    def test_compare_checks_exact_arrangements_and_rejects_different_dimensions(self):
        from pixelai.tile_junctions import _changes

        key = ("hole", 0, 7, 7)
        left = {"atlas_pixel": [7, 7], "junction_offset": [-1, -1], "arrangements": {(0, 0, 0, 0)}}
        right = {**left, "arrangements": {(0, 2, 0, 0)}}
        counts, (item,) = _changes({key: left}, {key: right})
        self.assertEqual(counts["scope_changed"], 1)
        self.assertEqual((item["cases_before"], item["cases_after"]), (1, 1))
        self.assertEqual((item["new_cases"], item["cleared_cases"]), (1, 1))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            now, baseline = root / "now.png", root / "wrong-size.png"
            Image.new("RGBA", (32, 32)).save(now)
            Image.new("RGBA", (16, 16)).save(baseline)
            with self.assertRaisesRegex(ValueError, "same atlas dimensions"):
                diagnose_tiles(now, root / "invalid", "wang16", 8, corner_focus=1, corner_against=baseline)
            self.assertFalse((root / "invalid").exists())
