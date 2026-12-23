"""The shading engine on arbitrary silhouettes and on drawings made with other ops."""
import json
from collections import Counter
from pathlib import Path

import pytest

from pixelai.form_shading import FINISHES, shade_mask
from pixelai.runner import run_frames

SAMPLES = sorted((Path(__file__).parent.parent / "samples" / "shading").glob("*.json"))
SHAPES = {
    "disc": {(x, y) for x in range(32) for y in range(32) if (x - 16) ** 2 + (y - 16) ** 2 <= 144},
    "wide": {(x, y) for x in range(32) for y in range(32) if ((x - 16) / 15) ** 2 + ((y - 16) / 6) ** 2 <= 1},
    "triangle": {(x, y) for y in range(4, 28) for x in range(16 - y // 2, 17 + y // 2)},
    "lobes": {(x, y) for x in range(32) for y in range(32)
              if min((x - 9) ** 2 + (y - 12) ** 2, (x - 22) ** 2 + (y - 12) ** 2, (x - 16) ** 2 + (y - 21) ** 2) <= 64},
}


@pytest.mark.parametrize("finish", sorted(FINISHES))
@pytest.mark.parametrize("name", sorted(SHAPES))
def test_local_color_dominates_any_silhouette(name, finish):
    mask = SHAPES[name]
    tones = shade_mask(mask, 32, "round", finish)
    count = Counter(tones.values())
    assert set(tones) == mask
    assert count.most_common(1)[0][0] == 2 and count[0] + count[1] < 0.4 * len(mask)
    lit = [key for key, tone in tones.items() if tone > 2]
    dark = [key for key, tone in tones.items() if tone < 2]
    assert sum(y for _, y in lit) / len(lit) < sum(y for _, y in dark) / len(dark)


def test_shadow_edge_follows_the_silhouette():
    """A shadow that follows a disc leaves a curved edge; a straight band would not."""
    tones = shade_mask(SHAPES["disc"], 32, "round", "matte")
    depth = {}
    for (x, y), tone in tones.items():
        if tone < 2:
            depth.setdefault(x - y, []).append(x + y)
    middle, side = min(depth[0]), min(min(depth.get(k, [99])) for k in (12, 13, -12, -13))
    assert middle > side


def test_authored_pixels_survive_when_the_subject_already_fills_the_canvas():
    eyes = [{"shape": "rect", "x": x, "y": 14, "w": 2, "h": 3, "color": "#101018", "form": "flat", "cast": False} for x in (11, 19)]
    body = {"shape": "ellipse", "cx": 16, "cy": 16, "rx": 13, "ry": 13, "color": "#5fae4b"}
    frame = run_frames({"width": 32, "height": 32, "ops": [{"op": "shaded_parts", "parts": [body, *eyes]}]})[0][0]
    dark = {(i % 32, i // 32) for i, p in enumerate(frame.pixels) if p == (16, 16, 24, 255)}
    assert dark == {(x, y) for x in (11, 12, 19, 20) for y in (14, 15, 16)}


def test_tiny_parts_keep_one_pixel():
    parts = [{"shape": "rect", "x": 0, "y": 0, "w": 60, "h": 60, "color": "#808080", "form": "flat"},
             {"shape": "rect", "x": 21, "y": 21, "w": 1, "h": 1, "color": "#ffffff", "form": "flat"}]
    frame = run_frames({"width": 32, "height": 32, "ops": [{"op": "shaded_parts", "parts": parts}]})[0][0]
    assert frame.pixels.count((255, 255, 255, 255)) == 1 and not frame.warnings


def _flat(post, **fields):
    spec = {"width": 32, "height": 32, "ops": [
        {"op": "circle", "cx": 16, "cy": 16, "r": 12, "color": "#6aa84a", "fill": True},
        {"op": "rect", "x": 12, "y": 12, "w": 2, "h": 2, "color": "#20242c", "fill": True}], "post": post, **fields}
    return run_frames(spec)[0][0]


def test_form_shade_lights_a_flat_drawing_and_keeps_small_details():
    plain, shaded = _flat([]), _flat([{"op": "form_shade"}])
    assert [p[3] for p in plain.pixels] == [p[3] for p in shaded.pixels]
    assert len(set(shaded.pixels)) >= 5 and shaded.get_pixel(12, 12) == plain.get_pixel(12, 12)


def test_form_shade_rules_per_color():
    kept = _flat([{"op": "form_shade", "colors": {"#6aa84a": {"form": "flat"}}}])
    assert kept.pixels == _flat([]).pixels
    with pytest.raises(ValueError, match="finish must be one of"):
        _flat([{"op": "form_shade", "finish": "shiny"}])


@pytest.mark.parametrize("path", SAMPLES, ids=lambda path: path.stem)
def test_sample_subjects_render(path):
    frame = run_frames(json.loads(path.read_text(encoding="utf-8")))[0][0]
    assert not frame.warnings and len({p for p in frame.pixels if p[3]}) >= 8
