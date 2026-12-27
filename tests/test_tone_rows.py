"""Items typed pixel by pixel at 16x16."""

import json

import pytest

from pixelai.item_library import item_spec, recipes
from pixelai.runner import run_frames
from pixelai.sprite_cli import new_sprite
from pixelai.tone_ramp import to_oklch
from pixelai.tone_rows import small_ramp


def _frame(size=16, **op):
    return run_frames({"width": size, "height": size, "style": "lineless", "auto_pad": False,
                       "ops": [{"op": "tone_rows", "colors": {"a": "#8f9bb0", "b": "#a5683a"}, **op}]})[0][0]


@pytest.mark.parametrize("name", sorted(recipes()))
def test_every_recipe_has_its_own_small_drawing(name):
    op = item_spec(name, [], 16)[0]["ops"][0]
    assert op["op"] == "tone_rows"
    assert len(op["rows"]) <= 14 and max(map(len, op["rows"])) <= 14, "leave a pixel for the border"
    letters = set("".join(op["rows"])) - set(".#")
    assert letters <= set("".join(op["tones"].values()))
    assert all(set(keys) & letters for keys in op["tones"].values()), "a color that is never drawn cannot be recolored"


@pytest.mark.parametrize("base", ("#8f9bb0", "#cf2a34", "#e0a030", "#474556", "#f4e6c8"))
def test_small_tones_are_far_apart(base):
    ramp = small_ramp(tuple(int(base[k:k + 2], 16) for k in (1, 3, 5)) + (255,))
    light = [to_oklch(color)[0] for color in ramp]
    assert light == sorted(light) and ramp[2][:3] == tuple(int(base[k:k + 2], 16) for k in (1, 3, 5))
    assert light[2] - light[1] > 0.05 and light[1] - light[0] > 0.05


def test_letters_follow_the_order_of_colors_and_the_drawing_is_centered():
    frame = _frame(rows=["3c", "#."])
    assert frame.get_pixel(7, 7) == (0x8F, 0x9B, 0xB0, 255) and frame.get_pixel(8, 7) == (0xA5, 0x68, 0x3A, 255)
    assert to_oklch(frame.get_pixel(7, 8))[0] < 0.25 and frame.get_pixel(8, 8)[3] == 0


@pytest.mark.parametrize("fields, message", (
    ({"rows": ["33", "3"]}, r"rows\[1\] has 1"),
    ({"rows": ["3q"]}, r"rows\[0\]\[1\] is 'q'"),
    ({"rows": ["3" * 17]}, "17x1 and does not fit 16x16"),
    ({"rows": ["3"], "tones": {"a": "123"}}, "needs 5 characters"),
    ({"rows": ["3"], "tones": {"z": "12345"}}, "not in colors"),
    ({"rows": []}, "requires 'rows'"),
))
def test_mistakes_say_where_they_are(fields, message):
    with pytest.raises(ValueError, match=message):
        _frame(**fields)


FIRE = ["#5a1f35", "#b5322f", "#ef7a2a", "#ffcc4d", "#fff6d6"]


def _colors_of(op):
    spec = {"width": 32, "height": 32, "style": "lineless", "auto_pad": False, "ops": [op]}
    return {"#%02x%02x%02x" % pixel[:3] for pixel in run_frames(spec)[0][0].pixels if pixel[3]}


@pytest.mark.parametrize("op", (
    {"op": "tone_rows", "colors": {"blade": FIRE}, "rows": ["12345"]},
    {"op": "shaded_parts", "size": 32, "colors": {"blade": FIRE}, "parts": [
        {"shape": "ellipse", "cx": 16, "cy": 16, "rx": 13, "ry": 13, "color": "blade", "material": "metal"}]},
    {"op": "shaded_parts", "size": 32, "colors": {"blade": FIRE}, "parts": [
        {"shape": "ellipse", "cx": 16, "cy": 16, "rx": 13, "ry": 13, "color": "blade", "form": "round", "texture": "scales"}]},
))
def test_five_tones_picked_by_hand_are_the_only_ones(op):
    assert _colors_of(op) == set(FIRE)


def test_a_short_list_of_tones_is_refused():
    with pytest.raises(ValueError, match="colors.blade is one color, or a list of 5 tones"):
        _colors_of({"op": "tone_rows", "colors": {"blade": FIRE[:3]}, "rows": ["123"]})


def test_words_recolor_the_small_drawing():
    colors = item_spec("sword", ["gold", "sword"], 16)[0]["ops"][0]["colors"]
    assert colors["blade"] == "#dfa23a"
    beer = item_spec("beer", ["ruby", "beer"], 16)[0]["ops"][0]["colors"]  # its 32px color, wood, is not in this drawing
    assert beer["drink"] == "#d2374f"


def test_an_unlisted_item_starts_as_typed_rows(tmp_path):
    result = new_sprite("compass", tmp_path / "c", 16)
    op = json.loads((tmp_path / "c" / "spec.json").read_text(encoding="utf-8"))["ops"][0]
    assert result["route"] == "draw" and op["op"] == "tone_rows" and len(op["rows"]) == 14
    example = result["brief"]["example"]
    assert _frame(**example).pixels.count((0, 0, 0, 0)) < 200
