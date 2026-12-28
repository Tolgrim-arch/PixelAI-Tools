"""What separates the palettes of known artists from careless ones, and whether following the advice repairs them."""
import colorsys
import json
import random
import re

import pytest

from pixelai.cli import main
from pixelai.color import parse_color
from pixelai.palette_critique import LIMITS, critique
from pixelai.palettes import get_palette, list_palettes


def hsv(hue, saturation, value):
    return (*(round(255 * part) for part in colorsys.hsv_to_rgb(hue, saturation, value)), 255)


def dice(seed, count=16):
    roll = random.Random(seed)
    return [(roll.randrange(256), roll.randrange(256), roll.randrange(256), 255) for _ in range(count)]


CARELESS = {
    "rainbow": ([hsv(k / 16, 1, 1) for k in range(16)], {"value_range", "loud_colors", "calm_colors", "lone_tones"}),
    "rainbow and grays": ([hsv(k / 10, 0.9, 0.9) for k in range(10)] + [(v, v, v, 255) for v in range(0, 256, 51)], {"lone_tones"}),
    "names of the web": ([parse_color(code) for code in "#000000 #ffffff #ff0000 #00ff00 #0000ff #ffff00 #00ffff #ff00ff #808080 #c0c0c0 #800000 #808000 #008000 #800080 #008080 #000080".split()],
                         {"loud_colors", "lone_tones"}),
    "only pastel": ([hsv(k / 12, 0.25, 1) for k in range(12)], {"value_range"}),
    "only dark": ([hsv(k / 12, 0.6, 0.35) for k in range(12)], {"value_range", "lone_tones"}),
    "ramps with one slider": ([(*(round(255 * part) for part in colorsys.hls_to_rgb(hue, light, 0.8)), 255) for hue in (0, 0.08, 0.33, 0.6) for light in (0.2, 0.4, 0.6, 0.8)], {"calm_colors"}),
    "near twins": ([(120 + 3 * k, 90 + 2 * k, 60 + 2 * k, 255) for k in range(12)] + [(20, 20, 30, 255), (240, 240, 230, 255)], {"value_gap", "twin_colors", "lone_tones"}),
}


@pytest.mark.parametrize("name", list_palettes())
def test_the_palettes_of_the_tool_pass(name):
    """Eight of them are by artists whose palettes are used everywhere, such as DawnBringer, Endesga, GrafxKid and Kerrie Lake."""
    assert not critique(get_palette(name).values())["issues"]


@pytest.mark.parametrize("name", CARELESS)
def test_careless_palettes_are_caught(name):
    colors, wanted = CARELESS[name]
    issues = critique(colors)["issues"]
    assert {issue["measure"] for issue in issues} == wanted
    assert all(issue["problem"] and issue["fix"] and "{" not in issue["problem"] + issue["fix"] for issue in issues)


def test_every_limit_is_tried():
    assert set().union(*(wanted for _, wanted in CARELESS.values())) == set(LIMITS)
    assert sum(bool(critique(dice(seed))["issues"]) for seed in range(12)) >= 8, "sixteen random colors are seldom a palette"


def advised(issue):
    return [parse_color(code) for code in re.findall(r"#[0-9a-f]{6}", issue["fix"])]


@pytest.mark.parametrize("name, measure", (("near twins", "value_gap"), ("only pastel", "value_range"), ("ramps with one slider", "calm_colors")))
def test_the_colors_of_the_advice_repair_the_fault(name, measure):
    colors, _ = CARELESS[name]
    issue = next(issue for issue in critique(colors)["issues"] if issue["measure"] == measure)
    after = critique([*colors, *advised(issue)])
    assert abs(after["measures"][measure] - issue["limit"]) < abs(issue["value"] - issue["limit"]) or measure not in {one["measure"] for one in after["issues"]}


def test_a_short_palette_is_judged_as_one():
    """Four greens of a handheld console cannot have ramps for every material."""
    assert set(critique(get_palette("gameboy").values())["measures"]) == {"value_range", "value_gap", "twin_colors"}
    with pytest.raises(ValueError, match="2 colors or more"):
        critique([(1, 2, 3, 255), (1, 2, 3, 255)])


def test_the_command_numbers_the_faults_on_the_sheet(tmp_path, capsys):
    path, sheet = tmp_path / "web.hex", tmp_path / "web.png"
    path.write_text("\n".join("%02x%02x%02x" % color[:3] for color in CARELESS["names of the web"][0]), encoding="utf-8")
    assert main(["palette", "critique", str(path)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert [issue["measure"] for issue in result["critique"]] == ["loud_colors", "lone_tones"] and "critique[0]" in result["next"]
    assert main(["palette", "critique", str(path), "-o", str(sheet), "--place", "pantano de noche"]) == 0
    assert json.loads(capsys.readouterr().out)["review"] == str(sheet) and sheet.is_file()
