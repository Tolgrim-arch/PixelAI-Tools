"""Prisms, the ink border and the measured critique."""

import json

import pytest

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.critique import critique
from pixelai.item_library import item_spec, recipes
from pixelai.knowledge_cli import get_topic
from pixelai.runner import run_frames
from pixelai.tone_ramp import to_oklch

BOX = {"id": "box", "shape": "prism", "points": [[3, 12], [20, 14], [20, 29], [3, 26]], "depth": [8, -7], "color": "#5a6fc0"}


def draw(parts, size=32, **spec):
    return run_frames({"width": size, "height": size, "fresh": True, "style": "lineless", "auto_pad": False,
                       "ops": [{"op": "shaded_parts", "size": size, "fit": False, "parts": parts}], **spec})[0][0]


def level(canvas, x, y):
    return to_oklch(canvas.get_pixel(x, y))[0]


@pytest.mark.parametrize("finish", ["matte", "satin", "gloss", "metal"])
def test_prism_planes_have_their_own_light(finish):
    canvas = draw([{**BOX, "finish": finish}])
    assert level(canvas, 20, 9) > level(canvas, 8, 18) > level(canvas, 24, 18)


def test_prism_planes_take_marks_by_name():
    plain = draw([BOX])
    marked = draw([BOX, {"shape": "rect", "x": 0, "y": 0, "w": 32, "h": 32, "color": "#ff0000", "form": "flat", "on": "box.side"}])
    changed = {i % 32 for i, (a, b) in enumerate(zip(plain.pixels, marked.pixels)) if a != b}
    assert changed and min(changed) >= 19


def test_curved_prism_has_no_seams():
    coin = {"shape": "prism", "points": [[4, 10], [8, 3], [16, 2], [23, 7], [25, 16], [21, 24], [13, 26], [6, 21]],
            "smooth": True, "depth": [4, 4], "color": "#e6a531", "finish": "metal"}
    for size in (32, 64):
        canvas = draw([coin], size)
        for y in range(size):
            row = [x for x in range(size) if canvas.get_pixel(x, y)[3]]
            assert not row or len(row) == row[-1] - row[0] + 1


def test_prism_errors_name_the_fix():
    with pytest.raises(ValueError, match="depth"):
        draw([{**BOX, "depth": [0, 0]}])


def test_lone_gaps_between_parts_are_closed_but_cuts_stay_open():
    around = [{"shape": "rect", "x": x, "y": y, "w": w, "h": h, "color": "#a07040", "form": "flat"}
              for x, y, w, h in ((8, 8, 9, 4), (8, 13, 9, 4), (8, 12, 4, 1), (13, 12, 4, 1))]
    assert draw(around).get_pixel(12, 12)[3] == 255
    solid = {"shape": "rect", "x": 8, "y": 8, "w": 9, "h": 9, "color": "#a07040", "form": "flat"}
    hole = {"shape": "rect", "x": 12, "y": 12, "w": 1, "h": 1, "cut": True}
    assert draw([solid, hole]).get_pixel(12, 12)[3] == 0


def test_ink_border_is_near_black_and_opens_toward_the_light():
    ball = {"shape": "rect", "x": 8, "y": 8, "w": 16, "h": 16, "color": "#e8c060", "form": "flat"}
    canvas = draw([ball], style="ext_outline", outline="ink")
    assert level(canvas, 16, 24) < 0.2 and level(canvas, 24, 16) < 0.2
    assert 0.25 < level(canvas, 16, 7) < 0.45


def test_critique_locates_the_plastic_area():
    canvas = Canvas(32, 32)
    canvas.draw_rect(4, 4, 24, 24, (200, 120, 60, 255))
    found = critique(canvas)
    flat = next(issue for issue in found["issues"] if issue["measure"] == "largest_area")
    assert "[5, 5, 26, 26]" in flat["problem"] and flat["fix"]
    json.dumps(found)


def test_critique_skips_what_it_cannot_judge():
    tile = Canvas(32, 32)
    tile.draw_rect(0, 0, 32, 32, (90, 140, 70, 255))
    assert critique(tile) is None and critique(Canvas(32, 32)) is None


@pytest.mark.parametrize("name", ["anvil", "backpack", "frog", "grimoire"])
def test_showpiece_recipes_pass_the_critique(name):
    assert name in recipes()
    assert critique(run_frames(item_spec(name, [], 32, outline="ink")[0])[0][0])["issues"] == []


def test_agent_route_reports_brief_and_critique(tmp_path, capsys):
    assert main(["new", "strange machine", "--size", "32", "-o", str(tmp_path / "draw")]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["route"] == "draw"
    spec = json.loads((tmp_path / "draw" / "spec.json").read_text(encoding="utf-8"))
    assert spec["outline"] == "ink"
    # The starter parts must work exactly as shown.
    spec["ops"][0]["parts"] = list(result["brief"]["build_with"].values())
    path = tmp_path / "draw" / "spec.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    assert main(["check", str(path)]) == 0
    checked = json.loads(capsys.readouterr().out)
    assert isinstance(checked["critique"], list) and not checked["warnings"]
    assert main(["critique", checked["sprite"]]) == 0
    assert json.loads(capsys.readouterr().out)["sprites"][0]["issues"] == checked["critique"]


def test_art_direction_is_available_without_the_repository_open():
    assert "Pick the construction" in get_topic("art-direction")["body"]
