"""A palette for a place: what a request means, what never gets lost, and what the command leaves on disk."""
import json
import math

from PIL import Image
import pytest

from pixelai.cli import main
from pixelai.color import parse_color
from pixelai.palette_critique import critique
from pixelai.palette_design import COMMON, FEW, MANY, design, own_colors, read_place, with_colors
from pixelai.palette_places import PLACES
from pixelai.palettes import get_palette
from pixelai.tone_ramp import to_oklab, to_oklch


@pytest.mark.parametrize("request_text, place, hour, rest", (
    ("bosque de otoño", "autumn", None, []), ("paleta para un juego de mazmorras de noche", "dungeon", "night", []), ("Snowy village at sunset", "snow", "sunset", []),
    ("castillo embrujado", "haunted", None, []), ("cueva de cristal", "crystal", None, []), ("cueva", "dungeon", None, []), ("isla volcánica", "volcano", None, []),
    ("ruinas submarinas", "sea", None, []), ("estación espacial", "space", None, []), ("taberna", "indoors", None, []), ("bosque con dragones", "forest", None, ["dragones"]),
    ("algo raro", None, None, ["algo", "raro"])))
def test_a_request_names_a_place(request_text, place, hour, rest):
    assert read_place(request_text) == (place, hour, rest)


@pytest.mark.parametrize("size", (FEW, 16, 24, 32, MANY))
def test_every_place_passes_its_own_critique(size):
    for name, place in PLACES.items():
        found = design(place, size)
        assert not critique(found.values())["issues"], name
        assert len(set(found.values())) == size if size <= 24 else len(set(found.values())) <= size, name


@pytest.mark.parametrize("size", (FEW, 24))
def test_the_main_color_the_accent_and_both_ends_survive(size):
    for name, place in PLACES.items():
        found, codes = design(place, size), list(place.colors.items())
        light = {key: to_oklab(color)[0] for key, color in found.items()}
        assert light["ink"] == min(light.values()) and light["cream"] == max(light.values()), name
        assert all(found[key] == parse_color(code) for key, code in (codes[0], codes[2])), name


def test_ramps_climb_and_lean_to_the_light_and_the_shade():
    for name, place in PLACES.items():
        found = design(place, 24)
        main = list(place.colors)[0]
        ramp = [found[f"{main}{tone}"] for tone in ("_dd", "_d", "", "_l", "_ll")]
        levels = [to_oklab(color)[0] for color in ramp]
        assert levels == sorted(levels) and len(set(ramp)) == 5, name
        assert all(to_oklch(color)[1] > 0.004 for color in found.values()), f"{name} has a gray without a hue"


def test_a_spec_can_name_any_material():
    """Specs written for cozy24 work with a designed palette."""
    for name, place in PLACES.items():
        found = design(place, 16)
        assert set(get_palette("cozy24")) | {f"{key}{tone}" for key in COMMON for tone in ("_d", "", "_l")} <= set(found), name
        assert set(own_colors(place, found)) >= {"ink", "shadow", "cream", "skin", *place.colors}, name
        assert set(own_colors(place, found).values()) == set(found.values()), f"{name}: a borrowed name brought a color of its own"


def test_places_do_not_look_alike():
    mains = {name: to_oklab(parse_color(next(iter(place.colors.values())))) for name, place in PLACES.items()}
    accents = {name: to_oklab(parse_color(list(place.colors.values())[2])) for name, place in PLACES.items()}
    pairs = [(one, other) for one in mains for other in mains if one < other]
    assert all(math.dist(mains[one], mains[other]) + math.dist(accents[one], accents[other]) > 0.05 for one, other in pairs)


def test_other_materials():
    place = with_colors(PLACES["farm"], {"roof": "#58d0c0", "light": "#ffffff", "flag": "blue"})
    assert place.colors["roof"] == "#58d0c0" and list(place.colors)[:3] == list(PLACES["farm"].colors)[:3]
    assert place.light == "#ffffff" and "flag" in place.colors and "light" not in place.colors
    own = with_colors(None, {"metal": "#7d8bab", "cloth": "#3f5288", "gold": "#ff9440"})
    assert list(own.colors) == ["metal", "cloth", "gold"] and "#ff9440" == "#%02x%02x%02x" % design(own, 12)["gold"][:3]
    with pytest.raises(ValueError, match="3 materials or more"):
        with_colors(None, {"metal": "#7d8bab"})
    with pytest.raises(ValueError, match="cannot name a material"):
        with_colors(PLACES["farm"], {"Gold ring": "#ffcc00"})
    with pytest.raises(ValueError, match=f"{FEW} to {MANY} colors"):
        design(PLACES["farm"], 3)


def test_the_command_leaves_a_palette_that_every_drawing_can_use(tmp_path, capsys):
    out = tmp_path / "pal"
    assert main(["palette", "design", "bosque", "de", "otoño", "--colors", "16", "--color", "water=#3f8fa0", "-o", str(out)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert (result["place"], result["colors"], result["main"], result["accent"], result["critique"]) == ("autumn", 16, "leaf", "water", [])
    assert {path.name for path in out.iterdir()} == {"palette.json", "palette.hex", "palette.gpl", "review.png"}
    paints = {tuple(color) for color in get_palette(str(out / "palette.json")).values()}
    assert paints == set(get_palette(str(out / "palette.hex")).values()) and len(paints) == 16
    assert (0x3F, 0x8F, 0xA0, 255) in paints
    assert main(["new", "espada", "--palette", str(out / "palette.json"), "-o", str(tmp_path / "sword")]) == 0
    with Image.open(tmp_path / "sword" / "sprite.png") as image:
        assert {color for _, color in image.convert("RGBA").getcolors() if color[3]} <= paints
    capsys.readouterr()
    assert main(["palette", "design", "playa", "-o", str(out)]) == 1 and "already exists" in capsys.readouterr().err


def test_the_command_explains_what_it_cannot_read(tmp_path, capsys):
    for words, said in ((["algo raro"], "Name one of autumn"), (["granja", "--color", "16"], "--color gives a material its color"), (["granja", "--colors", "2"], "colors, not 2")):
        assert main(["palette", "design", *words, "-o", str(tmp_path / "x")]) == 1
        assert said in capsys.readouterr().err and not (tmp_path / "x").exists()
    assert main(["palette", "design", "granja"]) == 1 and "-o" in capsys.readouterr().err
    assert main(["palette", "design", "--list"]) == 0
    assert set(json.loads(capsys.readouterr().out)["places"]) == set(PLACES)
