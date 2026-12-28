"""Hours and weather: one table of colors for the whole picture, and lamps that light it in steps."""
import json

from PIL import Image
import pytest

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.color import parse_color
from pixelai.mood import GLOW, HOURS, MOODS, WORDS, apply_mood, grade, lamp_levels, mood_name, split_mood
from pixelai.runner import run_frames
from pixelai.tone_ramp import material_ramp, to_oklch

DARK = [name for name in MOODS if name != "noon"]
MAP = {"width": 64, "height": 48, "style": "lineless", "auto_pad": False,
       "ops": [{"op": "terrain", "kind": "map", "tile_size": 16, "rows": ["gggg", "ggww", "ddww"]}]}


def filled(*colors, side=8):
    canvas = Canvas(side * len(colors), side)
    canvas.pixels = [color for _ in range(side) for color in colors for _ in range(side)]
    return canvas


@pytest.mark.parametrize("name", DARK)
def test_light_order_survives_every_hour(name):
    """A ramp that turned upside down would make every volume read as a hole."""
    for code in ("#808080", "#6cae4a", "#bf8a5c", "#4a8fd0", "#cf2a34", "#f0d9a0"):
        levels = [to_oklch(grade(tone, name))[0] for tone in material_ramp(parse_color(code))]
        assert all(high > low - 0.004 for low, high in zip(levels, levels[1:])), (name, code, levels)


@pytest.mark.parametrize("name", DARK)
def test_colors_never_grow_and_holes_stay_open(name):
    canvas = filled(*(parse_color(code) for code in ("#38222d", "#6cae4a", "#6daf4b", "#f4f1e0")), (0, 0, 0, 0), (20, 60, 90, 120))
    before = len(set(canvas.pixels))
    apply_mood([canvas], name)
    assert len(set(canvas.pixels)) <= before
    assert canvas.pixels[8 * 4 + 1] == (0, 0, 0, 0) and canvas.pixels[-1][3] == 120


def test_light_and_shade_have_opposite_temperature():
    white, black = parse_color("#d8d8d8"), parse_color("#3a3a3a")
    lit, dark = to_oklch(grade(white, "sunset")), to_oklch(grade(black, "sunset"))
    assert 30 < lit[2] < 100 and 250 < dark[2] < 330  # gold on top, violet below
    assert to_oklch(grade(white, "night"))[0] < 0.65
    green = parse_color("#6cae4a")
    assert to_oklch(grade(green, "night"))[1] < to_oklch(green)[1] * 0.8
    assert grade(green, "noon") == green and grade(green, "night", 0) == green


def test_lamps_light_what_is_near_and_flames_stay_as_they_are():
    flame = parse_color(GLOW[1])
    canvas = Canvas(96, 64, fill=parse_color("#6cae4a"))
    canvas.set_pixel(2, 2, flame)
    apply_mood([canvas], {"hour": "night", "lamps": [{"x": 48, "y": 32, "r": 24}]})
    near, far = to_oklch(canvas.get_pixel(48, 32)), to_oklch(canvas.get_pixel(90, 4))
    assert near[0] > far[0] + 0.14 and near[2] < far[2]
    assert canvas.get_pixel(2, 2) == flame
    levels = [level for level, _ in lamp_levels(96, 64, [{"x": 48, "y": 32, "r": 24}])]
    assert set(levels) == {0, 1, 2, 3}
    row = levels[32 * 96:33 * 96]
    assert row[48:] == sorted(row[48:], reverse=True)  # each step is dimmer than the one inside it


def test_a_lamp_drawn_by_an_op_is_found():
    canvas = Canvas(64, 48, fill=parse_color("#6cae4a"))
    canvas.attachments.append({"type": "lamp", "at": [32, 24], "radius": 16})
    apply_mood([canvas], "night")
    assert canvas.get_pixel(32, 24) != canvas.get_pixel(1, 1)
    by_day = Canvas(64, 48, fill=parse_color("#6cae4a"))
    by_day.attachments = canvas.attachments
    apply_mood([by_day], "dawn")
    assert len(set(by_day.pixels)) == 1  # nobody sees a lantern at dawn


def test_requests_separate_the_place_from_the_hour():
    assert split_mood("pueblo al atardecer".split()) == (["pueblo"], "sunset")
    assert split_mood("bosque nevado de noche".split()) == (["bosque", "nevado"], "night")
    assert split_mood("snowy forest at night".split()) == (["snowy", "forest"], "night")
    assert split_mood("noche en el bosque".split()) == (["bosque"], "night")
    assert split_mood("valla de madera".split()) == ("valla de madera".split(), None)
    assert all(mood_name(word) in MOODS for word in WORDS)
    assert len(WORDS) == sum(len(mood.words.split()) for mood in MOODS.values())  # no word calls two hours


def test_new_draws_the_scene_at_that_hour(tmp_path, capsys):
    assert main(["new", "bosque de noche", "-o", str(tmp_path / "wood")]) == 0
    result = json.loads(capsys.readouterr().out)
    spec = json.loads((tmp_path / "wood" / "spec.json").read_text(encoding="utf-8"))
    assert result["route"] == "scene" and spec["mood"] == "night" and not result.get("warnings")
    with Image.open(result["check"]["sprite"]) as image:
        lights = sorted(to_oklch((*color, 255))[0] for _, color in image.convert("RGB").getcolors(4096))
    assert lights[len(lights) // 2] < 0.5


def test_spec_field_is_checked():
    for wrong, text in (("teatime", "must be one of"), ({"strength": 1}, "must be a name"), ({"hour": "night", "glow": 1}, "no field"),
                        ({"hour": "night", "strength": 3}, "strength"), ({"hour": "night", "lamps": [{"x": 1}]}, "lamp")):
        with pytest.raises(ValueError, match=text):
            run_frames({**MAP, "mood": wrong})
    plain, dusk = run_frames(MAP)[0][0], run_frames({**MAP, "mood": "anochecer"})[0][0]
    assert plain.pixels != dusk.pixels and len(set(dusk.pixels)) <= len(set(plain.pixels))


def test_moving_water_keeps_one_palette_at_night():
    spec = {**MAP, "ops": [{**MAP["ops"][0], "animate": True}]}
    day, night = run_frames(spec)[0], run_frames({**spec, "mood": "night"})[0]
    assert len({color for frame in night for color in frame.pixels}) <= len({color for frame in day for color in frame.pixels})


def test_command_writes_hours_one_file_or_a_day(tmp_path, capsys):
    source = tmp_path / "tile.png"
    image = Image.new("RGBA", (16, 16), "#6cae4a")
    image.paste("#38222d", (4, 4, 9, 9))
    image.save(source)
    assert main(["mood", str(source), "-o", str(tmp_path / "hours")]) == 0
    result = json.loads(capsys.readouterr().out)
    assert set(result["files"]) == set(HOURS) and (tmp_path / "hours" / "hours.png").exists()
    assert main(["mood", str(source), "--hour", "noche", "--lamp", "8,8,6", "-o", str(tmp_path / "night.png")]) == 0
    assert json.loads(capsys.readouterr().out)["hour"] == "night"
    assert main(["mood", str(source), "--cycle", "-o", str(tmp_path / "day.gif")]) == 0
    with Image.open(tmp_path / "day.gif") as day:
        assert day.n_frames == json.loads(capsys.readouterr().out)["frame_count"]
    assert main(["mood", "--list"]) == 0
    assert set(json.loads(capsys.readouterr().out)["moods"]) == set(MOODS)
    for wrong in (["--hour", "night", "--lamp", "8", "-o", str(tmp_path / "x.png")], ["-o", str(tmp_path / "x.png")], ["--cycle", "-o", str(tmp_path / "x.png")], []):
        assert main(["mood", str(source), *wrong]) == 1
        assert "pixelai mood" in capsys.readouterr().err


def test_a_tileset_at_night_uses_the_same_colors_everywhere(tmp_path, capsys):
    assert main(["tileset", "hierba y agua de noche", "-o", str(tmp_path / "lake"), "--animate"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["mood"] == "night"
    with Image.open(tmp_path / "lake" / "tileset.png") as sheet:
        assert max(to_oklch((*color, 255))[0] for _, color in sheet.convert("RGB").getcolors(4096)) < 0.64
