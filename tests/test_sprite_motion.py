"""Whole-part animation has no sampling, no lost edits and no clipping."""

from copy import deepcopy
import json

from PIL import Image
import pytest

from pixelai.atlas_reader import Atlas
from pixelai.cli import main
from pixelai.sprite_document import Sprite
from pixelai.sprite_motion import action_for_wind, animate, arrangements, template
from pixelai.sprite_output import export_sprite
from pixelai.sprite_source import load_source


def resting():
    records = [{"pivot": [2, 6], "duration_ms": 90, "sockets": {"bud": [0, 2], "root": [2, 5]},
                "events": ["start"], "regions": [{"id": "leaf", "role": "interaction",
                                                   "polygon": [[0, 1], [1, 1], [1, 4]]}]}]
    base = Sprite.from_atlas(Atlas([Image.new("RGBA", (6, 6), "#602212")], records,
                                   {"rest": {"frames": [0], "loop": False}}))
    base.frames[0]["layers"].append(base.layer("leaf", Image.new("RGBA", (2, 3), "green"), [0, 1]))
    return base


def tracks():
    return {"tracks": {"leaf": [[0, 0], [3, -1], [-1, 0]]}, "durations_ms": [110, 80, 125],
            "sockets": {"bud": "leaf"}, "regions": {"leaf": "leaf"}, "events": {"1": ["rustle"]}}


def test_fixed_root_and_attached_regions_at_all_strengths(tmp_path):
    base = resting()
    original = deepcopy(base.data)
    sprite, report = animate(base, tracks(), levels=2)
    assert original == base.data
    assert report["padding"] == [3, 0, 0, 0]
    assert report["phases"] == 3
    assert len(sprite.images) == 2 and len(sprite.frames) == 15
    assert report["arrangements"] == len(arrangements(sprite)) < 15
    assert [action_for_wind(sprite, v) for v in (-2, -.5, .1, 1)] == ["left_2", "left_1", "calm", "right_2"]
    for clip, expected_x in [("left_2", 0), ("left_1", 1), ("right_1", 5), ("right_2", 6), ("calm", 3)]:
        frames = [sprite.frames[i] for i in sprite.clips[clip]["frames"]]
        assert [f["events"] for f in frames] == [["start"], ["rustle"], []]
        assert [f["duration_ms"] for f in frames] == [110, 80, 125]
        assert frames[1]["sockets"]["bud"][0] == expected_x
        assert frames[1]["regions"][0]["polygon"][0][0] == expected_x
        assert all(f["pivot"] == [5, 6] and f["sockets"]["root"] == [5, 5] for f in frames)
        assert sprite.sample(clip, 315)[1] == 0
        assert sprite.sample(clip, 110)[1] == 1
    assert export_sprite(sprite, tmp_path / "out")["verified"]
    restored, _ = load_source(tmp_path / "out" / "sheet.png")
    assert sprite.clips == restored.clips
    assert all(im.tobytes() == sprite.flatten(i).tobytes() for i, im in enumerate(restored.images))


def test_explicit_left_track_and_static_fallback():
    plan = {**tracks(), "levels": 1, "left_tracks": {"leaf": [[0, 0], [-1, 3], [0, 0]]}}
    result, report = animate(resting(), plan)
    assert result.frames[1]["sockets"]["bud"] == [0, 5]
    assert report["padding"][-1] == 1
    other, report = animate(resting(), template(resting()))
    assert report["arrangements"] == 1 and report["warnings"]
    with pytest.raises(ValueError, match="frame"):
        template(other)
    assert template(other, frame=1)["tracks"]["leaf"] == [[0, 0]]*4


def test_cli_writes_template_and_a_named_one_shot(tmp_path, capsys):
    path = str(resting().save(tmp_path / "source"))
    target = tmp_path / "tracks.json"
    assert main(["sprite", "motion", path, "--template", "-o", str(target), "--json"]) == 0
    plan = json.loads(target.read_text(encoding="utf-8"))
    assert set(plan["tracks"]) == {"paint", "leaf"}
    target.write_text(json.dumps({**tracks(), "clip": "fall", "loop": False}), encoding="utf-8")
    assert main(["sprite", "motion", path, "--tracks", str(target), "-o", str(tmp_path / "fall"), "--json"]) == 0
    result = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert not result["clips"]["fall"]["loop"] and result["unique_images"] == 2
    assert Sprite.load(result["document"]).sample("fall", 315)[1] == 2


@pytest.mark.parametrize("change,match", [
    ({"tracks": {"leaf": [[1.5, 0]]}}, "integer"),
    ({"tracks": {"none": [[0, 0]]}}, "Missing layer"),
    ({"tracks": {"leaf": [[0, 0]], "paint": [[0, 0], [1, 2]]}}, "same nonzero"),
    ({"sockets": {"x": "leaf"}}, "sockets"), ({"regions": {"leaf": "lost"}}, "regions"),
    ({"events": {"3": ["drop"]}}, "events"), ({"durations_ms": [0, 40, 55]}, "positive"),
    ({"levels": 30}, "strengths"), ({"loop": False, "levels": 1}, "loop"),
    ({"levels": 1, "left_tracks": {"leaf": [[0, 0]]}}, "same nonzero"),
])
def test_motion_rejects_mismatched_tracks_and_clock(change, match):
    with pytest.raises(ValueError, match=match):
        animate(resting(), {**tracks(), **change})


def test_fail_before_any_clip_loses_paint():
    with pytest.raises(ValueError, match="padding"):
        animate(resting(), tracks(), fixed=True)
