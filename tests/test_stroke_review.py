import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.lineart import stroke_points
from pixelai.runner import run_frames_with_spec
from pixelai.stroke_review import StrokeReview, analyze_stroke


SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "estudio-ritmo-trazo"


def trace(lengths=(1, 2, 2, 6, 1, 4, 5, 5, 5)):
    return [(x, 19-i) for i, n in enumerate(lengths)
            for x in range(3 + sum(lengths[:i]), 3 + sum(lengths[:i]) + n)]


def test_stroke_cadence_reports_actual_native_points_and_respects_pins():
    path = trace()
    result = analyze_stroke(path)
    assert result["trace_pixels"] == 31 and result["checked_spans"] == 1
    assert result["findings"] == [
        {"kind": "long_run", "axis": "x", "at": [10, 16], "start": [8, 16], "end": [13, 16],
         "length": 6, "neighbor_lengths": [1, 2]},
        {"kind": "short_run", "axis": "x", "at": [14, 15], "start": [14, 15], "end": [14, 15],
         "length": 1, "neighbor_lengths": [4, 6]},
    ]
    assert analyze_stroke(path[::-1]) == result
    vertical = analyze_stroke([(y, x) for x, y in path])
    assert [(f["axis"], f["at"]) for f in vertical["findings"]] == [("y", [15, 14]), ("y", [16, 10])]
    pinned = analyze_stroke(path, keep={(8, 16)})
    assert pinned["pins"] == [[8, 16]] and not pinned["findings"]
    assert not analyze_stroke(trace((1, 2, 2, 3, 4, 4, 5, 5, 5)))["findings"]


def test_gaps_retracing_and_short_fragments_are_not_false_signals():
    path = trace()
    dropped = path.copy()
    dropped[path.index((8, 16))] = None
    assert not analyze_stroke(dropped)["findings"]
    retraced = path[:6] + path[5:3:-1] + path[4:]
    assert not analyze_stroke(retraced)["findings"]
    assert analyze_stroke([(x, x) for x in range(20)])["findings"] == []
    assert analyze_stroke(path[:5])["checked_spans"] == 0


def test_closed_trace_cadence_is_invariant_to_the_starting_vertex():
    points = trace()
    closing = stroke_points([points[-1], (35, 22), (3, 22), points[0]])
    ring = points + closing[1:-1]
    expected = analyze_stroke(ring, closed=True)
    assert [f["at"] for f in expected["findings"]] == [[10, 16], [14, 15]]
    for i in range(len(ring)):
        rotated = ring[i:] + ring[:i]
        assert analyze_stroke(rotated, closed=True) == expected
        assert analyze_stroke(rotated[::-1], closed=True) == expected


def test_canvas_observer_respects_rejected_draws_and_omits_removed_corners():
    canvas = Canvas(5, 5)
    ink = (255, 230, 190, 255)
    canvas.set_pixel(2, 2, ink, z=5)
    canvas.current_z = 2

    observed = []
    def observe(points, keep, closed, ink):
        observed.extend(points)

    canvas.draw_stroke([(-1, 2), (4, 2)], ink, observe=observe)
    assert observed == [None, (0, 2), (1, 2), None, (3, 2), (4, 2)]
    observed.clear()
    canvas.draw_stroke([(0, 0), (1, 0), (1, 1)], ink, observe=observe)
    assert observed == [(0, 0), (1, 1)]
    assert not canvas.get_pixel(1, 0)[3]

    canvas.clip_to_opaque = True
    observed.clear()
    canvas.draw_stroke([(0, 3), (4, 3)], ink, observe=observe)
    assert observed == [None] * 5


def test_pixel_perfect_bezier_and_animation_frames_share_the_real_raster():
    spec = {"width": 32, "height": 25, "style": "lineless", "frames": [
        {"ops": [{"op": "stroke", "points": [[3, 5], [20, 5]], "color": "#ff0000"}]},
        {"ops": [{"op": "bezier", "points": [[2, 15], [4, 1], [20, 2], [27, 11]],
                  "pixel_perfect": True, "stable": True, "color": "#00ff00"}]},
    ]}
    audit = StrokeReview([1])
    frames, _, _ = run_frames_with_spec(spec, stroke_review=audit)
    original, _, _ = run_frames_with_spec(spec)
    assert [f.pixels for f in original] == [f.pixels for f in frames]
    _, skipped = audit.panel(0, 2)
    assert not skipped
    panel, entries = audit.panel(1, 2)
    assert len(entries) == 1 and entries[0]["op"] == "bezier"
    for y in range(25):
        for x in range(32):
            assert (panel.getpixel((x*2, y*2)) != (34, 36, 46)) == bool(frames[1].get_pixel(x, y)[3])


def test_cli_shows_actionable_coordinates_and_keeps_source_coordinates(tmp_path):
    old = SAMPLE / "pluma-tirones.json"
    current = SAMPLE / "pluma.json"
    source = json.loads(current.read_bytes())
    source["post"] = [{"op": "pad", "size": 1}]
    source["craft"]["lock_canvas_size"] = False
    old_padded = tmp_path / "old.json"
    new_padded = tmp_path / "new.json"
    previous = json.loads(old.read_bytes())
    previous["post"] = source["post"]
    previous["craft"]["lock_canvas_size"] = False
    old_padded.write_text(json.dumps(previous), encoding="utf-8")
    new_padded.write_text(json.dumps(source), encoding="utf-8")
    target = tmp_path / "proof.png"
    args = [sys.executable, "-m", "pixelai", "workflow", "preview", str(new_padded), "--against",
            str(old_padded), "--stroke-steps", "--mark-changes", "--values", "--fresh", "-o", str(target), "--json"]
    result = subprocess.run(args, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert not report["approved"]
    assert report["warnings"] == report["previous_warnings"] == []
    assert report["stroke_steps"]["coordinates"] == "drawing_stage"
    before, after = report["stroke_steps"]["frames"]
    assert before["size"] == after["size"] == [38, 24]
    assert before["traces"][-1]["op_index"] == 6
    assert before["traces"][-1]["suggestions"][0]["target_lengths"] == [3, 4]
    assert "--mark-changes" in report["stroke_steps"]["next_step"]
    assert [f["at"] for f in before["traces"][-1]["findings"]] == [[10, 16], [14, 15]]
    assert not any(t["findings"] for t in after["traces"])
    assert after["traces"][-1]["pins"] == [[33, 11]]
    with Image.open(target) as img:
        x = img.width - 200 - 152
        assert img.getpixel((x + 10*4, 44 + 16*4)) == (255, 149, 116)
        assert img.getpixel((x + 33*4, 44 + 11*4)) == (246, 212, 108)

    # Pin the same irregular bend in the old art on purpose. The flags
    # disappear without recoloring or removing anything from that revision.
    pin = previous["ops"][6]["points"].index([8, 16])
    previous["ops"][6]["keep"].append(pin)
    new_padded.write_text(json.dumps(previous), encoding="utf-8")
    args[args.index(str(target))] = str(tmp_path / "pinned.png")
    pinned_result = subprocess.run(args, capture_output=True, text=True)
    assert pinned_result.returncode == 0, pinned_result.stderr
    pinned = json.loads(pinned_result.stdout)
    assert pinned["comparisons"][0]["kind"] == "identical_visible_pixels"
    entry = pinned["stroke_steps"]["frames"][1]["traces"][-1]
    assert [8, 16] in entry["pins"] and not entry["findings"]


def test_empty_review_is_not_approval(tmp_path):
    spec = tmp_path / "empty.json"
    spec.write_text(json.dumps({"width": 8, "height": 8, "style": "lineless", "ops": [
        {"op": "bezier", "points": [[0, 4], [4, 2], [7, 4]], "color": "#ff0000", "thickness": 2},
        {"op": "stroke", "points": [[0, 5], [5, 5]], "color": "#00000000"},
    ]}), encoding="utf-8")
    out = tmp_path / "empty.png"
    result = subprocess.run([sys.executable, "-m", "pixelai", "workflow", "preview", str(spec),
                             "--stroke-steps", "-o", str(out), "--json"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert not payload["approved"] and payload["visual_review"] == "pending"
    [trace] = payload["stroke_steps"]["frames"][0]["traces"]
    assert trace["op"] == "stroke" and not trace["trace_pixels"] and not trace["checked_spans"]


def test_rebalance_suggests_exact_minimum_moves_and_preserves_the_trace():
    path = trace()
    [option] = analyze_stroke(path)["suggestions"]
    assert option == {
        "kind": "redistribute_adjacent_steps", "axis": "x", "span": [[8, 16], [14, 15]],
        "before_lengths": [6, 1], "target_lengths": [3, 4],
        "moves": [{"from": [x, 16], "to": [x, 15]} for x in (11, 12, 13)],
    }
    moves = {tuple(p["from"]): tuple(p["to"]) for p in option["moves"]}
    candidate = [moves.get(p, p) for p in path]
    assert candidate[0] == path[0] and candidate[-1] == path[-1]
    assert len(set(candidate)) == len(set(path)) == 31
    assert analyze_stroke(candidate)["findings"] == []
    assert stroke_points([tuple(p) for p in json.loads((SAMPLE / "pluma.json").read_bytes())["ops"][6]["points"]]) == candidate
    assert analyze_stroke(path[::-1])["suggestions"] == [option]

    mirrored = analyze_stroke([(100-x, y) for x, y in path])["suggestions"][0]
    assert mirrored["before_lengths"] == [1, 6]
    assert mirrored["target_lengths"] == [4, 3]
    assert not analyze_stroke(path, keep={(11, 16)})["suggestions"]


def test_rebalance_declines_ambiguous_or_nonlocal_edits():
    from itertools import groupby
    from pixelai.stroke_review import _rebalance

    path = trace()
    runs = [list(group) for _, group in groupby(path, key=lambda p: p[1])]
    assert _rebalance(runs, 3, 0, set(path)) is not None
    assert _rebalance(runs, 3, 0, set(path) | {(11, 15)}) is None  # Exact collision.
    assert _rebalance(runs, 3, 0, set(path) | {(12, 14)}) is None  # Adjacent remote strand.
    assert not analyze_stroke(trace((1, 2, 2, 23, 1, 12, 15, 15, 15)))["suggestions"]
    assert not analyze_stroke(path + [None])["suggestions"]
    assert not analyze_stroke(trace((1, 2, 2, 9, 1, 4, 4, 5, 5)))["suggestions"]


def _option_preview(recipe, out, option, *extra):
    return subprocess.run([sys.executable, "-m", "pixelai", "workflow", "preview", str(recipe),
                           "--stroke-option", str(option), "-o", str(out), "--json", *map(str, extra)],
                          capture_output=True, text=True)


def test_option_preview_shows_exact_native_pixels_and_separate_map(tmp_path):
    recipe = SAMPLE / "pluma-tirones.json"
    original = recipe.read_bytes()
    out = tmp_path / "option.png"
    run = _option_preview(recipe, out, 1)
    assert run.returncode == 0, run.stderr
    response = json.loads(run.stdout)
    steps = response["stroke_steps"]
    assert steps["option_scope"] == "isolated_stroke_drawing_stage" and not response["approved"]
    [row] = steps["frames"]
    assert row["traces"][-1]["suggestions"][0]["option"] == 1
    preview = row["option_preview"]
    assert {key: val for key, val in preview.items() if key != "context"} == {
        "status": "preview_only", "option": 1, "op_index": 6, "available_options": 1, "moved_pixels": 3,
    }
    assert preview["context"] == {"status": "review", "scope": "drawing_stage_visible_context", "warnings": [
        {"kind": "target_occupied", "at": [11, 15], "at_stroke": [117, 95, 156, 255],
         "after_ops": [117, 95, 156, 255]},
        {"kind": "new_side_contact", "at": [11, 15], "neighbor": [11, 14], "visible": [117, 95, 156, 255]},
    ]}
    with Image.open(out) as sheet:
        map_x, y = sheet.width - 162, 44
        before_x, after_x = map_x - 256, map_x - 128
        ink, dark = (223, 178, 133), (34, 36, 46)
        for x in (11, 12, 13):
            assert sheet.getpixel((before_x+x, y+16)) == sheet.getpixel((after_x+x, y+15)) == ink
            assert sheet.getpixel((before_x+x, y+15)) == sheet.getpixel((after_x+x, y+16)) == dark
            assert sheet.getpixel((map_x+x*4+3, y+16*4+3)) == (255, 149, 116)
            assert sheet.getpixel((map_x+x*4+3, y+15*4+3)) == (102, 223, 242)
        assert sheet.getpixel((map_x+11*4, y+15*4)) == (246, 212, 108)
        assert sheet.getpixel((map_x+12*4, y+15*4)) == (102, 223, 242)
        assert sheet.getpixel((before_x+33, y+11)) == sheet.getpixel((after_x+33, y+11)) == ink
    twin = tmp_path / "twin.png"
    assert _option_preview(recipe, twin, 1).returncode == 0
    assert twin.read_bytes() == out.read_bytes()
    assert recipe.read_bytes() == original


def test_option_numbers_restart_per_frame_and_missing_options_are_not_rendered(tmp_path):
    source = json.loads((SAMPLE / "pluma-tirones.json").read_bytes())
    first = source["ops"][6]
    second = {**first, "points": [[x, y-8] for x, y in first["points"]], "color": "#48bfd4"}
    source["ops"] = []
    source["frames"] = [{"ops": [first]}, {"ops": [first, second]}]
    recipe = tmp_path / "two.json"
    recipe.write_text(json.dumps(source), encoding="utf-8")
    out = tmp_path / "selected.png"
    run = _option_preview(recipe, out, 2, "--frame", 1, "--frame", 0, "--mark-changes",
                          "--against", recipe)
    assert run.returncode == 0, run.stderr
    report = json.loads(run.stdout)
    prev1, curr1, prev0, curr0 = report["stroke_steps"]["frames"]
    preview = curr1["option_preview"]
    assert prev1["option_preview"] == preview
    assert {key: val for key, val in preview.items() if key != "context"} == {
        "status": "preview_only", "option": 2, "op_index": 1, "available_options": 2, "moved_pixels": 3,
    }
    assert not preview["context"]["warnings"]
    assert prev0["option_preview"] == curr0["option_preview"] == {
        "status": "option_unavailable", "option": 2, "available_options": 1,
    }
    assert all(c["kind"] == "identical_visible_pixels" for c in report["comparisons"])
    absent = tmp_path / "invalid.png"
    invalid = _option_preview(recipe, absent, 0)
    assert invalid.returncode != 0 and "1-based" in json.loads(invalid.stderr)["error"]
    assert not absent.exists()


def test_context_warns_for_depth_late_paint_and_new_side_contacts(tmp_path):
    source = json.loads((SAMPLE / "pluma-tirones.json").read_bytes())
    ink = source["ops"][6]
    ink["z"] = 1
    source["ops"] = [
        {"op": "pixel", "x": 11, "y": 15, "color": "#788997", "z": 9},
        ink,
        {"op": "pixel", "x": 12, "y": 16, "color": "#88adbd", "z": 8},
        {"op": "pixel", "x": 13, "y": 14, "color": "#347398"},
    ]
    recipe, out = tmp_path / "depth.json", tmp_path / "depth.png"
    recipe.write_text(json.dumps(source), encoding="utf-8")
    run = _option_preview(recipe, out, 1)
    assert run.returncode == 0, run.stderr
    [report] = json.loads(run.stdout)["stroke_steps"]["frames"]
    warnings = report["option_preview"]["context"]["warnings"]
    assert [(w["kind"], w["at"]) for w in warnings] == [
        ("target_blocked", [11, 15]), ("target_occupied", [11, 15]),
        ("source_changed_after_stroke", [12, 16]), ("new_side_contact", [13, 15]),
    ]
    assert warnings[-1]["neighbor"] == [13, 14]


def test_context_ignores_flat_canvas_background_and_respects_clip(tmp_path):
    source = json.loads((SAMPLE / "pluma-tirones.json").read_bytes())
    ink = source["ops"][6]
    source["ops"] = [ink]
    source["background"] = "#223844"
    recipe, out = tmp_path / "bg.json", tmp_path / "bg.png"
    recipe.write_text(json.dumps(source), encoding="utf-8")
    run = _option_preview(recipe, out, 1)
    assert run.returncode == 0, run.stderr
    [report] = json.loads(run.stdout)["stroke_steps"]["frames"]
    assert not report["option_preview"]["context"]["warnings"]

    source.pop("background")
    ink["inside"] = True
    source["ops"] = [{"op": "pixel", "x": x, "y": y, "color": "#203040"} for x, y in trace()] + [ink]
    recipe.write_text(json.dumps(source), encoding="utf-8")
    run = _option_preview(recipe, tmp_path / "clip.png", 1)
    assert run.returncode == 0, run.stderr
    [report] = json.loads(run.stdout)["stroke_steps"]["frames"]
    assert [(w["kind"], w["at"]) for w in report["option_preview"]["context"]["warnings"]] == [
        ("target_blocked", [x, 15]) for x in (11, 12, 13)
    ]
