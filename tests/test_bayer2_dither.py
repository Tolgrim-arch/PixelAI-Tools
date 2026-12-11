import pytest

from pixelai.runner import run_spec


@pytest.mark.parametrize(("ratio", "indices"), [
    (0, (0, 0, 0, 0)),
    (.25, (1, 0, 0, 0)),
    (.5, (1, 0, 0, 1)),
    (.75, (1, 1, 0, 1)),
    (1, (1, 1, 1, 1)),
])
def test_bayer_2x2_uses_the_expected_matrix(ratio, indices):
    frame = run_spec({"width": 2, "height": 2, "ops": [
        {"op": "dither", "x": 0, "y": 0, "w": 2, "h": 2, "mode": "bayer2x2",
         "color_a": "#102040", "color_b": "#eac096", "ratio": ratio},
    ]})
    assert tuple(int(pixel[0] == 234) for pixel in frame.pixels) == indices


def test_bayer_2x2_phase_is_anchored_to_canvas():
    frame = run_spec({"width": 4, "height": 3, "ops": [
        {"op": "dither", "x": 1, "y": 1, "w": 2, "h": 2, "mode": "bayer2",
         "color_a": "#102040", "color_b": "#eac096", "ratio": .25},
    ]})
    assert frame.get_pixel(1, 1)[0] == 16
    assert frame.get_pixel(2, 2)[0] == 234
    assert frame.get_pixel(0, 0)[3] == 0
