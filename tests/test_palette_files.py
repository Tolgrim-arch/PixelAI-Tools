"""Palettes in files: what painting programs write is read, and what the tool writes is read again."""
import json

from PIL import Image
import pytest

from pixelai.color import parse_color
from pixelai.palette_files import is_palette_file, read_palette, write_palette
from pixelai.palettes import get_palette, palette_for, resolve_palette

INK, RED, SAND = "#1a1423", "#b53636", "#e8c9a0"
FILES = {
    "list.json": json.dumps([INK, RED, SAND]),
    "names.json": json.dumps({"ink": INK, "red": RED, "sand": SAND}),
    "whole.json": json.dumps({"name": "mine", "colors": {"ink": INK, "red": RED, "sand": SAND}}),
    "lospec.json": json.dumps({"name": "mine", "author": "me", "colors": [INK[1:], RED[1:], SAND[1:]]}),
    "lospec.hex": "1a1423\nb53636\ne8c9a0\n",
    "sharp.hex": "\ufeff#1a1423\r\n#b53636\r\n\r\n#e8c9a0\r\n",
    "gimp.gpl": "GIMP Palette\nName: mine\nColumns: 4\n#\n 26  20  35\tink\n181  54  54\tred\n232 201 160\tsand\n",
    "nameless.gpl": "GIMP Palette\n#\n26 20 35 Untitled\n181 54 54 Untitled\n232 201 160 Untitled\n",
    "jasc.pal": "JASC-PAL\n0100\n3\n26 20 35\n181 54 54\n232 201 160\n",
}


@pytest.mark.parametrize("name", FILES)
def test_every_format_gives_the_same_colors(name, tmp_path):
    path = tmp_path / name
    path.write_text(FILES[name], encoding="utf-8")
    found = read_palette(path)
    assert list(found.values()) == [parse_color(code) for code in (INK, RED, SAND)]
    assert list(found) == (["ink", "red", "sand"] if name in ("names.json", "whole.json", "gimp.gpl") else ["0", "1", "2"])
    assert get_palette(str(path)) == found and resolve_palette(str(path)) == found


def test_a_strip_of_colors_is_a_palette_and_a_photo_is_not(tmp_path):
    strip = Image.new("RGBA", (4, 1))
    strip.putdata([parse_color(INK), parse_color(RED), parse_color(SAND), (0, 0, 0, 0)])
    strip.save(tmp_path / "strip.png")
    assert list(read_palette(tmp_path / "strip.png").values()) == [parse_color(code) for code in (INK, RED, SAND)]
    photo = Image.new("RGB", (64, 64))
    photo.putdata([(x * 4, y * 4, x ^ y) for y in range(64) for x in range(64)])
    photo.save(tmp_path / "photo.png")
    with pytest.raises(ValueError, match="a picture, not a palette"):
        read_palette(tmp_path / "photo.png")


@pytest.mark.parametrize("name, text, said", (("empty.hex", "", "has no colors"), ("empty.json", "{}", "has no colors"), ("numbers.json", "[1, 2]", "has no colors"),
                                              ("long.hex", "".join(f"{k:06x}\n" for k in range(300)), "256 at most"), ("one.txt", "1a1423", "ends in")))
def test_a_bad_file_says_what_to_write(name, text, said, tmp_path):
    (tmp_path / name).write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=said):
        read_palette(tmp_path / name)


def test_a_missing_file_and_an_unknown_name(tmp_path):
    with pytest.raises(ValueError, match="No palette file"):
        get_palette(str(tmp_path / "nothing.hex"))
    with pytest.raises(ValueError, match="Unknown palette 'sweety'"):
        get_palette("sweety")


def test_what_is_written_is_read_again_with_its_names(tmp_path):
    names = {"ink": parse_color(INK), "roof": parse_color(RED), "roof_l": parse_color(SAND), "cloth": parse_color(RED)}
    used = write_palette([], tmp_path, "mine", "My place", names)
    assert used == [parse_color(code) for code in (INK, RED, SAND)]
    assert read_palette(tmp_path / "mine.json") == names
    assert list(read_palette(tmp_path / "mine.hex").values()) == used
    assert read_palette(tmp_path / "mine.gpl") == {"ink": used[0], "roof": used[1], "roof_l": used[2]}


def test_a_spec_names_the_file_from_its_own_folder(tmp_path):
    (tmp_path / "pal").mkdir()
    (tmp_path / "pal" / "mine.hex").write_text("1a1423\nb53636\n", encoding="utf-8")
    assert palette_for(str(tmp_path / "pal" / "mine.hex"), tmp_path / "art" / "sword") == "../../pal/mine.hex"
    assert palette_for("Sweetie16", tmp_path) == "sweetie16"
    assert is_palette_file("a/b.GPL") and not is_palette_file("sweetie16") and not is_palette_file({"ink": INK})
