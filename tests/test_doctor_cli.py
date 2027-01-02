"""Unit tests for pixelai doctor and pixelai install CLI."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pixelai.cli import main
from pixelai.doctor_cli import install_agent_config, run_doctor


class TestDoctorAndInstallCLI(unittest.TestCase):
    def test_doctor_health(self) -> None:
        report = run_doctor()
        self.assertTrue(report["ok"])
        names = {c["name"] for c in report["checks"]}
        self.assertIn("python", names)
        self.assertIn("pillow", names)
        self.assertIn("palettes", names)
        self.assertIn("knowledge", names)
        self.assertIn("agent_docs", names)
        self.assertIn("specialized_skills", names)
        self.assertIn("agent_roles", names)
        self.assertEqual(main(["doctor", "--json"]), 0)

    def test_doctor_rejects_python_below_project_minimum(self) -> None:
        version = SimpleNamespace(major=3, minor=10, micro=9)
        with patch("pixelai.doctor_cli.sys.version_info", version):
            report = run_doctor()
        python_check = next(check for check in report["checks"] if check["name"] == "python")
        self.assertFalse(python_check["ok"])

    def test_install_dry_run_and_copy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp).resolve() / "codex-skill"
            dry = install_agent_config("codex", target_override=str(target), dry_run=True)
            self.assertTrue(dry["ok"])
            self.assertFalse(target.exists())
            standalone = target.parent / "pixelai-articulated-rig" / "SKILL.md"
            self.assertIn(str(standalone), dry["files"])
            self.assertFalse(standalone.exists())

            rc = main(["install", "codex", "--target", str(target), "--json"])
            self.assertEqual(rc, 0)
            self.assertTrue((target / "SKILL.md").exists())
            self.assertTrue((target / "docs" / "original-small-sprites.md").exists())
            self.assertTrue((target / "docs" / "cli-para-agentes.md").exists())
            self.assertTrue((target / "docs" / "reconocimiento-de-fallos.md").exists())
            self.assertTrue((target / "skills" / "pixelai-articulated-rig" / "SKILL.md").exists())
            self.assertTrue((target / "skills" / "pixelai-sprite-stack" / "SKILL.md").exists())
            self.assertEqual(standalone.read_bytes(), (target / "skills" / "pixelai-articulated-rig" / "SKILL.md").read_bytes())
            self.assertTrue((target / "roles" / "pixel-critic.md").exists())
            self.assertTrue((target / "hooks" / "inspect_nudge.py").exists())


def test_project_skill_audit_and_repair(tmp_path, capsys):
    import json

    project = ["--project", str(tmp_path), "--json"]
    doctor = ["doctor", "--agent", "antigravity", *project]
    install = ["install", "antigravity", *project]
    assert main(doctor) == 1
    assert json.loads(capsys.readouterr().out)["checks"][-1]["missing"]
    assert main(install + ["--dry-run"]) == 0
    preview = json.loads(capsys.readouterr().out)
    assert not list(tmp_path.iterdir())
    assert Path(preview["target"]) == tmp_path / ".agent/skills/pixelai-tools"
    assert main(install) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["files"] == preview["files"]
    assert main(doctor) == 0
    assert json.loads(capsys.readouterr().out)["checks"][-1]["ok"]
    skill = Path(report["target"]) / "SKILL.md"
    skill.write_text("a local change")
    guide = skill.parent / "docs/criterion.md"
    guide.unlink()
    assert main(doctor) == 1
    audit = json.loads(capsys.readouterr().out)["checks"][-1]
    assert audit["conflicts"] == [str(skill)]
    assert audit["missing"] == [str(guide)]
    assert main(install) == 1
    assert "--force" in json.loads(capsys.readouterr().err)["message"]
    assert not guide.exists() and skill.read_text() == "a local change"
    assert main(install + ["--force"]) == 0
    assert main(doctor) == 0
    assert guide.exists()


def test_project_layouts_and_safe_upgrades(tmp_path):
    from pixelai.managed_files import sync_files

    for agent, folder in {"codex": ".agents/skills", "claude": ".claude/skills",
                          "gemini": ".gemini/skills", "cursor": ".cursor/rules"}.items():
        report = install_agent_config(agent, project=tmp_path, dry_run=True)
        assert Path(report["target"]) == tmp_path / folder / "pixelai-tools"
    assert not list(tmp_path.iterdir())
    sync_files(tmp_path, {"a": b"1"}, "receipt.json")
    change = sync_files(tmp_path, {"a": b"2"}, "receipt.json", dry_run=True)
    assert change["outdated"] == [str(tmp_path / "a")]
    assert (tmp_path / "a").read_bytes() == b"1"
    sync_files(tmp_path, {"a": b"2"}, "receipt.json")
    assert (tmp_path / "a").read_bytes() == b"2"


def test_do_not_install_through_a_project_symlink(tmp_path):
    import pytest

    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (tmp_path / ".agents").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("Directory symlinks unavailable")
    with pytest.raises(ValueError, match="installation link"):
        install_agent_config("codex", project=tmp_path, force=True)
    assert not list(outside.iterdir())


if __name__ == "__main__":
    unittest.main()
