"""What a figure needs to turn around: its profile and its back.

Both come from the recipe that the figure starts from. For somebody new they are a first
guess. They are written in the spec, where they can be corrected, and follow the front
until somebody does.
"""

from __future__ import annotations

from pixelai.figure_back import guess_back_parts, guess_back_rows
from pixelai.figure_guesses import accept, forget, is_a_guess, is_older, remember
from pixelai.figure_known import known
from pixelai.figure_profile import guess_profile_rows
from pixelai.figure_profile_parts import guess_profile_parts
from pixelai.figure_views import DRAWN

GUESSED = "was guessed from the front"
YOURS = "is yours and the front changed after it"


def needed(views):
    """The drawings that some directions show, besides the front."""
    return list(dict.fromkeys(DRAWN[view] for view in ([views] if isinstance(views, str) else views or ()) if view in DRAWN))


def has(op, drawing):
    return drawing in op or drawing == "back" and any(part.get("side") == "back" for part in op.get("parts", []))


def turning(op, views):
    """Give a figure the drawings that some directions show. Returns the ones that somebody must look at, with the reason."""
    doubts = {}
    for drawing in needed(views):
        if has(op, drawing):
            if not is_older(op, drawing):
                continue
            if not is_a_guess(op, drawing):
                doubts[drawing] = YOURS
                accept(op, drawing)
                continue
            forget(op, drawing)
        theirs = drawing == "back" and any("side" in part for part in op.get("parts", []))  # somebody already says what each side shows
        doubts[drawing] = _make(op, drawing)
        if not theirs:
            remember(op, drawing)
    return {drawing: why for drawing, why in doubts.items() if why}


def _make(op, drawing):
    """Write a drawing in the op. Returns why somebody must look at it, if they must."""
    found = known(op, drawing)
    if found:
        fields, other = found
        op.update(fields)
        return f"is the one of the recipe and your front has another {', another '.join(other)}" if other else None
    axis = float(op.get("axis", 16))
    if op["op"] == "pixel_figure":
        op[drawing] = (guess_back_rows if drawing == "back" else guess_profile_rows)(op["rows"], op["joints"], op.get("map", {}))
    elif drawing == "profile":
        op["profile"] = guess_profile_parts(op["parts"], axis)
    else:
        front, op["parts"] = op["parts"], guess_back_parts(op["parts"], axis)
        if op["parts"] == front:  # a ghost has only a face to lose
            return None
    return GUESSED


def seen_from(op, view):
    """A still of a figure from one direction."""
    turning(op, [view])
    op["pose"] = {"view": view}
    return op
