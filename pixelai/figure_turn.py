"""What a figure needs to turn around: its profile and its back.

Both come from the recipe that the figure starts from. For somebody new they are a first
guess, written in the spec, where it can be corrected.
"""

from __future__ import annotations

from pixelai.character_request import figures, front_of
from pixelai.figure_back import guess_back_parts, guess_back_rows
from pixelai.figure_profile import guess_profile_rows
from pixelai.figure_profile_parts import guess_profile_parts
from pixelai.figure_typed import material_of
from pixelai.figure_views import DRAWN


def needed(views):
    """The drawings that some directions show, besides the front."""
    return list(dict.fromkeys(DRAWN[view] for view in ([views] if isinstance(views, str) else views or ()) if view in DRAWN))


def has(op, drawing):
    return drawing in op or drawing == "back" and any(part.get("side") == "back" for part in op.get("parts", []))


def known(op, drawing):
    """The fields of the op with a drawing that its recipe has. None when no recipe is close enough.

    A figure is still ours with another sword or other colors.
    """
    return _known_rows(op, drawing) if op["op"] == "pixel_figure" else _known_parts(op, drawing)


def _known_rows(op, drawing):
    for recipe in figures().values():
        tiny = recipe["tiny"]
        if [len(row) for row in tiny["rows"]] != [len(row) for row in op["rows"]]:
            continue
        pairs = [(a, b) for one, other in zip(tiny["rows"], op["rows"]) for a, b in zip(one, other) if a + b != ".."]
        if sum(a == b for a, b in pairs) < .85 * len(pairs):
            continue
        used = set("".join(tiny[drawing]["rows"]))
        letters = {**{key: value for key, value in tiny["map"].items() if key not in op["map"]}, **tiny[drawing].get("map", {})}
        letters = {key: value for key, value in letters.items() if key in used}
        colors = {name: value for name, value in recipe["colors"].items() if name in {material_of(value)[0] for value in letters.values()} - set(op.get("colors", {}))}
        return {drawing: {**({"map": letters} if letters else {}), **{key: tiny[drawing][key] for key in ("rows", "joints")}},
                **({"colors": {**op["colors"], **colors}} if colors else {})}
    return None


def _known_parts(op, drawing):
    own = [{key: value for key, value in part.items() if key != "side"} for part in op["parts"]]
    for recipe in figures().values():
        front = front_of(recipe["parts"])
        if sum(part in own for part in front) < .6 * max(len(front), len(own)):
            continue
        if drawing == "profile":
            return {"profile": recipe["profile"]}
        out, waiting = [], []
        for part in recipe["parts"]:
            bare = {key: value for key, value in part.items() if key != "side"}
            if part.get("side") == "back":
                waiting.append(part)
            elif bare in own:
                at = own.index(bare)
                out += [one for one in own[:at] if one not in out and one not in front] + waiting + [part]
                waiting = []
        return {"parts": out + [one for one in own if one not in front and one not in out] + waiting}
    return None


def turning(op, views):
    """Give a figure the drawings that some directions show. Returns the ones that had to be guessed."""
    guessed = []
    for drawing in needed(views):
        if has(op, drawing):
            continue
        found = known(op, drawing)
        if found:
            op.update(found)
        elif op["op"] == "pixel_figure":
            guess = guess_back_rows if drawing == "back" else guess_profile_rows
            op[drawing] = guess(op["rows"], op["joints"], op.get("map", {}))
            guessed.append(drawing)
        elif drawing == "back":
            front, op["parts"] = op["parts"], guess_back_parts(op["parts"], float(op.get("axis", 16)))
            guessed += ["back"] if op["parts"] != front else []  # a ghost has only a face to lose
        else:
            op["profile"] = guess_profile_parts(op["parts"], float(op.get("axis", 16)))
            guessed.append("profile")
    return guessed


def seen_from(op, view):
    """A still of a figure from one direction."""
    turning(op, [view])
    op["pose"] = {"view": view}
    return op
