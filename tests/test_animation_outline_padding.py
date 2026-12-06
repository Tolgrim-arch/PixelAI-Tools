import json
import subprocess
import sys

import pytest
from PIL import Image, ImageSequence

from pixelai.runner import run_frames


def _spec(frame_names):
    locations = {"center": (3, 2), "top_left": (0, 0), "bottom_right": (6, 6)}
    return {
        "width": 8,
        "height": 8,
        "runtime": {"pivot": [4, 5], "ground_anchor": [4, 5], "sort_origin": [4, 5]},
        "frames": [
            {
                "name": name,
                "ops": [{"op": "rect", "x": locations[name][0], "y": locations[name][1],
                         "w": 2, "h": 2, "color": "#ee4444"}],
            }
            for name in frame_names
        ],
        "post": [{"op": "outline", "color": "#000000", "auto_pad": True}],
    }


@pytest.mark.parametrize("frame_names", [
    ["center", "top_left", "bottom_right"],
    ["bottom_right", "top_left", "center"],
])
def test_auto_pad_preserves_borders_and_anchors_in_cli_exports(tmp_path, frame_names):
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(_spec(frame_names)), encoding="utf-8")

    def cli(*args):
        result = subprocess.run([sys.executable, "-m", "pixelai", *args],
                                check=True, capture_output=True, text=True)
        return json.loads(result.stdout)

    assert cli("validate", str(spec_path)) == {"valid": True, "frame_count": 3, "warnings": []}

    png, gif, meta = (tmp_path / name for name in ("sheet.png", "anim.gif", "sheet.json"))
    png_report = cli("render", str(spec_path), "-o", str(png), "--sheet", "--columns", "3",
                     "--meta", str(meta), "--json")
    gif_report = cli("render", str(spec_path), "-o", str(gif), "--json")
    for report in (png_report, gif_report):
        assert (report["width"], report["height"], report["frame_count"]) == (10, 10, 3)
        assert report["warnings"] == []

    sheet_meta = json.loads(meta.read_text(encoding="utf-8"))
    assert [record["name"] for record in sheet_meta["frames"]] == frame_names
    coordinates = {
        "center": [(4, 2), (3, 3)],
        "top_left": [(1, 0), (0, 1)],
        "bottom_right": [(7, 9), (9, 7)],
    }
    with Image.open(png) as sheet, Image.open(gif) as animation:
        assert sheet.size == (30, 10)
        assert animation.size == (10, 10)
        assert animation.n_frames == 3
        for record, frame in zip(sheet_meta["frames"], ImageSequence.Iterator(animation)):
            x, y = record["x"], record["y"]
            assert (record["w"], record["h"]) == (10, 10)
            assert record["attachments"][0]["pivot"] == [5, 6]
            assert record["attachments"][0]["ground_anchor"] == [5, 6]
            crop = sheet.crop((x, y, x + 10, y + 10))
            assert crop.tobytes() == frame.convert("RGBA").tobytes()
            for point in coordinates[record["name"]]:
                assert crop.getpixel(point) == (0, 0, 0, 255)


def test_outline_padding_happens_before_scale():
    spec = _spec(["center", "bottom_right"])
    spec["post"].append({"op": "scale", "factor": 2})
    frames, _ = run_frames(spec)
    for frame in frames:
        assert (frame.width, frame.height) == (20, 20)
        assert frame.attachments[0]["pivot"] == [10, 12]


@pytest.mark.parametrize("lineless", [False, True])
def test_no_shared_padding_when_not_needed(lineless):
    spec = _spec(["center", "top_left" if lineless else "center"])
    if lineless:
        spec["style"] = "lineless"
    frames, _ = run_frames(spec)
    for frame in frames:
        assert (frame.width, frame.height) == (8, 8)
        assert frame.attachments[0]["pivot"] == [4, 5]
