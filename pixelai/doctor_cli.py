"""Environment diagnostics (`pixelai doctor`) and AI-agent setup (`pixelai install`)."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Dict, List

from PIL import __version__ as PIL_VERSION

from pixelai import __version__
from pixelai.knowledge_cli import KNOWLEDGE_TOPICS
from pixelai.palettes import list_palettes

SUPPORTED_AGENTS = ("claude", "codex", "gemini", "cursor")


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _agent_assets_root() -> Path:
    source_root = _repo_root()
    if (source_root / "SKILL.md").is_file():
        return source_root
    packaged_root = Path(__file__).resolve().parent / "agent_assets"
    if (packaged_root / "SKILL.md").is_file():
        return packaged_root
    return source_root


def run_doctor() -> dict:
    """Verify Python, Pillow, CLI entry point, knowledge base, palettes, and agent assets."""
    root = _agent_assets_root()
    checks: List[dict] = []

    py_version = (sys.version_info.major, sys.version_info.minor, sys.version_info.micro)
    py_ok = py_version >= (3, 11, 0)
    checks.append({
        "name": "python",
        "ok": py_ok,
        "detail": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
    })

    checks.append({
        "name": "pillow",
        "ok": True,
        "detail": PIL_VERSION,
    })

    pal_count = len(list_palettes())
    checks.append({
        "name": "palettes",
        "ok": pal_count > 0,
        "detail": f"{pal_count} built-in palettes",
    })

    kn_count = len(KNOWLEDGE_TOPICS)
    checks.append({
        "name": "knowledge",
        "ok": kn_count > 0,
        "detail": f"{kn_count} craft topics",
    })

    skill_file = root / "SKILL.md"
    checks.append({
        "name": "skill_doc",
        "ok": skill_file.exists(),
        "detail": str(skill_file) if skill_file.exists() else "SKILL.md not found",
    })

    docs_dir = root / "docs"
    doc_files = list(docs_dir.glob("*.md")) if docs_dir.is_dir() else []
    checks.append({
        "name": "agent_docs",
        "ok": bool(doc_files),
        "detail": f"{len(doc_files)} guide documents" if doc_files else "agent docs not found",
    })

    skills_dir = root / "skills"
    skill_files = sorted(skills_dir.glob("*/SKILL.md")) if skills_dir.is_dir() else []
    checks.append({
        "name": "specialized_skills",
        "ok": bool(skill_files),
        "detail": f"{len(skill_files)} specialized playbooks" if skill_files else "skill playbooks not found",
    })

    roles_dir = root / ".agents" / "roles"
    role_files = sorted(roles_dir.glob("*.md")) if roles_dir.exists() else []
    checks.append({
        "name": "agent_roles",
        "ok": len(role_files) > 0,
        "detail": f"{len(role_files)} role playbooks in {roles_dir}",
    })

    hook_file = root / ".agents" / "hooks" / "inspect_nudge.py"
    checks.append({
        "name": "inspect_hook",
        "ok": hook_file.exists(),
        "detail": str(hook_file) if hook_file.exists() else "inspect_nudge.py not found",
    })

    cli_bin = shutil.which("pixelai")
    checks.append({
        "name": "cli_on_path",
        "ok": True,  # python -m pixelai.cli always works even if not pip-installed on PATH
        "detail": cli_bin or "not on PATH (invoke via `python -m pixelai.cli`)",
    })

    all_ok = all(c["ok"] for c in checks)
    return {
        "ok": all_ok,
        "version": __version__,
        "checks": checks,
    }


def _agent_target_dir(agent: str, target_override: str | None) -> Path:
    if target_override:
        return Path(target_override).expanduser().resolve()
    home = Path.home()
    mapping: Dict[str, Path] = {
        "claude": home / ".claude" / "skills" / "pixelai-tools",
        "codex": home / ".codex" / "skills" / "pixelai-tools",
        "gemini": home / ".gemini" / "skills" / "pixelai-tools",
        "cursor": home / ".cursor" / "rules" / "pixelai-tools",
    }
    return mapping[agent]


def install_agent_config(agent: str, target_override: str | None = None, dry_run: bool = False) -> dict:
    """Install SKILL.md and agent role playbooks for a supported coding agent."""
    if agent not in SUPPORTED_AGENTS:
        raise ValueError(f"Unsupported agent {agent!r}. Choose from: {', '.join(SUPPORTED_AGENTS)}")

    root = _agent_assets_root()
    dest = _agent_target_dir(agent, target_override)
    planned: List[str] = []

    src_skill = root / "SKILL.md"
    docs_dir = root / "docs"
    skills_dir = root / "skills"
    roles_dir = root / ".agents" / "roles"
    hook_src = root / ".agents" / "hooks" / "inspect_nudge.py"
    missing = [
        path for path in (src_skill, docs_dir, skills_dir, roles_dir, hook_src)
        if not path.exists()
    ]
    if missing:
        raise FileNotFoundError(
            "Required agent integration assets are missing: "
            + ", ".join(str(path) for path in missing)
        )

    if src_skill.is_file():
        planned.append(str(dest / "SKILL.md"))
    for source, target in ((docs_dir, dest / "docs"), (skills_dir, dest / "skills")):
        if source.is_dir():
            planned.extend(
                str(target / path.relative_to(source))
                for path in sorted(source.rglob("*"))
                if path.is_file()
            )
    if roles_dir.is_dir():
        planned.extend(str(dest / "roles" / role.name) for role in sorted(roles_dir.glob("*.md")))
    if hook_src.is_file():
        planned.append(str(dest / "hooks" / hook_src.name))

    rig_skill = skills_dir / "pixelai-articulated-rig" / "SKILL.md"
    standalone_rig = agent in ("claude", "codex", "gemini") and rig_skill.is_file()
    if standalone_rig:
        planned.append(str(dest.parent / "pixelai-articulated-rig" / "SKILL.md"))

    if not dry_run:
        dest.mkdir(parents=True, exist_ok=True)
        if src_skill.is_file():
            shutil.copy2(src_skill, dest / "SKILL.md")
        for source, target in ((docs_dir, dest / "docs"), (skills_dir, dest / "skills")):
            if source.is_dir():
                shutil.copytree(source, target, dirs_exist_ok=True)
        if roles_dir.exists():
            (dest / "roles").mkdir(parents=True, exist_ok=True)
            for rf in sorted(roles_dir.glob("*.md")):
                shutil.copy2(rf, dest / "roles" / rf.name)
        if hook_src.exists():
            (dest / "hooks").mkdir(parents=True, exist_ok=True)
            shutil.copy2(hook_src, dest / "hooks" / "inspect_nudge.py")
        if standalone_rig:
            standalone_dest = dest.parent / "pixelai-articulated-rig"
            standalone_dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(rig_skill, standalone_dest / "SKILL.md")

    return {
        "ok": True,
        "agent": agent,
        "target": str(dest),
        "dry_run": dry_run,
        "files": planned,
    }


def _cmd_doctor(args: argparse.Namespace) -> int:
    report = run_doctor()
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"pixelai-tools v{report['version']} doctor")
        for c in report["checks"]:
            mark = "OK" if c["ok"] else "FAIL"
            print(f"  [{mark}] {c['name']}: {c['detail']}")
    return 0 if report["ok"] else 1


def _cmd_install(args: argparse.Namespace) -> int:
    res = install_agent_config(args.agent, target_override=args.target, dry_run=args.dry_run)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        prefix = "[DRY-RUN] Would install" if res["dry_run"] else "Installed"
        print(f"{prefix} pixelai-tools for {res['agent']} -> {res['target']} ({len(res['files'])} files)")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register `pixelai doctor` and `pixelai install` subcommands."""
    doc_p = subparsers.add_parser(
        "doctor",
        help="Check Python, Pillow, palettes, craft knowledge, and agent integration health.",
    )
    doc_p.add_argument("--json", action="store_true", help="Output diagnostic report as JSON.")
    doc_p.set_defaults(func=_cmd_doctor)

    inst_p = subparsers.add_parser(
        "install",
        help="Install PixelAI-Tools skill, role playbooks, and inspection hook for an AI coding agent.",
    )
    inst_p.add_argument("agent", choices=SUPPORTED_AGENTS, help="Target AI coding agent.")
    inst_p.add_argument("--target", default=None, help="Optional custom target directory.")
    inst_p.add_argument("--dry-run", action="store_true", help="Show files that would be installed without writing.")
    inst_p.add_argument("--json", action="store_true", help="Output result as JSON.")
    inst_p.set_defaults(func=_cmd_install)
