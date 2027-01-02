"""Agent drawing and lossless layer selection on a moving grid."""

from copy import deepcopy
import json

from PIL import Image
import pytest

from pixelai.cli import main
from pixelai.sprite_document import Sprite
from pixelai.sprite_layers import arrange, draw, inventory, split


def source(tmp_path, **override):
    plan = tmp_path / "drawing.json"
    data = {"size": [16, 16], "pivot": [8, 15], "sockets": {"knot": [5, 6]},
            "legend": {"a": "#906070", "b": "#3a6790", "c": "#90befe83"},
            "layers": [{"name": "stem", "rows": ["a", "a", "a"], "at": [4, 7]},
                       {"name": "paint", "rows": ["bba.ab", "ca..ab"], "at": [4, 6]}]}
    plan.write_text(json.dumps({**data, **override}), encoding="utf-8")
    return draw(plan)


def test_layer_grid_and_overlapping_soft_colors(tmp_path):
    sprite = source(tmp_path)
    assert sprite.frames[0]["ground_anchor"] == [8, 15]
    other, counts = split(sprite, "paint", "leaf", boxes=[(4, 6, 3, 2)], colors=["#3a6790", "#90befe83"])
    assert counts == {0: 3}
    assert sprite.flatten(0).tobytes() == other.flatten(0).tobytes()
    assert len(other.images) == 3
    selected, _ = arrange(other, "leaf", solo=True)
    assert selected.flatten(0).getbbox() == (4, 6, 6, 8)
    assert selected.flatten(0).getpixel((4, 7)) == (144, 190, 254, 131)


def test_track_an_island_with_an_anchor(tmp_path):
    sprite = source(tmp_path)
    second = deepcopy(sprite.frames[0])
    second["layers"][1]["at"] = [6, 7]
    second["sockets"]["knot"] = [7, 7]
    sprite.frames.append(second)
    sprite.clips["default"]["frames"].append(1)
    result, counts = split(sprite, "paint", "piece", islands=[(0, 0)], relative="knot")
    assert counts == {0: 5, 1: 5}
    assert inventory(result, 1)["poses"][0]["layers"][-1]["uses"] == 2
    for i in [0, 1]:
        assert result.flatten(i).tobytes() == sprite.flatten(i).tobytes()
    changed, padding = arrange(result, "piece", offset=[-8, -2], sockets=["knot"], below="stem", rename="back")
    assert padding == [4, 0, 0, 0]
    assert changed.frames[0]["layers"][0]["name"] == "back"
    assert changed.frames[1]["sockets"]["knot"] == [3, 5]
    assert changed.frames[0]["pivot"] == [12, 15]
    with pytest.raises(ValueError, match="padding"):
        arrange(result, "piece", offset=[-8, -2], fixed=True)


def test_draw_from_png_and_filter_a_selection_with_alpha(tmp_path):
    png = tmp_path / "ink.png"
    image = Image.new("RGBA", (16, 16))
    image.putpixel((6, 6), (10, 12, 14, 255))
    image.save(png)
    sprite = source(tmp_path, layers=[{"name": "piece", "png": "ink.png", "visible": False}])
    assert sprite.flatten(0).getbbox() is None
    assert arrange(sprite, "piece", visible=True)[0].flatten(0).tobytes() == image.tobytes()
    split_sprite, counts = split(source(tmp_path), "paint", "one", mask=png)
    assert counts[0] == 1
    assert split_sprite.frames[0]["layers"][-1]["at"] == [6, 6]


@pytest.mark.parametrize("layers,fragment", [
    ([{"name": "x", "png": "../outside.png"}], "relative"),
    ([{"name": "x", "rows": ["az"]}], "legend entry"),
    ([{"name": "x", "rows": ["a", "aa"]}], "row 1"),
    ([{"name": "x", "rows": ["a"], "visible": "no"}], "boolean"),
    ([{"name": "x", "rows": ["a"], "at": [-1, 5]}], "clipped"),
    ([{"name": "x", "rows": ["a"]}]*2, "Duplicate"),
])
def test_reject_invalid_drawing(tmp_path, layers, fragment):
    with pytest.raises(ValueError, match=fragment):
        source(tmp_path, layers=layers)


def test_outside_or_empty_selections_do_not_publish(tmp_path):
    sprite = source(tmp_path)
    for options in [{}, {"islands": [(0, 0)]}, {"boxes": [(-1, 0, 4, 4)]}, {"relative": "none", "islands": [(0, 0)]}]:
        with pytest.raises(ValueError):
            split(sprite, "paint", "lift", **options)
    with pytest.raises(ValueError, match="Unknown layer"):
        arrange(sprite, "absent", visible=True)


def test_cli_chain_uses_new_directories_and_keeps_inputs(tmp_path, capsys):
    source(tmp_path)
    a, b, c = map(str, [tmp_path / "a", tmp_path / "b", tmp_path / "c"])
    assert main(["sprite", "draw", str(tmp_path / "drawing.json"), "-o", a, "--json"]) == 0
    assert main(["sprite", "layer", "split", a, "top", "--rect", "4", "6", "2", "2", "-o", b, "--json"]) == 0
    assert main(["sprite", "layer", "set", b, "top", "--hide", "-o", c, "--json"]) == 0
    assert main(["sprite", "layer", "list", c, "--frame", "0", "--json"]) == 0
    first, second, third, fourth = map(json.loads, capsys.readouterr().out.splitlines())
    assert second["identical_composite"]
    assert third["padding"] == [0]*4
    assert fourth["command"] == "sprite layer list"
    assert not fourth["poses"][0]["layers"][-1]["visible"]
    assert Sprite.load(a).flatten(0).tobytes() == Sprite.load(b).flatten(0).tobytes()
    assert Sprite.load(c).flatten(0).tobytes() != Sprite.load(b).flatten(0).tobytes()
