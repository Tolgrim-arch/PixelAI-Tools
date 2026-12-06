"""Check recipe and CLI access to the built-in RPG reference palette."""
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from pixelai.cli import main
from pixelai.palettes import get_palette, search_palettes


class TestRetroRPGPalette(unittest.TestCase):
    def test_palette_registry(self) -> None:
        palette = get_palette("retro_rpg24")
        self.assertEqual(len(palette), 24)
        self.assertEqual(len(set(palette.values())), 24)
        self.assertTrue(all(rgba[3] == 255 for rgba in palette.values()))
        self.assertEqual(palette["ink"], (0, 0, 0, 255))
        self.assertEqual(palette["sky"], (41, 173, 253, 255))
        result, = search_palettes("retro_rpg24")
        self.assertEqual(result["count"], 24)

    def test_named_palette_renders_exact_fills(self) -> None:
        roles = dict(i="ink", f="cream", h="sky", u="blue")
        spec = {
            "width": 7, "height": 4, "palette": "retro_rpg24", "style": "lineless",
            "ops": [{"op": "grid", "x": 1, "y": 1,
                     "rows": ["ifhui", "iiiii"], "colors": roles}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            recipe = Path(tmp) / "sprite.json"
            recipe.write_text(json.dumps(spec), encoding="utf-8")
            out = Path(tmp) / "sprite.png"
            self.assertEqual(main(["validate", str(recipe)]), 0)
            self.assertEqual(main(["render", str(recipe), "-o", str(out)]), 0)
            palette = get_palette("retro_rpg24")
            with Image.open(out) as loaded:
                rgba = loaded.convert("RGBA")
                self.assertEqual(rgba.size, (7, 4))
                self.assertEqual(rgba.getpixel((0, 0)), (0, 0, 0, 0))
                for x, key in enumerate("ifhui", 1):
                    self.assertEqual(rgba.getpixel((x, 1)), palette[roles[key]])
