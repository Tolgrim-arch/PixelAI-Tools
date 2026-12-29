"""The dungeon in tiles: its rules, its files for the engines and the requests that reach it."""

from collections import Counter
import json
import random
import re
import struct
import xml.etree.ElementTree as ET

from PIL import Image
import pytest

from pixelai.cli import main
from pixelai.level_files import FADE, light_of
from pixelai.room_files import make_room, read_plan
from pixelai.room_tiles import COLUMNS, FIELD, PLAIN, WALL_NEAR, _needed, build_kit, kinds_of, lay, wall_answer, wall_tile
from pixelai.scene_library import place_spec
from pixelai.tone_ramp import shift_family, to_oklch
from pixelai.walls import wall_tones
from pixelai.world_request import room_in, route_of
from pixelai.color import parse_color

PLAN = ("##########",
        "##########",
        "#....##..#",
        "#.ww.##..#",
        "#.ww.....#",
        "#....#.oo#",
        "######.oo#",
        "######...#",
        "#.vv.#####",
        "#........#")


@pytest.fixture(scope="module")
def kit():
    return build_kit()


@pytest.fixture(scope="module")
def dungeon(tmp_path_factory):
    folder = tmp_path_factory.mktemp("dungeon") / "set"
    return folder, make_room(folder, place_spec("dungeon", moving=True, liquid="lava"), liquids=["lava"], pit=False, animate=True)


# --- the tiles ---------------------------------------------------------------------------------------------------------

def test_what_a_wall_cannot_see_does_not_change_its_tile():
    luck, tones = random.Random(3), wall_tones("wall")
    answers = [luck.randrange(1 << len(WALL_NEAR)) for _ in range(60)]
    assert all(wall_tile(answer, 16, tones) == wall_tile(_needed(answer), 16, tones) for answer in answers)


def test_there_is_a_tile_for_every_wall_and_every_shore_that_somebody_can_draw(kit):
    assert all(0 <= which < len(rule.choices) for rule in [kit.rules["ground"]["wall"]] for which in rule.table)
    assert len(kit.rules["ground"]["wall"].table) == 2048 and len(kit.rules["edges"]["water"].table) == 256
    named = {tile for rules in kit.rules.values() for rule in rules.values() for choice in rule.choices for version in choice.versions for tile in version}
    assert named <= set(kit.tiles)


def test_versions_of_a_front_share_the_stones_that_cross_their_sides():
    tones = wall_tones("wall")
    for name, plan in PLAIN.items():
        tiles = [wall_tile(wall_answer(plan, 1, 1), 16, tones, version=k) for k in range(5)]
        for column in (0, 15):
            assert len({tuple(tile[y * 16 + column] for y in range(16)) for tile in tiles}) == 1, name


def test_a_floor_keeps_its_cells_and_does_not_repeat_soon(kit):
    """Kerbs and sides lie on the lower cell, so a floor cell is all floor, and the eye finds no stone twice in a room."""
    assert "floor" not in kit.rules["edges"]
    floor = kit.rules["ground"]["floor"].choices[0]
    assert floor.wide == FIELD and len({kit.tiles[tile] for tile in floor.versions[0]}) == FIELD * FIELD


def test_a_plan_is_laid_as_the_neutral_rules_say(kit, dungeon):
    """The six steps of README.txt, written here as somebody else would, give the tiles of the level."""
    folder, _ = dungeon
    rules, plan = json.loads((folder / "autotile.json").read_text(encoding="utf-8")), (folder / "plan.txt").read_text(encoding="utf-8").splitlines()
    level = ET.parse(folder / "level.tmx").getroot()

    def kind_at(column, row):
        return rules["letters"][plan[row][column]] if 0 <= row < len(plan) and 0 <= column < len(plan[0]) else "wall"

    for layer in rules["layers"]:
        cells = [int(cell) - 1 for cell in level.find(f"layer[@name='{layer['name']}']/data").text.split(",")]
        for row in range(len(plan)):
            for column in range(len(plan[0])):
                rule, found = layer["rules"].get(kind_at(column, row)), cells[row * len(plan[0]) + column]
                which = -1 if rule is None else rule["table"][sum(1 << i for i, (a, b) in enumerate(rule["near"]) if kind_at(column + a, row + b) in rule["asks"])]
                if which < 0:
                    assert found == -1
                    continue
                choice = rule["choices"][which]
                assert found in {version[(row * choice["wide"] + column % choice["wide"]) % len(version)] for version in choice["versions"]}


def test_every_ground_of_a_plan_gets_its_layers(kit):
    laid = lay(kit, kinds_of(list(PLAN)))
    kinds = Counter(kit.kinds[tile] for row in laid["ground"] for tile in row)
    assert kinds["water"] == 4 and kinds["pit"] == 4 and kinds["lava"] == 2 and set(kinds) == {"wall", "floor", "water", "pit", "lava"}
    assert laid["edges"][3][2] is not None and laid["edges"][2][2] is None, "a kerb is on the water and not on the floor beside it"
    assert laid["shade"][2][1] is not None and laid["shade"][4][3] is None


def test_the_same_crack_never_comes_twice_together(kit):
    front = kinds_of(["#" * 60, "#" * 60, "#" + "." * 58 + "#"])
    low = next(choice for choice in kit.rules["ground"]["wall"].choices if len(choice.weights) == 5)
    for seed in range(12):
        row = lay(kit, front, seed)["ground"][1]
        for version, weight in zip(low.versions, low.weights):
            spots = [a for a, tile in enumerate(row) if tile == version[0]]
            assert weight == max(low.weights) or all(after - before >= 7 for before, after in zip(spots, spots[1:]))


# --- the files ---------------------------------------------------------------------------------------------------------

def _draw_tiled(folder):
    """What Tiled shows: layers from back to front, and every object with its foot on its place."""
    level = ET.parse(folder / "level.tmx").getroot()
    n, wide = int(level.get("tilewidth")), int(level.get("width"))
    sheet, out = Image.open(folder / "tileset.png").convert("RGBA"), Image.new("RGBA", (wide * n, int(level.get("height")) * n))
    first = int(level.findall("tileset")[1].get("firstgid"))
    props = [tile.find("image").get("source") for tile in ET.parse(folder / "props.tsx").getroot().findall("tile")]
    for data in level.findall("layer/data"):
        for k, gid in enumerate(map(int, data.text.split(","))):
            if gid:
                x, y = (gid - 1) % COLUMNS * n, (gid - 1) // COLUMNS * n
                out.alpha_composite(sheet.crop((x, y, x + n, y + n)), (k % wide * n, k // wide * n))
    for thing in level.findall("objectgroup/object"):
        picture = Image.open(folder / props[int(thing.get("gid")) - first]).convert("RGBA")
        assert picture.size == (int(thing.get("width")), int(thing.get("height")))
        spot = Image.new("RGBA", out.size)
        spot.paste(picture, (int(thing.get("x")), int(thing.get("y")) - picture.height))
        out.alpha_composite(spot)
    return out


def test_the_level_of_tiled_is_the_preview(dungeon):
    folder, result = dungeon
    level = _draw_tiled(folder)
    seen = Image.open(folder / "preview.png").convert("RGBA").crop((0, 0, 2 * level.width, 2 * level.height)).resize(level.size, Image.Resampling.NEAREST)
    assert level.tobytes() == seen.tobytes()
    assert result["props"] == 38 and Image.open(folder / "preview.gif").n_frames == 8


def test_tiled_knows_what_stops_a_walker_and_what_moves(dungeon):
    folder, _ = dungeon
    root = ET.parse(folder / "tileset.tsx").getroot()
    tiles = {int(tile.get("id")): tile for tile in root.findall("tile")}
    assert max(tiles) < int(root.get("tilecount"))
    assert {tile.get("type") for tile in tiles.values() if tile.find("objectgroup") is not None} == {"wall", "lava"}
    assert all(len(tile.findall("animation/frame")) == 8 for tile in tiles.values() if tile.get("type") == "lava")
    bodies = {tile.get("type") for tile in ET.parse(folder / "props.tsx").getroot().findall("tile") if tile.find("objectgroup") is not None}
    assert "statue" in bodies and not bodies & {"rug", "bridge", "door-closed", "torch", "candles", "rubble"}


def test_the_scene_of_godot_names_only_what_it_brings(dungeon):
    """Godot refuses names with hyphens, and a level must open wherever its folder is copied."""
    folder, _ = dungeon
    scene, tiles = ((folder / name).read_text(encoding="utf-8") for name in ("level.tscn", "tileset.tres"))
    files = dict(re.findall(r'\[ext_resource type="\w+" path="([^"]+)" id="([^"]+)"\]', scene))
    parts = re.findall(r'\[sub_resource type="\w+" id="([^"]+)"\]', scene)
    assert all((folder / path).is_file() for path in files) and all(re.fullmatch(r"\w+", name) for name in (*files.values(), *parts))
    assert set(re.findall(r'ExtResource\("([^"]+)"\)', scene)) <= set(files.values()) and set(re.findall(r'SubResource\("([^"]+)"\)', scene)) <= set(parts)
    assert int(re.search(r"load_steps=(\d+)", scene)[1]) == len(files) + len(parts) + 1
    assert scene.count('type="PointLight2D"') > 6 and "CanvasModulate" in scene and scene.count("StaticBody2D") > 10
    assert 'material = SubResource("shining")' in tiles and "physics_layer_1/polygon_0" in tiles and '"lava"' in tiles
    data = bytes(map(int, re.search(r"tile_map_data = PackedByteArray\(([\d, ]+)\)", scene)[1].split(", ")))
    assert (len(data) - 2) % 12 == 0 and struct.unpack_from("<hhHHHH", data, 2)[:3] == (0, 0, 0)


def test_the_script_of_godot_reads_the_same_rules(dungeon):
    folder, _ = dungeon
    script, rules = (folder / "room_painter.gd").read_text(encoding="utf-8"), json.loads((folder / "autotile.json").read_text(encoding="utf-8"))
    assert "class_name" not in script, "two sets in one game would fight for the name"
    named = set(re.findall(r"\b(?:RULES\.data|layer|rule|choice)\.(\w+)", script))
    keys = set(rules) | set(rules["layers"][0]) | {key for rule in rules["layers"][0]["rules"].values() for key in (*rule, *rule["choices"][0])}
    assert named <= keys | {"capitalize"}


def test_a_light_has_the_steps_and_the_color_of_the_lamps_of_a_map():
    light = light_of({parse_color("#a8a0a2"): 3, parse_color("#7a7386"): 1}, "cave")
    warm, dark = light.lamps["warm"], light.dark
    assert warm[0] > warm[2] and dark[2] > dark[0] and max(dark) < 0.75 < max(warm)
    assert [level for _, level in FADE] == sorted((level for _, level in FADE), reverse=True) and FADE[-1] == (1.0, 0.0)


# --- plans and requests ------------------------------------------------------------------------------------------------

def test_a_plan_of_letters_becomes_a_level(tmp_path):
    (tmp_path / "plan.txt").write_text("\n".join(("", *PLAN, "")), encoding="utf-8")
    assert main(["tileset", "castillo azul con suelo de madera", "--plan", str(tmp_path / "plan.txt"), "-o", str(tmp_path / "set"), "--seed", "4"]) == 0
    level = ET.parse(tmp_path / "set/level.tmx").getroot()
    assert (level.get("width"), level.get("height")) == ("10", "10") and not level.findall("objectgroup/object")
    assert (tmp_path / "set/plan.txt").read_text(encoding="utf-8").splitlines() == list(PLAN)


def test_a_finished_map_becomes_a_level_with_its_props(tmp_path):
    spec = {"width": 160, "height": 160, "ops": [{"op": "terrain", "kind": "map", "rows": [row.replace(".", "k") for row in PLAN]},
                                                 {"op": "scenery", "kind": "torch", "x": 24, "y": 8}, {"op": "scenery", "kind": "urn", "x": 16, "y": 40, "build": "tall"}]}
    (tmp_path / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    make_room(tmp_path / "set", read_plan(tmp_path / "spec.json"))
    things = ET.parse(tmp_path / "set/level.tmx").getroot().findall("objectgroup/object")
    assert [thing.get("name") for thing in things] == ["torch", "urn-tall"]
    assert (things[1].get("x"), int(things[1].get("y")) - int(things[1].get("height"))) == ("16", 40)


def test_a_plan_says_what_is_wrong_with_it(tmp_path):
    (tmp_path / "odd.txt").write_text("####\n#.x#\n", encoding="utf-8")
    (tmp_path / "rock.txt").write_text("%%%%\n%..%\n", encoding="utf-8")
    for name, words in (("odd.txt", "Its letters are"), ("rock.txt", "no loose tiles yet"), ("none.txt", "does not exist")):
        with pytest.raises(ValueError, match=words):
            make_room(tmp_path / "set", read_plan(tmp_path / name))


def test_a_color_must_belong_to_the_set(tmp_path):
    with pytest.raises(ValueError, match="it has flagstones, pit, wall"):
        make_room(tmp_path / "set", place_spec("dungeon", liquid="pit"), liquids=[], colors={"grass": "#3e9b4f"})


def test_with_tiles_of_another_size_the_level_comes_empty(tmp_path):
    result = make_room(tmp_path / "set", place_spec("dungeon"), n=32, liquids=[], pit=False)
    level = ET.parse(tmp_path / "set/level.tmx").getroot()
    assert result["tile_size"] == 32 and level.get("tilewidth") == "32" and not level.findall("objectgroup/object")
    assert "CanvasModulate" not in (tmp_path / "set/level.tscn").read_text(encoding="utf-8"), "a level without lamps would only be dark"


@pytest.mark.parametrize("request_, floor, liquids, pit, ignored", [
    ("tileset de mazmorra", "flagstones", ["water", "lava"], True, []),
    ("mazmorra con lava y suelo de madera", "planks", ["lava"], False, []),
    ("cripta con foso", "flagstones", [], True, []),
    ("muro sobre hierba", "grass", ["water", "lava"], True, []),
    ("castle with dragons", "flagstones", ["water", "lava"], True, ["dragons"]),
])
def test_a_request_says_what_the_set_is_made_of(request_, floor, liquids, pit, ignored):
    fields, left = room_in(request_.split())
    assert (fields["floor"], fields["liquids"], fields["pit"], left) == (floor, liquids, pit, ignored)


@pytest.mark.parametrize("request_, route", [
    ("muro de piedra", "room"), ("stone wall", "room"), ("pared de ladrillo", "room"), ("tileset de mazmorra", "room"), ("castle tileset", "room"),
    ("mazmorra", "scene"), ("mazmorra con foso", "scene"), ("hiedra en la pared", None), ("antorcha de pared", None), ("tileset hierba y agua", "tileset"),
])
def test_walls_and_dungeons_are_not_a_cloud_of_dust(request_, route):
    assert route_of(request_.split()) == route


def test_a_cave_says_that_it_has_no_tiles_yet(tmp_path, capsys):
    assert main(["tileset", "cueva", "-o", str(tmp_path / "set")]) == 1
    assert "mazmorra" in capsys.readouterr().err


# --- the color of stone ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("color", ["#a35f4c", "#3e9b4f", "#3b6fd1", "#c9a86a"])
def test_gray_stone_takes_a_color_and_not_its_opposite(color):
    """The light of gray stone is a little yellow. Turned with the hue of the stone, it was cyan on red bricks."""
    tones = wall_tones("wall", color)
    hue = to_oklch(parse_color(color))[2]
    for name in ("top", "lit", "dark", "joint"):
        _, chroma, angle = to_oklch(tones[name])
        assert chroma > 0.02 and abs((angle - hue + 180) % 360 - 180) < 70, name
    assert tones["base"] == parse_color(color) and tones["void"] == wall_tones("wall")["void"]


def test_a_colored_family_still_turns_as_one():
    green = [parse_color(code) for code in ("#3f7a46", "#6cae4b", "#a6d25f")]
    moved = [to_oklch(tone)[2] for tone in shift_family(green, green[1], parse_color("#c04a3a"))]
    was = [to_oklch(tone)[2] for tone in green]
    assert abs((moved[2] - moved[1]) - (was[2] - was[1])) < 3
