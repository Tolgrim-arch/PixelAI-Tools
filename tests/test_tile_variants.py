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
