"""The door of the item library: what a recipe must meet, and the command that puts a finished drawing on the shelf."""

from copy import deepcopy
import json
import re

import pytest

from pixelai import item_library, item_recipe, sprite_cli
from pixelai.cli import main
from pixelai.item_library import item_spec, on_trial, recipes
from pixelai.item_recipe import format_recipe, recipe_from, shelf_path
from pixelai.item_review import nearest, problems


@pytest.fixture(autouse=True)
def _words_only(monkeypatch):
    """Who draws a word matters to the review, and not the picture that ``new`` makes of it."""
    monkeypatch.setattr(sprite_cli, "check_sprite", lambda path: {})


@pytest.mark.parametrize("name", sorted(recipes()))
def test_every_recipe_of_the_library_could_be_saved_today(name):
    assert problems(recipes()[name]) == []


@pytest.mark.parametrize("name", sorted(recipes()))
def test_a_recipe_is_written_as_its_file_and_read_back_from_its_drawings(name):
    recipe = recipes()[name]
    assert format_recipe(recipe) == shelf_path(name).read_text(encoding="utf-8")
    assert recipe_from(name, {size: item_spec(name, [], size)[0]["ops"][0] for size in (16, 32)}) == recipe


def _noise(recipe):
    recipe["small"]["rows"] = ["".join("12345abcde"[(3 * x + 7 * y + x * y) % 10] for x in range(14)) for y in range(14)]


def _in_the_air(recipe):
    recipe["small"]["grip"] = [0, 0]


def _without_a_name(recipe):
    recipe.update(json.loads(json.dumps(recipe).replace('"earth"', '"stuff"')))


@pytest.mark.parametrize("change, told", [
    (lambda one: one.update(aliases=["shovel", "espada"]), "'espada' asks for sword already"),
    (lambda one: one.update(aliases=["shovel", "Pala"]), "plain lower case words"), (lambda one: one.update(aliases=["shovel"]), "English and in Spanish"),
    (lambda one: one.update(aliases=["shovel", "fireball"]), 'new "fireball" draws another thing'),
    (lambda one: one.update(color_key="edge"), "color_key is 'edge', and the colors at 16 are"), (lambda one: one.update(charge="edge"), "charge is edge"),
    (lambda one: one["small"].update(rows=[]), "no drawing at 16"), (lambda one: one.update(parts=[]), "no drawing at 32"),
    (lambda one: one["colors"].update(gem="#ff0000"), "At 32 no pixel shows the color 'gem'"), (_noise, "At 16, lone_pixels"), (_in_the_air, "At 16 the grip"),
    (_without_a_name, "No request can name the color 'stuff' at 32"),
    (lambda one: one.update(keep={"mirror": "It is a shovel, seen from the front"}), "keep names 'mirror'"),
])
def test_a_broken_recipe_is_told_what_to_repair(change, told):
    recipe = recipes()["shovel"]
    change(recipe)
    found = problems(recipe)
    assert any(told in line for line in found), found
    assert recipes()["shovel"] != recipe, "a trial leaves the library as it was"


def test_two_items_that_a_player_would_mix_up_are_refused():
    twin = {**recipes()["sword"], "name": "saber", "aliases": ["saber", "sable"]}
    assert [line.split(" (")[0] for line in problems(twin)] == ["At 16 it looks like sword", "At 32 it looks like sword"]
    assert nearest(twin, 16)[0] == (0, "sword") and len(nearest(twin, 32)) == 3


@pytest.fixture
def shed(tmp_path, monkeypatch):
    """A library in a temporary folder that knows no shovel, and one drawn at both sizes."""
    for size in (16, 32):
        (tmp_path / f"s{size}").mkdir()
        (tmp_path / f"s{size}" / "spec.json").write_text(json.dumps(item_spec("shovel", [], size)[0]), encoding="utf-8")
    monkeypatch.setattr(item_recipe, "library_root", lambda: tmp_path / "library")
    monkeypatch.delitem(item_library._library(), "shovel")
    return tmp_path


def _save(shed, *options, sources=("s16", "s32"), name="shovel"):
    return main(["items", "save", name, *(str(shed / source) for source in sources), *options, "--json"])


def recipes_colors(text):
    recipe = json.loads(text)
    return {**recipe["colors"], **recipe["small"].get("colors", {})}


KEYS = ("--words", "pala", "spade", "--color", "handle", "--material", "blade", "--charge", "blade")


def test_two_drawings_become_the_file_of_a_recipe(shed, capsys):
    text = (item_library.library_root() / "items" / "shovel.json").read_text(encoding="utf-8")
    assert _save(shed, *KEYS) == 0
    told = json.loads(capsys.readouterr().out)
    assert (shed / "library" / "items" / "shovel.json").read_text(encoding="utf-8") == text
    assert told["words"] == ["shovel", "pala", "spade"] and told["changes"] == {"color": "handle", "material": "blade", "element": "blade"}
    assert "mango" in told["parts"]["handle"].split() and set(told["parts"]) == set(recipes_colors(text))
    assert (shed / "s16" / "recipe.png").is_file() and len(told["looks_like"]["16"]) == 3 and "test_item_review" in told["next"]
    assert "pixelai judge" in told["warnings"][0] and "installed copy" in told["warnings"][-1]


def test_a_drawing_that_won_its_blind_rounds_raises_no_doubt(shed, capsys):
    for one in ("s16", "s32"):
        (shed / one / "judge").mkdir()
        (shed / one / "judge" / "best.json").write_bytes((shed / one / "spec.json").read_bytes())
    assert _save(shed, *KEYS) == 0
    assert not [one for one in json.loads(capsys.readouterr().out)["warnings"] if "judge" in one]


def test_what_is_not_said_is_taken_from_the_drawing(shed, capsys):
    assert _save(shed, "--words", "pala") == 0
    assert json.loads(capsys.readouterr().out)["changes"] == {"color": "blade", "material": "blade", "element": None}


def test_a_refusal_lists_the_repairs_and_writes_nothing(shed, capsys):
    assert _save(shed, "--words", "espada", "--charge", "gem") == 1
    told = json.loads(capsys.readouterr().err)["message"]
    assert "shovel was not saved" in told and "- 'espada' asks for sword already: choose another name, or take it out of" in told and "- charge is gem" in told
    assert not (shed / "library").exists()


def test_replace_changes_one_drawing_and_keeps_the_rest(shed, capsys):
    spec = json.loads((shed / "s16" / "spec.json").read_text(encoding="utf-8"))
    spec["ops"][0]["rows"][0] = ".........ddd.."
    (shed / "s16" / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    old = json.loads((item_library.library_root() / "items" / "shovel.json").read_text(encoding="utf-8"))
    with on_trial(deepcopy(old)):
        assert _save(shed, sources=["s16"]) == 1 and "--replace" in json.loads(capsys.readouterr().err)["message"]
        assert _save(shed, "--replace", sources=["s16"]) == 0
    new = json.loads((shed / "library" / "items" / "shovel.json").read_text(encoding="utf-8"))
    assert new["small"].pop("rows") == spec["ops"][0]["rows"]
    del old["small"]["rows"]
    assert new == old


def test_replace_without_a_drawing_changes_what_is_said_of_the_item(shed, capsys):
    old = json.loads((item_library.library_root() / "items" / "shovel.json").read_text(encoding="utf-8"))
    with on_trial(deepcopy(old)):
        assert _save(shed, "--replace", "--words", "pala de jardín", "--vessel", "open", "-o", str(shed / "proof.png"), sources=()) == 0
    new = json.loads((shed / "library" / "items" / "shovel.json").read_text(encoding="utf-8"))
    assert new["aliases"] == [*old["aliases"], "pala_de_jardin"] and new["vessel"] == "open" and (shed / "proof.png").is_file()
    assert {key: value for key, value in new.items() if key not in ("aliases", "vessel")} == {key: value for key, value in old.items() if key != "aliases"}


@pytest.mark.parametrize("sources, change, told", [
    (["s16"], None, "no drawing at 32. Draw it: pixelai new"), (["s16", "s16"], None, "Two drawings at 16"),
    (["s16", "s32"], lambda spec: spec.update(fx=[{"type": "sheen_sweep"}]), "cannot keep fx"), (["s16", "s32"], lambda spec: spec["ops"][0].update(x=1), "cannot keep ops[0].x"),
    (["s16", "s32"], lambda spec: spec["ops"].append({"op": "pixel", "x": 1, "y": 1, "color": "#fff"}), "this spec has tone_rows, pixel"),
    (["s16", "s32"], lambda spec: spec.update(width=24, height=24), "draws the item at 16x16, and this one is 24x24"),
])
def test_a_drawing_that_no_recipe_can_hold_says_why(shed, capsys, sources, change, told):
    if change:
        spec = json.loads((shed / "s16" / "spec.json").read_text(encoding="utf-8"))
        change(spec)
        (shed / "s16" / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    assert _save(shed, *KEYS, sources=sources) == 1
    assert told in json.loads(capsys.readouterr().err)["message"]


def test_a_color_without_a_name_cannot_be_painted(shed, capsys):
    spec = json.loads((shed / "s32" / "spec.json").read_text(encoding="utf-8"))
    spec["ops"][0]["parts"][0]["color"] = "#a5683a"
    (shed / "s32" / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    assert _save(shed, *KEYS) == 1
    assert "The parts use #a5683a. Give each color a name" in json.loads(capsys.readouterr().err)["message"]


def test_a_reason_to_keep_a_fault_is_a_sentence(shed, capsys):
    with pytest.raises(SystemExit):
        _save(shed, *KEYS, "--keep", "pillow=glows")
    assert "four words or more" in capsys.readouterr().err


def test_the_examples_of_the_guides_can_be_run():
    """A new item takes its name from the examples that called it missing."""
    root = shelf_path("sword").parents[2]
    pages = [root / "README.md", *(root / "docs").glob("*.md"), *(root / "skills").glob("*/SKILL.md"), root / "pixelai" / "item_cli.py"]
    told = [(name, "--replace" in rest) for page in pages for name, rest in re.findall(r"items save ([a-z_]+)([^`\n]*)", page.read_text(encoding="utf-8"))]
    drawn = {name for name, replaced in told if replaced != (name in recipes())}
    assert len(told) >= 4 and not drawn, f"The guides show how to save {drawn} as something new. Give them another example, from pixelai items --ideas"
    missing = [word for page in pages for word in re.findall(r'pixelai new "([^"]+)"[^\n]*# no recipe', page.read_text(encoding="utf-8"))]
    assert missing and not {word.replace(" ", "_") for word in missing} & {alias for recipe in recipes().values() for alias in recipe["aliases"]}
