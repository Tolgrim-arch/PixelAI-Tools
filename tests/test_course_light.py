from PIL import Image
from pixelai.course_light import RAMPS, grade, ramp


def test_light_ramps():
    im = Image.new("RGBA", (2, 2), (40, 141, 166, 132))
    assert grade(im, "native") is im
    for name in RAMPS:
        colors = ramp(name)
        assert len(colors) == 256
        assert all(a <= b for a, b in zip(colors, colors[1:]))
        assert grade(im, name).getchannel("A").tobytes() == im.getchannel("A").tobytes()
    red, green, blue, _ = grade(im, "honey").getpixel((0, 0))
    assert min(green, blue) > red
