"""The machine-readable index must describe the parser that actually runs."""
import argparse
import json

import pytest

from pixelai.cli import build_parser, main
from pixelai.cli_discovery import catalog


def test_catalog_lists_live_commands_without_running_them(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["commands", "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["schema_version"] == 1 and result["program"] == "pixelai"
    assert result["contract"]["exit_codes"] == {
        "success": 0, "execution_error": 1, "invalid_arguments": 2,
    }
    names = {node["name"] for node in result["command"]["commands"]}
    assert {"commands", "guide", "render", "workflow", "tilecheck"} <= names
    assert not list(tmp_path.iterdir())


def test_nested_catalog_matches_parser_contract_and_is_deterministic():
    args = ["workflow", "preview"]
    one = catalog(build_parser(), args)["command"]
    two = catalog(build_parser(), args)["command"]
    assert one == two
    assert one["path"] == args and one["supports_json_flag"]
    options = {a["name"]: a for a in one["arguments"]}
    assert options["spec"]["kind"] == "positional" and options["spec"]["required"]
    assert options["output"]["flags"] == ["-o", "--output"]
    assert {"arguments": ["output", "bundle"], "required": True} in one["mutually_exclusive"]
    assert options["keep_open"]["arity"] == 2 and options["keep_open"]["repeatable"]
    assert options["outline_check"]["action"] == "store_true" and options["outline_check"]["arity"] == 0
    assert options["profile"]["choices"] == ["item", "character", "tileset", "animation"]
    assert {"arguments": ["at", "ground_at"], "required": False} in one["mutually_exclusive"]
    parsed = build_parser().parse_args(
        [*args, "input.json", "--output", "review.png", "--keep-open", "2", "4", "--keep-open", "8", "1"])
    assert parsed.keep_open == [[2, 4], [8, 1]] and parsed.zoom == options["zoom"]["default"]


def test_recursive_catalog_lists_alias_once_and_excludes_hidden_flags():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="command")
    preview = subs.add_parser("preview", aliases=["review"], help="Review an image.")
    preview.set_defaults(func=lambda args: pytest.fail("discovery invoked the command"))
    preview.add_argument("--hidden", help=argparse.SUPPRESS)
    commands = catalog(parser, [], recursive=True)["command"]["commands"]
    primary, alias = commands
    assert primary["name"] == "preview" and primary["command"]["runnable"]
    assert alias["alias_for"] == "preview" and "command" not in alias
    assert all(arg["name"] != "hidden" for arg in primary["command"]["arguments"])
    assert catalog(parser, ["review"])["command"]["path"] == ["review"]
    json.dumps(catalog(build_parser(), [], recursive=True), allow_nan=False)


def test_json_parser_error_is_stderr_only_and_human_output_is_unchanged(capsys):
    args = ["workflow", "preview", "not-read.json"]
    with pytest.raises(SystemExit) as error:
        main([*args, "--json"])
    assert error.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    problem = json.loads(captured.err)
    assert problem["error_code"] == "invalid_arguments"
    assert problem["exit_code"] == 2 and problem["error_type"] == "ArgumentError"
    assert problem["message"] == problem["error"] and "--output" in problem["message"]
    with pytest.raises(SystemExit) as human:
        main([*args])
    assert human.value.code == 2
    assert "usage:" in capsys.readouterr().err


@pytest.mark.parametrize("words", [
    ["new", "red potion", "--out", "a"], ["new", "red potion", "--out=a"], ["items", "--out", "a"], ["pixelate", "photo.png", "--out", "a"],
])
def test_out_is_the_output_where_other_options_start_like_it(words):
    assert build_parser().parse_args(words).output == "a"


def test_other_short_forms_stay_ambiguous(capsys):
    with pytest.raises(SystemExit):
        build_parser().parse_args(["new", "red potion", "--outp", "a", "--o", "b"])
    assert "ambiguous option: --o" in capsys.readouterr().err


def test_explicit_literal_json_filename_is_not_an_opt_in(capsys):
    with pytest.raises(SystemExit) as error:
        main(["workflow", "preview", "--", "--json"])
    assert error.value.code == 2
    assert "usage:" in capsys.readouterr().err


def test_unknown_catalog_path_reports_available_commands(capsys):
    assert main(["commands", "workflow", "not-a-subcommand", "--json"]) == 1
    capture = capsys.readouterr()
    assert not capture.out
    problem = json.loads(capture.err)
    assert problem["ok"] is False and "not-a-subcommand" in problem["error"] and "preview" in problem["error"]


def test_runtime_json_error_has_stable_machine_readable_envelope(capsys, tmp_path):
    assert main(["render", str(tmp_path / "missing.json"), "-o", str(tmp_path / "out.png"), "--json"]) == 1
    problem = json.loads(capsys.readouterr().err)
    assert problem["ok"] is False
    assert problem["schema_version"] == 1
    assert problem["error_code"] == "execution_error"
    assert problem["exit_code"] == 1
    assert problem["error_type"] in {"FileNotFoundError", "OSError"}
    assert problem["message"] == problem["error"]


def test_installed_agent_workflow():
    import os
    from pathlib import Path
    import shutil
    import subprocess
    import sys

    if not shutil.which("pixelai"):
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail("GitHub Actions must install the pixelai executable before running the suite")
        pytest.skip("Source-only checkout; run with the installed pixelai executable on PATH")
    smoke = Path(__file__).with_name("smoke_agent_cli.py")
    subprocess.run([sys.executable, str(smoke)], check=True, timeout=100)
