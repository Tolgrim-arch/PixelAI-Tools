"""The judge looks at every frame: it shows the clips that changed and wants defects with a clip and a frame."""

import json
from pathlib import Path

import pytest

from pixelai.acting_cli import act_set
from pixelai.criterion import CAUSES, MOTION_CAUSES
from pixelai.judge import Version, _what_changed, close_round, judge_sprite
from pixelai.sprite_cli import check_sprite, new_sprite
from tests.test_criterion import ready_plan


def answer(folder, clip, pick=None, **changes):
    defects = [{"cause": "stiff", "clip": clip, "frame": frame, "where": [2, 2, 9, 9], "see": "chest and arm start together", "change": "delay the arm one frame"} for frame in range(3)]
    form = {"reads_as": "a knight swinging a sword", "could_be": "a guard with a torch", "remove": "second light on the helmet", "defects": defects, **({"pick": pick} if pick else {}), **changes}
    path = folder / "filled.json"
    path.write_text(json.dumps(form), encoding="utf-8")
    return path


@pytest.fixture
def knight(tmp_path):
    act_set("knight attacking", tmp_path / "knight")
    return tmp_path / "knight"


def edit(folder, change):
    spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
    change(spec["ops"][0])
    (folder / "spec.json").write_text(json.dumps(spec), encoding="utf-8")


def version(folder, name):
    return Version.kept(folder / "judge", name, json.loads((folder / "judge/state.json").read_text(encoding="utf-8")))


def test_the_acts_of_a_recipe_are_judged_as_what_they_are(knight):
    opened = judge_sprite(knight)
    form = json.loads(Path(opened["answers"]).read_text(encoding="utf-8"))
    assert {"clip", "frame"} <= set(form["defects"][0]) and set(MOTION_CAUSES) <= set(opened["causes"])
    assert "numbered frames" in opened["next"] and (knight / "judge/now.gif").is_file()
    closed = close_round(knight, answer(knight, "attack"))
    assert closed["verdict"] == "reject" and closed["best"].endswith("best.gif") and Path(closed["best"]).is_file()
    assert closed["work_on"][0]["clip"] == "attack" and not any("reads as" in reason for reason in closed["reasons"])
    assert version(knight, "best").motion["count"] == 5


@pytest.mark.parametrize("defect, message", [({"clip": "walk"}, "needs the clip"), ({"frame": 9}, "number of the frame"), ({"cause": "nope"}, "stiff"), ({"where": [0, 0, 400, 2]}, "inside the")])
def test_a_defect_of_motion_says_where_and_when(knight, defect, message):
    judge_sprite(knight)
    path = answer(knight, "attack")
    form = json.loads(path.read_text(encoding="utf-8"))
    form["defects"][0].update(defect)
    path.write_text(json.dumps(form), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        close_round(knight, path)


def test_the_sheet_only_shows_the_clips_that_changed(tmp_path):
    folder = tmp_path / "set"
    act_set("knight", folder, ["idle", "attack"])
    judge_sprite(folder)
    close_round(folder, answer(folder, "attack"))
    edit(folder, lambda op: op["acting"].setdefault("poses", {}).update(attack={"2": {"ms": 180}}))
    opened = judge_sprite(folder)
    assert "the clips that changed" in opened["next"]
    assert _what_changed(version(folder, "best"), version(folder, "now")) == ["attack"], "the same drawings with other times are another animation"
    best = version(folder, "best")
    lost = close_round(folder, answer(folder, "attack", pick="A" if int(best.digest[:8], 16) < int(version(folder, "now").digest[:8], 16) else "B"))
    assert lost["new_version_won"] is False and lost["defenses"] == 1


def test_acts_share_the_plan_of_the_drawing_they_come_from(tmp_path):
    hero = tmp_path / "hero"
    new_sprite("knight", hero)
    act_set(hero / "spec.json", acts=["attack"])
    with pytest.raises(ValueError, match="has no plan|It has no plan"):
        judge_sprite(hero)
    (hero / "plan.json").write_text(json.dumps({**ready_plan("iron knight"), "why": ""}), encoding="utf-8")
    with pytest.raises(ValueError, match="plan is not ready"):
        judge_sprite(hero / "acts")
    (hero / "plan.json").write_text(json.dumps(ready_plan("iron knight")), encoding="utf-8")
    assert judge_sprite(hero / "acts")["round"] == 1


def test_an_effect_is_judged_frame_by_frame_too(tmp_path):
    folder = tmp_path / "blast"
    new_sprite("explosion", folder)
    (folder / "plan.json").write_text(json.dumps(ready_plan("explosion")), encoding="utf-8")
    judge_sprite(folder)
    now = version(folder, "now")
    assert now.motion["count"] > 4 and len(now.motion["clips"]) == 1
    assert now.key().getbbox(), "the picture that stands for it is never an empty first frame"


def test_check_shows_the_film_and_says_what_to_repair(tmp_path):
    result = new_sprite("knight attacking", tmp_path / "knight")["check"]
    assert result["review"].endswith("film.png") and result["critique"] == []
    edit(tmp_path / "knight", lambda op: op["acting"].setdefault("poses", {}).update(attack={"0": {"ms": 900}}))
    again = check_sprite(tmp_path / "knight/spec.json")
    assert again["critique"][0]["measure"] == "slow_windup" and again["critique"][0]["clip"] == "attack"
    assert "slow_windup" in again["next"]


def test_a_place_keeps_its_own_sheet_whoever_moves_there(tmp_path):
    new_sprite("slime idle", tmp_path / "slime")
    slime = json.loads((tmp_path / "slime/spec.json").read_text(encoding="utf-8"))["ops"][0]
    grass = {"op": "terrain", "kind": "map", "tile_size": 16, "rows": ["gggggg"] * 6}
    red = {"op": "rect", "x": 0, "y": 0, "w": 96, "h": 40, "color": "#ff2020"}
    for name, ops, count in (("still", [grass, red], 1), ("alive", [grass, red, {**slime, "x": 40, "y": 60}], 3)):
        (tmp_path / f"{name}.json").write_text(json.dumps({"width": 96, "height": 96, "ops": ops}), encoding="utf-8")
        result = check_sprite(tmp_path / f"{name}.json", tmp_path / name)
        assert result["review"].endswith("review.png") and "film" not in result and result["frame_count"] == count
        assert [issue["measure"] for issue in result["critique"]].count("loud_area") == 1, "each fault once"


def test_motion_has_causes_of_its_own():
    assert not set(MOTION_CAUSES) & set(CAUSES) and {"weak_pose", "slides", "unison"} <= set(MOTION_CAUSES)
