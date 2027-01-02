"""Environment diagnostics (`pixelai doctor`) and AI-agent setup (`pixelai install`)."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import List

from PIL import __version__ as PIL_VERSION

from pixelai import __version__
from pixelai.knowledge_cli import KNOWLEDGE_TOPICS
from pixelai.managed_files import sync_files
from pixelai.palettes import list_palettes

_PROJECT_SKILLS = {
    "claude": ".claude/skills",
    "codex": ".agents/skills",
    "gemini": ".gemini/skills",
    "antigravity": ".agent/skills",
    "cursor": ".cursor/rules",
}
SUPPORTED_AGENTS = tuple(_PROJECT_SKILLS)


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


def run_doctor(agent=None, project=None, target_override=None) -> dict:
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
        "ok": int(PIL_VERSION.split(".")[0]) >= 10,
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

    if agent:
        audit = install_agent_config(agent, target_override, dry_run=True, project=project)
        checks.append({
            "name": "installed_skill", "ok": audit["current"], "detail": audit["target"],
            **{key: audit[key] for key in ("missing", "outdated", "conflicts")},
            "fix": "Review install --dry-run for this agent and destination, then install again.",
        })
    elif project or target_override:
        raise ValueError("Use doctor --agent NAME with --project or --target.")
    all_ok = all(c["ok"] for c in checks)
    return {
        "ok": all_ok,
        "version": __version__,
        "checks": checks,
    }


def _destination(agent, target, project):
    if agent not in SUPPORTED_AGENTS:
        raise ValueError(f"Unsupported agent {agent!r}. Choose from: {', '.join(SUPPORTED_AGENTS)}")
    if project is not None:
        if target is not None:
            raise ValueError("Choose --project or --target")
        root = Path(project).expanduser().resolve()
        if not root.is_dir():
            raise ValueError(f"Expected an existing project directory: {root}")
        return root, root / _PROJECT_SKILLS[agent] / "pixelai-tools"
    if target:
        dest = Path(target).expanduser().absolute()
        if not dest.name or ".." in dest.parts:
            raise ValueError("Choose a specific skill directory as --target")
        return dest.parent.resolve(), dest.parent.resolve() / dest.name
    root = Path.home().resolve()
    folder = {"codex": ".codex/skills", "antigravity": ".gemini/antigravity/skills"}
    return root, root / folder.get(agent, _PROJECT_SKILLS[agent]) / "pixelai-tools"


def _skill_files(root: Path, dest: Path, agent: str) -> dict[str, bytes]:
    source = _agent_assets_root()
    paths = {
        dest / "SKILL.md": source / "SKILL.md",
        dest / "hooks/inspect_nudge.py": source / ".agents/hooks/inspect_nudge.py",
    }
    for folder in ("docs", "skills", ".agents/roles"):
        base = source / folder
        if not base.is_dir():
            raise FileNotFoundError(f"Required agent integration assets are missing: {base}")
        for path in sorted(base.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                paths[dest / base.name / path.relative_to(base)] = path
    if agent != "cursor":
        rig = Path("pixelai-articulated-rig/SKILL.md")
        paths[dest.parent / rig] = source / "skills" / rig
    return {path.relative_to(root).as_posix(): src.read_bytes() for path, src in paths.items()}


def install_agent_config(agent: str, target_override: str | None = None, dry_run: bool = False,
                         *, project=None, force=False) -> dict:
    """Install or verify only the files shipped with the selected skill."""
    root, dest = _destination(agent, target_override, project)
    receipt = (dest / ".pixelai-install.json").relative_to(root).as_posix()
    status = sync_files(root, _skill_files(root, dest, agent), receipt, dry_run=dry_run, force=force)
    return {"ok": True, "agent": agent, "target": str(dest), "dry_run": dry_run, **status}


def _cmd_doctor(args: argparse.Namespace) -> int:
    report = run_doctor(args.agent, args.project, args.target)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"pixelai-tools v{report['version']} doctor")
        for c in report["checks"]:
            mark = "OK" if c["ok"] else "FAIL"
            print(f"  [{mark}] {c['name']}: {c['detail']}")
            if not c["ok"] and "fix" in c:
                print("  " + c["fix"])
    return 0 if report["ok"] else 1


def _cmd_install(args: argparse.Namespace) -> int:
    res = install_agent_config(args.agent, args.target, args.dry_run, project=args.project, force=args.force)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        prefix = "[DRY-RUN] Would install" if res["dry_run"] else "Installed"
        print(f"{prefix} pixelai-tools for {res['agent']} -> {res['target']} ({len(res['files'])} files)")
        if args.dry_run:
            for kind in ("missing", "outdated", "conflicts"):
                print(f"  {kind}: {len(res[kind])}")
            for path in res["conflicts"]:
                print(f"    {path}")
    return 0


def _location(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--target", help="Custom skill directory. The rig skill is installed alongside it.")
    group.add_argument("--project", help="Existing project root for project-local skills. Defaults to user scope.")


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register `pixelai doctor` and `pixelai install` subcommands."""
    doc_p = subparsers.add_parser(
        "doctor",
        help="Check Python, Pillow, palettes, craft knowledge, and agent integration health.",
    )
    doc_p.add_argument("--json", action="store_true", help="Output diagnostic report as JSON.")
    doc_p.add_argument("--agent", choices=SUPPORTED_AGENTS, help="Compare installed instructions with the bundled files.")
    _location(doc_p)
    doc_p.set_defaults(func=_cmd_doctor)

    inst_p = subparsers.add_parser(
        "install",
        help="Install PixelAI-Tools skill, role playbooks, and inspection hook for an AI coding agent.",
    )
    inst_p.add_argument("agent", choices=SUPPORTED_AGENTS, help="Target AI coding agent.")
    _location(inst_p)
    inst_p.add_argument("--force", action="store_true", help="Replace local edits at listed skill files after review.")
    inst_p.add_argument("--dry-run", action="store_true", help="Show files that would be installed without writing.")
    inst_p.add_argument("--json", action="store_true", help="Output result as JSON.")
    inst_p.set_defaults(func=_cmd_install)
