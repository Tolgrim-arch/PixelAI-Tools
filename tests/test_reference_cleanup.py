"""Reference workflow: explicit evidence, safe cropping and palette-only cleanup."""

import json
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageFilter
import pytest

from pixelai.grid_detect import GridDetectionResult
from pixelai.normalize_cli import _grid_step_options, _reference_hold
from pixelai.reference_palette import parse_inline_palette, read_palette
from tests.test_grid_detect import _make_synthetic_pixel_art

ROOT = Path(__file__).resolve().parents[1]


def test_repair_palette_accepts_256_colors_and_rejects_257(tmp_path):
    colors = [f"#{i:02x}1020" for i in range(256)]
    palette_file = tmp_path / "palette.json"
    palette_file.write_text(json.dumps(colors), encoding="utf-8")
    assert len(read_palette(palette_file)) == 256
    assert len(parse_inline_palette(",".join(colors))) == 256
    with pytest.raises(ValueError, match="1 to 256"):
        parse_inline_palette(",".join(colors + ["#101021"]))

    source = tmp_path / "source.png"
    output = tmp_path / "output.png"
    image = Image.new("RGBA", (16, 16))
    image.putdata([(i, 16, 32, 96 if i == 0 else 255) for i in range(256)])
    image.save(source)
    result = _cli("normalize", source, "--keep-grid", "--palette-file", palette_file,
                  "-o", output, "--json")
    assert result.returncode == 0, result.stderr
    with Image.open(output) as repaired:
        assert repaired.tobytes() == image.tobytes()

    reduced = _cli("normalize", source, "--keep-grid", "--output-colors", 256,
                   "-o", tmp_path / "reduced.png", "--json")
    assert reduced.returncode == 0, reduced.stderr


def test_reference_palette_retains_small_blue_and_gold_accents(tmp_path):
    source, output = (tmp_path / name for name in ("source.png", "repaired.png"))
    image = Image.new("RGBA", (32, 32), (18, 8, 25, 0))
    for y in range(2, 30):
        pink = (180 + y * 2, 55 + y * 3, 115 + y * 2, 255)
        for x in range(2, 30):
            image.putpixel((x, y), pink)
    for y in range(10, 12):
        for x in range(10, 12):
            image.putpixel((x, y), (50, 120, 230, 255))
        for x in range(20, 22):
            image.putpixel((x, y), (240, 180, 40, 255))
    image.save(source)

    result = _cli("normalize", source, "--reference", "--keep-grid", "--output-colors", 16,
                  "-o", output, "--json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["palette_cleanup"]["method"] == "coverage"
    assert report["palette_cleanup"]["after"] <= 16
    with Image.open(output) as repaired:
        blue = repaired.getpixel((10, 10))
        gold = repaired.getpixel((20, 10))
        assert blue[2] > blue[0] * 1.2 and blue[2] > blue[1] * 1.08
        assert gold[0] > gold[1] * 1.05 and gold[1] > gold[2] * 1.25
        assert repaired.getchannel("A").tobytes() == image.getchannel("A").tobytes()

    legacy = _cli("normalize", source, "--reference", "--keep-grid", "--output-colors", 16,
                  "--palette-method", "median", "--json")
    assert legacy.returncode == 0, legacy.stderr
    assert json.loads(legacy.stdout)["palette_cleanup"]["method"] == "median"


def _cli(*args):
    return subprocess.run([sys.executable, "-m", "pixelai", *map(str, args)],
                          cwd=ROOT, capture_output=True, text=True, timeout=20)


def test_reference_recovers_a_clear_grid(tmp_path):
    source, output = (tmp_path / name for name in ("enlarged.png", "clean.png"))
    native = _make_synthetic_pixel_art(24, 24, seed=11)
    native.resize((144, 144), Image.Resampling.NEAREST).save(source)
    result = _cli("normalize", source, "--reference", "--output-colors", 12, "-o", output, "--json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["grid_decision"] == "estimate" and report["output_size"] == [24, 24]
    assert report["palette_cleanup"]["after"] <= 12


def test_reference_holds_uncertain_jpeg_and_shares_its_candidate(tmp_path):
    source, output, overlay = (tmp_path / name for name in ("uniform.jpg", "clean.png", "grid.png"))
    Image.new("RGB", (88, 72), "#427263").save(source)
    result = _cli("normalize", source, "--reference", "--output-colors", 4,
                  "-o", output, "--overlay", overlay, "--json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["grid_decision"] == "kept" and report["output_size"] == [88, 72]
    assert report["confidence"] == "unverified"
    assert report["candidate_grid"] and report["grid_hold_reason"]
    assert isinstance(report["grid_step_options"], list)
    assert not report["overlay_marked"]


def test_uncertain_grid_offers_unverified_harmonics_for_review():
    candidate = GridDetectionResult(11.75, 11.74, 75, 98, 4.9, 4.9, "arbitrated", "medium")
    options = _grid_step_options(candidate, (880, 1150))
    assert [item["native_size"] for item in options] == [[150, 196], [75, 98], [37, 49]]
    assert all(item["verified"] is False for item in options)
    rectangular = GridDetectionResult(8, 16, 110, 72, 0, 0, "arbitrated", "medium")
    assert _grid_step_options(rectangular, (880, 1150)) == []


def test_reference_distinguishes_jpeg_block_period_from_png():
    proposal = GridDetectionResult(8.0, 8.0, 16, 16, 0, 0, "fast", "high")
    assert _reference_hold(proposal, "JPEG") == "possible_jpeg_block_period"
    assert _reference_hold(proposal, "PNG") is None


def test_manual_grid_with_fixed_palette_after_blur_and_jpeg(tmp_path):
    source, output, palette, exported = (
        tmp_path / n for n in ("compressed.jpg", "clean.png", "in.json", "out.json")
    )
    base = Image.new("RGB", (12, 8), "#ecebdf")
    for y in range(8):
        for x in range(12):
            if 2 <= x < 10 and 2 <= y < 6:
                base.putpixel((x,y), (193, 97, 69) if x < 6 else (49, 116, 105))
    up = base.resize((72, 48), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(.55))
    canvas = Image.new("RGB", (94, 66), "black")
    canvas.paste(up, (10, 8))
    canvas.save(source, quality=73)
    palette.write_text(json.dumps({"palette":["#ecebdf","#c16145","#317469"]}), encoding="utf-8")
    before = source.read_bytes()
    result = _cli("normalize", source, "--reference", "--crop", 10, 8, 72, 48, "--native-size", 12, 8,
                  "--palette-file", palette, "--extract-palette", exported, "-o", output, "--json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["source_size"] == [94, 66] and report["working_size"] == [72, 48]
    assert report["grid_decision"] == "manual" and report["output_size"] == [12, 8]
    assert report["palette_cleanup"]["before"] > report["palette_cleanup"]["after"] == 3
    assert set(json.loads(exported.read_text())["palette"]) == {"#ecebdf", "#c16145", "#317469"}
    with Image.open(output) as clean:
        matches = sum(base.getpixel((x,y)) == clean.getpixel((x,y))[:3] for y in range(8) for x in range(12))
        assert matches >= 92
    assert source.read_bytes() == before


def test_inline_palette_in_batch_preserves_alpha(tmp_path):
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    for name in ("one.png", "two.png"):
        image = Image.new("RGBA", (2, 1))
        image.putdata([(231, 30, 42, 255), (45, 80, 92, 96)])
        image.save(inputs / name)
    outputs = tmp_path / "outputs"
    result = _cli("normalize", inputs, "--keep-grid", "--palette-colors", "#ff0000, 0000ff",
                  "--denoise", 0, "-o", outputs, "--json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["count"] == 2
    for name in ("one_native.png", "two_native.png"):
        with Image.open(outputs / name) as output:
            assert [output.getpixel((x, 0))[3] for x in range(2)] == [255, 96]
            assert {output.getpixel((x, 0))[:3] for x in range(2)} <= {(255, 0, 0), (0, 0, 255)}


def test_inline_palette_rejects_invalid_colors(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (2, 2), "red").save(source)
    result = _cli("normalize", source, "--keep-grid", "--palette-colors", "ff0000,broken")
    assert result.returncode != 0
    assert "--palette-colors needs" in result.stderr


@pytest.mark.parametrize("mode", ["reduce", "fixed"])
def test_palette_only_preserves_partial_alpha_and_ignores_hidden_rgb(tmp_path, mode):
    source, output, palette = (tmp_path / n for n in ("original.png", "clean.png", "palette.json"))
    image = Image.new("RGBA", (6, 1))
    image.putdata([(11,3,46,0), (80,82,90,64), (85,86,93,128),
                   (243,200,120,210), (245,200,122,255), (255,43,0,0)])
    image.save(source)
    palette.write_text('["#555960","#f6c980"]', encoding="utf-8")
    opts = ("--output-colors", 2) if mode == "reduce" else ("--palette-file", palette)
    result = _cli("normalize", source, "--reference", "--keep-grid", *opts, "-o", output, "--json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["palette_cleanup"]["before"] == 4
    assert report["palette_cleanup"]["after"] == 2
    with Image.open(output) as final:
        assert final.getchannel("A").tobytes() == image.getchannel("A").tobytes()


def test_reference_does_not_overwrite_sources_or_use_bad_crop(tmp_path):
    src = tmp_path / "input.png"
    Image.new("RGB", (20, 16), "brown").save(src)
    before = src.read_bytes()
    collision = _cli("normalize", src, "--reference", "--keep-grid", "-o", src, "--json")
    assert collision.returncode == 1 and "overwrite" in collision.stderr
    outside = _cli("normalize", src, "--reference", "--crop", 5, 5, 20, 20, "--json")
    assert outside.returncode == 1 and "inside the input image" in outside.stderr
    assert src.read_bytes() == before
