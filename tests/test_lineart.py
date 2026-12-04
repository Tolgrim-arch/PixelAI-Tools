"""Lineart contracts: opt-in corner cleanup before raster writes."""
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image
import pytest

from pixelai.canvas import Canvas
from pixelai.lineart import thin_corners


INK = (30, 60, 90, 255)
PAPER = (150, 175, 125, 255)
ROOT = Path(__file__).resolve().parents[1]


def cli(*args):
    return subprocess.run([sys.executable, "-m", "pixelai", *map(str, args)], capture_output=True, text=True)


def occupied(canvas):
    return {(i % canvas.width, i // canvas.width) for i, p in enumerate(canvas.pixels) if p[3]}


def test_ordered_stroke_keeps_endpoints_diagonals_and_intentional_corner():
    points = [(1, 1), (4, 1), (4, 4), (6, 6)]
    raw, clean, pinned = (Canvas(8, 8) for _ in range(3))
    raw.draw_stroke(points, INK, pixel_perfect=False)
    clean.draw_stroke(points, INK)
    pinned.draw_stroke(points, INK, keep={(4, 1)})
    assert occupied(raw) - occupied(clean) == {(4, 1)}
    assert not occupied(clean) - occupied(raw)
    assert {(1, 1), (4, 4), (5, 5), (6, 6)} <= occupied(clean)
    assert occupied(pinned) == occupied(raw)


def test_closed_stroke_thins_the_join_and_keeps_a_marked_vertex():
    canvas = Canvas(8, 8)
    points = [(1, 1), (5, 1), (5, 5), (1, 5)]
    canvas.draw_stroke(points, INK, closed=True, keep={(5, 1)})
    assert not ({(1, 1), (5, 5), (1, 5)} & occupied(canvas))
    assert {(1, 2), (2, 1), (5, 1)} <= occupied(canvas)
    assert len(occupied(canvas)) == 13
    copy = Canvas(8, 8)
    copy.draw_stroke([*points, points[0]], INK, closed=True, keep={(5, 1)})
    assert copy.pixels == canvas.pixels


def test_thinning_keeps_retraced_points_and_junctions():
    path = [(0, 1), (1, 1), (1, 2), (2, 2), (2, 1), (3, 1), (3, 0), (2, 0), (2, 1)]
    result = thin_corners(path)
    assert (1, 1) in result and result.count((2, 1)) == 2
    assert result[0] == path[0] and result[-1] == path[-1]


def test_skipped_corner_preserves_prior_paint_and_clipping_preserves_contact():
    points = [(1, 1), (2, 1), (2, 2)]
    canvas = Canvas(4, 4, PAPER)
    canvas.draw_stroke(points, INK)
    assert canvas.get_pixel(2, 1) == PAPER
    assert canvas.get_pixel(1, 1) == canvas.get_pixel(2, 2) == INK
    clipped = Canvas(4, 4)
    for point in points[:2]:
        clipped.set_pixel(*point, PAPER)
    clipped.clip_to_opaque = True
    clipped.draw_stroke(points, INK)
    assert clipped.get_pixel(2, 1) == INK  # diagonal neighbor cannot be drawn
    assert clipped.get_pixel(2, 2)[3] == 0


def test_bezier_flag_avoids_doubled_corners_without_rewriting_legacy_curve():
    controls = [(2, 9), (9, 1), (16, 9)]
    raw, clean = Canvas(20, 12), Canvas(20, 12)
    raw.draw_bezier(controls, INK)
    clean.draw_bezier(controls, INK, pixel_perfect=True)
    assert occupied(clean) < occupied(raw)
    assert {controls[0], controls[-1]} <= occupied(clean)


@pytest.mark.parametrize("op,message", [
    ({"op":"stroke","points":[[2, 2.5]],"color":"#772245"}, "integer"),
    ({"op":"stroke","points":[[2, 2]],"closed":True,"color":"#772245"}, "three distinct"),
    ({"op":"stroke","points":[[2, 2],[3, 3]],"keep":[2],"color":"#772245"}, "zero-based"),
    ({"op":"stroke","points":[[2, 2],[3, 3]],"pixel_perfect":"false","color":"#772245"}, "booleans"),
    ({"op":"bezier","points":[[2, 2],[3, 3]],"thickness":2,"pixel_perfect":True,"color":"#772245"}, "thickness 1"),
])
def test_validate_rejects_malformed_lineart_options(tmp_path, op, message):
    recipe = tmp_path / "invalid.json"
    recipe.write_text(json.dumps({"width": 8, "height": 8, "style": "lineless", "ops": [op]}))
    r = cli("validate", recipe)
    assert r.returncode != 0 and message in (r.stdout + r.stderr)


def test_review_and_render_lineart_study(tmp_path):
    folder = ROOT / "samples" / "estudio-lineart"
    clean, raw = folder / "hoja-limpio.json", folder / "hoja-bruto.json"
    preview = cli("workflow", "preview", clean, "--fresh", "--against", raw, "-o", tmp_path / "sheet.png")
    assert preview.returncode == 0, preview.stderr
    report = json.loads(preview.stdout)
    assert report["comparisons"][0]["changed_silhouette_pixels"] == 16
    assert not report["approved"]
    for variant in (clean, raw):
        result = cli("render", variant, "--fresh", "-o", tmp_path / (variant.stem + ".png"))
        assert result.returncode == 0, result.stderr
    with Image.open(tmp_path / "hoja-limpio.png") as a, Image.open(tmp_path / "hoja-bruto.png") as b:
        assert a.getpixel((38, 8)) == b.getpixel((38, 8)) == (84, 130, 119, 255)
        assert a.getpixel((14, 8)) == b.getpixel((14, 8)) == (206, 170, 118, 255)


def test_stable_closed_paths_match_under_reversal_rotation_and_repeated_points():
    from pixelai.lineart import stable_path

    path = [(1, 1), (4, 1), (4, 4), (1, 4), (1, 1), (2, 3), (1, 5)]
    baseline = stable_path(path, closed=True)
    for reverse in (False, True):
        points = path[::-1] if reverse else path
        for start in range(len(path)):
            rotated = points[start:] + points[:start]
            assert stable_path(rotated, closed=True) == baseline
            assert stable_path([*rotated, rotated[0]], closed=True) == baseline


def test_stable_rotation_matches_small_exhaustive_reference():
    from itertools import product
    from pixelai.lineart import _least_rotation

    for length in range(1, 7):
        for pattern in product(range(3), repeat=length):
            path = list(pattern)
            assert _least_rotation(path) == min(path[n:] + path[:n] for n in range(length))


def test_reversed_open_stroke_has_same_raw_and_clean_raster_in_stable_mode():
    points = [(1, 1), (5, 3), (5, 6), (11, 9), (15, 11)]
    raw, clean, reverse_raw, reverse_clean = (Canvas(18, 16) for _ in range(4))
    raw.draw_stroke(points, INK, stable=True, pixel_perfect=False)
    reverse_raw.draw_stroke(points[::-1], INK, stable=True, pixel_perfect=False)
    clean.draw_stroke(points, INK, stable=True)
    reverse_clean.draw_stroke(points[::-1], INK, stable=True)
    assert raw.pixels == reverse_raw.pixels
    assert clean.pixels == reverse_clean.pixels
    assert occupied(clean) < occupied(raw)


def test_reversed_bezier_is_stable_and_thinned_pixels_are_subset_of_raw():
    controls = [(2, 17), (13, 2), (20, 18), (27, 10)]
    raw, clean, reversed_ = (Canvas(35, 26) for _ in range(3))
    raw.draw_bezier(controls, INK, stable=True)
    clean.draw_bezier(controls, INK, stable=True, pixel_perfect=True)
    reversed_.draw_bezier(controls[::-1], INK, stable=True, pixel_perfect=True)
    assert clean.pixels == reversed_.pixels
    assert occupied(clean) < occupied(raw)


def test_cli_renders_reordered_leaf_identically_with_stable_strokes(tmp_path):
    sample = ROOT / "samples" / "estudio-lineart" / "hoja-limpio.json"
    variants = []
    for reverse in (False, True):
        spec = json.loads(sample.read_text())
        for op in spec["ops"]:
            op["stable"] = True
            if reverse:
                points = op["points"]
                keep = [points[i] for i in op.get("keep", [])]
                points = points[::-1]
                if op.get("closed"):
                    points = points[4:] + points[:4]
                op["points"] = points
                if "keep" in op:
                    op["keep"] = [points.index(p) for p in keep]
        path = tmp_path / f"{reverse}.json"
        path.write_text(json.dumps(spec))
        variants.append(path)
    report = cli("workflow", "preview", variants[1], "--against", variants[0], "--mark-changes",
                 "--fresh", "-o", tmp_path / "preview.png")
    assert report.returncode == 0, report.stderr
    compare = json.loads(report.stdout)["comparisons"][0]
    assert compare["kind"] == "identical_visible_pixels"
    assert compare["pixel_changes"]["counts"] == {"removed": 0, "added": 0, "modified": 0}
