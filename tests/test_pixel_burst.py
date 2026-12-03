"""The authored burst must remain composable and reproduce the approved effect."""
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image
import pytest

from pixelai.runner import run_frames

ROOT = Path(__file__).resolve().parents[1]
GOBLIN = ROOT / "samples" / "goblin" / "animaciones"


def _spec(x=16, y=16, size=32, **kwargs):
    return {"width": size, "height": size, "style": "lineless",
            "style_profile": "pixelbot_craft",
            "ops": [{"op": "pixel_burst", "x": x, "y": y, **kwargs}]}


def test_start_and_manual_age_render_the_same_six_frames():
    s = _spec(start=1)
    s["frame_count"] = 8
    frames, _ = run_frames(s)
    assert not any(p[3] for p in frames[0].pixels)
    assert not any(p[3] for p in frames[-1].pixels)
    active = [f.pixels for f in frames[1:-1]]
    assert len({tuple(f) for f in active}) == 6
    for age, frame in enumerate(active):
        assert frame == run_frames(_spec(age=age))[0][0].pixels
        assert {p[3] for p in frame} == {0, 255}


def test_integer_scale_and_position_are_pixel_exact():
    reference = run_frames(_spec(age=2))[0][0]
    scaled = run_frames(_spec(x=35, y=36, size=70, scale=2, age=2))[0][0]
    for y in range(32):
        for x in range(32):
            for dy in (0, 1):
                for dx in (0, 1):
                    assert scaled.get_pixel(3 + x * 2 + dx, 4 + y * 2 + dy) == reference.get_pixel(x, y)


def test_overrides_and_transparent_hole_reveal_existing_art():
    s = _spec(age=2, colors={"smoke": "iris"})
    s["palette"] = {"iris": "#BE70D2"}
    s["ops"].insert(0, {"op": "pixel", "x": 17, "y": 16, "color": "#ff9988"})
    frame = run_frames(s)[0][0]
    assert frame.get_pixel(17, 16) == (255, 153, 136, 255)
    assert (190, 112, 210, 255) in frame.pixels


def test_default_generated_outline_does_not_double_the_burst():
    spec = _spec(age=2)
    plain = run_frames(spec)[0][0]
    spec["style"] = "ext_outline"
    outlined = run_frames(spec)[0][0]
    assert (outlined.width, outlined.height) == (32, 32)
    assert outlined.pixels == plain.pixels


@pytest.mark.parametrize("kwargs, message", [
    ({"scale": 0}, "pixel_burst.scale"),
    ({"scale": 1.5}, "pixel_burst.scale"),
    ({"age": True}, "pixel_burst.age"),
    ({"start": -1}, "pixel_burst.start"),
    ({"age": 1, "start": 0}, "choose age or start"),
    ({"colors": ["#FF00FF"]}, "must be an object"),
    ({"colors": {"wrong": "#FFFFFF"}}, "unknown roles"),
    ({"colors": {"core": "#FFFFFF80"}}, "opaque RGB"),
])
def test_bad_parameters_fail_clearly(kwargs, message):
    with pytest.raises(ValueError, match=message):
        run_frames(_spec(**kwargs))


def test_goblin_sprite_still_renders_bit_for_bit(tmp_path):
    recipe = GOBLIN / "goblin-muerte-estallido.json"
    spec = json.loads(recipe.read_text())
    assert sum(o["op"] == "pixel_burst" for f in spec["frames"] for o in f["ops"]) == 6
    command = [sys.executable, "-m", "pixelai"]
    guide = subprocess.run([*command, "guide", "--op", "pixel_burst"], check=True,
                           capture_output=True, text=True)
    assert "six-stage" in guide.stdout and "lit_smoke" in guide.stdout
    out = tmp_path / "goblin.png"
    subprocess.run([*command, "render", str(recipe), "-o", str(out), "--fresh"], check=True)
    with Image.open(out) as actual, Image.open(recipe.with_suffix(".png")) as approved:
        assert actual.size == approved.size == (288, 32)
        assert actual.convert("RGBA").tobytes() == approved.convert("RGBA").tobytes()
