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


def test_visual_check_sheet_marks_all_pixels_at_native_and_integer_zoom(tmp_path):
    original, candidate, sheet = (tmp_path / name for name in ("a.png", "b.png", "review.png"))
    base = Image.new("RGBA", (8, 4), (90, 60, 70, 0))
    base.putpixel((0, 0), (255, 0, 0, 255))
    base.putpixel((3, 0), (255, 0, 0, 255))
    base.putpixel((4, 0), (255, 0, 0, 255))
    base.save(original)
    base.putpixel((0, 0), (255, 0, 0, 0))
    base.putpixel((1, 0), (255, 0, 0, 255))
    base.putpixel((2, 0), (20, 100, 2, 0))
    base.putpixel((3, 0), (255, 0, 0, 128))
    base.save(candidate)
    checked = _run(candidate, original, "--sheet", str(sheet), "--json")
    assert checked.returncode == 1, checked.stderr
    report = json.loads(checked.stdout)
    assert report["changed_pixels"] == 3
    assert report["sheet"] == {"written": True, "path": str(sheet), "frame": 0, "zoom": 4}
    expected = [(255, 149, 116), (102, 223, 242), (34, 36, 46), (246, 212, 108), (98, 101, 117)]
    with Image.open(sheet) as review:
        assert [review.getpixel((226 + x, 52)) for x in range(5)] == expected
        assert [review.getpixel((226 + x, 80 + y)) for y in range(4) for x in range(20)] == (
            [rgb for rgb in expected for _ in range(4)] * 4
        )
    saved = sheet.read_bytes()
    refused = _run(candidate, original, "--sheet", str(sheet), "--json")
    assert refused.returncode == 1 and json.loads(refused.stderr)["command"] == "visual-check"
    assert sheet.read_bytes() == saved
    saved = original.read_bytes()
    refused = _run(candidate, original, "--sheet", str(original), "--json")
    assert refused.returncode == 1 and refused.stderr
    assert original.read_bytes() == saved


def test_visual_check_sheet_picks_earliest_most_changed_gif_frame(tmp_path):
    original, candidate, sheet = (tmp_path / name for name in ("a.gif", "b.gif", "review.png"))
    frames = [Image.new("RGB", (5, 2), color) for color in ("red", "blue", "green")]
    args = {"save_all": True, "duration": 90, "loop": 0}
    frames[0].save(original, append_images=frames[1:], **args)
    for index, frame in enumerate(frames):
        for x in range(1 if index == 0 else 3):
            frame.putpixel((x, 1), (255, 255, 255))
    frames[0].save(candidate, append_images=frames[1:], **args)
    checked = _run(candidate, original, "--sheet", str(sheet), "--json")
    assert checked.returncode == 1, checked.stderr
    result = json.loads(checked.stdout)
    assert [i["changed_pixels"] for i in result["issues"]] == [1, 3, 3]
    assert result["sheet"]["frame"] == 1
    assert _run(candidate, original, "--sheet", str(tmp_path / "human.png")).stdout.endswith(
        f"Review sheet (frame 1): {tmp_path / 'human.png'}\n"
    )


def test_visual_check_does_not_draw_false_visuals_for_timing_or_canvas(tmp_path):
    original, candidate, sheet = (tmp_path / name for name in ("a.gif", "b.gif", "review.png"))
    a, b = (Image.new("RGB", (2, 2), c) for c in ("red", "blue"))
    a.save(original, save_all=True, append_images=[b], duration=[90, 90], loop=0)
    a.save(candidate, save_all=True, append_images=[b], duration=[90, 110], loop=0)
    checked = _run(candidate, original, "--sheet", str(sheet), "--json")
    report = json.loads(checked.stdout)
    assert checked.returncode == 1 and report["issues"][0]["kind"] == "duration_ms"
    assert report["sheet"] == {"written": False, "reason": "no changed pixels in comparable frames"}
    assert not sheet.exists()
    matched = _run(original, original, "--sheet", str(sheet))
    assert matched.returncode == 0 and "No review sheet" in matched.stdout
    Image.new("RGB", (5, 4), "red").save(candidate)
    changed_size = _run(candidate, original, "--sheet", str(sheet), "--json")
    assert changed_size.returncode == 1
    assert json.loads(changed_size.stdout)["sheet"] == {"written": False, "reason": "canvas sizes differ"}
    assert not sheet.exists()


def test_visual_check_region_reports_canvas_coordinates_and_excludes_right_and_bottom_edges(tmp_path):
    original, candidate, sheet = (tmp_path / name for name in ("a.png", "b.png", "region.png"))
    base = Image.new("RGB", (12, 10), "#22242e")
    base.save(original)
    for x, y in [(3, 2), (6, 4), (7, 4), (6, 5), (1, 0)]:
        base.putpixel((x, y), (255, 0, 0))
    base.save(candidate)
    checked = _run(candidate, original, "--region", "3", "2", "4", "3", "--sheet", str(sheet), "--json")
    assert checked.returncode == 1, checked.stderr
    report = json.loads(checked.stdout)
    assert report["region"] == [3, 2, 4, 3] and report["changed_pixels"] == 2
    assert [e["at"] for e in report["issues"][0]["examples"]] == [[3, 2], [6, 4]]
    with Image.open(sheet) as im:
        assert im.getpixel((226, 70)) == im.getpixel((229, 72)) == (246, 212, 108)
        assert im.getpixel((230, 72)) == (34, 36, 46)  # outside the crop
    outside_only = _run(candidate, original, "--region", "9", "7", "3", "3")
    assert outside_only.returncode == 0 and "region pixels" in outside_only.stdout


def test_visual_check_region_selects_frame_locally_but_still_checks_gif_timing(tmp_path):
    original, candidate, sheet = (tmp_path / name for name in ("a.gif", "b.gif", "region.png"))
    a, b = (Image.new("RGB", (6, 4), c) for c in ("red", "blue"))
    a.save(original, save_all=True, append_images=[b], duration=[90, 90], loop=0)
    for x in range(4):
        a.putpixel((x, 0), (255, 255, 255))
    b.putpixel((4, 3), (255, 255, 255))
    a.save(candidate, save_all=True, append_images=[b], duration=[100, 90], loop=0)
    args = ("--sheet", str(sheet), "--json")
    scoped = _run(candidate, original, "--region", "4", "2", "2", "2", *args)
    assert scoped.returncode == 1, scoped.stderr
    report = json.loads(scoped.stdout)
    assert report["changed_pixels"] == 1 and report["sheet"]["frame"] == 1
    assert [(i["kind"], i["frame"]) for i in report["issues"]] == [("duration_ms", 0), ("pixels", 1)]


@pytest.mark.parametrize("region", [("-1", "0", "1", "1"), ("0", "0", "0", "2"), ("2", "1", "3", "2")])
def test_visual_check_rejects_invalid_region(tmp_path, region):
    ref = tmp_path / "reference.png"
    Image.new("RGB", (4, 4)).save(ref)
    checked = _run(ref, ref, "--region", *region, "--json")
    assert checked.returncode == 1
    assert "reference canvas" in json.loads(checked.stderr)["error"]


def test_visual_check_region_does_not_hide_canvas_size_mismatch(tmp_path):
    ref, out = tmp_path / "reference.png", tmp_path / "smaller.png"
    Image.new("RGB", (4, 4)).save(ref)
    Image.new("RGB", (3, 3)).save(out)
    checked = _run(out, ref, "--region", "3", "3", "1", "1", "--json")
    assert checked.returncode == 1, checked.stderr
    assert json.loads(checked.stdout)["issues"] == [{"kind": "size", "expected": [4, 4], "actual": [3, 3]}]
