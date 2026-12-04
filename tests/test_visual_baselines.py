"""Require published pixel art to survive changes to the real CLI."""

import json
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageSequence

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"
BASELINES = Path(__file__).parent / "fixtures" / "visual-baselines"


def _cli(*args):
    result = subprocess.run([sys.executable, "-m", "pixelai", *map(str, args)],
                            cwd=ROOT, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, f"pixelai {args}:\n{result.stdout}\n{result.stderr}"


def _decode(path):
    with Image.open(path) as image:
        # Verify displayed frames, not encoder choices or metadata strings.
        image_format, size = image.format, image.size
        loop = image.info.get("loop") if image_format == "GIF" else None
        frames = [(frame.convert("RGBA"), frame.info.get("duration") if image_format == "GIF" else None)
                  for frame in ImageSequence.Iterator(image)]
        return image_format, size, loop, frames


def _pixel_changes(expected, actual):
    first, second = expected.tobytes(), actual.tobytes()
    if first == second:
        return 0, []
    total, examples = 0, []
    for i in range(0, len(first), 4):
        a, b = first[i:i+4], second[i:i+4]
        if a == b or not (a[3] or b[3]):
            continue  # Invisible RGB is not artwork; visible RGB and alpha are exact.
        total += 1
        if len(examples) < 4:
            y, x = divmod(i//4, expected.width)
            examples.append(f"({x},{y}) {tuple(a)} -> {tuple(b)}")
    return total, examples


def _differences(expected, actual):
    ef, es, el, eframes = expected
    af, actual_size, al, aframes = actual
    issues = []
    for name, a, b in [("format", ef, af), ("size", es, actual_size), ("loop", el, al),
                       ("frame count", len(eframes), len(aframes))]:
        if a != b:
            issues.append(f"{name}: expected {a}, got {b}")
    if es != actual_size:
        return issues
    for i, ((eimage, et), (aimage, at)) in enumerate(zip(eframes, aframes)):
        if et != at:
            issues.append(f"frame {i} duration: expected {et} ms, got {at} ms")
        n, examples = _pixel_changes(eimage, aimage)
        if n:
            issues.append(f"frame {i}: {n} pixel(s) changed; " + ", ".join(examples))
    return issues


def _assert_same(expected, actual):
    changes = _differences(_decode(expected), _decode(actual))
    assert not changes, f"{expected.name} differs from {actual}:\n" + "\n".join(changes)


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

    fmt, size, loop, frames = _decode(native)
    assert size == (32, 36) and loop == 0
    assert [ms for _, ms in frames] == [90] * 8
    # The gallery should be an exact integer enlargement, not merely stable.
    enlarged = (128, 144)
    expected = (fmt, enlarged, loop, [(im.resize(enlarged, Image.Resampling.NEAREST), ms) for im, ms in frames])
    assert not (issues := _differences(expected, _decode(gallery))), "\n".join(issues)


def test_visual_diagnostic_names_exact_pixel_and_gif_timing():
    baseline = Image.new("RGBA", (2, 2), (10, 20, 30, 0))
    edited = Image.new("RGBA", (2, 2), (15, 12, 190, 0))
    assert _pixel_changes(baseline, edited) == (0, [])
    edited.putpixel((1, 0), (15, 12, 190, 128))
    first = ("GIF", (2, 2), 0, [(baseline, 90)])
    second = ("GIF", (2, 2), 1, [(edited, 100)])
    assert _differences(first, second) == [
        "loop: expected 0, got 1",
        "frame 0 duration: expected 90 ms, got 100 ms",
        "frame 0: 1 pixel(s) changed; (1,0) (10, 20, 30, 0) -> (15, 12, 190, 128)",
    ]


def test_a_single_recipe_pixel_fails_the_visual_contract(tmp_path):
    spec = json.loads((SAMPLES / "estudio-ritmo-trazo" / "pluma.json").read_text(encoding="utf-8"))
    spec["ops"].append({"op": "pixel", "x": 1, "y": 1, "color": "#cc7766"})
    recipe, output = tmp_path / "single-edit.json", tmp_path / "single-edit.png"
    recipe.write_text(json.dumps(spec), encoding="utf-8")
    _cli("render", recipe, "--fresh", "-o", output)
    assert _differences(_decode(BASELINES / "pluma.png"), _decode(output)) == [
        "frame 0: 1 pixel(s) changed; (1,1) (0, 0, 0, 0) -> (204, 119, 102, 255)"
    ]
