"""Declarative command pipelines for automation clients.

The pipeline format keeps orchestration data in a portable JSON file while
leaving each operation in the normal PixelAI command parser. Validation parses
every step without invoking a handler, so ``--dry-run`` has no side effects.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
from pathlib import Path
from typing import Any


PIPELINE_SCHEMA_VERSION = 1


def _load_plan(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version", 1) != PIPELINE_SCHEMA_VERSION:
        raise ValueError(f"pipeline must be an object with schema_version {PIPELINE_SCHEMA_VERSION}")
    steps = data.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError("pipeline steps must be a non-empty array")

    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, raw in enumerate(steps, start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"pipeline step {index} must be an object")
        step_id = raw.get("id", f"step-{index}")
        argv = raw.get("args", raw.get("command"))
        if not isinstance(step_id, str) or not step_id.strip():
            raise ValueError(f"pipeline step {index} has an invalid id")
        if step_id in seen:
            raise ValueError(f"pipeline step id is repeated: {step_id}")
        if not isinstance(argv, list) or not argv or not all(isinstance(item, str) for item in argv):
            raise ValueError(f"pipeline step {step_id} args must be a non-empty string array")
        if argv[0] in {"pipeline", "commands"} and argv[0] == "pipeline":
            raise ValueError("nested pipeline execution is not allowed")
        seen.add(step_id)
        normalized.append({"id": step_id, "args": argv})
    return normalized


def _validate_step(parser: argparse.ArgumentParser, step: dict[str, Any]) -> dict[str, Any]:
    argv = step["args"]
    diagnostics = io.StringIO()
    try:
        with contextlib.redirect_stderr(diagnostics):
            parsed = parser.parse_args(argv)
    except SystemExit as exc:
        diagnostic = diagnostics.getvalue().strip().splitlines()
        message = diagnostic[-1] if diagnostic else "arguments could not be parsed"
        return {
            "id": step["id"], "args": argv, "valid": False,
            "exit_code": int(exc.code) if isinstance(exc.code, int) else 2,
            "error_code": "invalid_arguments",
            "error": message,
        }
    return {
        "id": step["id"], "args": argv, "valid": True,
        "command": argv[0],
        "supports_json": bool(getattr(parsed, "json", False) or "--json" in argv),
    }


def _run_step(step: dict[str, Any]) -> dict[str, Any]:
    from pixelai.cli import main as cli_main

    stdout = io.StringIO()
    stderr = io.StringIO()
    return_code = 1
    try:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            return_code = cli_main(step["args"])
    except SystemExit as exc:
        return_code = int(exc.code) if isinstance(exc.code, int) else 1

    raw_stdout = stdout.getvalue()
    raw_stderr = stderr.getvalue()
    result: dict[str, Any] = {
        "id": step["id"], "args": step["args"], "ok": return_code == 0,
        "exit_code": return_code,
    }
    if raw_stdout:
        try:
            result["result"] = json.loads(raw_stdout)
        except json.JSONDecodeError:
            result["stdout"] = raw_stdout
    if raw_stderr:
        try:
            result["error"] = json.loads(raw_stderr)
        except json.JSONDecodeError:
            result["stderr"] = raw_stderr
    return result


def execute_pipeline(plan_path: str | Path, *, dry_run: bool = False,
                     continue_on_error: bool = False) -> dict[str, Any]:
    from pixelai.cli import build_parser

    path = Path(plan_path)
    steps = _load_plan(path)
    parser = build_parser()
    validated = [_validate_step(parser, step) for step in steps]
    invalid = [step for step in validated if not step["valid"]]
    if invalid or dry_run:
        return {
            "ok": not invalid,
            "schema_version": PIPELINE_SCHEMA_VERSION,
            "plan": str(path.resolve()),
            "dry_run": dry_run,
            "steps": validated,
        }

    results: list[dict[str, Any]] = []
    for step in steps:
        result = _run_step(step)
        results.append(result)
        if not result["ok"] and not continue_on_error:
            break
    return {
        "ok": all(result["ok"] for result in results) and len(results) == len(steps),
        "schema_version": PIPELINE_SCHEMA_VERSION,
        "plan": str(path.resolve()),
        "dry_run": False,
        "steps": results,
    }


def register(subparsers: argparse._SubParsersAction) -> None:
    pipeline = subparsers.add_parser(
        "pipeline",
        help="Validate or execute a reproducible JSON sequence of PixelAI commands.",
        description=(
            "Run a JSON pipeline with steps such as "
            '{"id":"render","args":["render","spec.json","-o","out.png","--json"]}. '
            "Use --dry-run to validate every step without invoking it."
        ),
    )
    pipeline.add_argument("plan", help="Pipeline JSON file.")
    pipeline.add_argument("--dry-run", action="store_true", help="Parse all steps without running them.")
    pipeline.add_argument("--continue-on-error", action="store_true", help="Run later steps after a failed step.")
    pipeline.add_argument("--json", action="store_true", help="Print the pipeline report as JSON.")

    def emit(args: argparse.Namespace) -> int:
        report = execute_pipeline(
            args.plan,
            dry_run=args.dry_run,
            continue_on_error=args.continue_on_error,
        )
        if args.json:
            print(json.dumps(report, ensure_ascii=True, indent=2))
        else:
            status = "ok" if report["ok"] else "failed"
            print(f"Pipeline {status}: {len(report['steps'])} step(s)")
        if report["ok"]:
            return 0
        return 2 if args.dry_run or any(not step.get("valid", True) for step in report["steps"]) else 1

    pipeline.set_defaults(func=emit)
