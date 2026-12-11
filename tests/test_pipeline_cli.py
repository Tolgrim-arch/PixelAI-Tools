"""Tests for declarative agent command pipelines."""

from __future__ import annotations

import json

from pixelai.cli import main


def _write_plan(path, steps):
    path.write_text(json.dumps({"schema_version": 1, "steps": steps}), encoding="utf-8")


def test_pipeline_dry_run_validates_every_step_without_running(capsys, tmp_path):
    plan = tmp_path / "plan.json"
    _write_plan(plan, [
        {"id": "catalog", "args": ["commands", "--json"]},
        {"id": "bad", "args": ["render", "missing.json"]},
    ])

    assert main(["pipeline", str(plan), "--dry-run", "--json"]) == 2
    captured = capsys.readouterr()
    report = json.loads(captured.out)
    assert captured.err == ""
    assert report["dry_run"] is True and report["ok"] is False
    assert [step["id"] for step in report["steps"]] == ["catalog", "bad"]
    assert report["steps"][0]["valid"] is True
    assert report["steps"][1]["valid"] is False
    assert report["steps"][1]["error_code"] == "invalid_arguments"
    assert "--output" in report["steps"][1]["error"]


def test_pipeline_runs_json_steps_and_returns_each_result(capsys, tmp_path):
    plan = tmp_path / "plan.json"
    _write_plan(plan, [
        {"id": "catalog", "args": ["commands", "--json"]},
    ])

    assert main(["pipeline", str(plan), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] is True and report["dry_run"] is False
    assert report["steps"][0]["ok"] is True
    assert report["steps"][0]["result"]["schema_version"] == 1


def test_pipeline_rejects_nested_pipeline(capsys, tmp_path):
    plan = tmp_path / "plan.json"
    _write_plan(plan, [{"id": "nested", "args": ["pipeline", "other.json"]}])

    assert main(["pipeline", str(plan), "--dry-run", "--json"]) == 1
    error = json.loads(capsys.readouterr().err)
    assert error["error_code"] == "execution_error"
    assert "nested pipeline" in error["message"]


def test_pipeline_journals_steps_and_resume_skips_successes(tmp_path, monkeypatch):
    from pixelai import pipeline_cli

    plan = tmp_path / "plan.json"
    _write_plan(plan, [
        {"id": "first", "args": ["commands", "--json"]},
        {"id": "second", "args": ["commands", "workflow", "--json"]},
    ])
    calls = []

    def fail_second_once(step):
        calls.append(step["id"])
        return {"id": step["id"], "args": step["args"], "ok": step["id"] == "first" or len(calls) > 2,
                "exit_code": 0 if step["id"] == "first" or len(calls) > 2 else 1}

    monkeypatch.setattr(pipeline_cli, "_run_step", fail_second_once)
    first = pipeline_cli.execute_pipeline(plan)
    assert first["ok"] is False
    assert calls == ["first", "second"]
    journal = json.loads((tmp_path / "plan.json.run.json").read_text(encoding="utf-8"))
    assert journal["status"] == "failed"
    assert journal["steps"]["first"]["status"] == "succeeded"

    resumed = pipeline_cli.execute_pipeline(plan, resume=True)
    assert resumed["ok"] is True and resumed["resumed"] is True
    assert [step.get("resumed", False) for step in resumed["steps"]] == [True, False]
    assert calls == ["first", "second", "second"]


def test_pipeline_resume_rejects_changed_plan(tmp_path):
    from pixelai.pipeline_cli import execute_pipeline

    plan = tmp_path / "plan.json"
    _write_plan(plan, [{"id": "first", "args": ["commands", "--json"]}])
    execute_pipeline(plan)
    _write_plan(plan, [{"id": "first", "args": ["commands", "workflow", "--json"]}])
    try:
        execute_pipeline(plan, resume=True)
    except ValueError as exc:
        assert "different pipeline plan" in str(exc)
    else:
        raise AssertionError("changed plans must not reuse an old journal")


def test_protect_existing_blocks_pipeline_before_any_step_runs(tmp_path, monkeypatch):
    from pixelai import pipeline_cli

    plan = tmp_path / "plan.json"
    existing = tmp_path / "already.png"
    existing.write_bytes(b"keep")
    _write_plan(plan, [{"id": "render", "args": [
        "render", "missing.json", "-o", str(existing), "--json",
    ]}])
    called = []
    monkeypatch.setattr(pipeline_cli, "_run_step", lambda step: called.append(step) or {"ok": True})

    report = pipeline_cli.execute_pipeline(plan, dry_run=True, protect_existing=True)
    assert report["ok"] is False
    assert report["steps"][0]["error_code"] == "output_exists"
    assert report["steps"][0]["existing_outputs"] == [str(existing)]
    assert called == []


def test_resume_with_protect_existing_allows_outputs_of_completed_steps(tmp_path, monkeypatch):
    from pixelai import pipeline_cli

    plan = tmp_path / "plan.json"
    completed_output = tmp_path / "completed.png"
    pending_output = tmp_path / "pending.png"
    _write_plan(plan, [
        {"id": "done", "args": ["render", "source.json", "-o", str(completed_output), "--json"]},
        {"id": "retry", "args": ["render", "source.json", "-o", str(pending_output), "--json"]},
    ])
    calls = []

    def run(step):
        calls.append(step["id"])
        if step["id"] == "done":
            completed_output.write_bytes(b"completed")
            return {"id": "done", "args": step["args"], "ok": True, "exit_code": 0}
        return {"id": "retry", "args": step["args"], "ok": len(calls) > 2,
                "exit_code": 0 if len(calls) > 2 else 1}

    monkeypatch.setattr(pipeline_cli, "_run_step", run)
    assert pipeline_cli.execute_pipeline(plan, protect_existing=True)["ok"] is False
    resumed = pipeline_cli.execute_pipeline(plan, resume=True, protect_existing=True)
    assert resumed["ok"] is True
    assert resumed["steps"][0]["resumed"] is True
    assert calls == ["done", "retry", "retry"]
