"""Preview handoff survives moving directories and detects mismatched evidence."""
import json
from pathlib import Path
import shutil

import pytest

from pixelai.cli import main


SOURCE = Path(__file__).resolve().parents[1] / "samples/revision-de-fallos"


def _bundle(destination, *options, source=None):
    return ["workflow", "preview", str(source or SOURCE / "llave-revisada.json"),
            "--profile", "item", "--bundle", str(destination), "--json", *map(str, options)]


def _verify(path):
    return main(["workflow", "verify-preview", str(path), "--json"])


def test_bundle_survives_transfer_and_matches_plain_preview(capsys, tmp_path):
    original = tmp_path / "starting directory" / "recipe.json"
    original.parent.mkdir()
    shutil.copyfile(SOURCE / "llave-revisada.json", original)
    bundle = tmp_path / "handoff"
    assert main(_bundle(bundle, source=original)) == 0
    result = json.loads(capsys.readouterr().out)
    record = json.loads((bundle / "report.json").read_bytes())
    assert record["artifact"] == "review.png"
    assert record["bundle"]["image"]["path"] == "review.png"
    assert "bundle_directory" not in record and "report_path" not in record
    assert result["report_path"] == str(bundle / "report.json")
    assert set(p.name for p in bundle.iterdir()) == {"review.png", "report.json"}
    assert main(["workflow", "preview", str(original), "--profile", "item",
                 "-o", str(tmp_path / "plain.png")]) == 0
    capsys.readouterr()
    assert (bundle / "review.png").read_bytes() == (tmp_path / "plain.png").read_bytes()

    moved = tmp_path / "another computer"
    bundle.rename(moved)
    original.unlink()
    assert _verify(moved) == 0
    verified = json.loads(capsys.readouterr().out)
    assert verified["integrity"] == "verified"
    assert verified["artifact"] == str(moved / "review.png")
    assert verified["visual_review"] == "pending"
    assert verified["approved"] is False


def test_bundle_refuses_replacement_and_validation_does_not_leave_a_bundle(capsys, tmp_path):
    old = tmp_path / "existing"
    old.mkdir()
    marker = old / "report.json"
    marker.write_text("previous review", encoding="utf-8")
    assert main(_bundle(old)) == 1
    assert "already exists" in capsys.readouterr().err
    assert marker.read_text(encoding="utf-8") == "previous review"
    bad = tmp_path / "invalid"
    assert main(_bundle(bad, "--frame", 200)) == 1
    assert not bad.exists()
    assert not list(tmp_path.glob(".pixelai-preview-*"))


def test_modified_preview_fails_verification(capsys, tmp_path):
    p = tmp_path / "bundle"
    assert main(_bundle(p)) == 0
    capsys.readouterr()
    artifact = p / "review.png"
    data = artifact.read_bytes()
    # A same-length accidental change must fail, not just a truncated copy.
    artifact.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    assert _verify(p) == 1
    assert "does not match" in json.loads(capsys.readouterr().err)["error"]


def test_bundle_with_failed_art_check_preserves_the_review_evidence(capsys, tmp_path):
    p = tmp_path / "failed-outline"
    spec = SOURCE / "llave-silueta.json"
    assert main(_bundle(p, "--against", spec, "--outline-check", source=spec)) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["outline_check_passed"] is False
    assert _verify(p) == 0
    check = json.loads(capsys.readouterr().out)
    assert check["integrity"] == "verified"
    assert check["checks"] == {"outline_check_passed": False}
    assert check["approved"] is False


@pytest.mark.parametrize("change", [
    {"artifact": "something-else.png"},
    {"bundle": {"schema_version": 99}},
    {"approved": True},
])
def test_invalid_report_is_not_accepted_as_a_current_bundle(capsys, tmp_path, change):
    p = tmp_path / "bundle"
    assert main(_bundle(p)) == 0
    capsys.readouterr()
    report = p / "report.json"
    record = json.loads(report.read_bytes())
    report.write_text(json.dumps({**record, **change}), encoding="utf-8")
    assert _verify(p) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and json.loads(captured.err)["ok"] is False


def test_bundle_and_single_png_are_exclusive(capsys, tmp_path):
    p = tmp_path / "bundle"
    with pytest.raises(SystemExit) as error:
        main(_bundle(p, "--output", tmp_path / "other.png"))
    assert error.value.code == 2
    assert json.loads(capsys.readouterr().err)["error_code"] == "invalid_arguments"
    assert not p.exists()
