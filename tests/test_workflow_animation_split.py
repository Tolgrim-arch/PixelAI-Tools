import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

from pixelai.workflow_animation_split import _encode

ROOT = Path(__file__).resolve().parents[1]


def _run(source, regions, out):
    return subprocess.run([sys.executable, "-m", "pixelai", "workflow", "split-animation",
                           str(source), "--regions", str(regions), "-o", str(out), "--json"],
                          cwd=ROOT, capture_output=True, text=True, timeout=20)


def test_splits_motion_and_static_without_overwriting(tmp_path):
    a = Image.new("RGB", (12, 8), "#996622")
    b, c = a.copy(), a.copy()
    for frame, x in [(a, 1), (b, 2), (c, 4)]:
        frame.putpixel((x, 4), (255, 245, 31))
    src, regions, out = (tmp_path / n for n in ("source.gif", "regions.json", "out"))
    a.save(src, save_all=True, append_images=[b, c], duration=[70, 90, 110], loop=0)
    original = src.read_bytes()
    regions.write_text(json.dumps({"moving": [0, 2, 6, 6], "unchanged": [6, 2, 6, 6]}))
    r = _run(src, regions, out)
    assert r.returncode == 0, r.stderr
    result = json.loads(r.stdout)
    assert result["duration_ms"] == 270 and result["source_frames"] == 3
    assert result["outputs"]["moving"]["verification"] == "exact_playback"
    assert result["outputs"]["unchanged"]["format"] == "PNG"
    p = result["outputs"]["moving"]["file"]
    with Image.open(out / p) as exported:
        assert exported.n_frames == 3 and exported.size == (6, 6)
        assert exported.info["loop"] == 0
        exported.seek(1)
        assert exported.info["duration"] == 90
        assert exported.convert("RGB").getpixel((2, 2)) == (255, 245, 31)
    assert src.read_bytes() == original
    assert _run(src, regions, out).returncode != 0
    invalid = tmp_path / "invalid"
    regions.write_text(json.dumps({"../../bad": [0, 0, 4, 4]}))
    assert _run(src, regions, invalid).returncode != 0
    assert not invalid.exists()


def test_infinite_loop_can_fall_back_to_lossless_apng(tmp_path):
    a = Image.new("RGBA", (32, 16))
    a.putdata([(i % 256, i // 256, 80, 255) for i in range(512)])
    b = a.copy()
    b.putpixel((7, 8), (9, 27, 17, 255))
    path, fmt, count = _encode([a, b, b.copy()], [60, 70, 100], 0, tmp_path / "many-colors")
    assert fmt == "APNG" and count == 2
    with Image.open(path) as out:
        assert out.convert("RGBA").tobytes() == a.tobytes()
        assert out.info["duration"] == 60
        out.seek(1)
        assert out.convert("RGBA").tobytes() == b.tobytes()
        assert out.info["duration"] == 170


def test_explicit_matte_patch_is_local_and_recorded(tmp_path):
    src, regions, out = (tmp_path / n for n in ("source.gif", "regions.json", "out"))
    a = Image.new("RGB", (10, 8), "#64acc9")
    a.putpixel((2, 6), (255, 255, 255))
    a.putpixel((5, 2), (231, 77, 39))
    b = a.copy()
    b.putpixel((5, 2), (96, 75, 33))
    a.save(src, save_all=True, append_images=[b], duration=[70, 90], loop=0)
    matte = {"rect": [1, 5, 1, 1], "color": "#64acc9"}
    regions.write_text(json.dumps({"piece": {"crop": [1, 1, 7, 7], "matte_patch": matte}}))
    r = _run(src, regions, out)
    assert r.returncode == 0, r.stderr
    report = json.loads(r.stdout)
    assert report["outputs"]["piece"]["matte_patch"] == matte
    with Image.open(out / report["outputs"]["piece"]["file"]) as result:
        assert result.convert("RGB").getpixel((1, 5)) == (100, 172, 201)
        assert result.convert("RGB").getpixel((4, 1)) == (231, 77, 39)


def test_still_cleans_one_named_frame_without_resampling(tmp_path):
    src, regions, out = (tmp_path / name for name in ("source.gif", "regions.json", "out"))
    a = Image.new("RGB", (14, 12), "#64acc9")
    a.paste("#d26b31", (5, 3, 11, 9))
    a.putpixel((4, 5), (150, 134, 143))
    b = a.copy()
    b.putpixel((7, 5), (190, 80, 46))
    a.save(src, save_all=True, append_images=[b], duration=[70, 90], loop=0)
    regions.write_text(json.dumps({"piece": [1, 1, 12, 10]}))
    result = subprocess.run([sys.executable, "-m", "pixelai", "workflow", "split-animation",
                             str(src), "--regions", str(regions), "-o", str(out),
                             "--still", "1", "--still-colors", "16", "--clean-matte-fringe", "--json"],
                            cwd=ROOT, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["source_frame"] == 1 and "duration_ms" not in report
    item = report["outputs"]["piece"]
    assert item["verification"] == "static_reference"
    assert item["cleanup"]["grid"] == "source_pixels"
    assert item["cleanup"]["fringe_pixels_removed"] == 1
    with Image.open(out / item["file"]) as result:
        assert result.size == (12, 10) and result.n_frames == 1
        assert result.getpixel((0, 0)) == (0, 0, 0, 0)
        assert result.getpixel((3, 4)) == (0, 0, 0, 0)
        assert result.getpixel((6, 4)) == (190, 80, 46, 255)


def test_static_sheet_reconstructs_each_explicit_grid_only_after_removing_matte(tmp_path):
    src, regions, out = (tmp_path / n for n in ("sheet.gif", "regions.json", "out"))
    native = Image.new("RGB", (8, 6), "#64acc9")
    native.paste("#d26b31", (2, 2, 6, 4))
    native.putpixel((3, 2), (205, 80, 46))
    a = native.resize((24, 18), Image.Resampling.NEAREST)
    b = a.copy()
    b.paste("#dca64c", (9, 6, 12, 9))
    a.save(src, save_all=True, append_images=[b], duration=[70, 90], loop=0)
    regions.write_text(json.dumps({"piece": [0, 0, 24, 18]}))
    held = subprocess.run([sys.executable, "-m", "pixelai", "workflow", "split-animation",
                           str(src), "--regions", str(regions), "-o", str(tmp_path / "held"),
                           "--still", "0", "--require-reconstructed-grid"],
                          cwd=ROOT, capture_output=True, text=True, timeout=20)
    assert held.returncode != 0 and "a smaller reconstructed grid is required" in held.stderr
    assert not (tmp_path / "held").exists()
    regions.write_text(json.dumps({"piece": {"crop": [0, 0, 24, 18], "native_size": [8, 6]}}))
    invalid = _run(src, regions, tmp_path / "invalid")
    assert invalid.returncode != 0 and "native_size requires --still" in invalid.stderr
    result = subprocess.run([sys.executable, "-m", "pixelai", "workflow", "split-animation",
                             str(src), "--regions", str(regions), "-o", str(out), "--still", "0", "--require-reconstructed-grid", "--json"],
                            cwd=ROOT, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    x = json.loads(result.stdout)["outputs"]["piece"]
    assert x["cleanup"]["grid"] == "manual_native_size"
    assert x["cleanup"]["grid_review"] == "reconstructed_check_at_1x"
    assert x["cleanup"]["output_size"] == [8, 6]
    with Image.open(out / x["file"]) as im:
        assert im.size == native.size
        assert im.getchannel("A").getbbox() == (2, 2, 6, 4)
        assert im.getpixel((3, 2)) == (205, 80, 46, 255)
        assert im.getpixel((0, 0)) == (0, 0, 0, 0)
