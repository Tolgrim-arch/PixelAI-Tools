"""Shading of described parts: tones, borders, recipes and the CLI around them."""
import json

import pytest

from pixelai.cli import main
from pixelai.color import luminance
from pixelai.form_shading import ramp_for
from pixelai.item_library import item_spec, names_by_word, recipes
from pixelai.runner import run_frames
from pixelai.tone_ramp import OUTLINE_RAMPS, material_ramp


def _render(op, size=32, **spec):
    frames, _ = run_frames({"width": size, "height": size, "ops": [{"op": "shaded_parts", "size": size, **op}], **spec})
    return frames[0]


BALL = {"shape": "ellipse", "cx": 16, "cy": 16, "rx": 12, "ry": 12, "color": "#a9713f"}


@pytest.mark.parametrize("name", sorted(recipes()))
@pytest.mark.parametrize("size", (16, 32, 64))
def test_every_recipe_renders_clean_at_every_size(name, size):
    frame = run_frames(item_spec(name, [], size)[0])[0][0]
    alphas = {pixel[3] for pixel in frame.pixels}
    assert not frame.warnings and alphas == {0, 255} and (frame.width, frame.height) == (size, size)
    colors = {pixel for pixel in frame.pixels if pixel[3]}
    assert 5 <= len(colors) <= 48


def test_a_rotated_blade_tip_stays_attached():
    frame = run_frames({**item_spec("sword", [], 32)[0], "style": "lineless"})[0][0]
    filled = {(k % 32, k // 32) for k, pixel in enumerate(frame.pixels) if pixel[3]}
    assert all(any((x + dx, y + dy) in filled for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))) for x, y in filled)


def test_recipe_words_are_unique():
    assert len(names_by_word()) == sum(len(recipe["aliases"]) for recipe in recipes().values())


@pytest.mark.parametrize("base", ("#a3adba", "#dfa23a", "#cf3b3b", "#5a9c48", "#3767a8", "#33303f"))
def test_ramp_rises_and_splits_warm_from_cool(base):
    rgba = tuple(int(base[k:k + 2], 16) for k in (1, 3, 5)) + (255,)
    warm, cool, neutral = (material_ramp(rgba, light) for light in ("warm", "cool", "neutral"))
    for ramp in (warm, cool, neutral):
        tones = [luminance(color) for color in ramp]
        assert tones == sorted(tones) and len(set(ramp)) == 6
    red_minus_blue = lambda color: color[0] - color[2]
    assert red_minus_blue(warm[4]) > red_minus_blue(cool[4])
    assert red_minus_blue(warm[0]) < red_minus_blue(cool[0])


def test_light_comes_from_the_upper_left():
    frame = _render({"parts": [BALL]})
    assert luminance(frame.get_pixel(11, 10)) > luminance(frame.get_pixel(16, 16)) > luminance(frame.get_pixel(23, 24))


@pytest.mark.parametrize("tone", sorted(OUTLINE_RAMPS))
def test_outline_is_external_and_follows_the_touching_color(tone):
    op = {"parts": [{**BALL, "form": "flat", "color": "#808080"}]}
    plain = _render(op, style="lineless")
    lined = _render(op, style="ext_outline", outline=tone)
    shadow = ramp_for((128, 128, 128, 255), "warm", "satin")[1]
    ink = tuple(round(value * factor) for value, factor in zip(shadow, OUTLINE_RAMPS[tone])) + (255,)
    for before, after in zip(plain.pixels, lined.pixels):
        assert after == before if before[3] else after in ((0, 0, 0, 0), ink)
    assert ink in lined.pixels


def test_unknown_outline_is_rejected():
    with pytest.raises(ValueError, match="Unknown outline"):
        _render({"parts": [BALL]}, style="ext_outline", outline="hot")


def test_rotation_keeps_the_item_on_canvas_and_the_light_fixed():
    blade = {"shape": "polygon", "points": [[14, 0], [18, 0], [18, 32], [14, 32]], "color": "#a3adba", "finish": "metal"}
    for angle in range(0, 360, 45):
        frame = _render({"angle": angle, "parts": [blade]})
        assert not frame.touches_border() and any(pixel[3] for pixel in frame.pixels)


@pytest.mark.parametrize("part,message", [
    ({"shape": "blob"}, "shape must be one of"),
    ({"shape": "ellipse", "cx": 1}, "also needs cy, rx, ry"),
    ({**BALL, "colour": "red"}, "unknown field colour"),
    ({**BALL, "on": "body"}, "not the id of an earlier part"),
    ({key: value for key, value in BALL.items() if key != "color"}, "needs a color"),
    ({**BALL, "tone": -1}, "color paints a new surface and tone lightens or darkens the one below"),
])
def test_part_errors_name_the_fix(part, message):
    with pytest.raises(ValueError, match=message):
        _render({"parts": [part]})


BOX = {"shape": "prism", "points": [[3, 12], [20, 12], [20, 28], [3, 28]], "depth": [8, -6], "color": "#a9713f", "id": "b"}
LINE = {"shape": "stroke", "points": [[21, 12], [27, 20]], "width": 2, "tone": -1}


def test_a_wrong_face_lists_the_ones_that_the_box_has():
    with pytest.raises(ValueError, match="it has b.front, b.side, b.top"):
        _render({"parts": [BOX, {**LINE, "on": "b.right"}]})
    assert _render({"parts": [{**BOX, "material": "wood"}, {**LINE, "on": "b.right"}]})
    assert _render({"parts": [BOX, {**LINE, "on": "b.side"}]})


def test_a_mark_with_an_id_can_hold_later_marks():
    ball = {**BALL, "id": "ball"}
    shade = {"shape": "rect", "x": 6, "y": 6, "w": 8, "h": 20, "tone": -1, "on": "ball", "id": "shade"}
    band = {"shape": "rect", "x": 0, "y": 14, "w": 32, "h": 3, "color": "#4fc3f7", "form": "flat"}
    changed = []
    for marks in ([shade], [{**band, "on": "ball"}], [shade, {**band, "on": "shade"}]):
        plain, marked = (_render({"parts": parts}).pixels for parts in ([ball], [ball, *marks]))
        changed.append({k for k, pair in enumerate(zip(plain, marked)) if pair[0] != pair[1]})
    dark, across, inside = changed
    blue = {k for k in inside if marked[k][2] > 150}
    assert blue and blue <= dark and blue < across


def test_color_and_material_words_reach_the_recipe():
    spec, ignored = item_spec("ring", ["gold", "ruby", "ring", "cursed"], 32)
    assert spec["ops"][0]["colors"]["stone"] == "#d2374f" and spec["ops"][0]["colors"]["band"] == "#dfa23a"
    assert ignored == ["cursed"]


def test_cli_item_flow(tmp_path, capsys):
    assert main(["new", "iron sword", "-o", str(tmp_path / "a"), "--outline", "cool", "--light", "cool"]) == 0
    result = json.loads(capsys.readouterr().out)
    spec = json.loads((tmp_path / "a" / "spec.json").read_text(encoding="utf-8"))
    assert spec["outline"] == "cool" and spec["ops"][0]["light"] == "cool" and len(result["check"]["grip"]) == 2
    assert main(["check", result["spec"], "--compare-outlines"]) == 0
    assert (tmp_path / "a" / "outlines.png").is_file()
    assert main(["new", "gear", "-o", str(tmp_path / "b")]) == 0
    capsys.readouterr()
    assert main(["items", "-o", str(tmp_path / "items.png")]) == 0
    assert (tmp_path / "items.png").is_file() and len(json.loads(capsys.readouterr().out)["items"]) >= 30


def test_render_outline_flag_overrides_the_spec(tmp_path):
    source = tmp_path / "spec.json"
    source.write_text(json.dumps({"width": 32, "height": 32, "ops": [{"op": "shaded_parts", "parts": [BALL]}]}), encoding="utf-8")
    assert main(["render", str(source), "-o", str(tmp_path / "a.png"), "--outline", "warm"]) == 0
    assert main(["render", str(source), "-o", str(tmp_path / "b.png"), "--outline", "cool"]) == 0
    assert (tmp_path / "a.png").read_bytes() != (tmp_path / "b.png").read_bytes()
    assert main(["render", str(source), "-o", str(tmp_path / "c.png"), "--outline", "cool", "--lineless"]) == 1
