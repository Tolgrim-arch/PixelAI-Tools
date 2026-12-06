"""Tiled stamps preserve native pixels across selected canvas boundaries."""

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image


def _cli(*args):
    return subprocess.run([sys.executable, "-m", "pixelai", *map(str, args)],
                          text=True, capture_output=True)


def _recipe(tmp_path, wrap="xy", angle=0, width=4):
    recipe = tmp_path / "motif.json"
    spec = {"width": width, "height": 4, "style": "lineless",
            "defs": {"corner": {"width": 2, "height": 2, "ops": [
                {"op": "grid", "rows": ["ab", ".a"],
                 "colors": {"a": "#ff0000", "b": "#00ff00"}}]}},
            "ops": [{"op": "stamp", "def": "corner", "x": -1, "y": 3, "wrap": wrap,
                     "angle": angle, "remap": {"#00ff00": "#0000ff"}}]}
    recipe.write_text(json.dumps(spec), encoding="utf-8")
    return recipe


def test_wrap_stamp_is_exact_and_keeps_transparency_and_color_mapping(tmp_path):
    recipe = _recipe(tmp_path)
    out = tmp_path / "tile.png"
    result = _cli("render", recipe, "-o", out, "--fresh", "--json")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["warnings"] == []
    with Image.open(out) as png:
        data = png.convert("RGBA")
        assert data.getpixel((3, 3)) == (255, 0, 0, 255)
        assert data.getpixel((0, 3)) == (0, 0, 255, 255)
        assert data.getpixel((0, 0)) == (255, 0, 0, 255)
        assert data.getpixel((3, 0))[3] == 0

    one_axis = tmp_path / "only-x.png"
    result = _cli("render", _recipe(tmp_path, wrap="x"), "-o", one_axis, "--fresh", "--json")
    assert result.returncode == 0, result.stderr
    assert "out of canvas bounds" in " ".join(json.loads(result.stdout)["warnings"])
    with Image.open(one_axis) as png:
        assert png.convert("RGBA").getpixel((0, 0))[3] == 0


def test_wrap_stamp_rejects_ambiguous_stamps(tmp_path):
    for settings, expected in [
        ({"wrap": "yx"}, "stamp.wrap"),
        ({"angle": 90}, "unrotated"),
        ({"width": 1}, "cannot exceed"),
    ]:
        result = _cli("validate", _recipe(tmp_path, **settings), "--fresh")
        assert result.returncode == 1
        assert expected in result.stderr


def test_repeatable_grass_recipe_validates_at_native_size(tmp_path):
    root = Path(__file__).resolve().parents[1]
    recipe = root / "samples/tiles-wrap/grass.json"
    output = tmp_path / "grass.png"
    result = _cli("render", recipe, "-o", output, "--fresh", "--json")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["warnings"] == []
    with Image.open(output) as png:
        assert png.size == (24, 24)
