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
