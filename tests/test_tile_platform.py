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
