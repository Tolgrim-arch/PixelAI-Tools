"""A pack holds only what the user approved, exactly as they saw it."""

import json
from pathlib import Path
import zipfile

from PIL import Image
import pytest

from pixelai import release_assets
from pixelai.acting_cli import act_set
from pixelai.cli import main
from pixelai.effect_library import Request, effect_spec, format_effect
from pixelai.item_library import item_spec
from pixelai.release_assets import approve, find, find_all, state
from pixelai.release_cli import build


def _spec(folder: Path, spec) -> Path:
    folder.mkdir(parents=True)
    (folder / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    return folder


@pytest.fixture
def art(tmp_path):
    """Two still items and one effect that plays once."""
    root = tmp_path / "art"
    for name in ("sword", "potion"):
        _spec(root / name, item_spec(name, [], 16)[0])
    (root / "blast").mkdir()
    (root / "blast" / "spec.json").write_text(format_effect(effect_spec(Request("explosion"), 32)), encoding="utf-8")
    return root


def _approve(root):
    for unit in find_all([str(root)]):
        approve(unit, "me gustan, van")


def _recolor(folder):
    path = folder / "spec.json"
    spec = json.loads(path.read_text(encoding="utf-8"))
    colors = spec["ops"][0]["colors"]
    colors[next(iter(colors))] = "#22aa44"
    path.write_text(json.dumps(spec), encoding="utf-8")


def test_nothing_is_packed_without_approval(art, tmp_path, capsys):
    approve(find(str(art / "sword"))[0], "sí")
    code = main(["release", "build", str(art), "-o", str(tmp_path / "out"), "--title", "Pack", "--json"])
    error = json.loads(capsys.readouterr().err)
    assert code == 1 and "2 of 3" in error["message"] and "potion" in error["message"] and "sword" not in error["message"]
    assert not (tmp_path / "out").exists()


def test_the_zip_is_complete_clean_and_repeatable(art, tmp_path):
    _approve(art)
    result = build([str(art)], tmp_path / "out", "Peña Mágica", license_choice="credit", author="Ana")
    assert result["ready_to_publish"] and result["zip"] == "pena-magica-v1.0.zip" and result["warnings"] == []
    first = (tmp_path / "out" / result["zip"]).read_bytes()
    with zipfile.ZipFile(tmp_path / "out" / result["zip"]) as archive:
        names = {name.removeprefix("pena-magica/") for name in archive.namelist()}
        assert {"LICENSE.txt", "README.txt", "palette.hex", "all-sprites-16x16.png", "all-sprites-16x16.json", "sprites/sword.png",
                *(f"animations/blast/blast.{kind}" for kind in ("png", "json", "tres", "gif"))} <= names
        assert "Pixel art by Ana" in archive.read("pena-magica/LICENSE.txt").decode()
        with archive.open("pena-magica/sprites/sword.png") as stream, Image.open(stream) as image:
            assert image.size == (16, 16) and not image.info.get("pixelai_spec"), "the recipe is not for sale"
        sheet = json.loads(archive.read("pena-magica/animations/blast/blast.json"))
        resource = archive.read("pena-magica/animations/blast/blast.tres").decode()
    durations = json.loads((art / "blast" / "spec.json").read_text(encoding="utf-8"))["durations_ms"]
    assert [frame["duration"] for frame in sheet["frames"]] == durations
    assert sheet["meta"]["frameTags"] == [{"name": "play", "from": 0, "to": len(durations) - 1, "direction": "forward"}]
    assert 'path="blast.png"' in resource and '"loop": false' in resource
    with Image.open(tmp_path / "out" / "cover.png") as image:
        assert image.size == (630, 500)
    assert all((tmp_path / "out" / shot).is_file() for shot in result["screenshots"])
    assert "AI disclosure" in (tmp_path / "out" / "page.md").read_text(encoding="utf-8")
    build([str(art)], tmp_path / "out", "Peña Mágica", license_choice="credit", author="Ana")
    assert (tmp_path / "out" / result["zip"]).read_bytes() == first


def test_an_edit_after_approval_blocks_until_it_is_approved(art, tmp_path):
    _approve(art)
    _recolor(art / "sword")
    with pytest.raises(ValueError, match="edited after"):
        build([str(art)], tmp_path / "out", "Pack")
    approve(find(str(art / "sword"))[0], "también")
    assert build([str(art)], tmp_path / "out", "Pack")["ok"]


def test_a_new_engine_ships_the_drawing_the_user_saw(art, tmp_path, monkeypatch):
    _approve(art)
    unit = find(str(art / "sword"))[0]
    take = release_assets._take

    def redrawn(unit, folder):
        take(unit, folder)
        for path in (folder / "files").glob("*.png"):
            with Image.open(path) as image:
                image = image.convert("RGBA")
            image.putpixel((0, 0), (255, 0, 0, 255))
            image.save(path)

    monkeypatch.setattr(release_assets, "_take", redrawn)
    assert state(unit)[0] == "older_engine"
    result = build([str(art / "sword")], tmp_path / "out", "Pack", license_choice="cc0")
    assert "engine draws it differently" in result["warnings"][0]
    with zipfile.ZipFile(tmp_path / "out" / result["zip"]) as archive, archive.open("pack/sprites/sword.png") as stream, Image.open(stream) as image:
        assert image.getpixel((0, 0))[3] == 0


def test_a_touched_copy_is_not_an_approval(art):
    unit = find(str(art / "sword"))[0]
    approve(unit, "sí")
    frame = unit.frozen / "files" / "frame-000.png"
    Image.new("RGBA", (16, 16), "red").save(frame)
    assert state(unit)[0] == "damaged"


def test_without_a_license_the_pack_is_a_draft(art, tmp_path, monkeypatch):
    monkeypatch.setattr("pixelai.release_cli.house", lambda: {"author": "Ana", "license": None})
    _approve(art)
    result = build([str(art)], tmp_path / "out", "Pack")
    assert not result["ready_to_publish"] and result["zip"].endswith("-DRAFT.zip")
    with zipfile.ZipFile(tmp_path / "out" / result["zip"]) as archive:
        assert archive.read("pack/LICENSE.txt").startswith(b"DRAFT")
    monkeypatch.setattr("pixelai.release_cli.house", lambda: {"author": "Ana", "license": "commercial"})
    assert build([str(art)], tmp_path / "out", "Pack")["ready_to_publish"], "the choice of the user holds for every pack"


def test_kits_travel_with_their_engine_files(tmp_path, capsys):
    assert main(["tileset", "hierba y agua", "-o", str(tmp_path / "meadow")]) == 0
    assert main(["ui", "menú mágico morado", "-o", str(tmp_path / "menu")]) == 0
    assert main(["landscape", "bosque al amanecer", "-o", str(tmp_path / "wood")]) == 0
    assert main(["tileset", "mazmorra con foso", "-o", str(tmp_path / "crypt")]) == 0
    capsys.readouterr()
    units = [str(tmp_path / name) for name in ("meadow", "menu", "wood", "crypt")]
    assert [unit.kind for unit in find_all(units)] == ["tileset", "interface", "landscape", "dungeon"]
    for unit in find_all(units):
        approve(unit, "sí")
    result = build(units, tmp_path / "out", "World", license_choice="commercial")
    with zipfile.ZipFile(tmp_path / "out" / result["zip"]) as archive:
        names = archive.namelist()
    assert {"world/tilesets/meadow/tileset.tres", "world/interfaces/menu/manifest.json", "world/landscapes/wood/landscape.tscn"} <= set(names)
    assert any(name.startswith("world/landscapes/wood/layers/") for name in names)
    assert {f"world/dungeons/crypt/{name}" for name in ("level.tmx", "level.tscn", "README.txt", "props/door-closed.png")} <= set(names)
    assert any("dungeon tileset with 38 props" in line for line in result["contents"])


def test_finished_images_effect_folders_and_names(tmp_path, capsys):
    Image.new("RGBA", (16, 16), "red").save(tmp_path / "gem.png")
    assert main(["effects", "--only", "fireball", "--theme", "fire,ice", "-o", str(tmp_path / "pack")]) == 0
    capsys.readouterr()
    assert [unit.name for unit in find(str(tmp_path / "pack"))] == ["fireball-fire-32", "fireball-ice-32"]
    strip = find(str(tmp_path / "pack" / "fireball_fire_32.png"))[0]
    approve(strip, "sí")
    assert len(list((strip.frozen / "files").glob("frame-*.png"))) > 1, "a sheet with its times is an animation"
    assert find(f"Rubí={tmp_path / 'gem.png'}")[0].name == "rubi"
    (tmp_path / "other").mkdir()
    Image.new("RGBA", (16, 16), "blue").save(tmp_path / "other" / "gem.png")
    with pytest.raises(ValueError, match="NAME=PATH"):
        find_all([str(tmp_path / "gem.png"), str(tmp_path / "other" / "gem.png")])


def test_a_character_is_sold_as_one_piece_with_its_acts(tmp_path, capsys):
    """One row per act, the frame of the blow and the size of the figure, not of the cell that its sword needs."""
    act_set("knight", tmp_path / "cast/knight", ["idle", "walk", "attack"])
    act_set("slime", tmp_path / "cast/slime", ["idle", "attack"])
    act_set("gallina", tmp_path / "cast/hen", ["idle", "walk"])
    assert main(["release", "preview", str(tmp_path / "cast"), "-o", str(tmp_path / "look.png")]) == 0
    assert Path(json.loads(capsys.readouterr().out)["moving"]).suffix == ".gif" and (tmp_path / "look.gif").is_file(), "motion cannot be approved from a still"
    for unit in find_all([str(tmp_path / "cast")]):
        approve(unit, "sí")
    result = build([str(tmp_path / "cast")], tmp_path / "out", "Cast", license_choice="commercial")
    assert result["contents"] == ["2 characters of 16x16 with 5 animations: idle, walk, attack", "1 character of 24x24 with 8 animations: idle, walk, in 4 directions"]
    assert "--cell 48x32" in result["warnings"][-1], "a cast in one cell is easier to use"
    with zipfile.ZipFile(tmp_path / "out" / result["zip"]) as archive:
        knight = json.loads(archive.read("cast/animations/knight/knight.json"))
        with archive.open("cast/animations/knight/knight.png") as stream, Image.open(stream) as image:
            assert image.size == (knight["frames"][0]["frame"]["w"] * 5, knight["frames"][0]["frame"]["h"] * 3)
        readme = archive.read("cast/README.txt").decode()
        resource = archive.read("cast/animations/knight/knight.tres").decode()
    where = {frame["filename"]: (frame["frame"]["x"], frame["frame"]["y"]) for frame in knight["frames"]}
    assert where["knight-idle-0"] == (0, 0) and where["knight-walk-0"] == (0, 32) and where["knight-attack-1"] == (48, 64)
    assert knight["meta"]["clips"]["attack"]["hit_frame"] == 2 and "hit_frame" in readme and "Rect2(48, 64, 48, 32)" in resource


def test_an_empty_sprite_cannot_be_approved(tmp_path):
    Image.new("RGBA", (16, 16)).save(tmp_path / "nothing.png")
    with pytest.raises(ValueError, match="empty"):
        approve(find(str(tmp_path / "nothing.png"))[0], "sí")


def test_other_files_are_never_overwritten(art, tmp_path):
    _approve(art)
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "notes.txt").write_text("mine", encoding="utf-8")
    with pytest.raises(ValueError, match="other files"):
        build([str(art)], tmp_path / "out", "Pack")
    assert (tmp_path / "out" / "notes.txt").read_text(encoding="utf-8") == "mine"


def test_preview_numbers_every_piece_and_approves_nothing(art, tmp_path, capsys):
    assert main(["release", "preview", str(art), "-o", str(tmp_path / "look.png")]) == 0
    pieces = json.loads(capsys.readouterr().out)["pieces"]
    assert [one["number"] for one in pieces] == [1, 2, 3] and (tmp_path / "look.png").is_file()
    assert main(["release", "status", str(art)]) == 0
    status = json.loads(capsys.readouterr().out)
    assert not status["ready"] and {one["state"] for one in status["pieces"]} == {"not_approved"}
