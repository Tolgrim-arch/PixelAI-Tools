"""A first guess of the profile of a figure made of parts, from its front.

The same drawing as ``figure_profile``, made with shapes. The near half of the front goes
to the leading edge: what was in the middle of a face or of a belly is now on that edge,
what was at the side is in the middle, and what was on the far half is not seen.
"""

from __future__ import annotations

from copy import deepcopy
import math

from pixelai.cel_actor import _box, _is_light, _over, _place, _points, shown, unmirrored
from pixelai.cel_parts import _mask, _Place
from pixelai.figure_modelled import Modelled, tidy
from pixelai.figure_typed import FACE

SLIM = .88  # width of a body seen from the side
CLOSER = .65  # two ears seen from the side
BEARD = .62  # a beard keeps this much of its width, on the side of the chin
MARGIN = 1.5  # a belt or a mask ends this near to both sides of what it goes around
WIDE = 8  # a shield is held farther back than a hand
BEHIND, FAR_WING, FAR_ARM, FAR_LEG, NEAR_LEG, BODY, NEAR_ARM = range(7)


def _stay(part):
    return part


def _slide(step, rise=0.0):
    return lambda part: _place(part, lambda p: (p[0] + step, p[1] - rise))


def _closer(axis, share):
    return lambda part: _place(part, lambda p: (axis + (p[0] - axis) * share, p[1]))


def _squeeze(axis, share):
    """The same, and what is round gets narrower too."""
    def move(part):
        if "rx" in part:
            part["ry"], part["rx"] = part.get("ry", part["rx"]), part["rx"] * share
        return _closer(axis, share)(part)
    return move


def _hang(limit):
    """What hangs behind does not go past the middle of the body."""
    def move(part):
        if "rx" in part:
            left, right = part["cx"] - part["rx"], min(limit, part["cx"] + part["rx"])
            part["cx"], part["rx"], part["ry"] = (left + right) / 2, (right - left) / 2, part.get("ry", part["rx"])
            return part
        return _place(part, lambda p: (min(p[0], limit), p[1]))
    return move


def _middle(box):
    return (box[0] + box[2]) / 2


def _colors(part):
    return set(part["map"].values()) if "map" in part else {part.get("color")}


def _pixels(part):
    if "rows" not in part:
        return _mask(part, _Place(1, False, 0, (0, 0)))
    left, top = math.floor(part["at"][0] - max(map(len, part["rows"])) / 2 + .5), math.floor(part["at"][1] - len(part["rows"]) / 2 + .5)
    return {(left + c, top + r) for r, row in enumerate(part["rows"]) for c, letter in enumerate(row) if letter != "."}


def _cropped(part, edge):
    """The columns of a stamp before the edge. None if nothing is left."""
    left = math.floor(part["at"][0] - max(map(len, part["rows"])) / 2 + .5)
    kept = min(max(map(len, part["rows"])), edge - left)
    rows = [row[:max(0, kept)] for row in part["rows"]]
    return {**part, "rows": rows, "at": [left + kept / 2, part["at"][1]]} if any(row.strip(".") for row in rows) else None


class _Side(Modelled):
    """The parts of a figure that looks to the right, in layers from what hangs behind it to its near arm."""

    def __init__(self, parts, axis):
        super().__init__(unmirrored(shown(parts), axis), axis)
        self.layers = [[] for _ in range(NEAR_ARM + 1)]
        self.moves, self.where, self.pixels = {}, {}, {}  # what each part did, its (id, layer), and the pixels of each id
        self.free = set()  # hats, manes, shoulders: what lies on them only follows
        self.names = {part["id"]: i for i, part in reversed(list(enumerate(self.parts))) if "id" in part}
        self.masks = [_pixels(part) for part in self.parts]
        self.skin, self.hair = self.skin_and_hair()
        self.host = self.face if self.face is not None else self.trunk or 0
        self.slim = SLIM if self.headed else 1
        self.eye = self.near_eye()
        makers = {**dict.fromkeys("TKH" + FACE, self.on_the_body), **dict.fromkeys("CP", self.loose), **dict.fromkeys("RW", self.far_arm), **dict.fromkeys("lr", self.leg), "A": self.wing}
        for i in sorted(range(len(self.parts)), key=self.turn):
            if i not in self.moves and self.bones[i] in makers:
                makers[self.bones[i]](i)
        self.near_arm()

    def turn(self, i):
        """The near wing covers the body and not the face. The near ear is over the hair."""
        if self.bones[i] == "A" and self.trunk is not None:
            return max((j for j in range(self.host + 1) if self.bones[j] in "TK"), default=self.host) + .5
        return self.face + .5 if self.is_ear(i) else i

    def is_ear(self, i):
        """One of two things at the sides of the head, at the height of the eyes."""
        (_, y0, _, y1), beside = self.boxes[i], self.headed and self.bones[i] == "H" and i != self.face
        return beside and self.twin(i) and self.brow - 2 < (y0 + y1) / 2 < self.low + 2 and abs(_middle(self.boxes[i]) - self.axis) > .3 * (self.boxes[self.face][2] - self.boxes[self.face][0])

    def put(self, layer, i, part, move=_stay):
        inside = self.pixels.get(part.get("on"))
        mask = _pixels(part) if inside is None or "rows" in part else _pixels(part) & inside
        self.pixels.setdefault(part.setdefault("id", f"part-{i}"), set()).update(mask)
        self.layers[layer].append(part)
        self.moves[i], self.where[i] = move, (part["id"], layer)

    def twin(self, i):
        """Whether the same thing is on the other side of the body."""
        x0, y0, x1, y1 = self.boxes[i]
        over = 2 * self.axis - x1, y0, 2 * self.axis - x0, y1
        return any(j != i and part["shape"] == self.parts[i]["shape"] and math.dist(over, self.boxes[j]) < 2 * MARGIN for j, part in enumerate(self.parts))

    def host_of(self, i):
        """The part that this one lies on."""
        if "on" in self.parts[i]:
            return self.names.get(self.parts[i]["on"])
        box, kinds = self.boxes[i], "TK" if self.bones[i] in "TK" else "HPTK" + FACE
        spot = math.floor(_middle(box)), math.floor((box[1] + box[3]) / 2)
        return next((j for j in reversed(range(i)) if self.bones[j] in kinds and spot in self.masks[j] and not self.is_beard(j)
                     and self.boxes[j][0] <= box[0] + MARGIN and self.boxes[j][2] >= box[2] - MARGIN), None)

    def near_eye(self):
        """The eye of the near half with its socket. Nothing in a figure of one eye."""
        eyes, middle = [i for i, bone in enumerate(self.bones) if bone == "E"], _middle(self.boxes[self.host])
        if any(self.boxes[i][0] < middle - .5 and self.boxes[i][2] > middle + .5 for i in eyes):
            return set()
        near = {i for i in eyes if _middle(self.boxes[i]) < middle}
        return near | {i for i, bone in enumerate(self.bones) if bone == "F" and _middle(self.boxes[i]) < middle and any(self.masks[i] & self.masks[j] for j in near)}

    def sticks_out(self, i, host):
        """A nose, a beak or a snout. A mark as dark as the eyes is a hole of a skull or a slit of a visor."""
        box, wide = self.boxes[i], self.boxes[host][2] - self.boxes[host][0]
        eyes = [j for j, bone in enumerate(self.bones) if bone == "E"]
        dark = set().union(*(_colors(self.parts[j]) for j in {*eyes, *self.eye}))
        nose = self.bones[i] == "F" and box[2] - box[0] < .6 * wide and box[1] > self.brow - 1
        return nose and not any(self.masks[i] & self.masks[j] for j in eyes) and not (host == self.host and _colors(self.parts[i]) <= dark)

    def edges(self, name, box):
        """Where the parts of one id end on the right, in each row of a box."""
        ends = {}
        for x, y in self.pixels[name]:
            ends[y] = max(ends.get(y, 0), x + 1)
        return [end for y, end in ends.items() if math.floor(box[1]) <= y < box[3]] or [max(ends.values(), default=box[2])]

    def on_the_body(self, i):
        """What goes around the body stays, the near half moves to the edge and the far one is hidden."""
        host, body = self.host_of(i), self.bones[i] in "TK"
        if i == self.face and self.headed:
            return self.skull(i)
        if i == self.trunk or host is None or host in self.free or body and i < (self.trunk or 0):
            return self.alone(i, host)
        if host not in self.moves:
            return None
        move, name = self.moves[host], self.where[host][0]
        (x0, _, x1, _), (a, _, b, _) = self.boxes[i], self.boxes[host]
        part, side, half = move(deepcopy(self.parts[i])), (x0 + x1 - a - b) / 2, (b - a) / 2
        if x0 <= a + MARGIN and x1 >= b - MARGIN or _is_light(part):
            return self.put(BODY, i, part, move)
        if side >= MARGIN:
            return None
        box = _box([part])
        edges, middle, sticks = self.edges(name, box), side > -MARGIN, self.sticks_out(i, host)
        if i in self.eye:
            step = min(half, *(min(self.edges(name, self.boxes[j])) - 1 - self.boxes[j][2] for j in self.eye))
        elif middle:
            step = (max(edges) if sticks else min(edges) - (self.bones[i] == "M")) - _middle(box)  # a mouth of one pixel is lost in the outline
        else:
            step = min(half * (self.slim if body else 1), min(edges) - 1 - box[2])
        part = _slide(step)(part)
        if middle and sticks:
            part.pop("on", None)
        elif middle:
            part = _cropped(part, min(edges)) if "rows" in part else {**part, "line": part.get("line", "on" not in part), "on": name}
        return part and self.put(BODY, i, part, lambda one: _slide(step)(move(one)))

    def alone(self, i, host):
        """The body, a hat, a mane, two ears or shoulders, and what lies on them."""
        side, body = _middle(self.boxes[i]) - self.axis, self.bones[i] in "TK"
        if host in self.free:
            move = self.moves[host]
        elif self.is_ear(i) or body and i > (self.trunk or 0) and abs(side) > MARGIN and self.twin(i):
            if side > 0:
                return
            low = self.boxes[i][1] > self.boxes[self.host][3] - 2
            move = _slide(self.axis - self.boxes[i][2] if not body else -side - 1 if low else 0)  # shoulders as high as the head stay behind it
        elif body:
            move = _squeeze(self.axis, self.slim)
        elif self.headed and i < self.face:
            move = _hang(self.boxes[self.face][0] * .3 + self.boxes[self.face][2] * .7)
        else:
            move = _stay
        if not body or host in self.free or self.twin(i):
            self.free.add(i)
        self.put(BODY, i, move(deepcopy(self.parts[i])), move)

    def skull(self, i):
        """The head in the color of its hair, skin on its near half, and the near half of the fringe over it."""
        head = deepcopy(self.parts[i])
        name, half = head.setdefault("id", "head"), (self.boxes[i][2] - self.boxes[i][0]) / 2
        if self.hair in (None, self.skin):
            return self.put(BODY, i, head)
        self.put(BODY, i, {**deepcopy(head), "color": self.hair})
        fringe = [j for j, bone in enumerate(self.bones) if j > i and bone in "HP" and self.colors[j] == self.hair and self.boxes[j][3] > self.brow - 1 and not self.is_beard(j)]
        for j in fringe:
            self.put(BODY, j, {**deepcopy(self.parts[j]), "id": name})
        self.layers[BODY].append({**_slide(half)(head), "id": name + "-skin", "on": name, "line": True})
        for j in fringe:
            self.put(BODY, j, {**_slide(half)(deepcopy(self.parts[j])), "on": name, "line": False}, _slide(half))
        return None

    def loose(self, i):
        """What hangs trails behind. Two ears come closer, and a beard goes with the chin."""
        part, box, head, bone = deepcopy(self.parts[i]), self.boxes[i], self.boxes[self.host], self.bones[i]
        host = self.names.get(part.get("on"))
        center = _middle(head), (head[1] + head[3]) / 2
        tip = max(_points(part), key=lambda p: math.dist(p, center))[0] - self.axis
        layer = BODY if bone == "P" or i > (self.trunk or 0) else BEHIND
        if host in self.moves:
            move, layer = self.moves[host], self.where[host][1]
        elif self.is_beard(i):
            move = _squeeze(box[2], BEARD)
        elif i < self.host and box[0] < self.axis - 2 and box[2] > self.axis + 2:
            move = _hang(self.axis)
        elif self.twin(i):
            move = _closer(self.axis, CLOSER) if bone == "P" else _stay
        else:
            move = (lambda part: _over(part, self.axis)) if tip > MARGIN else _stay
        self.free.add(i)
        self.put(layer, i, move(part), move)

    def wing(self, i):
        """The near wing grows from the middle of the back. The edge of the far one shows over it."""
        near = [j for j, bone in enumerate(self.bones) if bone in "AB" and _middle(self.boxes[j]) < self.axis]
        if i not in near:
            return
        step = self.axis - 1 - max(self.boxes[j][2] for j in near)
        if "on" not in self.parts[i]:
            far = _slide(step + 2.5, 1.5)(deepcopy(self.parts[i]))
            self.layers[FAR_WING].append({**{key: value for key, value in far.items() if key != "id"}, "bone": "B", "dark": min(2, int(far.get("dark", 0)) + 1)})
        self.put(BODY, i, _slide(step)(deepcopy(self.parts[i])))

    def far_arm(self, i):
        """The shoulder comes in with the body and the hand stays."""
        part = deepcopy(self.parts[i])
        if self.bones[i] == "R" and part["shape"] == "limb" and self.trunk is not None:
            lost, last = 1 + (1 - self.slim) * (self.boxes[self.trunk][2] - self.boxes[self.trunk][0]) / 2, len(part["points"]) - 1
            part["points"] = [[x - lost * (1 - k / last), y] for k, (x, y) in enumerate(part["points"])]
        self.put(FAR_ARM, i, part)

    def leg(self, i):
        """The far leg is ahead and darker, and the feet point to where it goes."""
        near = _middle(self.boxes[i]) < self.axis
        part = _slide(near + .8 * (self.parts[i]["shape"] != "limb"))(deepcopy(self.parts[i]))
        dark = {} if near else {"dark": min(2, int(part.get("dark", 0)) + 1)}
        self.put(NEAR_LEG if near else FAR_LEG, i, {**part, "bone": "l" if near else "r", **dark})

    def near_arm(self):
        """The near arm hangs in front of the body, with the elbow behind and the hand ahead. It never covers the face."""
        arm, held = ([i for i, bone in enumerate(self.bones) if bone == one] for one in "LS")
        if not arm + held:
            return
        chain = next((self.parts[i]["points"] for i in arm if self.parts[i]["shape"] == "limb"), None)
        box, body, shoulder, drop = _box([self.parts[i] for i in held or arm]), self.boxes[self.host], self.axis - 1.5, 0.0
        if held and box[2] - box[0] >= WIDE:
            step = self.axis - 4 - _middle(box)
        elif not self.headed:  # its arms are at the height of its face: this one stays behind
            step, chain = body[0] * .7 + body[2] * .3 - (chain[0][0] if chain else box[2]), None
        elif not chain:
            step = self.axis - 1 - _middle(box)
        elif box[1] < self.low + 1:
            reach = math.dist(chain[0], chain[-1])
            step, drop = shoulder + .2 * reach - chain[-1][0], chain[0][1] + .9 * reach - chain[-1][1]
        else:
            step = shoulder + .35 * abs(chain[-1][0] - chain[0][0]) - chain[-1][0]
        for i in arm + held:
            part = deepcopy(self.parts[i])
            if self.bones[i] == "L" and chain and part["shape"] == "limb":
                (x0, y0), (x1, y1), last = chain[0], chain[-1], len(part["points"]) - 1
                for k, (x, y) in enumerate(part["points"]):
                    way = k / last
                    bend = abs(x - x0 - (x1 - x0) * way) + 1.2 * math.sin(math.pi * way)
                    part["points"][k] = [shoulder + (x1 + step - shoulder) * way - bend, y0 + (y1 + drop - y0) * way if drop else y]
            else:
                part = _slide(step, -drop)(part)
            self.put(NEAR_ARM, i, part)


def guess_profile_parts(parts, axis=16.0):
    """The parts of a figure that looks to the right."""
    out, seen = [], set()
    for part in (part for layer in _Side(parts, axis).layers for part in layer):
        if part.get("on") in seen or not part.get("on"):  # what it lies on may be on the far side
            seen.add(part.get("id"))
            out.append(part)
    used = {part.get("on") for part in out}
    return tidy([{key: value for key, value in part.items() if key != "id" or not value.startswith("part-") or value in used} for part in out])
