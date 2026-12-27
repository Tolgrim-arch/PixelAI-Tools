"""Round solids seen in 3/4, and the rings that follow them."""

import pytest

from pixelai.critique import critique
from pixelai.item_library import item_spec, recipes
from pixelai.runner import run_frames
from pixelai.solids import Drum

CAN = {"id": "can", "shape": "drum", "foot": [16, 28], "top": [16, 10], "r": 10, "color": "#8f9bb0", "material": "metal"}
LABEL = {"shape": "ring", "of": "can", "at": 0.4, "width": 6, "color": "#d02020", "form": "flat"}


def draw(*parts, **op):
    return run_frames({"width": 32, "height": 32, "style": "lineless", "ops": [{"op": "shaded_parts", "size": 32, "fit": False, "parts": list(parts), **op}]})[0][0]


def reds(canvas):
    return {(k % 32, k // 32) for k, (r, g, b, a) in enumerate(canvas.pixels) if a and r > 2 * max(g, b)}


def test_a_drum_covers_its_axis_its_width_and_the_round_ends():
    solid = {(k % 32, k // 32) for k, pixel in enumerate(draw(CAN).pixels) if pixel[3]}
    assert (min(x for x, _ in solid), max(x for x, _ in solid)) == (6, 25)
    assert min(y for _, y in solid) < 8 and max(y for _, y in solid) > 29
    assert (6, 30) not in solid, "the foot is curved"


def test_a_ring_bends_with_the_drum_and_stays_on_it():
    label = reds(draw(CAN, LABEL))
    column = {x: max(y for a, y in label if a == x) for x in (7, 16, 24)}
    assert column[16] > column[7] and column[16] > column[24]
    assert {x for x, _ in label} == set(range(6, 26))
    half = reds(draw(CAN, {**LABEL, "span": [-1, 0]}))
    assert half and max(x for x, _ in half) <= 16 and half <= label


def test_marks_and_openings_reach_the_seen_end():
    plain, hollow = draw(CAN), draw({**CAN, "hollow": True})
    assert sum(plain.pixels[10 * 32 + 16][:3]) > sum(hollow.pixels[10 * 32 + 16][:3])
    lid = draw({**CAN, "cap": "#d02020", "material": "leather"})
    assert reds(lid) and max(y for _, y in reds(lid)) <= 14
    assert draw(CAN, {"shape": "rect", "x": 0, "y": 0, "w": 32, "h": 32, "tone": -2, "on": "can.top"}).pixels != plain.pixels


def test_a_belly_swells_the_middle_and_r_may_taper():
    drum = Drum({"foot": [0, 10], "top": [0, 0], "r": [4, 2], "belly": 3})
    assert drum.radius(0) == 4 and drum.radius(1) == 2 and drum.radius(0.5) == 6


@pytest.mark.parametrize("parts, message", [
    ([{**CAN, "id": ""}], "needs an id"), ([{**CAN, "top": [16, 28]}], "away from top"), ([{**CAN, "r": 0}], "r above 0"),
    ([{**CAN, "open": 3}], "open goes"), ([LABEL], "earlier part"), ([{"shape": "ellipse", "id": "can", "cx": 9, "cy": 9, "rx": 4, "ry": 4, "color": "red"}, LABEL], "earlier drum"), ([CAN, {**LABEL, "span": [1, -1]}], "span is"),
    ([{"shape": "ellipse", "cx": 9, "cy": 9, "rx": 4, "ry": 4, "color": "red", "hollow": True}], "needs a drum"),
    ([{"shape": "ellipse", "cx": 9, "cy": 9, "rx": 4, "ry": 4, "color": "red", "span": [0, 1]}], "needs a ring"),
])
def test_errors_name_the_fix(parts, message):
    with pytest.raises(ValueError, match=message):
        draw(*parts)


@pytest.mark.parametrize("name", sorted(recipes()))
def test_every_32px_recipe_passes_the_critique(name):
    canvas = run_frames(item_spec(name, [], 32, outline="ink")[0])[0][0]
    assert [one["measure"] for one in critique(canvas)["issues"]] == [] and not canvas.warnings
