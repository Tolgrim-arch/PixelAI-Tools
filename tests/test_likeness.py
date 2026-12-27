"""Icons of one inventory must be told apart at a glance."""

import json

import pytest

from pixelai import cli, item_library
from pixelai.canvas import Canvas
from pixelai.exporter import export_png
from pixelai.likeness import SAME, confusable, difference, glance
from pixelai.runner import run_spec
from pixelai.sizing import set_issues


def icon(name, size=16, **changes):
    spec = item_library.item_spec(name, [], size, outline="ink")[0]
    spec["ops"][0]["colors"].update(changes)
    return run_spec({**spec, "color_limit": 16})


@pytest.mark.parametrize("size", (16, 32))
def test_no_two_items_of_the_library_look_the_same(size):
    assert confusable([(name, icon(name, size)) for name in item_library.recipes()]) == []


def test_position_in_the_tile_and_tone_do_not_make_an_item_new():
    pictures = []
    for x, y in ((0, 0), (5, 3)):
        pictures.append(Canvas(16, 16))
        pictures[-1].draw_rect(x, y, 9, 11, (143, 155, 176, 255))
    assert difference(*map(glance, pictures)) == 0
    assert difference(glance(icon("sword")), glance(icon("sword", blade="#9aa6ba"))) < SAME / 2


def test_color_alone_separates_potions():
    red, blue = icon("potion", liquid="#d13b3b"), icon("potion", liquid="#3b6fd1")
    assert difference(glance(red), glance(blue)) > SAME


def test_critique_names_the_pair_and_the_repair(tmp_path, capsys):
    paths = []
    for name, one in (("sword", icon("sword")), ("blade", icon("sword", blade="#9aa6ba")), ("apple", icon("apple"))):
        paths.append(str(tmp_path / f"{name}.png"))
        export_png(one, paths[-1])
    assert cli.main(["critique", *paths, "--set", "icons"]) == 0
    found = [one for one in json.loads(capsys.readouterr().out)["set"] if one["measure"] == "same_look"]
    assert [sorted(one["sprites"]) for one in found] == [["blade.png", "sword.png"]]
    assert "silhouette" in found[0]["fix"]
    assert cli.main(["critique", *paths, "--set", "world"]) == 0  # two equal trees are a forest, not a mistake
    assert not [one for one in json.loads(capsys.readouterr().out)["set"] if one["measure"] == "same_look"]


def test_a_tiny_icon_and_a_palette_for_each_sprite_are_reported():
    tiny = Canvas(16, 16)
    tiny.draw_rect(6, 6, 4, 4, (200, 60, 60, 255))
    issues = set_issues([("sword", icon("sword")), ("apple", icon("apple")), ("gem", icon("gem")), ("dot", tiny)])
    assert [one["sprites"] for one in issues if one["measure"] == "mixed_scale"] == [["dot"]]
    assert not [one for one in issues if one["measure"] == "many_colors"]
    names = ("sword", "apple", "gem", "potion", "scroll", "backpack", "frog", "book")
    assert [one["fix"] for one in set_issues([(name, icon(name)) for name in names]) if one["measure"] == "many_colors"][0].endswith("--colors 64")


def test_an_empty_picture_is_ignored():
    assert confusable([("nothing", Canvas(16, 16)), ("void", Canvas(16, 16))]) == []
