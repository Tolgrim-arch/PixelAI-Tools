"""The picture that sells a pack: one pixel density, every sprite once and at its own pace."""

import json

import pytest
from PIL import Image, ImageChops, ImageSequence

from pixelai import cli
from pixelai.showcase import GROUND, ROOM, showcase


def still(size=16, color="#d13b3b"):
    return [Image.new("RGBA", (size, size), color)], [100]


def blinking(times, size=16):
    return [Image.new("RGBA", (size, size), color) for color, _ in zip(("#d13b3b", "#3b6fd1", "#46d13b"), times)], list(times)


def pictures(path):
    with Image.open(path) as image:
        return [(frame.convert("RGB").copy(), frame.info["duration"]) for frame in ImageSequence.Iterator(image)]


def test_stills_fill_a_grid_with_one_pixel_density(tmp_path):
    found = showcase([still()] * 12, tmp_path / "a.png", scale=4)
    side = 16 + 2 * ROOM
    assert (found["columns"], found["width"], found["height"]) == (4, 4 * side * 4, 3 * side * 4)
    image = Image.open(tmp_path / "a.png").convert("RGB")
    small = image.resize((image.width // 4, image.height // 4), Image.Resampling.NEAREST)
    assert small.resize(image.size, Image.Resampling.NEAREST).tobytes() == image.tobytes()  # the frame of a slot is as thick as a pixel
    assert showcase([still()] * 7, tmp_path / "b.png")["columns"] in (3, 4)
    assert showcase([still()] * 5, tmp_path / "c.png", columns=5)["columns"] == 5


def test_the_times_of_each_sprite_survive(tmp_path):
    showcase([blinking((60, 200)), blinking((130, 130))], tmp_path / "a.gif", scale=1)
    seen = pictures(tmp_path / "a.gif")
    assert sum(length for _, length in seen) == 260  # both are back at the start, so the loop has no jump
    spots = [(ROOM, ROOM), (16 + 3 * ROOM, ROOM)]
    for spot, start in zip(spots, (60, 130)):
        now = 0
        for picture, length in seen:
            assert (picture.getpixel(spot) == (0x3b, 0x6f, 0xd1)) == (now >= start - 10)  # the clock looks every 20 ms
            now += length


def test_sprites_that_rest_take_turns(tmp_path):
    def busy(times):
        showcase([blinking(times)] * 4, tmp_path / "a.gif", scale=1, columns=4)
        return [len({picture.getpixel((ROOM + k * (16 + 2 * ROOM), ROOM)) for k in range(4)}) for picture, _ in pictures(tmp_path / "a.gif")]

    assert max(busy((60, 60, 600))) > 1  # a shine crosses the sheet
    assert max(busy((100, 100, 100))) == 1  # a walk stays in step


@pytest.mark.parametrize("name", ("cover.png", "cover.gif"))
@pytest.mark.parametrize("count", (1, 6, 12, 39))
def test_a_cover_has_the_exact_size_and_the_largest_whole_scale(tmp_path, name, count):
    found = showcase([blinking((100, 100))] * count, tmp_path / name, fit=(630, 500))
    assert Image.open(tmp_path / name).size == (630, 500)
    side, rows = 16 + 2 * ROOM, -(-count // found["columns"])
    assert found["scale"] == max(min(630 // (columns * side), 500 // (-(-count // columns) * side)) for columns in range(1, count + 1))
    assert found["columns"] * side * found["scale"] <= 630 and rows * side * found["scale"] <= 500


def test_a_cover_leaves_little_empty_ground_around_the_slots(tmp_path):
    showcase([still()] * 23, tmp_path / "a.png", fit=(630, 500))
    image = Image.open(tmp_path / "a.png").convert("RGB")
    ground = Image.new("RGB", image.size, image.getpixel((0, 0)))
    left, top, right, bottom = ImageChops.difference(image, ground).getbbox()
    assert left < 26 and 630 - right < 26 and top < 80 and 500 - bottom < 80 and abs(top - (500 - bottom)) <= 4


def test_a_cover_shows_the_peak_of_an_effect(tmp_path):
    spark, blast = Image.new("RGBA", (16, 16)), Image.new("RGBA", (16, 16), "#46d13b")
    spark.putpixel((8, 8), (255, 255, 255, 255))
    showcase([([spark, blast, spark], [50, 50, 50])], tmp_path / "a.png", fit=(100, 100))
    assert Image.open(tmp_path / "a.png").convert("RGB").getpixel((50, 50)) == (0x46, 0xd1, 0x3b)


def test_a_picture_that_is_not_a_sprite_is_named_before_it_fills_the_memory(tmp_path):
    with pytest.raises(ValueError, match="the largest sprite is 1400x2200"):
        showcase([still()] * 11 + [([Image.new("RGBA", (1400, 2200))], [100])], tmp_path / "a.png")
    with pytest.raises(ValueError, match="do not fit in 100x100"):
        showcase([still()] * 40, tmp_path / "a.png", fit=(100, 100))
    with pytest.raises(ValueError, match=".gif where the sprites move"):
        showcase([still()], tmp_path / "a.jpg")


def test_a_light_ground_gets_darker_slots(tmp_path):
    for ground, way in ((GROUND, 1), ("#f2ede0", -1)):
        showcase([still()], tmp_path / "a.png", scale=1, ground=ground)
        image = Image.open(tmp_path / "a.png").convert("L")
        assert (image.getpixel((1, 1)) - image.getpixel((2, 2))) * way > 0 and (image.getpixel((2, 2)) - image.getpixel((0, 0))) * way > 0


def test_a_folder_of_animated_sprites_makes_a_sheet_and_a_banner(tmp_path, capsys):
    for name, color in (("sword", "#8f9bb0"), ("gem", "#3b6fd1")):
        sprite = Image.new("RGBA", (16, 16))
        sprite.paste(color, (2, 2, 14, 14))
        sprite.paste("#ffffff", (4, 4, 6, 6))
        sprite.save(tmp_path / f"{name}.png")
    pack = tmp_path / "pack"
    assert cli.main(["fx", str(tmp_path / "*.png"), "-e", "sheen_sweep", "-o", str(pack)]) == 0
    capsys.readouterr()
    for path in pack.glob("*.gif"):
        path.unlink()  # a strip with its .json moves too
    for output in ("sheet.png", "banner.gif"):
        assert cli.main(["showcase", str(pack), "-o", str(tmp_path / output)]) == 0
        found = json.loads(capsys.readouterr().out)
        assert found["sprites"] == ["gem", "sword"] and found["columns"] == (12 if output == "sheet.png" else 2)
    assert sum(length for _, length in pictures(tmp_path / "banner.gif")) == sum(frame["duration_ms"] for frame in json.loads((pack / "gem.json").read_text())["frames"])
