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
