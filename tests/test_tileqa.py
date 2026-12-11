"""Legal neighborhoods and edge diagnostics do not falsely certify art."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

from pixelai.tileqa import _border_signature, diagnose_tiles, legal_neighbor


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

    def test_span_focus_ranks_a_long_break_above_an_isolated_peak_through_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            atlas = Image.new("RGBA", (32, 32), (64, 96, 80, 255))
            # Tile 0: a bright speck at right. Tile 1: a subtler five-pixel band.
            atlas.putpixel((7, 1), (251, 251, 251, 255))
            for y in range(2, 7):
                for x in (14, 15):
                    atlas.putpixel((x, y), (104, 132, 107, 255))
            source = root / "atlas.png"
            atlas.save(source)
            original = source.read_bytes()
            base = [sys.executable, "-m", "pixelai", "tilecheck", str(source),
                    "--mode", "wang16", "--tile-size", "8", "--json"]
            peak_result = subprocess.run(base + ["--output", str(root / "peak"), "--focus", "1"],
                                         capture_output=True, text=True, timeout=20)
            span_result = subprocess.run(base + ["--output", str(root / "span"), "--focus", "1",
                                                 "--focus-by", "span"], capture_output=True, text=True, timeout=20)
            self.assertEqual(peak_result.returncode, 0, peak_result.stderr)
            self.assertEqual(span_result.returncode, 0, span_result.stderr)
            peak, = json.loads(peak_result.stdout)["focus"]["ranked_pairs"]
            report = json.loads(span_result.stdout)
            span, = report["focus"]["ranked_pairs"]
            self.assertEqual(report["focus"]["ranked_by"], "span")
            self.assertEqual((peak["axis"], peak["first"], peak["peak_offset"]), ("horizontal", 0, 1))
            self.assertEqual((span["axis"], span["first"]), ("horizontal", 1))
            self.assertTrue(legal_neighbor(span["first"], span["second"], "horizontal"))
            self.assertLess(span["peak_edge_delta"], peak["peak_edge_delta"])
            self.assertEqual(span["span_profile"]["spans"], [{"start": 2, "length": 5, "wraps": False}])
            sx, sy = span["second"] % 4 * 8, span["second"] // 4 * 8
            trace = span["source_trace"]
            self.assertEqual(trace["tiles_col_row"], [[1, 0], [sx // 8, sy // 8]])
            self.assertEqual(trace["tile_rects"], [[8, 0, 8, 8], [sx, sy, 8, 8]])
            self.assertEqual(trace["peak_points"], [[15, 2], [sx, sy + 2]])
            self.assertEqual(trace["span_edge_rect_pairs"], [[[[15, 2, 1, 5], [sx, sy + 2, 1, 5]]]])
            with Image.open(root / "span" / report["focus"]["image"]) as sheet:
                x, y, w, h = span["focus_rect"]
                self.assertEqual(sheet.getpixel((x - 4, y + 8)), (246, 212, 108, 255))
                self.assertNotEqual(sheet.getpixel((x - 4, y + 7)), (246, 212, 108, 255))
                self.assertNotEqual(sheet.getpixel((x - 4, y + 28)), (246, 212, 108, 255))
                assembled = Image.new("RGBA", (16, 8))
                assembled.paste(atlas.crop((8, 0, 16, 8)), (0, 0))
                assembled.paste(atlas.crop((sx, sy, sx + 8, sy + 8)), (8, 0))
                native = assembled.resize((w, h), Image.Resampling.NEAREST)
                self.assertEqual(sheet.crop((x, y, x + w, y + h)).tobytes(), native.tobytes())
                nx, ny, nw, nh = span["native_rect"]
                self.assertEqual(sheet.crop((nx, ny, nx + nw, ny + nh)).tobytes(), assembled.tobytes())
            self.assertEqual(report["status"], "needs_visual_review")
            self.assertEqual(source.read_bytes(), original)

    def test_distinct_focus_frees_a_slot_without_removing_any_legal_pairs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            atlas = Image.new("RGBA", (64, 64), (63, 98, 85, 255))
            for y in range(4, 11):
                for x in (14, 15):
                    atlas.putpixel((x, y), (107, 144, 119, 255))
            for y in range(7, 11):
                for x in (46, 47):
                    atlas.putpixel((x, y), (94, 123, 99, 255))
            # Different interior, identical two-column strips. This pair still has its own native view.
            atlas.putpixel((24, 24), (111, 138, 112, 255))
            source = root / "atlas.png"
            atlas.save(source)
            original = source.read_bytes()
            base = [sys.executable, "-m", "pixelai", "tilecheck", str(source),
                    "--mode", "wang16", "--tile-size", "16", "--json", "--focus", "2", "--focus-by", "span"]
            regular = subprocess.run(base + ["--output", str(root / "all")], capture_output=True, text=True,
                                     timeout=20, check=True)
            grouped = subprocess.run(base + ["--focus-distinct", "--output", str(root / "grouped")],
                                     capture_output=True, text=True, timeout=20, check=True)
            before, after = json.loads(regular.stdout), json.loads(grouped.stdout)
            self.assertEqual(before["legal_seams"], after["legal_seams"])
            self.assertEqual(len(after["legal_seams"]), 128)
            self.assertEqual([s["first"] for s in before["focus"]["ranked_pairs"]], [0, 0])
            first, next_group = after["focus"]["ranked_pairs"]
            self.assertEqual((first["first"], next_group["first"]), (0, 2))
            self.assertEqual(first["span_profile"]["longest_span"], 7)
            self.assertEqual(next_group["span_profile"]["longest_span"], 4)
            members = first["same_border_pairs"]
            self.assertEqual(len(members), 4)
            expected = [s for s in after["legal_seams"] if s["axis"] == "horizontal" and s["first"] == 0]
            self.assertEqual(members, [{k: s[k] for k in ("first", "second", "comparison")} for s in expected])
            self.assertTrue(all(legal_neighbor(s["first"], s["second"], first["axis"]) for s in members))
            grouping = after["focus"]["grouping"]
            self.assertEqual(grouping["pixels_deep_per_tile"], 2)
            self.assertLess(grouping["distinct_borders"], grouping["eligible_pairs"])
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual((root / "all/mosaic.png").read_bytes(), (root / "grouped/mosaic.png").read_bytes())

    def test_distinct_signature_keeps_adjacent_contrast_and_ignores_hidden_rgb(self):
        tile = Image.new("RGBA", (4, 4), "black")
        tile.putpixel((0, 1), (226, 9, 32, 0))
        other = tile.copy()
        other.putpixel((0, 1), (3, 88, 125, 0))
        edge = _border_signature(tile, "horizontal", False)
        self.assertEqual(edge, _border_signature(other, "horizontal", False))
        other.putpixel((1, 1), (122, 157, 56, 128))
        self.assertNotEqual(edge, _border_signature(other, "horizontal", False))
        self.assertEqual(_border_signature(tile, "horizontal", True),
                         _border_signature(other, "horizontal", True))
        with self.assertRaisesRegex(ValueError, "requires --mode wang16 and --focus"):
            diagnose_tiles("not-opened.png", "not-created", focus=1, focus_distinct=True)

    def test_vertical_trace_and_wrapped_repeat_trace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            atlas = Image.new("RGBA", (32, 32), "black")
            # Tile 9: bottom edge with an interior three-pixel accent.
            for x in (10, 11, 12):
                for y in (22, 23):
                    atlas.putpixel((x, y), (90, 90, 90, 255))
            source = root / "atlas.png"
            atlas.save(source)
            report = diagnose_tiles(source, root / "wang", "wang16", 8, focus=1, focus_by="span")
            seam, = report["focus"]["ranked_pairs"]
            self.assertEqual((seam["axis"], seam["first"]), ("vertical", 9))
            sx, sy = seam["second"] % 4 * 8, seam["second"] // 4 * 8
            self.assertEqual(seam["source_trace"]["span_edge_rect_pairs"],
                             [[[[10, 23, 3, 1], [sx + 2, sy, 3, 1]]]])
            with Image.open(root / "wang" / report["focus"]["image"]) as sheet:
                x, y, w, h = seam["native_rect"]
                self.assertEqual((w, h), (8, 16))
                self.assertEqual(sheet.getpixel((x + 2, y + 7)), (90, 90, 90, 255))
                self.assertEqual(sheet.getpixel((x + 2, y + 8)), (0, 0, 0, 255))

            tile = Image.new("RGBA", (8, 8), "black")
            for y in (6, 7, 0, 1):
                for x in (6, 7):
                    tile.putpixel((x, y), (90, 90, 90, 255))
            tile.save(source)
            report = diagnose_tiles(source, root / "repeat", focus=1, focus_by="span")
            seam, = report["focus"]["ranked_pairs"]
            self.assertEqual(seam["source_trace"]["span_edge_rect_pairs"],
                             [[[[7, 6, 1, 2], [0, 6, 1, 2]], [[7, 0, 1, 2], [0, 0, 1, 2]]]])

    def test_wang_pair_span_does_not_join_perpendicular_endpoints(self):
        from pixelai.tile_seam_profile import pair_span_profile

        first = Image.new("RGBA", (8, 8), "black")
        second = first.copy()
        for x in (0, 7):
            for y in (6, 7):
                first.putpixel((x, y), (90, 90, 90, 255))
        # The inner edge changes by just as much; no extra contrast at this offset.
        first.putpixel((3, 7), (90, 90, 90, 255))
        linear = pair_span_profile(first, second, horizontal=False)
        self.assertEqual(linear["longest_span"], 1)
        self.assertEqual(linear["flagged_offsets"], 2)
        self.assertEqual([s["start"] for s in linear["spans"]], [0, 7])
        wrapped = pair_span_profile(first, second, horizontal=False, periodic=True)
        self.assertEqual(wrapped["spans"], [{"start": 7, "length": 2, "wraps": True}])
        with self.assertRaisesRegex(ValueError, "requires --focus"):
            diagnose_tiles("not-opened.png", "not-created", focus_by="span")

    def test_centered_repeat_preserves_odd_rectangular_tile_and_alpha_through_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tile = Image.new("RGBA", (7, 5))
            for y in range(tile.height):
                for x in range(tile.width):
                    tile.putpixel((x, y), (x * 19, y * 53, 77, 0 if x == y else 160))
            source, output = root / "odd.png", root / "review"
            tile.save(source)
            original = source.read_bytes()
            result = subprocess.run([sys.executable, "-m", "pixelai", "tilecheck", str(source),
                                     "--output", str(output), "--center-seams", "--json"],
                                    capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            center = report["centered_seams"]
            self.assertEqual(center["offset"], [3, 2])
            self.assertEqual((center["seam_right_column"], center["seam_bottom_row"]), (3, 2))
            self.assertEqual(report["status"], "needs_visual_review")
            with Image.open(output / center["image"]) as native, Image.open(output / center["zoom_image"]) as zoom:
                self.assertEqual(native.size, tile.size)
                self.assertEqual(zoom.size, (28, 20))
                for y in range(tile.height):
                    for x in range(tile.width):
                        expected = tile.getpixel(((x - 3) % 7, (y - 2) % 5))
                        self.assertEqual(native.getpixel((x, y)), expected)
                        for zy in range(4):
                            for zx in range(4):
                                self.assertEqual(zoom.getpixel((x * 4 + zx, y * 4 + zy)), expected)
            self.assertEqual(json.loads((output / "seams.json").read_text())["centered_seams"], center)
            self.assertEqual(source.read_bytes(), original)

    def test_centered_wang_is_rejected_and_single_pixel_axis_has_no_internal_seam(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "strip.png"
            Image.new("RGBA", (1, 5), "red").save(source)
            with self.assertRaisesRegex(ValueError, "requires repeat mode"):
                diagnose_tiles(source, root / "bad", "wang16", 4, center_seams=True)
            self.assertFalse((root / "bad").exists())
            center = diagnose_tiles(source, root / "review", center_seams=True)["centered_seams"]
            self.assertIsNone(center["seam_right_column"])
            self.assertEqual(center["seam_bottom_row"], 2)

    def test_profile_distinguishes_equal_peaks_with_different_span_lengths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = {}
            for name, rows in (("speck", [3]), ("band", range(8))):
                tile = Image.new("RGBA", (8, 8), (160, 160, 160, 255))
                for y in rows:
                    tile.putpixel((6, y), (200, 200, 200, 255))
                    tile.putpixel((7, y), (200, 200, 200, 255))
                tile.save(root / f"{name}.png")
                result = subprocess.run(
                    [sys.executable, "-m", "pixelai", "tilecheck", str(root / f"{name}.png"),
                     "--output", str(root / name), "--seam-profile", "--focus", "2"],
                    capture_output=True, text=True, timeout=20,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                output[name] = json.loads(result.stdout)
                profile = output[name]["seam_profile"]
                self.assertEqual(profile["axes"]["horizontal"]["flagged_offsets"], len(rows))
                self.assertEqual(profile["axes"]["horizontal"]["longest_span"], len(rows))
                self.assertIn("centered_seams", output[name])
                with Image.open(root / name / profile["image"]) as sheet, Image.open(
                    root / name / output[name]["centered_seams"]["zoom_image"]
                ) as art:
                    x, y, w, h = profile["artwork_rect"]
                    self.assertEqual(sheet.crop((x, y, x+w, y+h)).tobytes(), art.tobytes())
                    self.assertEqual(sheet.getpixel((x-5, y + ((3+4) % 8) * 4)), (102, 223, 242, 255))
            peaks = [output[name]["focus"]["ranked_pairs"][0]["peak_edge_delta"] for name in output]
            self.assertEqual(peaks, [30.0, 30.0])

    def test_profile_wraps_runs_and_respects_local_texture_and_alpha(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tile = Image.new("RGBA", (8, 8), (160, 160, 160, 255))
            for y in (6, 7, 0, 1):
                for x in (6, 7):
                    tile.putpixel((x, y), (200, 200, 200, 255))
            # Strong edge jump, but the next inner jump is just as strong.
            tile.putpixel((7, 4), (200, 200, 200, 255))
            for x, y, rgb in ((0, 3, 30), (1, 3, 10), (6, 3, 100), (7, 3, 200)):
                tile.putpixel((x, y), (rgb, rgb, rgb, 0))
            tile.save(root / "tile.png")
            info = diagnose_tiles(root / "tile.png", root / "review", seam_profile=True)
            profile = info["seam_profile"]["axes"]["horizontal"]
            self.assertEqual(profile["flagged_offsets"], 4)
            self.assertEqual(profile["spans"], [{"start": 6, "length": 4, "wraps": True}])
            with self.assertRaisesRegex(ValueError, "--seam-profile requires repeat mode"):
                diagnose_tiles(root / "tile.png", root / "bad", "wang16", 4, seam_profile=True)
