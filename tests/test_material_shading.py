"""Materials, boxes and the words that select them."""
import json
from collections import Counter

import pytest

from pixelai.cli import main
from pixelai.color import luminance
from pixelai.form_shading import material_mask
from pixelai.item_library import MATERIAL_SAMPLES, item_spec, material_spec
from pixelai.material_shading import ALIASES, BOUNCE, GLOW, MATERIALS, VEIN, VEIN_CORE, material_named, surface_ramp
from pixelai.runner import run_frames
from pixelai.subject import match_subject
from pixelai.tone_ramp import to_oklch

DISC = {(x, y) for x in range(32) for y in range(32) if (x - 16) ** 2 + (y - 16) ** 2 <= 169}
BOX = {"id": "b", "shape": "prism", "points": [[3, 13], [19, 17], [19, 30], [3, 25]], "depth": [10, -9], "color": "#a5683a", "material": "wood"}


def _frame(parts, **op):
    return run_frames({"width": 32, "height": 32, "style": "lineless",
                       "ops": [{"op": "shaded_parts", "size": 32, "parts": parts, **op}]})[0][0]


def test_every_material_has_a_sample_and_aliases_resolve():
    assert set(MATERIAL_SAMPLES) == set(MATERIALS)
    assert all(material_named(name) is MATERIALS[target] for name, target in ALIASES.items())


@pytest.mark.parametrize("name", sorted(MATERIALS))
@pytest.mark.parametrize("form", ("round", "facets", "prism"))
@pytest.mark.parametrize("size", (16, 32, 64))
def test_materials_render_opaque_and_without_warnings(name, form, size):
    frame = run_frames(material_spec(name, size, form))[0][0]
    colors = {pixel for pixel in frame.pixels if pixel[3]}
    assert not frame.warnings and {pixel[3] for pixel in frame.pixels} == {0, 255} and 4 <= len(colors) <= 16


@pytest.mark.parametrize("name", sorted(MATERIALS))
def test_grain_leaves_clusters_not_sand(name):
    tones = material_mask(DISC, 32, name, "round")
    lone = sum(all(tones.get((x + dx, y + dy)) != tone for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
               for (x, y), tone in tones.items())
    assert set(tones) == DISC and lone < 0.06 * len(DISC)


def test_metal_mirrors_and_gems_let_the_light_through():
    metal = Counter(material_mask(DISC, 32, "metal", "round").values())
    assert metal[5] and metal[0] and metal[BOUNCE]
    gem = material_mask(DISC, 32, "gem", "round")
    glow = [y for (_, y), tone in gem.items() if tone == GLOW]
    dark = [y for (_, y), tone in gem.items() if tone <= 1]
    assert sum(glow) / len(glow) > sum(dark) / len(dark)  # the far side is the bright one


def test_shadows_change_hue_and_keep_color():
    ramp = surface_ramp((224, 160, 48, 255), "warm", "metal")
    tones = [luminance(color) for color in ramp[:6]]
    assert tones == sorted(tones)
    red, green, blue, _ = ramp[1]
    assert red > 1.5 * green > blue  # gold darkens through orange, not through gray


@pytest.mark.parametrize("gold", [(224, 160, 48, 255), (242, 200, 56, 255)])
def test_gold_throws_back_orange_and_not_the_pink_of_skin(gold):
    light, chroma, hue = to_oklch(surface_ramp(gold, "warm", "metal")[BOUNCE])
    assert 45 < hue < 80 and chroma > 0.1


def test_a_part_keeps_its_grain_when_it_moves():
    moved = {(x + 5, y + 3) for x, y in DISC}
    for name in MATERIALS:
        here, there = material_mask(DISC, 40, name, "round"), material_mask(moved, 40, name, "round")
        assert {(x + 5, y + 3): tone for (x, y), tone in here.items()} == there


def test_box_sides_take_different_light_and_can_be_decorated():
    frame = _frame([BOX])
    mean = lambda x0, y0: sum(luminance(frame.get_pixel(x0 + dx, y0 + dy)) for dx in range(4) for dy in range(4)) / 16
    top, front, right = mean(14, 8), mean(8, 20), mean(23, 17)
    assert top > right and front > right
    marked = _frame([BOX, {"shape": "rect", "x": 0, "y": 0, "w": 32, "h": 32, "color": "#ff00ff", "form": "flat", "on": "b.top"}])
    painted = [i for i, pixel in enumerate(marked.pixels) if pixel == (255, 0, 255, 255)]
    assert 40 < len(painted) < 250


def test_vein_lights_the_cracks():
    tones = material_mask(DISC, 32, "stone", "facets", vein=True)
    assert 20 < sum(tone in (VEIN, VEIN_CORE) for tone in tones.values()) < 0.35 * len(DISC)


@pytest.mark.parametrize("change,message", [
    ({"material": "plastic"}, "material must be one of"),
    ({"texture": "stone"}, "material or a texture, not both"),
    ({"facing": "up"}, "facing must be viewer or top"),
    ({"material": None, "taper": 0.5}, "taper needs a prism with a material"),
    ({"front": "#ffffff"}, "color the front by painting"),
])
def test_errors_name_the_fix(change, message):
    with pytest.raises(ValueError, match=message):
        _frame([{**BOX, **change}])


def test_cut_forms_ask_for_a_material():
    with pytest.raises(ValueError, match="needs a material"):
        _frame([{"shape": "ellipse", "cx": 16, "cy": 16, "rx": 9, "ry": 9, "color": "#808080", "form": "facets"}])


def test_material_words_change_the_surface():
    spec, ignored = item_spec("sword", ["wooden", "sword"], 32)
    blades = [part for part in spec["ops"][0]["parts"] if part.get("color") == "blade"]
    assert blades and all(part["material"] == "wood" for part in blades) and not ignored


@pytest.mark.parametrize("request_text,subject", [
    ("stone golem", None), ("golem de piedra", None), ("piedra gris", "piedra"), ("stone sword", "sword"), ("espada de piedra", "espada"),
])
def test_a_material_is_not_the_subject(request_text, subject):
    known = dict.fromkeys(("piedra", "stone", "sword", "espada"))
    assert match_subject(request_text, known) == subject


def test_form_shade_takes_a_material_per_color():
    spec = {"width": 32, "height": 32, "ops": [{"op": "circle", "cx": 16, "cy": 16, "r": 12, "color": "#8f9bb0", "fill": True}],
            "post": [{"op": "form_shade", "colors": {"#8f9bb0": {"material": "metal"}}}]}
    assert len(set(run_frames(spec)[0][0].pixels)) >= 7


def test_materials_sheet(tmp_path, capsys):
    assert main(["items", "--materials", "-o", str(tmp_path / "m.png")]) == 0
    result = json.loads(capsys.readouterr().out)
    assert set(result["materials"]) == set(MATERIALS) and (tmp_path / "m.png").is_file()
