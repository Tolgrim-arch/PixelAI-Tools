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
from pixelai.figure_modelled import tidy
from pixelai.figure_profile import guess_profile_rows
from pixelai.figure_profile_parts import guess_profile_parts
from pixelai.figure_typed import best_step, layout, material_of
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


# 16px: rows of letters. A drawing is read as {(x, y): (letter, joint)}

def _grid(one):
    return {(x, y): (letter, one["joints"][y][x]) for y, row in enumerate(one["rows"]) for x, letter in enumerate(row) if letter != "."}


def _written(cells, wide, tall):
    return {field: layout({q: value[at] for q, value in cells.items()}, wide, tall) for at, field in enumerate(("rows", "joints"))}


def _held(cells, joint):
    return {q: letter for q, (letter, part) in cells.items() if part == joint}


def _padded(one, left, top, wide, tall):
    """The same drawing in a larger grid, on the same ground."""
    def pad(rows):
        return ["." * wide] * top + ["." * left + row + "." * (wide - left - len(row)) for row in rows]
    return {**one, "rows": pad(one["rows"]), "joints": pad(one["joints"])}


def _origin(op):
    """The recipe that a typed figure starts from: (recipe, columns and rows that the figure adds before it, joints that are not as in the recipe)."""
    wide, tall, mine = len(op["rows"][0]), len(op["rows"]), _grid(op)
    for recipe in figures().values():
        tiny = recipe["tiny"]
        spare, top = wide - len(tiny["rows"][0]), tall - len(tiny["rows"])
        for left in range(spare + 1) if spare <= ROOM and 0 <= top <= ROOM else ():
            front = _grid(_padded(tiny, left, top, wide, tall))
            pairs = [(mine.get(q), front.get(q)) for q in mine.keys() | front.keys()]
            body = [(now, before) for now, before in pairs if not {(now or before)[1], (before or now)[1]} & set(HELD)]
            other = [(now or before)[1] for now, before in body if not (now and before and now[0] == before[0])]
            if len(other) <= (1 - OURS) * len(body):
                return recipe, left, top, set(other)
    return None


def _known_rows(op, drawing):
    found = _origin(op)
    if not found:
        return None
    recipe, left, top, other = found
    tiny, wide, tall = recipe["tiny"], len(op["rows"][0]), len(op["rows"])
    fronts = (_grid(op), op["map"]), (_grid(_padded(tiny, left, top, wide, tall)), tiny["map"])
    if drawing == "back":
        left = wide - len(tiny["rows"][0]) - left
    lent = _Lent(_padded(tiny[drawing], left, top, wide, tall), {**tiny["map"], **op["map"]})
    changed = [joint for joint in HELD if _held(fronts[0][0], joint) != _held(fronts[1][0], joint)]
    if changed:
        now, before = (_turned(_written(cells, wide, tall), letters, drawing) for cells, letters in fronts)
        for joint in changed:
            lent.carry(joint, now, before, over=joint == "S" and drawing == "profile")
    return lent.fields(op, drawing, recipe["colors"]), _names(other)


def _turned(front, letters, drawing):
    """The guess of a side from a front: {(x, y): (letter, joint)} and what its letters mean."""
    guess = (guess_back_rows if drawing == "back" else guess_profile_rows)(front["rows"], front["joints"], letters)
    return _grid(guess), {**letters, **guess.get("map", {})}


class _Lent:
    """A drawing of a recipe on its way to a figure: ``meaning`` is what each letter says there."""

    def __init__(self, side, meaning):
        self.cells, self.wide, self.tall = _grid(side), len(side["rows"][0]), len(side["rows"])
        self.meaning = {**meaning, **side.get("map", {})}

    def letter(self, name, tone):
        """A letter for a tone: the same one, another that already means it, or a new one."""
        if self.meaning.get(name) != tone:
            name = next((one for one, value in self.meaning.items() if value == tone), None) or next(one for one in string.ascii_letters if one not in self.meaning)
            self.meaning[name] = tone
        return name

    def carry(self, joint, now, before, over):
        """Put in a hand what it carries now, where the recipe has what it carried before. ``over`` the body, or only around it."""
        (now, letters), (before, _) = now, before
        place = _held(self.cells, joint)
        dx, dy = best_step(_held(before, joint), place)
        for q in place:
            del self.cells[q]
            if q in now and now[q][1] not in HELD:  # it covered this
                self.cells[q] = self.letter(now[q][0], letters[now[q][0]]), now[q][1]
        for (x, y), letter in _held(now, joint).items():
            q = x + dx, y + dy
            if q[1] < self.tall and (over or q not in self.cells):
                self.cells[q] = self.letter(letter, letters[letter]), joint

    def fields(self, op, drawing, colors):
        """What the op needs: the drawing, the letters that its front does not have and their colors."""
        left, top = min(0, *(x for x, _ in self.cells)), min(0, *(y for _, y in self.cells))
        wide = max(self.wide, *(x + 1 for x, _ in self.cells)) - left
        seen = _written({(x - left, y - top): value for (x, y), value in self.cells.items()}, wide, self.tall - top)
        letters = {letter: self.meaning[letter] for letter in sorted(set("".join(seen["rows"])) - {"."}) if op["map"].get(letter) != self.meaning[letter]}
        mine = op.get("colors", {})
        more = {name: colors[name] for name in sorted({material_of(value)[0] for value in letters.values()} - set(mine)) if name in colors}
        return {drawing: {**({"map": letters} if letters else {}), **seen}, **({"colors": {**mine, **more}} if more else {})}


# 32px: a list of parts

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
        profile[at:at] = tidy([_place(part, lambda p: (p[0] + step[0], p[1] + step[1])) for part in now])
    return profile
