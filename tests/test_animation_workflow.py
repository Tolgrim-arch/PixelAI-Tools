"""The animation gate is part of export and independent visual review."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image

from pixelai.evidence import bind_evidence
from pixelai.review_packet import prepare_packet

ROOT = Path(__file__).resolve().parents[1]


def cli(*args):
    return subprocess.run([sys.executable, "-m", "pixelai", *map(str, args)],
                          capture_output=True, text=True)


def _recipe(blank=False):
    box = {"op": "rect", "x": 5, "y": 5, "w": 6, "h": 6, "color": "#669955"}
    middle = [] if blank else [box, {"op": "pixel", "x": 1, "y": 1, "color": "#bb8866"}]
    return {"width": 18, "height": 18, "style": "lineless", "durations_ms": [100, 100, 100],
            "clips": {"idle": {"frames": [0, 1, 2], "loop": False}},
            "frames": [{"ops": [box]}, {"ops": middle}, {"ops": [box]}]}


def _write(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


def test_render_automatic_advisory_and_strict_gate(tmp_path):
    source = tmp_path / "anim.json"
    _write(source, _recipe())
    image, evidence, meta = (tmp_path / n for n in ("anim.png", "reviews/qa.png", "atlas.json"))
    default = cli("render", source, "-o", image, "--json")
    assert default.returncode == 0 and image.is_file()
    default_report = json.loads(default.stdout)["animation_qa"]
    assert [f["code"] for f in default_report["issues"]] == ["stray_pixel"]
    assert default_report["gate_passed"]
    original = image.read_bytes()
    strict = cli("render", source, "-o", image, "--meta", meta, "--qa-strict",
                 "--qa-sheet", evidence, "--json")
    assert strict.returncode == 1 and image.read_bytes() == original and not meta.exists()
    data = json.loads(strict.stdout)
    assert not data["exported"] and list(data["artifacts"]) == ["animation_qa_sheet"]
    assert not data["animation_qa"]["gate_passed"] and "[QA] Animation export blocked" in strict.stderr
    with Image.open(evidence) as image_out:
        assert image_out.size[0] == 600


def test_render_uses_inherited_vfx_profile_and_explicit_override(tmp_path):
    parent = tmp_path / "parent.json"
    _write(parent, dict(_recipe(blank=True), animation_qa={"profile": "vfx", "strict": True}))
    child = tmp_path / "child.json"
    _write(child, {"extends": "parent.json", "style": "lineless"})
    png = tmp_path / "out.png"
    accepted = cli("render", child, "-o", png, "--json")
    assert accepted.returncode == 0
    assert json.loads(accepted.stdout)["animation_qa"]["profile"] == "vfx"
    rejected = cli("render", child, "-o", png, "--animation-qa", "sprite", "--json")
    assert rejected.returncode == 1
    assert json.loads(rejected.stdout)["animation_qa"]["issues"][0]["code"] == "empty_frame"
    bypassed = cli("render", child, "-o", png, "--animation-qa", "off", "--json")
    assert bypassed.returncode == 0 and "animation_qa" not in json.loads(bypassed.stdout)
    assert cli("render", child, "-o", png, "--animation-qa", "off", "--qa-strict").returncode == 1


def test_qa_sheet_paths_and_recipe_validation(tmp_path):
    source = tmp_path / "anim.json"
    _write(source, _recipe())
    image = tmp_path / "anim.png"
    assert cli("render", source, "-o", image, "--qa-sheet", image).returncode != 0
    assert not image.exists()
    assert cli("render", source, "-o", image, "--qa-sheet", source).returncode != 0
    assert json.loads(source.read_text(encoding="utf-8")) == _recipe()
    _write(source, dict(_recipe(), animation_qa={"ignore": ["a_typo"]}))
    bad = cli("validate", source)
    assert bad.returncode != 0 and "Unknown visual finding" in bad.stderr


def test_render_integrates_timing_and_declared_vfx(tmp_path):
    source = ROOT / "samples" / "pixel-burst" / "cristal.json"
    out = tmp_path / "cristal.gif"
    rendered = cli("render", source, "-o", out, "--fresh", "--qa-strict", "--json")
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)["animation_qa"]
    assert report["strict"] and report["gate_passed"]
    assert report["clips"][0] == {"name": "cristal", "frames": 8, "loop": False, "duration_ms": 1130}


def test_independent_review_packet_contains_machine_findings_but_not_approval(tmp_path):
    sample = ROOT / "samples" / "animation-check" / "goblin-fallos.gif"
    shutil.copy(sample, tmp_path)
    name = sample.name
    construction = {"image_path": name, "evidence": bind_evidence(tmp_path, [{"path": name}])}
    packet = prepare_packet(tmp_path, {"category": "creature"}, construction, "art_review")
    assert packet["animation_diagnostics"]["summary"] == {"error": 1, "warning": 5}
    assert packet["observation_status"] == "not_attested"
    again = prepare_packet(tmp_path, {"category": "creature"}, construction, "art_review")
    assert again["packet_id"] == packet["packet_id"]


def test_render_gif_scale_rejects_other_formats_and_keeps_strict_native_check(tmp_path):
    recipe = tmp_path / "flicker.json"
    recipe.write_text(json.dumps({
        "width": 16, "height": 16, "style": "lineless",
        "ops": [{"op": "rect", "x": 3, "y": 3, "w": 5, "h": 5,
                 "filled": True, "color": "#5CA18C"}],
        "frames": [{}, {"ops": [{"op": "pixel", "x": 12, "y": 12, "color": "#A9EAC7"}]}, {}],
    }))
    argv = ("render", recipe, "--gif-scale", 4)
    other = tmp_path / "bad.png"
    r = cli(*argv, "-o", other)
    assert r.returncode != 0 and "--gif-scale requires a .gif output" in r.stderr
    assert not other.exists()

    gif = tmp_path / "bad.gif"
    r = cli(*argv, "--qa-strict", "--json", "-o", gif)
    assert r.returncode == 1 and not gif.exists()
    issues = json.loads(r.stdout)["animation_qa"]["issues"]
    assert any(i["code"] == "stray_pixel" and i["metrics"]["pixels"] == [[12, 12]] for i in issues)
