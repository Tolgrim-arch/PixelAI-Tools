"""Places under a roof: walls and rock that stand higher than the floor, canals and pits that lie lower, and what hangs, burns and shines there."""

import pytest

from pixelai.canvas import Canvas
from pixelai.color import parse_color
from pixelai.kerbs import DOWN
from pixelai.layout_check import layout_issues
from pixelai.mood import LAMPS, apply_mood, split_mood
from pixelai.runner import run_frames
from pixelai.scene_library import PLACES, place_spec
from pixelai.scenery import KINDS, MOVES, Moment, prop_pixels
from pixelai.tone_ramp import to_oklab, to_oklch
from pixelai.walls import RAISED, floor_under, look, wall_tones
from pixelai.world_ops import read_map
from pixelai.world_request import route_of, world_spec

ROOM = ["##########",
        "##########",
        "##kkkkkk##",
        "##kkkkkk##",
        "##kkkkkk##",
        "##########"]


def terrain(rows, **more):
    return {"op": "terrain", "kind": "map", "rows": rows, "seed": 1, **more}


def picture(rows, *ops, mood=None, **more):
    spec = {"width": 16 * len(rows[0]), "height": 16 * len(rows), "style": "lineless", "auto_pad": False, "ops": [terrain(rows, **more), *ops],
            **({"mood": mood} if mood else {})}
    return run_frames(spec)[0][0], spec


def value(color):
    return to_oklab(color)[0]


# --- walls -------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("mark", "#%")
def test_a_wall_never_hides_the_floor_and_shows_its_front_over_it(mark):
    rows = [row.replace("#", mark) for row in ROOM]
    name = {"#": "wall", "%": "rock"}[mark]
    seen = look(tuple(map(tuple, read_map(terrain(rows)))), 16, 1)
    middle = 80  # a column in the middle of the room
    front = [y for y in range(32) if seen.front[y * seen.w + middle]]
    assert abs(len(front) - 16 * RAISED[name].tall) <= 4 and max(front) >= 28  # it ends where the floor starts
    inside = [seen.kind[y * seen.w + x] for y in range(44, 68) for x in range(48, 112)]
    assert set(inside) == {""}  # the middle of the room is floor, whatever the border does
    if mark == "#":  # what people build is straight: not one pixel of a floor cell is covered
        assert all(not seen.kind[y * seen.w + x] for y in range(32, 80) for x in range(32, 128))


def test_the_masses_of_a_dungeon_are_floor_wall_and_dark():
    canvas, _ = picture(ROOM)
    floor = sum(value(canvas.get_pixel(x, y)) for x in range(60, 100) for y in range(48, 72)) / (40 * 24)
    front = sum(value(canvas.get_pixel(x, y)) for x in range(60, 100) for y in range(14, 30)) / (40 * 16)
    dark = value(canvas.get_pixel(4, 90))
    assert floor > front + 0.12 > dark + 0.24  # nobody mistakes one for the other


def test_walls_take_a_color_and_mistakes_are_explained():
    plain, _ = picture(ROOM)
    brown, _ = picture(ROOM, colors={"wall": "#8a6f5c"})
    assert brown.get_pixel(80, 20) != plain.get_pixel(80, 20) and brown.get_pixel(80, 60) == plain.get_pixel(80, 60)
    assert set(wall_tones("rock", "#8a6f5c")) == set(wall_tones("rock"))
    with pytest.raises(ValueError, match="# wall, % rock"):
        read_map(terrain(["gg?"]))
    with pytest.raises(ValueError, match="needs some floor"):
        picture(["##", "##"])


def test_the_floor_goes_on_under_the_walls():
    rows = read_map(terrain(["##kk", "##kk", "wwww"]))
    assert [len(row) for row in floor_under(rows)] == [4, 4, 4] and not RAISED.keys() & {name for row in floor_under(rows) for name in row}


# --- what is lower than the floor --------------------------------------------------------------------------------------

@pytest.mark.parametrize("mark,name", [("w", "water"), ("v", "lava"), ("o", "pit")])
def test_a_floor_shows_its_side_over_what_is_lower(mark, name):
    rows = ["kkkkkk", "kkkkkk", mark * 6, mark * 6, "kkkkkk"]
    bare, _ = picture([row.replace("k", "l") for row in rows])
    canvas, _ = picture(rows)
    side = [value(canvas.get_pixel(40, y)) for y in range(32, 32 + min(6, DOWN[name]))]
    kerb = max(value(canvas.get_pixel(40, y)) for y in range(29, 32))
    assert kerb > max(side) + 0.1  # a lit kerb, and under it a dark side
    assert canvas.get_pixel(40, 34) != bare.get_pixel(40, 34)
    assert [canvas.get_pixel(x, 8) for x in range(96)] == [picture(["kkkkkk"] * 5)[0].get_pixel(x, 8) for x in range(96)]  # far from the border nothing changes


# --- props -------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", [kind for kind, prop in KINDS.items() if prop.builds])
def test_every_version_of_a_prop_is_another_drawing(kind):
    drawings = [frozenset(prop_pixels({"kind": kind, "build": build, "seed": 1})[0].items()) for build in KINDS[kind].builds]
    assert len(set(drawings)) == len(drawings)
    with pytest.raises(ValueError, match=KINDS[kind].builds[0]):
        prop_pixels({"kind": kind, "build": "golden"})


def test_only_the_seed_decides_where_chance_belongs():
    assert {frozenset(prop_pixels({"kind": "door", "seed": seed})[0].items()) for seed in range(4)} == {frozenset(prop_pixels({"kind": "door", "build": "closed"})[0].items())}
    assert len({frozenset(prop_pixels({"kind": "bones", "seed": seed})[0].items()) for seed in range(6)}) == 3
    with pytest.raises(ValueError, match="only tree, chest"):
        prop_pixels({"kind": "barrel", "build": "open"})


@pytest.mark.parametrize("kind", MOVES)
def test_flames_move_and_the_loop_closes(kind):
    moments = [prop_pixels({"kind": kind}, None, Moment(False, step / 8))[0] for step in range(9)]
    assert len({frozenset(paint.items()) for paint in moments[:8]}) >= 3
    assert moments[8] == moments[0]


def test_an_open_chest_gives_light_and_a_closed_one_does_not():
    assert prop_pixels({"kind": "chest", "build": "open"})[1] and not prop_pixels({"kind": "chest"})[1]


def test_fire_is_warm_and_crystals_are_cool():
    hue = {}
    for tint in LAMPS:
        canvas = Canvas(64, 48, fill=parse_color("#a8a0a2"))
        canvas.attachments.append({"type": "lamp", "at": [32, 24], "radius": 16, "tint": tint})
        apply_mood([canvas], "cave")
        hue[tint] = to_oklch(canvas.get_pixel(32, 24))[2]
        assert value(canvas.get_pixel(32, 24)) > value(canvas.get_pixel(1, 1)) + 0.1
    assert 40 < hue["warm"] < 100 and 160 < hue["cool"] < 230
    with pytest.raises(ValueError, match="warm, cool"):
        apply_mood([Canvas(8, 8, fill=parse_color("#ffffff"))], {"hour": "cave", "lamps": [{"x": 4, "y": 4, "r": 8, "tint": "green"}]})


# --- the layout knows what a wall is -----------------------------------------------------------------------------------

def measures(rows, *props):
    ops = [{"op": "scenery", "shadow": "cast", "seed": number, **prop} for number, prop in enumerate(props)]
    return {issue["measure"]: issue for issue in layout_issues(picture(rows, *ops)[1])}


def test_things_stand_on_the_floor_and_hang_on_the_front():
    good = {"kind": "torch", "x": 72, "y": 0}, {"kind": "urn", "x": 40, "y": 40}
    assert not {"in_the_wall", "hangs_from_nothing"} & set(measures(ROOM, *good))
    buried = measures(ROOM, {"kind": "urn", "x": 72, "y": 4}, good[0])
    assert buried["in_the_wall"]["ops"] == [1] and "floor" in buried["in_the_wall"]["fix"]
    for y in (32, -20):  # over the floor, and too high to touch the front
        assert measures(ROOM, {"kind": "torch", "x": 72, "y": y}, good[1])["hangs_from_nothing"]["ops"] == [1]


def test_a_corridor_of_one_cell_is_no_thread_and_walls_are_no_missing_room():
    corridor = ["##########", "##########", "##dddddd##", "##########"]
    found = measures(corridor, {"kind": "torch", "x": 40, "y": 0}, {"kind": "torch", "x": 88, "y": 0})
    assert not {"thin_path", "no_room"} & set(found)


def test_a_rug_lies_under_everything():
    props = {"kind": "urn", "x": 40, "y": 36}, {"kind": "rug", "x": 32, "y": 34}
    assert "bridges, rugs and stairs first" in measures(ROOM, *props)["paint_order"]["fix"]


# --- requests ----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("request_text,place", [("mazmorra", "dungeon"), ("dungeon", "dungeon"), ("cripta antigua", "dungeon"), ("haunted crypt", "dungeon"), ("cueva", "cave"),
                                                ("abandoned mine", "cave"), ("mapa de cueva", "cave")])
def test_places_under_a_roof_open_by_name_and_are_dark(request_text, place):
    words = request_text.split()
    assert route_of(words) == "scene"
    spec, missed = world_spec("scene", words, 16)
    assert spec["ops"][0]["rows"] == list(PLACES[place].rows) and spec["mood"] == "cave"
    assert set(missed) <= {"antigua", "haunted", "abandoned"}
    assert world_spec("scene", [*words, "al", "atardecer"], 16)[0]["mood"] == "sunset"  # but an hour that is named wins


@pytest.mark.parametrize("request_text,kind,build", [("puerta", "door", None), ("puerta abierta", "door", "open"), ("open door", "door", "open"), ("reja", "door", "bars"),
                                                     ("columna rota", "pillar", "broken"), ("cofre abierto para mapa", "chest", "open"), ("skull prop", "bones", "skull"),
                                                     ("velas", "candles", None), ("vela para mapa", "candles", None), ("estandarte con corona", "banner", "crown"), ("stairs", "stairs", None)])
def test_props_are_asked_by_their_name_and_version(request_text, kind, build):
    words = request_text.split()
    assert route_of(words) == "prop"
    spec, missed = world_spec("prop", words, 16)
    assert spec["ops"][0]["kind"] == kind and spec["ops"][0].get("build") == build and not missed


def test_a_word_can_be_a_place_and_a_light():
    assert split_mood(["cueva"]) == ([], "cave") and split_mood(["cueva"], {"cueva"}) == (["cueva"], None)
    assert world_spec("scene", "aldea a la luz de las velas".split(), 16)[0]["mood"] == "hearth"


def test_winter_freezes_the_water_under_a_roof_and_no_snow_falls_there():
    ops = place_spec("cave", "winter")["ops"]
    assert "i" in "".join(ops[0]["rows"]) and "w" not in "".join(ops[0]["rows"]) and not any(op.get("snow") for op in ops)


# --- lava --------------------------------------------------------------------------------------------------------------

def test_lava_gives_light_in_the_dark_with_any_palette():
    rows = ["kkkkkkkk"] * 3 + ["vvvvvvvv"] + ["kkkkkkkk"] * 8
    day, spec = picture(rows)
    night, _ = picture(rows, mood="cave")
    own = {day.get_pixel(x, 56) for x in range(128)}
    assert own == {night.get_pixel(x, 56) for x in range(128)}  # it does not take the color of the night
    shore, room = ([to_oklab(night.get_pixel(x, y)) for x in range(128)] for y in (68, 180))
    assert sum(red for _, red, _ in shore) / 128 > sum(red for _, red, _ in room) / 128 + 0.02  # a red shore and a blue room
    assert sum(light for light, _, _ in shore) > sum(light for light, _, _ in room)
    painted = run_frames({**spec, "mood": "cave", "repaint": "sweetie16"})[0][0]
    lava = max(value(painted.get_pixel(x, 56)) for x in range(128))
    assert lava > max(value(painted.get_pixel(x, 184)) for x in range(128)) + 0.1


def test_a_request_fills_the_canals_and_says_what_it_cannot_draw():
    def asked(text):
        spec, missed = world_spec("scene", text.split(), 16)
        return "".join(spec["ops"][0]["rows"]), missed
    assert "v" in asked("mazmorra con lava")[0] and "w" not in asked("mazmorra con lava")[0]
    assert asked("mazmorra con lava")[1] == [] and asked("cueva de hielo")[1] == []
    assert asked("pueblo con lava")[1] == ["lava"] and asked("bosque con rio")[1] == ["rio"]
