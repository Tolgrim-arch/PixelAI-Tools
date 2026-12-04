import json
import subprocess
import sys

import pytest
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from pixelai import visual_check


def _run(current, reference, *opts):
    return subprocess.run([sys.executable, "-m", "pixelai", "visual-check",
                           str(current), "--against", str(reference), *opts], capture_output=True, text=True)


def test_visual_check_ignores_encoding_metadata_and_fully_hidden_rgb(tmp_path):
    original, candidate = tmp_path / "original.png", tmp_path / "candidate.png"
    base = Image.new("RGBA", (4, 3), (90, 60, 70, 0))
    base.putpixel((1, 1), (220, 112, 52, 255))
    base.save(original)
    metadata = PngInfo()
    metadata.add_text("version", "different")
    base.putpixel((0, 0), (20, 224, 125, 0))
    base.save(candidate, pnginfo=metadata, compress_level=0)
    raw_files = (original.read_bytes(), candidate.read_bytes())
    assert raw_files[0] != raw_files[1]
    matched = _run(candidate, original, "--json")
    assert matched.returncode == 0, matched.stderr
    assert json.loads(matched.stdout) == {"matches": True, "compared_frames": 1, "changed_pixels": 0, "issues": []}
    assert (original.read_bytes(), candidate.read_bytes()) == raw_files


def test_visual_check_returns_coordinates_and_nonzero_for_one_pixel(tmp_path):
    original, candidate = tmp_path / "original.png", tmp_path / "candidate.png"
    base = Image.new("RGBA", (4, 3), (255, 180, 100, 255))
    base.save(original)
    base.putpixel((2, 1), (255, 181, 100, 255))
    base.save(candidate)
    checked = _run(candidate, original, "--json")
    assert checked.returncode == 1
    assert json.loads(checked.stdout) == {
        "matches": False, "compared_frames": 1, "changed_pixels": 1,
        "issues": [{"kind": "pixels", "frame": 0, "changed_pixels": 1,
                    "examples": [{"at": [2, 1], "expected": [255, 180, 100, 255],
                                  "actual": [255, 181, 100, 255]}]}],
    }
    human = _run(candidate, original)
    assert human.returncode == 1 and "frame 0" in human.stdout and "(2,1)" in human.stdout


def test_visual_check_compares_gif_timing_loop_and_order(tmp_path):
    original, candidate = tmp_path / "original.gif", tmp_path / "candidate.gif"
    a, b = (Image.new("RGB", (2, 2), color) for color in ("#ffaa44", "#924411"))
    a.save(original, save_all=True, append_images=[b], duration=[90, 90], loop=0)
    a.save(candidate, save_all=True, append_images=[b], duration=[90, 100])
    checked = _run(candidate, original, "--json")
    assert checked.returncode == 1
    issues = json.loads(checked.stdout)["issues"]
    assert issues == [
        {"kind": "loop", "expected": 0, "actual": None},
        {"kind": "duration_ms", "frame": 1, "expected": 90, "actual": 100},
    ]
    b.save(candidate, save_all=True, append_images=[a], duration=[90, 90], loop=0)
    checked = _run(candidate, original, "--json")
    assert [(i["kind"], i["frame"]) for i in json.loads(checked.stdout)["issues"]] == [
        ("pixels", 0), ("pixels", 1)
    ]


def test_visual_check_explains_mismatched_sizes_and_rejects_apng(tmp_path):
    a, b = tmp_path / "a.png", tmp_path / "b.png"
    frame = Image.new("RGB", (3, 3), "#ffaa44")
    frame.save(a)
    Image.new("RGB", (2, 2), "#ffaa44").save(b)
    report = json.loads(_run(b, a, "--json").stdout)
    assert report["issues"] == [{"kind": "size", "expected": [3, 3], "actual": [2, 2]}]
    assert report["changed_pixels"] is None
    frame.save(b, save_all=True, append_images=[Image.new("RGB", frame.size, "#884411")], duration=90)
    invalid = _run(b, a, "--json")
    assert invalid.returncode == 1 and "static PNG" in json.loads(invalid.stderr)["error"]


def test_visual_check_checks_pixel_and_frame_budgets(tmp_path, monkeypatch):
    asset = tmp_path / "input.gif"
    a, b = (Image.new("RGB", (2, 2), color) for color in ("#ffaa44", "#924411"))
    a.save(asset, save_all=True, append_images=[b], duration=90)
    monkeypatch.setattr(visual_check, "_PIXEL_LIMIT", 7)
    with pytest.raises(ValueError, match="decoded pixel budget"):
        visual_check.decode_visual(asset)
    monkeypatch.setattr(visual_check, "_PIXEL_LIMIT", 10)
    monkeypatch.setattr(visual_check, "_FRAME_LIMIT", 1)
    with pytest.raises(ValueError, match="frame or decoded pixel budget"):
        visual_check.decode_visual(asset)
