"""The reference workflow writes one consistent, reviewable bundle."""

import json
from pathlib import Path
import subprocess
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def _run(source, destination, *args):
    return subprocess.run([sys.executable, "-m", "pixelai", "workflow", "reference",
                           str(source), "-o", str(destination), *map(str, args), "--json"],
                          cwd=ROOT, capture_output=True, text=True, timeout=20)


def test_reference_workflow_holds_uncertain_jpeg_and_writes_a_portable_report(tmp_path):
    source, output = tmp_path / "input.jpg", tmp_path / "review"
    Image.new("RGB", (90, 75), "#a38257").save(source)
    original = source.read_bytes()
    result = _run(source, output, "--crop", 4, 5, 80, 66, "--output-colors", 12)
    assert result.returncode == 0, result.stderr
    cli_report = json.loads(result.stdout)
    report = json.loads((output / "report.json").read_text())
    assert cli_report == {**report, "directory": str(output)}
    assert report["status"] == "palette_only_uncertain_grid"
    assert report["normalize"]["working_size"] == report["normalize"]["output_size"] == [80, 66]
    assert report["normalize"]["crop"] == [4, 5, 80, 66]
    assert report["normalize"]["candidate_grid"]
    assert "grid" not in report["files"] and not (output / "grid.png").exists()
    assert set(report["files"].values()) == {p.name for p in output.iterdir()}
    assert str(tmp_path) not in (output / "report.json").read_text()
    assert "--native-size" in report["next_step"]
    assert report["artistic_approval"] is False
    assert source.read_bytes() == original


def test_reference_workflow_manual_grid_fixed_colors_and_integer_zoom(tmp_path):
    source, output, repeat, palette = (tmp_path / n for n in ("image.png", "review", "repeat", "known.json"))
    native = Image.new("RGBA", (16, 12), "#f0e8d0")
    for y in range(3, 8):
        for x in range(3, 8):
            native.putpixel((x, y), (99, 117, 66, 255))
    native.resize((96, 72), Image.Resampling.NEAREST).save(source)
    palette.write_text('["#f0e8d0","#637542"]', encoding="utf-8")
    options = ("--native-size", 16, 12, "--palette-file", palette)
    for dest in (output, repeat):
        result = _run(source, dest, *options)
        assert result.returncode == 0, result.stderr
    report = json.loads((output / "report.json").read_text())
    assert report["status"] == "review_manual_grid" and report["files"]["grid"] == "grid.png"
    assert report["normalize"]["overlay_marked"] and report["normalize"]["palette_cleanup"]["after"] == 2
    assert report["review_panels"]["native"]["scale"] == "1x"
    view = report["review_panels"]["cleaned"]
    factor = int(view["scale"][:-1])
    assert factor > 1
    with Image.open(output / "cleaned.png") as cleaned, Image.open(output / "review.png") as sheet:
        assert cleaned.tobytes() == native.tobytes()
        x, y, w, h = view["rect"]
        assert sheet.crop((x,y,x+w,y+h)).tobytes() == native.resize((16*factor,12*factor), Image.Resampling.NEAREST).tobytes()
    assert json.loads((output / "palette.json").read_text())["source"] == "image.png"
    assert {p.name: p.read_bytes() for p in output.iterdir()} == {p.name: p.read_bytes() for p in repeat.iterdir()}


def test_reference_workflow_keep_grid_and_never_modify_existing_destinations(tmp_path):
    source, dest, failed = (tmp_path / n for n in ("input.png", "existing", "failed"))
    Image.new("RGBA", (12, 10), (23, 213, 104, 96)).save(source)
    dest.mkdir()
    sentinel = dest / "keep.txt"
    sentinel.write_text("present")
    assert _run(source, dest).returncode == 1 and sentinel.read_text() == "present"
    assert _run(source, failed, "--crop", 2, 2, 20, 20).returncode == 1
    assert not failed.exists() and not list(tmp_path.glob(".pixelai-reference-*"))
    result = _run(source, failed, "--keep-grid")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["status"] == "palette_only_requested"
    with Image.open(failed / "cleaned.png") as clean:
        assert clean.size == (12, 10) and clean.getpixel((0, 0))[3] == 96
