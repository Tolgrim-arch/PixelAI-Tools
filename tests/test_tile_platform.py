import json
import pytest
from PIL import Image
from pixelai.tile_platform import Track, atlas
from pixelai.cli import main


@pytest.mark.parametrize("n", [8, 12, 16, 24, 32])
def test_landings(n):
    course = Track(n, {})
    path, events, ramps = course.simulate()
    assert [e["event"] for e in events] == ["jump", "land"] * 4
    assert ramps > 0
    for event in events:
        assert course.floor[event["x"]] == event["y"]
    assert all(y <= course.floor[x] + 1 for x, y, _, _ in path)


def test_bad_gap():
    with pytest.raises(ValueError, match="landing"):
        Track(16, {"profile": "....~~~~~...."}).simulate()


def test_bad_slope(tmp_path):
    sheet = atlas(16, 0)
    sheet.putpixel((16, 0), (255, 0, 0, 255))
    file = tmp_path / "surface.png"
    sheet.save(file)
    marker = tmp_path / "dot.png"
    Image.new("RGBA", (4, 4), "red").save(marker)
    dest = tmp_path / "out"
    assert (
        main(
            [
                "tileplay",
                str(file),
                "--mode",
                "platform",
                "--actor",
                str(marker),
                "--frames",
                "32",
                "--scale",
                "1",
                "-o",
                str(dest),
            ]
        )
        == 0
    )
    qa = json.loads((dest / "map.json").read_text())["qa"]
    assert qa["shape_alerts"] == [{"frame": 0, "tile": 1, "shape_mismatch": 1}]
    assert qa["jumps"] == qa["landings"] == 4


@pytest.mark.parametrize("n", [8, 16, 32])
def test_terrain_roundtrip(n):
    from pixelai import valley

    track = Track(n, {})
    layer = valley.terrain(Image.new("RGBA", track.size), track)
    assert all(
        layer.getpixel((x, y))[3] == 255
        for x, y in enumerate(track.floor)
        if y < layer.height
    )
    before = layer.copy()
    valley.water(layer, track, 2)
    assert layer.tobytes() != before.tobytes()
    sheet, rows = valley.pack(layer, n)
    assert valley.unpack(sheet, rows, n).tobytes() == layer.tobytes()
    assert valley.landscape(track).tobytes() == valley.landscape(track).tobytes()


def test_jump_tracks_match_simulation():
    from pixelai.tile_platform import jump_frames
    from pixelai.stack_compact import compact
    from pixelai.stack_motion import pose

    _, events, _ = Track(16, {}).simulate()
    seq = jump_frames(events, range(176))
    assert set(seq.values()) == set(range(8))
    data = compact()[1]
    states = [pose(data, "jump", i / 8) for i in range(8)]
    assert len({s["left_thigh"] for s in states}) == 8
    assert states[6]["left_shin"] < states[5]["left_shin"]
