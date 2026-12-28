"""Loops and the seams that wrap around a strand: ropes, braids, wrapped grips, hoops."""

import math

import pytest

from pixelai.runner import run_frames
from pixelai.strands import expand_wrap, loop_pace, loop_points

ROD = {"id": "rod", "shape": "stroke", "points": [[4, 16], [28, 16]], "width": 6, "color": "#808080", "form": "flat"}
HOOP = {"id": "hoop", "shape": "loop", "cx": 16, "cy": 16, "rx": 12, "ry": 6, "width": 4, "color": "#808080", "form": "flat"}
STRIPE = {"shape": "wrap", "of": "rod", "step": 4, "width": 1, "color": "#d02020"}


def draw(*parts, size=32, **op):
    return run_frames({"width": size, "height": size, "style": "lineless", "ops": [{"op": "shaded_parts", "size": size, "fit": False, "parts": list(parts), **op}]})[0][0]


def solid(canvas):
    return {(k % canvas.width, k // canvas.width) for k, pixel in enumerate(canvas.pixels) if pixel[3]}


def reds(canvas):
    return {(k % canvas.width, k // canvas.width) for k, (r, g, b, a) in enumerate(canvas.pixels) if a and r > 2 * max(g, b)}


def middles(seams):
    return [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in (seam["points"] for seam in seams)]


def test_a_loop_is_open_and_its_arc_keeps_a_stretch_of_it():
    whole, upper = solid(draw(HOOP)), solid(draw({**HOOP, "arc": [180, 360]}))
    assert (16, 16) not in whole and (4, 16) in whole and (16, 10) in whole and (16, 22) in whole
    assert upper < whole and max(y for _, y in upper) <= 18


def test_seams_keep_their_distance_lean_one_way_and_stay_on_the_strand():
    seams = list(expand_wrap({"shape": "wrap", "of": "rod", "tone": -1, "step": 4}, [[4, 16], [28, 16]], [6, 6]))
    places = [x for x, _ in middles(seams)]
    assert places == pytest.approx([6, 10, 14, 18, 22, 26])
    assert all(a[0] < b[0] and a[1] < b[1] for a, b in (seam["points"] for seam in seams))
    straight = list(expand_wrap({"shape": "wrap", "of": "rod", "tone": -1, "lean": 0}, [[4, 16], [28, 16]], [6, 6]))
    assert all(a[0] == pytest.approx(b[0]) for a, b in (seam["points"] for seam in straight))
    striped = reds(draw(ROD, {**STRIPE, "width": 2}))
    assert striped and striped < solid(draw(ROD))


def test_a_stretch_of_the_strand_can_be_wrapped():
    half = reds(draw(ROD, {**STRIPE, "span": [0, 0.5]}))
    assert half and max(x for x, _ in half) <= 17


def test_a_flattened_hoop_holds_as_many_seams_at_its_sides_as_on_the_round_thing_it_draws():
    loop = {"cx": 16, "cy": 16, "rx": 12, "ry": 4}
    seams = middles(expand_wrap({"shape": "wrap", "of": "hoop", "tone": -1, "step": 2 * math.pi * 12 / 16}, loop_points(loop), [4] * 49, loop_pace(loop)))
    assert len(seams) == 16
    assert sum(x < 16 - 12 * math.sin(math.pi / 4) for x, _ in seams) == 4, "a quarter of the hoop, a quarter of the seams"


def test_the_seams_follow_the_mirror_copy_of_their_strand():
    leg = {**ROD, "points": [[6, 6], [6, 26]], "mirror": True}
    marks = reds(draw(leg, STRIPE))
    assert {31 - x for x, _ in marks} == {x for x, _ in marks}


def test_what_is_drawn_on_a_skipped_part_is_skipped_with_it():
    ball = {"id": "ball", "shape": "ellipse", "cx": 16, "cy": 16, "rx": 14, "ry": 14, "color": "#404080"}
    fine = [{**ROD, "detail": True}, STRIPE, {"shape": "stroke", "points": [[6, 14], [20, 14]], "width": 1, "color": "#d02020", "on": "rod"}]
    assert reds(draw(ball, *fine)) and not reds(draw(ball, *fine, size=16))
    assert solid(draw(ball, *fine, size=16)) == solid(draw(ball, size=16))


@pytest.mark.parametrize(("parts", "said"), [
    ([{**HOOP, "rx": 0}], "rx and ry above 0"),
    ([{**HOOP, "arc": [200, 100]}], "arc as"),
    ([{**ROD, "arc": [0, 90]}], "arc needs a loop"),
    ([{**ROD, "step": 3}], "step needs a wrap"),
    ([{"id": "ball", "shape": "ellipse", "cx": 16, "cy": 16, "rx": 9, "ry": 9, "color": "#808080"}, {**STRIPE, "of": "ball"}], "earlier stroke or loop"),
    ([ROD, {**STRIPE, "step": 0}], "step above 0"),
    ([ROD, {**STRIPE, "span": [-1, 1]}], "from 0 to 1"),
    ([ROD, {"shape": "wrap", "of": "rod"}], "needs a color, a tone"),
])
def test_an_unusable_loop_or_wrap_says_what_to_write(parts, said):
    with pytest.raises(ValueError, match=said):
        draw(*parts)
