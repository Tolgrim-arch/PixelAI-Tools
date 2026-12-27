"""Grass and leaves: whole blades, seamless tiles, exact canvases and one-phrase requests."""
import json

import pytest

from pixelai.color import parse_color
from pixelai.greenery import FRAMES, KINDS, SEAMLESS, foliage_ramp
from pixelai.leafwork import blade_for, clumps, weave
from pixelai.runner import run_frames
from pixelai.sprite_cli import new_sprite

SPRITES = [kind for kind in KINDS if kind not in SEAMLESS]


def _render(size=32, height=None, **op):
    return run_frames({"width": size, "height": height or size, "style": "ext_outline", "outline": "neutral", "auto_pad": False,
                       "ops": [{"op": "greenery", **op}]})[0]


def _square(n):
    return {(x, y) for x in range(n) for y in range(n)}


@pytest.mark.parametrize("size", (16, 32, 64))
@pytest.mark.parametrize("kind", SPRITES)
def test_sprites_fill_their_canvas_without_clipping(kind, size):
    for seed in range(4):
        frame = _render(size, kind=kind, seed=seed)[0]
        assert (frame.width, frame.height) == (size, size) and not frame.warnings
        solid = [i for i, pixel in enumerate(frame.pixels) if pixel[3] == 255]
        columns, rows = [i % size for i in solid], [i // size for i in solid]
        assert max(columns) - min(columns) >= 0.66 * size and max(rows) - min(rows) >= 0.6 * size
        assert len({frame.pixels[i] for i in solid}) <= 12


@pytest.mark.parametrize("wrap", ((32, 32), (32, 0)))
def test_blades_cross_the_seam_of_a_tile_whole(wrap):
    tones = weave(_square(32), lambda x, y: 3.0, blade_for("grass", 32), wrap=wrap)
    assert set(tones) == _square(32)
    # The seam must look like any other column: compare how often a tone changes across it.
    change = [sum(tones[x, y] != tones[(x + 1) % 32, y] for y in range(32)) for x in range(32)]
    assert min(change[:-1]) - 4 <= change[-1] <= max(change[:-1]) + 4


def test_tone_borders_are_broken_by_blades_not_ruled():
    tones = weave(_square(48), lambda x, y: 4.6 - 4.7 * y / 48, blade_for("grass", 32), wrap=(48, 0))
    rows = [[tones[x, y] for x in range(48)] for y in range(48)]
    assert rows[0].count(3) > 40 and max(rows[-1]) <= 1
    assert sum(len(set(row)) >= 3 for row in rows) >= 10


@pytest.mark.parametrize("kind", KINDS)
def test_same_seed_same_plant_and_new_seed_new_plant(kind):
    assert _render(kind=kind, seed=3)[0].pixels == _render(kind=kind, seed=3)[0].pixels
    assert _render(kind=kind, seed=3)[0].pixels != _render(kind=kind, seed=4)[0].pixels


@pytest.mark.parametrize("kind", ("bush", "tuft", "tile", "edge"))
def test_wind_moves_blades_and_keeps_the_canvas(kind):
    frames = _render(kind=kind, sway=True)
    assert len(frames) == FRAMES and len({tuple(frame.pixels) for frame in frames}) >= 3
    still = _render(kind=kind)[0]
    moved = sum(a != b for a, b in zip(still.pixels, frames[1].pixels))
    assert moved < 0.45 * len(still.pixels)


def test_edge_hangs_loose_blades_over_nothing():
    frame = _render(kind="edge")[0]
    assert all(frame.get_pixel(x, 0)[3] for x in range(32)) and not any(frame.get_pixel(x, 31)[3] for x in range(32))


@pytest.mark.parametrize("light", ("warm", "cool", "neutral"))
@pytest.mark.parametrize("color", ("#66bb3c", "#e8843a", "#e983b0", "#3b6fd1", "#c8b04a", "#808080"))
def test_ramps_climb_from_shade_to_sun(color, light):
    ramp = foliage_ramp(parse_color(color, {}), light)
    values = [54 * r + 183 * g + 19 * b for r, g, b, _ in ramp]
    assert values == sorted(set(values)) and ramp[3] == parse_color(color, {})


def test_greens_shade_toward_blue_under_warm_light():
    deep = foliage_ramp(parse_color("#66bb3c", {}))[1]
    assert deep[2] > deep[0]


def test_big_leaves_only_glow_when_asked():
    blade = blade_for("leaves", 64)
    assert max(clumps(_square(48), lambda x, y: 4.5, blade).values()) == 3
    assert max(clumps(_square(48), lambda x, y: 4.5, blade, glow=True).values()) == 4


@pytest.mark.parametrize("texture", ("leaves", "grass"))
@pytest.mark.parametrize("form", ("round", "cylinder", "bevel"))
def test_leafy_parts_hold_still_when_they_move(texture, form):
    def part(dx):
        spec = {"width": 64, "height": 48, "ops": [{"op": "shaded_parts", "size": 48, "fit": False, "x": dx, "parts": [
            {"shape": "ellipse", "cx": 16, "cy": 16, "rx": 11, "ry": 9, "color": "#66bb3c", "form": form, "texture": texture}]}]}
        return run_frames(spec)[0][0]
    a, b = part(0), part(9)
    assert all(a.get_pixel(x, y) == b.get_pixel(x + 9, y) for x in range(48) for y in range(48))


def test_form_shade_leaves_no_flat_rim_around_a_crown():
    frame = run_frames({"width": 48, "height": 48, "ops": [
        {"op": "rect", "x": 20, "y": 28, "w": 8, "h": 16, "color": "#80583c", "filled": True},
        {"op": "ellipse", "cx": 24, "cy": 18, "rx": 18, "ry": 14, "color": "#67b147", "filled": True}],
        "post": [{"op": "form_shade", "colors": {"#67b147": {"texture": "leaves"}}}]})[0][0]
    # The trunk still touches the crown: no transparent gap in its columns.
    for x in range(21, 27):
        column = [frame.get_pixel(x, y)[3] for y in range(48)]
        assert 0 not in column[column.index(255):44]


@pytest.mark.parametrize("words,kind,extra", [
    ("hierba", "tile", {}), ("tile de hierba", "tile", {}), ("grass tile", "tile", {}), ("hojas", "tile", {"leaf": "leaves"}),
    ("isla de hierba", "island", {}), ("grass edge", "edge", {}), ("mata de hierba", "tuft", {}),
    ("seto rojo", "bush", {"color": "#d13b3b"}), ("hedge", "bush", {}),
])
@pytest.mark.parametrize("size", (16, 32))
def test_one_phrase_gives_the_plant(words, kind, extra, size, tmp_path):
    if kind == "tile" and not extra and size > 32:
        with pytest.raises(ValueError, match="choose 16 or 32"):
            new_sprite(words, tmp_path / "plant", size)
        return
    result = new_sprite(words, tmp_path / "plant", size)
    op = json.loads((tmp_path / "plant/spec.json").read_text(encoding="utf-8"))["ops"][0]
    assert result["route"] == "greenery" and op["kind"] == kind and extra.items() <= op.items()
    assert (result["check"]["width"], result["check"]["height"]) == (size, size)
    assert not result["check"]["warnings"] and "warnings" not in result
    assert ("tiled" in result["check"]) == (kind in SEAMLESS)


def test_a_small_tree_is_an_icon_and_a_large_one_belongs_to_the_map(tmp_path):
    def made(size, folder):
        result = new_sprite("árbol naranja gigante", tmp_path / folder, size)
        return result, json.loads((tmp_path / folder / "spec.json").read_text(encoding="utf-8"))["ops"][0]
    result, op = made(16, "icon")
    assert op["op"] == "shaded_parts" and op["colors"]["leaf"] == "#e8843a" and "gigante" in result["warnings"][0]
    for size, folder in ((None, "map"), (32, "same")):
        result, op = made(size, folder)
        assert (op["op"], op["kind"], op["color"]) == ("scenery", "tree", "#e8843a") and "gigante" in result["warnings"][0]


@pytest.mark.parametrize("op,message", [
    ({"kind": "cactus"}, "kind must be one of tile"), ({"kind": "bush", "leaf": "fern"}, "leaf must be one of grass, leaves"),
    ({"kind": "tile", "calm": 3}, "calm must be a number between 0 and 1"), ({"kind": "bush", "ramp": ["#000000"]}, "at least four"),
    ({"kind": "bush", "light": "pink"}, "light must be one of"),
])
def test_errors_name_the_fix(op, message):
    with pytest.raises(ValueError, match=message):
        _render(**op)


@pytest.mark.parametrize("size", (32, 64, 96))
def test_blossom_trees_stay_inside_the_canvas(size):
    frame = run_frames({"width": size, "height": size, "ops": [{"op": "nature_rig", "kind": "tree", "variant": "sakura"}]})[0][0]
    assert not frame.touches_border()


def test_a_ground_shadow_darkens_painted_ground_instead_of_punching_a_hole():
    ground = {"op": "rect", "x": 0, "y": 0, "w": 48, "h": 48, "color": "#66bb3c", "filled": True}
    for plant in ({"op": "greenery", "kind": "bush"}, {"op": "nature_rig", "kind": "rock", "variant": "boulder"}):
        frame = run_frames({"width": 48, "height": 48, "ops": [ground, plant]})[0][0]
        assert all(pixel[3] == 255 for pixel in frame.pixels)
        shaded = [p for p in frame.pixels if p != (102, 187, 60, 255) and p[1] > max(p[0], p[2]) and p[1] < 187]
        assert shaded
