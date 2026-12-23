from PIL import Image, ImageDraw
import pytest

from pixelai.stack_coast import SIZE, PITCH
from pixelai.stack_tires import contact, trail


def smoke(phase, route="circuit", foreground=False):
    image = Image.new("RGB", SIZE)
    trail(
        ImageDraw.Draw(image, "RGBA"), route, phase, 8, (13, 11), foreground=foreground
    )
    return image


def test_rear_axle_rotates_with_vehicle():
    assert contact(100, 100, 0, 13, 11) == pytest.approx((87, 100 + 11 * PITCH))
    assert contact(100, 100, 90, 13, -11) == pytest.approx((89, 100 + 13 * PITCH))


@pytest.mark.parametrize("foreground", [True, False])
def test_periodic_trail(foreground):
    start = smoke(0, foreground=foreground)
    assert start.getbbox()
    assert start == smoke(1, foreground=foreground)
    assert smoke(-0.125, foreground=foreground) == smoke(0.875, foreground=foreground)
    assert start != smoke(0.25, foreground=foreground)
    assert not smoke(0.25, "stand", foreground).getbbox()


def test_straight_trail_stays_behind_the_axle():
    from pixelai.stack_coast import position

    x, y, heading = position("circuit", 0.125)
    assert heading == 0
    left, top, right, bottom = smoke(0.125).getbbox()
    assert left < x - 50 and right < x - 8
    assert top < y < bottom
