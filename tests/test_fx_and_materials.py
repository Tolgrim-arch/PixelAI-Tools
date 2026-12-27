"""Tests for reusable post-processing FX, material recoloring, directional selout, and library imports."""

import json
import tempfile
import unittest
from pathlib import Path

from pixelai import cli, filters, fx, item_library
from pixelai.canvas import Canvas
from pixelai.color import TRANSPARENT
from pixelai.exporter import export_png
from pixelai.runner import run_frames, run_spec


class TestFxAndMaterials(unittest.TestCase):
    def _apple_spec(self, **extra):
        spec = {
            "width": 24,
            "height": 24,
            "palette": "cozy24",
            "style": "ext_outline",
            "ops": [
                {"op": "item_rig", "kind": "apple", "x": 0, "y": 0, "size": 24, "shine": True}
            ],
        }
        spec.update(extra)
        return spec

    def test_sheen_sweep_mask_strict_and_animates(self):
        base = run_spec(self._apple_spec())
        frames = fx.apply_fx_pipeline(
            [base],
            [{"type": "sheen_sweep", "color": "#fff7b8", "width": 3, "blend": "add", "pause_frames": 2}],
            total_frames=8,
        )
        self.assertEqual(len(frames), 8)
        # Transparent background pixels in base must remain transparent in all frames
        bg_indices = [i for i, px in enumerate(base.pixels) if px[3] == 0]
        for frame in frames:
            for idx in bg_indices:
                self.assertEqual(frame.pixels[idx], TRANSPARENT)
        # Active sweep frames should differ from paused final frame
        self.assertNotEqual(frames[2].pixels, frames[7].pixels)

    def test_composable_fx_suite(self):
        base = run_spec(self._apple_spec())
        frames = fx.apply_fx_pipeline(
            [base],
            [
                {"type": "aura_glow", "color": "#ffe68090", "radius": 1},
                {"type": "float_bob", "amplitude": 2},
                {"type": "sparkle_glint", "count": 3, "seed": 7},
                {"type": "hit_flash", "frames": [0]},
            ],
            total_frames=8,
        )
        self.assertEqual(len(frames), 8)
        unique_frames = {tuple(f.pixels) for f in frames}
        self.assertGreaterEqual(len(unique_frames), 4)

    def _item(self, name, size=16):
        spec = item_library.item_spec(name, [], size, outline="ink")[0]
        return run_spec({**spec, "color_limit": 16})

    def _changed(self, base, frame):
        return [(i % base.width, i // base.width) for i, (a, b) in enumerate(zip(base.pixels, frame.pixels)) if a != b]

    def test_sheen_travels_along_a_diagonal_blade(self):
        for size in (16, 32):
            with self.subTest(size=size):
                sword = self._item("sword", size)
                frames = fx.apply_fx_pipeline([sword], [{"type": "sheen_sweep"}])
                lit = [spots for spots in (self._changed(sword, frame) for frame in frames) if spots]
                inside = sum(1 for px in sword.pixels if px[3])
                self.assertGreaterEqual(len(lit), 5)
                self.assertLess(max(map(len, lit)), inside * 0.3)  # a band, never the whole blade at once
                way = [sum(x - y for x, y in spots) / len(spots) for spots in lit]
                self.assertEqual(way, sorted(way))  # from the hilt to the tip

    def test_sheen_is_thin_wide_thin_and_adds_no_color(self):
        gem = self._item("gem")
        frames = fx.apply_fx_pipeline([gem], [{"type": "sheen_sweep"}])
        bands = [len({x + y for x, y in self._changed(gem, frame)}) for frame in frames]
        bands = [n for n in bands if n]
        self.assertGreater(max(bands), bands[0])
        self.assertGreater(max(bands), bands[-1])
        self.assertLessEqual({px for frame in frames for px in frame.pixels}, set(gem.pixels))

    def test_sheen_leaves_wood_dull_unless_there_is_nothing_else(self):
        axe = self._item("axe")
        spots = {axe.pixels[y * axe.width + x] for frame in fx.apply_fx_pipeline([axe], [{"type": "sheen_sweep"}])
                 for x, y in self._changed(axe, frame)}
        self.assertTrue(spots)
        self.assertFalse([color for color in spots if fx.is_dull(color)])
        everywhere = fx.apply_fx_pipeline([axe], [{"type": "sheen_sweep", "on": "all"}])
        self.assertTrue([1 for frame in everywhere for x, y in self._changed(axe, frame)
                         if fx.is_dull(axe.pixels[y * axe.width + x])])
        plank = self._item("plank")
        self.assertTrue(any(self._changed(plank, frame) for frame in fx.apply_fx_pipeline([plank], [{"type": "sheen_sweep"}])))

    def test_hit_flash_is_one_flat_color_inside_the_border(self):
        sword = self._item("sword")
        flash, _, after = fx.apply_fx_pipeline([sword], [{"type": "hit_flash", "frames": [0, 1]}], total_frames=3)
        self.assertEqual(after.pixels, sword.pixels)
        inside = {px for before, px in zip(sword.pixels, flash.pixels) if before != px}
        self.assertEqual(inside, {(255, 255, 255, 255)})
        self.assertTrue(set(flash.pixels) - inside - {TRANSPARENT})  # the border keeps it readable on snow

    def test_aura_is_flat_and_never_transparent(self):
        potion = self._item("potion")
        frames = fx.apply_fx_pipeline([potion], [{"type": "aura_glow", "color": "#bd7ef2b0", "radius": 2}])
        self.assertEqual({px[3] for frame in frames for px in frame.pixels}, {0, 255})
        self.assertLessEqual(len({px for frame in frames for px in frame.pixels} - set(potion.pixels)), 3)
        sizes = {sum(1 for px in frame.pixels if px[3]) for frame in frames}
        self.assertGreater(len(sizes), 1)  # it breathes

    def test_sheen_ignores_an_aura_that_came_first(self):
        potion = self._item("potion")
        both = [{"type": "aura_glow", "radius": 1, "pulse": False}, {"type": "sheen_sweep"}]
        glow = fx.apply_fx_pipeline([potion], both[:1], total_frames=1)[0]
        for frame in fx.apply_fx_pipeline([potion], both):
            for x, y in self._changed(glow, frame):
                self.assertTrue(potion.pixels[y * potion.width + x][3], "the band painted the aura")

    def test_loops_of_different_length_share_a_file(self):
        coin = self._item("coin")
        frames = fx.apply_fx_pipeline([coin], [{"type": "float_bob", "amplitude": 2}], total_frames=24)
        self.assertEqual(frames[0].pixels, frames[8].pixels)
        self.assertNotEqual(frames[0].pixels, frames[2].pixels)
        once = fx.apply_fx_pipeline([coin], [{"type": "float_bob", "amplitude": 2, "cycles": 1}], total_frames=24)
        self.assertTrue(once[6].pixels != once[14].pixels and frames[6].pixels == frames[14].pixels)

    def test_a_shine_passes_fast_and_then_rests(self):
        sheen = [{"type": "sheen_sweep"}]
        coin = self._item("coin")
        frames = fx.apply_fx_pipeline([coin], sheen)
        times = fx.timing(sheen, frames)
        self.assertEqual(len(times), len(frames))
        moving = [ms for ms, frame in zip(times, frames) if frame.pixels != coin.pixels]
        resting = [ms for ms, frame in zip(times, frames) if frame.pixels == coin.pixels]
        self.assertLessEqual(max(moving), 70)
        self.assertGreater(sum(resting), 2 * sum(moving))
        self.assertEqual(len(set(fx.timing([*sheen, {"type": "float_bob"}], frames))), 1)

    def test_glints_take_turns_and_keep_their_distance(self):
        coin = self._item("coin", 32)
        frames = fx.apply_fx_pipeline([coin], [{"type": "sparkle_glint", "count": 3}], total_frames=12)
        lit = [self._changed(coin, frame) for frame in frames]
        self.assertLessEqual(max(len(spots) for spots in lit), 13)  # never two big crosses at once
        self.assertGreaterEqual(sum(1 for spots in lit if spots), 8)

    def test_unknown_fx_says_what_exists(self):
        with self.assertRaisesRegex(ValueError, "sheen_sweep"):
            fx.apply_fx_pipeline([Canvas(8, 8)], [{"type": "shine"}], total_frames=2)

    def test_bounce_and_wind_sway_keep_shadow_anchored(self):
        c = Canvas(16, 16)
        c.mark_shadow = True
        c.mark_no_outline = True
        c.draw_ellipse(8, 13, 4, 1, (33, 24, 27, 64), filled=True)
        c.mark_shadow = False
        c.mark_no_outline = False
        c.draw_rect(6, 5, 4, 7, (88, 156, 76, 255))

        bounced = fx.apply_bounce(c, frame_idx=2, total_frames=8, height=3, squash=True)
        swayed = fx.apply_wind_sway(c, frame_idx=2, total_frames=8, amplitude=1)
        for idx in c.shadow_pixels:
            self.assertEqual(bounced.pixels[idx], c.pixels[idx])
            self.assertEqual(swayed.pixels[idx], c.pixels[idx])

    def test_recolor_material_gold_apple(self):
        red_apple = run_spec(self._apple_spec())
        gold_apple = run_spec(self._apple_spec(material="gold_specular"))
        self.assertNotEqual(red_apple.pixels, gold_apple.pixels)
        # Gold apple should contain bright warm highlight tones (R > 230, G > 200)
        gold_highlights = [
            px for px in gold_apple.pixels if px[3] > 0 and px[0] > 230 and px[1] > 200
        ]
        self.assertTrue(gold_highlights)

    def test_directional_selout_and_style_profile(self):
        flat = run_spec(self._apple_spec())
        cozy = run_spec(self._apple_spec(style_profile="cozy_modern"))
        self.assertNotEqual(flat.pixels, cozy.pixels)
        # Directional selout should still keep a clean non-empty silhouette
        opaque = sum(1 for px in cozy.pixels if px[3] > 0)
        self.assertGreater(opaque, 50)

    def test_library_imports_and_ramp_shift(self):
        spec = {
            "width": 32,
            "height": 32,
            "imports": ["@foliage/leaf_clusters", "@fx/gold_enchant"],
            "style": "ext_outline",
            "ops": [
                {"op": "stamp", "def": "leaf_cluster_md", "x": 6, "y": 10, "ramp_shift": -1},
                {"op": "stamp", "def": "leaf_cluster_md", "x": 12, "y": 6, "ramp_shift": 1},
                {"op": "stamp", "def": "leaf_tuft", "x": 14, "y": 14},
            ],
        }
        frames, names = run_frames(spec)
        self.assertEqual(len(frames), 12)  # Inferred from sheen_sweep in @fx/gold_enchant
        self.assertEqual(names[0], "frame_0")

    def test_cli_fx_on_finished_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            png_path = tmp_dir / "apple.png"
            gif_path = tmp_dir / "golden_apple.gif"
            export_png(run_spec(self._apple_spec()), png_path)

            rc = cli.main([
                "fx",
                str(png_path),
                "-o",
                str(gif_path),
                "--preset",
                "@fx/gold_enchant",
                "--fps",
                "10",
            ])
            self.assertEqual(rc, 0)
            self.assertTrue(gif_path.exists())
            self.assertGreater(gif_path.stat().st_size, 200)


if __name__ == "__main__":
    unittest.main()
