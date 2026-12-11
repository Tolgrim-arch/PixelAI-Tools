"""End-to-end animation input, visual fault, and guardrail tests."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw
import pytest

from pixelai.animation_qa import Clip, Frame, _clip_findings, analyze

ROOT = Path(__file__).resolve().parents[1]
GOBLIN = ROOT / "samples" / "goblin" / "animaciones"


def sprite(*, x=4, y=4, size=16, color=(70, 150, 90, 255)):
    im = Image.new("RGBA", (size, size))
    ImageDraw.Draw(im).rectangle((x, y, x+5, y+5), fill=color)
    return im


def findings(images, duration=None, *, loop=False, profile="sprite"):
    times = duration or [100] * len(images)
    return _clip_findings(Clip("test", [Frame(str(i), t, f) for i, (f, t) in
                                      enumerate(zip(images, times, strict=True))], loop), profile)


@pytest.mark.parametrize(("code", "indexes"), [("empty_frame", [1]),
                                              ("duration_missing", [1]),
                                              ("partial_alpha", [1]),
                                              ("duplicate_frame", [1]),
                                              ("timing_spike", [1]),
                                              ("border_pop", [1]),
                                              ("stray_pixel", [1]),
                                              ("silhouette_pop", [1]),
                                              ("palette_flicker", [1])])
def test_visual_findings_point_to_correct_frame(code, indexes):
    a = sprite()
    b = a.copy()
    c = a.copy()
    c.putpixel((7, 7), (71, 150, 90, 255))
    durations = [100, 100, 100]
    if code == "empty_frame":
        b = Image.new("RGBA", b.size)
    elif code == "duration_missing":
        durations[1] = 0
    elif code == "partial_alpha":
        b.putpixel((7, 7), (71, 150, 90, 128))
    elif code == "timing_spike":
        durations[1] = 450
    elif code == "border_pop":
        ImageDraw.Draw(b).line((0, 6, 4, 6), fill=(70, 150, 90, 255))
    elif code == "stray_pixel":
        b.putpixel((12, 12), (255, 220, 90, 255))
    elif code == "silhouette_pop":
        b = sprite(x=9)
    elif code == "palette_flicker":
        b = sprite(color=(255, 180, 100, 255))
    issues = [f for f in findings([a, b, c], durations) if f["code"] == code]
    assert [f["frame_index"] for f in issues] == indexes


def test_detect_loop_seam_only_if_clip_loops():
    poses = [sprite(x=i+3) for i in range(5)]
    assert "rough_loop_seam" not in {v["code"] for v in findings(poses)}
    result = [v for v in findings(poses, loop=True) if v["code"] == "rough_loop_seam"]
    assert len(result) == 1 and result[0]["neighbor_indices"] == [4]
    assert result[0]["metrics"]["changed_pixels_by_kind"] == {"removed": 24, "added": 24, "modified": 0}


def test_vfx_profile_accepts_flash_empty_and_fragments():
    a = sprite()
    b = sprite(color=(255, 220, 80, 255))
    b.putpixel((0, 0), (220, 150, 50, 200))
    empty = Image.new("RGBA", a.size)
    assert not findings([a, b, a, empty], profile="vfx")


def test_manifest_approved_animation_and_combined_anchors_pass():
    report, _, _ = analyze(GOBLIN / "goblin-acciones-manifest.json",
                           rules=GOBLIN / "goblin-motion-check.json")
    assert report["passed"] and not report["issues"]
    assert len(report["clips"]) == 7 and len(report["motion"]["checks"]) == 8


def test_approved_burst_is_clean_as_vfx():
    report, _, _ = analyze(GOBLIN / "gifs" / "death_burst.gif", profile="vfx")
    assert not report["issues"] and report["clips"][0]["frames"] == 9


def _run(*args):
    return subprocess.run([sys.executable, "-m", "pixelai", "animation-check", *map(str, args)],
                          capture_output=True, text=True)


def test_png_grid_cli_warns_strict_and_writes_evidence(tmp_path):
    a = sprite()
    b = a.copy()
    b.putpixel((12, 12), (255, 200, 80, 255))
    atlas = Image.new("RGBA", (48, 16))
    for i, f in enumerate((a, b, a)):
        atlas.paste(f, (16*i, 0))
    path, sheet = tmp_path / "grid.png", tmp_path / "report.png"
    atlas.save(path)
    args = (path, "--cell", 16, 16, "--frames", 3, "--fps", 10, "--json")
    good = _run(*args)
    assert good.returncode == 0, good.stderr
    data = json.loads(good.stdout)
    assert data["gate_passed"] and data["summary"] == {"error": 0, "warning": 1}
    assert data["issues"][0]["metrics"]["pixels"] == [[12, 12]]
    strict = _run(*args, "--strict", "--sheet", sheet)
    assert strict.returncode == 1 and not json.loads(strict.stdout)["gate_passed"]
    assert Image.open(sheet).size[0] == 600
    ignored = _run(*args, "--strict", "--ignore", "stray_pixel")
    assert ignored.returncode == 0
    assert _run(*args, "--ignore", "unknown").returncode != 0
    original = path.read_bytes()
    assert _run(*args, "--sheet", path).returncode != 0
    assert path.read_bytes() == original


def test_gif_durations_and_loop_flag(tmp_path):
    a, b = sprite(), sprite(x=5)
    path = tmp_path / "once.gif"
    a.save(path, save_all=True, append_images=[b], duration=[120, 230], disposal=2)
    report, clips, _ = analyze(path)
    assert not clips[0].loop and report["clips"][0]["duration_ms"] == 350
    a.save(path, save_all=True, append_images=[b], duration=[120, 230], disposal=2, loop=0)
    assert analyze(path)[1][0].loop


def test_png_timing_bad_size_and_frame_limit(tmp_path):
    path = tmp_path / "grid.png"
    sprite().save(path)
    with pytest.raises(ValueError, match="declared grid"):
        analyze(path, cell=[8, 8], count=5, fps=10)
    with pytest.raises(ValueError, match="fps"):
        analyze(path, cell=[8, 8], count=2, fps=float("nan"))


def test_one_shot_override_and_gif_demo_reports_six_faults():
    path = ROOT / "samples" / "animation-check" / "goblin-fallos.gif"
    r = _run(path, "--once", "--json")
    assert r.returncode == 1
    data = json.loads(r.stdout)
    assert not data["clips"][0]["loop"]
    assert data["summary"] == {"error": 1, "warning": 5}
    assert {i["code"]: i["frame_index"] for i in data["issues"]} == {
        "stray_pixel": 1, "border_pop": 3, "palette_flicker": 5,
        "silhouette_pop": 7, "timing_spike": 9, "empty_frame": 11,
    }


def test_anchor_rule_failures_report_as_errors_without_drawing_the_wrong_asset(tmp_path):
    # The test atlas and rules live together so relative addressing is also exercised.
    for name in ("goblin-acciones-manifest.json", "goblin-acciones.png"):
        shutil.copy(GOBLIN / name, tmp_path)
    assets = {"goblin": "goblin-acciones-manifest.json"}
    config = tmp_path / "rules.json"
    config.write_text(json.dumps({"schema_version": 1, "assets": assets, "checks": [
        {"id": "wrong_foot", "kind": "plant", "asset": "goblin", "clip": "run_crouched",
         "frames": [0, 1], "socket": "foot_near", "max_px": 0},
    ]}), encoding="utf-8")
    sheet = tmp_path / "check.png"
    r = _run(GOBLIN / "goblin-acciones-manifest.json", "--rules", config, "--json", "--sheet", sheet)
    assert r.returncode == 1
    report = json.loads(r.stdout)
    assert report["summary"] == {"error": 1, "warning": 0}
    assert report["issues"][0]["code"] == "foot_slip"
    assert report["issues"][0]["origin"] == "motion_rule"
    with Image.open(sheet) as image:
        assert image.size == (600, 273)


def test_seam_map_uses_pivots_and_distinguishes_three_changes():
    from pixelai.animation_review_sheet import _seam_map

    before = Frame("end", 90, sprite(x=6), (6.5, 4))
    after = Frame("start", 100, sprite(x=5), (4.5, 4))
    after.image.putpixel((7, 7), (100, 150, 90, 200))
    tile, cropped = _seam_map(before, after)
    assert not cropped and tile.size == (42, 36)
    assert tile.getpixel((0, 0)) == (255, 144, 111)  # left of the aligned overlap
    assert tile.getpixel((36, 0)) == (107, 229, 244)  # right of the overlap
    assert tile.getpixel((18, 18)) == (246, 212, 108)  # color / alpha change
    assert tile.getpixel((6, 0)) == (83, 103, 98)  # stable despite different canvas placement
    after.pivot = (4, 4)
    assert _seam_map(before, after) == (None, False)


def test_seam_map_centers_large_preview_on_changes():
    from pixelai.animation_review_sheet import _seam_map

    a = Image.new("RGBA", (400, 10), (20, 80, 50, 255))
    b = a.copy()
    b.putpixel((398, 6), (0, 0, 0, 0))
    tile, cropped = _seam_map(Frame("end", 100, a), Frame("start", 100, b))
    assert cropped and tile.size == (170, 10)
    assert tile.getpixel((168, 6)) == (255, 144, 111)


def test_loop_seam_png_contains_aligned_map_and_once_has_no_seam(tmp_path):
    path, sheet = tmp_path / "loop.gif", tmp_path / "seam.png"
    a, *rest = [sprite(x=3+i) for i in range(5)]
    a.save(path, save_all=True, append_images=rest, duration=90, loop=0, disposal=2)
    result = _run(path, "--sheet", sheet, "--json")
    assert result.returncode == 0, result.stderr
    seam = [i for i in json.loads(result.stdout)["issues"] if i["code"] == "rough_loop_seam"]
    assert len(seam) == 1 and seam[0]["metrics"]["changed_pixels_by_kind"]["removed"] == 24
    with Image.open(sheet) as image:
        right = image.crop((400, 110, 583, 237))
        assert {(255, 144, 111), (107, 229, 244)} <= set(right.getdata() if not hasattr(right, "get_flattened_data") else right.get_flattened_data())
    once = _run(path, "--once", "--json")
    assert "rough_loop_seam" not in {i["code"] for i in json.loads(once.stdout)["issues"]}
