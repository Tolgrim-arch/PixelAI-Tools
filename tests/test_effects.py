"""Effects as a timeline of marks: recipes, words, the op, its critique and the exports."""

import json
from statistics import mean

from PIL import Image
import pytest

from pixelai.cli import main
from pixelai.effect_library import Request, effect_spec, format_effect, read, recipes
from pixelai.elements import ramps_from, ramps_of, themes
from pixelai.effect_review import critique
from pixelai.runner import run_frames
from pixelai.sprite_cli import new_sprite
from pixelai.subject import words_of
from pixelai.tone_ramp import to_oklch

FLASH = {"mark": "star", "born": 0, "life": 1, "r": 12, "heat": 5}
PUFF = {"mark": "cloud", "born": 1, "life": 5, "count": 5, "spread": [4, 8], "r": [5, 4], "hollow": 0.2, "heat": [3, 1]}


def _spec(marks, durations=(50, 60, 70, 80, 90, 110), **op):
    return {"width": 32, "height": 32, "style": "lineless", "auto_pad": False, "frame_count": len(durations), "durations_ms": list(durations),
            "ops": [{"op": "effect", "frames": len(durations), "marks": marks, **op}]}


def _measures(marks, durations=(50, 60, 70, 80, 90, 110), **op):
    return [issue["measure"] for issue in critique(_spec(marks, durations, **op), list(durations))]


# ---------------------------------------------------------------- recipes


@pytest.mark.parametrize("size", (16, 32))
@pytest.mark.parametrize("name", sorted(recipes()))
def test_every_recipe_is_clean_at_both_sizes(name, size):
    spec = effect_spec(Request(name), size)
    frames, _ = run_frames(spec)
    assert len(frames) == len(spec["durations_ms"]) and (frames[0].width, frames[0].height) == (size, size)
    colors = {pixel for frame in frames for pixel in frame.pixels if pixel[3]}
    assert colors and {color[3] for color in colors} == {255}, "effects are flat and opaque"
    assert not [warning for frame in frames for warning in frame.warnings]
    assert critique(spec, spec["durations_ms"]) == []
    assert not any("only" in mark for mark in spec["ops"][0]["marks"]), "the spec holds only what this size shows"


@pytest.mark.parametrize("name", [name for name, one in recipes().items() if one["loop"]])
def test_a_loop_continues_past_its_last_frame(name):
    spec = effect_spec(Request(name), 32)
    count = spec["frame_count"]
    once = [frame.pixels for frame in run_frames(spec)[0]]
    twice = [frame.pixels for frame in run_frames({**spec, "frame_count": 2 * count, "durations_ms": spec["durations_ms"] * 2})[0]]
    assert twice == once + once


def test_recipes_and_elements_agree():
    shelf = recipes()
    assert {one["theme"] for one in shelf.values()} <= set(themes())
    for theme in themes():
        ramps = ramps_of(theme)
        for ramp in (ramps["glow"], ramps["smoke"]):
            light = [to_oklch(tuple(int(color[k:k + 2], 16) for k in (1, 3, 5)))[0] for color in ramp]
            assert light == sorted(light), f"{theme}: ramps go from dark to light"


# ---------------------------------------------------------------- words


@pytest.mark.parametrize("text, name, look", (
    ("explosión", "explosion", None), ("explosión de hielo", "explosion", "ice"), ("ice explosion", "explosion", "ice"), ("barrel explosion", "explosion", None),
    ("fuego azul", "fire", "#3b6fd1"), ("wall of fire", "fire", None), ("dragon fire", "fire", None), ("efecto de agua", "splash", None),
    ("bola de fuego", "fireball", None), ("bola de energía", "orb", None), ("magia oscura", "curse", None), ("dark magic explosion", "explosion", "shadow"),
    ("nube de veneno", "poison", None), ("nube de humo", "poof", None), ("nube de hielo", "poison", "ice"), ("tajo de espada", "slash", None),
    ("rayo de fuego", "lightning", "fire"), ("rayo láser rojo", "laser", "#d13b3b"), ("ice spikes", "ice", None), ("aliento de dragón", "breath", None),
    ("efecto de escudo mágico", "barrier", "arcane"), ("sword effect", "slash", None), ("viento", "gust", None), ("fuegos artificiales", "firework", None),
))
def test_a_sentence_names_an_effect(text, name, look):
    found = read(words_of(text))
    assert (found.name, found.theme or found.color, found.exact) == (name, look, True)


@pytest.mark.parametrize("text", (
    "espada de fuego", "fire sword", "golem de fuego", "fire golem", "poción de veneno", "poison potion", "explosive barrel", "laser gun", "pistola láser",
    "portal gun", "libro de magia oscura", "dark magic book", "smoke detector", "fire hydrant", "mago de fuego", "humidificador", "escudo mágico", "anillo de luz",
    "bosque con fuego", "espada con efecto de fuego", "hielo", "estrella", "bomba", "explosion staff", "aura sword", "tornado sword", "spell book of fire",
))
def test_things_made_of_an_element_are_not_effects(text):
    assert read(words_of(text)) is None


def test_an_unknown_effect_starts_from_a_burst_and_says_so(tmp_path):
    result = new_sprite("efecto de xilofón", tmp_path / "x")
    assert result["route"] == "effect" and "No recipe names this effect" in result["reason"]
    assert result["warnings"] == ["Not drawn from the request: xilofon. Edit the spec to show it."]


def test_new_writes_an_effect_an_agent_can_edit(tmp_path):
    result = new_sprite("explosión morada 16x16", tmp_path / "blast")
    spec = json.loads((tmp_path / "blast" / "spec.json").read_text(encoding="utf-8"))
    assert (result["route"], result["recipe"], spec["width"]) == ("effect", "explosion", 16)
    assert spec["ops"][0]["marks"] and "name" not in spec["ops"][0], "nothing is hidden behind a name"
    assert result["check"]["critique"] == [] and result["check"]["sprite"].endswith(".gif")
    with Image.open(result["check"]["film"]) as film:
        assert film.width > film.height > 3 * 16
    lines = (tmp_path / "blast" / "spec.json").read_text(encoding="utf-8").splitlines()
    assert sum('"mark"' in line for line in lines) == len(spec["ops"][0]["marks"]), "one mark per line"


@pytest.mark.parametrize("text, route", (("espada de fuego", "item"), ("fondo de fuego", "backdrop"), ("suelo de hielo", "floor"), ("golem de fuego", "figure")))
def test_other_routes_keep_their_subjects(text, route, tmp_path):
    assert new_sprite(text, tmp_path / "x")["route"] == route


def test_a_color_moves_the_whole_ramp():
    def light(color):
        return mean(to_oklch(tuple(int(tone[k:k + 2], 16) for k in (1, 3, 5)))[0] for tone in ramps_from(color)["glow"])

    assert light("#3d3a4b") < light("#3b6fd1") < light("#d9d6d2")


# ---------------------------------------------------------------- the op


def test_an_effect_joins_a_character_and_sets_the_length():
    body = {"op": "rect", "x": 4, "y": 10, "w": 6, "h": 12, "color": "#884422"}
    spec = {"width": 32, "height": 32, "ops": [body, {"op": "effect", "name": "impact", "size": 16, "x": 22, "y": 12, "start": 2}]}
    frames, _ = run_frames(spec)
    assert len(frames) == 2 + len(recipes()["impact"]["durations_ms"])
    before, hit = frames[0].pixels, frames[3].pixels
    changed = [k for k, (one, other) in enumerate(zip(before, hit)) if one != other]
    assert changed and min(k % 32 for k in changed) >= 14 and max(k % 32 for k in changed) < 30
    assert len({pixel for pixel in hit if pixel[3]} - {pixel for pixel in before if pixel[3]}) <= 5, "no outline around the effect"


def test_a_still_shows_one_drawing():
    still = {"width": 32, "height": 32, "style": "lineless", "ops": [{"op": "effect", "name": "explosion", "frame": 4}]}
    frames, _ = run_frames(still)
    assert len(frames) == 1 and frames[0].pixels == run_frames(effect_spec(Request("explosion"), 32))[0][4].pixels


def test_mirror_draws_the_other_side():
    mark = {"mark": "arc", "at": [8, 16], "r": 7, "from": 100, "to": 260, "width": 4, "mirror": True}
    frame = run_frames(_spec([mark], (100, 100)))[0][0]
    solid = {(k % 32, k // 32) for k, pixel in enumerate(frame.pixels) if pixel[3]}
    assert solid and sum((31 - x, y) in solid for x, y in solid) / len(solid) > 0.9


@pytest.mark.parametrize("fields, message", (
    ({}, "effect needs marks, or the name of a recipe"),
    ({"name": "kaboom"}, "'kaboom' is not a recipe; choose from aura"),
    ({"marks": [{"mark": "blob"}]}, r"marks\[0\] \(blob\): mark must be one of disc"),
    ({"marks": [{"mark": "ring", "radius": 4}]}, r"marks\[0\] \(ring\): unknown field 'radius'"),
    ({"marks": [{"mark": "cloud", "holow": 0.4}]}, "did you mean 'hollow'"),
    ({"marks": [{"mark": "disc", "ramp": "lava"}]}, "ramp 'lava' is not in colors, which has wood, glow, smoke"),
    ({"marks": [{"mark": "disc", "life": 0}]}, r"marks\[0\].life must be a whole number from 1"),
    ({"marks": [{"mark": "rows", "rows": ["12", "1"]}]}, "strings of the same length"),
    ({"marks": [{"mark": "rows", "rows": ["1x"]}]}, "rows use 'x'"),
    ({"marks": [{"mark": "bolt"}]}, "a bolt goes from at to to"),
    ({"marks": [{"mark": "trail"}]}, "a trail needs its path"),
    ({"name": "fire", "theme": "cheese"}, "theme 'cheese' is unknown"),
    ({"name": "fire", "size": 64}, "size must be 16 or 32"),
))
def test_mistakes_name_the_mark_and_the_fix(fields, message):
    with pytest.raises(ValueError, match=message):
        run_frames({"width": 32, "height": 32, "ops": [{"op": "effect", **fields}]})


# ---------------------------------------------------------------- critique over time


def test_a_blast_with_rhythm_has_nothing_to_fix():
    assert _measures([FLASH, PUFF]) == []


@pytest.mark.parametrize("measure, marks, durations, op", (
    ("even_time", [FLASH, PUFF], (80,) * 6, {}),
    ("late_peak", [{**PUFF, "r": [1, 6], "hollow": 1}, {"mark": "disc", "born": 5, "life": 1, "r": 14, "heat": 5}], (50, 60, 70, 80, 90, 110), {}),
    ("does_not_end", [FLASH, {**PUFF, "hollow": 1, "r": 8}], (50, 60, 70, 80, 90, 110), {}),
    ("one_beat", [{"mark": "disc", "born": 0, "life": 6, "r": [9, 1]}, {"mark": "ring", "born": 0, "life": 6, "gaps": 4}, {"mark": "sparks", "born": 0, "life": 6}], (50, 60, 70, 80, 90, 110), {}),
    ("slow", [FLASH, PUFF], (50, 400, 500, 500, 500, 500), {}),
    ("cut", [FLASH, {**PUFF, "at": [30, 30]}], (50, 60, 70, 80, 90, 110), {}),
    ("still", [{"mark": "disc", "r": 9}, {"mark": "disc", "born": 0, "life": 1, "at": [16, 16], "r": 1, "heat": 5}], (90,) * 4, {"loop": True}),
    ("specks", [FLASH, {"mark": "sparks", "born": 1, "life": 5, "count": 22, "length": 1, "start": 8, "reach": 8}], (50, 60, 70, 80, 90, 110), {}),
))
def test_the_critique_names_what_time_shows(measure, marks, durations, op):
    assert measure in _measures(marks, durations, **op)


# ---------------------------------------------------------------- command


def test_the_command_lists_draws_and_exports(tmp_path, capsys):
    assert main(["effects"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert {one["name"] for one in listed["effects"]} == set(recipes()) and "ice" in listed["themes"]

    assert main(["effects", "--only", "fire,slash", "--size", "16", "-o", str(tmp_path / "sheet.png")]) == 0
    assert main(["effects", "--only", "fire,slash", "--size", "16", "-o", str(tmp_path / "board.gif")]) == 0
    with Image.open(tmp_path / "board.gif") as board:
        assert board.n_frames > 10 and board.size == (2 * 22 * 3, 22 * 3)
    capsys.readouterr()

    assert main(["effects", "--only", "fire", "--theme", "own,ice", "--size", "16", "-o", str(tmp_path / "pack")]) == 0
    assert json.loads(capsys.readouterr().out)["files"] == ["fire_fire_16.png", "fire_ice_16.png"]
    times = json.loads((tmp_path / "pack" / "fire_ice_16.json").read_text(encoding="utf-8"))
    assert [frame["duration_ms"] for frame in times["frames"]] == recipes()["fire"]["durations_ms"]
    assert (tmp_path / "pack" / "fire_ice_16.tres").exists() and (tmp_path / "pack" / "specs" / "fire_ice_16.json").exists()

    assert main(["effects", "--only", "kaboom"]) == 1
    assert "choose from" in capsys.readouterr().err


def test_a_written_spec_reads_back_the_same():
    spec = effect_spec(Request("curse", None, "#3b6fd1"), 32)
    assert json.loads(format_effect(spec)) == spec
