"""Pixel-exact, registration-aware assembly and derived edits."""

import json

from PIL import Image
import pytest

from pixelai.atlas_reader import Atlas
from pixelai.cli import main
from pixelai.sprite_build import assemble, grow, snapshot
from pixelai.sprite_document import Sprite
from pixelai.sprite_output import export_sprite
from pixelai.sprite_retouch import apply, propose


def part(name="walk", size=(5, 6), pivot=(2, 6)):
    image = Image.new("RGBA", size)
    image.paste("green", (1, 1, 3, 3))
    record = {"pivot": list(pivot), "duration_ms": 85, "ground_anchor": [2, 5], "sort_origin": [2, 4],
              "regions": [{"id": "body", "role": "hurt", "polygon": [[0, 0], [2, 0], [2, 2]]}],
              "sockets": {"hand": [1, 1]}, "events": ["step"], "contacts": ["hand"]}
    return Sprite.from_atlas(Atlas([image], [record], {name: {"frames": [0], "loop": True}}), name)


def test_registration_and_reuse_across_integer_translations(tmp_path):
    walk, idle = part(), part("idle", (9, 9), (6, 7))
    result = assemble([(walk, None, None), (idle, None, None)], name="all", border=1)
    assert result.size == (11, 11)
    assert result.frames[0]["pivot"] == result.frames[1]["pivot"] == [7, 8]
    assert result.frames[0]["sockets"]["hand"] == [6, 3]
    assert result.frames[0]["ground_anchor"] == [7, 7]
    assert result.frames[0]["sort_origin"] == [7, 6]
    assert result.frames[0]["regions"][0]["polygon"] == [[5, 2], [7, 2], [7, 4]]
    assert result.frames[0]["contacts"] == ["hand"]
    assert len(result.images) == 1
    assert result.flatten(0).crop((5, 2, 10, 8)).tobytes() == walk.flatten(0).tobytes()
    assert result.flatten(1).crop((1, 1, 10, 10)).tobytes() == idle.flatten(0).tobytes()
    assert export_sprite(result, tmp_path / "sheet")["verified"]


def test_aliases_preserve_transitions_and_nonsequential_references():
    source = part()
    source.clips["strike"] = {"frames": [0, 0], "loop": False, "hit_frame": 1}
    source.data["transitions"] = [{"from": "walk", "to": "strike", "on": "cut"}]
    result = assemble([(source, "walk", "move"), (source, "strike", "slash")], name="two")
    assert len(result.frames) == 1
    assert result.clips["slash"]["hit_frame"] == 1
    assert result.clips["slash"]["frames"] == [0, 0]
    assert result.data["transitions"] == [{"from": "move", "to": "slash", "on": "cut"}]
    assert result.summary()["socket_coverage"]["slash"] == {"slots": 2, "present": {"hand": 2}}


@pytest.mark.parametrize("color", ["#ff0048", "#00663365", "#00000000"])
def test_derivative_resolves_layers_additions_and_alpha_once(tmp_path, color):
    source = part()
    source.frames[0]["layers"].append(source.layer("cape", Image.new("RGBA", (2, 2), "red"), (1, 1)))
    source.frames[0]["layers"].append({**source.layer("hidden", Image.new("RGBA", (1, 1), "blue")), "visible": False})
    propose(source, tmp_path / "edit", index=0, points=[(2, 2, color), (4, 1, "#007733")])
    apply(source, tmp_path / "edit", tmp_path / "fixed")
    fixed = Sprite.load(tmp_path / "fixed")
    result = snapshot(fixed)
    assert "retouches" not in result.data and fixed.data["retouches"]
    assert result.flatten(0).tobytes() == fixed.flatten(0).tobytes()
    assert result.summary()["layers"] == ["additions", "cape", "hidden", "paint"]
    assert not result.frames[0]["layers"][2]["visible"]
    assert source.flatten(0).getpixel((2, 2)) == (255, 0, 0, 255)


def test_invalid_history_cannot_be_silently_baked(tmp_path):
    source = part()
    propose(source, tmp_path / "edit", index=0, points=[(2, 2, "#ffaa66")], scope="ink")
    apply(source, tmp_path / "edit", tmp_path / "fixed")
    fixed = Sprite.load(tmp_path / "fixed")
    assert snapshot(fixed).flatten(0).getpixel((2, 2)) == (255, 170, 102, 255)
    fixed.images["ink/0000.png"].putpixel((0, 0), (3, 4, 5, 255))
    with pytest.raises(ValueError, match="Stale"):
        snapshot(fixed)


def test_padding_and_incompatible_pivots():
    source = part()
    source.frames[0]["layers"][0]["at"] = [-1, 5]
    with pytest.raises(ValueError, match="padding"):
        grow(source, fixed=True)
    assert grow(source) == [1, 0, 0, 1]
    assert source.frames[0]["pivot"] == [3, 6]
    with pytest.raises(ValueError, match="fractional"):
        assemble([(source, None, None), (part("aim", pivot=(2.5, 4)), None, None)], name="hero")
    with pytest.raises(ValueError, match="Duplicate"):
        assemble([(source, None, None), (part(), None, None)], name="hero")
    with pytest.raises(ValueError, match="decoded"):
        assemble([(source, None, None)], name="hero", border=4096)


def test_cli_warns_of_incomplete_socket_sets(tmp_path, capsys):
    a, b = part(), part("idle")
    b.frames[0].update(contacts=[], sockets={})
    a.save(tmp_path / "a")
    b.save(tmp_path / "b")
    assert main(["sprite", "assemble", str(tmp_path / "a"), "--take", str(tmp_path / "b"), "idle", "stop",
                 "-o", str(tmp_path / "game"), "--json"]) == 0
    response = json.loads(capsys.readouterr().out)
    assert "stop" in response["warnings"][0] and "hand" in response["warnings"][0]
    assert Sprite.load(response["document"]).clips["stop"]["frames"] == [1]
