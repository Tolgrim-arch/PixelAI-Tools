"""Figures, farm animals and people act: poses, times, cells, files and the requests that lead there."""

import json

from PIL import Image
import pytest

from pixelai import rig_acts
from pixelai.acting import BODIES, beats, expand, library, read_key, timeline
from pixelai.acting_cli import acting_spec, acts_of
from pixelai.character_request import FARM, figure_spec, figures
from pixelai.cli import main
from pixelai.film import clips_of, picture
from pixelai.motion_critique import critique_motion
from pixelai.motion_review import clip_records
from pixelai.pixel_figure import actor_of
from pixelai.runner import run_frames_with_spec
from pixelai.sprite_cli import new_sprite

FIGURES = sorted(figures())


def run(capsys, *argv):
    code = main(list(argv))
    out = capsys.readouterr()
    return code, json.loads(out.out or out.err)


def played(spec):
    """(clips by name, warnings of every frame) of a spec that acts."""
    frames, _, effective = run_frames_with_spec(spec)
    records = clip_records(effective, len(frames))
    return {clip["name"]: clip for clip in clips_of([picture(frame) for frame in frames], records)}, [one for frame in frames for one in frame.warnings]


def low(image):
    return image.getbbox()[3]


@pytest.mark.parametrize("size", (16, 32))
@pytest.mark.parametrize("name", FIGURES)
def test_every_figure_acts_whole_and_well(name, size):
    spec = acting_spec(figure_spec(name, [], size)[0])
    clips, warnings = played(spec)
    assert not warnings, "nothing may fall outside the cell the tool chose"
    assert list(clips) == acts_of(spec["ops"][0])
    assert not critique_motion(list(clips.values()), spec)
    assert spec["width"] % 16 == spec["height"] % 16 == 0
    floats = spec["ops"][0]["acting"].get("body") in ("flyer", "floater")
    assert {low(image) for image in clips["idle"]["images"]} == {spec["height"]} or floats


def test_a_figure_keeps_its_place_in_every_act():
    spec = acting_spec(figure_spec("knight", [], 16)[0])
    clips, _ = played(spec)
    rest = clips["idle"]["images"][0]
    assert all(clips[name]["images"][-1].tobytes() == rest.tobytes() for name in ("jump", "hurt")) or low(clips["jump"]["images"][-1]) == low(rest)
    left, _, right, _ = rest.getbbox()
    assert abs((left + right) / 2 - spec["width"] / 2) <= 2, "the body, not the weapon, is in the middle"


@pytest.mark.parametrize("size", (16, 32))
@pytest.mark.parametrize("name", FIGURES)
def test_the_defeated_end_on_the_ground_and_lie_down(name, size):
    spec = acting_spec(figure_spec(name, [], size)[0], ["defeat"])
    last = played(spec)[0]["defeat"]["images"][-1]
    acting = spec["ops"][0]["acting"]
    if name != "ghost":  # it fades away in the air
        assert low(last) == spec["height"]
    if acting["body"] == "biped":
        left, top, right, bottom = last.getbbox()
        assert bottom - top <= .85 * (right - left), "a body on the ground is not as tall as one that stands"


@pytest.mark.parametrize("name", FIGURES)
def test_a_small_pose_closes_on_the_ground_and_keeps_its_eyes(name):
    op = figure_spec(name, [], 16)[0]["ops"][0]
    actor = actor_of(op)
    dots = [q for q in actor.part("E") if actor.part("E")[q][0] not in actor.glowing] if name not in ("knight", "watcher") else []
    for act in acts_of(op):
        for index, pose in enumerate(beats(act, op["acting"])):
            cells, owner, _ = actor.pose(pose)
            assert max(y for _, y in cells) <= actor.floor, (act, index)
            if dots and not pose.get("lie"):
                eyes = [q for q, part in owner.items() if part == "E"]
                assert all((x + side, y) in cells for x, y in eyes for side in (-1, 1)), (act, index, "an eye melts into the outline")


def test_a_body_that_sinks_shows_its_hem_and_its_feet():
    for name, parts in (("mage", "K"), ("witch", "K"), ("puffin", "lr"), ("knight", "lr")):
        actor = actor_of(figure_spec(name, [], 16)[0]["ops"][0])
        _, owner, _ = actor.pose({"hips": [0, 2]})
        assert set(parts) <= {part for (_, y), part in owner.items() if y == actor.floor}, name


def test_a_flat_body_does_not_pull_its_face_apart():
    for name in ("slime", "mushroom"):
        actor = actor_of(figure_spec(name, [], 16)[0]["ops"][0])
        faces = []
        for squash in (0, 2, 5):
            cells, owner, _ = actor.pose({"squash": squash})
            eyes = sorted(x for (x, _), part in owner.items() if part == "E")
            faces.append(eyes[-1] - eyes[0])
            assert abs(eyes[0] + eyes[-1] - min(x for x, _ in cells) - max(x for x, _ in cells)) <= 1, "the face stays in the middle"
        assert len(set(faces)) == 1, name


def test_acts_bring_times_clips_and_the_frame_of_the_blow():
    spec = expand(acting_spec(figure_spec("knight", [], 16)[0]))
    assert len(spec["frames"]) == len(spec["durations_ms"]) == sum(len(clip["frames"]) for clip in spec["clips"].values())
    assert [name for name, clip in spec["clips"].items() if clip["loop"]] == ["idle", "walk", "run"]
    attack = spec["clips"]["attack"]
    held = [spec["durations_ms"][index] for index in attack["frames"]]
    assert held[attack["hit_frame"]] == max(held) and sum(held[:attack["hit_frame"]]) <= 300
    assert [name for name, clip in spec["clips"].items() if "hit_frame" in clip] == ["attack"]


def test_the_shared_rhythm_is_uneven_and_every_act_says_why():
    for name, act in library().items():
        assert act["why"] and act["aliases"][0] == name
        for key, score in act["scores"].items():
            body, _, view = read_key(key)
            assert body in BODIES and view in ("", "map", "down", "up")
            if not act["loop"]:
                assert max(beat["ms"] for beat in score) > 1.5 * min(beat["ms"] for beat in score), (name, key)


def test_a_character_changes_the_shared_pose_by_its_stance_and_its_own_frames():
    plain = beats("attack", {"attack": "slash"})
    own = beats("attack", {"attack": "slash", "stance": {"hand": [1, 0]}, "poses": {"attack": {"0": {"ms": 200, "eyes": True}}}})
    assert own[0]["ms"] == 200 and own[0]["eyes"] is True and own[1]["ms"] == plain[1]["ms"]
    moved = next(index for index, pose in enumerate(plain) if pose.get("hand", ["over"])[0] != "over")
    assert own[moved]["hand"][0] == plain[moved]["hand"][0] + 1


@pytest.mark.parametrize("acting, message", [
    ({"poses": {"walk": {"0": {"elbow": 3}}}}, "elbow"), ({"body": "snake"}, "snake"), ({"attack": "dance"}, "dance")])
def test_a_typo_in_the_acting_is_named(acting, message):
    with pytest.raises(ValueError, match=message):
        beats("attack" if "attack" in acting else "walk", acting)


def test_a_hanging_ghost_does_not_run_and_the_error_says_what_it_can_do():
    ghost = figure_spec("ghost", [], 16)[0]
    assert "run" not in acts_of(ghost["ops"][0])
    with pytest.raises(ValueError, match="It can: .*idle"):
        acting_spec(ghost, ["run"])


def test_a_weapon_that_points_nowhere_stays_as_drawn():
    spec = figure_spec("knight", [], 16)[0]
    still = played({**spec, "ops": [{**spec["ops"][0], "pose": {}}]})
    aimed = played({**spec, "ops": [{**spec["ops"][0], "pose": {"aim": 0}}]})
    assert [c["images"][0].tobytes() for c in still[0].values()] == [c["images"][0].tobytes() for c in aimed[0].values()]


# --- the command -------------------------------------------------------------

def test_act_writes_a_set_a_game_can_load(tmp_path, capsys):
    code, result = run(capsys, "act", "red mage attacking and walking", "-o", str(tmp_path / "mage"))
    assert code == 0 and [clip["name"] for clip in result["acts"]] == ["attack", "walk"] and not result["critique"]
    sheet, data = Image.open(result["sheet"]), json.loads(open(result["metadata"], encoding="utf-8").read())
    assert sheet.size == (result["cell"][0] * data["columns"], result["cell"][1] * 2), "one row for each act"
    attack = data["clips"]["attack"]
    assert attack["hit_frame"] == next(clip["hit_frame"] for clip in result["acts"] if clip["name"] == "attack")
    assert [data["frames"][index]["y"] for index in attack["frames"]] == [0] * len(attack["frames"])
    godot = open(result["godot"], encoding="utf-8").read()
    assert '&"attack"' in godot and '&"walk"' in godot
    with Image.open(result["acts"][0]["gif"]) as gif:
        assert gif.n_frames == len(attack["frames"])
    assert Image.open(result["film"]).size[1] > 200


def test_act_adds_to_a_drawing_and_never_replaces_it(tmp_path, capsys):
    new_sprite("knight", tmp_path / "hero")
    drawing = (tmp_path / "hero/spec.json").read_text(encoding="utf-8")
    code, result = run(capsys, "act", str(tmp_path / "hero/spec.json"), "--acts", "idle")
    assert code == 0 and result["spec"].endswith("acts/spec.json") or result["spec"].endswith("acts\\spec.json")
    assert (tmp_path / "hero/spec.json").read_text(encoding="utf-8") == drawing
    for source in (str(tmp_path / "hero/spec.json"), "knight"):
        code, result = run(capsys, "act", source, "-o", str(tmp_path / "hero"), "--json")
        assert code == 1 and ("pixelai act" in result["message"] or "Leave -o out" in result["message"]), "it never overwrites, and says what to do"
    again = json.loads((tmp_path / "hero/acts/spec.json").read_text(encoding="utf-8"))
    again["ops"][0]["act"] = ["idle", "walk"]
    (tmp_path / "hero/acts/spec.json").write_text(json.dumps(again), encoding="utf-8")
    code, result = run(capsys, "act", str(tmp_path / "hero/acts/spec.json"))
    assert code == 0 and [clip["name"] for clip in result["acts"]] == ["idle", "walk"], "a set is updated in place"


def test_a_cast_can_share_one_cell_and_a_small_one_warns(tmp_path, capsys):
    code, result = run(capsys, "act", "knight", "-o", str(tmp_path / "a"), "--acts", "attack", "--cell", "64x48")
    assert code == 0 and result["cell"] == [64, 48] and not result["warnings"]
    code, result = run(capsys, "act", "knight", "-o", str(tmp_path / "b"), "--acts", "attack", "--cell", "16x16")
    assert code == 0 and [one for one in result["warnings"] if "smallest cell that holds these acts is 48x32" in one] == result["warnings"]


@pytest.mark.parametrize("size", (16, 32))
def test_a_figure_without_joints_is_guessed_and_shown(tmp_path, capsys, size):
    spec = figure_spec("skeleton", [], size)[0]
    op = spec["ops"][0]
    op.pop("joints", None)
    op.pop("acting", None)
    for part in op.get("parts", []):
        part.pop("bone", None)
    (tmp_path / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    code, result = run(capsys, "act", str(tmp_path / "spec.json"))
    assert code == 0 and Image.open(result["joints"]) and any("guessed" in one for one in result["warnings"])
    assert len(result["acts"]) == len(library()), "a body with legs can do everything"
    code, result = run(capsys, "act", str(tmp_path / "spec.json"), "--body", "floater")
    assert code == 0 and "run" not in [clip["name"] for clip in result["acts"]]


def test_the_list_teaches_acts_bodies_and_pose_fields(capsys):
    code, result = run(capsys, "act", "--list")
    assert code == 0 and {act["name"] for act in result["acts"]} == set(library())
    assert {"hand", "aim", "ms"} <= set(result["pose_fields"]) and set(result["bodies"]) == set(BODIES)


# --- farm animals and people in four directions -------------------------------

@pytest.mark.parametrize("species", sorted(set(FARM.values())))
def test_farm_animals_breathe_step_and_stay_on_the_ground(species):
    spec = acting_spec({"width": 32, "height": 32, "palette": "cozy24", "style": "ext_outline",
                        "ops": [{"op": "animal_rig", "species": species, "ground_prop": "none"}]}, list(rig_acts.ANIMALS))
    clips, warnings = played(spec)
    assert not warnings and [spec["width"], spec["height"]] == [32, 32]
    assert not critique_motion(list(clips.values()), spec)
    for view in rig_acts.MAP:
        assert {low(image) for image in clips[f"idle_{view}"]["images"]} == {32}, "the feet do not move while it breathes"
        steps = clips[f"walk_{view}"]["images"]
        assert steps[1].tobytes() != steps[3].tobytes(), "left and right step are two pictures"


@pytest.mark.parametrize("camera, views", [("topdown", rig_acts.MAP), ("iso", tuple(rig_acts.ISO.values())), ("platformer", rig_acts.SIDES)])
@pytest.mark.parametrize("size", (16, 32))
def test_people_act_in_the_directions_of_each_camera(camera, views, size):
    spec = acting_spec({"width": size, "height": size, "palette": "cozy24", "style": "ext_outline",
                        "ops": [{"op": "char_rig", "size": size, "perspective": camera, "dir": "down", "pose": "walk"}]})
    clips, warnings = played(spec)
    assert not warnings and list(clips) == [f"{act}_{view}" for act in rig_acts.PEOPLE for view in views]
    assert all(clips[f"attack_{view}"]["hit"] == 2 for view in views)
    assert not [one for one in critique_motion(list(clips.values()), spec) if one["measure"] != "timid_blow"]
    assert all({low(image) for image in clips[f"idle_{view}"]["images"]} == {spec["height"]} for view in views)


def test_people_fit_their_own_cell_when_they_only_walk():
    for size in (16, 32):
        for camera, view in (("topdown", "down"), ("topdown", "right"), ("iso", "se"), ("platformer", "right")):
            for pose in ("idle", "walk", "run"):
                spec = {"width": size, "height": size, "palette": "cozy24", "style": "ext_outline", "frame_count": 4,
                        "ops": [{"op": "char_rig", "size": size, "perspective": camera, "dir": view, "pose": pose, "shadow": False}]}
                assert not played(spec)[1], (size, camera, view, pose)


@pytest.mark.parametrize("size", (16, 32))
@pytest.mark.parametrize("camera, view", [("topdown", view) for view in rig_acts.MAP] + [("iso", view) for view in ("se", "sw", "ne", "nw")] + [("platformer", "right")])
def test_people_plant_their_feet_and_show_the_tool_from_every_side(size, camera, view):
    def shots(pose, tool="#ff00ff"):
        spec = {"width": size, "height": size, "palette": "cozy24", "style": "ext_outline", "frame_count": 4,
                "ops": [{"op": "char_rig", "size": size, "perspective": camera, "dir": view, "pose": pose, "tool": tool, "shadow": False}]}
        clips, warnings = played(spec)
        assert not warnings
        return next(iter(clips.values()))["images"]

    boots = [image.crop((0, size - size // 16, size, size)).tobytes() for image in shots("idle")]
    assert len(set(boots)) == 1, "who breathes does not slide"
    for one, other in zip(shots("work"), shots("work", "#00ff00")):
        tool = [(x, y) for x in range(size) for y in range(size) if one.getpixel((x, y)) != other.getpixel((x, y))]
        assert len(tool) >= size // 8, "the tool is in sight"
        assert all(0 < x < size - 1 and 0 < y < size - 1 for x, y in tool), "with room for its outline"


def test_rigs_take_views_and_rhythm_but_no_invented_pose():
    cow = {"op": "animal_rig", "species": "cow", "act": "walk", "views": ["right"], "acting": {"poses": {"walk": {"0": {"ms": 250}}}}}
    shots = timeline(cow)
    assert [name for name, _, _ in shots] == ["walk_right"] * 4 and shots[0][2]["ms"] == 250 != shots[1][2]["ms"]
    assert timeline({**cow, "acting": {}})[0][2]["ms"] > timeline({**cow, "acting": {}, "species": "chicken"})[0][2]["ms"], "a hen is quicker than a cow"
    for wrong, message in (({"views": ["north"]}, "down, left"), ({"act": "fly"}, "eat"), ({"acting": {"poses": {"walk": {"0": {"head": [0, 1]}}}}}, "fixed drawings")):
        with pytest.raises(ValueError, match=message):
            timeline({**cow, **wrong})


def test_a_pack_has_every_act_with_its_times(tmp_path, capsys):
    assert run(capsys, "pack", "rabbit", "-o", str(tmp_path), "--variant", "gray", "--sheets", "--scale", "1", "--json")[0] == 0
    names = {path.stem for path in tmp_path.glob("rabbit_*.gif")}
    assert {"rabbit_idle_down", "rabbit_walk_up", "rabbit_run_left", "rabbit_peck_right", "rabbit_sleep_left", "rabbit_happy"} <= names
    idle = json.loads((tmp_path / "sheets/rabbit_idle_down.json").read_text(encoding="utf-8"))
    assert len({frame["duration_ms"] for frame in idle["frames"]}) > 1 and idle["clips"]["idle_down"]["loop"]


# --- words --------------------------------------------------------------------

@pytest.mark.parametrize("request_text, expected", [
    ("caballero atacando", ("pixel_figure", "knight", "attack")), ("caballero golpe de espada", ("pixel_figure", "knight", "attack")),
    ("mage casting fire", ("pixel_figure", "mage", "attack")), ("slime saltando", ("pixel_figure", "slime", "walk")), ("murciélago corriendo", ("pixel_figure", "bat", "walk")),
    ("golem de hielo", ("pixel_figure", "golem", None)), ("knight", ("pixel_figure", "knight", None)),
    ("gallina picoteando", ("animal_rig", "chicken", "eat")), ("vaca marrón pastando hacia la derecha", ("animal_rig", "cow", "eat")),
    ("conejo saltando", ("animal_rig", "rabbit", "walk")), ("sick cow", ("animal_rig", "cow", "sick")), ("gallina blanca", ("animal_rig", "chicken", None)),
])
def test_a_request_says_who_and_what_it_does(tmp_path, request_text, expected):
    result = new_sprite(request_text, tmp_path / "x")
    spec = json.loads((tmp_path / "x/spec.json").read_text(encoding="utf-8"))
    op = spec["ops"][0]
    assert (op["op"], spec["subject"], op.get("act")) == expected
    assert result["check"]["frame_count"] > 1 if expected[2] else result["check"]["frame_count"] == 1
    assert not result.get("warnings")


def test_animal_requests_understand_direction_coat_and_everything(tmp_path):
    new_sprite("brown hen walking left", tmp_path / "hen")
    op = json.loads((tmp_path / "hen/spec.json").read_text(encoding="utf-8"))["ops"][0]
    assert (op["variant"], op["act"], op["views"]) == ("brown", "walk", ["left"])
    new_sprite("vaca blanca y negra de espaldas", tmp_path / "cow")
    op = json.loads((tmp_path / "cow/spec.json").read_text(encoding="utf-8"))["ops"][0]
    assert (op["variant"], op["dir"]) == ("holstein", "up")
    new_sprite("chicken animations", tmp_path / "all")
    assert json.loads((tmp_path / "all/spec.json").read_text(encoding="utf-8"))["ops"][0]["act"] == ["idle", "walk", "run", "eat", "sleep"]
    assert "atacando" in new_sprite("gallina atacando", tmp_path / "no")["warnings"][0]


@pytest.mark.parametrize("request_text", ("pirata corriendo", "goblin atacando"))
def test_someone_without_a_recipe_starts_from_a_plain_body(tmp_path, request_text):
    result = new_sprite(request_text, tmp_path / "x")
    assert result["route"] == "draw" and "pixelai act" in result["next"]
    assert json.loads((tmp_path / "x/spec.json").read_text(encoding="utf-8"))["ops"][0]["op"] == "pixel_figure"
