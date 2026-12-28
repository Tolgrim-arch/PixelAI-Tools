"""The profile and the back that a recipe has, for a figure that somebody changed.

A knight with an axe is still the knight of the library: from the side it is the one that
was drawn, with the axe in its hand.
"""

from __future__ import annotations

from copy import deepcopy
import string

from pixelai.cel_actor import _box, _place
from pixelai.character_request import figures, front_of
from pixelai.figure_back import guess_back_rows
from pixelai.figure_profile import guess_profile_rows
from pixelai.figure_profile_parts import guess_profile_parts
from pixelai.figure_typed import layout, material_of
from pixelai.pixel_actor import JOINTS

HELD = "WS"  # what the hands carry may be another thing
OURS = .85  # cells of the body that are those of a recipe
OURS_IN_PARTS = .6
ROOM = 8  # rows or columns that a larger weapon adds to the grid


def known(op, drawing):
    """(fields of the op with a drawing that its recipe has, what else is not as in the recipe). None when no recipe is close enough."""
    return _known_rows(op, drawing) if op["op"] == "pixel_figure" else _known_parts(op, drawing)


def _names(joints):
    return [JOINTS[joint].split(":")[0] for joint in JOINTS if joint in joints]


def _grid(one):
    """{(x, y): (letter, joint)} of a typed drawing."""
    return {(x, y): (letter, one["joints"][y][x]) for y, row in enumerate(one["rows"]) for x, letter in enumerate(row) if letter != "."}


def _padded(one, left, top, wide, tall):
    """The same drawing in a larger grid, on the same ground."""
    def pad(rows):
        return ["." * wide] * top + ["." * left + row + "." * (wide - left - len(row)) for row in rows]
    return {**one, "rows": pad(one["rows"]), "joints": pad(one["joints"])}


def _held(cells, joint):
    return {q: letter for q, (letter, part) in cells.items() if part == joint}


def _known_rows(op, drawing):
    wide, tall, mine = len(op["rows"][0]), len(op["rows"]), _grid(op)
    for recipe in figures().values():
        tiny = recipe["tiny"]
        spare, top = wide - len(tiny["rows"][0]), tall - len(tiny["rows"])
        for left in range(spare + 1) if spare <= ROOM and 0 <= top <= ROOM else ():
            front = _grid(_padded(tiny, left, top, wide, tall))
            body = [q for q in mine.keys() | front.keys() if not {mine.get(q, "..")[1], front.get(q, "..")[1]} & set(HELD)]
            other = [q for q in body if mine.get(q, "..")[0] != front.get(q, "..")[0]]
            if len(other) <= (1 - OURS) * len(body):
                side = _padded(tiny[drawing], spare - left if drawing == "back" else left, top, wide, tall)
                return _side_of(op, mine, front, recipe, side, drawing), _names({(mine.get(q) or front[q])[1] for q in other})
    return None


def _side_of(op, mine, front, recipe, side, drawing):
    """The drawing of the recipe with what the figure carries now, and the letters and colors that it needs."""
    cells = _grid(side)
    meaning = {**recipe["tiny"]["map"], **op.get("map", {}), **side.get("map", {})}
    changed = [joint for joint in HELD if _held(mine, joint) != _held(front, joint)]
    if changed:
        guess = guess_back_rows if drawing == "back" else guess_profile_rows
        now, before = (guess(layout({q: letter for q, (letter, _) in one.items()}, len(op["rows"][0]), len(op["rows"])), layout({q: joint for q, (_, joint) in one.items()}, len(op["rows"][0]), len(op["rows"])), letters)
                       for one, letters in ((mine, op["map"]), (front, recipe["tiny"]["map"])))
        letters = {**op["map"], **now.get("map", {})}
        now, before = _grid(now), _grid(before)

        def named(letter):
            """The same tone with a letter that means nothing else in the drawing."""
            wanted = letters[letter]
            if meaning.get(letter) != wanted:
                letter = next((one for one, value in meaning.items() if value == wanted), None) or next(one for one in string.ascii_letters if one not in meaning and one not in letters)
                meaning[letter] = wanted
            return letter

        for joint in changed:
            place = _held(cells, joint)
            dx, dy = _move(_held(before, joint), place)
            for q in place:
                del cells[q]
                if q in now and now[q][1] not in HELD:  # it covered this
                    cells[q] = named(now[q][0]), now[q][1]
            for (x, y), letter in _held(now, joint).items():
                q = x + dx, y + dy
                if q[1] < len(side["rows"]) and (q not in cells or joint == "S" and drawing == "profile"):
                    cells[q] = named(letter), joint
    left, top = min(0, *(x for x, _ in cells)), min(0, *(y for _, y in cells))
    wide, tall = max(len(side["rows"][0]), *(x + 1 for x, _ in cells)) - left, len(side["rows"]) - top
    rows, joints = (layout({(x - left, y - top): value[k] for (x, y), value in cells.items()}, wide, tall) for k in (0, 1))
    letters = {letter: value for letter, value in meaning.items() if letter in set("".join(rows)) and op.get("map", {}).get(letter) != value}
    colors = {name: value for name, value in recipe["colors"].items() if name in {material_of(value)[0] for value in letters.values()} - set(op.get("colors", {}))}
    return {drawing: {**({"map": letters} if letters else {}), "rows": rows, "joints": joints}, **({"colors": {**op["colors"], **colors}} if colors else {})}


def _move(shape, place):
    """The step that puts the most of a shape on another."""
    if not shape or not place:
        return 0, 0
    steps = [(dx, dy) for dx in range(-ROOM, ROOM + 1) for dy in range(-3, 4)]
    return max(steps, key=lambda step: (sum((x + step[0], y + step[1]) in place for x, y in shape), -abs(step[0]) - abs(step[1])))


def _known_parts(op, drawing):
    own = front_of(op["parts"])
    for recipe in figures().values():
        front = front_of(recipe["parts"])
        mine, ours = ([part for part in parts if part.get("bone") not in HELD] for parts in (own, front))
        if sum(part in mine for part in ours) >= OURS_IN_PARTS * max(len(ours), len(mine)):
            other = _names({part.get("bone") for part in mine + ours if part not in mine or part not in ours})
            return ({"parts": _with_back(own, front, recipe)} if drawing == "back" else {"profile": _with_held(own, front, recipe)}), other
    return None


def _changed(own, front):
    """The letters of what the hands carry when it is not what the recipe carries."""
    return [bone for bone in HELD if [part for part in own if part.get("bone") == bone] != [part for part in front if part.get("bone") == bone]]


def _with_back(own, front, recipe):
    """The parts of the figure, and among them the ones that only the back of its recipe shows."""
    out, waiting, changed = [], [], _changed(own, front)
    own = [{**part, "side": "front"} if part.get("bone") == "S" and "S" in changed and part.get("on") else part for part in own]  # an emblem is not seen from behind
    for part in recipe["parts"]:
        bare = {key: value for key, value in part.items() if key != "side"}
        if part.get("side") == "back":
            waiting += [part] if part["bone"] not in changed else []
        elif bare in own:
            at = own.index(bare)
            out += [one for one in own[:at] if one not in out and one not in front] + waiting + [part]
            waiting = []
    return out + [one for one in own if one not in front and one not in out] + waiting


def _with_held(own, front, recipe):
    """The profile of the recipe with what the figure carries now, where its hands are."""
    profile = deepcopy(recipe["profile"])
    for bone in _changed(own, front):
        now, before = ([part for part in guess_profile_parts(parts) if part["bone"] == bone] for parts in (own, front))
        place = [part for part in profile if part["bone"] == bone]
        at = profile.index(place[0]) if place else len(profile) if bone == "S" else 0
        (a, b, c, d), (x0, y0, x1, y1) = (_box(before), _box(place)) if before and place else ((0, 0, 0, 0),) * 2
        step = (x0 + x1 - a - c) / 2, (y0 + y1 - b - d) / 2
        profile = [part for part in profile if part not in place]
        profile[at:at] = [_place(part, lambda p: (p[0] + step[0], p[1] + step[1])) for part in now]
    return profile
