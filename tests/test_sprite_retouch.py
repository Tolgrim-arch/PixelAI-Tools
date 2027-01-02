import json

from PIL import Image
import pytest

from pixelai.atlas_reader import Atlas
from pixelai.cli import main
from pixelai.sprite_document import Sprite
from pixelai.sprite_output import export_sprite
from pixelai.sprite_retouch import apply, history, propose, reapply, trace, undo


def layered():
    body = Image.new("RGBA", (6, 6), "#004488")
    base = Sprite.from_atlas(Atlas([body] * 4, [{"duration_ms": 120, "pivot": [3, 6]}] * 4,
                                  {"walk": {"frames": [0, 1, 2, 3], "loop": True}}), layer="body")
    hat = Image.new("RGBA", (2, 2), "#eeddaa")
    for i, frame in enumerate(base.frames):
        frame["layers"].append(base.layer("hat", hat, (1 if i != 1 else 2, 1)))
        if i == 3:
            frame["layers"].append(base.layer("badge", Image.new("RGBA", (1, 1), "red"), (4, 4)))
    return base


@pytest.mark.parametrize(("scope", "affected"), [
    ("frame", [0]), ("ink", [0, 1, 2, 3]), ("layout", [0, 2]), ("overlap", [0, 2, 3]),
])
def test_registered_scopes_and_erasure(tmp_path, scope, affected):
    sprite = layered()
    before = trace(sprite, 0, [1, 1])
    top, back = before["layers_front_first"]
    assert [top["name"], back["name"]] == ["hat", "body"]
    assert top["uses"][1]["at"] == [2, 1]
    folder = tmp_path / "proposal"
    report = propose(sprite, folder, index=0, points=[(1, 1, "transparent"), (2, 1, "transparent")],
                     scope=scope, against="body" if scope == "overlap" else None)
    assert report["affected"] == affected and report["visible_changes"] == affected
    assert (folder / "affected.png").exists()
    apply(sprite, folder, tmp_path / "new")
    revised = Sprite.load(tmp_path / "new")
    for i in range(4):
        at = (2, 1) if i == 1 else (1, 1)
        value = trace(revised, i, at)["color"]
        expected = "#004488" if scope == "ink" else "#00000000"
        assert value == (expected if i in affected else "#eeddaa")
    assert sprite.flatten(0).getpixel((1, 1)) == (238, 221, 170, 255)
    result = undo(revised, 1, tmp_path / "old")
    assert not result["edits"][0]["active"]
    restored = Sprite.load(tmp_path / "old")
    assert all(restored.flatten(i).tobytes() == sprite.flatten(i).tobytes() for i in range(4))


def test_proposal_binds_the_source_and_the_visual_review(tmp_path):
    sprite = layered()
    work = tmp_path / "test"
    propose(sprite, work, index=0, points=[(1, 1, "red")])
    changed = layered()
    changed.frames[0]["duration_ms"] += 1
    with pytest.raises(ValueError, match="changed after review"):
        apply(changed, work, tmp_path / "out")
    (work / "affected.png").write_bytes(b"wrong")
    with pytest.raises(ValueError, match="review sheet changed"):
        apply(sprite, work, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_reapply_follows_ink_and_rejects_stale_neighborhoods(tmp_path):
    sprite = layered()
    propose(sprite, tmp_path / "proposal", index=0, points=[(1, 1, "#ff0000")], scope="ink")
    apply(sprite, tmp_path / "proposal", tmp_path / "red")
    result = Sprite.load(tmp_path / "red")
    revision = layered()
    revision.frames[0]["layers"][1]["at"] = [3, 3]
    revision.save(tmp_path / "moved")
    reapply(result, tmp_path / "moved", tmp_path / "kept")
    assert trace(Sprite.load(tmp_path / "kept"), 0, [3, 3])["color"] == "#ff0000"
    ref = revision.frames[0]["layers"][1]["image"]
    revision.images[ref].putpixel((1, 0), (1, 2, 3, 255))
    revision.save(tmp_path / "repaint")
    with pytest.raises(ValueError, match="Stale edit"):
        reapply(result, tmp_path / "repaint", tmp_path / "unsafe")
    assert not (tmp_path / "unsafe").exists()
    result.images[ref] = revision.images[ref]
    assert len(history(result)["conflicts"]) == 4
    with pytest.raises(ValueError, match="Stale edit"):
        export_sprite(result, tmp_path / "game")
    assert not (tmp_path / "game").exists()


def test_cli_edited_pose_and_trace(tmp_path, capsys):
    sprite = layered()
    sprite.save(tmp_path / "art")
    edit = sprite.flatten(1)
    edit.putpixel((3, 1), (0, 210, 30, 255))
    edit.save(tmp_path / "pose.png")
    source = str(tmp_path / "art")
    assert main(["sprite", "retouch", "propose", source, "--frame", "1", "--edited", str(tmp_path / "pose.png"),
                 "-o", str(tmp_path / "proposal"), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["affected"] == [1]
    assert main(["sprite", "trace", source, "3", "1", "--frame", "1", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["layers_front_first"][0]["source_xy"] == [1, 0]
