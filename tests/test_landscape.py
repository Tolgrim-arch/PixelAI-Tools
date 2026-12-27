"""Side-view landscapes: planes must close, distance must take contrast and speed away, and exports must load."""

import json
import math

from PIL import Image
import pytest

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.color import parse_color
from pixelai.exporter import _flat
from pixelai.landscape import COLORS, FRAMES, SIZE, camera_at, flatten, layers_of
from pixelai.landscape_biomes import BIOMES
from pixelai.landscape_sky import AIRS
from pixelai.landscape_view import SEASONS, View
from pixelai.picture_critique import critique
from pixelai.runner import run_frames
from pixelai.tone_ramp import to_oklch
from pixelai.world_request import landscape_in, route_of

W, H = 160, 90


def lab(color):
    light, chroma, hue = to_oklch(color)
    return light, chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))


@pytest.mark.parametrize("season", SEASONS)
@pytest.mark.parametrize("biome", BIOMES)
def test_every_place_fills_the_picture_with_a_short_palette(biome, season):
    seen = flatten(layers_of(biome, "noon", W, H, 3, season))
    assert None not in seen
    assert 16 <= len(set(seen)) <= COLORS


@pytest.mark.parametrize("hour", ["night", "overcast"])
@pytest.mark.parametrize("biome", BIOMES)
def test_places_under_snow_pass_the_critique_of_pictures(biome, hour):
    """Winter and low light bring all the tones together: a palette of 36 used to hold pairs like #4d75a5 and #4e75a4."""
    canvas = Canvas(*SIZE)
    canvas.pixels = flatten(layers_of(biome, hour, *SIZE, 3, "winter"))
    assert critique(canvas)["issues"] == []


@pytest.mark.parametrize("hour", AIRS)
def test_every_hour_changes_the_whole_picture(hour):
    seen, noon = (flatten(layers_of("hills", name, W, H, 3)) for name in (hour, "noon"))
    assert hour == "noon" or sum(a == b for a, b in zip(seen, noon)) < 0.1 * len(seen)
    assert seen == flatten(layers_of.__wrapped__("hills", hour, W, H, 3))  # the same request gives the same pixels


@pytest.mark.parametrize("biome", BIOMES)
def test_planes_close_from_left_to_right(biome):
    """The step from the last column to the first one is no harder than the steps inside the plane."""
    for layer in layers_of(biome, "sunset", W, H, 5):
        rows = layer.plane.pixels()
        columns = [rows[x::W] for x in range(W)]
        steps = [sum(a != b for a, b in zip(columns[x], columns[(x + 1) % W])) for x in range(W)]
        assert steps[-1] <= max(steps[:-1]), layer.name


@pytest.mark.parametrize("biome", BIOMES)
def test_near_planes_move_faster(biome):
    speeds = [layer.speed for layer in layers_of(biome, "noon", W, H, 1)]
    assert speeds == sorted(speeds) and speeds[0] < 0.1 and 1.0 in speeds and speeds[-1] > 1


@pytest.mark.parametrize("hour", AIRS)
def test_distance_takes_contrast_away_and_goes_to_the_haze(hour):
    view = View(W, H, 1, hour, "summer", 0.155)
    haze, last = lab(parse_color(AIRS[hour].haze)), None
    for far in (0.0, 0.25, 0.5, 0.75):
        tones = [lab(tone) for tone in view.tones("pine", far)]
        contrast, away = tones[-1][0] - tones[0][0], sum(math.dist(tone, haze) for tone in tones)
        assert last is None or (contrast < last[0] and away < last[1])
        last = contrast, away


def test_the_camera_comes_back_and_a_full_turn_repeats():
    layers = layers_of("coast", "noon", W, H, 2)
    assert camera_at(0, FRAMES, 60) == 0 and camera_at(FRAMES // 2, FRAMES, 60) == pytest.approx(60)
    ground = [layer for layer in layers if layer.name == "ground"]
    assert flatten(ground, 0) == flatten(ground, W) != flatten(ground, 7)


def test_without_floor_the_game_draws_its_own_ground():
    names = [layer.name for layer in layers_of("mountains", "noon", W, H, 1, "summer", 0.0)]
    assert "ground" not in names and "front" not in names
    tall = layers_of("mountains", "noon", W, H, 1, "summer", 0.36)
    ground = next(layer.plane for layer in tall if layer.name == "ground")
    assert min(y for _, y in ground.px) > 0.55 * H and sum(1 for x in range(W) if (x, round(0.7 * H)) in ground.px) == W


def test_the_op_draws_loops_and_chooses_planes():
    op = {"op": "landscape", "biome": "desert", "hour": "atardecer", "seed": 4}
    spec = {"width": W, "height": H, "fresh": True, "style": "lineless", "auto_pad": False}
    still = run_frames({**spec, "ops": [op]})[0]
    moving = run_frames({**spec, "ops": [{**op, "animate": True}]})[0]
    assert len(still) == 1 and len(moving) == FRAMES and moving[0].pixels == still[0].pixels != moving[6].pixels
    alone = run_frames({**spec, "ops": [{**op, "only": ["mesas"]}]})[0][0]
    assert any(color[3] == 0 for color in alone.pixels) and any(color[3] == 255 for color in alone.pixels)


@pytest.mark.parametrize("change,words", [
    ({"biome": "moon"}, "forest"), ({"hour": "cave"}, "fog"), ({"season": "monsoon"}, "winter"), ({"floor": 0.9}, "0.45"),
    ({"skip": ["trees"]}, "near_trees"), ({"w": 90, "h": 90}, "128"), ({"w": 160, "h": 150}, "wider"), ({"only": []}, "no plane"),
])
def test_errors_name_the_fix(change, words):
    with pytest.raises(ValueError, match=words):
        run_frames({"width": W, "height": H, "ops": [{"op": "landscape", "seed": 1, **change}]})


ROUTES = {
    "fondo de montanas al atardecer": {"biome": "mountains", "hour": "sunset"}, "paisaje de bosque": {"biome": "forest"},
    "paisaje nevado": {"biome": "mountains", "season": "winter"}, "montanas nevadas": {"biome": "mountains", "season": "winter"},
    "fondo de combate en el bosque": {"biome": "forest", "floor": 0.36}, "battle background desert": {"biome": "desert", "floor": 0.36},
    "parallax forest at dawn": {"biome": "forest", "hour": "dawn"}, "desierto al atardecer": {"biome": "desert", "hour": "sunset"},
    "fondo de colinas en otono": {"biome": "hills", "season": "autumn"}, "fondo animado de mar": {"biome": "coast"},
}


@pytest.mark.parametrize("text", sorted(ROUTES))
def test_requests_name_place_season_hour_and_use(text):
    assert route_of(text.split()) == "landscape" and landscape_in(text.split()) == (ROUTES[text], [])


@pytest.mark.parametrize("text,route", [
    ("bosque al atardecer", "scene"), ("playa", "scene"), ("mapa de bosque", "scene"), ("pueblo con montanas de fondo", "scene"), ("desierto", "floor"),
    ("tileset de desierto", "tileset"), ("fondo de combate", "backdrop"), ("fondo remolino azul", "backdrop"), ("espiritu del bosque", None), ("gema del mar", None),
])
def test_other_requests_keep_their_generator(text, route):
    assert route_of(text.split()) == route


def test_the_command_writes_planes_that_add_up_to_the_picture(tmp_path, capsys):
    folder = tmp_path / "sierra"
    assert main(["landscape", "montañas al amanecer 160x90", "-o", str(folder), "--seed", "2"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert (result["biome"], result["hour"], result["width"], result["height"]) == ("mountains", "dawn", W, H)
    whole = Image.open(folder / "landscape.png").convert("RGBA")
    stack = Image.new("RGBA", (W, H))
    for plane in json.loads((folder / "layers.json").read_text(encoding="utf-8"))["layers"]:
        stack.alpha_composite(Image.open(folder / plane["file"]).convert("RGBA"))
        assert f'path="{plane["file"]}"' in (folder / "landscape.tscn").read_text(encoding="utf-8")
    assert stack.tobytes() == whole.tobytes()
    drawn = run_frames(json.loads((folder / "spec.json").read_text(encoding="utf-8")))[0][0]
    assert drawn.pixels == _flat(whole)
    with Image.open(folder / "preview.gif") as preview:
        assert preview.n_frames > FRAMES // 2
    assert main(["landscape", "montañas", "-o", str(folder)]) != 0  # nothing is overwritten


def test_new_reaches_the_landscape_and_says_what_it_left_out(tmp_path, capsys):
    assert main(["new", "fondo de playa morada de noche", "-o", str(tmp_path / "beach")]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["route"] == "landscape" and result["hour"] == "night" and "morada" in result["warnings"][0]
    assert main(["landscape", "--list"]) == 0
    assert set(json.loads(capsys.readouterr().out)["biomes"]) == set(BIOMES)
