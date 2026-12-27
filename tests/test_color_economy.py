"""Few colors, shared: one sprite, all its frames, and a whole pack."""

import json

import pytest
from PIL import Image

from pixelai.cli import main
from pixelai.color_economy import SPRITE_COLORS, share_colors, share_pack
from pixelai.criterion import check_plan
from pixelai.item_library import item_spec, recipes
from pixelai.runner import run_frames

RED, ROSE, BLUE, CLEAR = (200, 30, 30, 255), (208, 44, 40, 255), (30, 60, 200, 255), (0, 0, 0, 0)


def opaque(frames):
    return {pixel for frame in frames for pixel in frame.pixels if pixel[3] == 255}


@pytest.mark.parametrize("size", (16, 32))
def test_every_recipe_stays_within_the_limit(size):
    for name in recipes():
        assert len(opaque(run_frames(item_spec(name, [], size, outline="ink")[0])[0])) <= SPRITE_COLORS, name


def test_look_alikes_join_and_no_new_color_appears():
    pixels = [RED] * 9 + [ROSE] * 2 + [BLUE] * 1 + [CLEAR] * 4
    same = share_colors([(pixels, 4)], 2)
    assert same == {RED: RED, ROSE: RED, BLUE: BLUE}, "a rare color far from the rest is an accent and stays"
    assert share_colors([(pixels, 4)], 3)[ROSE] == ROSE


def test_copies_join_even_under_the_limit():
    blue, copy, green = (77, 117, 165, 255), (78, 117, 164, 255), (86, 154, 71, 255)
    pixels = [blue] * 60 + [copy] * 20 + [green] * 20
    assert share_colors([(pixels, 10)], 64) == {blue: blue, copy: blue, green: green}


def test_frames_share_one_palette_and_the_shape_does_not_move():
    spec = {"width": 8, "height": 8, "style": "lineless", "frames": [
        {"ops": [{"op": "rect", "x": 0, "y": 0, "w": 4, "h": 4, "color": "#c81e1e"}]},
        {"ops": [{"op": "rect", "x": 0, "y": 0, "w": 4, "h": 5, "color": "#d02c28"}, {"op": "rect", "x": 5, "y": 5, "w": 2, "h": 2, "color": "#1e3cc8"}]}]}
    free, held = run_frames(spec)[0], run_frames({**spec, "color_limit": 2})[0]
    assert len(opaque(free)) == 3 and len(opaque(held)) == 2
    assert held[0].get_pixel(1, 1) == held[1].get_pixel(1, 1)
    assert [[p[3] for p in f.pixels] for f in free] == [[p[3] for p in f.pixels] for f in held]


@pytest.mark.parametrize("limit", (1, 0, "16", True))
def test_a_bad_limit_is_explained(limit):
    with pytest.raises(ValueError, match="color_limit must be"):
        run_frames({**item_spec("coin", [], 16)[0], "color_limit": limit})


def test_a_pack_gets_one_palette_and_the_originals_stay(tmp_path, capsys):
    for name, colors in (("a", (RED, BLUE)), ("b", (ROSE, (30, 60, 200, 90)))):
        (tmp_path / name).mkdir()
        image = Image.new("RGBA", (4, 4), colors[0])
        image.putpixel((0, 0), colors[1])
        image.save(tmp_path / name / "sprite.png")
    files = [str(tmp_path / name / "sprite.png") for name in "ab"]
    assert main(["palette", "share", *files, "-o", str(tmp_path / "out"), "--colors", "2"]) == 0
    found = json.loads(capsys.readouterr().out)
    assert (found["sprites"], found["colors_before"], found["colors"]) == (2, 3, 2) and found["warnings"]
    one, other = (Image.open(tmp_path / "out" / f"{name}.png") for name in "ab")
    assert one.getpixel((2, 2)) == other.getpixel((2, 2)) and other.getpixel((0, 0)) == (30, 60, 200, 90)
    assert Image.open(files[1]).getpixel((2, 2)) == ROSE
    assert len((tmp_path / "out" / "palette.hex").read_text().split()) == 2
    assert (tmp_path / "out" / "palette.gpl").read_text().startswith("GIMP Palette")
    with pytest.raises(ValueError, match="never overwritten"):
        share_pack(files, tmp_path / "a")


def test_a_plan_in_one_hue_gets_a_hint_not_a_stop():
    def hints(*colors):
        plan = {"materials": [{"name": f"m{k}", "color": color, "share": 0.5} for k, color in enumerate(colors)]}
        return [one for one in check_plan(plan)["doubts"] if "one hue" in one["problem"]]

    assert hints("#6e422c", "#c58a4e") and not hints("#6e422c", "#3fb0a8") and not check_plan({})["doubts"]
