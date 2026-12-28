"""Another palette for a finished drawing: it keeps its volume, its edges and its frames, by day and by night."""
import json
import math

from PIL import Image
import pytest

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.color import parse_color
from pixelai.item_library import item_spec
from pixelai.mood import GLOW, grade, palette_at
from pixelai.palettes import get_palette
from pixelai.repaint import repaint, repaint_map
from pixelai.runner import run_frames
from pixelai.tone_ramp import material_ramp, to_oklab

CLEAR = (0, 0, 0, 0)
LAMPS = {parse_color(code) for code in GLOW}


def stripes(*colors, side=6):
    canvas = Canvas(side * len(colors), side)
    canvas.pixels = [color for _ in range(side) for color in colors for _ in range(side)]
    return canvas


def colors_of(path):
    with Image.open(path) as image:
        return {color for _, color in image.convert("RGBA").getcolors(1 << 20) if color[3] == 255}


def paints(name):
    return list(get_palette(name).values())


@pytest.mark.parametrize("palette", ("slso8", "sweetie16", "endesga32", "autumn16", "nyx8"))
@pytest.mark.parametrize("code", ("#6cae4a", "#bf8a5c", "#4a8fd0", "#cf2a34"))
def test_a_ramp_still_climbs(palette, code):
    """Three greens that become one, or that change places, turn a volume into a stain. Two of these palettes have no green."""
    ramp = material_ramp(parse_color(code))[:5]
    table = repaint_map([(stripes(*ramp).pixels, 30)], paints(palette))
    levels = [to_oklab(table[color])[0] for color in ramp]
    assert all(high >= low - 0.02 for low, high in zip(levels, levels[1:])), levels
    assert len({table[color] for color in ramp}) >= 3


def test_bands_do_not_melt_into_what_they_hold():
    """The nearest paint of both browns is the same one. The step between them says that they are two things."""
    wood, band = (96, 60, 38, 255), (140, 92, 60, 255)
    only = [(20, 20, 30, 255), (110, 70, 45, 255), (200, 140, 90, 255), (240, 230, 210, 255)]
    nearest = {color: min(only, key=lambda paint: math.dist(to_oklab(color), to_oklab(paint))) for color in (wood, band)}
    assert nearest[wood] == nearest[band]
    table = repaint_map([(stripes(wood, band, wood, band).pixels, 24)], only)
    assert table[wood] != table[band]


def test_fog_stays_fog():
    """Pale tones are not stretched until they fill the palette."""
    fog = [(176, 186, 198, 255), (186, 196, 206, 255), (196, 205, 214, 255)]
    table = repaint_map([(stripes(*fog).pixels, 18)], paints("sweetie16"))
    assert min(to_oklab(paint)[0] for paint in table.values()) > 0.6


def test_all_frames_share_one_table_and_the_shape_does_not_move():
    frames = run_frames(item_spec("potion", [], 16)[0] | {"frame_count": 3})[0]
    before = [list(frame.pixels) for frame in frames]
    repaint(frames, paints("sweetie16"))
    pairs = {(old, new) for pixels, frame in zip(before, frames) for old, new in zip(pixels, frame.pixels)}
    assert len({old for old, _ in pairs}) == len(pairs), "one color of the drawing became two"
    assert {new for old, new in pairs if old[3] == 255} <= set(paints("sweetie16"))
    assert all(old[3] == new[3] for old, new in pairs)


def test_glass_and_hidden_colors_get_a_paint_too():
    glass, hidden = (90, 160, 220, 120), (30, 140, 60, 255)
    table = repaint_map([([(200, 40, 40, 255)] * 8 + [glass] * 8, 4)], paints("pico8"), [hidden])
    assert table[glass][3] == 120 and table[glass][:3] in {paint[:3] for paint in paints("pico8")}
    assert table[hidden] in paints("pico8")


def test_an_empty_drawing_and_a_palette_of_one_color():
    assert repaint_map([([CLEAR] * 16, 4)], paints("pico8")) == {}
    with pytest.raises(ValueError, match="2 colors or more"):
        repaint_map([([(9, 9, 9, 255)] * 16, 4)], [(1, 2, 3, 255)])


def test_a_palette_that_is_too_short_is_reported():
    spec = {"width": 160, "height": 90, "ops": [{"op": "landscape", "biome": "coast"}]}
    assert any("edges" in text for text in run_frames({**spec, "repaint": "gameboy"})[0][0].warnings)
    assert not any("edges" in text for text in run_frames({**spec, "repaint": "endesga32"})[0][0].warnings)


VILLAGE = {"width": 96, "height": 64, "style": "lineless", "auto_pad": False, "repaint": "sweetie16",
           "ops": [{"op": "terrain", "kind": "map", "tile_size": 16, "rows": ["gggggg", "ggddgg", "wwddgg", "wwggga"]}]}


def test_a_night_is_the_same_painting_with_every_color_moved():
    """Painted after the hour, a night loses trees and houses in the few dark colors of a palette."""
    day, night = (run_frames({**VILLAGE, **more})[0][0].pixels for more in ({}, {"mood": "night"}))
    assert set(day) <= set(paints("sweetie16"))
    assert set(night) <= {grade(color, "night") for color in paints("sweetie16")}
    seen = {}
    assert all(seen.setdefault(old, new) == new for old, new in zip(day, night)), "a color of the day became two at night"


def test_lamps_stay_lit():
    fire = {"op": "scenery", "kind": "campfire", "x": 40, "y": 20, "size": 16}
    spec = {**VILLAGE, "ops": [*VILLAGE["ops"], fire]}
    assert LAMPS & set(run_frames({**spec, "mood": "night"})[0][0].pixels)
    assert not (LAMPS - set(paints("sweetie16"))) & set(run_frames(spec)[0][0].pixels), "by day a flame is one more thing to paint"


def test_a_landscape_brings_its_own_hour():
    spec = {"width": 160, "height": 90, "repaint": "autumn16", "ops": [{"op": "landscape", "biome": "hills", "hour": "dusk"}]}
    canvas = run_frames(spec)[0][0]
    assert canvas.hour == "dusk"
    assert set(canvas.pixels) <= set(palette_at(paints("autumn16"), "dusk"))
    assert palette_at(paints("autumn16"), "noon") == palette_at(paints("autumn16"), None) == paints("autumn16")


@pytest.mark.parametrize("request_text", ("espada", "gallina", "casa para mapa", "caballero", "arbusto 16x16", "seta 32x32"))
def test_new_paints_any_recipe(request_text, tmp_path, capsys):
    """The option used to change nothing in most recipes, and animals ended in an error."""
    assert main(["new", request_text, "--palette", "sweetie16", "-o", str(tmp_path / "a")]) == 0
    result = json.loads(capsys.readouterr().out)
    assert colors_of(tmp_path / "a" / "sprite.png") <= set(paints("sweetie16")), result["route"]


def test_new_takes_a_file_and_the_spec_finds_it(tmp_path, capsys):
    pal = tmp_path / "pal" / "six.hex"
    pal.parent.mkdir()
    pal.write_text("1a1423\n684756\n96705b\nab8476\ne8c9a0\nfff4e0\n", encoding="utf-8")
    assert main(["new", "cofre", "--palette", str(pal), "-o", str(tmp_path / "art" / "chest")]) == 0
    spec = tmp_path / "art" / "chest" / "spec.json"
    assert json.loads(spec.read_text(encoding="utf-8"))["repaint"] == "../../pal/six.hex"
    assert main(["render", str(spec), "-o", str(tmp_path / "again.png")]) == 0
    assert colors_of(tmp_path / "again.png") == colors_of(tmp_path / "art" / "chest" / "sprite.png") <= set(paints(str(pal)))


def test_a_tileset_a_landscape_and_a_pack_take_the_same_palette(tmp_path, capsys):
    want = set(paints("endesga32"))
    assert main(["tileset", "hierba y agua", "--palette", "endesga32", "-o", str(tmp_path / "tiles")]) == 0
    assert colors_of(tmp_path / "tiles" / "tileset.png") <= want
    assert main(["landscape", "colinas", "--palette", "endesga32", "--size", "160x90", "-o", str(tmp_path / "land")]) == 0
    assert colors_of(tmp_path / "land" / "landscape.png") <= want
    assert all(colors_of(plane) <= want for plane in (tmp_path / "land" / "layers").glob("*.png"))
    for name in ("sword", "apple"):
        assert main(["new", name, "-o", str(tmp_path / "raw" / name)]) == 0
    assert main(["palette", "share", str(tmp_path / "raw"), "--palette", "endesga32", "-o", str(tmp_path / "pack")]) == 0
    assert all(colors_of(sprite) <= want for sprite in (tmp_path / "pack").glob("*.png")) and len(list((tmp_path / "pack").glob("*.png"))) == 2


@pytest.mark.parametrize("hour", ("noon", "night"))
def test_a_painted_landscape_is_drawn_again_from_its_spec(hour, tmp_path, capsys):
    out = tmp_path / "land"
    assert main(["landscape", "--biome", "coast", "--hour", hour, "--palette", "sweetie16", "--size", "160x90", "-o", str(out)]) == 0
    assert main(["render", str(out / "spec.json"), "-o", str(tmp_path / "again.png")]) == 0
    with Image.open(out / "landscape.png") as first, Image.open(tmp_path / "again.png") as second:
        assert first.convert("RGBA").tobytes() == second.convert("RGBA").tobytes()


def test_a_misspelled_field_is_named(tmp_path, capsys):
    warnings = run_frames({**item_spec("coin", [], 16)[0], "repant": "sweetie16"})[0][0].warnings
    assert any("repant" in text and "repaint" in text for text in warnings)
