"""The stumbles a CLI agent hit when asked for a sprite stay fixed."""
import argparse
import json

import pytest

from pixelai.cli import build_parser, main
from pixelai.color import parse_color
from pixelai.item_library import names_by_word
from pixelai.sprite_cli import ANIMALS
from pixelai.subject import match_subject

# Ten requests used to measure friction; the second value is the expected route.
REQUESTS = [
    ("poción de vida roja", "item"), ("espada de hierro", "item"), ("cofre del tesoro", "item"),
    ("gallina blanca", "preset"), ("árbol de roble", "prop"), ("hongo rojo", "item"),
    ("zorro mago", "draw"), ("fantasma", "figure"), ("casco de caballero", "item"),
    ("caballero con espada", "figure"),
]


def _json(capsys, *argv):
    code = main(list(argv))
    return code, json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("description,route", REQUESTS)
def test_request_reaches_a_reviewable_image(tmp_path, capsys, description, route):
    code, result = _json(capsys, "new", description, "-o", str(tmp_path), "--json")
    assert (code, result["route"]) == (0, route)
    code, checked = _json(capsys, "check", result["spec"], "--json")
    assert code == 0 and checked["frame_count"] == 1
    assert (tmp_path / "review.png").is_file() and (tmp_path / "sprite.png").is_file()
    assert any("empty" in w or "starting body" in w for w in checked["warnings"]) == (route == "draw")


def test_new_never_overwrites_a_spec(tmp_path, capsys):
    assert main(["new", "red potion", "-o", str(tmp_path)]) == 0
    assert main(["new", "red potion", "-o", str(tmp_path), "--json"]) == 1
    assert "already exists" in capsys.readouterr().err


def test_fixed_size_generators_only_match_their_native_size(tmp_path, capsys):
    _, result = _json(capsys, "new", "vaca", "-o", str(tmp_path), "--size", "16")
    assert result["route"] == "draw" and "32x32" in result["reason"]


def test_preset_words_match_the_subject_not_an_accessory():
    known = {**ANIMALS, **names_by_word()}
    assert match_subject("a red potion", known) == "potion"
    assert match_subject("caballero con espada", known) is None
    assert match_subject("ruby ring", known) == "ring"
    assert match_subject("anillo de rubí", known) == "anillo"


def test_every_runnable_command_accepts_json():
    def walk(parser):
        if parser.get_default("func"):
            yield parser
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction):
                for child in action.choices.values():
                    yield from walk(child)

    missing = [p.prog for p in walk(build_parser()) if "--json" not in p._option_string_actions]
    assert not missing


def test_text_output_is_wrapped_as_json(capsys):
    code, result = _json(capsys, "guide", "--op", "circle", "--json")
    assert code == 0 and result["ok"] and "circle" in result["output"]


def test_colors_help_the_caller():
    assert parse_color("white") == (255, 255, 255, 255)
    assert parse_color("red", {"red": (1, 2, 3, 255)}) == (1, 2, 3, 255)
    with pytest.raises(ValueError, match="Did you mean 'white'"):
        parse_color("whte")


def test_fill_true_means_filled(tmp_path):
    from pixelai.runner import run_frames

    spec = {"width": 16, "height": 16, "ops": [{"op": "circle", "cx": 8, "cy": 8, "r": 4, "color": "red", "fill": True}]}
    frames, _ = run_frames(spec)
    assert frames[0].get_pixel(8, 8)[3] == 255 and not frames[0].warnings


def test_a_mistake_in_an_animation_is_told_once_and_not_per_frame(tmp_path, capsys):
    assert main(["act", "knight", "-o", str(tmp_path / "knight"), "--json"]) == 0
    capsys.readouterr()
    path = tmp_path / "knight" / "spec.json"
    spec = json.loads(path.read_text(encoding="utf-8"))
    spec["ops"][0]["tilt"] = 3
    path.write_text(json.dumps(spec), encoding="utf-8")
    _, result = _json(capsys, "render", str(path), "-o", str(tmp_path / "sheet.png"), "--sheet", "--json")
    told = [warning for warning in result["warnings"] if "tilt" in warning]
    assert len(told) == 1 and "more" in told[0], "which frame it is first seen in, and in how many more"
