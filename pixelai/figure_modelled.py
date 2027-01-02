"""A figure made of parts, read part by part. The guesses of its other sides work on it."""

from __future__ import annotations

from pixelai.cel_actor import _box, unmirrored
from pixelai.cel_parts import part_map
from pixelai.figure_typed import FACE, hair_of


def tidy(value):
    """Coordinates that somebody can read: 21.964 instead of 21.964000000000002."""
    if isinstance(value, dict):
        return {key: tidy(one) for key, one in value.items()}
    if isinstance(value, (list, tuple)):
        return [tidy(one) for one in value]
    return round(value, 3) if isinstance(value, float) else value


class Modelled:
    """``trunk`` is the largest part of the body and ``face`` the one that the eyes are on: the head, or a body without a head."""

    def __init__(self, parts, axis=16.0):
        self.parts, self.axis = parts, axis
        self.boxes, self.bones = [_box(unmirrored([part], axis)) for part in parts], [part["bone"] for part in parts]
        self.colors = [part.get("color") for part in parts]
        sizes = [(x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in self.boxes]
        self.trunk = max((i for i, bone in enumerate(self.bones) if bone in "TK"), key=sizes.__getitem__, default=None)
        self.under = part_map(parts, axis, without=FACE)
        eyes = [self.boxes[i] for i, bone in enumerate(self.bones) if bone == "E"] or [self.boxes[i] for i, bone in enumerate(self.bones) if bone in FACE]
        spots = [self.under[q] for q in ((int((x0 + x1) / 2), int((y0 + y1) / 2)) for x0, y0, x1, y1 in eyes) if q in self.under]
        self.face = max(set(spots), key=spots.count) if spots else None
        self.headed = self.face is not None and self.bones[self.face] == "H"
        self.brow, self.low = min((box[1] for box in eyes), default=0), max((box[3] for box in eyes), default=0)

    def wraps(self, i):
        """A mask, a band or a visor that covers the head from side to side goes around it."""
        if not self.headed or self.bones[i] not in FACE or self.parts[i].get("mirror"):
            return False
        return self.boxes[i][0] <= self.boxes[self.face][0] + .5 and self.boxes[i][2] >= self.boxes[self.face][2] - .5

    def is_beard(self, i):
        """Hair under the eyes, in the middle of the face."""
        middle = sum(self.boxes[self.face][::2]) if self.headed else 0
        return self.headed and self.bones[i] in "HP" and i != self.face and self.boxes[i][1] > self.brow and abs(sum(self.boxes[i][::2]) - middle) < 4

    def is_inside_of_ear(self, i):
        """What two ears have in them."""
        def pair(j):
            return self.parts[j].get("mirror") and self.bones[j] in "HP"
        x0, y0, x1, y1 = self.boxes[i]
        return pair(i) and any(pair(j) and a <= x0 and b <= y0 and x1 <= c and y1 <= d for j, (a, b, c, d) in enumerate(self.boxes[:i]))

    def skin_and_hair(self):
        """The colors of the face and of what covers its head from behind. (None, None) for a helmet with a visor."""
        everyone = range(len(self.parts))
        skin = self.colors[self.face] if self.headed and not any(map(self.wraps, everyone)) else None
        if not skin:
            return None, None
        head = {q: self.colors[i] for q, i in self.under.items() if self.bones[i] == "H" or self.is_beard(i)}
        return skin, hair_of(head, skin, int(self.brow), int(self.low))[0]
