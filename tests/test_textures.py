"""Textures: they reuse the form's tones, stay clean at small sizes and hold still between frames."""
from functools import lru_cache
import json
from pathlib import Path

import pytest

from pixelai.form_shading import shade_mask
from pixelai.runner import run_frames
from pixelai.textures import ALIASES, MIN_SIZE, TEXTURES, apply_texture, check_texture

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
def test_texture_marks_the_form_without_dirt_or_new_colors(kind, size):
    mask = _box(size)
    plain = _round(size)
    levels = apply_texture(plain, size, kind)
    assert set(levels) == mask and set(levels.values()) <= set(range(5))
    changed = {key for key in mask if levels[key] != plain[key]}
    assert 0.01 * len(mask) < len(changed) < 0.7 * len(mask)
    # No lone marks: each changed pixel shares its tone with a neighbor.
    assert all(any(levels.get((x + dx, y + dy)) == levels[x, y] for dx, dy in AROUND) for x, y in changed)


@pytest.mark.parametrize("kind", sorted(TEXTURES))
def test_a_moved_part_keeps_its_texture(kind):
    still = apply_texture(dict.fromkeys(_box(32), 2), 32, kind)
    moved = apply_texture(dict.fromkeys(_box(32, 5, -3), 2), 32, kind)
    assert moved == {(x + 5, y - 3): tone for (x, y), tone in still.items()}


def test_small_sprites_stay_plain():
    assert _part("brick", MIN_SIZE - 8).pixels == _part(None, MIN_SIZE - 8).pixels
    assert _part("brick").pixels != _part().pixels


def test_a_plate_keeps_its_border():
    mask = _box(32)
    plain = shade_mask(mask, 32, "bevel")
    levels = apply_texture(plain, 32, "brick", plate=True)
    border = [(x, y) for x, y in mask if not {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)} <= mask]
    assert all(levels[key] == plain[key] for key in border)


def test_options_change_the_layout_and_words_have_synonyms():
    looks = [_part({"kind": "stone", **extra}, 64).pixels for extra in ({}, {"seed": 4}, {"scale": 2}, {"angle": 90})]
    assert len({tuple(look) for look in looks}) == 4
    assert all(check_texture(word)["kind"] in TEXTURES for word in ALIASES)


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
