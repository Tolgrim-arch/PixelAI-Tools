"""Files, patterns and folders reach every set command in the same way, and each sprite has a name."""

import json
from pathlib import Path

import pytest
from PIL import Image

from pixelai import cli, item_library
from pixelai.exporter import export_png
from pixelai.finished import gather, name_of, names_of, sprites_in, with_files
from pixelai.runner import run_spec


@pytest.fixture
def shelf(tmp_path, monkeypatch):
    """Four icons as ``pixelai new`` leaves them, with the pictures that the commands draw next to them."""
    monkeypatch.chdir(tmp_path)
    for name in ("sword", "gem", "coin", "bow"):
        Path(name).mkdir()
        export_png(run_spec({**item_library.item_spec(name, [], 16, outline="ink")[0], "color_limit": 16}), Path(name) / "sprite.png")
        Image.new("RGBA", (300, 200), "red").save(Path(name) / "review.png")
    return tmp_path


def test_patterns_become_files_without_a_shell(shelf):
    assert with_files(["critique", "*/sprite.png", "--set", "icons"]) == [
        "critique", *(str(Path(name) / "sprite.png") for name in ("bow", "coin", "gem", "sword")), "--set", "icons"]
    for words in (["new", "2 * 3 swords"], ["critique", "nothing/*.png"], ["*"], ["-o", "out/"]):
        assert with_files(words) == words


def test_a_folder_gives_each_sprite_once(shelf):
    assert [path.parent.name for path in sprites_in(shelf)] == ["bow", "coin", "gem", "sword"]
    pack = shelf / "pack"
    pack.mkdir()
    for name in ("sword.png", "gem.png", "film.png", "sword-film.png", "showcase.png", "lineup.png"):
        Image.new("RGBA", (16, 16), "red").save(pack / name)
    Image.new("RGB", (16, 16), "red").save(pack / "sword.gif")
    (pack / "sword.json").write_text("{}")
    assert [path.name for path in sprites_in(pack)] == ["gem.png", "sword.png"]
    assert [path.name for path in sprites_in(pack, (".gif", ".png"))] == ["gem.png", "sword.gif"]  # not the GIF and its own strip


def test_what_is_missing_is_explained(shelf):
    (shelf / "empty").mkdir()
    with pytest.raises(ValueError, match="empty has no finished sprites"):
        gather(["empty"])
    with pytest.raises(ValueError, match=r"nothing matches x/\*\.png"):
        gather(["x/*.png"])
    assert gather(["gem/sprite.png", "gem", "gem/*.png"])[0] == Path("gem/sprite.png")
    assert len(gather(["gem/sprite.png", "gem"])) == 1


def test_names_say_what_the_sprite_is_and_never_repeat():
    assert name_of("old anvil/sprite.png") == "old anvil" and name_of("pack/sword.png") == "sword"
    assert name_of("sword/judge/best.png") == "sword"
    assert names_of(["a/sprite.png", "b/sprite.png", "pack/key.png"]) == ["a", "b", "key"]
    assert names_of(["old/axe.png", "new/axe.png", "new/key.png"]) == ["old-axe", "new-axe", "key"]
    assert len(set(names_of(["1/a/x.png", "2/a/x.png", "3/a/x.png"]))) == 3


def test_the_set_commands_name_the_icon_and_not_the_file(shelf, capsys):
    export_png(run_spec({**item_library.item_spec("sword", [], 16)[0], "style": "lineless"}), shelf / "gem" / "sprite.png")
    for source in (["*/sprite.png"], ["."]):
        assert cli.main(["critique", *source, "--set", "icons"]) == 0
        found = {one["measure"]: one["sprites"] for one in json.loads(capsys.readouterr().out)["set"]}
        assert found["mixed_outline"] == ["gem"]
    assert cli.main(["judge", ".", "-o", "ranking"]) == 0
    capsys.readouterr()
    key = json.loads(Path("ranking/lineup-key.json").read_text())
    names = {number: Path(path).parent.name for number, path in key.items()}
    Path("ranking/lineup-answers.json").write_text(json.dumps({"reads_as": {**names, "1": "umbrella"}, "worst_first": list(key)}))
    assert cli.main(["judge", "--answers", "ranking/lineup-answers.json"]) == 0
    assert [one["is"] for one in json.loads(capsys.readouterr().out)["misread"]] == [names["1"]]


def test_two_files_with_one_name_are_both_kept(shelf, capsys):
    for folder in ("old", "new"):
        Path(folder).mkdir()
        Image.new("RGBA", (16, 16), "#8f9bb0").save(Path(folder) / "axe.png")
    for command in (["palette", "share"], ["fx", "-e", "sheen_sweep"]):
        assert cli.main([*command, "old/axe.png", "new/axe.png", "-o", command[0]]) == 0
        assert {path.stem for path in Path(command[0]).glob("*axe.png")} == {"old-axe", "new-axe"}
