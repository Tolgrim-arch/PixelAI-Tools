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
    def observe(points, keep, closed):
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
