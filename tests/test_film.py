"""The film: every frame of an animation in one picture that can be judged without playing it."""

from PIL import Image

from pixelai.film import FEW, TALLEST, WIDEST, film, fits, show, strip
from pixelai.rig_acts import MAP

RED = (0xE0, 0x56, 0x4A)


def ball(x, side=16):
    image = Image.new("RGBA", (side, side))
    image.paste("#4f8fd0", (x, side - 6, x + 5, side))
    return image


def clip(name="roll", count=4, **more):
    return {"name": name, "images": [ball(k + 2) for k in range(count)], "times": [100, 50, 200, 100][:count] + [100] * (count - 4), "loop": True, **more}


def bars(image):
    """Left edge and length of the lines that say how long each frame lasts, by color."""
    pixels, row = image.load(), None
    for y in range(image.height):
        if any(pixels[x, y] in (RED, (0xC9, 0xCC, 0xD2)) for x in range(image.width)):
            row = y + 2
            break
    runs, start = [], None
    for x in range(image.width + 1):
        here = pixels[x, row] if x < image.width else None
        if start is not None and here != start[1]:
            runs.append((x - start[0], start[1]))
            start = None
        if start is None and here in (RED, (0xC9, 0xCC, 0xD2)):
            start = x, here
    return runs


def test_the_bar_is_as_long_as_the_frame_and_red_at_the_blow():
    runs = bars(strip("attack", [ball(k + 2) for k in range(4)], [100, 50, 200, 100], loop=False, hit=2))
    assert [color == RED for _, color in runs] == [False, False, True, False]
    lengths = [length for length, _ in runs]
    assert max(lengths) == lengths[2] and lengths[1] < lengths[0] == lengths[3]


def test_the_last_cell_is_dark_where_nothing_moves():
    still, moving = [Image.new("RGBA", (16, 16)) for _ in range(2)]
    for image, x in ((still, 1), (moving, 9)):
        image.paste("#ffffff", (1, 8, 4, 16))
        image.paste("#ffffff", (x, 0, x + 3, 6))
    sheet = strip("wave", [still, moving], [100, 100], zoom=4)
    left = sheet.width - (sheet.width - 6 - 16 - 6) // 3  # the cell after the two frames
    tones = {sheet.getpixel((x, 60))[0] for x in range(left, sheet.width - 6)}
    assert min(tones) == 35, "covered in every frame"
    assert any(100 < tone < 140 for tone in {sheet.getpixel((x, 24))[0] for x in range(left, sheet.width - 6)}), "covered in half of them"


def test_one_row_per_clip_and_columns_when_they_are_many(tmp_path):
    few = film([clip(str(k)) for k in range(3)], tmp_path / "deep" / "film.png")
    assert Image.open(tmp_path / "deep" / "film.png").size == few.size
    one = film([clip("0")])
    assert few.width == one.width and few.height > 2.9 * one.height
    many = film([clip(str(k)) for k in range(24)])
    assert many.width > one.width and many.width <= WIDEST and 24 > FEW


def test_only_small_animations_become_a_film():
    assert fits(32, 32, 4) and not fits(32, 32, 1) and not fits(400, 32, 4) and not fits(16, 16, 200)


def test_a_set_in_directions_becomes_a_board_and_a_film_each(tmp_path):
    """Too many frames for one picture: a column per direction to compare them and a film of each one to judge its times."""
    tall = [Image.new("RGBA", (48, 48)) for _ in range(8)]
    for k, image in enumerate(tall):
        image.paste("#4f8fd0", (k + 2, 2, k + 32, 48))
    clips = [clip(f"{act}_{view}", 8, images=tall) for act in ("idle", "walk", "run", "jump", "attack", "hurt") for view in MAP]
    assert fits(48, 48, 192, [one["name"] for one in clips]) and not fits(48, 48, 192)
    picture, films = show(clips, tmp_path / "film.png")
    assert list(films) == list(MAP) and all(Image.open(path).height <= TALLEST for path in films.values())
    assert picture.width <= WIDEST and picture.height <= TALLEST
    assert show(clips[:2], tmp_path / "two.png")[1] == {}, "a few clips are one film"
