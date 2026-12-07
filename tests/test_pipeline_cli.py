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
