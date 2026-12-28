"""A place is decided with sketches of masses and judged blind as a whole picture."""

import json
from pathlib import Path

import pytest
from PIL import Image

from pixelai.cli import main
from pixelai.criterion import CAUSES, PLACE_CAUSES
from pixelai.film import pixels_of
from pixelai.judge import close_round, judge_sprite, plan_sprite
from pixelai.place_plan import HELP, blank_place_plan, check_place_plan, likeness, weakness
from pixelai.quality import check_catalog_rejection, frames_identity, review_template
from pixelai.runner import run_frames
from pixelai.scene_library import place_spec
from pixelai.scene_review import three_values, values_of
from pixelai.sprite_cli import new_sprite

BAY = ["####################", "####++######++######", "###++++####++++#####", "##++++++##++++++####", "#++++++++++++++++###", "++++++++++++++++++##",
       "++++++++++...++++++#", "+++++++++.....++++++", "#+++++++++...+++++##", "##+++++++++++++#####", "####+++++++#########", "####################"]
PIER = ["++++++++++++++++++++", "++###+++###++++###++", "+++++++++++++++++++#", "++++++++++..++++++++", "+++++++++...+++++###", "########+..#########",
        "########+..#########", "########+++#########", "########+++#########", "########+++#########", "####################", "####################"]
CAPE = ["####+++++++++++#####", "#####++++++++++#####", "#####+++++++++######", "######++++++++######", "######+++++++#######", "#######+++++++######",
        "######++++..+++#####", "######+++....++#####", "#######+++..++######", "########+++++#######", "####################", "####################"]
STRIPES = ["#+.#+.#+.#+.#+.#+.#+"] * 12
DUST = ["#+" * 10, "+#" * 10] * 5 + ["." * 20] * 2


def ready_plan(subject="pueblo de noche"):
    return {**blank_place_plan(subject), "view": "map", "story": "fishermen came back and left a boat on the sand",
            "heart": {"what": "campfire", "cell": [12, 7]}, "way_in": "a path comes down from the houses", "chosen": 1, "why": "only light mass between dark woods",
            "ideas": [{"note": "bay", "rows": BAY}, {"note": "pier", "rows": PIER}, {"note": "cape", "rows": CAPE}],
            "light": {"hour": "dusk", "because": "work ended with the sun"}, "quiet": "left half of the beach", "only_here": "boat works as a windbreak",
            "colors": [{"name": "sand", "color": "#a08a78", "share": 0.55}, {"name": "sea", "color": "#2f4a68", "share": 0.33}, {"name": "fire", "color": "#ffd36b", "share": 0.12}],
            "left_out": ["umbrellas", "seagulls"]}


def fields(plan):
    return {one["field"] for one in check_place_plan(plan)["stops"]}


def test_an_empty_plan_is_never_ready_and_a_full_one_is():
    assert fields(blank_place_plan("village")) == set(HELP)
    found = check_place_plan(ready_plan())
    assert found["ready"] and not found["doubts"], found


@pytest.mark.parametrize("field, value", [
    ("view", "map | side"), ("story", "nice place"), ("way_in", ""), ("quiet", "beautiful"), ("left_out", ["umbrellas"]), ("chosen", 4), ("chosen", True),
    ("heart", {"what": "", "cell": [12, 7]}), ("heart", {"what": "campfire"}), ("heart", {"what": "campfire", "cell": [19, 0]}), ("heart", {"what": "campfire", "cell": [5, 6]}),
    ("light", {"hour": "teatime", "because": "it is late here"}), ("light", {"hour": "dusk", "because": ""}),
    ("ideas", [{"rows": BAY}, {"rows": BAY}, {"rows": CAPE}]), ("ideas", [{"rows": BAY}, {"rows": PIER}]), ("ideas", [{"rows": BAY}, {"rows": PIER}, {"rows": ["###", "+++"]}]),
    ("colors", [{"name": "sand", "color": "#a08a78", "share": 0.6}, {"name": "sea", "color": "#2f4a68", "share": 0.4}]),
    ("colors", [{"name": "sand", "color": "#a08a78", "share": 0.4}, {"name": "sea", "color": "#2f4a68", "share": 0.3}, {"name": "fire", "color": "#ffd36b", "share": 0.3}]),
    ("colors", [{"name": "grass", "color": "#5f8f50", "share": 0.5}, {"name": "roof", "color": "#a86a5a", "share": 0.35}, {"name": "fire", "color": "#ffd36b", "share": 0.15}]),
])
def test_the_plan_stops_each_weak_decision(field, value):
    assert field in fields({**ready_plan(), field: value})


def test_a_heart_in_the_middle_is_only_a_doubt():
    rows = [row[:8] + "...." + row[12:] if 4 <= y <= 7 else row for y, row in enumerate(PIER)]
    found = check_place_plan({**ready_plan(), "ideas": [{"rows": rows}, {"rows": BAY}, {"rows": CAPE}], "heart": {"what": "well", "cell": [10, 6]}})
    assert found["ready"] and "target" in found["doubts"][0]["problem"]


def test_a_sketch_has_masses_and_one_value_in_charge():
    assert weakness(BAY) is None and likeness(BAY, BAY) == 1 > likeness(BAY, PIER)
    assert "in charge" in weakness(STRIPES) and "crumbs" in weakness(DUST) and "almost no '.'" in weakness(["#" * 20] * 6 + ["+" * 20] * 6)
    assert "same length" in weakness(["#" * 20, "#"]) and "other letters" in weakness(["x" * 20] * 12) and "empty" in weakness([])


@pytest.mark.parametrize("name, hour", [("village", None), ("beach", "night"), ("swamp", None), ("oasis", "night")])
def test_finished_places_would_pass_as_sketches(name, hour):
    canvas = run_frames({**place_spec(name), **({"mood": hour} if hour else {})})[0][0]
    masses = three_values(values_of(canvas))
    tones, cells = sorted(set(pixels_of(masses))), pixels_of(masses.resize((20, 12), Image.Resampling.BOX))
    marks = "".join("#+."[min(range(3), key=lambda k: abs(value - tones[k]))] for value in cells)
    assert weakness([marks[y * 20:(y + 1) * 20] for y in range(12)]) is None


@pytest.mark.parametrize("subject, kind", [("aldea de pescadores al atardecer", "place"), ("snowy forest", "place"), ("paisaje de montaña", "place"), ("mapa de un mercado", "place"),
                                           ("old anvil", "sprite"), ("casa para mapa", "sprite")])
def test_plan_knows_a_place_from_a_thing(subject, kind, tmp_path):
    assert plan_sprite(subject, tmp_path / "x")["kind"] == kind


def test_plan_command_draws_the_sketches(tmp_path, capsys):
    folder = tmp_path / "x"
    assert main(["plan", "sunken ruins", "-o", str(folder), "--place"]) == 0
    assert json.loads(capsys.readouterr().out)["kind"] == "place"
    (folder / "plan.json").write_text(json.dumps({**ready_plan(), "subject": "sunken ruins"}), encoding="utf-8")
    result = plan_sprite(None, folder)
    assert result["ready"] and "sketch 1" in result["next"] and Path(result["sheet"]).exists()
    (folder / "plan.json").write_text(json.dumps(blank_place_plan("sunken ruins")), encoding="utf-8")
    assert "sheet" not in plan_sprite(None, folder)


def answer(folder, **changes):
    defects = [{"cause": "scattered", "where": [40 * k, 10, 40 * k + 30, 60], "see": "trees stand one by one", "change": "join them in a group of three"} for k in range(3)]
    path = folder / "filled.json"
    path.write_text(json.dumps({"reads_as": "a village square at night", "could_be": "a market", "remove": "log beside the hut", "defects": defects, **changes}), encoding="utf-8")
    return path


def test_a_map_is_judged_as_a_picture(tmp_path):
    folder = tmp_path / "village"
    new_sprite("pueblo de noche", folder)
    with pytest.raises(ValueError, match="no plan"):
        judge_sprite(folder)
    (folder / "plan.json").write_text(json.dumps(ready_plan()), encoding="utf-8")
    opened = judge_sprite(folder)
    assert set(opened["causes"]) == set(PLACE_CAUSES) and "three masses" in opened["next"]
    assert Image.open(opened["sheet"]).width > 1000
    closed = close_round(folder, answer(folder))
    assert closed["verdict"] == "reject" and not any("reads as" in reason for reason in closed["reasons"]), "village and pueblo are the same place"
    assert closed["work_on"][0]["usual_fix"] == PLACE_CAUSES["scattered"][2]

    spec = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
    (folder / "spec.json").write_text(json.dumps({**spec, "mood": "dusk"}), encoding="utf-8")
    assert "A or B" in judge_sprite(folder)["next"]
    with pytest.raises(ValueError, match="no_heart"):
        close_round(folder, answer(folder, pick="A", defects=[{"cause": "cardboard", "where": [1, 1, 9, 9], "see": "x", "change": "y"}] * 3))


def test_causes_of_a_place_leave_out_what_only_a_sprite_has():
    assert "cardboard" in CAUSES and "cardboard" not in PLACE_CAUSES
    assert all(PLACE_CAUSES[name] == CAUSES[name] for name in PLACE_CAUSES if name in CAUSES)


def test_the_commercial_review_measures_a_picture_as_a_picture(tmp_path):
    canvas = run_frames(place_spec("village"))[0][0]
    image = Image.new("RGBA", (canvas.width, canvas.height))
    image.putdata(canvas.pixels)
    image.save(tmp_path / "map.png")
    contract = review_template(tmp_path / "map.png")["contract"]
    assert contract["minimum_margin"] == 0 and contract["max_colors"] >= 64

    other = run_frames(place_spec("beach"))[0]
    rejected = {"entries": [{"status": "rejected", "path": "map.png", **frames_identity([canvas])}]}
    assert not check_catalog_rejection(other, rejected), "every map has the silhouette of a rectangle"
    assert check_catalog_rejection([canvas], rejected)
