"""The plan blocks vague ideas and the judge rejects by default."""

import json
from pathlib import Path

import pytest
from PIL import Image

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.criterion import CAUSES, HELP, blank_plan, check_plan, lookalikes, mask_of, overlap
from pixelai.critique import critique
from pixelai.item_library import item_spec, recipes
from pixelai.judge import _digest, close_round, close_set, judge_set, judge_sprite, plan_sprite
from pixelai.quality import CRITERIA

SWORD = recipes()["sword"]["small"]["rows"]
TALL = ["..##.."] * 9 + ["######", "..##..", "..##.."]
WIDE = ["#" * 12, "#" * 12, "....####...."]


def ready_plan(subject="iron sword"):
    plan = blank_plan(subject, 16)
    plan.update(
        seen_as="icon", names_it={"feature": "long blade", "share": 0.7},
        mistaken_for=[{"thing": "key", "told_apart_by": "no teeth at the end"}, {"thing": "torch", "told_apart_by": "crossguard wider than handle"}],
        gesture="blade leans to the right", ideas=[{"note": "diagonal", "rows": SWORD}, {"note": "upright", "rows": TALL}, {"note": "lying", "rows": WIDE}],
        chosen=1, why="diagonal gives the longest blade", materials=[{"name": "steel", "color": "#aeb8c8", "share": 0.7}, {"name": "leather", "color": "#6e422c", "share": 0.3}],
        volumes=[{"part": "blade", "solid": "wedge"}, {"part": "handle", "solid": "cylinder"}], focal="tip of the blade", rest="middle of the blade", left_out=["rivets", "engraving"])
    return plan


def fields(plan):
    return {one["field"] for one in check_plan(plan)["stops"]}


def answers(tmp_path, **changes):
    form = {"reads_as": "a sword", "could_be": "a key", "remove": "second rivet on the guard", "defects": [
        {"cause": "even", "where": [k, 1, k + 3, 5], "see": "blade tones have equal width", "change": "widen the light tone row"} for k in range(1, 4)]}
    path = tmp_path / "filled.json"
    path.write_text(json.dumps({**form, **changes}), encoding="utf-8")
    return path


@pytest.fixture
def sword(tmp_path):
    folder = tmp_path / "sword"
    folder.mkdir()
    (folder / "plan.json").write_text(json.dumps(ready_plan()), encoding="utf-8")
    return folder


def draw(folder, color):
    spec = item_spec("sword", [], 16, outline="ink")[0]
    spec["ops"][0]["colors"]["blade"] = color
    (folder / "spec.json").write_text(json.dumps(spec), encoding="utf-8")


def letter(folder, new):
    """Which of A and B is the new version. Only the test may know."""
    now, best = (Image.open(folder / "judge" / name).convert("RGBA") for name in ("now.png", "best.png"))
    first = min((now, best), key=lambda image: int(_digest(image)[:8], 16))
    return "A" if (_digest(first) == _digest(now)) == new else "B"


def complete_commercial_review(review_path):
    review = json.loads(review_path.read_text(encoding="utf-8"))
    review["generated_by"], review["reviewed_by"] = "sprite-generator", "independent-reviewer"
    review["comparison_reference"] = {
        "name": "Synthetic test reference",
        "url": "https://example.com/reference",
        "notes": "Synthetic evidence for automated workflow testing only",
    }
    review["inspection"] = {"native_resolution": True, "integer_zoom": 3}
    for criterion in CRITERIA:
        review["criteria"][criterion] = {
            "decision": "pass",
            "evidence": f"Synthetic test evidence for criterion {criterion}; not real art approval",
        }
    review_path.write_text(json.dumps(review), encoding="utf-8")


def test_an_empty_plan_is_never_ready_and_a_full_one_is():
    assert fields(blank_plan("sword", 16)) >= set(HELP) - {"help"}
    assert check_plan(ready_plan())["ready"]


@pytest.mark.parametrize("field, value", [
    ("size", 64), ("names_it", {"feature": "blade", "share": 0.1}), ("focal", "very nice"), ("left_out", ["rivets"]), ("chosen", 4),
    ("volumes", [{"part": "blade", "solid": "wedge"}]), ("volumes", [{"part": "blade", "solid": "long"}, {"part": "grip", "solid": "cylinder"}]),
    ("mistaken_for", [{"thing": "key", "told_apart_by": "no teeth at the end"}]),
    ("ideas", [{"rows": SWORD}, {"rows": SWORD}, {"rows": WIDE}]),
    ("materials", [{"name": "red", "color": "#a04040", "share": 0.6}, {"name": "green", "color": "#406b40", "share": 0.4}]),
    ("materials", [{"name": "steel", "color": "#aeb8c8", "share": 1}]),
])
def test_the_plan_stops_each_weak_decision(field, value):
    assert field in fields({**ready_plan(), field: value})


def test_a_thumbnail_is_compared_with_known_shapes():
    assert overlap(mask_of(SWORD), mask_of(SWORD)) == 1
    coin = mask_of(recipes()["coin"]["small"]["rows"])
    assert "coin" in [name for name, _ in lookalikes(coin, "round shield")]
    assert "coin" not in [name for name, _ in lookalikes(coin, "gold coin")]


def test_plan_command_writes_checks_and_draws(tmp_path, capsys):
    folder = tmp_path / "x"
    assert main(["plan", "old anvil", "-o", str(folder)]) == 0
    assert not json.loads(capsys.readouterr().out)["ready"]
    (folder / "plan.json").write_text(json.dumps(ready_plan()), encoding="utf-8")
    result = plan_sprite(None, folder)
    assert result["ready"] and Path(result["sheet"]).exists()
    with pytest.raises(ValueError, match="already plans"):
        plan_sprite("apple", folder)


def test_a_sprite_without_a_plan_is_not_judged(tmp_path):
    draw(tmp_path, "#8f9bb0")
    with pytest.raises(ValueError, match="no plan"):
        judge_sprite(tmp_path)


def test_shortlist_requires_three_versions_and_independent_commercial_review(sword, tmp_path, capsys):
    draw(sword, "#8f9bb0")
    assert judge_sprite(sword)["verdict"] == "reject"
    first = close_round(sword, answers(tmp_path))
    assert first["verdict"] == "reject" and first["defenses"] == 0
    assert first["versions_reviewed"] == 1
    with pytest.raises(ValueError, match="already judged"):
        judge_sprite(sword)
    for color, wins, defenses, verdict in (("#b8c4d6", True, 0, "reject"), ("#606a7c", False, 1, "reject"),
                                            ("#c04040", False, 2, "needs_commercial_review")):
        draw(sword, color)
        judge_sprite(sword)
        closed = close_round(sword, answers(tmp_path, pick=letter(sword, wins)))
        assert (closed["new_version_won"], closed["defenses"], closed["verdict"]) == (wins, defenses, verdict), closed["reasons"]
    assert closed["versions_reviewed"] == 4
    assert len(json.loads((sword / "judge/state.json").read_text())["seen_versions"]) == 4
    assert json.loads((sword / "judge/best.json").read_text())["ops"][0]["colors"]["blade"] == "#b8c4d6"
    assert closed["verdict"] == "needs_commercial_review" and not closed.get("commercial_ready", False)
    review_path = Path(closed["commercial_review"])
    assert review_path.exists()
    review = json.loads(review_path.read_text(encoding="utf-8"))
    review["contract"]["minimum_margin"] = 0  # Synthetic crop fixture intentionally touches the canvas.
    review_path.write_text(json.dumps(review), encoding="utf-8")
    assert main(["judge", str(sword), "--commercial-review", str(review_path)]) == 0
    waiting = json.loads(capsys.readouterr().out)
    assert waiting["verdict"] == "needs_commercial_review", (
        waiting["assessment"]["failures"], waiting["assessment"]["pending"])
    assert waiting["assessment"]["pending"]
    complete_commercial_review(review_path)
    assert main(["judge", str(sword), "--commercial-review", str(review_path)]) == 0
    approved = json.loads(capsys.readouterr().out)
    assert approved["verdict"] == "candidate" and approved["commercial_ready"]
    assert "user makes the final approval" in approved["next"]


def test_rejected_drafts_cannot_be_reused_and_feedback_carries_forward(sword, tmp_path):
    draw(sword, "#8f9bb0")
    judge_sprite(sword)
    close_round(sword, answers(tmp_path))
    draw(sword, "#b8c4d6")
    opened = judge_sprite(sword)
    assert "even" in opened["next"]
    close_round(sword, answers(tmp_path, pick=letter(sword, True)))
    draw(sword, "#8f9bb0")
    with pytest.raises(ValueError, match="already reviewed"):
        judge_sprite(sword)


@pytest.mark.parametrize("changes, message", [
    ({"reads_as": ""}, "reads_as"), ({"remove": "nothing"}, "remove"), ({"remove": ""}, "remove"), ({"defects": []}, "at least 3"),
    ({"defects": [{"cause": "even", "where": [1, 1, 40, 5], "see": "a b c", "change": "x"}] * 3}, "inside"),
    ({"defects": [{"cause": "even", "where": [1, 1, 4, 5], "see": "looks very good", "change": "nothing"}] * 3}, "vague"),
    ({"defects": [{"cause": "ugly", "where": [1, 1, 4, 5], "see": "x", "change": "x"}] * 3}, "must be one of"),
])
def test_lazy_answers_are_refused(sword, tmp_path, changes, message):
    draw(sword, "#8f9bb0")
    judge_sprite(sword)
    with pytest.raises(ValueError, match=message):
        close_round(sword, answers(tmp_path, **changes))


def test_a_misread_or_blocking_defect_is_a_reason(sword, tmp_path):
    draw(sword, "#8f9bb0")
    judge_sprite(sword)
    defects = json.loads(answers(tmp_path).read_text())["defects"]
    defects[1]["cause"] = "plastic"
    closed = close_round(sword, answers(tmp_path, reads_as="a rubber duck", defects=defects))
    assert "rubber duck" in closed["reasons"][0] and "plastic" in closed["reasons"][1]
    assert closed["work_on"][0]["cause"] == "plastic" and closed["work_on"][0]["usual_fix"] == CAUSES["plastic"][2]


def test_a_set_hides_the_names_and_redraws_the_worst(tmp_path):
    paths = []
    for name, color in (("sword", "red"), ("apple", "green"), ("coin", "gold"), ("key", "blue")):
        path = tmp_path / f"{name}.png"
        image = Image.new("RGBA", (16, 16))
        image.paste(color, (3, 3, 12, 12))
        image.save(path)
        paths.append(path)
    opened = judge_set(paths, tmp_path / "out")
    assert "sword" not in json.dumps(opened).replace(str(tmp_path), "")
    key = {Path(path).stem: number for number, path in json.loads((tmp_path / "out/lineup-key.json").read_text()).items()}
    form = {"reads_as": {key["sword"]: "sword", key["apple"]: "manzana", key["coin"]: "button", key["key"]: "key"},
            "worst_first": [key["key"], key["coin"], key["sword"], key["apple"]]}
    Path(opened["answers"]).write_text(json.dumps(form))
    closed = close_set(opened["answers"])
    assert [Path(one["sprite"]).stem for one in closed["misread"]] == ["coin"]
    assert {Path(one).stem for one in closed["redo"]} == {"coin", "key"} and Path(closed["best"]).stem == "apple"
    form["worst_first"].pop()
    Path(opened["answers"]).write_text(json.dumps(form))
    with pytest.raises(ValueError, match="once"):
        close_set(opened["answers"])


def test_critique_finds_mirrored_outlines_and_pillow_shading():
    canvas = Canvas(32, 32)
    for ring in range(6):
        shade = 40 + 36 * ring
        canvas.draw_rect(3 + 2 * ring, 3 + 2 * ring, 26 - 4 * ring, 26 - 4 * ring, (shade, shade // 2, 30, 255))
    assert {"mirror", "pillow"} <= {one["measure"] for one in critique(canvas)["issues"]}
    lit = Canvas(32, 32)
    for y in range(3, 29):
        for x in range(3, 24 + y // 6):
            shade = 230 - 4 * (x + y) + (x * y % 5) * 6
            lit.set_pixel(x, y, (max(20, shade), max(10, shade // 2), 30, 255))
    assert not {"mirror", "pillow"} & {one["measure"] for one in critique(lit)["issues"]}


def _block(paint):
    canvas = Canvas(16, 16)
    canvas.draw_rect(1, 1, 14, 14, (24, 16, 28, 255))
    for y in range(2, 14):
        for x in range(2, 14):
            canvas.set_pixel(x, y, paint(x, y))
    return {one["measure"] for one in critique(canvas)["issues"]}


def test_critique_wants_clear_tones_and_pixels_with_a_job():
    dark, mid, light = (96, 48, 40, 255), (176, 96, 64, 255), (240, 190, 130, 255)
    clean = _block(lambda x, y: light if x + y < 12 else mid if x + y < 19 else dark)
    assert not clean & {"near_tones", "idle_pixels", "tones"}, "few tones are not a defect"
    assert "near_tones" in _block(lambda x, y: light if x + y < 12 else (222, 170, 112, 255) if x + y < 19 else (204, 150, 94, 255))
    crumbs = (196, 116, 84, 255)
    assert "idle_pixels" in _block(lambda x, y: crumbs if x % 2 == 0 and y % 3 == 0 else mid if x < 11 else dark)
    glint = (255, 250, 230, 255)
    assert "idle_pixels" not in _block(lambda x, y: glint if x % 2 == 0 and y % 3 == 0 else mid if x < 11 else dark)


@pytest.mark.parametrize("color", ["#f0c98a", "#ecd0a0", "#f0b32e", "#a9cfdc", "#c94f3a", "#3a4460"])
def test_lights_can_be_seen_on_pale_materials_too(color):
    from pixelai.color import parse_color
    from pixelai.material_shading import MATERIALS, surface_ramp
    from pixelai.tone_ramp import material_ramp, to_oklch
    from pixelai.tone_rows import small_ramp

    base = parse_color(color)
    for ramp in (small_ramp(base), material_ramp(base, contrast=0.85), *(surface_ramp(base, "warm", name)[:6] for name in MATERIALS)):
        lights = [to_oklch(tone)[0] for tone in ramp]
        assert all(b >= a - 0.01 for a, b in zip(lights, lights[1:])) and lights[3] - lights[2] >= 0.07


@pytest.mark.parametrize("color", ["#f2c838", "#f2d23c", "#ffc93d", "#f0c23a"])
def test_a_yellow_stays_yellow_in_the_light(color):
    """Near white only the yellow of the sun has room for a strong color. At the hue of the warm light a banana turned to cream."""
    from pixelai.color import parse_color
    from pixelai.material_shading import surface_ramp
    from pixelai.tone_ramp import material_ramp, texture_ramp, to_oklch
    from pixelai.tone_rows import small_ramp

    base = parse_color(color)
    for light in (small_ramp(base)[3], material_ramp(base)[3], surface_ramp(base, "warm", "fruit")[3], texture_ramp(base)[4]):
        assert to_oklch(light)[1] > 0.8 * to_oklch(base)[1] and 84 <= to_oklch(light)[2] <= 106
    bread = small_ramp(parse_color("#ecd0a0"))[3]
    assert to_oklch(bread)[2] < 90, "pale materials keep their own warm light"
