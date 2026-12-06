import json
import subprocess
import sys

from PIL import Image


def _spec(path, *, width=4, x=1, color="#ff0000", frames=None):
    spec = {"width": width, "height": 4, "style": "lineless",
            "ops": [{"op": "pixel", "x": x, "y": 1, "color": color}]}
    if frames is not None:
        spec["frames"] = frames
    path.write_text(json.dumps(spec), encoding="utf-8")
    return path


def _preview(recipe, destination, *options):
    return subprocess.run(
        [sys.executable, "-m", "pixelai", "workflow", "preview", str(recipe),
         "-o", str(destination), *map(str, options), "--json"],
        capture_output=True, text=True,
    )


def test_preview_is_reproducible_and_does_not_approve(tmp_path):
    recipe = _spec(tmp_path / "recipe.json")
    source_bytes = recipe.read_bytes()
    first, second = (tmp_path / name for name in ("first.png", "second.png"))
    a = _preview(recipe, first, "--fresh", "--background", "#123456")
    b = _preview(recipe, second, "--fresh", "--background", "#123456")
    assert a.returncode == b.returncode == 0, (a.stderr, b.stderr)
    result = json.loads(a.stdout)
    assert result["status"] == "preview_only"
    assert result["visual_review"] == "pending"
    assert result["approved"] is False
    assert result["comparisons"] == []
    assert first.read_bytes() == second.read_bytes()
    assert recipe.read_bytes() == source_bytes
    assert not (tmp_path / "workflow.sqlite3").exists()
    with Image.open(first) as sheet:
        # Native sprites are unscaled, contextual background uses exact RGB,
        # and the zoomed silhouette is a crisp block of native shape pixels.
        assert sheet.getpixel((11, 45)) == (255, 0, 0)
        assert sheet.getpixel((84, 44)) == (18, 52, 86)
        assert sheet.getpixel((334, 48)) == (255, 255, 255)
        assert sheet.getpixel((333, 48)) == (34, 36, 46)


def test_comparison_distinguishes_identical_recolor_and_shape(tmp_path):
    base = _spec(tmp_path / "base.json")
    color = _spec(tmp_path / "color.json", color="#00ff00")
    shape = _spec(tmp_path / "shape.json", x=2)
    for recipe, kind, visible, silhouette in [
        (base, "identical_visible_pixels", 0, 0),
        (color, "same_silhouette", 1, 0),
        (shape, "silhouette_changed", 2, 2),
    ]:
        result = _preview(recipe, tmp_path / f"{kind}.png", "--against", base)
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["comparisons"] == [
            {"frame": 0, "kind": kind, "changed_visible_pixels": visible,
             "changed_silhouette_pixels": silhouette}
        ]


def test_select_animation_frames_and_reject_invalid_comparisons(tmp_path):
    recipe = _spec(tmp_path / "animation.json", frames=[{"name": "first"}, {"name": "second"}])
    first = _preview(recipe, tmp_path / "selected.png", "--frame", 1, "--zoom", 3)
    assert first.returncode == 0, first.stderr
    assert json.loads(first.stdout)["frames"] == [1]
    static = _spec(tmp_path / "static.json")
    wider = _spec(tmp_path / "wider.json", width=5)
    target = tmp_path / "invalid.png"
    for args, error in [
        ((recipe, "--frame", 2), "0-based"),
        ((recipe, "--frame", 1, "--frame", 1), "unique"),
        ((recipe, "--against", static), "same number of frames"),
        ((static, "--against", wider), "same canvas dimensions"),
        ((static, "--background", "#1234"), "opaque hex"),
        ((static, "--zoom", 1), "2 to 8"),
    ]:
        source, *options = args
        result = _preview(source, target, *options)
        assert result.returncode == 1
        assert error in json.loads(result.stderr)["error"]
        assert not target.exists()


def test_preview_shares_fresh_gate_and_refuses_overwrite(tmp_path):
    recipe = _spec(tmp_path / "sprite.json")
    existing = tmp_path / "existing.png"
    existing.write_bytes(b"keep me")
    assert _preview(recipe, existing).returncode == 1
    assert existing.read_bytes() == b"keep me"
    reused = tmp_path / "derived.json"
    reused.write_text(json.dumps({"extends": recipe.name}), encoding="utf-8")
    preview = tmp_path / "derived.png"
    result = _preview(reused, preview, "--fresh")
    assert result.returncode == 1
    assert "extends" in json.loads(result.stderr)["error"]
    assert not preview.exists()


def test_edge_only_checks_original_perimeter_and_retains_failed_preview(tmp_path):
    base = tmp_path / "base.json"
    edited = tmp_path / "edited.json"
    spec = {"width": 7, "height": 7, "style": "lineless",
            "ops": [{"op": "grid", "x": 1, "y": 1, "colors": {"x": "#9e7263"},
                     "rows": ["xxxxx", "xxxxx", "xx.xx", "xxxxx", "xxxxx"]}]}
    base.write_text(json.dumps(spec), encoding="utf-8")

    def check(name, ops, expected_rc):
        edited.write_text(json.dumps({**spec, "ops": spec["ops"] + ops}), encoding="utf-8")
        out = tmp_path / f"{name}.png"
        result = _preview(edited, out, "--against", base, "--edge-only")
        assert result.returncode == expected_rc, result.stderr
        assert out.is_file()
        report = json.loads(result.stdout)
        assert report["edge_only_passed"] == (expected_rc == 0)
        assert report["approved"] is False
        return report["comparisons"][0]["edge_only"]

    def paint(x, y, color="#775142"):
        return {"op": "pixel", "x": x, "y": y, "color": color}

    allowed = check("valid", [paint(3, 1)], 0)
    assert allowed["recolored_perimeter_pixels"] == 1
    assert allowed["examples"] == []
    rejected = check("rejected", [paint(3, 1), paint(3, 2), paint(0, 2)], 1)
    assert rejected["recolored_perimeter_pixels"] == 1
    assert rejected["violations"] == {"alpha_changed": 1, "outside_perimeter": 1}
    assert rejected["examples"] == [
        {"x": 0, "y": 2, "reason": "alpha_changed"},
        {"x": 3, "y": 2, "reason": "outside_perimeter"},
    ]
    alpha = check("alpha", [paint(3, 1, "#77514280")], 1)
    assert alpha["violations"]["alpha_changed"] == 1
    missing = _preview(base, tmp_path / "missing.png", "--edge-only")
    assert missing.returncode == 1
    assert "--against" in json.loads(missing.stderr)["error"]
    assert not (tmp_path / "missing.png").exists()


def test_scene_preview_preserves_native_scale_and_uses_same_placement_for_comparison(tmp_path):
    previous = _spec(tmp_path / "previous.json", color="#00ff00")
    current = _spec(tmp_path / "current.json")
    scene = tmp_path / "scene.png"
    backdrop = Image.new("RGB", (16, 12), "#123456")
    backdrop.putpixel((0, 0), (35, 74, 83))
    backdrop.save(scene)
    original = scene.read_bytes()
    out = tmp_path / "preview.png"

    result = _preview(current, out, "--scene", scene, "--at", 3, 4, "--against", previous)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["scene"] == {"size": [16, 12], "sprite_top_left": [3, 4]}
    assert report["comparisons"][0]["changed_visible_pixels"] == 1
    assert scene.read_bytes() == original
    with Image.open(out) as sheet:
        # The 1x scene is untampered except for the 1px sprite.
        assert sheet.getpixel((84, 44)) == (35, 74, 83)
        assert sheet.getpixel((88, 49)) == (0, 255, 0)
        assert sheet.getpixel((89, 49)) == (18, 52, 86)
        assert sheet.getpixel((88, 125)) == (255, 0, 0)
        # At 4x exactly one 4x4 block changes, at the same offset.
        assert sheet.getpixel((260, 64)) == (0, 255, 0)
        assert sheet.getpixel((263, 67)) == (0, 255, 0)
        assert sheet.getpixel((264, 67)) == (18, 52, 86)


def test_scene_preview_rejects_ambiguous_or_clipped_placement(tmp_path):
    recipe = _spec(tmp_path / "recipe.json")
    scene = tmp_path / "scene.png"
    Image.new("RGB", (8, 8)).save(scene)
    out = tmp_path / "preview.png"
    for options, error in [
        (("--at", 0, 0), "used together"),
        (("--scene", scene), "used together"),
        (("--scene", scene, "--at", -1, 0), "must fit"),
        (("--scene", scene, "--at", 5, 0), "must fit"),
        (("--scene", scene, "--at", 0, 0, "--background", "#ffffff"), "choose one"),
    ]:
        result = _preview(recipe, out, *options)
        assert result.returncode == 1
        assert error in json.loads(result.stderr)["error"]
        assert not out.exists()


def test_scene_ground_placement_uses_rendered_anchor_in_each_frame_and_revision(tmp_path):
    previous = _spec(tmp_path / "previous.json", x=1, color="#00ff00", frames=[{}, {}])
    current = _spec(tmp_path / "current.json", x=2, color="#ff0000", frames=[{}, {}])
    for recipe, x in ((previous, 1), (current, 2)):
        data = json.loads(recipe.read_text())
        data["runtime"] = {"pivot": [x, 1], "sort_origin": [x, 1], "ground_anchor": [x, 1],
                           "frame_overrides": {"1": {"ground_anchor": [x, 2]}}}
        data["post"] = [{"op": "pad", "size": 1}]
        recipe.write_text(json.dumps(data), encoding="utf-8")
    scene = tmp_path / "scene.png"
    Image.new("RGB", (16, 12), "#123456").save(scene)
    out = tmp_path / "preview.png"
    result = _preview(current, out, "--scene", scene, "--ground-at", 7, 6, "--against", previous)
    assert result.returncode == 0, result.stderr
    scene_report = json.loads(result.stdout)["scene"]
    assert scene_report["ground_at"] == [7, 6]
    assert scene_report["placements"] == [
        {"frame": 0, "revision": "previous", "sprite_top_left": [5, 4]},
        {"frame": 0, "revision": "current", "sprite_top_left": [4, 4]},
        {"frame": 1, "revision": "previous", "sprite_top_left": [5, 3]},
        {"frame": 1, "revision": "current", "sprite_top_left": [4, 3]},
    ]
    with Image.open(out) as sheet:
        # Both designs land on the same scene pixel, despite different local anchors.
        assert sheet.getpixel((91, 50)) == (0, 255, 0)
        assert sheet.getpixel((91, 126)) == (255, 0, 0)
        assert sheet.getpixel((91, 201)) == (0, 255, 0)


def test_ground_placement_requires_whole_pixel_anchor_and_an_unclipped_scene(tmp_path):
    recipe = _spec(tmp_path / "sprite.json")
    scene = tmp_path / "scene.png"
    Image.new("RGB", (8, 8)).save(scene)
    out = tmp_path / "preview.png"
    missing = _preview(recipe, out, "--scene", scene, "--ground-at", 3, 3)
    assert missing.returncode == 1
    assert "runtime.ground_anchor for current frame 0" in json.loads(missing.stderr)["error"]
    data = json.loads(recipe.read_text())
    data["runtime"] = {"pivot": [1, 1], "sort_origin": [1, 1], "ground_anchor": [1.5, 1]}
    recipe.write_text(json.dumps(data), encoding="utf-8")
    fractional = _preview(recipe, out, "--scene", scene, "--ground-at", 3, 3)
    assert fractional.returncode == 1
    assert "whole-pixel" in json.loads(fractional.stderr)["error"]
    data["runtime"]["ground_anchor"] = [1, 1]
    recipe.write_text(json.dumps(data), encoding="utf-8")
    outside = _preview(recipe, out, "--scene", scene, "--ground-at", 8, 3)
    assert "must be inside" in json.loads(outside.stderr)["error"]
    clipped = _preview(recipe, out, "--scene", scene, "--ground-at", 0, 3)
    assert "must fit" in json.loads(clipped.stderr)["error"]
    assert not out.exists()


def test_cluster_map_labels_exact_neighbors_without_counting_transparent_pixels():
    from pixelai.canvas import Canvas
    from pixelai.workflow_preview import _cluster_view

    canvas = Canvas(6, 5)
    orange, cyan = (230, 100, 20, 255), (30, 140, 170, 255)
    for x, y, rgba in [(0, 0, orange), (5, 0, orange), (1, 1, cyan), (2, 2, cyan),
                       (4, 2, orange), (4, 3, orange), (5, 4, (*orange[:3], 90))]:
        canvas.set_pixel(x, y, rgba)
    before = list(canvas.pixels)
    image, info = _cluster_view(canvas)
    assert info["counts"] == {"isolated": 3, "diagonal_only": 2}
    assert [(p["x"], p["y"]) for p in info["examples"]["isolated"]] == [(0, 0), (5, 0), (5, 4)]
    assert info["examples"]["isolated"][-1]["rgba"][-1] == 90
    assert image.getpixel((1, 1)) == (102, 223, 242)
    assert image.getpixel((0, 0)) == (255, 149, 116)
    assert image.getpixel((4, 2)) == (98, 101, 117)
    assert image.getpixel((3, 3)) == (34, 36, 46)
    assert canvas.pixels == before


def test_cluster_map_caps_examples_not_totals():
    from pixelai.canvas import Canvas
    from pixelai.workflow_preview import _cluster_view

    canvas = Canvas(30, 1)
    for x in range(canvas.width):
        canvas.set_pixel(x, 0, (x, 10, 10, 255))
    _, info = _cluster_view(canvas)
    assert info["counts"]["isolated"] == 30
    assert len(info["examples"]["isolated"]) == info["example_limit_per_kind"] == 24
    assert info["examples"]["isolated"][-1]["x"] == 23


def test_cluster_preview_compares_rock_textures_without_changing_shape(tmp_path):
    from pathlib import Path

    sample = Path(__file__).resolve().parents[1] / "samples" / "estudio-clusters"
    current, previous = sample / "roca.json", sample / "roca-dispersa.json"
    original = current.read_bytes()
    destination = tmp_path / "compare.png"
    result = _preview(current, destination, "--against", previous, "--clusters", "--fresh")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["comparisons"][0]["kind"] == "same_silhouette"
    assert not data["approved"]
    first, second = data["clusters"]
    assert (first["revision"], second["revision"]) == ("previous", "current")
    assert first["counts"] == {"isolated": 24, "diagonal_only": 15}
    assert second["counts"] == {"isolated": 2, "diagonal_only": 15}
    with Image.open(destination) as sheet:
        assert sheet.width > 600
    assert current.read_bytes() == original


def test_cli_step_map_reviews_both_revisions_and_attaches_native_run_positions(tmp_path):
    from pathlib import Path

    sample = Path(__file__).resolve().parents[1] / "samples" / "estudio-escalones"
    current = sample / "jade.json"
    target = tmp_path / "steps.png"
    result = _preview(current, target, "--against", sample / "jade-quiebre.json",
                      "--steps", "top", 3, 6, 24, 8, "--clusters", "--fresh")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    previous, current_report = data["steps"]
    assert not data["approved"] and len(data["clusters"]) == 2
    assert [r["length"] for r in previous["runs"]] == [1, 1, 2, 6, 1, 6, 7]
    assert [f["kind"] for f in previous["findings"]] == ["long_run", "short_run"]
    assert previous["runs"][3] == {"start": [7, 10], "end": [12, 10], "length": 6}
    assert [r["length"] for r in current_report["runs"]] == [1, 1, 2, 3, 4, 6, 7]
    assert not current_report["findings"]
    with Image.open(target) as sheet:
        # Previous revision's coral mark is on the exact 4× position of the long step.
        assert sheet.getpixel((sheet.width-10-44*4+7*4, 44+10*4)) == (255, 149, 116)


def test_cli_rejects_invalid_steps_selection_without_creating_artifact(tmp_path):
    spec = _spec(tmp_path / "recipe.json")
    target = tmp_path / "none.png"
    for args, message in [(("north", 0, 0, 3, 2), "side must be"),
                          (("left", 0, 0, "0.5", 2), "requires integer"),
                          (("left", 0, 0, 0, 2), "positive width"),
                          (("top", 3, 0, 2, 4), "must fit")]:
        result = _preview(spec, target, "--steps", *args)
        assert result.returncode != 0 and message in json.loads(result.stderr)["error"]
        assert not target.exists()


def test_mark_changes_reports_native_coordinates_and_explicit_rgba(tmp_path):
    def recipe(path, edits):
        ops = [{"op": "pixel", "x": x, "y": 1, "color": c} for x, c in edits]
        path.write_text(json.dumps({"width": 6, "height": 3, "style": "lineless", "ops": ops}))
        return path

    prev = recipe(tmp_path / "prev.json", [(0, "#447799"), (1, "#667788"), (4, "#447799")])
    curr = recipe(tmp_path / "curr.json", [(1, "#66778880"), (2, "#aa8855"), (4, "#447799")])
    sheet = tmp_path / "review.png"
    no_ref = _preview(curr, sheet, "--mark-changes")
    assert no_ref.returncode != 0 and "requires --against" in json.loads(no_ref.stderr)["error"]
    result = _preview(curr, sheet, "--against", prev, "--mark-changes", "--clusters")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    change = report["comparisons"][0]["pixel_changes"]
    assert change["counts"] == {"added": 1, "removed": 1, "modified": 1}
    assert change["examples"]["modified"] == [
        {"x": 1, "y": 1, "before": [102, 119, 136, 255], "after": [102, 119, 136, 128]}]
    assert change["examples"]["removed"][0]["x"] == 0 and change["examples"]["added"][0]["x"] == 2
    with Image.open(sheet) as img:
        x, y = img.width-190, 44+40+4
        assert img.getpixel((x, y)) == (255, 149, 116)
        assert img.getpixel((x+4, y)) == (246, 212, 108)
        assert img.getpixel((x+8, y)) == (102, 223, 242)


def test_value_preview_matches_ramp_and_composites_alpha_before_grayscale(tmp_path):
    recipe = _spec(tmp_path / "red.json", color="#ff0000")
    out = tmp_path / "solid.png"
    result = _preview(recipe, out, "--values", "--background", "#808080", "--zoom", 2)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["values"] == {"metric": "relative luminance (sRGB, D65)",
                                "context": "context", "scales": [1, 2]}
    assert not report["approved"]
    with Image.open(out) as sheet:
        native_x, zoom_x = sheet.width - 172, sheet.width - 86
        # Pure red yields 127, not Pillow's default luma value (76).
        assert sheet.getpixel((native_x + 1, 45)) == (127,) * 3
        assert sheet.getpixel((native_x + 2, 45)) == (128,) * 3
        assert {sheet.getpixel((zoom_x + x, y)) for x in (2, 3) for y in (46, 47)} == {(127,) * 3}
        assert sheet.getpixel((zoom_x + 4, 46)) == (128,) * 3

    # 50%-alpha red over opaque blue displays as (128, 0, 127),
    # which encodes neutral 70; converting foreground and background first
    # would instead blend neutral 127 and neutral 76 to about 102.
    before = _spec(tmp_path / "translucent.json", color="#ff000080")
    scene = tmp_path / "blue.png"
    Image.new("RGB", (12, 8), "#0000ff").save(scene)
    out = tmp_path / "scene.png"
    result = _preview(recipe, out, "--scene", scene, "--at", 5, 3,
                      "--against", before, "--values", "--mark-changes", "--zoom", 2)
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["values"]["context"] == "scene"
    assert payload["comparisons"][0]["pixel_changes"]["counts"]["modified"] == 1
    with Image.open(out) as sheet:
        native_x, zoom_x = sheet.width - 362, sheet.width - 276
        assert sheet.getpixel((84 + 6, 44 + 4)) == (128, 0, 127)
        assert sheet.getpixel((native_x + 6, 44 + 4)) == (70,) * 3
        assert sheet.getpixel((native_x + 7, 44 + 4)) == (76,) * 3
        assert sheet.getpixel((native_x + 6, 44 + 44 + 4)) == (127,) * 3
        assert {sheet.getpixel((zoom_x + x, y)) for x in (12, 13) for y in (52, 53)} == {(70,) * 3}


def test_values_example_recovers_precision_without_changing_the_stroke(tmp_path):
    from pathlib import Path

    sample = Path(__file__).resolve().parents[1] / "samples" / "estudio-valores"
    backdrop, out = tmp_path / "muro.png", tmp_path / "review.png"
    render = subprocess.run(
        [sys.executable, "-m", "pixelai", "render", str(sample / "muro.json"),
         "-o", str(backdrop), "--fresh"], capture_output=True, text=True,
    )
    assert render.returncode == 0, render.stderr
    result = _preview(sample / "runa.json", out, "--fresh", "--against",
                      sample / "runa-isoluminante.json", "--scene", backdrop, "--at", 15, 6, "--values")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["comparisons"][0]["changed_silhouette_pixels"] == 0
    assert report["comparisons"][0]["changed_visible_pixels"] == 30
    with Image.open(out) as sheet:
        # Same stroke and backdrop at the same anchor. On the wall's neutral
        # field, the old top of the rune matches the adjacent stone exactly.
        x = sheet.width - (10 + 160 + 10 + 76) + 20
        assert sheet.getpixel((x, 50)) == sheet.getpixel((x + 1, 50)) == (98,) * 3
        assert sheet.getpixel((x, 182))[0] > sheet.getpixel((x + 1, 182))[0] + 90


def test_reference_png_preserves_native_size_and_stays_out_of_revision_diff(tmp_path):
    recipe = _spec(tmp_path / "recipe.json")
    before = _spec(tmp_path / "before.json", color="#00ff00")
    reference = tmp_path / "reference.png"
    base = Image.new("RGBA", (7, 3), (17, 23, 45, 0))
    base.putpixel((5, 1), (11, 125, 240, 255))
    base.save(reference)
    original = reference.read_bytes()
    output = tmp_path / "review.png"
    result = _preview(recipe, output, "--reference", reference, "--zoom", 2,
                      "--against", before, "--mark-changes", "--clusters", "--values")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["reference"] == {"size": [7, 3], "alpha_bounds": [5, 1, 6, 2], "mode": "visual_only"}
    assert data["comparisons"][0]["kind"] == "same_silhouette"
    assert data["comparisons"][0]["changed_visible_pixels"] == 1
    assert [row["revision"] for row in data["clusters"]] == ["previous", "current"]
    assert data["approved"] is False
    assert reference.read_bytes() == original
    with Image.open(output) as sheet:
        assert sheet.getpixel((15, 45)) == (11, 125, 240)
        assert sheet.getpixel((14, 45)) == (34, 36, 46)
        assert sheet.getpixel((180, 46)) == sheet.getpixel((181, 47)) == (11, 125, 240)
        assert sheet.getpixel((179, 46)) == sheet.getpixel((182, 47)) == (34, 36, 46)


def test_reference_rejects_animation_non_png_and_scene_combination(tmp_path):
    recipe = _spec(tmp_path / "recipe.json")
    plain = tmp_path / "static.png"
    animated = tmp_path / "animated.png"
    renamed = tmp_path / "mislabeled.png"
    output = tmp_path / "review.png"
    first = Image.new("RGBA", (8, 8), "red")
    second = Image.new("RGBA", (8, 8), "blue")
    first.save(plain)
    first.save(animated, save_all=True, append_images=[second], duration=80)
    first.save(renamed, format="GIF")
    for args, error in [
        (("--reference", animated), "single-frame PNG"),
        (("--reference", renamed), "cannot identify image"),
        (("--reference", plain, "--scene", plain, "--at", 0, 0), "cannot be used with --scene"),
        (("--reference", plain, "--mark-changes"), "requires --against"),
    ]:
        result = _preview(recipe, output, *args)
        assert result.returncode == 1
        assert error in json.loads(result.stderr)["error"]
        assert not output.exists()


def test_outline_stage_keeps_key_teeth_and_the_gap_at_native_size(tmp_path):
    from pathlib import Path
    from pixelai.runner import run_spec

    root = Path(__file__).resolve().parents[1] / "samples/revision-de-fallos"
    base, outlined = (root / f"llave-{name}.json" for name in ("silueta", "contorno"))
    result = _preview(outlined, tmp_path / "outline.png", "--against", base,
                      "--outline-check", "--keep-open", 5, 6, "--keep-open", 14, 10)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["outline_check_passed"] and report["approved"] is False
    check = report["comparisons"][0]["outline_check"]
    assert check["body_pixels"] > 0 and check["added_outline_pixels"] > 0
    a, b = [run_spec(json.loads(path.read_text(encoding="utf-8"))) for path in (base, outlined)]
    for x, y in ((12, 10), (16, 11)):
        body = a.get_pixel(x, y)
        assert body[3] == 255 and b.get_pixel(x, y) == body
        assert all(b.get_pixel(u, v)[3] == 255 and b.get_pixel(u, v) != body
                   for u, v in ((x-1, y), (x+1, y), (x, y+1)))
    opening = {(x, y) for x in (5, 6) for y in (6, 7, 8)}
    hole_before = {(x, y) for x in range(4, 8) for y in range(5, 10)}
    assert all(a.get_pixel(x, y)[3] == 0 for x, y in hole_before)
    assert all(b.get_pixel(x, y)[3] == 255 for x, y in hole_before - opening)
    assert all(b.get_pixel(x, y)[3] == 0 for x, y in opening | {(14, 10)})


def test_outline_stage_rejects_replacing_body_with_ink_and_filling_gap(tmp_path):
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "samples/revision-de-fallos"
    base = root / "llave-silueta.json"
    spec = json.loads((root / "llave-contorno.json").read_text(encoding="utf-8"))
    for x, y in [(16, 11), (14, 10), (19, 1)]:
        spec["ops"].append({"op": "pixel", "x": x, "y": y, "color": "ink", "outline": False})
    invalid = tmp_path / "duplicate-ink.json"
    invalid.write_text(json.dumps(spec), encoding="utf-8")
    output = tmp_path / "failed.png"
    result = _preview(invalid, output, "--against", base, "--outline-check", "--keep-open", 14, 10)
    assert result.returncode == 1 and output.is_file()
    report = json.loads(result.stdout)
    assert report["outline_check_passed"] is False and report["approved"] is False
    found = report["comparisons"][0]["outline_check"]
    assert {"x": 16, "y": 11, "reason": "body_changed"} in found["examples"]
    assert {"x": 14, "y": 10, "reason": "gap_filled"} in found["examples"]
    assert {"x": 19, "y": 1, "reason": "outside_one_pixel"} in found["examples"]


def test_outline_stage_requires_a_new_outline_and_valid_baseline_points(tmp_path):
    path = _spec(tmp_path / "original.json")
    invalid = tmp_path / "invalid.png"
    result = _preview(path, invalid, "--against", path, "--outline-check", "--keep-open", 1, 1)
    assert result.returncode == 1 and "--keep-open" in json.loads(result.stderr)["error"]
    assert not invalid.exists()
    unchanged = _preview(path, tmp_path / "same.png", "--against", path, "--outline-check")
    assert unchanged.returncode == 1
    assert json.loads(unchanged.stdout)["comparisons"][0]["outline_check"]["reason"] == "no_outline_added"
