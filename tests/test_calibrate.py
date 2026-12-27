"""References are measured, never copied, and the limits shown are the ones critique applies."""

import json
import zipfile

import pytest
from PIL import Image

from pixelai.calibrate import calibrate
from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.critique import critique, limits


def icon(box, colors=("#7a3b2a", "#c97a4a", "#f0c890")):
    """A shaded block with a dark border on a 16x16 canvas."""
    image = Image.new("RGBA", (16, 16))
    x, y, w, h = box
    image.paste("#1c1420", (x, y, x + w, y + h))
    for row in range(1, h - 1):
        image.paste(colors[2 - 3 * (row - 1) // max(1, h - 2)], (x + 1, y + row, x + w - 1, y + row + 1))
    return image


def canvas_of(image):
    canvas = Canvas(*image.size)
    for y in range(image.height):
        for x in range(image.width):
            canvas.set_pixel(x, y, image.getpixel((x, y)))
    return canvas


@pytest.fixture
def pack(tmp_path):
    folder = tmp_path / "pack"
    folder.mkdir()
    icon((1, 1, 14, 14)).save(folder / "crate.png")
    icon((1, 1, 14, 14), ("#204a7a", "#4a8ac9", "#a0d0f0")).save(folder / "crate_blue.png")
    icon((2, 5, 12, 8)).save(folder / "plank.png")
    Image.new("RGBA", (16, 16), "#558844").save(folder / "grass_tile.png")
    Image.new("RGBA", (40, 40), "#558844").save(folder / "cover.png")
    (folder / "broken.png").write_bytes(b"not a picture")
    return folder


def test_counts_each_shape_once_and_says_what_it_skipped(pack):
    found = calibrate([pack])
    assert found["different_shapes"] == 2
    assert found["skipped"] == {"images": 6, "other_size": 1, "unreadable": 1, "tiles_or_empty": 1, "same_shape": 1}
    assert set(found["measures"]) == set(limits(16)) and "do not move a limit" in found["next"]


def test_zip_and_sheet_give_the_same_measures(pack, tmp_path):
    with zipfile.ZipFile(tmp_path / "pack.zip", "w") as bundle:
        for path in pack.iterdir():
            bundle.write(path, path.name)
    assert calibrate([tmp_path / "pack.zip"])["measures"] == calibrate([pack])["measures"]
    sheet = Image.new("RGBA", (33, 16))
    for x, name in ((0, "crate"), (17, "plank")):
        sheet.paste(Image.open(pack / f"{name}.png"), (x, 0))
    sheet.save(tmp_path / "sheet.png")
    assert calibrate([tmp_path / "sheet.png"], sheet=True, gap=1)["different_shapes"] == 2


def test_compressed_pictures_do_not_speak_about_single_pixels(pack):
    assert not calibrate([pack])["compressed"]
    for path in (pack / "crate.png", pack / "plank.png"):
        image = Image.open(path).convert("RGBA")
        for x in range(16):
            for y in range(16):
                r, g, b, a = image.getpixel((x, y))
                image.putpixel((x, y), (max(0, r - (x * 5 + y * 3) % 7), max(0, g - (x + y * 2) % 5), b, a))
        image.save(path)
    (pack / "crate_blue.png").unlink()
    found = calibrate([pack])
    assert found["compressed"] and found["measures"]["near_tones"]["reading"].startswith("not comparable")
    assert "approved" in found["next"]


def test_nothing_to_measure_says_how_to_go_on(tmp_path, capsys):
    Image.new("RGBA", (64, 64)).save(tmp_path / "sheet.png")
    with pytest.raises(ValueError, match="--sheet"):
        calibrate([tmp_path / "sheet.png"])
    assert main(["calibrate", str(tmp_path / "missing"), "--json"]) != 0
    assert "does not exist" in "".join(capsys.readouterr())


def test_a_small_object_may_be_small_at_16(tmp_path):
    """docs/small-items.md asks for small objects of 10 to 12 pixels, 12 to 14 with the border."""
    def measures(side):
        return {one["measure"] for one in critique(canvas_of(icon((2, 2, side, side))))["issues"]}

    assert "fill" not in measures(12) and "fill" in measures(9)


@pytest.mark.parametrize("side", (16, 32))
def test_limits_are_the_ones_critique_applies(side):
    """An issue appears exactly when the reported measure is beyond the limit."""
    from pixelai.item_library import item_spec, recipes
    from pixelai.runner import run_frames

    beyond = {"min": lambda value, limit: value < limit, "max": lambda value, limit: value > limit}
    for name in recipes():
        found = critique(run_frames(item_spec(name, [], side, outline="neutral")[0])[0][0])
        said = {one["measure"] for one in found["issues"]} - {"light_offset"}
        for measure, (kind, limit) in limits(side).items():
            value = found["measures"][measure]
            if abs(value - limit) > 0.06:  # reported values are rounded
                assert (measure in said) == beyond[kind](value, limit), (name, measure)
        assert said <= set(limits(side))


def test_cli_prints_json(pack, capsys):
    assert main(["calibrate", str(pack)]) == 0
    assert json.loads(capsys.readouterr().out)["command"] == "calibrate"
