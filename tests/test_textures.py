"""Textures: every block has its own relief, wraps the form, takes its light and holds still between frames."""
from functools import lru_cache
import json
from pathlib import Path

import pytest

from pixelai.color import parse_color
from pixelai.form_shading import shade_mask
from pixelai.runner import run_frames
from pixelai.textures import ALIASES, MIN_SIZE, LEAFY, TEXTURES, apply_texture, check_texture, roughen, textured_tone
from pixelai.tone_ramp import TEXTURE_TONES, texture_ramp

SAMPLES = sorted((Path(__file__).parent.parent / "samples" / "textures").glob("*.json"))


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
def test_blocks_have_joints_faces_and_lit_edges(kind, size):
    light, relief = apply_texture(_round(size), size, kind)
    assert set(light) == set(relief) == _box(size)
    steps = [step for step, _ in relief.values()]
    joints = sum(step <= -2 for step in steps) / len(steps)
    assert 0.03 < joints < 0.5  # developed, yet the material's own color still leads
    assert any(step > 0 for step in steps)


@pytest.mark.parametrize("form", ("round", "cylinder", "bevel"))
@pytest.mark.parametrize("kind", sorted(TEXTURES))
def test_a_moved_part_keeps_its_texture(kind, form):
    still = apply_texture(dict.fromkeys(_box(32), 2), 32, kind, form=form)
    moved = apply_texture(dict.fromkeys(_box(32, 5, -3), 2), 32, kind, form=form)
    assert moved == tuple({(x + 5, y - 3): value for (x, y), value in layer.items()} for layer in still)


def test_blocks_shrink_toward_the_rim_of_a_round_form():
    box = [(x, y) for x in range(64) for y in range(64)]
    disk = {(x, y): 2 for x, y in box if (x - 31.5) ** 2 + (y - 31.5) ** 2 < 30 ** 2}
    _, relief = apply_texture(disk, 64, "stone")

    def joints(near, far):
        ring = [relief[x, y][0] <= -2 for x, y in relief if near <= ((x - 31.5) ** 2 + (y - 31.5) ** 2) ** 0.5 < far]
        return sum(ring) / len(ring)
    assert joints(24, 29) > 1.15 * joints(0, 14)


def test_texture_stays_readable_in_light_and_in_shadow():
    for level in range(6):
        assert textured_tone(level, -2) < textured_tone(level, 0) <= textured_tone(level, 1)
    for color in ("#8d8b93", "#b5523c", "#5a9c48", "#80583c"):
        for light in ("warm", "cool", "neutral"):
            for variant in (0, 1):
                ramp = texture_ramp(parse_color(color, {}), light, variant)
                values = [54 * r + 183 * g + 19 * b for r, g, b, _ in ramp]
                assert len(ramp) == TEXTURE_TONES and values == sorted(set(values))


def test_a_contact_shadow_dims_blocks_without_erasing_them():
    wall = {"shape": "rect", "x": 2, "y": 2, "w": 28, "h": 28, "color": "#8d8b93", "form": "bevel", "texture": "stone"}
    shade = {"shape": "rect", "x": 8, "y": 8, "w": 14, "h": 14, "tone": -1}
    lit, dim = (run_frames({"width": 48, "height": 48, "ops": [{"op": "shaded_parts", "parts": parts}]})[0][0]
                for parts in ([wall], [wall, shade]))
    inside = [(x, y) for x in range(14, 30) for y in range(14, 30)]
    assert len({dim.get_pixel(*key) for key in inside}) >= 5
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
