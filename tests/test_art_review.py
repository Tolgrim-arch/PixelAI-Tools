from PIL import Image
from pixelai.art_review import inspect, consolidate


def test_preserve_accents():
    im = Image.new("RGBA", (12, 12), "#554455")
    im.putpixel((1, 1), (87, 70, 80, 255))
    im.putpixel((3, 4), (255, 221, 120, 255))
    im.putpixel((9, 3), (90, 72, 80, 0))
    for i in range(6, 10):
        im.putpixel((i, i), (87, 70, 80, 255))
    out = consolidate(im)
    assert out.getpixel((1, 1)) == im.getpixel((0, 0))
    for xy in ((3, 4), (9, 3), (7, 7)):
        assert out.getpixel(xy) == im.getpixel(xy)
    assert im.getchannel("A").tobytes() == out.getchannel("A").tobytes()


def test_duplicates_and_isolated_marks():
    im = Image.new("RGB", (12, 4), "black")
    for x in (1, 5):
        im.putpixel((x, 2), (255, 255, 255))
    stats, mask = inspect(im, 4)
    assert stats["singletons"] == 2
    assert stats["duplicate_windows"] == 1
    assert stats["nonflat_windows"] == 2
    assert mask.getpixel((5, 2)) == 255


def test_review_does_not_repaint(tmp_path):
    import json
    from pixelai.art_review import review
    from pixelai.stack_map import actor

    a = Image.new("RGB", (8, 8), "#408083")
    b = a.copy()
    b.putpixel((4, 5), (255, 98, 41))
    sprite = Image.new("RGBA", (4, 4))
    sprite.putpixel((2, 2), (255, 255, 255, 255))
    review(tmp_path, [(a, None), (b, None)], 4, actor([[sprite]], [0]))
    stats = json.loads((tmp_path / "review.json").read_text())
    assert stats["animated_pixels"] == 1
    assert stats["empty_or_touching_frame"] == []
    assert stats["dominant_colors"] == [dict(rgb="#408083", pixels=64)]
    assert a.getpixel((4, 5)) == (64, 128, 131)
