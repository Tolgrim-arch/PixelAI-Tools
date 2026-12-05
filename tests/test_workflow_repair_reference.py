import json
from pathlib import Path
import subprocess
import sys

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]


def _run(source, output, *flags):
    return subprocess.run([sys.executable, "-m", "pixelai", "workflow", "repair-reference",
                           str(source), "-o", str(output), *map(str, flags), "--json"],
                          cwd=ROOT, capture_output=True, text=True, timeout=20)


def test_repair_reference_rejects_uncertain_scale_before_writing(tmp_path):
    src, output = tmp_path / "unclear.jpg", tmp_path / "unresolved"
    Image.new("RGB", (75, 50), "#796650").save(src)
    original = src.read_bytes()
    result = _run(src, output)
    assert result.returncode != 0
    assert "no smaller grid was reconstructed" in result.stderr
    assert not output.exists()
    assert src.read_bytes() == original


def test_repair_reference_recovers_known_still_grid_and_transparency(tmp_path):
    src, output = tmp_path / "scaled.png", tmp_path / "repaired"
    sprite = Image.new("RGB", (12, 10), "#70abc5")
    sprite.paste("#cf723a", (3, 2, 9, 8))
    sprite.resize((48, 40), Image.Resampling.BILINEAR).save(src)
    result = _run(src, output, "--native-size", 12, 10)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "review_manual_grid"
    assert report["normalize"]["output_size"] == [12, 10]
    assert report["artistic_approval"] is False
    assert report["files"]["sprite_proposal"] == "sprite.png"
    with Image.open(output / "sprite.png") as cleaned:
        assert cleaned.size == sprite.size
        assert cleaned.getpixel((0, 0))[3] == 0
        assert cleaned.getpixel((5, 5))[3] == 255


def test_repair_reference_never_flattens_gif_or_accepts_source_size(tmp_path):
    src, regions, output = (tmp_path / n for n in ("sheet.gif", "regions.json", "repaired"))
    a = Image.new("RGB", (12, 10), "#70abc5")
    a.paste("#cf723a", (3, 2, 9, 8))
    b = a.copy()
    b.putpixel((6, 4), (196, 108, 48))
    a = a.resize((36, 30), Image.Resampling.NEAREST)
    b = b.resize((36, 30), Image.Resampling.NEAREST)
    a.save(src, save_all=True, append_images=[b], duration=[60, 80], loop=0)
    without_selection = _run(src, output)
    assert without_selection.returncode != 0 and "choose --frame and --regions" in without_selection.stderr
    regions.write_text(json.dumps({"piece": [0, 0, 36, 30]}))
    result = _run(src, output, "--frame", 0, "--regions", regions)
    assert result.returncode != 0 and "smaller reconstructed grid" in result.stderr
    assert not output.exists()
    regions.write_text(json.dumps({"piece": {"crop": [0, 0, 36, 30], "native_size": [12, 10]}}))
    result = _run(src, output, "--frame", 1, "--regions", regions)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["source_frame"] == 1
    assert report["outputs"]["piece"]["cleanup"]["output_size"] == [12, 10]
    with Image.open(output / "piece.png") as cleaned:
        assert cleaned.n_frames == 1 and cleaned.getpixel((0, 0))[3] == 0


def test_exact_scaled_gif_preserves_detached_low_contrast_pixels(tmp_path):
    src, regions, output = (tmp_path / n for n in ("sheet.gif", "regions.json", "repaired"))
    native = Image.new("RGB", (12, 10), "#64acc9")
    native.paste("#d26b31", (3, 3, 8, 8))
    native.putpixel((9, 2), (92, 156, 184))
    native.putpixel((10, 5), (94, 150, 191))
    second = native.copy()
    second.putpixel((9, 2), (202, 77, 113))
    frames = [frame.resize((48, 40), Image.Resampling.NEAREST) for frame in (native, second)]
    frames[0].save(src, save_all=True, append_images=frames[1:], duration=[60, 90], loop=0)
    original = src.read_bytes()
    regions.write_text(json.dumps({"signal": {"crop": [0, 0, 48, 40], "native_size": [12, 10]}}))

    result = _run(src, output, "--frame", 0, "--regions", regions)
    assert result.returncode == 0, result.stderr
    with Image.open(output / "signal.png") as cleaned:
        assert cleaned.size == native.size
        assert cleaned.getpixel((9, 2)) == (92, 156, 184, 255)
        assert cleaned.getpixel((10, 5)) == (94, 150, 191, 255)
        assert cleaned.getpixel((0, 0)) == (0, 0, 0, 0)
    report = json.loads(result.stdout)["outputs"]["signal"]["cleanup"]
    assert report["matte_cleanup"] == "exact_grid_color"
    assert report["fringe_pixels_removed"] == 0
    assert src.read_bytes() == original


def test_fractional_nearest_gif_keeps_faint_cells_and_counts_source_pixels(tmp_path):
    src, regions, output = (tmp_path / name for name in ("fractional.gif", "regions.json", "repair"))
    matte, accent = (100, 172, 201), (92, 153, 183)
    native = Image.new("RGB", (12, 10), matte)
    native.paste("#d26b31", (3, 3, 8, 8))
    native.putpixel((9, 2), accent)
    native.putpixel((10, 5), accent)
    other = native.copy()
    other.putpixel((9, 2), (202, 77, 113))
    large = [frame.resize((47, 39), Image.Resampling.NEAREST) for frame in (native, other)]
    large[0].save(src, save_all=True, append_images=large[1:], duration=[60, 90], loop=0)
    regions.write_text(json.dumps({"signal": {"crop": [0, 0, 47, 39], "native_size": [12, 10]}}))

    result = _run(src, output, "--frame", 0, "--regions", regions)
    assert result.returncode == 0, result.stderr
    metrics = json.loads(result.stdout)["outputs"]["signal"]["cleanup"]
    assert metrics["matte_cleanup"] == "exact_grid_color"
    assert metrics["cleared_pixels"] == dict((color, count) for count, color in large[0].getcolors())[matte]
    assert metrics["fringe_pixels_removed"] == 0
    expected = native.convert("RGBA")
    for y in range(expected.height):
        for x in range(expected.width):
            if native.getpixel((x, y)) == matte:
                expected.putpixel((x, y), (0, 0, 0, 0))
    with Image.open(output / "signal.png") as repaired:
        assert repaired.size == expected.size
        assert repaired.tobytes() == expected.tobytes()


def test_nonuniform_gif_cells_keep_heuristic_cleanup(tmp_path):
    src, regions, output = (tmp_path / n for n in ("sheet.gif", "regions.json", "repaired"))
    first = Image.new("RGB", (36, 30), "#64acc9")
    first.paste("#d26b31", (12, 9, 24, 21))
    first.putpixel((11, 13), (150, 134, 143))
    second = first.copy()
    second.putpixel((15, 12), (241, 34, 47))
    first.save(src, save_all=True, append_images=[second], duration=[60, 90], loop=0)
    regions.write_text(json.dumps({"signal": {"crop": [0, 0, 36, 30], "native_size": [12, 10]}}))

    result = _run(src, output, "--frame", 0, "--regions", regions)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)["outputs"]["signal"]["cleanup"]
    assert report["matte_cleanup"] == "estimated_fringe"
    assert report["fringe_pixels_removed"] == 1
    with Image.open(output / "signal.png") as cleaned:
        assert cleaned.getpixel((3, 4)) == (0, 0, 0, 0)
        assert cleaned.getpixel((4, 4)) == (210, 107, 49, 255)


def test_exact_gif_narrow_sprite_still_detects_backdrop(tmp_path):
    src, regions, output = (tmp_path / n for n in ("sheet.gif", "regions.json", "repaired"))
    first = Image.new("RGB", (2, 6), "#64acc9")
    first.putpixel((0, 3), (92, 156, 184))
    second = first.copy()
    second.putpixel((0, 3), (210, 107, 49))
    frames = [frame.resize((8, 24), Image.Resampling.NEAREST) for frame in (first, second)]
    frames[0].save(src, save_all=True, append_images=frames[1:], duration=[60, 90], loop=0)
    regions.write_text(json.dumps({"thin": {"crop": [0, 0, 8, 24], "native_size": [2, 6]}}))

    result = _run(src, output, "--frame", 0, "--regions", regions)
    assert result.returncode == 0, result.stderr
    with Image.open(output / "thin.png") as cleaned:
        assert cleaned.getpixel((0, 3)) == (92, 156, 184, 255)
        assert cleaned.getpixel((1, 3)) == (0, 0, 0, 0)
    report = json.loads(result.stdout)["outputs"]["thin"]["cleanup"]
    assert report["matte_cleanup"] == "exact_grid_color"
    assert report["cleared_pixels"] == 176


def test_compare_matte_exposes_lost_detail_without_replacing_the_repair(tmp_path):
    src, regions = tmp_path / "sheet.gif", tmp_path / "regions.json"
    first = Image.new("RGB", (16, 12), "#64acc9")
    first.paste("#d26b31", (3, 2, 9, 9))
    first.putpixel((13, 3), (79, 156, 182))
    first.putpixel((12, 8), (88, 156, 189))
    second = first.copy()
    second.putpixel((6, 4), (245, 120, 68))
    frames = [frame.resize((96, 72), Image.Resampling.BILINEAR) for frame in (first, second)]
    frames[0].save(src, save_all=True, append_images=frames[1:], duration=[60, 90], loop=0)
    original = src.read_bytes()
    region = {"crop": [0, 0, 96, 72], "native_size": [16, 12]}
    regions.write_text(json.dumps({"piece": region, "piece-changes": region}))
    standard, reviewed = tmp_path / "standard", tmp_path / "reviewed"

    first_result = _run(src, standard, "--frame", 0, "--regions", regions)
    assert first_result.returncode == 0, first_result.stderr
    assert not (standard / "_matte_review").exists()
    result = _run(src, reviewed, "--frame", 0, "--regions", regions, "--compare-matte")
    assert result.returncode == 0, result.stderr
    outputs = json.loads(result.stdout)["outputs"]
    for name, item in outputs.items():
        cmp = item["matte_comparison"]
        assert cmp["status"] == "review_required"
        assert cmp["pixels_with_more_alpha"] >= 2
        assert [13, 3] in cmp["outside_outline_samples"]
        assert [12, 8] in cmp["outside_outline_samples"]
        assert cmp["candidate"] == f"_matte_review/{name}/candidate.png"
        assert cmp["sheet"] == f"_matte_review/{name}/changes.png"
        assert (reviewed / item["file"]).read_bytes() == (standard / item["file"]).read_bytes()
        with Image.open(reviewed / item["file"]) as baseline, Image.open(reviewed / cmp["candidate"]) as variant:
            assert baseline.size == variant.size == (16, 12)
            assert baseline.getpixel((13, 3))[3] == 0
            assert variant.getpixel((13, 3))[3] == 255
        with Image.open(reviewed / cmp["sheet"]) as sheet:
            assert sheet.width > 3 * 16
    assert src.read_bytes() == original


def test_compare_matte_does_not_duplicate_exact_or_accept_stills(tmp_path):
    src, regions, output = (tmp_path / n for n in ("sheet.gif", "regions.json", "repaired"))
    first = Image.new("RGB", (4, 5), "#64acc9")
    first.putpixel((1, 2), (210, 107, 49))
    second = first.copy()
    second.putpixel((1, 2), (245, 120, 68))
    frames = [i.resize((16, 20), Image.Resampling.NEAREST) for i in (first, second)]
    frames[0].save(src, save_all=True, append_images=frames[1:], duration=[60, 90], loop=0)
    regions.write_text(json.dumps({"piece": {"crop": [0, 0, 16, 20], "native_size": [4, 5]}}))
    result = _run(src, output, "--frame", 0, "--regions", regions, "--compare-matte")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["outputs"]["piece"]["matte_comparison"] == {"status": "already_exact"}
    assert not (output / "_matte_review").exists()
    still = tmp_path / "still.png"
    frames[0].save(still)
    invalid = _run(still, tmp_path / "invalid", "--native-size", 4, 5, "--compare-matte")
    assert invalid.returncode != 0 and "--compare-matte requires an animated GIF" in invalid.stderr
    assert not (tmp_path / "invalid").exists()


def test_restore_matte_cells_copies_only_selected_pixels(tmp_path):
    src, regions = tmp_path / "sheet.gif", tmp_path / "regions.json"
    first = Image.new("RGB", (16, 12), "#64acc9")
    first.paste("#d26b31", (3, 2, 9, 9))
    cells = [[13, 3], [12, 8]]
    for at in cells:
        first.putpixel(tuple(at), (79, 156, 182))
    second = first.copy()
    second.putpixel((6, 4), (245, 120, 68))
    frames = [frame.resize((96, 72), Image.Resampling.BILINEAR) for frame in (first, second)]
    frames[0].save(src, save_all=True, append_images=frames[1:], duration=[60, 90], loop=0)
    original = src.read_bytes()

    def run_selection(output, points, *options):
        regions.write_text(json.dumps({"piece": {
            "crop": [0, 0, 96, 72], "native_size": [16, 12], "restore_matte_cells": points,
        }}))
        return _run(src, output, "--frame", 0, "--regions", regions, *options)

    output = tmp_path / "reviewed"
    result = run_selection(output, cells, "--compare-matte")
    assert result.returncode == 0, result.stderr
    comparison = json.loads(result.stdout)["outputs"]["piece"]["matte_comparison"]
    assert comparison["restoration"]["cells"] == cells
    assert comparison["restoration"]["changed_pixels"] == 2
    assert (output / comparison["restoration"]["sheet"]).is_file()
    with (Image.open(output / "piece.png") as baseline,
          Image.open(output / comparison["candidate"]) as candidate,
          Image.open(output / comparison["restoration"]["file"]) as selected):
        assert baseline.size == selected.size == (16, 12)
        diff = {(x, y) for y in range(12) for x in range(16)
                if baseline.getpixel((x, y)) != selected.getpixel((x, y))}
        assert diff == set(map(tuple, cells))
        assert all(selected.getpixel(at) == candidate.getpixel(at) and selected.getpixel(at)[3] == 255
                   for at in diff)
    assert src.read_bytes() == original

    failures = [
        (cells, (), "requires --compare-matte"),
        ([[16, 3]], ("--compare-matte",), "fit the native grid"),
        ([cells[0], cells[0]], ("--compare-matte",), "duplicate"),
        ([[6, 4]], ("--compare-matte",), "must be transparent"),
        ([[0, 0]], ("--compare-matte",), "and opaque"),
    ]
    for i, (coords, flags, message) in enumerate(failures):
        invalid = tmp_path / f"invalid-{i}"
        result = run_selection(invalid, coords, *flags)
        assert result.returncode != 0 and message in result.stderr
        assert not invalid.exists()


def test_review_grid_shows_fractional_cuts_without_changing_repair(tmp_path):
    src, regions = tmp_path / "source.gif", tmp_path / "regions.json"
    first = Image.new("RGB", (12, 10), "#64acc9")
    first.paste("#d26b31", (3, 2, 9, 8))
    second = first.copy()
    second.putpixel((5, 5), (219, 84, 41))
    frames = [frame.resize((77, 61), Image.Resampling.BILINEAR) for frame in (first, second)]
    frames[0].save(src, save_all=True, append_images=frames[1:], duration=[60, 90], loop=0)
    original = src.read_bytes()
    regions.write_text(json.dumps({"piece": {"crop": [0, 0, 77, 61], "native_size": [12, 10]}}))
    standard, review = tmp_path / "standard", tmp_path / "review"
    assert _run(src, standard, "--frame", 1, "--regions", regions).returncode == 0
    result = _run(src, review, "--frame", 1, "--regions", regions, "--review-grid")
    assert result.returncode == 0, result.stderr
    item = json.loads(result.stdout)["outputs"]["piece"]["geometry_review"]
    assert item["status"] == "review_required" and item["source_frame"] == 1
    assert item["source_size"] == [77, 61] and item["native_size"] == [12, 10]
    assert item["step"] == [6.4167, 6.1] and item["offset"] == [0, 0]
    with Image.open(review / item["overlay"]) as overlay, Image.open(src) as gif:
        gif.seek(1)
        frame = gif.convert("RGB")
        assert overlay.size == frame.size
        assert overlay.getpixel((13, 3)) != frame.getpixel((13, 3))
        assert overlay.getpixel((12, 3)) == frame.getpixel((12, 3))
    with Image.open(review / item["comparison"]) as sheet:
        assert sheet.width >= 3 * 12 * item["display_zoom"]
    assert (review / "piece.png").read_bytes() == (standard / "piece.png").read_bytes()
    assert src.read_bytes() == original


def test_review_grid_distinguishes_crop_edge_from_source_edge(tmp_path):
    src, regions, out = (tmp_path / n for n in ("sheet.gif", "regions.json", "review"))
    first = Image.new("RGB", (24, 16), "#64acc9")
    first.paste("#d26b31", (0, 5, 4, 9))
    first.paste("#b85458", (12, 6, 18, 10))
    second = first.copy()
    second.putpixel((13, 7), (243, 100, 100))
    frames = [i.resize((96, 64), Image.Resampling.NEAREST) for i in (first, second)]
    frames[0].save(src, save_all=True, append_images=frames[1:], duration=[50, 80], loop=0)
    regions.write_text(json.dumps({
        "source-limit": {"crop": [0, 0, 32, 64], "native_size": [8, 16]},
        "tight": {"crop": [20, 0, 40, 64], "native_size": [10, 16]},
        "safe": {"crop": [40, 0, 40, 64], "native_size": [10, 16]},
    }))
    result = _run(src, out, "--frame", 0, "--regions", regions, "--review-grid")
    assert result.returncode == 0, result.stderr
    outputs = json.loads(result.stdout)["outputs"]
    source = outputs["source-limit"]["geometry_review"]["crop_edge_review"]
    tight = outputs["tight"]["geometry_review"]["crop_edge_review"]
    assert source["sides"] == {"left": {"visible_cells": 4, "spans": [[5, 9]], "at_source_edge": True}}
    assert "uncropped source" in source["next_step"]
    assert tight["sides"] == {"right": {"visible_cells": 4, "spans": [[6, 10]], "at_source_edge": False}}
    assert "wider crop" in tight["next_step"]
    assert "crop_edge_review" not in outputs["safe"]["geometry_review"]
    with Image.open(out / outputs["tight"]["geometry_review"]["comparison"]) as preview:
        assert preview.getpixel((238, 82)) == (255, 189, 114)  # Right-side marker, above the legend.
