import json
from pathlib import Path

import pytest
from PIL import Image, ImageSequence

from pixelai.cli import main
from pixelai import tile_field as field
from pixelai.tileplay import course, dimensions, source_image, check
from pixelai.tileqa import legal_neighbor

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def test_all_masks_and_legal_edges():
    grid = field.masks(field.corners())
    assert set(sum(grid, [])) == set(range(16))
    for y, row in enumerate(grid):
        for x, k in enumerate(row):
            if x:
                assert legal_neighbor(row[x - 1], k, "horizontal")
            if y:
                assert legal_neighbor(grid[y - 1][x], k, "vertical")


@pytest.mark.parametrize("size", [8, 16, 24, 32, 64])
def test_bridge_collisions(size):
    atlas = field.make_atlas(size)
    scene, solid, ids = field.build(atlas, size, "wang16", 17)
    assert solid.getpixel((12 * size, 5 * size))
    field.bridges(scene, solid, size)
    assert solid.getpixel((12 * size, 6 * size))
    assert course(size, 0) == course(size, 1)
    for i in range(42 * size):
        assert not solid.getpixel(course(size, i / (42 * size))[:2])


def test_variant_extraction(tmp_path):
    source = SAMPLES / "tiles-variants" / "grass-variants.json"
    texture = source_image(source, 24, "G")
    assert texture.size == (96, 24)
    assert check(texture, 24, "variants", tmp_path, 21)["pairs"] == 32
    a, _, ids = field.build(texture, 24, "variants", 21)
    assert set(sum(ids, [])) == set(range(4))
    assert a == field.build(texture, 24, "variants", 21)[0]


def test_bad_dimensions():
    with pytest.raises(ValueError):
        dimensions(Image.new("RGBA", (65, 64)), "wang16", 16)
    with pytest.raises(ValueError):
        dimensions(Image.new("RGBA", (32, 64)), "repeat", 32)


def test_end_to_end(tmp_path, capsys):
    out = tmp_path / "map"
    assert (
        main(["tileplay", "--frames", "32", "--scale", "1", "-o", str(out), "--json"])
        == 0
    )
    report = json.loads(capsys.readouterr().out)
    assert report["qa"] == report["road_qa"]
    assert report["qa"] == dict(pairs=128, different_edges=0, crossings=512, flagged=0)
    assert (out / "play.html").read_text(encoding="utf8").count(
        "data:image/png;base64,"
    ) == 4
    with Image.open(out / "walk.gif") as gif:
        assert gif.info["loop"] == 0
        assert sum(f.info["duration"] for f in ImageSequence.Iterator(gif)) == 32 * 60
    # Reassemble the exported layers as a game engine would.
    data = json.loads((out / "level.tmj").read_text())
    level = Image.new("RGBA", (384, 272))
    for layer, ts in zip(data["layers"], data["tilesets"]):
        with Image.open(out / ts["image"]) as tiles:
            for i, gid in enumerate(layer["data"]):
                if gid:
                    k = gid - ts["firstgid"]
                    x, y = k % 4 * 16, k // 4 * 16
                    level.paste(
                        tiles.crop((x, y, x + 16, y + 16)), (i % 24 * 16, i // 24 * 16)
                    )
    with Image.open(out / data["layers"][-1]["image"]) as props:
        level.alpha_composite(props)
    with Image.open(out / "map.png") as target:
        assert level.size == target.size
        assert level.tobytes() == target.convert("RGBA").tobytes()
    assert main(["tileplay", "-o", str(out)]) == 1
