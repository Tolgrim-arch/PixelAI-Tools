"""CLI value checks flag objective ramp issues without art approval."""

import json
import subprocess
import sys

from PIL import Image


def _check(*args):
    return subprocess.run([sys.executable, "-m", "pixelai", "palette", "check-ramp",
                           *map(str, args), "--json"], capture_output=True, text=True)


def test_builtin_ramp_renders_equal_lightness_grays_without_affecting_order(tmp_path):
    out = tmp_path / "values.png"
    result = _check("ink", "plum", "crema", "--palette", "pixelbot13", "-o", out, "--strict")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["passed"] and report["visual_review"] == "pending"
    assert [c["lstar"] for c in report["swatches"]] == [19.487, 27.443, 87.208]
    assert report["swatches"][0]["gray"] == "#2f2f2f"
    with Image.open(out) as pic:
        assert pic.getpixel((50, 20)) == (70, 35, 63)
        assert pic.getpixel((50, 55)) == (47, 47, 47)
    before = out.read_bytes()
    retry = _check("#111111", "#ffffff", "-o", out)
    assert retry.returncode == 1
    assert out.read_bytes() == before


def test_ramp_reports_reversals_equal_values_and_explicit_step_bounds(tmp_path):
    ramp = tmp_path / "ramp.json"
    ramp.write_text(json.dumps(["#ff0000", "#0000ff", "#0000ff", "#0001ff", "#ffffff"]), encoding="utf-8")
    result = _check("--file", ramp, "--min-step", 2, "--max-step", 20, "--strict")
    assert result.returncode == 1, result.stderr
    report = json.loads(result.stdout)
    assert report["passed"] is False
    assert [s["issue"] for s in report["steps"]] == [
        "reversed_value", "same_value", "below_min_step", "above_max_step"]
    assert _check("--file", ramp, "--min-step", 2, "--max-step", 20).returncode == 0
    result = _check("#ffffff", "#777777", "#000000", "--order", "light-to-dark", "--strict")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["steps"][0]["delta_lstar"] > 0


def test_ramp_rejects_inputs_that_cannot_be_measured(tmp_path):
    out = tmp_path / "invalid.png"
    for options, error in [
        (("#ffffffff", "#00000080"), "opaque"),
        (("#000000", "#ffffff", "--min-step", 30, "--max-step", 20), "must be <="),
        (("#000000", "#ffffff", "--max-step", "nan"), "within 0 to 100"),
        (("#000000",), "2 to 32"),
    ]:
        result = _check(*options, "-o", out)
        assert result.returncode == 1
        assert error in json.loads(result.stderr)["error"]
        assert not out.exists()
