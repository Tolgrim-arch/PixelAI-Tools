"""Interface kits: slices resize exactly, bar layers rebuild the bar, and a sentence gives a full set."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from pixelai.cli import main
from pixelai.tone_ramp import to_oklch
from pixelai.ui_kit import GROUPS, RESOURCES, kit_parts, _sized, build_kit, complete_look, is_interface, parse_request, part_image, slice_image
from pixelai.ui_look import FRAMES, PATTERNS, STYLES
from pixelai.ui_parts import BUTTON_STATES, ICONS, PART_STATES, PARTS, paint_part
from pixelai.ui_shapes import SHAPES
from pixelai.ui_text import text_pixels


def run(*argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(list(argv))
    return code, json.loads(out.getvalue()) if out.getvalue().strip() else None


class SliceTest(unittest.TestCase):
    def test_a_resized_slice_equals_a_native_render(self):
        for style in STYLES:
            for pattern in PATTERNS:
                look = complete_look({"style": style, "pattern": pattern})
                ops = [{"part": "panel", "w": 0, "h": 0}, {"part": "bar", "w": 72, "h": 14, "layer": "under"},
                       {"part": "bar", "w": 72, "h": 14, "layer": "progress"}]
                ops += [{"part": "button", "state": state, "w": 0, "h": 20} for state in BUTTON_STATES]
                for op in ops:
                    source = _sized(op, look)
                    image, info = part_image(source)
                    for w, h in ((97, 81), (63, 64)):
                        h = h if op["part"] == "panel" else image.height
                        with self.subTest(style=style, pattern=pattern, op=op, size=(w, h)):
                            native = part_image({**source, "w": w, "h": h})[0]
                            self.assertEqual(slice_image(image, info["slice"], w, h).tobytes(), native.tobytes())

    def test_a_divided_bar_offers_no_slice(self):
        self.assertNotIn("slice", paint_part({"part": "bar", "w": 73, "h": 10, "segments": 10})[3])


class PartTest(unittest.TestCase):
    def test_every_part_state_and_shape_draws_inside_its_box(self):
        ops = [{"part": part} for part in PARTS if part != "label"]
        ops += [{"part": part, "state": state} for part, states in PART_STATES.items() for state in states]
        ops += [{"part": "gauge", "shape": shape, "w": w, "level": level}
                for shape in SHAPES for w in (12, 13, 17, 24, 37) for level in (0, 0.5, 1)]
        ops += [{"part": "button", "icon": icon, "w": 22, "h": 22} for icon in ICONS] + [{"part": "label", "label": "Año"}]
        for style in STYLES:
            for op in ops:
                with self.subTest(style=style, op=op):
                    grid, w, h, _ = paint_part({"style": style, **op})
                    self.assertTrue(grid)
                    self.assertTrue(all(0 <= x < w and 0 <= y < h for x, y in grid))
                    self.assertTrue(all(color[3] == 255 for color in grid.values()))

    def test_a_game_can_rebuild_any_level_from_the_layers(self):
        for style in ("metal", "arcane", "cozy"):
            bar = {"style": style, "part": "bar", "w": 72, "h": 14, "accent": "#c8262c"}
            under, info = part_image({**bar, "layer": "under"})
            progress, tip = (part_image({**bar, "layer": layer})[0] for layer in ("progress", "tip"))
            for level in (0.3, 0.5, 0.7):
                end = info["fill"][0] + round(info["fill"][2] * level)
                built = under.copy()
                built.alpha_composite(progress.crop((0, 0, end, progress.height)))
                built.alpha_composite(tip, (end - tip.width, 0))
                self.assertEqual(built.tobytes(), part_image({**bar, "level": level})[0].tobytes(), (style, level))

    def test_the_last_point_of_health_is_visible(self):
        empty = paint_part({"part": "bar", "level": 0})[0]
        self.assertNotEqual(empty, paint_part({"part": "bar", "level": 0.001})[0])

    def test_full_and_empty_differ_in_value_not_only_in_hue(self):
        for frame in FRAMES:
            for color in ("#c8262c", "#2c62d0", "#3fa648", "#e0a52a"):
                op = {"part": "gauge", "shape": "orb", "w": 28, "frame": frame, "accent": color}
                full, empty = (paint_part({**op, "level": level})[0][14, 18] for level in (1, 0))
                self.assertGreater(to_oklch(full)[0] - to_oklch(empty)[0], 0.12)

    def test_states_keep_the_size_so_the_layout_does_not_jump(self):
        for style in STYLES:
            sizes = {paint_part({"part": "button", "style": style, "state": s, "label": "Sí"})[1:3] for s in BUTTON_STATES}
            self.assertEqual(sizes, {(56, 20)})

    def test_kit_pieces_stay_small_and_only_long_ones_pass_32_pixels(self):
        for name, op in kit_parts(GROUPS, list(RESOURCES), [], RESOURCES).items():
            _, w, h, _ = paint_part(_sized(op, complete_look({"style": "metal"})))
            self.assertLessEqual(h, 32 if op["part"] != "panel" else 64, name)
            if op["part"] not in ("panel", "bar", "button", "tab", "banner", "crest", "divider"):
                self.assertLessEqual(w, 32, name)

    def test_text_inside_a_panel_has_no_outline(self):
        plain = paint_part({"part": "label", "style": "cozy", "label": "Sonido", "on": "panel"})[0]
        self.assertEqual(len(set(plain.values())), 1)
        self.assertEqual(len(plain), len(text_pixels("Sonido")[0]))

    def test_errors_say_what_to_do(self):
        for op, words in (({"part": "button", "w": 30, "label": "Continuar"}, "wider"), ({"part": "slider"}, "Choose from"),
                          ({"part": "slot", "level": 1}, "does not use level"), ({"part": "button", "state": "on"}, "normal"),
                          ({"part": "bar", "segments": 90}, "segments"), ({"part": "panel", "w": 10}, "at least"),
                          ({"part": "bar", "level": 2}, "level"), ({"part": "panel", "frame": "mithril"}, "silver"),
                          ({"part": "label", "label": "日本"}, "no glyph")):
            with self.subTest(op=op), self.assertRaises(ValueError) as caught:
                paint_part(op)
            self.assertIn(words, str(caught.exception))

    def test_accents_are_drawn(self):
        for accented, plain in (("á", "a"), ("ñ", "n"), ("Ñ", "N"), ("ü", "u"), ("É", "E")):
            self.assertGreater(len(text_pixels(accented)[0]), len(text_pixels(plain)[0]))


class RequestTest(unittest.TestCase):
    def test_a_sentence_selects_look_and_parts(self):
        found = parse_request("barra de vida dorada")
        self.assertEqual((found["groups"], found["resources"], found["look"]), (["bar"], ["health"], {"frame": "gold"}))
        self.assertEqual(parse_request("orbes azules de vida")["fill"], "#3b6fd1")
        self.assertEqual(parse_request('botón "Jugar" verde')["labels"], ["Jugar"])
        self.assertEqual(parse_request("interfaz de granja")["look"]["style"], "cozy")
        self.assertEqual(parse_request("menú mágico morado")["look"], {"style": "arcane"})
        self.assertEqual(parse_request("panel con lunares")["ignored"], ["lunares"])

    def test_items_with_similar_names_stay_items(self):
        for text in ("barra de oro", "corazón", "poción de vida", "orbe de fuego", "espada de vida", "caja de madera"):
            self.assertFalse(is_interface(text), text)
        for text in ("barra de vida", "red button", "HUD medieval", "menú de pausa", "orbe de maná", "health bar"):
            self.assertTrue(is_interface(text), text)

    def test_kit_files_atlas_and_edit_loop(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "kit"
            code, result = run("new", "interfaz de fantasía dorada", "-o", str(out))
            self.assertEqual((code, result["route"]), (0, "interface"))
            manifest = json.loads((out / "manifest.json").read_text())
            with Image.open(out / "atlas.png") as image:
                atlas = image.convert("RGBA")
            for name, part in manifest["parts"].items():
                x, y, w, h = part["region"]
                with Image.open(out / part["file"]) as image:
                    self.assertEqual(atlas.crop((x, y, x + w, y + h)).tobytes(), image.convert("RGBA").tobytes(), name)
            kit = json.loads((out / "kit.json").read_text())
            before = (out / "parts/button_normal.png").read_bytes()
            kit["look"]["accent"] = "#3b6fd1"
            (out / "kit.json").write_text(json.dumps(kit))
            self.assertEqual(run("ui", str(out / "kit.json"))[0], 0)
            self.assertNotEqual(before, (out / "parts/button_normal.png").read_bytes())

    def test_a_part_name_cannot_leave_the_directory(self):
        with tempfile.TemporaryDirectory() as root, self.assertRaises(ValueError):
            build_kit({"look": {"style": "metal"}, "parts": {"../x": {"part": "panel"}}}, Path(root))

    def test_the_op_renders_from_a_spec(self):
        with tempfile.TemporaryDirectory() as root:
            spec = Path(root) / "spec.json"
            spec.write_text(json.dumps({"width": 80, "height": 20, "style": "lineless", "auto_pad": False,
                                        "ops": [{"op": "ui_part", "part": "bar", "x": 4, "y": 3, "level": 0.4}]}))
            self.assertEqual(run("render", str(spec), "-o", str(Path(root) / "a.png"), "--json")[0], 0)
            with Image.open(Path(root) / "a.png") as image:
                self.assertEqual(image.getbbox(), (4, 3, 76, 17))


if __name__ == "__main__":
    unittest.main()
