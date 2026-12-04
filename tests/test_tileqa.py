"""Legal neighborhoods and edge diagnostics do not falsely certify art."""

from pathlib import Path
import tempfile
import unittest

from PIL import Image

from pixelai.tileqa import diagnose_tiles, legal_neighbor


class TileQATest(unittest.TestCase):
    def test_wang_all_legal_pairs_and_generated_neighbors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            Image.new("RGBA", (16, 16), (40, 100, 80, 255)).save(root / "atlas.png")
            report = diagnose_tiles(root / "atlas.png", root / "review", "wang16", 4)
            self.assertEqual(len(report["legal_seams"]), 128)
            self.assertTrue((root / "review/pairs_horizontal.png").is_file())
            self.assertTrue((root / "review/pairs_vertical.png").is_file())
            self.assertTrue(all("comparison" in seam for seam in report["legal_seams"]))
            self.assertEqual(report["status"], "needs_visual_review")
            masks = report["sampled_masks"]
            for y in range(8):
                for x in range(8):
                    if x < 7:
                        self.assertTrue(legal_neighbor(masks[y][x], masks[y][x+1], "horizontal"))
                    if y < 7:
                        self.assertTrue(legal_neighbor(masks[y][x], masks[y+1][x], "vertical"))

    def test_repeated_surface_reports_edge_discontinuity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = Image.new("RGBA", (4, 4), (0, 0, 0, 255))
            for y in range(4):
                image.putpixel((3, y), (255, 255, 255, 255))
            image.save(root / "tile.png")
            report = diagnose_tiles(root / "tile.png", root / "review")
            horizontal = next(seam for seam in report["legal_seams"] if seam["axis"] == "horizontal")
            self.assertGreater(horizontal["mean_edge_delta"], 100)
            self.assertEqual(report["status"], "needs_visual_review")

    def test_focus_localizes_a_single_bad_pixel_without_painting_over_the_pair(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tile = Image.new("RGBA", (8, 8), (0, 0, 0, 255))
            tile.putpixel((7, 3), (255, 255, 255, 255))
            tile.save(root / "tile.png")
            report = diagnose_tiles(root / "tile.png", root / "review", focus=2)
            focus = report["focus"]
            self.assertEqual(focus["zoom"], 4)
            seam, = focus["ranked_pairs"]
            self.assertEqual(seam["axis"], "horizontal")
            self.assertEqual(seam["mean_edge_delta"], 23.906)
            self.assertEqual(seam["peak_edge_delta"], 191.25)
            self.assertEqual(seam["tile_pixel_pair"], [[7, 3], [0, 3]])
            self.assertEqual(report["status"], "needs_visual_review")
            with Image.open(root / "review" / focus["image"]) as image:
                x, y, _, _ = seam["focus_rect"]
                self.assertEqual(image.getpixel((x + 31, y + 14)), (255, 255, 255, 255))
                self.assertEqual(image.getpixel((x + 32, y + 14)), (0, 0, 0, 255))
                self.assertEqual(image.getpixel((x - 4, y + 14)), (123, 228, 255, 255))

    def test_focus_wang_is_stable_and_only_uses_legal_pairs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            atlas = Image.new("RGBA", (16, 16), (40, 100, 80, 255))
            atlas.save(root / "clean.png")
            clean = diagnose_tiles(root / "clean.png", root / "clean", "wang16", 4, focus=5)
            self.assertEqual(clean["focus"]["ranked_pairs"], [])
            self.assertEqual(clean["status"], "needs_visual_review")
            self.assertTrue((root / "clean/seam_focus.png").is_file())
            atlas.putpixel((0, 1), (220, 11, 30, 255))
            atlas.putpixel((3, 1), (220, 11, 30, 255))
            atlas.save(root / "atlas.png")
            a = diagnose_tiles(root / "atlas.png", root / "a", "wang16", 4, focus=5)
            b = diagnose_tiles(root / "atlas.png", root / "b", "wang16", 4, focus=5)
            self.assertEqual(a["focus"], b["focus"])
            focused = a["focus"]["ranked_pairs"]
            self.assertEqual(len(focused), 5)
            self.assertTrue(all(legal_neighbor(s["first"], s["second"], s["axis"]) for s in focused))
            self.assertEqual((root / "a/seam_focus.png").read_bytes(), (root / "b/seam_focus.png").read_bytes())
            with self.assertRaisesRegex(ValueError, "1 to 16"):
                diagnose_tiles(root / "atlas.png", root / "bad", "wang16", 4, focus=17)
            self.assertFalse((root / "bad").exists())
