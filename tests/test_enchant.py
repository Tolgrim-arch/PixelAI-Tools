"""An element on an item: its matter takes the ramp, a few marks leave it, and the item is still what the player reads first."""

import json

import pytest
from PIL import Image

from pixelai import cli, fx
from pixelai.canvas import Canvas
from pixelai.color import parse_color
from pixelai.elements import body_ramp, clings_of, ramps_of, shelf, themes
from pixelai.enchant import FRAMES, WAYS, apply_enchant, charged, marks_of, missing_air
from pixelai.enchant_body import Body, body_of, contour
from pixelai.exporter import export_png
from pixelai.item_elements import Charge, charge_in, elements_in, enchant_item
from pixelai.item_library import COLOR_WORDS, item_spec, recipes
from pixelai.item_request import requested_spec
from pixelai.runner import run_frames, run_spec
from pixelai.sprite_cli import new_sprite
from pixelai.subject import words_of

SHAPE = ["..###..", ".#####.", "#######", ".#####.", "..###.."]


def spots(rows):
    return {(x, y) for y, row in enumerate(rows) for x, letter in enumerate(row) if letter == "#"}


def element_spec(name, element, size=32, moving=False, color=None):
    spec, _ = item_spec(name, [], size, outline="ink")
    enchant_item(spec, Charge(element, color), recipes()[name], moving)
    return spec


def loop(name, element, size=32):
    """The drawing under the marks, and the frames of its loop."""
    spec = element_spec(name, element, size, moving=True)
    plain = run_spec({key: value for key, value in spec.items() if key not in ("fx", "color_limit")})
    return plain, run_frames({key: value for key, value in spec.items() if key != "color_limit"})[0]


# ---------------------------------------------------------------- the sprite as the marks see it


def test_the_contour_walks_once_around_a_shape():
    ring = contour(spots(SHAPE))
    assert len(ring) == len(set(ring)) == 12
    assert all(max(abs(ax - bx), abs(ay - by)) == 1 for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]))


def test_the_contour_walks_back_along_a_thin_part():
    assert sorted(contour(spots(["##"]))) == [(0, 0), (1, 0)]
    assert contour(spots(["#"])) == [(0, 0)]
    assert contour(spots(["#..", ".#.", "..#"])).count((1, 1)) == 2  # there and back


def test_the_directions_of_a_contour_point_to_the_air():
    body = Body(9, 7, frozenset((x + 1, y + 1) for x, y in spots(SHAPE)), frozenset({(4, 3)}))
    for one in body.shore:
        assert (one.x - 4) * one.nx + (one.y - 3) * one.ny > 0


def test_a_thin_rim_lets_the_element_out_and_a_bottle_does_not():
    def body(name, size):
        return body_of(run_spec(item_spec(name, [], size, outline="ink")[0]), set())
    assert not body("shield", 32).shut and not body("sword", 16).shut
    assert body("potion", 32).shut and body("potion", 16).shut


@pytest.mark.parametrize("name", ["sword", "axe", "hammer", "spear", "staff", "shield", "gem", "orb", "heart", "potion", "pickaxe", "helmet"])
@pytest.mark.parametrize("size", [16, 32])
def test_the_main_matter_of_a_finished_sprite_is_the_part_that_a_recipe_names(name, size):
    spec, _ = item_spec(name, [], size, outline="ink")
    guess = body_of(run_spec(spec), set()).matter
    ramp = ["#101060", "#2020a0", "#4040e0", "#8080ff", "#e0e0ff"]
    spec["ops"][0]["colors"][recipes()[name]["charge"]] = ramp
    drawn, tones = run_spec({**spec, "color_limit": None}), {parse_color(tone) for tone in ramp}
    named = {(k % size, k // size) for k, pixel in enumerate(drawn.pixels) if pixel in tones}
    assert len(guess & named) > 0.55 * len(guess | named)


# ---------------------------------------------------------------- what every element must keep


@pytest.mark.parametrize("element", themes())
@pytest.mark.parametrize("name, size", [("sword", 32), ("orb", 32), ("axe", 16), ("heart", 16)])
def test_an_element_moves_without_hiding_the_item(element, name, size):
    plain, frames = loop(name, element, size)
    solid = [k for k, pixel in enumerate(plain.pixels) if pixel[3]]
    ramps = {parse_color(tone) for tone in ramps_of(element)["glow"] + body_ramp(element)}
    known = {plain.pixels[k] for k in solid} | ramps
    assert len(frames) == FRAMES
    assert len({tuple(frame.pixels) for frame in frames}) >= 3, "it moves"
    for frame in frames:
        assert all(frame.pixels[k][3] == 255 for k in solid), "the silhouette is still whole"
        assert {pixel for pixel in frame.pixels if pixel[3]} <= known, "no color of its own"
        assert sum(frame.pixels[k] != plain.pixels[k] for k in solid) < 0.4 * len(solid)
    assert any(pixel[3] and not under[3] for frame in frames for pixel, under in zip(frame.pixels, plain.pixels)) or frames[0].pixels != frames[3].pixels


@pytest.mark.parametrize("element", themes())
def test_a_loop_closes_and_starts_on_its_richest_drawing(element):
    sword = run_spec(element_spec("sword", element, moving=True) | {"fx": []})
    frames = [apply_enchant(sword, k, FRAMES, element) for k in range(FRAMES + 1)]
    assert frames[0].pixels == frames[-1].pixels
    marks = [len(frame.no_outline) for frame in frames]
    assert marks[0] >= 0.6 * max(marks)


def test_every_way_to_move_is_used_and_exists():
    used = {one["way"] for element in themes() for one in clings_of(element)} | {one["way"] for one in clings_of("fire", closed=True)}
    assert used == set(WAYS)


def test_the_marks_of_a_small_sprite_are_small():
    for name, sizes in shelf()["shapes"].items():
        large, small = (max(len(rows) * len(rows[0]) for rows in sizes[size]) for size in ("32", "16"))
        assert small <= large, name
        assert all(len({len(row) for row in rows}) == 1 for size in sizes.values() for rows in size), f"{name}: every row of a drawing has one length"


def test_a_potion_boils_inside_its_glass():
    for size in (16, 32):
        plain, frames = loop("potion", "fire", size)
        assert all((pixel[3] > 0) == (under[3] > 0) for frame in frames for pixel, under in zip(frame.pixels, plain.pixels))
        assert len({tuple(frame.pixels) for frame in frames}) >= 6


def test_an_item_that_fills_its_tile_still_moves():
    plain, frames = loop("staff", "fire", 16)  # its orb touches the upper border
    assert len({tuple(frame.pixels) for frame in frames}) >= 6
    still = run_spec(element_spec("staff", "fire", 16) | {"color_limit": None})
    assert still.pixels == plain.pixels or sum(a != b for a, b in zip(still.pixels, plain.pixels)) < 12, "a still keeps its shading"


def test_the_side_of_the_canvas_cuts_no_flame():
    """A bell that fills its tile has a little air over its lip, and a flame there was a red block against the side."""
    plain, frames = loop("bell", "fire", 16)
    for frame in frames:
        burning = {k % 16 for k, (now, before) in enumerate(zip(frame.pixels, plain.pixels)) if now[3] and not before[3]}
        assert not burning & {0, 15}


def test_there_are_never_two_tongues_because_they_look_like_horns():
    body = Body(40, 40, frozenset((x, y) for x in range(10, 24) for y in range(20, 34)), frozenset((x, y) for x in range(11, 23) for y in range(21, 33)))
    tops = marks_of(body, clings_of("ice"), 0.0)
    columns = sorted({x for (x, y), step in tops.items() if y < 18 and step > 1})
    groups = 1 + sum(b - a > 1 for a, b in zip(columns, columns[1:]))
    assert groups in (1, 3)


# ---------------------------------------------------------------- on a finished file


def test_a_steel_sword_turns_into_ice_and_keeps_its_gold_and_leather():
    steel = run_spec(item_spec("sword", [], 32, outline="ink")[0])
    ice = fx.apply_fx_pipeline([steel], [{"type": "enchant", "element": "ice"}])[0]
    blade = body_of(steel, set()).matter
    ramp = {parse_color(tone) for tone in body_ramp("ice")}
    assert all(ice.pixels[y * 32 + x] in ramp for x, y in blade)
    changed = {(k % 32, k // 32) for k, pixel in enumerate(steel.pixels) if pixel[3] and ice.pixels[k] != pixel}
    assert len(changed - blade) < 0.15 * len(blade)


@pytest.mark.parametrize("tones, middle", [(["#b8c4d6"], [2]), (["#d8e2ee", "#9fb0c8"], [3, 1]), (["#f4f8fc", "#5a6478"], [4, 0])])
def test_a_part_with_little_shading_stays_in_the_middle_of_the_ramp(tones, middle):
    """A blade of one flat tone used to turn into the darkest one."""
    canvas = Canvas(12, 12)
    for k, tone in enumerate(tones):
        for x in range(1, 11):
            for y in range(1 + 5 * k, 11):
                canvas.set_pixel(x, y, parse_color(tone))
    ramp = [parse_color(tone) for tone in body_ramp("ice")]
    out = charged(canvas, body_of(canvas, set(ramp)).matter, ramp)
    assert [out.get_pixel(5, 2 + 5 * k) for k in range(len(tones))] == [ramp[step] for step in middle]


def test_the_part_can_be_named_by_its_color():
    steel = run_spec(item_spec("sword", [], 32, outline="ink")[0])
    guard = body_of(steel, set(), parse_color("#e0a030")).matter
    assert guard and not guard & body_of(steel, set()).matter


def test_fire_can_be_blue():
    sword = run_spec(item_spec("sword", [], 32, outline="ink")[0])
    out = fx.apply_fx_pipeline([sword], [{"type": "enchant", "element": "fire", "color": "#2c62d0"}])[0]
    assert parse_color(body_ramp("fire", "#2c62d0")[2]) in out.pixels and parse_color(ramps_of("fire")["glow"][2]) not in out.pixels


def test_an_unknown_element_says_which_ones_exist():
    with pytest.raises(ValueError, match="fire, ice, poison"):
        fx.apply_fx_pipeline([run_spec(item_spec("sword", [], 16)[0])], [{"type": "enchant", "element": "plasma"}])


def test_the_command_leaves_air_for_the_flames(tmp_path, capsys):
    path = tmp_path / "sword.png"
    export_png(run_spec(item_spec("sword", [], 32, outline="ink")[0]), path)
    assert cli.main(["fx", str(path), "-e", "enchant:element=fire", "-o", str(tmp_path / "fire.gif")]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["frame_count"] == FRAMES and result["width"] > 32
    with Image.open(tmp_path / "fire.gif") as image:
        left, top, right, bottom = image.convert("RGBA").getbbox()
    assert min(left, top, result["width"] - right, result["height"] - bottom) >= 0
    assert missing_air(run_spec(item_spec("sword", [], 32, outline="ink")[0])) == (result["width"] - 32) // 2


# ---------------------------------------------------------------- from a sentence


@pytest.mark.parametrize("text, name, element, color", [
    ("espada de fuego", "sword", "fire", None), ("flaming sword", "sword", "fire", None), ("espada en llamas", "sword", "fire", None),
    ("daga envenenada", "dagger", "poison", None), ("poisonous dagger", "dagger", "poison", None), ("ring of shadows", "ring", "shadow", None),
    ("espada de hielo", "sword", "ice", None), ("ice sword", "sword", "ice", None), ("martillo del trueno", "hammer", "electric", None),
    ("espada de la tormenta", "sword", "electric", None), ("varita mágica", "staff", "arcane", None), ("escudo de luz", "shield", "holy", None),
    ("espada mágica de fuego", "sword", "fire", None), ("corazón de hielo", "heart", "ice", None), ("volcanic shield", "shield", "fire", None),
    ("espada de tornado", "sword", "wind", None), ("libro mágico", "grimoire", "arcane", None),
    # another color, or a color that adds nothing
    ("espada de fuego azul", "sword", "fire", "#3b82f6"), ("blue fire sword", "sword", "fire", "#3b82f6"), ("espada roja de fuego", "sword", "fire", None),
    # what a vessel holds
    ("poción de maná", "potion", None, "#2c62d0"), ("health potion", "potion", None, "#c8262c"), ("poción de vida", "potion", None, "#c8262c"),
    ("poción de veneno", "potion", "poison", None), ("orbe de energía", "orb", None, "#2c62d0"),
])
def test_a_request_names_an_element_or_what_a_vessel_holds(text, name, element, color):
    found = charge_in(words_of(text), recipes()[name])
    assert (found.element, bool(found.color)) == (element, bool(color)) if found else element is None and color is None


@pytest.mark.parametrize("name", [name for name, one in recipes().items() if "charge" in one and "element" not in one])
def test_every_item_that_takes_an_element_takes_it_from_a_request(name):
    """The parts of an item have names too, and "fire" is one of those of a lantern: a potion of fire was red once."""
    for alias in recipes()[name]["aliases"]:
        said = alias.replace("_", " ")
        if elements_in(said.split(), recipes()[name]):
            continue  # a magic book has its own
        for request, element in ((f"fire {said}", "fire"), (f"{said} de hielo", "ice"), (f"{said} of water", "water"), (f"poisonous {said}", "poison")):
            for size in (16, 32):
                spec, missing = requested_spec(name, request, said.split(), size)
                assert [one["element"] for one in spec.get("fx", ())] == [element] and not missing, request


@pytest.mark.parametrize("text, name", [
    ("espada de acero", "sword"), ("escudo verde", "shield"), ("escudo de piedra", "shield"), ("golden sword", "sword"), ("espada de cristal", "sword"),
    ("espada azul marino", "sword"), ("electric blue sword", "sword"), ("blood red shield", "shield"), ("dark steel sword", "sword"),
    ("light shield", "shield"), ("espada fría", "sword"), ("frasco vacío", "potion"), ("corazón rosa", "heart"), ("arma de fuego", "pistol"),
    ("espada", "sword"),
])
def test_materials_and_shades_are_not_elements(text, name):
    assert charge_in(words_of(text), recipes()[name]) is None


def test_a_name_of_two_words_is_no_material(tmp_path):
    result = new_sprite("piedra preciosa roja", tmp_path / "gem", 16)
    assert result["route"] == "item" and "warnings" not in result
    assert json.loads((tmp_path / "gem" / "spec.json").read_text(encoding="utf-8"))["ops"][0]["colors"] == item_spec("gem", ["roja"], 16)[0]["ops"][0]["colors"]


def test_new_draws_a_still_that_burns_and_explains_its_loop(tmp_path):
    result = new_sprite("espada de fuego", tmp_path / "a", 32)
    assert result["element"] == "fire" and "warnings" not in result
    assert result["check"]["frame_count"] == 1 and result["check"]["critique"] == [] and result["check"]["warnings"] == []
    spec = json.loads((tmp_path / "a" / "spec.json").read_text(encoding="utf-8"))
    assert spec["fx"] == [{"type": "enchant", "element": "fire"}] and "frame_count" in result["next"]
    assert '"blade": ["#' in (tmp_path / "a" / "spec.json").read_text(encoding="utf-8"), "a ramp stays on one line"


def test_a_lava_rock_is_lava_and_burns_only_when_it_moves(tmp_path):
    still, loop = new_sprite("roca de lava", tmp_path / "still", 32), new_sprite("lava azul animada", tmp_path / "loop", 32)
    assert "element" not in still and still["check"]["frame_count"] == 1 and "'roca_de_lava'" in still["reason"]
    assert loop["element"] == "fire" and loop["check"]["frame_count"] == FRAMES and "warnings" not in loop
    assert json.loads((tmp_path / "loop" / "spec.json").read_text(encoding="utf-8"))["fx"][0]["color"] == COLOR_WORDS["azul"]


def test_an_ice_rock_has_no_green_moss(tmp_path):
    new_sprite("roca de hielo", tmp_path / "rock", 32)
    colors = json.loads((tmp_path / "rock" / "spec.json").read_text(encoding="utf-8"))["ops"][0]["colors"]
    assert colors["stone"] == colors["moss"] == body_ramp("ice")


def test_animated_asks_for_the_loop(tmp_path):
    assert new_sprite("espada de fuego animada", tmp_path / "fire", 16)["check"]["frame_count"] == FRAMES
    plain = new_sprite("animated sword", tmp_path / "plain", 16)
    assert plain["check"]["frame_count"] > 1 and "warnings" not in plain


def test_a_potion_takes_the_color_of_what_it_holds(tmp_path):
    liquids = set()
    for index, text in enumerate(("poción de maná", "poción de vida", "poción de velocidad", "poción de suerte")):
        assert "warnings" not in new_sprite(text, tmp_path / str(index), 16)
        liquids.add(json.loads((tmp_path / str(index) / "spec.json").read_text(encoding="utf-8"))["ops"][0]["colors"]["liquid"])
    assert len(liquids) == 4


def test_a_margin_leaves_air_around_a_design():
    spec = item_spec("sword", [], 32, outline="ink")[0]
    def box(margin):
        spec["ops"][0]["margin"] = margin
        pixels = run_spec(spec).pixels
        return min(min(k % 32, k // 32) for k, pixel in enumerate(pixels) if pixel[3])
    assert (box(2), box(5)) == (1, 4)
