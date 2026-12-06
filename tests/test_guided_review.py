"""A cross-workflow corpus of real examples and deliberate defects."""
import json
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFilter

from pixelai.cli import main

ROOT = Path(__file__).resolve().parents[1]


def run_json(capsys, *args):
    assert main([str(arg) for arg in args] + ["--json"]) == 0
    return json.loads(capsys.readouterr().out)


def test_item_reads_at_native_size_before_polish(capsys, tmp_path):
    source = ROOT / "samples/manzana/manzana-v5.json"
    before = source.read_bytes()
    sheet = tmp_path / "apple.png"
    review = run_json(capsys, "workflow", "preview", source, "--profile", "item",
                      "--cue", "short apple stem", "--fresh", "-o", sheet)
    g = review["guided_review"]
    assert review["approved"] is g["automatic_approval"] is False
    assert g["recognition_cue"] == "short apple stem"
    assert [s["id"] for s in g["checklist"]] == ["silhouette", "materials", "outline"]
    assert not g["findings"]
    assert g["frames"][0]["size"] == [32, 32]
    assert source.read_bytes() == before
    panel_info, = review["native_shape_panels"]
    x, y, w, h = panel_info["rect"]
    assert (x, w, h) == (10, 32, 32)
    with Image.open(sheet) as im:
        # Silhouette uses true 1X occupancy, not a thicker or shifted outline.
        panel = im.crop((x, y, x+w, y+h))
        pixels = getattr(panel, "get_flattened_data", panel.getdata)
        assert sum(p == (255, 255, 255) for p in pixels()) == g["frames"][0]["visible_pixels"]


def test_sprite_construction_order_is_explicit_in_both_profiles(capsys, tmp_path):
    source = ROOT / "samples/revision-de-fallos/llave-revisada.json"
    for profile in ("item", "character"):
        report = run_json(capsys, "workflow", "preview", source, "--profile", profile,
                          "-o", tmp_path / f"{profile}.png")
        review = report["guided_review"]
        steps = review["construction_workflow"]["stages"]
        assert [s["id"] for s in steps] == ["silhouette", "outline", "details"]
        assert "inner rims" in steps[1]["instruction"]
        assert "--outline-check" in steps[1]["check"]
        assert steps[1]["protect_opening"][0] == "--keep-open"
        assert review["workflow"]["id"] == "pixel_fault_review"
        assert report["approved"] is False


def test_item_guidance_localizes_without_calling_edge_contact_clipping(capsys, tmp_path):
    base = {"width": 8, "height": 8, "style": "lineless", "ops": [
        {"op": "rect", "x": 1, "y": 2, "w": 3, "h": 4, "color": "#b68765"}
    ]}
    original, damaged = tmp_path / "original.json", tmp_path / "damaged.json"
    original.write_text(json.dumps(base), encoding="utf-8")
    base["ops"] += [
        {"op": "pixel", "x": 0, "y": 3, "color": "#b68765"},
        {"op": "pixel", "x": 6, "y": 1, "color": "#e4aaff"},
    ]
    damaged.write_text(json.dumps(base), encoding="utf-8")
    report = run_json(capsys, "workflow", "preview", damaged, "--profile", "item",
                      "--against", original, "--mark-changes", "-o", tmp_path / "review.png")
    assert report["comparisons"][0]["changed_silhouette_pixels"] == 2
    findings = {f["code"]: f for f in report["guided_review"]["findings"]}
    assert findings["edge_contact"]["edges"] == ["left"]
    assert findings["edge_contact"]["points"] == [[0, 3]]
    assert "not proof of clipping" in findings["edge_contact"]["message"]
    assert findings["isolated_alpha"]["points"] == [[6, 1]]
    assert all(f["revise"] and f["verify"] for f in findings.values())


def test_character_profiles_keep_human_checks_manual(capsys, tmp_path):
    review = run_json(capsys, "workflow", "preview", ROOT / "samples/caballero/caballero-v2.json",
                      "--frame", 0, "--profile", "character", "-o", tmp_path / "knight.png")
    checks = review["guided_review"]["checklist"]
    assert {s["id"] for s in checks} >= {"silhouette", "equipment", "ground"}
    assert all(s["status"] == "manual" for s in checks)


def test_animation_profile_distinguishes_native_frame_index_and_clip_position(capsys, tmp_path):
    sample = ROOT / "samples/cascada/cascada.json"
    waterfall = run_json(capsys, "workflow", "preview", sample, "--profile", "animation",
                         "-o", tmp_path / "waterfall.png")
    guidance = waterfall["guided_review"]
    assert guidance["animation_profile"] == "vfx"
    assert guidance["frames_analyzed"] == 8 and len(waterfall["frames"]) == 5
    bad = tmp_path / "bad.json"
    spec = {
        "width": 8, "height": 8, "style": "lineless",
        "frames": [{"name": str(i), "ops": [
            {"op": "rect", "x": 2 + i % 2, "y": 2, "w": 3, "h": 3, "color": "#ade7fb"}]}
            for i in range(6)],
        "durations_ms": [100, 100, 100, 100, 460, 100],
        "clips": {"offset": {"frames": [3, 4, 5], "loop": False}},
    }
    bad.write_text(json.dumps(spec), encoding="utf-8")
    report = run_json(capsys, "workflow", "preview", bad, "--profile", "animation", "--frame", 3,
                      "-o", tmp_path / "bad-preview.png")
    assert report["frames"] == [3]
    finding, = [f for f in report["guided_review"]["findings"] if f["code"] == "timing_spike"]
    assert (finding["frame"], finding["frame_index"], finding["clip"]) == (4, 1, "offset")
    assert finding["verify"]


def test_tile_guidance_preserves_native_edge_coordinates(capsys, tmp_path):
    spec = ROOT / "samples/tiles-wrap/grass.json"
    review = run_json(capsys, "workflow", "preview", spec, "--profile", "tileset",
                      "-o", tmp_path / "grass-preview.png")
    assert not review["guided_review"]["findings"]  # Border contact is intentional for tiles.
    assert [step["id"] for step in review["guided_review"]["checklist"]] == ["structure", "seams", "repeat"]
    tile = tmp_path / "grass.png"
    assert main(["render", str(spec), "-o", str(tile)]) == 0
    capsys.readouterr()
    snapshot = tile.read_bytes()
    report = run_json(capsys, "tilecheck", tile, "--output", tmp_path / "tile",
                      "--center-seams", "--focus", 2, "--focus-by", "span")
    assert report["status"] == "needs_visual_review"
    steps = report["review_steps"]
    center = report["centered_seams"]["image"]
    assert steps[1]["image"] == center and (tmp_path / "tile" / center).is_file()
    assert tile.read_bytes() == snapshot
    # Counterexample: a five-pixel line that visibly stops at the right seam.
    image = Image.new("RGBA", (9, 9), "#445566")
    ImageDraw.Draw(image).rectangle((7, 2, 8, 6), fill="#ffffff")
    broken = tmp_path / "broken.png"
    image.save(broken)
    report = run_json(capsys, "tilecheck", broken, "--output", tmp_path / "broken",
                      "--focus", 1, "--focus-by", "span")
    step, = [s for s in report["review_steps"] if s["id"] == "seam_candidate"]
    assert step["longest_span"] == 5
    assert step["span_edge_rect_pairs"] == [[[[8, 2, 1, 5], [0, 2, 1, 5]]]]


def test_blurred_reference_guidance_puts_grid_first(capsys, tmp_path):
    native = Image.new("RGB", (16, 16), "#eddbbb")
    draw = ImageDraw.Draw(native)
    draw.rectangle((4, 5, 12, 13), fill="#426c6c")
    draw.rectangle((8, 3, 9, 6), fill="#143736")
    enlarged = native.resize((112, 112), Image.Resampling.NEAREST).filter(ImageFilter.GaussianBlur(radius=1.3))
    source = tmp_path / "blurred.jpg"
    enlarged.save(source, quality=79)
    raw = source.read_bytes()
    confirmed = run_json(capsys, "workflow", "reference", source, "--native-size", 16, 16,
                         "--output-colors", 8, "-o", tmp_path / "confirmed")
    assert [step["id"] for step in confirmed["review_steps"]] == ["native_grid", "palette"]
    assert confirmed["artistic_approval"] is False
    with Image.open(tmp_path / "confirmed" / "cleaned.png") as image:
        assert image.size == (16, 16)
    unconfirmed = run_json(capsys, "workflow", "reference", source, "--keep-grid", "-o", tmp_path / "kept")
    assert "not reconstructed" in unconfirmed["review_steps"][1]["inspect"]
    assert source.read_bytes() == raw


@pytest.mark.parametrize("flags", [("--cue", "handle"), ("--profile", "tileset", "--cue", "handle")])
def test_reject_cue_outside_recognition_profiles(capsys, tmp_path, flags):
    source = ROOT / "samples/manzana/manzana-v5.json"
    output = tmp_path / "not-created.png"
    assert main(["workflow", "preview", str(source), "-o", str(output), *flags, "--json"]) == 1
    assert "--cue needs" in capsys.readouterr().err
    assert not output.exists()


def test_review_map_keeps_overlapping_flags_distinct_at_2x(capsys, tmp_path):
    original, candidate = (tmp_path / f"{n}.json" for n in ("before", "after"))
    common = {"op": "rect", "x": 2, "y": 2, "w": 3, "h": 3, "color": "#a2ba83"}
    speck = {"op": "pixel", "x": 0, "y": 0, "color": "#ffffff80"}
    other = {"op": "pixel", "x": 7, "y": 7, "color": "#f2a3c9"}
    for path, ops in ((original, [common, other]), (candidate, [common, speck])):
        path.write_text(json.dumps({"width": 8, "height": 8, "style": "lineless", "ops": ops}), encoding="utf-8")
    before = original.read_bytes(), candidate.read_bytes()
    output = tmp_path / "map.png"
    proof = run_json(capsys, "workflow", "preview", candidate, "--against", original,
                     "--mark-changes", "--profile", "item", "--zoom", 2, "-o", output)
    assert before == (original.read_bytes(), candidate.read_bytes())
    result = proof["review_map"]
    previous, current = result["panels"]
    assert (previous["revision"], current["revision"]) == ("previous", "current")
    assert current["rect"][2:] == [16, 16]
    x, y, _, _ = current["rect"]
    with Image.open(output) as image:
        for code in ("edge_contact", "isolated_alpha", "partial_alpha"):
            flag = result["legend"][code]
            dx, dy = flag["quadrant"]
            rgb = tuple(bytes.fromhex(flag["color"][1:]))
            assert image.getpixel((x+dx, y+dy)) == rgb
        assert image.getpixel((x+1, y+1)) not in {
            tuple(bytes.fromhex(flag["color"][1:])) for flag in result["legend"].values()
        }
    counts = result["coordinate_changes"][0]["counts"]
    assert counts["edge_contact"] == counts["isolated_alpha"] == {"added": 1, "removed": 1, "unchanged": 0}
    assert counts["partial_alpha"] == {"added": 1, "removed": 0, "unchanged": 0}
    assert proof["comparisons"][0]["changed_silhouette_pixels"] == 2


def test_review_map_marks_points_past_json_sample_limit(capsys, tmp_path):
    spec = tmp_path / "edge.json"
    spec.write_text(json.dumps({
        "width": 24, "height": 8, "style": "lineless",
        "ops": [{"op": "rect", "x": 1, "y": 0, "w": 19, "h": 2, "color": "#7dcd97"}],
    }), encoding="utf-8")
    output = tmp_path / "all.png"
    report = run_json(capsys, "workflow", "preview", spec, "--profile", "character", "-o", output)
    finding, = report["guided_review"]["findings"]
    assert finding["count"] == 19 and len(finding["points"]) == 12
    map_data = report["review_map"]
    panel, = map_data["panels"]
    x, y, _, _ = panel["rect"]
    with Image.open(output) as image:
        assert image.getpixel((x+19*map_data["zoom"], y)) == (255, 211, 104)
        assert image.getpixel((x+20*map_data["zoom"], y)) != (255, 211, 104)


def test_clean_item_does_not_add_empty_diagnostic_column(capsys, tmp_path):
    source = ROOT / "samples/manzana/manzana-v5.json"
    review = run_json(capsys, "workflow", "preview", source, "--profile", "item",
                      "-o", tmp_path / "clean.png")
    assert not review["guided_review"]["findings"]
    assert "review_map" not in review
    assert review["approved"] is False


def test_pixel_fault_workflow_keeps_an_intentional_flag(capsys, tmp_path):
    sample = ROOT / "samples/revision-de-fallos"
    original, fixed = (sample / f"llave-{name}.json" for name in ("borrador", "revisada"))
    snapshots = original.read_bytes(), fixed.read_bytes()
    detection = run_json(capsys, "workflow", "preview", original, "--profile", "item",
                         "--cue", "bow hole and two teeth", "-o", tmp_path / "detect.png")
    review = run_json(capsys, "workflow", "preview", fixed, "--profile", "item",
                      "--against", original, "--mark-changes", "-o", tmp_path / "verify.png")
    workflow = review["guided_review"]["workflow"]
    assert workflow["schema_version"] == 1 and workflow["automatic_edits"] is False
    assert workflow["next"] == "inspect_native"
    assert [step["id"] for step in workflow["steps"]] == [
        "detect", "inspect_native", "classify", "repair_copy", "verify"]
    assert [step["status"] for step in workflow["steps"]] == [
        "complete", "pending", "pending", "conditional", "pending"]
    assert not detection["guided_review"]["workflow"]["steps"][-1]["comparison_ready"]
    assert workflow["steps"][-1]["comparison_ready"]
    assert review["approved"] is False
    finding, = review["guided_review"]["findings"]
    assert finding["code"] == "isolated_alpha" and finding["points"] == [[14, 2]]
    comparison, = review["comparisons"]
    assert comparison["changed_visible_pixels"] == comparison["changed_silhouette_pixels"] == 1
    assert (original.read_bytes(), fixed.read_bytes()) == snapshots
