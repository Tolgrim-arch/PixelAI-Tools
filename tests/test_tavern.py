import json
import pytest
from PIL import Image
from pixelai import tavern
from pixelai.cli import main


def test_tavern_route():
    c, items = tavern.course({})
    assert set(tavern.NAMES) == {name for name, x, y in items}
    for key, x, y in items:
        for i in range(tavern.NAMES[key]):
            assert (x + i, y) not in c.links
    assert all(p in c.links[c.path[i - 1]] for i, p in enumerate(c.path))
    assert c.pose(0) == c.pose(1)


@pytest.mark.parametrize(
    "items",
    [
        [["table", 18, 4]],
        [["cask", 1, 1], ["counter", 1, 1]],
        [["unknown", 4, 4]],
    ],
)
def test_bad_placement(items):
    with pytest.raises(ValueError):
        tavern.course(dict(items=items))


def test_pack_and_move(tmp_path):
    c, items = tavern.course({})
    before, depth = tavern.build(c, items, 0, tmp_path, False)
    after, _ = tavern.build(c, items, 1, tmp_path, False)
    assert before.tobytes() != after.tobytes()
    assert depth.getbbox()
    data = json.loads((tmp_path / "furniture.json").read_text())
    assert tavern.course(data)[0].path == c.path
    with Image.open(tmp_path / "furniture-0.png") as sheet:
        for name, (u, v, w, h) in data["rects"].items():
            assert u + w <= sheet.width and v + h <= sheet.height
            assert (
                sheet.crop((u, v, u + w, v + h)).tobytes()
                == tavern.sprite(name, 0).tobytes()
            )
    data["items"] = [["cask", 3, 2]]
    data["stops"] = [[2, 2], [4, 2]]
    moved, _ = tavern.course(data)
    assert (3, 2) not in moved.links and (3, 8) in moved.links
    assert len(moved.path) == 8


def test_cli(tmp_path):
    marker = tmp_path / "marker.png"
    Image.new("RGBA", (4, 4), "white").save(marker)
    out = tmp_path / "tavern"
    assert (
        main(
            [
                "tileplay",
                "--mode",
                "interior",
                "--tavern",
                "--actor",
                str(marker),
                "--frames",
                "32",
                "--scale",
                "1",
                "-o",
                str(out),
            ]
        )
        == 0
    )
    assert all(
        (out / f).exists()
        for f in [
            "map.png",
            "map.json",
            "play.html",
            "walk.gif",
            "furniture.json",
            "furniture-3.png",
        ]
    )
