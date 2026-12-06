"""Tilemap variants preserve the border contract in actual exported PNGs."""

import json
from pathlib import Path
import subprocess
import sys

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples/tiles-variants/grass-variants.json"


def _cli(*args):
    return subprocess.run([sys.executable, "-m", "pixelai", *map(str, args)],
                          cwd=ROOT, capture_output=True, text=True, timeout=20)


def _render(tmp_path, stem, spec=None):
    source = SAMPLE
    if spec is not None:
        source = tmp_path / f"{stem}.json"
        source.write_text(json.dumps(spec), encoding="utf-8")
    output = tmp_path / f"{stem}.png"
    result = _cli("render", source, "--fresh", "-o", output)
    assert result.returncode == 0, result.stderr
    with Image.open(output) as image:
        return image.convert("RGBA")


def test_variant_map_uses_all_four_defs_with_unchanged_rims(tmp_path):
    artwork = _render(tmp_path, "published")
    base = artwork.crop((0, 0, 24, 24))
    seen = set()
    for row in range(4):
        for col in range(6):
            x, y = 152 + col * 24, row * 24
            tile = artwork.crop((x, y, x + 24, y + 24))
            seen.add(tile.tobytes())
            for py in range(24):
                for px in range(24):
                    if min(px, py, 23-px, 23-py) < 2:
                        assert tile.getpixel((px, py)) == base.getpixel((px, py))
    assert len(seen) == 4 and base.tobytes() in seen


def test_variant_choice_repeats_by_seed_and_is_stable_when_a_cell_is_removed(tmp_path):
    spec = json.loads(SAMPLE.read_text(encoding="utf-8"))
    baseline = _render(tmp_path, "baseline", spec)
    assert _render(tmp_path, "again", spec).tobytes() == baseline.tobytes()
    mixed = spec["ops"][1]
    mixed["rows"][0] = ".GGGGG"
    one_removed = _render(tmp_path, "hole", spec)
    assert one_removed.crop((176, 0, 296, 96)).tobytes() == baseline.crop((176, 0, 296, 96)).tobytes()
    assert one_removed.crop((152, 24, 176, 96)).tobytes() == baseline.crop((152, 24, 176, 96)).tobytes()
    mixed["rows"][0] = "GGGGGG"
    mixed["variant_seed"] += 1
    assert _render(tmp_path, "seed", spec).tobytes() != baseline.tobytes()


@pytest.mark.parametrize("change, reason", [
    ("rim", "protected 2px rim"),
    ("size", "exactly 24x24"),
    ("iso", "requires ortho mode"),
    ("seed", "signed 64-bit integer"),
    ("duplicate", "base is already included"),
])
def test_invalid_variants_fail_design_validation_before_export(tmp_path, change, reason):
    spec = json.loads(SAMPLE.read_text(encoding="utf-8"))
    mixed = spec["ops"][1]
    if change == "rim":
        spec["defs"]["05_quiet"]["ops"].append({"op":"pixel","x":1,"y":8,"color":"bud"})
    elif change == "size":
        spec["defs"]["05_quiet"]["width"] = 25
    elif change == "iso":
        mixed["mode"] = "iso"
    elif change == "seed":
        mixed["variant_seed"] = True
    elif change == "duplicate":
        mixed["variants"]["G"].append("04_regular")
    source = tmp_path / "invalid.json"
    source.write_text(json.dumps(spec), encoding="utf-8")
    result = _cli("validate", source, "--fresh")
    assert result.returncode != 0
    assert reason in result.stderr + result.stdout
    if change == "rim":
        assert "(1,8)" in result.stderr + result.stdout


def test_weighted_example_keeps_old_uniform_layout_and_limits_bud_density(tmp_path):
    output = tmp_path / "weighted.png"
    result = _cli("render", SAMPLE.with_name("grass-weights.json"), "-o", output)
    assert result.returncode == 0, result.stderr
    reference = _render(tmp_path, "published")
    with Image.open(output) as rendered:
        art = rendered.convert("RGBA")
    assert art.size == (296, 96)
    assert art.crop((0, 0, 144, 96)).tobytes() == reference.crop((152, 0, 296, 96)).tobytes()
    bud = (165, 170, 115, 255)
    def bud_tiles(x0):
        return sum(
            art.getpixel((x+12, y+7)) == bud
            for x in range(x0, x0+144, 24) for y in range(0, 96, 24)
        )
    assert (bud_tiles(0), bud_tiles(152)) == (5, 1)
    for row in range(4):
        for col in range(6):
            x, y = 152 + col*24, row*24
            for py in range(24):
                for px in range(24):
                    if min(px, py, 23-px, 23-py) < 2:
                        assert art.getpixel((x+px, y+py)) == reference.getpixel((px, py))


def test_equal_and_rescaled_weights_do_not_shuffle_cells(tmp_path):
    spec = json.loads(SAMPLE.read_text(encoding="utf-8"))
    default = _render(tmp_path, "default_weights", spec)
    op = spec["ops"][1]
    names = ("04_regular", *op["variants"]["G"])
    op["variant_weights"] = {"G": dict.fromkeys(names, 8)}
    assert _render(tmp_path, "equal_weights", spec).tobytes() == default.tobytes()
    ratios = dict(zip(names, (4, 8, 3, 1), strict=True))
    op["variant_weights"]["G"] = ratios
    weighted = _render(tmp_path, "explicit_weights", spec)
    op["variant_weights"]["G"] = {name: weight * 7 for name, weight in ratios.items()}
    assert _render(tmp_path, "scaled_weights", spec).tobytes() == weighted.tobytes()


@pytest.mark.parametrize("weights, reason", [
    ({"X": {"04_regular": 2}}, "no variant group"),
    ({"G": {"unknown": 2}}, "not in that variant group"),
    ({"G": {"07_buds": 0}}, "integer from 1 to 1000"),
    ({"G": {"05_quiet": True}}, "integer from 1 to 1000"),
    ({"G": [1, 2]}, "object keyed by participating def"),
])
def test_tilemap_rejects_invalid_weights_during_validation(tmp_path, weights, reason):
    spec = json.loads(SAMPLE.read_text(encoding="utf-8"))
    spec["ops"][1]["variant_weights"] = weights
    source = tmp_path / "bad-weights.json"
    source.write_text(json.dumps(spec), encoding="utf-8")
    result = _cli("validate", source, "--fresh")
    assert result.returncode != 0
    assert reason in result.stderr + result.stdout
