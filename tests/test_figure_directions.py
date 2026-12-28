"""Figures on a map seen from above: the words that ask for a direction, the drawing of each one, its sheet, its film and its place in a pack."""

from copy import deepcopy
import json
import zipfile

from PIL import Image
import pytest

from pixelai.acting import FACING, library
from pixelai.acting_cli import act_set, acting_spec
from pixelai.cel_actor import shown
from pixelai.character_request import figure_spec, figures
from pixelai.cli import main
from pixelai.critique import critique
from pixelai.figure_known import known
from pixelai.figure_turn import seen_from, turning
from pixelai.film import TALLEST, WIDEST, clips_of, directions, picture
from pixelai.motion_review import clip_records, review_motion
from pixelai.release_assets import approve, find_all
from pixelai.release_cli import build
from pixelai.rig_acts import MAP, split_view
from pixelai.runner import run_frames, run_frames_with_spec
from pixelai.sprite_cli import new_sprite
from pixelai.subject import words_of
from pixelai.view_request import views_in

FIGURES = sorted(figures())


def plain(name, size=16):
    spec = figure_spec(name, [], size)[0]
    spec["ops"][0].pop("idle", None)
    return spec


def played(spec):
    frames, _, effective = run_frames_with_spec(spec)
    return {clip["name"]: clip for clip in clips_of([picture(frame) for frame in frames], clip_records(effective, len(frames)))}


def still(spec, view):
    spec = deepcopy(spec)
    seen_from(spec["ops"][0], view)
    return run_frames(spec)[0][0]


@pytest.mark.parametrize("request_text, views, rest", [
    ("caballero en cuatro direcciones", MAP, "caballero"),
    ("jinete en tres direcciones", ("down", "right", "up"), "jinete"),
    ("top-down knight", MAP, "knight"),
    ("mago de espaldas", ("up",), "mago"),
    ("knight seen from behind", ("up",), "knight"),
    ("bruja de frente", ("down",), "bruja"),
    ("caballero de perfil", ("right",), "caballero"),
    ("knight facing left", ("left",), "knight"),
    ("caballero caminando hacia la izquierda", ("left",), "caballero caminando"),
    ("knight walking up", ("up",), "knight walking"),
    ("caballero caminando arriba, abajo, izquierda y derecha", MAP, "caballero caminando"),
    # these say nothing about where it looks
    ("knight with sword in left hand", (), "knight with sword in left hand"),
    ("caballero con la espada hacia arriba", (), "caballero con la espada hacia arriba"),
    ("knight jumping up", (), "knight jumping up"),
    ("knight with a cape on its back", (), "knight with a cape on its back"),
    # not drawn: it gives the four it has and the words stay to be reported
    ("caballero en 8 direcciones", MAP, "caballero 8 direcciones"),
])
def test_a_direction_is_a_phrase_and_not_a_word(request_text, views, rest):
    assert views_in(words_of(request_text)) == (list(views), rest.split())


@pytest.mark.parametrize("size", (16, 32))
@pytest.mark.parametrize("name", FIGURES)
def test_every_figure_has_nothing_to_repair_in_any_direction(name, size, tmp_path):
    spec = acting_spec(plain(name, size), ["idle", "walk", "attack"], views=["all"])
    frames, _, effective = run_frames_with_spec(spec)
    records, issues, _ = review_motion(spec, frames, effective, tmp_path / "film.png")
    assert not issues and not any(frame.warnings for frame in frames)
    assert [clip["name"] for clip in records] == [f"{act}_{view}" for act in ("idle", "walk", "attack") for view in MAP]
    beats = {act: {(tuple(clip["times"]), clip.get("hit_frame")) for clip in records if split_view(clip["name"])[0] == act} for act in ("idle", "walk")}
    assert all(len(rhythms) == 1 for rhythms in beats.values()), "a character that turns while it walks keeps its step"


@pytest.mark.parametrize("name", FIGURES)
def test_the_left_is_the_right_turned_over_but_the_light_stays(name):
    for size in (16, 32):
        spec = plain(name, size)
        right, left = still(spec, "right"), still(spec, "left")
        shapes = [picture(one).getchannel("A") for one in (right, left)]
        shapes = [shape.crop(shape.getbbox()) for shape in shapes]
        assert shapes[0].transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes() == shapes[1].tobytes(), "whole in its cell whichever way it looks"
        assert "light_offset" not in [issue["measure"] for issue in critique(left)["issues"]]


@pytest.mark.parametrize("name", FIGURES)
def test_a_back_has_no_face_and_the_weapon_stays_in_its_hand(name):
    small, large = (plain(name, size)["ops"][0] for size in (16, 32))
    assert not turning(small, ["up"]) and not turning(large, ["up"]), "ours are drawn, not guessed"
    back = small["back"]
    assert not {"E", "M", "F"} & set("".join(back["joints"])) and [len(row) for row in back["rows"]] == [len(row) for row in back["joints"]]
    middle = (len(small["rows"][0]) - 1) / 2
    for one, side in ((small, 1), (back, -1)):
        held = [x for row in one["joints"] for x, letter in enumerate(row) if letter == "W"]
        assert not held or side * (sum(held) / len(held) - middle) > 0, "on the right of the picture from the front and on the left from behind"
    assert not {"E", "M", "F"} & {part.get("bone") for part in shown(large["parts"], behind=True)}


@pytest.mark.parametrize("size", (16, 32))
@pytest.mark.parametrize("name", FIGURES)
def test_the_back_of_a_new_figure_is_guessed_from_its_front(name, size):
    """A figure that another agent draws has no recipe: what goes around it stays, its face and its buckle do not."""
    spec = plain(name, size)
    op = spec["ops"][0]
    for shape in op.get("parts", ()):
        shape["shade"] = shape.get("shade", 0.2) + 0.001  # not the parts of a recipe any more
    op["rows"] = [*op["rows"], op["rows"][-1]] if "rows" in op else None
    if op["op"] == "pixel_figure":
        op["joints"] = [*op["joints"], op["joints"][-1]]
    else:
        del op["rows"]
    assert known(op, "back") is None
    guessed = turning(op, ["up"])
    assert guessed or name in ("ghost", "mushroom", "skeleton") and size == 32, "what they are made of goes around them: they only lose the face"
    image = picture(still(spec, "up"))
    front = picture(still(spec, "down"))
    assert image.getbbox()[3] == front.getbbox()[3] and abs((image.getbbox()[3] - image.getbbox()[1]) - (front.getbbox()[3] - front.getbbox()[1])) <= 1, "as tall from behind"
    drawn = deepcopy(op)
    assert not turning(op, ["up"]) and op == drawn, "the guess is written, so a second run keeps what somebody corrected"


def test_a_blow_from_the_side_ends_at_the_ground_and_one_toward_the_viewer_passes_over_it():
    for size in (16, 32):
        spec = acting_spec(plain("golem", size), ["idle", "attack"], views=["all"])
        ground, clips = spec["feet"][1], played(spec)
        assert ground < spec["height"]
        for name, clip in clips.items():
            lowest = max(image.getbbox()[3] for image in clip["images"])
            assert lowest > ground if name == "attack_down" else lowest <= ground, name


def test_act_writes_the_directions_in_one_sheet_and_says_where_the_feet_are(tmp_path):
    result = act_set("knight", tmp_path / "knight", ["idle", "walk", "attack", "defeat"], views=["all"])
    assert result["warnings"] == [] and result["critique"] == []
    assert [clip["name"] for clip in result["acts"]][:4] == ["idle_down", "idle_left", "idle_right", "idle_up"]
    assert [clip["name"] for clip in result["acts"] if clip["name"].startswith("defeat")] == ["defeat_down"], "somebody who falls does it once"
    x, y = result["feet"]
    metadata = json.loads((tmp_path / "knight/sheet.json").read_text(encoding="utf-8"))
    assert metadata["feet"] == [x, y] == [result["cell"][0] // 2, result["cell"][1] - json.loads((tmp_path / "knight/spec.json").read_text(encoding="utf-8"))["ops"][0]["below"]]
    for clip in result["acts"]:
        if clip["name"].startswith("idle"):
            with Image.open(result["sheet"]) as sheet:
                row = [one["name"] for one in result["acts"]].index(clip["name"])
                cell = sheet.convert("RGBA").crop((0, row * result["cell"][1], result["cell"][0], (row + 1) * result["cell"][1]))
            assert cell.getbbox()[3] == y, clip["name"]


def test_a_large_set_is_judged_on_a_board_and_one_film_per_direction(tmp_path, capsys):
    result = act_set("knight", tmp_path / "knight", views=["all"])
    assert set(result["films"]) == set(MAP) and "films.down" in result["next"]
    for path in (result["film"], *result["films"].values()):
        with Image.open(path) as image:
            assert image.width <= WIDEST and image.height <= TALLEST
    assert main(["check", result["spec"], "-o", str(tmp_path / "look"), "--json"]) == 0
    assert set(json.loads(capsys.readouterr().out)["films"]) == set(MAP)
    assert main(["judge", str(tmp_path / "knight"), "--json"]) == 0
    assert "film-up.png" in json.loads(capsys.readouterr().out)["next"]
    with Image.open(tmp_path / "knight/judge/sheet.png") as sheet:
        assert sheet.height <= TALLEST


def test_requests_draw_the_direction_they_name(tmp_path):
    turning = new_sprite("caballero en cuatro direcciones", tmp_path / "a")
    spec = json.loads((tmp_path / "a/spec.json").read_text(encoding="utf-8"))
    assert spec["ops"][0]["views"] == list(MAP) and spec["ops"][0]["act"] == ["idle", "walk"] and turning["ok"]
    new_sprite("mago de espaldas", tmp_path / "b")
    alone = json.loads((tmp_path / "b/spec.json").read_text(encoding="utf-8"))["ops"][0]
    assert alone["pose"] == {"view": "up"} and "back" in alone and "act" not in alone
    assert turning["next"].endswith("--acts all")
    everything = act_set(tmp_path / "a/spec.json", acts=["all"])
    assert {split_view(clip["name"])[0] for clip in everything["acts"]} == set(library()) and everything["critique"] == []
    new_sprite("caballero atacando hacia abajo", tmp_path / "c")
    blow = json.loads((tmp_path / "c/spec.json").read_text(encoding="utf-8"))["ops"][0]
    assert blow["act"] == "attack" and blow["views"] == ["down"]


def test_a_pack_tells_the_game_where_a_character_stands(tmp_path):
    act_set("knight", tmp_path / "cast/knight", ["idle", "attack"], views=["down", "right", "up"])
    for unit in find_all([str(tmp_path / "cast")]):
        approve(unit, "sí")
    build([str(tmp_path / "cast")], tmp_path / "out", "Cast", license_choice="commercial")
    with zipfile.ZipFile(tmp_path / "out/cast-v1.0.zip") as archive:
        sheet, readme = (archive.read(f"cast/{name}").decode() for name in ("animations/knight/knight.json", "README.txt"))
    sheet = json.loads(sheet)
    wide, tall = sheet["frames"][0]["sourceSize"]["w"], sheet["frames"][0]["sourceSize"]["h"]
    feet = sheet["meta"]["feet"]
    assert feet["x"] == wide // 2 and 0 < feet["y"] < tall
    assert all(frame["pivot"] == {"x": 0.5, "y": round(feet["y"] / tall, 4)} for frame in sheet["frames"])
    assert "meta.feet" in readme and "flip _right for the other side" in readme


def test_the_directions_of_a_set_come_in_the_order_of_a_map():
    assert directions(["walk_up", "walk_down", "idle_right"]) == ["down", "right", "up"] and set(FACING) == {"down", "up"}
