"""The critique of motion finds the faults that animators repair first, and leaves good motion alone."""

from PIL import Image
import pytest

from pixelai.acting_cli import acting_spec
from pixelai.character_request import figure_spec
from pixelai.film import clips_of, picture
from pixelai.motion_critique import critique_clip, critique_motion, floats, kind_of, measure
from pixelai.motion_review import clip_records
from pixelai.runner import run_frames_with_spec


@pytest.fixture(scope="module", params=(16, 32))
def knight(request):
    """Clips of a figure that acts well, to be spoiled one way at a time."""
    frames, _, effective = run_frames_with_spec(acting_spec(figure_spec("knight", [], request.param)[0]))
    return {clip["name"]: clip for clip in clips_of([picture(frame) for frame in frames], clip_records(effective, len(frames)))}


def moved(image, dx, dy):
    out = Image.new("RGBA", image.size)
    out.paste(image, (dx, dy))
    return out


def found(clip):
    return [issue["measure"] for issue in critique_motion([clip])]


def test_good_motion_has_nothing_to_repair(knight):
    assert not critique_motion(list(knight.values()))


@pytest.mark.parametrize("fault, change", [
    ("moves_as_a_block", lambda c: {"name": "idle", "images": [c["idle"]["images"][0], moved(c["idle"]["images"][0], 0, -1)], "times": [250, 250], "loop": True}),
    ("loses_the_ground", lambda c: {"name": "idle", "images": [c["idle"]["images"][0], moved(c["idle"]["images"][0], 0, -1)], "times": [250, 250], "loop": True}),
    ("twin_steps", lambda c: {**c["walk"], "images": c["walk"]["images"][:2] * 2, "times": [130] * 4}),
    ("even_timing", lambda c: {**c["attack"], "times": [100] * len(c["attack"]["images"])}),
    ("no_windup", lambda c: {**c["attack"], "images": [c["idle"]["images"][0], *c["attack"]["images"][1:]]}),
    ("slow_windup", lambda c: {**c["attack"], "times": [700, *c["attack"]["times"][1:]]}),
    ("blow_not_held", lambda c: {**c["attack"], "times": [40 if index == c["attack"]["hit"] else 45 + 25 * index for index in range(len(c["attack"]["times"]))]}),
    ("timid_blow", lambda c: {"name": "attack", "images": [moved(c["idle"]["images"][0], -1, 0), c["idle"]["images"][1], c["walk"]["images"][0], c["idle"]["images"][0]],
                              "times": [120, 40, 130, 80], "loop": False}),
])
def test_each_fault_is_named_with_its_clip_and_its_repair(knight, fault, change):
    issue = next(one for one in critique_motion([change(knight)]) if one["measure"] == fault)
    assert issue["clip"] and issue["problem"] and issue["fix"] and issue["value"] != issue["limit"]


def test_a_blink_is_not_an_idle(knight):
    open_eyes = knight["idle"]["images"][0]
    blink = open_eyes.copy()
    x0, y0, _, _ = blink.getbbox()
    blink.putpixel((x0 + 3, y0 + 6), (1, 2, 3, 255))
    assert "barely_moves" in found({"name": "idle", "images": [open_eyes, blink], "times": [900, 120], "loop": True})


def test_sixteen_pixels_do_not_need_twelve_frames(knight):
    run = knight["run"]
    long = {**run, "images": run["images"] * 3, "times": [60] * 3 * len(run["images"])}
    assert ("too_many_frames" in found(long)) == (measure(run)["height"] <= 22)


def test_other_colors_in_a_frame_read_as_a_flicker(knight):
    idle = knight["idle"]
    red = Image.merge("RGBA", [band.point(lambda v: 255 - v) if k < 3 else band for k, band in enumerate(idle["images"][1].split())])
    assert "tones_jump" in found({**idle, "images": [idle["images"][0], red, *idle["images"][2:]]})


def test_a_part_that_vanishes_changes_the_volume(knight):
    idle = knight["idle"]
    legs = idle["images"][1].copy()
    x0, y0, x1, y1 = legs.getbbox()
    legs.paste((0, 0, 0, 0), (x0, y0, x1, y0 + (y1 - y0) // 2))
    assert "volume" in found({**idle, "images": [idle["images"][0], legs, *idle["images"][2:]]})


def test_limits_follow_what_the_clip_is(knight):
    idle = knight["idle"]
    assert kind_of("goblin-walk") == "walk" and kind_of("golpe de espada") == "attack" and kind_of("coin") is None
    float_up = {**idle, "images": [moved(image, 0, -index) for index, image in enumerate(idle["images"])]}
    assert "loses_the_ground" in found(float_up) and "loses_the_ground" not in found({**float_up, "floats": True})
    assert floats({"ops": [{"op": "pixel_figure", "acting": {"body": "flyer"}}]}) and not floats({"ops": [{"op": "pixel_figure"}]})
    assert critique_clip({"name": "still", "images": idle["images"][:1], "times": [100], "loop": True}) is None


def test_the_fault_seen_most_comes_first(knight):
    flat = [{**knight[name], "times": [100] * len(knight[name]["times"])} for name in ("attack", "hurt", "defeat")]
    lone = {**knight["walk"], "images": knight["walk"]["images"][:2] * 2, "times": [130] * 4}
    assert [issue["measure"] for issue in critique_motion([lone, *flat])] == ["even_timing"] * 3 + ["twin_steps"]
