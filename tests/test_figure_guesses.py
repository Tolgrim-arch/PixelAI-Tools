"""A guess follows the front of a figure until somebody corrects it, and what somebody corrected is never lost."""

from copy import deepcopy
import json

import pytest

from pixelai.acting_cli import act_set, with_joints
from pixelai.character_request import figure_spec
from pixelai.figure_turn import GUESSED, YOURS, turning
from pixelai.item_library import format_spec
from pixelai.joint_guess import guess_bones
from pixelai.pixel_actor import check_joints

EVERYWHERE = ["down", "left", "right", "up"]


def stranger(size):
    """The wolf, drawn by somebody who does not know the library."""
    op = figure_spec("wolf", [], size)[0]["ops"][0]
    op.pop("idle", None)
    if size == 16:
        op["rows"], op["joints"] = [*op["rows"], op["rows"][-1]], [*op["joints"], op["joints"][-1]]
    for part in op.get("parts", ()):
        part["shade"] = part.get("shade", .2) + .001
    return op


def with_another_front(op):
    """One change that somebody would make: another ear."""
    if "rows" in op:
        y = next(y for y, row in enumerate(op["joints"]) if "H" in row)
        x = op["joints"][y].index("H")
        op["rows"][y] = op["rows"][y][:x] + "." + op["rows"][y][x + 1:]
        op["joints"][y] = op["joints"][y][:x] + "." + op["joints"][y][x + 1:]
    else:
        next(part for part in op["parts"] if part["bone"] in "HP" and "points" in part)["points"][0][1] -= 1.5


def with_a_corrected_profile(op):
    if "rows" in op:
        rows = op["profile"]["rows"]
        y = len(rows) // 2
        x = next(x for x, letter in enumerate(rows[y]) if letter != ".")
        rows[y] = rows[y][:x] + next(letter for letter in op["map"] if letter != rows[y][x]) + rows[y][x + 1:]
    else:
        op["profile"][0]["dark"] = 1.5


def saved(op):
    """As it comes back from a file."""
    return json.loads(format_spec({"ops": [op]}))["ops"][0]


@pytest.mark.parametrize("size", (16, 32))
def test_a_guess_follows_the_front_until_somebody_corrects_it(size):
    op = stranger(size)
    front = deepcopy(op)
    assert turning(op, EVERYWHERE) == {"profile": GUESSED, "back": GUESSED}
    op = saved(op)
    assert not turning(op, EVERYWHERE) and op == saved(op), "nothing changed, so nobody has to look again"
    for one in (front, op):
        with_another_front(one)
    assert turning(op, EVERYWHERE) == turning(front, EVERYWHERE) == {"profile": GUESSED, "back": GUESSED}
    assert op == saved(front), "it is the guess of the new front"
    with_a_corrected_profile(op)
    mine = deepcopy(op["profile"])
    assert not turning(op, EVERYWHERE)
    with_another_front(op)
    assert turning(op, EVERYWHERE) == {"profile": YOURS, "back": GUESSED}
    assert op["profile"] == mine and not turning(op, EVERYWHERE), "it is said once"


def test_what_somebody_typed_without_a_guess_is_theirs():
    op = stranger(16)
    op["back"] = {"rows": list(op["rows"]), "joints": list(op["joints"])}
    written = deepcopy(op["back"])
    turning(op, EVERYWHERE)
    with_another_front(op)
    assert turning(op, EVERYWHERE) == {"profile": GUESSED} and op["back"] == written


def test_marks_that_somebody_wrote_for_each_side_stay():
    """At 32px the back shares its parts with the front: whoever marks one decides what each side shows."""
    op = stranger(32)
    op["parts"][-1]["side"] = "front"
    turning(op, ["up"])
    assert "back" not in op.get("auto", {}), "it is not a guess any more"


def test_the_joints_follow_the_rows():
    op = figure_spec("knight", [], 16)[0]["ops"][0]
    joints = list(op["joints"])
    assert with_joints(op) is None and op["joints"] == joints
    y = next(y for y, row in enumerate(op["rows"]) if "T" in joints[y])
    op["joints"][y] = joints[y].replace("T", "K", 1)  # a letter that somebody corrected
    op["rows"] = ["." * len(joints[0]), *op["rows"]]  # room for one more pixel on the hat
    x = next(x for x, letter in enumerate(joints[0]) if letter != ".")
    op["rows"][0] = "." * x + "m" + "." * (len(joints[0]) - x - 1)
    assert with_joints(op) == "The part of 1 new pixel of ops[0].rows was guessed"
    check_joints(op["rows"], op["joints"])
    assert op["joints"][1:] == [*joints[:y], joints[y].replace("T", "K", 1), *joints[y + 1:]], "the others keep theirs, one row lower"
    op["rows"][-1] = op["rows"][-1].replace(op["rows"][-1].strip(".")[0], ".", 1)
    assert with_joints(op) is None, "a pixel that is gone needs no guess"
    check_joints(op["rows"], op["joints"])


def test_joints_of_another_drawing_are_still_an_error(tmp_path):
    spec = figure_spec("knight", [], 16)[0]
    spec["ops"][0]["joints"] = ["." * 16 for _ in range(15)] + ["." * 7 + "ll" + "." * 7]
    (tmp_path / "spec.json").write_text(json.dumps(spec))
    with pytest.raises(ValueError, match="joints"):
        act_set(tmp_path / "spec.json", acts=["idle"])


def test_a_mark_goes_with_what_it_is_painted_on():
    parts = [{"shape": "polygon", "points": [[10, 10], [2, 7], [4, 12.5], [10, 15]], "color": "skin", "id": "ear", "mirror": True},
             {"shape": "ellipse", "cx": 16, "cy": 13, "rx": 7, "ry": 6, "color": "skin", "id": "head"},
             {"shape": "polygon", "points": [[10.5, 11.5], [6, 9.2], [7.2, 12], [10.5, 13.4]], "color": "inner", "on": "ear", "mirror": True},
             {"shape": "stamp", "at": [13, 13], "rows": ["KK", "KK"], "map": {"K": "eye"}, "mirror": True, "burn": True},
             {"shape": "polygon", "points": [[11, 18], [21, 18], [23, 27], [9, 27]], "color": "cloth", "id": "body"},
             {"shape": "limb", "points": [[13, 25], [13, 29]], "width": 3, "color": "skin", "mirror": True}]
    letters, _ = guess_bones(parts)
    assert letters[2] == letters[0] and letters[3] == "E"


def test_a_set_with_corrections_is_not_erased_by_its_still(tmp_path):
    still, made = tmp_path / "spec.json", tmp_path / "acts" / "spec.json"
    spec = figure_spec("slime", [], 16)[0]
    still.write_text(json.dumps(spec))
    act_set(still, acts=["idle"])
    act_set(still, acts=["idle", "walk"])  # nobody touched it
    corrected = json.loads(made.read_text(encoding="utf-8"))
    corrected["ops"][0]["acting"]["poses"] = {"idle": {"0": {"ms": 300}}}
    made.write_text(json.dumps(corrected))
    with pytest.raises(ValueError, match=r"corrections of its own that this would erase \(acting\)"):
        act_set(still, acts=["idle"])
    assert json.loads(made.read_text(encoding="utf-8")) == corrected
    act_set(made)
    with pytest.raises(ValueError, match="would erase"):
        act_set(still, acts=["idle"])
    made.unlink()
    act_set(still, acts=["idle"])
    act_set(made, acts=["walk"])
    assert not (tmp_path / "acts" / "acts").exists(), "a set of one act is a set too"


def test_a_set_is_short_to_read(tmp_path):
    """One line for each part: the profile of a figure used to take four hundred."""
    act_set("wolf", tmp_path / "wolf", acts=["idle"], size=32, views=["down", "right"])
    text = (tmp_path / "wolf" / "spec.json").read_text(encoding="utf-8")
    op = json.loads(text)["ops"][0]
    lines = text.splitlines()
    assert sum('"bone"' in line for line in lines) == len(op["parts"]) + len(op["profile"])
    assert sum('"auto"' in line for line in lines) == 1 and any('"views": ["down", "right"]' in line for line in lines)
