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


if __name__ == "__main__":
    unittest.main()
