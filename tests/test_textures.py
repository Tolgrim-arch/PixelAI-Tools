"""Textures: every block has its own relief, wraps the form, takes its light and holds still between frames."""
from functools import lru_cache
import json
from pathlib import Path

import pytest

from pixelai.color import parse_color
from pixelai.form_shading import shade_mask
from pixelai.item_library import item_spec
from pixelai.runner import run_frames
from pixelai.textures import ALIASES, LEAFY, MIN_SIZE, TEXTURES, _wrap, apply_texture, check_texture, roughen, textured_tone
from pixelai.tone_ramp import TEXTURE_TONES, shared_colors, texture_ramp

SAMPLES = sorted((Path(__file__).parent.parent / "samples" / "textures").glob("*.json"))
AROUND = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]


def _box(size, dx=0, dy=0):
    edge = size // 8
    return {(x + dx, y + dy) for x in range(edge, size - edge) for y in range(edge, size - edge)}


@lru_cache(maxsize=None)
def _round(size):
    return shade_mask(_box(size), size, "round", "matte")


def _part(texture=None, size=32, **fields):
    part = {"shape": "ellipse", "cx": 16, "cy": 16, "rx": 13, "ry": 13, "color": "#8d8b93", "finish": "matte", **fields}
    if texture:
        part["texture"] = texture
    return run_frames({"width": size, "height": size, "ops": [{"op": "shaded_parts", "parts": [part]}]})[0][0]


@pytest.mark.parametrize("kind", sorted(TEXTURES))
@pytest.mark.parametrize("size", (24, 32, 48, 64, 96))
def test_a_surface_is_developed_but_keeps_quiet_areas(kind, size):
    light, relief = apply_texture(_round(size), size, kind)
    assert set(light) == set(relief) == _box(size)
    marked = sum(step != 0 for step in relief.values()) / len(relief)
    assert 0.02 < marked < 0.7
    tones = {key: textured_tone(light[key], step) for key, step in relief.items()}
    assert all(any(tones.get((x + dx, y + dy)) == tone for dx, dy in AROUND) for (x, y), tone in tones.items())


def test_light_ends_at_the_joints_of_the_blocks():
    light, _ = apply_texture(_round(64), 64, "stone")
    plain = _round(64)
    assert light != plain and set(light.values()) <= set(plain.values())


@pytest.mark.parametrize("form", ("round", "cylinder", "bevel"))
@pytest.mark.parametrize("kind", sorted(TEXTURES))
def test_a_moved_part_keeps_its_texture(kind, form):
    still = apply_texture(dict.fromkeys(_box(32), 2), 32, kind, form=form)
    moved = apply_texture(dict.fromkeys(_box(32, 5, -3), 2), 32, kind, form=form)
    assert moved == tuple({(x + 5, y - 3): value for (x, y), value in layer.items()} for layer in still)


def test_blocks_shrink_toward_the_rim_of_a_round_form():
    disk = {(x, y) for x in range(64) for y in range(64) if (x - 31.5) ** 2 + (y - 31.5) ** 2 < 30 ** 2}
    place = _wrap(disk, "round", None, 0)
    middle = place[33, 32][0] - place[32, 32][0]
    rim = place[60, 32][0] - place[59, 32][0]
    assert rim > 1.5 * middle


def test_texture_tones_are_few_and_far_apart():
    for level in range(6):
        assert textured_tone(level, -1) < textured_tone(level, 0)
    for color in ("#8d8b93", "#b5523c", "#5a9c48", "#80583c"):
        for light in ("warm", "cool", "neutral"):
            ramp = texture_ramp(parse_color(color, {}), light)
            values = [54 * r + 183 * g + 19 * b for r, g, b, _ in ramp]
            assert len(ramp) == TEXTURE_TONES and values == sorted(set(values))


def test_look_alike_colors_are_shared():
    used = {(100, 60, 40, 255): 50, (102, 61, 41, 255): 3, (40, 60, 100, 255): 9}
    assert shared_colors(used) == {(102, 61, 41, 255): (100, 60, 40, 255)}


@pytest.mark.parametrize("size", (32, 64))
@pytest.mark.parametrize("name", ("house", "tower", "well", "dragon", "barrel", "basket", "bear", "log"))
def test_recipes_are_clean_at_the_sizes_games_use(name, size):
    spec = item_spec(name, [], size)[0]
    colors = {pixel for pixel in run_frames(spec)[0][0].pixels if pixel[3]}
    frame = run_frames({**spec, "style": "lineless"})[0][0]  # border inks follow the local color, pixel by pixel
    solid = {(i % size, i // size): pixel for i, pixel in enumerate(frame.pixels) if pixel[3]}
    lone = [key for key, pixel in solid.items()
            if not any(solid.get((key[0] + dx, key[1] + dy)) == pixel for dx, dy in AROUND)]
    assert (frame.width, frame.height) == (size, size) and not frame.warnings
    assert len(colors) <= 40 and len(lone) <= 0.04 * len(solid)


@pytest.mark.parametrize("cy", (15, 15.25, 15.5, 15.75))
def test_ellipses_have_no_nubs(cy):
    frame = run_frames({"width": 32, "height": 32, "ops": [{"op": "shaded_parts", "parts": [
        {"shape": "ellipse", "cx": 16, "cy": cy, "rx": 9, "ry": 3, "color": "#8d8b93", "form": "flat"}]}]})[0][0]
    rows = [sum(frame.get_pixel(x, y)[3] > 0 for x in range(32)) for y in range(32)]
    rows = [row for row in rows if row]
    assert min(rows[0], rows[-1]) >= 6


def test_a_contact_shadow_dims_blocks_without_erasing_them():
    wall = {"shape": "rect", "x": 2, "y": 2, "w": 28, "h": 28, "color": "#8d8b93", "form": "bevel", "texture": "stone"}
    shade = {"shape": "rect", "x": 8, "y": 8, "w": 14, "h": 14, "tone": -1}
    lit, dim = (run_frames({"width": 48, "height": 48, "ops": [{"op": "shaded_parts", "parts": parts}]})[0][0]
                for parts in ([wall], [wall, shade]))
    inside = [(x, y) for x in range(14, 30) for y in range(14, 30)]
    assert len({dim.get_pixel(*key) for key in inside}) >= 3
    assert sum(sum(dim.get_pixel(*key)[:3]) for key in inside) < sum(sum(lit.get_pixel(*key)[:3]) for key in inside)


@pytest.mark.parametrize("kind", ("fur", "shingles"))
def test_soft_materials_break_the_silhouette_and_stay_in_one_piece(kind):
    mask = _box(48)
    rough = roughen(mask, 48, kind)
    assert rough < mask and len(rough) > 0.9 * len(mask)
    seen, stack = set(), [min(rough)]
    while stack:
        x, y = stack.pop()
        if (x, y) in rough and (x, y) not in seen:
            seen.add((x, y))
            stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    assert seen == rough
    assert roughen(mask, 48, "stone") == mask


def test_small_sprites_stay_plain():
    assert _part("brick", MIN_SIZE - 8).pixels == _part(None, MIN_SIZE - 8).pixels
    assert _part("brick").pixels != _part().pixels


def test_options_change_the_layout_and_words_have_synonyms():
    looks = [_part({"kind": "stone", **extra}, 64).pixels for extra in ({}, {"seed": 4}, {"scale": 2}, {"angle": 90})]
    assert len({tuple(look) for look in looks}) == 4
    assert all(check_texture(word)["kind"] in (*TEXTURES, *LEAFY) for word in ALIASES)


@pytest.mark.parametrize("texture,message", [
    ("marble", "parts\\[0\\].*texture must be one of brick"),
    (["brick"], "texture must be one of"),
    ({"kind": "brick", "size": 2}, "unknown field size"),
    ({"kind": "brick", "scale": 9}, "between 0.5 and 4"),
    ({"kind": "brick", "seed": "a"}, "seed must be a number"),
])
def test_texture_errors_name_the_fix(texture, message):
    with pytest.raises(ValueError, match=message):
        _part(texture)


def test_form_shade_textures_one_color():
    spec = {"width": 32, "height": 32, "ops": [
        {"op": "rect", "x": 2, "y": 2, "w": 28, "h": 14, "color": "#b0503f", "fill": True},
        {"op": "rect", "x": 2, "y": 16, "w": 28, "h": 14, "color": "#c9a27a", "fill": True}]}
    plain = run_frames({**spec, "post": [{"op": "form_shade"}]})[0][0]
    walls = run_frames({**spec, "post": [{"op": "form_shade", "colors": {"#c9a27a": {"texture": "brick"}}}]})[0][0]
    assert plain.pixels[:32 * 16] == walls.pixels[:32 * 16] and plain.pixels[32 * 16:] != walls.pixels[32 * 16:]


@pytest.mark.parametrize("path", SAMPLES, ids=lambda path: path.stem)
def test_sample_subjects_render(path):
    frame = run_frames(json.loads(path.read_text(encoding="utf-8")))[0][0]
    assert not frame.warnings and {pixel[3] for pixel in frame.pixels} == {0, 255}


def test_detail_names_the_smallest_size_that_shows_a_part():
    dot = {"shape": "rect", "x": 15, "y": 15, "w": 2, "h": 2, "color": "#ffffff", "form": "flat", "detail": 48}
    body = {"shape": "rect", "x": 4, "y": 4, "w": 24, "h": 24, "color": "#5a3040", "form": "flat"}

    def shows(size):
        frame = run_frames({"width": size, "height": size, "ops": [{"op": "shaded_parts", "parts": [body, dot]}]})[0][0]
        return (255, 255, 255, 255) in frame.pixels
    assert shows(48) and shows(64) and not shows(32)
    dot["detail"] = "big"
    with pytest.raises(ValueError, match="detail must be true or"):
        shows(32)
