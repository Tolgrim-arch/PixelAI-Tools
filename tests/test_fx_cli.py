"""``pixelai fx``: the same light for one finished sprite or for a whole set."""

import json

import pytest
from PIL import Image

from pixelai import cli, item_library
from pixelai.exporter import export_png
from pixelai.runner import run_spec


@pytest.fixture
def items(tmp_path):
    """Three finished icons in the folders that ``pixelai new`` writes."""
    paths = []
    for name in ("sword", "gem", "coin"):
        paths.append(tmp_path / name / "sprite.png")
        paths[-1].parent.mkdir()
        export_png(run_spec({**item_library.item_spec(name, [], 16, outline="ink")[0], "color_limit": 16}), paths[-1])
    return paths


def run(capsys, *args):
    assert cli.main(["fx", *map(str, args)]) == 0
    return json.loads(capsys.readouterr().out)


def test_a_set_shares_one_frame_size_and_gets_game_files(items, tmp_path, capsys):
    result = run(capsys, *items, "-e", "sheen_sweep", "-e", "float_bob:amplitude=1", "--frames", 24, "-o", tmp_path / "pack")
    assert result["files"] == ["sword.png", "gem.png", "coin.png"]
    sizes = set()
    for name in ("sword", "gem", "coin"):
        meta = json.loads((tmp_path / "pack" / f"{name}.json").read_text())
        assert len(meta["frames"]) == 24
        sizes.add((meta["tile_width"], meta["tile_height"]))
        assert (tmp_path / "pack" / f"{name}.tres").exists() and (tmp_path / "pack" / f"{name}.gif").exists()
    assert sizes == {(result["width"], result["height"])}
    assert (tmp_path / "pack" / "film.png").exists()


def test_a_set_shares_one_timing_so_it_stays_together(items, tmp_path, capsys):
    run(capsys, *items, "-e", "sheen_sweep", "-o", tmp_path / "pack")
    times = [[frame["duration_ms"] for frame in json.loads((tmp_path / "pack" / f"{name}.json").read_text())["frames"]] for name in ("sword", "gem", "coin")]
    assert times[0] == times[1] == times[2] and len(set(times[0])) == 2


def test_nothing_is_cut_when_an_icon_fills_its_tile(tmp_path, capsys):
    full = tmp_path / "block.png"
    Image.new("RGBA", (16, 16), "#8f9bb0").save(full)
    assert run(capsys, full, "-e", "sheen_sweep", "-o", tmp_path / "a.gif")["width"] == 16
    for effect, air in (("float_bob:amplitude=2", 2), ("aura_glow:radius=2", 2), ("bounce:height=3", 3), ("wind_sway:amplitude=1", 1)):
        result = run(capsys, full, "-e", effect, "-o", tmp_path / "a.png", "--sheet")
        assert result["width"] >= 16 + 2 * air, effect
        opaque = sum(Image.open(tmp_path / "a.png").getchannel("A").histogram()[1:])
        assert opaque >= 15 * 16 * result["frame_count"], effect  # a squash may cover one row


def test_light_passes_fast_and_the_film_shows_it(items, tmp_path, capsys):
    result = run(capsys, items[0], "-e", "sheen_sweep", "-o", tmp_path / "sword.gif")
    assert len(set(result["durations_ms"])) == 2
    assert Image.open(result["film"]).width > 16 * result["frame_count"]
    even = run(capsys, items[0], "-e", "sheen_sweep", "--fps", 10, "-o", tmp_path / "sword.gif")
    assert set(even["durations_ms"]) == {100}


def test_a_spec_with_fx_takes_the_time_of_the_light(tmp_path, capsys):
    spec = {**item_library.item_spec("sword", [], 16, outline="ink")[0], "fx": [{"type": "sheen_sweep"}]}
    path = tmp_path / "spec.json"
    for extra, times in (({}, 2), ({"fps": 8}, 1)):
        path.write_text(json.dumps({**spec, **extra}))
        assert cli.main(["render", str(path), "-o", str(tmp_path / "s.png"), "--sheet", "--meta", str(tmp_path / "s.json")]) == 0
        meta = json.loads((tmp_path / "s.json").read_text())
        frames = meta["frames"].values() if isinstance(meta["frames"], dict) else meta["frames"]
        assert len({frame["duration_ms"] for frame in frames}) == times


@pytest.mark.parametrize("args, message", [
    (["-e", "shine"], "sheen_sweep"),
    (["-e", "sheen_sweep:widht=3"], "did you mean 'width'"),
    (["-e", "aura_glow:radius"], "name=value"),
    ([], "nothing to apply"),
])
def test_a_wrong_effect_says_what_to_write(items, tmp_path, capsys, args, message):
    assert cli.main(["fx", str(items[0]), "-o", str(tmp_path / "a.gif"), *args]) != 0
    assert message in capsys.readouterr().err


def test_several_sprites_need_a_folder(items, tmp_path, capsys):
    assert cli.main(["fx", *map(str, items), "-e", "sheen_sweep", "-o", str(tmp_path / "a.gif")]) != 0
    assert "need a folder" in capsys.readouterr().err
