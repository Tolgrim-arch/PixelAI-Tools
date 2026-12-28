"""Unit tests for expanded palettes and bitmap text CLI."""

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from pixelai.cli import main
from pixelai.palettes import get_palette, search_palettes
from pixelai.text_cli import render_bitmap_text


class TestPalettesAndText(unittest.TestCase):
    def test_expanded_palettes_and_search(self) -> None:
        all_pals = search_palettes("")
        self.assertGreaterEqual(len(all_pals), 12)
        dungeon = get_palette("dungeon16")
        self.assertEqual(len(dungeon), 16)
        matches = search_palettes("cozy")
        self.assertTrue(any(m["name"] == "cozy24" for m in matches))
        self.assertEqual(main(["palette", "list", "--json"]), 0)
        self.assertEqual(main(["palette", "search", "16-color", "--json"]), 0)

    def test_bitmap_text_rendering_and_cli(self) -> None:
        img = render_bitmap_text("HP 99", font="3x5", color="#ffffff", outline="#21181b", scale=2)
        self.assertGreater(img.width, 20)
        self.assertGreater(img.height, 10)

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "banner.png"
            rc = main([
                "text", "FARM PACK",
                "-o", str(out),
                "--font", "5x7",
                "--color", "#fff5e4",
                "--outline", "#21181b",
                "--shadow", "#140c1c",
                "--scale", "3",
                "--json",
            ])
            self.assertEqual(rc, 0)
            self.assertTrue(out.exists())
            with Image.open(out) as loaded:
                self.assertGreater(loaded.width, 100)



def test_a_request_names_a_console_in_plain_words(tmp_path):
    from pixelai.palettes import palette_in
    from pixelai.sprite_cli import new_sprite

    for text, name, rest in (("espada estilo Game Boy", "gameboy", "espada"), ("pueblo con la paleta pico-8", "pico8", "pueblo"),
                             ("bosque nevado sweetie 16 de noche", "sweetie16", "bosque nevado de noche"), ("retro rpg 24 slime", "retro_rpg24", "slime"),
                             ("slime with the nyx8 palette", "nyx8", "slime"), ("8 monedas de oro", None, "8 monedas de oro"), ("castillo", None, "castillo")):
        assert palette_in(text) == (name, rest)
    assert search_palettes("game boy")[0]["name"] == "gameboy"
    result = new_sprite("espada estilo Game Boy", tmp_path / "sword")
    assert result["repaint"] == "gameboy" and "warnings" not in result


if __name__ == "__main__":
    unittest.main()
