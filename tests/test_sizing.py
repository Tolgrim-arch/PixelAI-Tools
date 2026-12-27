"""Sprites stay at 16 or 32 pixels, and sets keep one scale."""

import json

import pytest

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.critique import critique
from pixelai.sizing import MAX_SIZE, oversized, scene_issues, set_issues, subject_size, world_name
from pixelai.sprite_cli import check_sprite, new_sprite, size_in

BALL = {"shape": "ellipse", "cx": 16, "cy": 16, "rx": 12, "ry": 12, "color": "#a9713f"}


def block(size, boxes, color=(150, 90, 50, 255)):
    canvas = Canvas(*size)
    for box in boxes:
        canvas.draw_rect(*box, color)
    return canvas


def spec(size):
    return {"width": size, "height": size, "style": "ext_outline", "auto_pad": False, "ops": [{"op": "shaded_parts", "size": size, "parts": [BALL]}]}


@pytest.mark.parametrize("words,size,rest", [
    ("textura de hierba 16x16", 16, "textura de hierba"), ("espada de 32 px", 32, "espada"), ("rana de 32×32 píxeles", 32, "rana"),
    ("3 pinos", None, "3 pinos"), ("red potion", None, "red potion"),
])
def test_size_written_in_the_request(words, size, rest):
    assert size_in(words) == (rest, size)


@pytest.mark.parametrize("words", ["poción roja", "máquina extraña", "arbusto", "maceta", "camino de piedra"])
def test_a_sprite_is_16_unless_told_otherwise(words, tmp_path):
    new_sprite(words, tmp_path / "small")
    made = json.loads((tmp_path / "small/spec.json").read_text(encoding="utf-8"))
    assert (made["width"], made["height"]) == (16, 16)


def test_new_never_exceeds_the_limit(tmp_path):
    with pytest.raises(ValueError, match="32x32 at most"):
        new_sprite("espada 64x64", tmp_path / "big")
    for index, words in enumerate(("pino", "vaca", "slime")):
        new_sprite(words, tmp_path / str(index), None if index else 32)
        made = json.loads((tmp_path / str(index) / "spec.json").read_text(encoding="utf-8"))
        assert max(made["width"], made["height"]) <= MAX_SIZE


def test_check_refuses_a_large_subject_unless_it_was_asked_for(tmp_path, capsys):
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec(64)), encoding="utf-8")
    with pytest.raises(ValueError, match="32x32 at most"):
        check_sprite(path)
    assert check_sprite(path, allow_large=True)["width"] == 64
    assert main(["validate", str(path), "--json"]) == 0
    assert "32x32 at most" in json.loads(capsys.readouterr().out)["warnings"][-1]


def test_tiles_maps_and_interfaces_are_not_subjects():
    assert subject_size({"width": 96, "height": 96, "ops": [{"op": "greenery", "kind": "tile"}, {"op": "terrain", "kind": "map"}]}) == 0
    assert oversized({"width": 200, "height": 100, "ops": [{"op": "shaded_parts", "size": 32, "parts": []}]}) is None
    assert oversized({"width": 200, "height": 100, "ops": [{"op": "greenery", "kind": "bush", "w": 64, "h": 80}]})


def test_a_stump_wider_than_every_trunk_is_reported():
    tree = block((32, 32), [(3, 0, 25, 21), (14, 21, 5, 11)])
    wide, slim = block((16, 16), [(1, 6, 13, 9)]), block((16, 16), [(5, 6, 5, 8)])
    found = set_issues([("oak_tree.png", tree), ("tocon.png", wide)], world=True)
    assert [one["measure"] for one in found] == ["stump_and_trunk"] and found[0]["sprites"] == ["tocon.png", "oak_tree.png"]
    assert set_issues([("oak_tree.png", tree), ("tocon.png", slim)], world=True) == []


@pytest.mark.parametrize("theme", ("pradera", "bosque", "playa", "pueblo", "pantano"))
def test_our_own_scenes_keep_their_proportions(theme):
    from pixelai.world_request import world_spec
    assert scene_issues(world_spec("scene", [theme], 16)[0]) == []


def test_a_scene_reports_a_prop_out_of_proportion():
    ops = [{"op": "scenery", "kind": "pine", "x": 0, "y": 0}, {"op": "greenery", "kind": "bush", "x": 40, "y": 0, "w": 60, "h": 60}]
    assert [one["measure"] for one in scene_issues({"width": 128, "height": 96, "ops": ops})] == ["relative_height"]


def test_a_map_prop_keeps_its_size_and_says_so(tmp_path):
    assert "size 32" in new_sprite("maceta 32x32", tmp_path / "pot")["warnings"][0]
    assert "warnings" not in new_sprite("maceta 16x16", tmp_path / "small")


def test_relative_height_and_names():
    assert world_name("tree_stump_02.png") == "stump" and world_name("sword.png") is None
    pot, tree = block((32, 32), [(5, 2, 21, 30)]), block((32, 32), [(3, 0, 25, 32)])
    assert set_issues([("maceta.png", pot), ("pino.png", tree)], world=True)[0]["measure"] == "relative_height"


def test_icon_sets_share_canvas_and_pixel_size():
    small = block((16, 16), [(3, 3, 9, 7)])
    grown = block((32, 32), [(6, 6, 18, 14)])
    names = [one["measure"] for one in set_issues([("a", small), ("b", small), ("c", grown)])]
    assert names[:2] == ["mixed_pixels", "mixed_canvas"]
    assert set(names[2:]) == {"same_look"}  # the same block three times


@pytest.mark.parametrize("size", (16, 32))
def test_the_items_of_the_library_belong_together_and_a_missing_border_does_not(size):
    from pixelai.item_library import item_spec
    from pixelai.runner import run_spec

    names = ("sword", "bow", "spear", "coin", "gem", "crate", "house", "potion", "loaf", "anvil", "book")
    icons = [(name, run_spec(item_spec(name, [], size, outline="ink")[0])) for name in names]
    assert not {one["measure"] for one in set_issues(icons)} & {"mixed_outline", "mixed_tones"}  # a bow is all edge, a coin has one material
    icons[3] = ("coin", run_spec({**item_spec("coin", [], size)[0], "style": "lineless"}))
    assert [one["sprites"] for one in set_issues(icons) if one["measure"] == "mixed_outline"] == [["coin"]]


def test_small_sprites_are_critiqued_for_too_much_detail():
    busy = Canvas(16, 16)
    for y in range(1, 15):
        for x in range(1, 15):
            busy.set_pixel(x, y, (x * 17 % 256, y * 17 % 256, (x * y * 7) % 256, 255))
    assert {"tones", "lone_pixels"} <= {one["measure"] for one in critique(busy)["issues"]}


def test_set_command(tmp_path, capsys):
    from PIL import Image
    for name, box in (("pino.png", (32, 32)), ("tocon.png", (32, 32))):
        Image.new("RGBA", box, "#805030").save(tmp_path / name)
    assert main(["critique", str(tmp_path / "pino.png"), str(tmp_path / "tocon.png"), "--set", "world"]) == 0
    assert "relative_height" in [one["measure"] for one in json.loads(capsys.readouterr().out)["set"]]


def test_new_tilesets_stop_at_32(tmp_path):
    from pixelai.tileset_cli import make_tileset
    with pytest.raises(ValueError, match="16, 24, 32$"):
        make_tileset("grass", "dirt", tmp_path / "set", 64)


def test_our_own_16px_items_pass_the_critique():
    from pixelai.item_library import item_spec, recipes
    from pixelai.runner import run_frames
    failed = {}
    for name in set(recipes()) - {"lantern", "medkit"}:  # one glows from inside, the other has a white cross in the middle
        found = critique(run_frames(item_spec(name, [], 16, outline="ink")[0])[0][0])
        if found and found["issues"]:
            failed[name] = [one["measure"] for one in found["issues"]]
    assert failed == {}
