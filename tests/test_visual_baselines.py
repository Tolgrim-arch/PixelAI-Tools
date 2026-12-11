"""Require published pixel art to survive changes to the real CLI."""

import json
from dataclasses import replace
from pathlib import Path
import subprocess
import sys

from PIL import Image

from pixelai.visual_check import compare_visual, decode_visual

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"
BASELINES = Path(__file__).parent / "fixtures" / "visual-baselines"


def _cli(*args):
    result = subprocess.run([sys.executable, "-m", "pixelai", *map(str, args)],
                            cwd=ROOT, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, f"pixelai {args}:\n{result.stdout}\n{result.stderr}"


def _assert_same(expected, actual):
    _cli("visual-check", actual, "--against", expected)


def test_pluma_native_stroke_matches_visual_baseline(tmp_path):
    output = tmp_path / "pluma.png"
    _cli("render", SAMPLES / "estudio-ritmo-trazo" / "pluma.json", "--fresh", "-o", output)
    _assert_same(BASELINES / "pluma.png", output)


def test_rune_on_its_wall_matches_visual_baseline(tmp_path):
    spec_dir = SAMPLES / "estudio-valores"
    rune, wall, output = (tmp_path / name for name in ("runa.png", "muro.png", "runa-en-muro.png"))
    _cli("render", spec_dir / "runa.json", "--fresh", "-o", rune)
    _cli("render", spec_dir / "muro.json", "--fresh", "-o", wall)
    _cli("composite", "--layer", wall, "--layer", f"{rune}:x=15:y=6", "-o", output)
    _assert_same(BASELINES / "runa-en-muro.png", output)


def test_waterfall_export_preserves_frames_timing_and_gallery(tmp_path):
    folder = SAMPLES / "cascada"
    spec = folder / "cascada.json"
    native, gallery = tmp_path / "native.gif", tmp_path / "gallery.gif"
    _cli("render", spec, "--fresh", "--qa-strict", "-o", native)
    _cli("render", spec, "--fresh", "--qa-strict", "--gif-scale", 4, "-o", gallery)
    _assert_same(folder / "cascada.gif", native)
    _assert_same(folder / "cascada-preview-4x.gif", gallery)

    native_export = decode_visual(native)
    assert native_export.size == (32, 36) and native_export.loop == 0
    assert [ms for _, ms in native_export.frames] == [90] * 8
    # The gallery should be an exact integer enlargement, not merely stable.
    enlarged = (128, 144)
    expected = replace(native_export, size=enlarged, frames=tuple(
        (im.resize(enlarged, Image.Resampling.NEAREST), ms) for im, ms in native_export.frames
    ))
    report = compare_visual(expected, decode_visual(gallery))
    assert report["matches"], report


def test_a_single_recipe_pixel_fails_the_visual_contract(tmp_path):
    spec = json.loads((SAMPLES / "estudio-ritmo-trazo" / "pluma.json").read_text(encoding="utf-8"))
    spec["ops"].append({"op": "pixel", "x": 1, "y": 1, "color": "#cc7766"})
    recipe, output = tmp_path / "single-edit.json", tmp_path / "single-edit.png"
    recipe.write_text(json.dumps(spec), encoding="utf-8")
    _cli("render", recipe, "--fresh", "-o", output)
    report = compare_visual(decode_visual(BASELINES / "pluma.png"), decode_visual(output))
    assert report["issues"] == [{"kind": "pixels", "frame": 0, "changed_pixels": 1,
                                  "examples": [{"at": [1, 1], "expected": [0, 0, 0, 0],
                                                "actual": [204, 119, 102, 255]}]}]
