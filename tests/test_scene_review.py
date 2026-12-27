"""A map or a landscape is checked as a whole: its values, its layout and the sheet that shows both."""

import colorsys
import json
import random

import pytest
from PIL import Image

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.layout_check import layout_issues, still_canvas
from pixelai.picture_critique import LIMITS, critique
from pixelai.runner import run_frames
from pixelai.scene_library import PLACES, place_spec
from pixelai.scene_review import WIDTH, review_picture, three_values, values_of

GRASS = ["gggggggggg"] * 8
POND = ["gggggggggg", *["ggwwwwwwgg"] * 5, *GRASS[:2]]


def scene(*props, rows=GRASS, **more):
    """A map of 160x128 with props written as (kind, x, y, fields)."""
    ops = [{"op": "terrain", "kind": "map", "tile_size": 16, "seed": 1, "rows": rows}]
    ops += [{"op": "scenery", "kind": kind, "x": x, "y": y, "seed": k, "shadow": "cast", **(rest[0] if rest else {})} for k, (kind, x, y, *rest) in enumerate(props)]
    return {"width": 160, "height": 16 * len(rows), "style": "lineless", "auto_pad": False, "ops": ops, **more}


def measures(spec):
    return {issue["measure"]: issue for issue in layout_issues(spec)}


def painted(canvas, change):
    """The same drawing with every color changed."""
    other, table = Canvas(canvas.width, canvas.height), {color: change(color) for color in set(canvas.pixels)}
    other.pixels = [table[color] for color in canvas.pixels]
    return other


# --- the finished places are the good examples --------------------------------------------------------------------


@pytest.mark.parametrize("season", [None, "winter", "autumn"])
@pytest.mark.parametrize("name", PLACES)
def test_every_finished_place_passes_its_own_check(name, season):
    spec = place_spec(name, season)
    assert layout_issues(spec) == []
    assert critique(run_frames(spec)[0][0])["issues"] == []


# --- broken on purpose, one thing at a time -----------------------------------------------------------------------


def neon(color):
    hue, much, value = colorsys.rgb_to_hsv(*(part / 255 for part in color[:3]))
    return (*(round(255 * part) for part in colorsys.hsv_to_rgb(hue, min(1, much * 1.8), min(1, value * 1.25))), 255)


def washed(color):
    return (*(round(150 + (part - 150) * 0.3) for part in color[:3]), 255)


def gray_when_dark(color):
    return color if sum(color[:3]) > 330 else (*[sum(color[:3]) // 3] * 3, 255)


@pytest.mark.parametrize(("change", "measure"), [(neon, "loud_area"), (washed, "value_range"), (gray_when_dark, "gray_shadow")])
def test_a_ruined_color_is_named(change, measure):
    village = run_frames(place_spec("village"))[0][0]
    issue = next(one for one in critique(painted(village, change))["issues"] if one["measure"] == measure)
    assert issue["fix"] and issue["limit"] == LIMITS[measure].value


def test_noise_has_no_calm_and_no_clusters():
    noisy, rng = run_frames(place_spec("village"))[0][0].copy(), random.Random(1)
    noisy.pixels = [tuple(max(0, min(255, part + rng.choice((-34, 34)))) for part in color[:3]) + (255,) if rng.random() < 0.25 else color for color in noisy.pixels]
    found = {issue["measure"]: issue for issue in critique(noisy)["issues"]}
    assert {"quiet_area", "lone_pixels"} <= set(found) and len(found["lone_pixels"]["area"]) == 4


def test_colors_that_nobody_can_tell_apart_are_named():
    village = run_frames(place_spec("village"))[0][0].copy()
    village.pixels = [(min(255, color[0] + 2 * (at // 16 % 2)), *color[1:]) for at, color in enumerate(village.pixels)]  # every other column of cells
    assert [issue["measure"] for issue in critique(village)["issues"]] == ["twin_colors"]


def test_a_sprite_or_a_tile_is_not_a_picture():
    assert critique(Canvas(32, 32, fill=(90, 160, 80, 255))) is None  # a tile
    assert critique(Canvas(160, 128)) is None  # nothing but transparency


# --- the layout ---------------------------------------------------------------------------------------------------


def test_only_what_floats_may_stand_in_the_water():
    wet = measures(scene(("barrel", 64, 40), ("lily", 90, 60), ("boat", 40, 50), rows=POND))
    assert wet["wet_feet"]["ops"] == [1]
    bridged = measures(scene(("bridge", 56, 16, {"w": 32, "h": 80}), ("barrel", 64, 40), rows=POND))
    assert "wet_feet" not in bridged


def test_what_stands_behind_is_painted_first():
    wrong, right = scene(("house", 30, 40), ("pine", 50, 20)), scene(("pine", 50, 20), ("house", 30, 40))
    assert measures(wrong)["paint_order"]["ops"] == [2, 1]
    assert "paint_order" not in measures(right)


def test_a_row_of_copies_is_not_a_wood():
    fence = [("tree", x, 20, {"seed": 7}) for x in (0, 40, 80, 120)]
    found = measures(scene(*fence))
    assert found["in_a_row"]["ops"] == found["same_drawing"]["ops"] == [1, 2, 3, 4]
    assert measures(scene(("tree", 0, 14), ("pine", 20, 22), ("tree", 44, 10), ("pine", 100, 12), ("tree", 118, 30))) == {}


def test_one_picture_has_one_kind_of_shadow():
    found = measures(scene(("tree", 10, 20), ("rock", 90, 60, {"shadow": "contact"})))
    assert found["mixed_shadows"]["ops"] == [2]


def test_a_path_needs_two_cells():
    thin = ["gggggggggg", "gggggggggg", "gggggggggg", "dddddddddd", "gggggggggg", "gggggggggg", "gggggggggg", "gggggggggg"]
    wide = [*thin[:4], "dddddddddd", *thin[5:]]
    props = ("tree", 10, 8), ("rock", 90, 80)
    assert measures(scene(*props, rows=thin))["thin_path"]["area"] == [16, 48, 128, 16]
    assert "thin_path" not in measures(scene(*props, rows=wide))


def test_somebody_has_to_walk_there():
    crowd = [(kind, x, y) for y in range(-10, 110, 20) for x, kind in zip(range(-6, 150, 22), ("tree", "pine", "willow") * 3)]
    assert measures(scene(*crowd))["no_room"]["value"] < 0.30


def test_what_has_the_tones_of_the_ground_is_lost():
    spec = scene(("pine", 40, 40), ("tree", 90, 60))
    assert measures(spec) == {}
    spec["ops"][0]["colors"] = {"grass": "#1f4f45"}  # the green of the shadows of a pine
    assert measures(spec)["sunken_prop"]["ops"] == [1]


def test_a_spec_without_a_map_has_no_layout():
    assert layout_issues({"width": 32, "height": 32, "ops": [{"op": "rect", "x": 4, "y": 4, "w": 8, "h": 8, "color": "#ff0000"}]}) == []


# --- the sheet ----------------------------------------------------------------------------------------------------


def check(spec, directory, capsys):
    directory.mkdir(exist_ok=True)
    (directory / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    assert main(["check", str(directory / "spec.json")]) == 0
    return json.loads(capsys.readouterr().out)


def test_check_shows_a_map_whole_with_its_faults(tmp_path, capsys):
    result = check(scene(("house", 30, 40), ("pine", 50, 20)), tmp_path, capsys)
    assert result["critique"][0]["measure"] == "paint_order" and "critique[0] (paint_order)" in result["next"]
    with Image.open(result["review"]) as sheet:
        assert sheet.width == WIDTH and sheet.height < 1200
        assert any(color == (255, 93, 115) for _, color in sheet.convert("RGB").getcolors(1 << 20))  # the box around the fault


def test_a_clean_map_asks_for_eyes_and_a_loop_shows_what_moves(tmp_path, capsys):
    lake = scene(("tree", 0, 10), ("campfire", 130, 100), rows=POND)
    still = check(lake, tmp_path / "still", capsys)
    alive = check({**lake, "ops": [{**op, "animate": True} for op in lake["ops"]]}, tmp_path / "alive", capsys)
    assert alive["frame_count"] == 8 and still["critique"] == alive["critique"] == [] and "critique[0]" not in still["next"]
    with Image.open(still["review"]) as one, Image.open(alive["review"]) as other:
        assert other.height > one.height


def test_a_tile_keeps_its_own_sheet(tmp_path, capsys):
    tile = {"width": 16, "height": 16, "style": "lineless", "auto_pad": False, "ops": [{"op": "terrain", "kind": "tile", "ground": "grass"}]}
    assert "tiled" in check(tile, tmp_path, capsys)


def test_fog_bare_ground_and_battle_backgrounds_are_pale_on_purpose(tmp_path):
    fog = {**place_spec("swamp"), "mood": {"hour": "fog"}}
    war = {"width": 240, "height": 136, "style": "lineless", "auto_pad": False, "ops": [{"op": "backdrop", "kind": "swirl", "color": "#4a6fb5", "seed": 1}]}
    for name, spec in (("fog", fog), ("war", war), ("bare", scene())):
        canvas, path = still_canvas(spec), tmp_path / f"{name}.png"
        image = Image.new("RGBA", (canvas.width, canvas.height))
        image.putdata(canvas.pixels)
        image.save(path)
        assert critique(canvas)["measures"]["value_range"] < 0.24
        assert "value_range" not in [issue["measure"] for issue in review_picture(spec, path, tmp_path / "review.png")]


def test_half_closed_eyes_leave_three_masses():
    masses = three_values(values_of(still_canvas(place_spec("forest"), mood="night"))).getcolors()
    assert len(masses) == 3
    assert min(masses)[1] == max(value for _, value in masses)  # the light of the fire is the smallest and the lightest


def test_critique_reads_a_finished_picture_too(tmp_path, capsys):
    canvas = still_canvas(place_spec("oasis"))
    image = Image.new("RGBA", (canvas.width, canvas.height))
    image.putdata(canvas.pixels)
    image.save(tmp_path / "oasis.png")
    assert main(["critique", str(tmp_path / "oasis.png")]) == 0
    assert set(json.loads(capsys.readouterr().out)["sprites"][0]["measures"]) == set(LIMITS)
