import io
import json
from pathlib import Path
import struct
from zipfile import ZipFile

from PIL import Image
import pytest

from pixelai.asset_pack import catalog
from pixelai.cli import main
from pixelai.sprite_source import ase_timing, load_source


def strip():
    stream = io.BytesIO()
    image = Image.new("RGBA", (6, 3))
    image.putpixel((0, 1), (255, 0, 0, 255))
    image.putpixel((5, 0), (0, 0, 255, 255))
    image.save(stream, "PNG")
    return stream.getvalue()


def ase():
    # A two-frame file with a reverse tag and distinct holds.
    header = bytearray(128)
    tag = struct.pack("<H8xHHBH10xH", 1, 0, 1, 1, 1, 3) + b"run"
    chunk = struct.pack("<IH", len(tag) + 6, 0x2018) + tag
    frames = struct.pack("<IHHH2xI", 16 + len(chunk), 0xF1FA, 1, 81, 1) + chunk
    frames += struct.pack("<IHHH2xI", 16, 0xF1FA, 0, 144, 0)
    struct.pack_into("<IHHHHH", header, 0, 128 + len(frames), 0xA5E0, 2, 3, 3, 32)
    return bytes(header) + frames


def test_inventory_inside_folder_handles_terms_duplicates_and_unsafe_entries(tmp_path):
    archive = tmp_path / "a.zip"
    with ZipFile(archive, "w") as z:
        z.writestr("hero/run.png", strip())
        z.writestr("hero/run.aseprite", ase())
        z.writestr("hero/idle.png", strip())
        z.writestr("../escape.png", strip())
        z.writestr("bad.png", b"bad")
        z.writestr("license.txt", b"inspect")
        z.writestr("tool.py", b"never execute")
    report = catalog(tmp_path)
    assert report["terms_candidates"] == ["a.zip!license.txt"]
    assert report["duplicates"] == [["a.zip!hero/idle.png", "a.zip!hero/run.png"]]
    assert report["images"][1]["timing_candidates"] == ["a.zip!hero/run.aseprite"]
    assert [row["id"] for row in report["skipped"]] == ["a.zip!../escape.png", "a.zip!bad.png"]
    assert len(catalog(archive, "RUN")["images"]) == 1
    with pytest.raises(ValueError, match="--member"):
        load_source(archive)
    atlas, summary = load_source(tmp_path, member="a.zip!hero/run.png")
    assert summary["size"] == [3, 3] and summary["durations_ms"] == [81, 144]
    assert atlas.clips == {"run": {"frames": [1, 0], "loop": False}}
    assert summary["pivots"] == [[1, 2], [1, 2]]
    assert atlas.images[1].getbbox() == (2, 0, 3, 1)
    assert list(tmp_path.iterdir()) == [archive]


def test_timing_ambiguity_is_actionable_and_explicit_choice_wins(tmp_path):
    image = tmp_path / "walk.png"
    image.write_bytes(strip())
    image.with_suffix(".ase").write_bytes(ase())
    image.with_suffix(".aseprite").write_bytes(ase())
    with pytest.raises(ValueError, match="--timing"):
        load_source(image)
    assert load_source(image, timing="walk.ase")[1]["durations_ms"] == [81, 144]
    with pytest.raises(ValueError, match="--count"):
        load_source(image, cell=[3, 3], count=3)
    atlas, info = load_source(image, cell=[3, 3], count=1, ms=70, pivot=[0, 0], clip="pose", loop=False)
    assert info["warnings"] == [] and info["durations_ms"] == [70]
    assert atlas.clips == {"pose": {"frames": [0], "loop": False}}
    still, report = load_source(image, timing="none")
    assert still.images[0].size == (6, 3) and len(report["warnings"]) == 3


@pytest.mark.parametrize("raw", [b"", ase()[:-5], bytes(128), ase()[:128] + bytes(len(ase()) - 128)])
def test_bad_binary_timing(raw):
    with pytest.raises(ValueError, match="Aseprite"):
        ase_timing(raw)


def test_no_ambiguous_zip_lookup(tmp_path):
    archive = tmp_path / "duplicate.zip"
    with ZipFile(archive, "w") as z:
        z.writestr("run.png", strip())
        with pytest.warns(UserWarning):
            z.writestr("run.png", strip())
    assert not catalog(archive)["images"]
    with pytest.raises(ValueError, match="Unknown member"):
        load_source(archive, member="run.png")


def test_universal_manifest_inside_pack_still_requires_texture_hash(tmp_path):
    sample = Path(__file__).resolve().parents[1] / "samples/goblin/animaciones"
    archive = tmp_path / "test.zip"
    name = "goblin-acciones-manifest.json"
    for tamper in (False, True):
        with ZipFile(archive, "w") as z:
            z.write(sample / name, name)
            png = (sample / "goblin-acciones.png").read_bytes()
            z.writestr("goblin-acciones.png", png + (b"tampered" if tamper else b""))
        if tamper:
            with pytest.raises(ValueError, match="stale"):
                load_source(tmp_path, member=f"test.zip!{name}")
        else:
            atlas, summary = load_source(tmp_path, member=f"test.zip!{name}", clip="run_crouched")
            assert summary["frames"] == 8
            assert atlas.records[0]["sockets"]["hand"] == [19, 21]


def test_cli_reports_and_read_only_defaults(tmp_path, capsys):
    image = tmp_path / "sword.png"
    image.write_bytes(strip())
    assert main(["sprite", "catalog", str(tmp_path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["images"][0]["id"] == image.name
    assert list(tmp_path.iterdir()) == [image]
    args = ["sprite", "info", str(image), "--cell", "3", "3", "--once", "--json"]
    assert main(args) == 0
    assert not json.loads(capsys.readouterr().out)["clips"]["default"]["loop"]
    assert main([*args, "-o", str(image)]) == 1
    assert "exists" in json.loads(capsys.readouterr().err)["message"].lower()
    assert image.read_bytes() == strip()


def test_local_manifest_with_nested_texture_keeps_the_manifest_boundary(tmp_path):
    sample = Path(__file__).resolve().parents[1] / "samples/goblin/animaciones"
    data = json.loads((sample / "goblin-acciones-manifest.json").read_text(encoding="utf-8"))
    (tmp_path / "art").mkdir()
    (tmp_path / "art/moves.png").write_bytes((sample / data["texture"]).read_bytes())
    path = tmp_path / "clip.json"
    data["texture"] = "art/moves.png"
    path.write_text(json.dumps(data))
    assert load_source(path)[1]["frames"] == len(data["frames"])
    data["texture"] = "../other.png"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="relative texture"):
        load_source(path)
