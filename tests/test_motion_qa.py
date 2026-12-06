"""Exercise the CLI against real goblin output and intentional metadata/pixel faults."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image
import pytest

from pixelai.motion_qa import review

SOURCE = Path(__file__).resolve().parents[1] / "samples" / "goblin" / "animaciones"


def test_goblin_motion_qa_cli_and_reexported_sockets(tmp_path):
    for name in ("goblin-motion-check.json", "goblin-idle-agresivo-manifest.json",
                 "goblin-idle-agresivo.png", "goblin-acciones-manifest.json", "goblin-acciones.png"):
        shutil.copy(SOURCE / name, tmp_path)
    cmd = [sys.executable, "-m", "pixelai"]
    pre = review(tmp_path / "goblin-motion-check.json")
    assert pre["passed"] and len(pre["checks"]) == 8
    subprocess.run([*cmd, "render", str(SOURCE / "goblin-acciones.json"),
                    "-o", str(tmp_path / "goblin-acciones.png"), "--fresh", "--columns", "8",
                    "--manifest", str(tmp_path / "goblin-acciones-manifest.json")], check=True)
    post = subprocess.run([*cmd, "motion-check", str(tmp_path / "goblin-motion-check.json")],
                          check=True, capture_output=True, text=True)
    assert json.loads(post.stdout) == pre
    with Image.open(tmp_path / "goblin-acciones.png") as reexport, Image.open(SOURCE / "goblin-acciones.png") as ref:
        assert reexport.convert("RGBA").tobytes() == ref.convert("RGBA").tobytes()


def _fixture(path):
    atlas = Image.new("RGBA", (16, 8))
    frames = []
    for i in range(2):
        # Foot shift of one pixel and two individually visible but disconnected sockets.
        for x, y in [(1, 1), (3, 1), (3+i, 6), (5+i, 6)]:
            atlas.putpixel((x+8*i, y), (85, 136, 102, 255))
        frames.append({"id": str(i), "duration_ms": 100, "rect": [8*i, 0, 8, 8],
                       "pivot": [4, 7], "ground_anchor": [4, 7-i], "sort_origin": [4, 7],
                       "sockets": {"hand": [1, 1], "prop": [3, 1], "foot": [3+i, 6]}})
    image = path / "atlas.png"
    atlas.save(image)
    data = {"schema_version": 1, "asset_id": "test", "texture": image.name,
            "texture_sha256": hashlib.sha256(image.read_bytes()).hexdigest(), "frames": frames,
            "clips": {"clip": {"frames": ["0", "1"], "loop": True}}}
    manifest = path / "manifest.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    config = path / "rules.json"
    rules = {"schema_version": 1, "assets": {"a": manifest.name}, "checks": [
        {"id": "plant", "kind": "plant", "asset": "a", "clip": "clip", "socket": "foot",
         "floor_offset_y": -1},
        {"id": "gap", "kind": "connection", "asset": "a", "clip": "clip",
         "frames": [0], "sockets": ["hand", "prop"], "max_px": 1},
        {"id": "separate", "kind": "connection", "asset": "a", "clip": "clip",
         "frames": [0], "sockets": ["hand", "prop"], "max_px": 2},
        {"id": "invisible", "kind": "connection", "asset": "a", "clip": "clip",
         "frames": [0], "sockets": ["hand", "air"], "max_px": 3},
        {"id": "cut", "kind": "transition", "from": {"asset": "a", "clip": "clip"},
         "to": {"asset": "a", "clip": "clip"}},
    ]}
    config.write_text(json.dumps(rules), encoding="utf-8")
    return manifest, config, data, rules


def test_reports_slip_floor_gap_disconnect_and_transition(tmp_path):
    manifest, config, data, rules = _fixture(tmp_path)
    # A missing socket and an annotation put on transparent pixels are different errors.
    data["frames"][0]["sockets"]["air"] = [2, 1]
    rules["checks"].append(
        {"id": "absent", "kind": "connection", "asset": "a", "clip": "clip",
         "frames": [0], "sockets": ["hand", "none"], "max_px": 3})
    manifest.write_text(json.dumps(data), encoding="utf-8")
    config.write_text(json.dumps(rules), encoding="utf-8")
    result = subprocess.run([sys.executable, "-m", "pixelai", "motion-check", str(config)],
                            capture_output=True, text=True)
    assert result.returncode == 1
    report = json.loads(result.stdout)
    assert not report["passed"]
    assert {issue["reason"] for issue in report["issues"]} == {
        "foot_slip", "foot_off_ground", "socket_gap", "disconnected_sockets",
        "socket_off_sprite", "missing_socket", "pose_jump", "ground_jump",
    }
    assert [i["frame"] for i in report["issues"] if i["reason"] == "foot_slip"] == ["1"]


def test_compensated_world_motion_keeps_the_foot_planted(tmp_path):
    manifest, config, data, rules = _fixture(tmp_path)
    data["frames"][1]["ground_anchor"] = [4, 7]
    manifest.write_text(json.dumps(data), encoding="utf-8")
    rules["checks"] = [dict(rules["checks"][0], root_steps=[[-1, 0]])]
    config.write_text(json.dumps(rules), encoding="utf-8")
    assert review(config)["passed"]
    rules["checks"][0]["root_steps"] = []
    config.write_text(json.dumps(rules), encoding="utf-8")
    with pytest.raises(ValueError, match="root_steps"):
        review(config)
