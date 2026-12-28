import json

import pytest

from pixelai.elements import body_ramp
from pixelai.item_library import COLOR_WORDS, MATERIAL_WORDS, item_spec, recipe_at, recipes
from pixelai.item_parts import UNNAMED, words_for
from pixelai.runner import run_spec
from pixelai.sprite_cli import new_sprite

TONES = {**MATERIAL_WORDS, **COLOR_WORDS}


def drawn(text, folder, size=32):
    """The answer of ``new``, and the colors that differ from those of the plain item."""
    result = new_sprite(text, folder / "it", size)
    op = json.loads((folder / "it" / "spec.json").read_text(encoding="utf-8"))["ops"][0]
    name = result["reason"].split("(")[-1].rstrip(").")
    plain = item_spec(name, [], size)[0]["ops"][0]["colors"]
    return result, {key: color for key, color in op["colors"].items() if color != plain[key]}


@pytest.mark.parametrize("text, painted", [
    # the color of a part stays in that part, in both languages
    ("espada con empuñadura roja", {"grip": "red"}), ("sword with a red grip and a blue gem", {"grip": "red", "gem": "blue"}),
    ("espada azul con mango negro", {"blade": "blue", "grip": "negro"}), ("escudo azul con borde dorado", {"field": "blue", "rim": "gold"}),
    ("red shield with a golden emblem", {"field": "red", "emblem": "gold"}), ("casco de hierro con pluma azul", {"steel": "iron", "plume": "blue"}),
    ("hacha de oro con mango de hueso", {"head": "gold", "handle": "bone"}), ("bow with a green grip and red string", {"grip": "green", "string": "red"}),
    ("poción verde con corcho negro", {"liquid": "green", "cork": "negro"}), ("libro rojo con gema verde", {"cover": "red", "gem": "green"}),
    ("botas negras con suela roja", {"leather": "negro", "sole": "red"}), ("llave dorada con cordón verde", {"metal": "gold", "cord": "green"}),
    ("cofre de madera con herrajes de oro", {"wood": "wood", "metal": "gold"}), ("mochila azul con correas rojas", {"cloth": "blue", "leather": "red"}),
    ("seta azul con manchas amarillas", {"cap": "blue", "spot": "yellow"}), ("espada con hoja roja", {"blade": "red"}), ("casa con techo azul", {"roof": "blue"}),
    ("rana con corona roja", {"crown": "red"}), ("sword with a grip of red leather and a blue gem", {"grip": "red", "gem": "blue"}),
    ("sword with a red leather grip", {"grip": "red"}), ("espada de hoja azul y mango rojo", {"blade": "blue", "grip": "red"}),
    # several gems are all the gems, and one gem is a gem
    ("corona de plata con gemas azules", {"gold": "silver", "gem": "blue", "stone": "blue"}), ("silver crown with blue gems", {"gold": "silver", "gem": "blue", "stone": "blue"}),
    ("corona dorada con gemas rojas y azules", {"gold": "gold", "gem": "red", "stone": "blue"}),
    # a color of the item goes to its body when a part has the place of its color
    ("corona negra con rubíes", {"gold": "negro", "gem": "ruby", "stone": "ruby"}), ("varita blanca con orbe rojo", {"handle": "blanco", "orb": "red"}),
    ("varita de madera blanca con orbe rojo", {"handle": "blanco", "orb": "red"}), ("anillo de hierro negro", {"band": "negro"}), ("báculo de cristal", {"orb": "crystal"}),
    # a comma works as well as "with"
    ("espada, mango negro, gema roja", {"grip": "negro", "gem": "red"}), ("red axe, black handle", {"head": "red", "handle": "black"}),
    # a substance can be the thing itself
    ("espada con rubí", {"gem": "ruby"}), ("ruby sword", {"blade": "ruby"}), ("espada de oro con rubíes", {"blade": "gold", "gem": "ruby"}),
    ("anillo con piedra roja", {"stone": "red"}), ("anillo de plata con esmeralda", {"band": "silver", "stone": "emerald"}),
    ("hacha con madera negra", {"handle": "negro"}), ("escudo con oro", {"rim": "gold"}),
    # two colors of one thing: the second goes to its trim
    ("escudo rojo y blanco", {"field": "red", "rim": "blanco"}), ("red and gold sword", {"blade": "red", "guard": "gold"}),
    ("espada roja y dorada", {"blade": "red", "guard": "gold"}), ("anillo rojo y dorado", {"stone": "red", "band": "gold"}),
    ("wooden shield, blue", {"field": "blue"}),
    # plurals
    ("botas rojas", {"leather": "red"}), ("guantes azules", {"leather": "blue"}), ("monedas plateadas", {"metal": "silver"}),
])
def test_a_color_paints_the_part_it_describes(text, painted, tmp_path):
    result, colors = drawn(text, tmp_path)
    assert colors == {key: TONES[word] for key, word in painted.items()} and "warnings" not in result


def test_a_part_takes_its_material_too(tmp_path):
    drawn("espada con mango de madera roja", tmp_path)
    op = json.loads((tmp_path / "it" / "spec.json").read_text(encoding="utf-8"))["ops"][0]
    assert op["colors"]["grip"] == COLOR_WORDS["red"]
    assert {part["material"] for part in op["parts"] if part.get("color") == "grip" and "material" in part} == {"wood"}


@pytest.mark.parametrize("text, size, painted, missing", [
    ("escudo azul con un león dorado", 32, {"field": "blue"}, "leon, dorado"), ("espada con cadena dorada", 32, {}, "cadena, dorada"),
    ("cofre de madera, cerradura negra", 32, {"wood": "wood"}, "cerradura, negra"), ("espada con gema azul", 16, {}, "gema, azul"),
    ("pozo con agua roja", 16, {}, "agua, roja"), ("espada sin gema", 32, {}, "sin, gema"), ("espada con mango rojo y negro", 32, {"grip": "red"}, "negro"),
])
def test_what_cannot_be_drawn_is_said_and_paints_nothing(text, size, painted, missing, tmp_path):
    result, colors = drawn(text, tmp_path, size)
    assert colors == {key: TONES[word] for key, word in painted.items()}
    assert result["warnings"] == [f"Not drawn from the request: {missing}. Edit the spec to show it."]


@pytest.mark.parametrize("text, element, painted", [
    ("espada de fuego con mango negro", "fire", {"blade": body_ramp("fire"), "grip": COLOR_WORDS["negro"]}),
    ("espada con llamas azules", "fire", {"blade": body_ramp("fire", COLOR_WORDS["blue"])}), ("espada con hoja de hielo", "ice", {"blade": body_ramp("ice")}),
    ("báculo con orbe de hielo", "ice", {"orb": body_ramp("ice")}), ("espada con gema de fuego", None, {"gem": body_ramp("fire")}),
    ("shield with a flaming emblem", None, {"emblem": body_ramp("fire")}),
])
def test_an_element_fills_the_part_it_describes(text, element, painted, tmp_path):
    result, colors = drawn(text, tmp_path)
    assert (result.get("element"), colors) == (element, painted) and "warnings" not in result


@pytest.mark.parametrize("text, key, lighter", [
    ("espada azul oscuro", "blade", False), ("dark blue sword", "blade", False), ("espada con mango verde claro", "grip", True), ("sword with a light green grip", "grip", True)])
def test_dark_and_light_change_the_color_beside_them(text, key, lighter, tmp_path):
    result, colors = drawn(text, tmp_path)
    plain = TONES["blue" if key == "blade" else "green"]
    assert "warnings" not in result and list(colors) == [key]
    assert (sum(bytes.fromhex(colors[key][1:])) > sum(bytes.fromhex(plain[1:]))) == lighter


@pytest.mark.parametrize("size", (16, 32))
@pytest.mark.parametrize("name", sorted(recipes()))
def test_every_part_of_a_recipe_has_a_name_and_shows(name, size, tmp_path):
    """A request can only paint what it can name, and a color that no pixel shows is a promise that the spec breaks."""
    recipe = recipe_at(name, size)
    plain = run_spec(item_spec(name, [], size)[0]).pixels
    for key in recipe["colors"]:
        words = words_for(key)
        assert words or key in UNNAMED | {recipe["color_key"], recipe["material_key"]}, f"{key}: give it a word in pixelai/item_parts.py"
        spec = item_spec(name, [], size)[0]
        spec["ops"][0]["colors"][key] = "#00c8ff"
        assert run_spec(spec).pixels != plain, f"{key} draws nothing"
