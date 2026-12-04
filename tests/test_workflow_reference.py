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


def test_reserve_background_keeps_pigment_budget_and_isolates_connected_pixels(tmp_path):
    from PIL import ImageDraw

    source, output = tmp_path / "mottled.png", tmp_path / "review"
    background = "#949398"
    swatches = ["#713a21", "#bc874a", "#e0a95c", "#9a999e"]
    native = Image.new("RGBA", (32, 24), background)
    for y in range(24):
        for x in range(32):
            v = (x * 3 + y * 2) % 9 - 4
            native.putpixel((x, y), (148+v, 147+v, 152+v, 255))
    draw = ImageDraw.Draw(native)
    draw.rectangle((8, 6, 23, 17), fill=swatches[0])
    draw.rectangle((9, 7, 21, 14), fill=swatches[1])
    draw.rectangle((9, 7, 16, 9), fill=swatches[2])
    draw.point((14, 11), fill=swatches[3])  # Close to backdrop, but enclosed.
    draw.point((19, 13), fill=(188, 135, 74, 96))
    draw.point((20, 14), fill=(123, 42, 55, 0))
    native.save(source)

    result = _run(source, output, "--reserve-background", "--output-colors", 5, "--keep-grid")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    metrics = report["normalize"]["palette_cleanup"]
    assert metrics["before"] > 5 and metrics["after"] == 5
    assert metrics["background"] == {
        "status": "applied", "color": background, "pixels": 32*24-16*12, "other_color_limit": 4,
    }
    assert report["files"]["background"] == "background.png"
    assert report["files"]["background_review"] == "background-review.png"
    assert "background-review.png" in report["next_step"]
    panel = report["review_panels"]["background"]
    assert panel["base"] == "source"
    with Image.open(output / "background-review.png") as marked, Image.open(output / "review.png") as sheet:
        assert marked.size == native.size
        assert marked.getpixel((0, 0)) != native.getpixel((0, 0))
        assert marked.getpixel((14, 11)) == native.getpixel((14, 11))
        assert marked.getchannel("A").tobytes() == native.getchannel("A").tobytes()
        factor = int(panel["scale"][:-1])
        x, y, w, h = panel["rect"]
        assert (w, h) == (32 * factor, 24 * factor)
        expected = Image.new("RGBA", (w, h), "#22242e")
        expected.alpha_composite(marked.resize((w, h), Image.Resampling.NEAREST))
        assert sheet.crop((x, y, x+w, y+h)).tobytes() == expected.tobytes()
    assert set(json.loads((output / "palette.json").read_text())["colors"]) == {background, *swatches}
    with Image.open(output / "background.png") as mask, Image.open(output / "cleaned.png") as clean:
        assert mask.mode == "L" and clean.size == mask.size == native.size
        assert set(mask.tobytes()) == {0, 255}
        assert mask.getpixel((0, 0)) == 255 and mask.getpixel((14, 11)) == 0
        assert clean.getpixel((0, 0)) == (148, 147, 152, 255)
        for pos in [(14, 11), (19, 13), (20, 14)]:
            assert clean.getpixel(pos) == native.getpixel(pos)
        assert clean.getchannel("A").tobytes() == native.getchannel("A").tobytes()


def test_reserve_background_falls_back_without_all_four_sides(tmp_path):
    source, plain, reserved = (tmp_path / n for n in ("tile.png", "plain", "reserved"))
    noisy = Image.new("RGBA", (14, 10), "#aaaaaa")
    noisy.paste("#9d6528", (0, 0, 14, 1))  # Three matching sides are not enough.
    noisy.paste("#715240", (3, 3, 6, 5))
    noisy.save(source)
    for dest, flags in [(plain, ()), (reserved, ("--reserve-background", "--compare-background"))]:
        result = _run(source, dest, "--keep-grid", "--output-colors", 2, *flags)
        assert result.returncode == 0, result.stderr
    report = json.loads((reserved / "report.json").read_text())
    assert report["normalize"]["palette_cleanup"]["background"] == {"status": "uncertain_border"}
    assert "background" not in report["files"]
    assert not (reserved / "background.png").exists()
    assert not (reserved / "background-review.png").exists()
    assert "background" not in report["review_panels"]
    assert report["palette_comparison"] == {"status": "no_reserved_background"}
    assert "palette_comparison" not in report["files"]
    assert not (reserved / "cleaned-regular.png").exists()
    assert (plain / "cleaned.png").read_bytes() == (reserved / "cleaned.png").read_bytes()


def test_reserve_background_rejects_fixed_palette_and_reports_flat_crop(tmp_path):
    source, palette, failed, output = (tmp_path / n for n in ("flat.png", "known.json", "failed", "review"))
    Image.new("RGB", (12, 10), "#564231").save(source)
    palette.write_text('["#564231"]')
    result = _run(source, failed, "--reserve-background", "--palette-file", palette)
    assert result.returncode == 1 and "cannot be used with --palette-file" in result.stderr
    assert not failed.exists()
    result = _run(source, output, "--keep-grid", "--reserve-background", "--output-colors", 2)
    assert result.returncode == 0, result.stderr
    metrics = json.loads(result.stdout)["normalize"]["palette_cleanup"]
    assert metrics["background"] == {"status": "no_separate_subject"}
    assert metrics["after"] == 1
    assert not (output / "background.png").exists()


def test_reserve_background_runs_after_grid_reconstruction_at_minimum_budget(tmp_path):
    source, output = tmp_path / "scaled.png", tmp_path / "review"
    sprite = Image.new("RGBA", (10, 8), "#bfc3c8")
    sprite.paste("#c48541", (3, 2, 8, 6))
    sprite.resize((60, 48), Image.Resampling.NEAREST).save(source)
    result = _run(source, output, "--native-size", 10, 8, "--output-colors", 2, "--reserve-background")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "review_manual_grid"
    assert report["normalize"]["palette_cleanup"]["background"]["other_color_limit"] == 1
    assert report["files"]["grid"] == "grid.png"
    with Image.open(output / "cleaned.png") as clean, Image.open(output / "background.png") as mask:
        assert clean.size == mask.size == sprite.size
        assert clean.tobytes() == sprite.tobytes()
        assert mask.tobytes().count(255) == 60
        assert report["review_panels"]["background"]["base"] == "cleaned"
        with Image.open(output / "background-review.png") as marked:
            assert marked.size == sprite.size
            assert marked.getpixel((0, 0)) != clean.getpixel((0, 0))
            assert marked.getpixel((4, 3)) == clean.getpixel((4, 3))


def test_compare_background_uses_same_processed_grid_and_color_limit(tmp_path):
    source, standard, comparison, failed = (tmp_path / n for n in ("image.png", "regular", "comparison", "failed"))
    native = Image.new("RGB", (16, 12))
    for y in range(12):
        for x in range(16):
            n = (x + 2 * y) % 7
            native.putpixel((x, y), (144+n, 143+n, 148+n))
    native.paste("#694324", (4, 3, 12, 9))
    native.paste("#e5b26e", (5, 4, 11, 6))
    native.resize((80, 60), Image.Resampling.NEAREST).save(source)
    options = ("--native-size", 16, 12, "--output-colors", 3)
    invalid = _run(source, failed, *options, "--compare-background")
    assert invalid.returncode != 0 and "requires --reserve-background" in invalid.stderr
    assert not failed.exists()
    assert _run(source, standard, *options).returncode == 0
    result = _run(source, comparison, *options, "--reserve-background", "--compare-background")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "review_manual_grid"
    assert report["files"]["palette_comparison"] == "palette-comparison.png"
    assert report["files"]["regular_palette_image"] == "cleaned-regular.png"
    assert report["palette_comparison"]["status"] == "compared"
    assert report["palette_comparison"]["reserved"] == {"outside_mask": 2, "inside_mask": 1, "total": 3}
    assert report["palette_comparison"]["regular"]["total"] <= 3
    assert (standard / "cleaned.png").read_bytes() == (comparison / "cleaned-regular.png").read_bytes()
    with Image.open(comparison / "palette-comparison.png") as sheet:
        assert sheet.width > 2 * native.width


def test_workflow_pixel_repair_is_separate_and_requires_a_grid(tmp_path):
    source, held, repaired = (tmp_path / n for n in ("small.png", "unconfirmed", "repaired"))
    im = Image.new("RGBA", (12, 10), "#925a34")
    im.putpixel((6, 5), (159, 104, 64, 255))
    im.save(source)
    original = source.read_bytes()
    result = _run(source, held, "--keep-grid", "--repair-pixels", "--output-colors", 3)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["pixel_repair"]["status"] == "grid_not_confirmed"
    assert not (held / "repaired.png").exists()
    result = _run(source, repaired, "--native-size", 12, 10, "--repair-pixels", "--output-colors", 3)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["pixel_repair"]["status"] == "review_required"
    assert report["pixel_repair"]["changed_pixels"] == 1
    assert report["pixel_repair"]["examples"][0]["at"] == [6, 5]
    assert report["files"]["repair_review"] == "repair-review.png"
    assert report["artistic_approval"] is False
    with Image.open(repaired / "cleaned.png") as baseline, Image.open(repaired / "repaired.png") as candidate:
        assert baseline.tobytes() == im.tobytes()
        assert candidate.getpixel((6, 5)) == (146, 90, 52, 255)
        assert candidate.getchannel("A").tobytes() == baseline.getchannel("A").tobytes()
    assert source.read_bytes() == original


def test_sprite_extraction_uses_only_the_reserved_mask_and_preserves_canvas(tmp_path):
    source, output, skipped, failed = (tmp_path / n for n in ("input.png", "review", "skipped", "failed"))
    native = Image.new("RGBA", (20, 16), "#888888")
    native.paste("#bc8040", (5, 4, 15, 12))
    native.putpixel((8, 8), (136, 136, 136, 255))  # Same as backdrop, not connected.
    native.putpixel((9, 8), (188, 128, 64, 96))  # Partial alpha is not made binary.
    native.save(source)
    options = ("--output-colors", 4, "--extract-sprite")
    bad = _run(source, failed, "--native-size", 20, 16, *options)
    assert bad.returncode != 0 and "requires --reserve-background" in bad.stderr
    assert not failed.exists()
    held = _run(source, skipped, "--keep-grid", "--reserve-background", *options)
    assert held.returncode == 0, held.stderr
    assert json.loads(held.stdout)["sprite_extraction"]["status"] == "grid_not_confirmed"
    assert not (skipped / "sprite.png").exists()

    result = _run(source, output, "--native-size", 20, 16, "--reserve-background", *options)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["sprite_extraction"] == {
        "status": "review_required", "cleared_pixels": 240, "base": "cleaned.png",
    }
    assert report["files"]["sprite_review"] == "sprite-review.png"
    assert report["artistic_approval"] is False
    with Image.open(output / "cleaned.png") as clean, Image.open(output / "sprite.png") as sprite:
        assert clean.size == sprite.size == native.size
        assert clean.getpixel((0, 0))[3] == 255
        assert sprite.getpixel((0, 0)) == (0, 0, 0, 0)
        assert sprite.crop((5, 4, 15, 12)).tobytes() == clean.crop((5, 4, 15, 12)).tobytes()
        assert sprite.getpixel((8, 8)) == (136, 136, 136, 255)
        assert sprite.getpixel((9, 8))[3] == 96
    with Image.open(output / "sprite-review.png") as sheet:
        assert sheet.getpixel((14, 39))[:3] == (238, 234, 221)
        assert sheet.getpixel((278, 39))[:3] == (20, 27, 38)


def test_sprite_extraction_skips_ambiguous_matte(tmp_path):
    source, output = tmp_path / "image.png", tmp_path / "review"
    native = Image.new("RGB", (12, 10), "#806050")
    native.paste("#000000", (0, 0, 12, 1))
    native.save(source)
    result = _run(source, output, "--native-size", 12, 10, "--reserve-background", "--extract-sprite")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["sprite_extraction"] == {"status": "no_reserved_background"}
    assert not (output / "sprite.png").exists()
    assert "sprite_review" not in report["files"]


def test_transparent_sprite_keeps_repair_as_a_separate_unapproved_variant(tmp_path):
    source, output = tmp_path / "input.png", tmp_path / "review"
    native = Image.new("RGBA", (18, 16), "#888888")
    native.paste("#bc8040", (5, 4, 14, 12))
    native.putpixel((9, 8), (200, 132, 72, 255))
    native.save(source)
    result = _run(source, output, "--native-size", 18, 16, "--reserve-background",
                  "--extract-sprite", "--repair-pixels", "--output-colors", 4)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["artistic_approval"] is False
    assert report["pixel_repair"]["changed_pixels"] == 1
    assert report["sprite_extraction"]["base"] == "cleaned.png"
    assert report["sprite_extraction"]["repaired_variant"]["base"] == "repaired.png"
    assert report["files"]["repaired_sprite_review"] == "sprite-repaired-review.png"
    with Image.open(output / "sprite.png") as original, Image.open(output / "sprite-repaired.png") as variant:
        assert original.getchannel("A").tobytes() == variant.getchannel("A").tobytes()
        assert variant.getpixel((0, 0)) == (0, 0, 0, 0)
        assert original.getpixel((9, 8)) == (200, 132, 72, 255)
        assert variant.getpixel((9, 8)) == (188, 128, 64, 255)
        changed = sum(original.getpixel((x, y)) != variant.getpixel((x, y)) for x in range(18) for y in range(16))
        assert changed == 1


def test_reference_grid_gate_rejects_palette_only_output(tmp_path):
    source, rejected = tmp_path / "flat.jpg", tmp_path / "unresolved"
    Image.new("RGB", (60, 48), "#ac8890").save(source)
    result = _run(source, rejected, "--require-reconstructed-grid")
    assert result.returncode != 0 and "no smaller grid was reconstructed" in result.stderr
    assert not rejected.exists()
