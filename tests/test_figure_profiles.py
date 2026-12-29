"""The side of a figure: drawn for the ones of the library, guessed for everybody else and the same character in both."""

from copy import deepcopy
import json

from PIL import Image
import pytest

from pixelai import character_cli
from pixelai.acting_cli import acting_spec
from pixelai.canvas import Canvas
from pixelai.cel_actor import SMALL, CelActor
from pixelai.cel_parts import _pixels, draw_cel_parts, part_map
from pixelai.character_request import figure_spec, figures
from pixelai.cli import main
from pixelai.figure_known import known
from pixelai.figure_turn import GUESSED, seen_from, turning
from pixelai.film import picture
from pixelai.motion_critique import TURN
from pixelai.motion_review import review_motion
from pixelai.runner import run_frames, run_frames_with_spec

FIGURES = sorted(figures())
INK = "#1c1424"


def plain(name, size=16):
    spec = figure_spec(name, [], size)[0]
    spec["ops"][0].pop("idle", None)
    return spec


def still(spec, view):
    spec = deepcopy(spec)
    seen_from(spec["ops"][0], view)
    return picture(run_frames(spec)[0][0])


def together(cells):
    """How many groups of pixels that touch each other."""
    left, groups = set(cells), 0
    while left:
        queue, groups = [left.pop()], groups + 1
        while queue:
            x, y = queue.pop()
            near = {(x + a, y + b) for a in (-1, 0, 1) for b in (-1, 0, 1)} & left
            left -= near
            queue += near
    return groups


def eyes(op):
    """Pixels of the eyes that the profile shows."""
    if op["op"] == "pixel_figure":
        return {(x, y) for y, row in enumerate(op["profile"]["joints"]) for x, joint in enumerate(row) if joint == "E"}
    owner = part_map(op["profile"])
    return {q for q, i in owner.items() if op["profile"][i]["bone"] == "E"}


def as_a_stranger(spec):
    """The same figure drawn by somebody else: no recipe is close to it."""
    op = spec["ops"][0]
    for shape in op.get("parts", ()):
        shape["shade"] = shape.get("shade", 0.2) + 0.001
    if "rows" in op:
        op["rows"], op["joints"] = [*op["rows"], op["rows"][-1]], [*op["joints"], op["joints"][-1]]
    return op


def same_height(spec):
    front, side = (still(spec, view).getbbox() for view in ("down", "right"))
    tall, stands = (front[3] - front[1], side[3] - side[1]), spec["ops"][0]["acting"]["body"] not in ("flyer", "floater")
    return abs(tall[0] - tall[1]) <= TURN * max(tall) and front[3] == side[3] or not stands


@pytest.mark.parametrize("size", (16, 32))
@pytest.mark.parametrize("name", FIGURES)
def test_a_profile_is_as_tall_as_the_front_and_shows_one_eye(name, size):
    spec = plain(name, size)
    op = spec["ops"][0]
    assert not turning(op, ["right"]), "ours are drawn, not guessed"
    assert same_height(spec) and together(eyes(op)) == (2 if name == "ghost" else 1), "the far hole of a sheet shows on its edge"
    assert still(spec, "right").tobytes() != still(spec, "down").tobytes()


@pytest.mark.parametrize("size", (16, 32))
@pytest.mark.parametrize("name", FIGURES)
def test_a_still_from_any_side_fits_its_canvas(name, size):
    spec = plain(name, size)
    wide = {**spec, "width": 3 * size, "height": 3 * size}
    for view in ("left", "right", "up"):
        shown, whole = (sum(1 for alpha in still(one, view).getchannel("A").tobytes() if alpha) for one in (spec, wide))
        assert shown == whole, view


@pytest.mark.parametrize("name", FIGURES)
def test_the_near_arm_is_over_the_body_and_what_the_far_one_holds_is_behind(name):
    op = plain(name, 32)["ops"][0]
    turning(op, ["right"])
    bones, owner = [part["bone"] for part in op["profile"]], list(part_map(op["profile"]).values())
    trunk = max((i for i, bone in enumerate(bones) if bone in "TK"), key=owner.count)
    assert all(i < trunk for i, bone in enumerate(bones) if bone in "RW") and all(i > trunk for i, bone in enumerate(bones) if bone in "LS")


@pytest.mark.parametrize("size", (16, 32))
@pytest.mark.parametrize("name", FIGURES)
def test_the_profile_of_a_new_figure_is_guessed_from_its_front(name, size, tmp_path):
    spec = plain(name, size)
    op = as_a_stranger(spec)
    assert known(op, "profile") is None and turning(op, ["right"]) == {"profile": GUESSED}
    assert same_height(spec) and together(eyes(op)) == 1
    written = deepcopy(op)
    assert not turning(op, ["right"]) and op == written, "the guess is written, so a second run keeps what somebody corrected"
    acting = acting_spec(spec, ["walk", "attack"], views=["right"])
    frames, _, effective = run_frames_with_spec(acting)
    _, issues, _ = review_motion(acting, frames, effective, tmp_path / "film.png")
    assert not issues and not any(frame.warnings for frame in frames)


@pytest.mark.parametrize("size", (16, 32))
def test_a_recipe_gives_its_own_drawings_whatever_the_order_of_the_directions(size):
    for name in FIGURES:
        one, other = (plain(name, size)["ops"][0] for _ in range(2))
        assert not turning(one, ["up", "right"]) and not turning(other, ["right", "up"]) and one == other


def goblin():
    """Nobody in the library: big ears, a long nose, a lock of hair to one side, a buckle and a club."""
    return [{"shape": "limb", "bone": "l", "points": [[14, 24], [13.6, 26.5], [13.4, 28.5]], "width": 3, "color": "skin", "mirror": True},
            {"shape": "polygon", "bone": "T", "points": [[12, 18.5], [20, 18.5], [21.6, 23.5], [20.8, 27], [11.2, 27], [10.4, 23.5]], "color": "tunic", "id": "tunic"},
            {"shape": "stamp", "bone": "T", "at": [16, 23.6], "rows": ["yy"], "map": {"y": "metal"}},
            {"shape": "limb", "bone": "R", "points": [[19.5, 20.5], [22.8, 22.6], [25, 21.5]], "width": 2.8, "color": "skin"},
            {"shape": "limb", "bone": "W", "points": [[24.6, 24], [25.6, 16], [26.8, 8.5]], "width": 4, "color": "wood"},
            {"shape": "limb", "bone": "L", "points": [[12.5, 20.5], [9.8, 23], [10.4, 25.2]], "width": 2.8, "color": "skin"},
            {"shape": "polygon", "bone": "H", "points": [[11.5, 10], [3.5, 7], [5.5, 12.5], [11.5, 15]], "color": "skin", "mirror": True, "id": "ear"},
            {"shape": "polygon", "bone": "H", "points": [[10.5, 11.5], [6, 9.2], [7.2, 12], [10.5, 13.4]], "color": "inner", "mirror": True, "on": "ear"},
            {"shape": "ellipse", "bone": "H", "cx": 16, "cy": 12.6, "rx": 6, "ry": 5.6, "color": "skin", "id": "head"},
            {"shape": "limb", "bone": "P", "points": [[15.5, 8], [17.5, 4.5], [20.5, 3.2]], "width": 2.6, "color": "hair"},
            {"shape": "stamp", "bone": "E", "at": [12.9, 12], "rows": ["KKK", "yKy", ".yy"], "map": {"K": INK, "y": "glow"}, "mirror": True},
            {"shape": "ellipse", "bone": "F", "cx": 16, "cy": 14.2, "rx": 1.5, "ry": 2, "color": "nose"},
            {"shape": "stamp", "bone": "M", "at": [16, 17], "rows": ["KKKKKK", ".w..w."], "map": {"K": INK, "w": "tooth"}}]


def extent(parts, wanted):
    xs = [x for (x, _), i in part_map(parts).items() if wanted(parts[i])]
    return min(xs), max(xs)


def test_what_a_new_figure_shows_from_the_side():
    front = goblin()
    op = {"op": "cel_parts", "parts": deepcopy(front)}
    assert turning(op, ["right"]) == {"profile": GUESSED} and op["parts"] == front
    side = op["profile"]
    head = extent(side, lambda part: part.get("id") == "head" or part["bone"] == "H")
    ear, nose, eye = (extent(side, lambda part, test=test: test(part)) for test in (lambda part: part.get("color") == "inner", lambda part: part.get("color") == "nose", lambda part: part["bone"] == "E"))
    assert nose[1] > head[1], "the nose breaks the outline"
    assert ear[1] < eye[0] < eye[1] < head[1] and len([part for part in side if part.get("id") == "ear"]) == 1, "one ear in the middle of the head, one eye with skin before the edge"
    assert extent(side, lambda part: part.get("color") == "hair")[0] < 14, "hair that fell ahead trails behind"
    assert extent(side, lambda part: part.get("map", {}).get("y") == "metal")[0] > 18, "the buckle is on the leading edge"
    legs = [part for part in side if part["bone"] in "lr"]
    assert [part["bone"] for part in legs] == ["r", "l"] and legs[0]["dark"] == 1 and not legs[1].get("dark"), "the far leg is behind and darker"
    assert not any("mirror" in part for part in side) and side[-1]["bone"] == "L"


def test_an_inner_ear_is_not_seen_from_behind():
    op = {"op": "cel_parts", "parts": goblin()}
    assert turning(op, ["up"]) == {"back": GUESSED}
    assert [part.get("side") for part in op["parts"] if part.get("color") == "inner"] == ["front"]


def test_hair_a_beard_and_a_cape_from_the_side_when_the_figure_is_typed():
    """A ponytail that falls ahead trails behind, and the beard goes with the chin."""
    rows = ["..rrrrrr...", ".rrrrrrrrr.", ".rrssssrrrr", ".rsKssKsrrr", ".rsKssKs.rr", "..bbssbb..r", "..bbbbbb...", "..tbbbbt...", "..tttttt...", "..ttt.tt..."]
    joints = ["..HHHHHH...", ".HHHHHHHPP.", ".HHHHHHHPPP", ".HHEHHEHPPP", ".HHEHHEH.PP", "..HHHHHH..P", "..HHHHHH...", "..THHHHT...", "..TTTTTT...", "..lll.rr..."]
    op = {"op": "pixel_figure", "rows": rows, "joints": joints, "map": {"r": "hair", "s": "skin", "K": INK, "b": "beard", "t": "robe"}, "colors": {"hair": "#a8542c", "skin": "#f2c29a", "beard": "#d8d8e0", "robe": "#3e6aa8"}}
    assert turning(op, ["right"]) == {"profile": GUESSED}
    side = op["profile"]
    cells = {(x, y): (letter, side["joints"][y][x]) for y, row in enumerate(side["rows"]) for x, letter in enumerate(row) if letter != "."}
    middle = (len(rows[0]) - 1) / 2
    assert max(x for (x, _), (_, joint) in cells.items() if joint == "P") < middle, "the ponytail"
    chin = [x for (x, y), (letter, _) in cells.items() if letter == "b" and y >= 6]
    assert chin and sum(chin) / len(chin) > 4.5, "the beard"
    assert len({x for (x, _), (_, joint) in cells.items() if joint == "E"}) == 1


def test_small_round_things_keep_their_shape_while_they_move():
    """An ellipse of four pixels that falls between two rows becomes one of seven: a hand that swells in every step."""
    op = plain("witch", 32)["ops"][0]
    turning(op, ["right"])
    for seen, parts in ((None, op["parts"]), ("profile", op["profile"])):
        actor, shapes = CelActor(deepcopy(parts), 16.0, None, seen), set()
        for pose in ({}, {"lean": [.3, .2]}, {"lean": [.7, .4], "hand": [1.3, .6]}, {"squash": 1.2, "hand": [.2, .9]}):
            posed, _ = actor.pose({**pose, "view": "right" if seen else "down"})
            hand = next(part for part in posed if part["bone"] == "W" and part["shape"] == "ellipse" and part["color"] == "skin")
            assert hand["rx"] < SMALL
            mask = _pixels([{**hand, "color": "#808080"}], {}, lambda _: (128, 128, 128, 255), 1, 16, 0)[0]
            left, top = min(x for x, _ in mask), min(y for _, y in mask)
            shapes.add(frozenset((x - left, y - top) for x, y in mask))
        assert len(shapes) == 1


@pytest.mark.parametrize("name", ("wolf", "skeleton", "golem", "witch"))
def test_from_the_side_a_raised_far_arm_passes_behind_the_head_and_past_the_nose(name):
    op = plain(name, 32)["ops"][0]
    turning(op, ["right"])
    actor = CelActor(deepcopy(op["profile"]), 16.0, None, "profile")
    posed, places = actor.pose({"hand": ["over", 0, 0], "view": "right"})
    bones = [part["bone"] for part in posed]
    assert max(i for i, bone in enumerate(bones) if bone in "RW") < min(i for i, bone in enumerate(bones) if bone == "H")
    assert places["hand"][0] > actor.skull[2] or places["hand"][0] >= actor.chains["R"][0][0] + 7


def test_errors_say_which_drawing_has_them():
    side = {"op": "cel_parts", "parts": goblin(), "profile": [{"shape": "limb", "bone": "T", "color": "skin"}]}
    with pytest.raises(ValueError, match="cel_parts profile part 0 .*needs 'points'"):
        draw_cel_parts(Canvas(32, 32), 0, 0, {}, side)
    spec = plain("witch")
    op = spec["ops"][0]
    turning(op, ["right"])
    op["profile"] = {**op["profile"], "rows": [op["profile"]["rows"][0].replace("h", "?"), *op["profile"]["rows"][1:]]}
    op["pose"] = {"view": "right"}
    with pytest.raises(ValueError, match="not in 'map'. Look in its 'profile'"):
        run_frames(spec)


def rearmed(size, what):
    """The knight of the library with an axe, or without its shield."""
    op = plain("knight", size)["ops"][0]
    gone = "W" if what == "axe" else "S"
    if size == 32:
        at = next(i for i, part in enumerate(op["parts"]) if part["bone"] == gone)
        op["parts"] = [part for part in op["parts"] if part["bone"] != gone]
        if what == "axe":
            op["colors"]["wood"] = "#8a5a34"
            op["parts"][at:at] = [{"shape": "limb", "bone": "W", "points": [[25.25, 26.5], [25.25, 5]], "width": 1.6, "color": "wood"},
                                  {"shape": "polygon", "bone": "W", "points": [[25.2, 6.5], [29.5, 4.5], [31, 9], [29.5, 13.5], [25.2, 11.5]], "color": "metal"}]
        return op
    cells = {(x, y): (letter, joint) for y, (row, parts) in enumerate(zip(op["rows"], op["joints"])) for x, (letter, joint) in enumerate(zip(row, parts)) if joint not in (".", gone)}
    if what == "axe":  # it needs a column more than the sword
        op["map"]["q"] = "wood"
        op["colors"]["wood"] = "#8a5a34"
        cells.update({(12, y): ("q", "W") for y in range(10)} | {(x, y): ("m", "W") for x in (13, 14) for y in range(1, 5)})
    wide = len(op["rows"][0]) + 1
    op["rows"], op["joints"] = (["".join(cells.get((x, y), "..")[k] for x in range(wide)) for y in range(len(op["rows"]))] for k in (0, 1))
    return op


def colors_of(op, view):
    """How many pixels of each color a direction shows."""
    size = 24 if op["op"] == "pixel_figure" else 40
    image = picture(run_frames({"width": size, "height": size, "style": "lineless", "auto_pad": False, "ops": [{**op, "pose": {"view": view}}]})[0][0])
    return {color: count for count, color in image.getcolors()}


@pytest.mark.parametrize("size", (16, 32))
def test_a_figure_of_the_library_turns_with_what_it_carries_now(size):
    """The side and the back are the drawn ones, with the axe instead of the sword."""
    sword, axe = plain("knight", size)["ops"][0], rearmed(size, "axe")
    for op in (sword, axe):
        assert not turning(op, ["right", "up"]), "a knight with an axe is still the knight of the library"
    wood = {color for color in colors_of(axe, "down") if color not in colors_of(sword, "down")}
    for view in ("right", "left", "up"):
        shown = colors_of(axe, view)
        assert sum(shown.get(color, 0) for color in wood) >= 5, view
        assert not {color for color in shown if color not in {**colors_of(axe, "down"), **colors_of(sword, view)}}
    trim = "t" if size == 16 else "trim"
    held = [row for row in axe["profile"]["rows"]] if size == 16 else [part["color"] for part in axe["profile"] if part["bone"] == "W"]
    assert not any(trim in one for one in held[:7]), "nothing is left of the guard of the sword"


@pytest.mark.parametrize("size", (16, 32))
def test_a_shield_that_is_put_down_is_not_seen_from_any_side(size):
    op = rearmed(size, "no shield")
    assert not turning(op, ["right", "up"])
    if size == 16:
        assert not any("S" in row for drawing in ("profile", "back") for row in op[drawing]["joints"])
        assert len({len(row) for row in op["profile"]["rows"]}) == 1
    else:
        assert not any(part["bone"] == "S" for part in op["profile"] + op["parts"])


@pytest.mark.parametrize("size", (16, 32))
def test_another_head_on_a_figure_of_the_library_is_reported(size):
    """Its sides are still the ones of the recipe: somebody has to draw there what is new."""
    op = plain("knight", size)["ops"][0]
    if size == 16:
        op["rows"][2] = op["rows"][2].replace("mmm", "ttt", 1)
    else:
        op["parts"].append({"shape": "ellipse", "bone": "H", "cx": 16, "cy": 7, "rx": 3, "ry": 2, "color": "trim"})
    doubts = turning(op, ["right", "up"])
    assert set(doubts) == {"profile", "back"} and all(why.startswith("is the one of the recipe and your front has another head") and why.count("another") == 1 for why in doubts.values())


def test_the_whole_cast_is_shown_from_its_sides(tmp_path):
    """An agent that draws a profile looks at fifteen of them first."""
    small, large = (Image.open(character_cli.figures_sheet(tmp_path / f"{size}.png", size, views=["down", "left", "right", "up"])) for size in (16, 32))
    assert max(small.width, large.width) <= 1500
    zoom = small.width // (3 * (4 * 20 + 10))
    one = [small.crop(((5 + 20 * side) * zoom, 0, (25 + 20 * side) * zoom, 20 * zoom)).tobytes() for side in range(4)]
    assert len(set(one)) == 4, "the bat is the same from two sides"


def test_the_cast_turns_around_together(tmp_path, monkeypatch):
    few = {name: figures()[name] for name in ("knight", "golem")}
    monkeypatch.setattr(character_cli, "figures", lambda: few)
    turns, feet = character_cli._performance("knight", 16, "cel", ["down", "left", "right", "up"])
    slow, _ = character_cli._performance("golem", 16, "cel", ["down", "left", "right", "up"])
    lengths = [[sum(time for _, time in shots) for shots in one] for one in (turns, slow)]
    assert len(turns) == 4 and lengths[0][0] < lengths[1][0], "the knight waits for the golem before it turns"
    board = Image.open(character_cli.figures_board(tmp_path / "turn.gif", views=["down", "left", "right", "up"]))
    shown = 0
    for index in range(board.n_frames):
        board.seek(index)
        shown += board.info["duration"]
    assert shown == sum(map(max, *lengths))


def test_figures_says_which_sides_exist(capsys):
    with pytest.raises(SystemExit):
        main(["figures", "--views", "down,front", "--json"])
    assert "write all, or some of down, left, right, up" in json.loads(capsys.readouterr().err)["error"]
