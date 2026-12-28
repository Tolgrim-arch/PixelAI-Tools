"""What a figure needs to turn around: its profile and its back.

Both come from the recipe that the figure starts from. For somebody new they are a first
guess, written in the spec, where it can be corrected.
"""

from __future__ import annotations

from pixelai.figure_back import guess_back_parts, guess_back_rows
from pixelai.figure_known import known
from pixelai.figure_profile import guess_profile_rows
from pixelai.figure_profile_parts import guess_profile_parts
from pixelai.figure_views import DRAWN


def needed(views):
    """The drawings that some directions show, besides the front."""
    return list(dict.fromkeys(DRAWN[view] for view in ([views] if isinstance(views, str) else views or ()) if view in DRAWN))


def has(op, drawing):
    return drawing in op or drawing == "back" and any(part.get("side") == "back" for part in op.get("parts", []))


def turning(op, views):
    """Give a figure the drawings that some directions show.

    Returns the ones that somebody must look at, with what the front has and its recipe does not. None for a drawing that was guessed.
    """
    doubts = {}
    for drawing in needed(views):
        if has(op, drawing):
            continue
        found = known(op, drawing)
        if found:
            fields, other = found
            op.update(fields)
            if other:
                doubts[drawing] = other
        elif op["op"] == "pixel_figure":
            guess = guess_back_rows if drawing == "back" else guess_profile_rows
            op[drawing], doubts[drawing] = guess(op["rows"], op["joints"], op.get("map", {})), None
        elif drawing == "profile":
            op["profile"], doubts["profile"] = guess_profile_parts(op["parts"], float(op.get("axis", 16))), None
        else:
            front, op["parts"] = op["parts"], guess_back_parts(op["parts"], float(op.get("axis", 16)))
            if op["parts"] != front:  # a ghost has only a face to lose
                doubts["back"] = None
    return doubts


def seen_from(op, view):
    """A still of a figure from one direction."""
    turning(op, [view])
    op["pose"] = {"view": view}
    return op
