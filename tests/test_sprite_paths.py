"""Socket identity, ground contact and the authored time axis."""

import json

from PIL import Image
import pytest

from pixelai.acting_cli import act_set, acting_spec
from pixelai.atlas_reader import Atlas
from pixelai.character_request import figure_spec
from pixelai.cli import main
from pixelai.runner import run_frames_with_spec
from pixelai.sprite_document import Sprite
from pixelai.sprite_paths import measure
from pixelai.sprite_source import load_source


@pytest.mark.parametrize("size", [16, 32])
def test_hands_stay_attached_when_turned_and_jumps_release_the_ground(size):
    spec = acting_spec(figure_spec("knight", [], size)[0], ["walk", "attack", "jump"], views=["right", "left"])
    frames, _, effective = run_frames_with_spec(spec)
    clips = effective["clips"]

    def poses(key):
        return [next(a for a in frames[i].attachments if a["type"] == "pose") for i in clips[key]["frames"]]

    right, left = poses("walk_right"), poses("walk_left")
    for r, l in zip(right, left, strict=True):
        for key in ("hand", "tip", "offhand"):
            x, y = l["sockets"][key]
            u, v = r["sockets"][key]
            assert x + u == spec["width"] - int(size == 32)
            assert y == v
        assert set(r["contacts"]) <= {"foot_l", "foot_r"}
        assert r["contacts"] == l["contacts"]
    assert len({tuple(p["sockets"]["hand"]) for p in right}) > 1
    assert poses("jump_left")[0]["contacts"]
    assert not poses("jump_left")[2]["contacts"]
    for view in ("left", "right"):
        clip = "attack_" + view
        assert [i for i, pose in enumerate(poses(clip)) if "hit" in pose["events"]] == [clips[clip]["hit_frame"]]


def test_actor_to_sheet_to_strict_cli(tmp_path, capsys):
    result = act_set("caballero", tmp_path / "hero", ["walk", "attack"])
    atlas, info = load_source(result["sheet"])
    assert info["sockets"] == result["sockets"]
    assert info["events"] == result["events"] == ["hit"]
    work = str(Sprite.from_atlas(atlas).save(tmp_path / "work"))
    path = tmp_path / "review.png"
    options = ["sprite", "paths", work, "--clip", "walk", "--strict", "--json"]
    assert main([*options, "--socket", "tip", "-o", str(path)]) == 0
    review = json.loads(capsys.readouterr().out)
    assert review["passed"] and review["suggested_velocity"] == [19.2308, 0]
    assert review["plant_intervals"][-1]["next_slot"] == 0
    assert all(i["slip_px"] == 0.5 for i in review["plant_intervals"])
    with Image.open(path) as image:
        assert image.width > atlas.images[0].width
    assert main([*options, "--velocity", "0", "0"]) == 1
    assert {item["code"] for item in json.loads(capsys.readouterr().out)["issues"]} == {"foot_slip"}


def staggered():
    records = [{"duration_ms": t, "pivot": [pivot, 4], "sockets": {"foot": [x, 3]}, "contacts": ["foot"]}
               for t, pivot, x in [(100, 2, 4), (200, 3, 4), (320, 2, 1)]]
    return Sprite.from_atlas(Atlas([Image.new("RGBA", (6, 5), "black")]*3, records,
                                   {"stride": {"frames": [0, 1, 2], "loop": False}}))


def test_unequal_holds_use_plant_time_and_local_pivot():
    result = measure(staggered(), tolerance=0)
    assert result["duration_ms"] == 620 and result["passed"]
    assert result["velocity"] == [10, 0]
    assert len(result["plant_intervals"]) == 2
    assert [item["at_ms"] for item in result["samples"]] == [0, 100, 300]


def test_unobserved_ground_is_not_a_measurement():
    sprite = staggered()
    sprite.frames[1].update(contacts=[], sockets={})
    sprite.frames[2]["sockets"]["foot"] = [6, 0]
    result = measure(sprite, sockets=["foot"])
    assert result["suggested_velocity"] is None and result["warnings"]
    assert [i["code"] for i in result["issues"]] == ["missing_socket", "off_paint"]
    with pytest.raises(ValueError, match="finite"):
        measure(sprite, velocity=[0, float("nan")])
    with pytest.raises(ValueError, match="clip"):
        measure(sprite, "unknown")
