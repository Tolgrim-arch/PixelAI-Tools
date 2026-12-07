"""Declarative command pipelines for automation clients.

The pipeline format keeps orchestration data in a portable JSON file while
leaving each operation in the normal PixelAI command parser. Validation parses
every step without invoking a handler, so ``--dry-run`` has no side effects.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
from typing import Any


PIPELINE_SCHEMA_VERSION = 1
RUN_SCHEMA_VERSION = 1
OUTPUT_ARGUMENTS = {
    "output", "meta", "manifest", "overlay", "extract_palette", "html",
    "gif", "normals", "emissive", "materials", "bake", "contact_sheet",
    "qa_sheet", "review_sheet", "palette_output", "sheet_output",
}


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


def _validate_step(parser: argparse.ArgumentParser, step: dict[str, Any], *,
                   protect_existing: bool = False,
                   skip_existing_check: bool = False) -> dict[str, Any]:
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
    outputs = []
    if protect_existing and not skip_existing_check:
        pending = [parser]
        seen_parsers = set()
        while pending:
            current = pending.pop()
            if id(current) in seen_parsers:
                continue
            seen_parsers.add(id(current))
            for action in current._actions:
                if isinstance(action, argparse._SubParsersAction):
                    pending.extend(action.choices.values())
                elif action.dest in OUTPUT_ARGUMENTS:
                    value = getattr(parsed, action.dest, None)
                    values = value if isinstance(value, list) else [value]
                    outputs.extend(str(item) for item in values if isinstance(item, (str, Path)))
        existing = sorted({str(Path(item).resolve()) for item in outputs if Path(item).exists()})
        if existing:
            return {
                "id": step["id"], "args": argv, "valid": False,
                "exit_code": 2, "error_code": "output_exists",
                "error": "output path already exists: " + ", ".join(existing),
                "existing_outputs": existing,
            }
    return {
        "id": step["id"], "args": argv, "valid": True,
        "command": argv[0],
        "supports_json": bool(getattr(parsed, "json", False) or "--json" in argv),
        "outputs": outputs,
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


def _plan_digest(steps: list[dict[str, Any]]) -> str:
    encoded = json.dumps(steps, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _save_run(path: Path, state: dict[str, Any]) -> None:
    """Atomically replace the run journal so interruption cannot truncate it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(state, stream, ensure_ascii=True, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, path)
    except BaseException:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def _load_run(path: Path, *, digest: str, step_ids: list[str]) -> dict[str, Any]:
    state = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(state, dict) or state.get("schema_version") != RUN_SCHEMA_VERSION:
        raise ValueError("run journal has an unsupported schema")
    if state.get("plan_sha256") != digest or state.get("step_ids") != step_ids:
        raise ValueError("run journal belongs to a different pipeline plan; use a new --state path")
    records = state.get("steps")
    if not isinstance(records, dict):
        raise ValueError("run journal has invalid step records")
    return state


def execute_pipeline(plan_path: str | Path, *, dry_run: bool = False,
                     continue_on_error: bool = False, state_path: str | Path | None = None,
                     resume: bool = False, protect_existing: bool = False) -> dict[str, Any]:
    from pixelai.cli import build_parser

    path = Path(plan_path)
    steps = _load_plan(path)
    journal_path = Path(state_path) if state_path is not None else path.with_suffix(path.suffix + ".run.json")
    digest = _plan_digest(steps)
    step_ids = [step["id"] for step in steps]
    state = None
    if resume:
        if not journal_path.is_file():
            raise ValueError(f"cannot resume: run journal does not exist: {journal_path}")
        state = _load_run(journal_path, digest=digest, step_ids=step_ids)
    completed = {
        step_id for step_id, record in (state or {}).get("steps", {}).items()
        if isinstance(record, dict) and record.get("status") == "succeeded"
    }
    parser = build_parser()
    validated = [
        _validate_step(parser, step, protect_existing=protect_existing,
                       skip_existing_check=step["id"] in completed)
        for step in steps
    ]
    invalid = [step for step in validated if not step["valid"]]
    if invalid or dry_run:
        return {
            "ok": not invalid,
            "schema_version": PIPELINE_SCHEMA_VERSION,
            "plan": str(path.resolve()),
            "dry_run": dry_run,
            "protect_existing": protect_existing,
            "steps": validated,
        }

    if not resume:
        state = {
            "schema_version": RUN_SCHEMA_VERSION,
            "plan_sha256": digest,
            "step_ids": step_ids,
            "status": "running",
            "steps": {},
        }
        _save_run(journal_path, state)

    results: list[dict[str, Any]] = []
    for step in steps:
        prior = state["steps"].get(step["id"])
        if resume and isinstance(prior, dict) and prior.get("status") == "succeeded":
            results.append({**prior["result"], "resumed": True})
            continue
        state["status"] = "running"
        state["steps"][step["id"]] = {"status": "running", "args": step["args"]}
        _save_run(journal_path, state)
        result = _run_step(step)
        results.append(result)
        state["steps"][step["id"]] = {
            "status": "succeeded" if result["ok"] else "failed",
            "args": step["args"],
            "result": result,
        }
        _save_run(journal_path, state)
        if not result["ok"] and not continue_on_error:
            break
    complete = len(results) == len(steps) and all(result["ok"] for result in results)
    state["status"] = "succeeded" if complete else "failed"
    _save_run(journal_path, state)
    return {
        "ok": complete,
        "schema_version": PIPELINE_SCHEMA_VERSION,
        "plan": str(path.resolve()),
        "dry_run": False,
        "resumed": resume,
        "protect_existing": protect_existing,
        "state_file": str(journal_path.resolve()),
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
    pipeline.add_argument("--state", help="Run journal path (default: <plan>.run.json).")
    pipeline.add_argument("--resume", action="store_true", help="Resume from the journal, skipping steps recorded as successful.")
    pipeline.add_argument("--protect-existing", action="store_true", help="Reject outputs that already exist during preflight.")
    pipeline.add_argument("--json", action="store_true", help="Print the pipeline report as JSON.")

    def emit(args: argparse.Namespace) -> int:
        report = execute_pipeline(
            args.plan,
            dry_run=args.dry_run,
            continue_on_error=args.continue_on_error,
            state_path=args.state,
            resume=args.resume,
            protect_existing=args.protect_existing,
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
