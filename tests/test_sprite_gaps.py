"""Holes are geometric and counted once per visible arrangement."""

import json

from PIL import Image
import pytest

from pixelai.atlas_reader import Atlas
from pixelai.cli import main
from pixelai.sprite_document import Sprite
from pixelai.sprite_gaps import audit
from pixelai.sprite_motion import animate
from pixelai.sprite_retouch import apply, propose


def holes(*poses):
    images = []
    for points in poses:
        image = Image.new("RGBA", (9, 7), "brown")
        for p in points:
            image.putpixel(p, (0, 0, 0, 0))
        images.append(image)
    return Sprite.from_atlas(Atlas(images, [{"pivot": [4, 7], "duration_ms": 125} for _ in images],
                                   {"step": {"frames": list(range(len(images))), "loop": True}}))


def test_equal_counts_with_different_positions_reveal_a_new_hole():
    sprite = holes([(1, 2)], [(6, 2)], [(6, 2)])
    result = audit(sprite, budget=0)
    assert result["with_net_increase"] == 0
    assert result["with_candidates"] == result["candidate_count"] == 1
    assert not result["passed"]
    assert result["suggestions"][0]["frames"] == [1, 2]
    assert result["suggestions"][0]["source_xy"] == [6, 2]
    assert not result["suggestions"][0]["needs_expansion"]
    assert audit(sprite, budget=1)["passed"]


def test_touching_rest_and_open_regions_are_excluded():
    sprite = holes([(3, 3)], [(4, 3), (4, 4)], [(0, 3), (1, 3)], [(5, 5), (6, 5), (7, 5)])
    assert audit(sprite)["candidate_count"] == 0
    assert audit(sprite, size=3)["candidate_count"] == 1
    assert audit(holes([(3, 3)], [(4, 4)]))["candidate_count"] == 1  # diagonal


def test_rest_spaces_follow_the_pivot():
    sprite = holes([(1, 2)], [(4, 2)])
    sprite.frames[1]["pivot"] = [7, 7]
    assert audit(sprite)["candidate_count"] == 0
    with pytest.raises(ValueError, match="rest"):
        audit(sprite, rest=9)


def test_gap_recommendations_follow_source_ink(tmp_path, capsys):
    sprite = holes([(4, 2)])
    sprite.frames[0]["layers"].append(sprite.layer("bloom", Image.new("RGBA", (1, 1), "red"), [4, 2]))
    moving, _ = animate(sprite, {"levels": 1, "tracks": {"bloom": [[-1, 0], [0, 0]]}})
    path = moving.save(tmp_path / "moving")
    image, report = tmp_path / "gaps.png", tmp_path / "gaps.json"
    assert main(["sprite", "gaps", str(path), "--budget", "0", "-o", str(image),
                 "--report", str(report), "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert not result["ok"] and result["rest"] == 2
    assert result["candidate_count"] == 2 and result["arrangements"] == 3
    assert result["suggestions"][0]["layer"] == "paint"
    assert result["suggestions"][0]["frames"] == [0, 4]
    assert result["suggestions"][1]["needs_expansion"]
    assert image.is_file() and not json.loads(report.read_text(encoding="utf-8"))["passed"]
    assert moving.flatten(0).getpixel((4, 2))[3] == 0


def test_frame_retouch_can_change_a_shared_layout(tmp_path):
    sprite = holes([], [])
    assert audit(sprite)["arrangements"] == 1
    propose(sprite, tmp_path / "patch", index=1, points=[(5, 2, "transparent")])
    apply(sprite, tmp_path / "patch", tmp_path / "edited")
    result = audit(Sprite.load(tmp_path / "edited"))
    assert result["arrangements"] == 2 and result["candidate_count"] == 1


def test_configurable_coverage_threshold():
    sprite = holes([], [(5, 3)])
    sprite.images["ink/0001.png"].putpixel((5, 3), (4, 5, 6, 46))
    assert not audit(sprite)["candidate_count"]
    assert audit(sprite, alpha=128)["candidate_count"] == 1
    for change in [{"size": 0}, {"alpha": 256}, {"budget": -1}, {"clip": "lost"}]:
        with pytest.raises(ValueError):
            audit(sprite, **change)
