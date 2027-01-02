"""Read the same timing, endpoints and pixels that a game would see."""

import json

from PIL import Image, features
import pytest

from pixelai.animation_qa import analyze, read_source
from pixelai.atlas_reader import read_atlas
from pixelai.exporter import export_spritesheet
from pixelai.release_files import canvas_of


def test_pixelai_atlas_round_trip_with_nonmatching_filenames(tmp_path):
    frames = [canvas_of(Image.new("RGBA", (4, 4), color)) for color in ("blue", "red", "black")]
    sheet, meta = tmp_path / "walk.png", tmp_path / "poses.json"
    clips = {"walk": {"frames": [2, 0, 1, 0], "loop": True}, "stop": {"frames": [1], "loop": False}}
    export_spritesheet(frames, sheet, columns=2, meta_path=meta, durations_ms=[91, 49, 107], clips=clips, feet=[2, 4])
    result, parsed, inputs = analyze(meta)
    assert inputs == {sheet, meta}
    assert [x["duration_ms"] for x in result["clips"]] == [338, 49]
    assert [x.id for x in parsed[0].frames] == ["2", "0", "1", "0"]
    assert parsed[0].frames[0].pivot == (2, 4)
    assert not parsed[1].loop


def tagged():
    rows = {str(k): {"duration": 30 + k, "trimmed": True,
                     "frame": {"x": k, "y": 0, "w": 1, "h": 1},
                     "sourceSize": {"w": 8, "h": 8},
                     "spriteSourceSize": {"x": k, "y": 5, "w": 1, "h": 1},
                     "pivot": {"x": 0.5, "y": 1}}
            for k in range(3)}
    return {"frames": rows, "meta": {"image": "pixels.png", "frameTags": [
        {"name": "there", "from": 0, "to": 2, "direction": "pingpong"},
        {"name": "back", "from": 0, "to": 2, "direction": "pingpong_reverse"},
        {"name": "last", "from": 1, "to": 2, "direction": "reverse", "repeat": "1"},
    ]}}


def test_aseprite_offsets_hash_and_array(tmp_path):
    atlas = Image.new("RGBA", (3, 1), "gold")
    atlas.save(tmp_path / "pixels.png")
    source = tmp_path / "art.json"
    data = tagged()
    for rows in (data["frames"], list(data["frames"].values())):
        source.write_text(json.dumps({**data, "frames": rows}))
        parsed, inputs = read_source(source)
        assert inputs == {source, tmp_path / "pixels.png"}
        assert [[f.duration for f in c.frames] for c in parsed] == [[30, 31, 32, 31], [32, 31, 30, 31], [32, 31]]
        assert not parsed[-1].loop
        frame = parsed[0].frames[2]
        assert frame.image.size == (8, 8) and frame.image.getbbox() == (2, 5, 3, 6)
        assert frame.pivot == (4, 8)


@pytest.mark.parametrize("change", [
    {"rotated": True}, {"duration": 0}, {"sourceSize": {"w": 0, "h": 8}},
    {"sourceSize": {"w": 4096, "h": 9000}},
    {"frame": {"x": 3, "y": 0, "w": 1, "h": 1}},
    {"spriteSourceSize": {"x": 8, "y": 0, "w": 1, "h": 1}},
])
def test_broken_atlases_never_pad_or_guess(change):
    data = tagged()
    data["frames"]["0"].update(change)
    with pytest.raises(ValueError):
        read_atlas(Image.new("RGBA", (3, 1)), data)


def test_reject_relative_texture_outside_the_pack(tmp_path):
    data = tagged()
    data["meta"]["image"] = "../other.png"
    source = tmp_path / "unsafe.json"
    source.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="beside"):
        analyze(source)


@pytest.mark.parametrize("ext", ["apng", "webp"])
def test_exact_holds_and_poster_exclusion(tmp_path, ext):
    if ext == "webp" and not features.check("webp"):
        pytest.skip("Pillow without WebP")
    frames = [Image.new("RGBA", (4, 4), color) for color in ("red", "blue")]
    path = tmp_path / f"take.{ext}"
    config = dict(save_all=True, duration=[93, 174], loop=1)
    if ext == "apng":
        Image.new("RGBA", (4, 4)).save(path, "PNG", default_image=True, append_images=frames, **config)
    else:
        frames[0].save(path, append_images=frames[1:], lossless=True, **config)
    parsed, _ = read_source(path)
    assert not parsed[0].loop
    assert [f.duration for f in parsed[0].frames] == [93, 174]
    assert [f.image.getpixel((0, 0)) for f in parsed[0].frames] == [(255, 0, 0, 255), (0, 0, 255, 255)]
