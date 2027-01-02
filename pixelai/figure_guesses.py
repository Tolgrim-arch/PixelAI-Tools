"""Whose each drawing of a figure is: a guess of the tool, that follows the front, or somebody's who corrected it.

``auto`` in the op keeps two prints of each guess, the one of the front that it was made from and its own.
While its own matches nobody touched it, so it is made again when the front changes.
"""

from __future__ import annotations

from hashlib import sha1
import json

from pixelai.character_request import front_of

AUTO = "auto"
OPTIONS = {AUTO, "act", "views", "below", "x", "y"}  # fields that a command writes, not somebody who draws


def _print(content):
    return sha1(json.dumps(content, sort_keys=True).encode()).hexdigest()[:8]


def _front(op):
    return front_of(op["parts"]) if "parts" in op else [op["rows"], op.get("joints"), op.get("map")]


def _drawing(op, name):
    if name == "back" and "parts" in op:  # it shares its parts with the front: these are its own, and which ones it hides
        return [part if part["side"] == "back" else [part["shape"], part.get("bone"), part.get("color")] for part in op["parts"] if "side" in part]
    return op.get(name)


def remember(op, name):
    """This drawing was made from the front as it is now."""
    op[AUTO] = {**op.get(AUTO, {}), name: [_print(_front(op)), _print(_drawing(op, name))]}


def accept(op, name):
    """This drawing is somebody's: it goes with the front as it is now."""
    op[AUTO] = {**op[AUTO], name: [_print(_front(op)), op[AUTO][name][1]]}


def is_a_guess(op, name):
    """Whether a drawing is as the tool left it."""
    return op.get(AUTO, {}).get(name, [None, None])[1] == _print(_drawing(op, name))


def is_older(op, name):
    """Whether the front changed after a drawing was made from it."""
    made = op.get(AUTO, {}).get(name)
    return bool(made) and made[0] != _print(_front(op))


def forget(op, name):
    """Take a guess out of the op."""
    if name == "back" and "parts" in op:
        op["parts"] = front_of(op["parts"])
    else:
        del op[name]


def _own(op):
    """What somebody may have drawn or decided: all of it but the guesses."""
    own = {key: value for key, value in op.items() if key not in OPTIONS and not is_a_guess(op, key)}
    return {**own, "parts": front_of(op["parts"])} if "parts" in op and is_a_guess(op, "back") else own


def begin(op):
    """Remember a set as it was when it came out of its still."""
    op[AUTO] = {**op.get(AUTO, {}), "start": _print(_own(op))}


def is_a_set(op):
    """Whether a figure already came out of its still, so that its acts are written over it."""
    return isinstance(op.get("act"), list) or "start" in op.get(AUTO, {})


def changes(op, fresh):
    """Fields of a set that somebody changed after it came out of its still, which a ``fresh`` one would lose."""
    if op.get(AUTO, {}).get("start", _print(_own(op))) == _print(_own(op)):
        return []
    mine, new = _own(op), _own(fresh)
    return [key for key in mine if mine[key] != new.get(key)]
