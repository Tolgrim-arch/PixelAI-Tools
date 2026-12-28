"""Finished places, the props that stand in them, their light and the words that ask for them."""

import json

import pytest

from pixelai.color import parse_color
from pixelai.mood import GLOW
from pixelai.runner import run_frames
from pixelai.scene_library import PLACES, place_spec
from pixelai.scenery import KINDS, _painted, Moment
from pixelai.schema import OP_SPECS
from pixelai.sprite_cli import new_sprite
from pixelai.tone_ramp import in_shade
from pixelai.world_request import route_of, world_spec

GREEN = "#6fae4b"


def on_grass(*ops, mood=None, w=64, h=64):
    spec = {"width": w, "height": h, "style": "lineless", "auto_pad": False, **({"mood": mood} if mood else {}),
            "ops": [{"op": "rect", "x": 0, "y": 0, "w": w, "h": h, "color": GREEN, "filled": True}, *ops]}
    return run_frames(spec)[0]


def prop(kind, x=16, y=8, **fields):
    return {"op": "scenery", "kind": kind, "x": x, "y": y, "seed": 1, **fields}


def spots(canvas, color):
    return {(k % canvas.width, k // canvas.width) for k, pixel in enumerate(canvas.pixels) if pixel == color}


@pytest.mark.parametrize("name,season", [*((name, None) for name in sorted(PLACES)), ("forest", "winter"), ("swamp", "winter"), ("village", "autumn")])
def test_places_are_whole_and_frugal(name, season):
    spec = place_spec(name, season)
    (canvas,), _ = run_frames(spec)
    assert (canvas.width, canvas.height) == (320, 192) and all(pixel[3] == 255 for pixel in canvas.pixels)
    assert 24 <= len(set(canvas.pixels)) <= 64
    props = spec["ops"][1:]
    assert all(op["shadow"] == "cast" and {"kind", "x", "y"} <= set(op) <= set(OP_SPECS["scenery"]["optional"]) | {"op", "kind"} for op in props)
    feet = [op["y"] + op.get("h", KINDS[op["kind"]].size[1]) for op in props if op["kind"] != "bridge"]
    assert feet == sorted(feet)  # from back to front
    for op in props:  # everything can be seen, although trees may leave the picture
        w, h = op.get("w", KINDS[op["kind"]].size[0]), op.get("h", KINDS[op["kind"]].size[1])
        assert -w < op["x"] < 320 and -h < op["y"] < 192


def test_a_place_leaves_room_to_walk():
    """The middle of every map is open: no tall prop stands on the central cells."""
    for name in PLACES:
        tall = [op for op in place_spec(name)["ops"][1:] if KINDS[op["kind"]].size == (32, 32) and op["kind"] not in ("well", "tent", "boat", "bridge")]
        inside = [op for op in tall if 112 <= op["x"] + 16 <= 208 and 80 <= op["y"] + 32 <= 144]
        assert not inside, (name, inside)


def test_winter_has_no_green_crowns_and_snow_on_everything():
    ops = place_spec("forest", "winter")["ops"]
    assert not {"f", "g"} & set("".join(ops[0]["rows"])) and not {"tree", "flowers", "mushrooms"} & {op["kind"] for op in ops[1:]}
    assert all(op["snow"] for op in ops[1:])


@pytest.mark.parametrize("kind", sorted(set(KINDS) - {"house"}))  # its ivy withers
def test_snow_never_eats_the_outline(kind):
    w, h = KINDS[kind].size
    colors = parse_color(KINDS[kind].color), parse_color(KINDS[kind].accent)
    own = {"fence": (("links", 10),), "bridge": (("along", "south"),)}.get(kind, ())
    plain, snowy = (_painted(kind, w, h, 1, colors, "warm", Moment(), own + more)[0] for more in ((), (("snow", True),)))
    assert set(plain) <= set(snowy) and plain != snowy


def test_two_shadows_on_one_spot_are_one_shadow():
    canvas = on_grass(prop("tree", 8, shadow="cast"), prop("tree", 20, shadow="cast"))[0]
    dark = in_shade(parse_color(GREEN))
    assert len(spots(canvas, dark)) > 40 and not spots(canvas, in_shade(dark))


def test_shadows_follow_the_hour():
    def reach(mood):
        bare, shaded = (on_grass(prop("tree", shadow=mode), mood=mood)[0].pixels for mode in (False, "cast"))
        moved = [k % 64 for k, pair in enumerate(zip(bare, shaded)) if pair[0] != pair[1]]
        return min(moved), max(moved)
    noon, sunset, dawn = reach("noon"), reach("sunset"), reach("dawn")
    assert sunset[1] > noon[1] + 3 and dawn[0] < noon[0] - 3


def test_windows_and_lamps_are_lit_after_sunset():
    glow = {parse_color(color) for color in GLOW}
    for kind, y in (("house", 0), ("lamp", 8)):
        assert not glow & set(on_grass(prop(kind, 0, y), mood="noon")[0].pixels), kind
        night = on_grass(prop(kind, 0, y), mood="night")[0]
        assert glow & set(night.pixels), kind
        ground = [night.get_pixel(x, 63) for x in range(64)]
        assert len(set(ground)) > 1, kind  # the light also falls on the grass


def test_a_campfire_moves_and_comes_back():
    frames = on_grass(prop("campfire", animate=True))
    assert len(frames) == 8 and len({tuple(frame.pixels) for frame in frames}) > 4
    assert len(on_grass(prop("campfire"))) == 1


@pytest.mark.parametrize("fields,words", [
    ({"kind": "house", "w": 60, "h": 64}, "steps of 16"), ({"kind": "house", "wall": "gold"}, "plaster, logs, stone"),
    ({"kind": "tree", "build": "huge"}, "round, tall, wide, young"), ({"kind": "tree", "shadow": "long"}, "contact"),
])
def test_wrong_fields_name_the_right_ones(fields, words):
    with pytest.raises(ValueError, match=words):
        on_grass({"op": "scenery", "x": 0, "y": 0, **fields})


@pytest.mark.parametrize("text,kind,missed", [
    ("árbol", "tree", []), ("palm tree", "palm", []), ("tienda de campaña", "tent", []), ("dead tree", "bare", []), ("casa para mapa", "house", []),
    ("house for a map", "house", []), ("pozo para mapa", "well", []), ("farol de calle", "lamp", []), ("fogata para mapa", "campfire", []),
    ("setas rojas", "mushrooms", []), ("pino nevado", "pine", []), ("prop de barril", "barrel", []),
    ("planta medicinal para mapa", "fern", []), ("pozo de los deseos para mapa", "well", []),
])
def test_props_answer_to_plain_words(text, kind, missed, tmp_path):
    result = new_sprite(text, tmp_path / "prop")
    op = json.loads((tmp_path / "prop/spec.json").read_text(encoding="utf-8"))["ops"][0]
    assert (result["route"], op["op"], op["kind"]) == ("prop", "scenery", kind)
    assert "warnings" not in result and not result["check"]["warnings"]
    assert op.get("snow", False) == ("nevado" in text)


@pytest.mark.parametrize("text", ["tree spirit", "oak shield", "escudo de roble", "casa del árbol", "mapa del tesoro", "boat captain", "casa", "pozo", "fogata"])
def test_props_do_not_take_the_words_of_others(text):
    assert route_of(text.split()) is None


@pytest.mark.parametrize("text,place", [("campamento", "forest"), ("oasis", "oasis"), ("escena de otoño", "forest"), ("mapa de un pueblo", "village"),
                                        ("pantano de noche", "swamp"), ("map of a beach", "beach")])
def test_scenes_answer_to_plain_words(text, place):
    words = [word.replace("ñ", "n") for word in text.split()]
    assert route_of(words) == "scene"
    rows = world_spec("scene", words, 16)[0]["ops"][0]["rows"]
    assert [len(set(row)) for row in rows] == [len(set(row)) for row in PLACES[place].rows]


def test_an_icon_says_where_the_map_prop_is(tmp_path):
    assert "casa para mapa" in new_sprite("casa", tmp_path / "icon")["next"]
