"""End-to-end coverage for the native map preview command."""

import json
import math
from pathlib import Path

import pytest
from PIL import Image, ImageSequence

from pixelai.cli import main
from pixelai.stack_coast import position, terrain, SIZE
from pixelai.stack_map import actor, atlas


@pytest.mark.parametrize("route", ["park", "circuit"])
def test_loop(route):
    points = [position(route, i / 160) for i in range(161)]
    assert points[0] == points[-1]
    assert all(math.dist(a[:2], b[:2]) <= 6 for a, b in zip(points, points[1:]))
    assert all(0 < x < SIZE[0] and 0 < y < SIZE[1] for x, y, _ in points)


def test_directions_and_cadence():
    a, b, c, d = range(4)

    def dot(n):
        return Image.new("RGBA", (2, 2), (n, 0, 0, 255))

    obj = actor([[dot(a), dot(b)], [dot(c), dot(d)]], [0, 90], timing=[100, 200])
    assert obj.sample(0, 0, 600) == dot(c)
    assert obj.sample(0, 0.25, 600) == dot(d)
    assert obj.sample(270, 0.5, 600) == dot(a)
    assert obj.sample(0, 1, 600) == obj.sample(0, 0, 600)


def test_coast():
    assert terrain().tobytes() == terrain().tobytes()
    assert terrain().getpixel((0, 0)) != (0, 0, 0)


def test_dual_route(tmp_path, capsys):
    sample = Path(__file__).resolve().parents[1] / "samples" / "blue-gt-stack"
    dest = tmp_path / "out" / "map.gif"
    assert (
        main(
            [
                "stack",
                "map",
                str(sample),
                "--guest",
                "@compact",
                "--frames",
                "12",
                "--views",
                "8",
                "--scale",
                "1",
                "--json",
                "-o",
                str(dest),
            ]
        )
        == 0
    )
    info = json.loads(capsys.readouterr().out)
    assert info["route"] == "circuit"
    assert info["clipped"] == 0
    assert [a["front"] for a in info["actors"]] == ["up", "down"]
    with Image.open(dest) as gif:
        assert gif.size == SIZE and gif.info["loop"] == 0
        assert gif.n_frames == 12
        assert sum(f.info["duration"] for f in ImageSequence.Iterator(gif)) == 600


def test_flat_and_follow(tmp_path):
    path = tmp_path / "flat.png"
    Image.new("RGBA", (9, 12), "red").save(path)
    dest = tmp_path / "grid.gif"
    assert (
        main(
            [
                "stack",
                "map",
                str(path),
                "--grid",
                "--follow",
                "--scale",
                "1",
                "--frames",
                "4",
                "-o",
                str(dest),
            ]
        )
        == 0
    )
    with Image.open(dest) as gif:
        assert gif.size == (192, 116)
        assert gif.convert("RGB").getpixel((96, 58)) == (255, 32, 136)
    with pytest.raises(ValueError, match="grid"):
        atlas(
            tmp_path / "flat.json",
            dict(frame_width=9, frame_height=12, angles_deg=[0, 180], cols=2),
        )


def test_bad_strip(tmp_path):
    file = tmp_path / "slices.png"
    Image.new("RGBA", (10, 8), "red").save(file)
    dest = tmp_path / "bad.gif"
    assert main(["stack", "map", str(file), "--slices", "3", "-o", str(dest)]) != 0
    assert not dest.exists()


def test_legacy_sheet(tmp_path, capsys):
    source = Path(__file__).resolve().parents[1] / "samples" / "farmer_4dir_sheet.png"
    assert (
        main(
            [
                "stack",
                "map",
                str(source),
                "--cell",
                "64",
                "64",
                "--row-angles",
                "0",
                "180",
                "270",
                "90",
                "--frames",
                "12",
                "--json",
                "-o",
                str(tmp_path / "farmer.gif"),
            ]
        )
        == 0
    )
    actor_info = json.loads(capsys.readouterr().out)["actors"][0]
    assert actor_info["views"] == actor_info["frames"] == 4
