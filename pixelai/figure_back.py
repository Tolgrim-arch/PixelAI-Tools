"""The back of a figure: the one its recipe brings, else a first guess that is written in the spec and can be corrected there.

The guess follows one rule of drawing: what a row shows on both sides of the outline goes
around the figure, and what lies between them (a face, a beard, a buckle, a white belly)
is only in front.
"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
import re

from pixelai.character_request import figures, front_of
from pixelai.figure_views import relit

FACE, BODY = "EMF", "HTK"
_TONE = re.compile(r"(.+?)([+-][12])?$")


def _said(value):
    """("steel", -1) for "steel-1"."""
    name, step = _TONE.match(value).groups()
    return name, int(step or 0)


def known_back(op):
    """What the recipe that a figure comes from has drawn for its back, as fields of the op. None when no recipe is close enough.

    A figure is still ours with another sword or other colors: the parts it shares keep their side.
    """
    return _known_rows(op) if op["op"] == "pixel_figure" else _known_parts(op["parts"])


def _known_rows(op):
    for recipe in figures().values():
        tiny = recipe["tiny"]
        if [len(row) for row in tiny["rows"]] != [len(row) for row in op["rows"]]:
            continue
        pairs = [(a, b) for one, other in zip(tiny["rows"], op["rows"]) for a, b in zip(one, other) if a + b != ".."]
        if sum(a == b for a, b in pairs) < .85 * len(pairs):
            continue
        used = set("".join(tiny["back"]["rows"]))
        letters = {**{key: value for key, value in tiny["map"].items() if key not in op["map"]}, **tiny["back"].get("map", {})}
        letters = {key: value for key, value in letters.items() if key in used}
        colors = {name: value for name, value in recipe["colors"].items() if name in {_said(value)[0] for value in letters.values()} - set(op.get("colors", {}))}
        return {"back": {**({"map": letters} if letters else {}), **{key: tiny["back"][key] for key in ("rows", "joints")}},
                **({"colors": {**op["colors"], **colors}} if colors else {})}
    return None


def _known_parts(own):
    for recipe in figures().values():
        front = front_of(recipe["parts"])
        if sum(part in own for part in front) < .6 * max(len(front), len(own)):
            continue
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


def _hair(head, skin, brow, eyes):
    """(material, whether it comes down from above) that covers a head from behind. ``head`` is {(x, y): material} without the marks of the face.

    Hair falls beside the face, or a beard longer than the face says its color. Else it is what lies over the eyes: short hair, a hat, a hood, a bald skull.
    """
    beside, size = Counter(), Counter(head.values())
    for y in {y for _, y in head if y >= brow}:
        xs = [x for x, r in head if r == y]
        beside.update({name for name in (head[min(xs), y], head[max(xs), y]) if name != skin and (y <= eyes or size[name] > size[skin])})
    above = Counter(name for (_, y), name in head.items() if y < brow)
    return (beside.most_common(1)[0][0], False) if beside else (above.most_common(1)[0][0], True) if above else (skin, False)


def _around(core, material):
    """Materials that go around the body: a row that has them shows them on its outline, at least half of the times. The main one needs a single row."""
    rows, ends, area = Counter(), Counter(), Counter(material(x, y) for y, xs in core.items() for x in xs)
    for y, xs in core.items():
        rows.update({material(x, y) for x in xs})
        ends.update({material(xs[0], y), material(xs[-1], y)})
    main = area.most_common(1)[0][0]
    return {name for name, count in ends.items() if name == main or 2 * count >= rows[name]}


def guess_rows(rows, joints, letters):
    """{"rows", "joints"} of the back of a typed figure, as it is seen: the hand of the weapon is now on the left."""
    cells = {(x, y): letter for y, row in enumerate(rows) for x, letter in enumerate(row) if letter != "."}
    parts = {(x, y): joints[y][x] for x, y in cells}
    said = {letter: _said(value) for letter, value in letters.items()}
    wide, tall = len(rows[0]), len(rows)

    def material(x, y):
        return said[cells[x, y]][0]

    def toned(name, like):
        """The letter of a material that is as light as another letter."""
        return min((letter for letter, (one, _) in said.items() if one == name), key=lambda letter: (abs(said[letter][1] - said[like][1]), letter))

    face = [q for q, part in parts.items() if part in FACE]
    brow, chin = min((y for _, y in face), default=0), max((y for _, y in face), default=tall)
    if face:
        beside = Counter(cells[near] for x, y in face for near in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if parts.get(near, "E") in BODY)
        plain = beside.most_common(1)[0][0] if beside else cells[face[0]]
        skin, host = said[plain][0], "H" if any(parts.get((x + a, y)) == "H" for x, y in face for a in (-1, 1)) else "T"
        cells.update(dict.fromkeys(face, plain))
        parts.update(dict.fromkeys(face, host))
        head = {q: material(*q) for q, part in parts.items() if part == "H"}
        if host == "H":
            hair, falls = _hair(head, skin, brow, max((y for y, row in enumerate(joints) if "E" in row), default=chin))
            nape = brow + 1 if falls else max(y for (_, y), name in head.items() if name == hair) + 1
            for x, y in sorted(head, key=lambda q: q[1]):
                if head[x, y] == skin != hair and y <= max(nape, chin):
                    over = said[cells[x, y - 1]][0] if falls and head.get((x, y - 1)) else hair
                    cells[x, y] = toned(over if over != skin else hair, cells[x, y])
    for group in ("H", "TK", "S"):
        core = {y: sorted(x for x, r in cells if r == y and parts[x, r] in group) for y in range(tall)}
        core = {y: xs for y, xs in core.items() if xs and (group != "H" or y >= brow - 1)}
        if not core:
            continue
        around = _around(core, material)
        for y, xs in core.items():
            left, right = xs[0], xs[-1]
            cape = sorted(x for x, r in cells if r == y and parts[x, r] == "C") if group == "TK" else []
            if cape and cape[0] < left and cape[-1] > right:  # it hangs on both sides, so it covers what is between them
                cells.update({(x, y): toned(material(cape[0], y), cells[x, y]) for x in range(left, right + 1) if (x, y) in cells})
                parts.update(dict.fromkeys(((x, y) for x in range(left, right + 1) if (x, y) in cells), "C"))
                continue
            for x in range(left, right + 1):
                mine = (x, y) in cells and parts[x, y] in group
                if (x, y) not in cells or parts[x, y] in "lr" or mine and material(x, y) in around or not mine and y <= chin:
                    continue  # it is also seen on the outline, so it goes around the body; and a head may sink between the shoulders
                near = min((c for c in xs if material(c, y) in around), key=lambda c: (abs(c - x), c), default=left)
                cells[x, y], parts[x, y] = toned(material(near, y), cells[x, y]), parts[left, y]
    cells, parts = ({(wide - 1 - x, y): value for (x, y), value in one.items()} for one in (cells, parts))
    cells = relit({q: (letter, 0) for q, letter in cells.items()}, parts, lambda letter: said[letter][0])
    return {name: ["".join(one.get((x, y), ".") for x in range(wide)) for y in range(tall)]
            for name, one in (("rows", {q: letter for q, (letter, _) in cells.items()}), ("joints", parts))}


def guess_sides(parts, axis=16.0):
    """The parts of a figure with the ones that only its front shows marked, and hair where its face was."""
    from pixelai.cel_actor import _box, unmirrored
    from pixelai.cel_parts import part_map

    boxes, bones, colors = [_box(unmirrored([part], axis)) for part in parts], [part["bone"] for part in parts], [part.get("color") for part in parts]
    sizes = [(x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in boxes]
    trunk = max((i for i, bone in enumerate(bones) if bone in "TK"), key=sizes.__getitem__, default=None)
    under = part_map(parts, axis, without=FACE)
    eyes = [boxes[i] for i, bone in enumerate(bones) if bone == "E"] or [boxes[i] for i, bone in enumerate(bones) if bone in FACE]
    spots = [under[q] for q in ((int((x0 + x1) / 2), int((y0 + y1) / 2)) for x0, y0, x1, y1 in eyes) if q in under]
    face = max(set(spots), key=spots.count) if spots else None
    headed = face is not None and bones[face] == "H"
    brow, low = min((box[1] for box in eyes), default=0), max((box[3] for box in eyes), default=0)
    wraps = {i for i, part in enumerate(parts) if headed and bones[i] in FACE and not part.get("mirror") and boxes[i][0] <= boxes[face][0] + .5 and boxes[i][2] >= boxes[face][2] - .5}
    beards = {i for i, bone in enumerate(bones) if headed and bone in "HP" and i != face and boxes[i][1] > brow and abs(boxes[i][0] + boxes[i][2] - boxes[face][0] - boxes[face][2]) < 4}
    skin = colors[face] if headed and not wraps else None
    hair = _hair({(x, y): colors[i] for (x, y), i in under.items() if bones[i] == "H" or i in beards}, skin, int(brow), int(low))[0] if skin else None
    out, turned = [], set()
    for i, part in enumerate(parts):
        one, (x0, y0, x1, _) = deepcopy(part), boxes[i]
        behind = {**one, "side": "back", "bone": "H", **({"on": one["on"] + "-back"} if one.get("on") in turned else {})}
        if hair not in (None, skin) and bones[i] == "H" and colors[i] == skin and i not in beards:
            if "id" in one:
                turned.add(one["id"])
                behind["id"] += "-back"
            out += [{**one, "side": "front"}, {**behind, "color": hair}]
        elif i in wraps:  # a mask, a band or a scarf that covers the head from side to side goes around it
            out += [{**one, "side": "front"}, {key: value for key, value in behind.items() if key != "id"}]
        else:
            inside = bones[i] in "TK" and trunk not in (None, i) and x0 >= boxes[trunk][0] + 1.5 and x1 <= boxes[trunk][2] - 1.5 and y0 >= boxes[trunk][1]
            out.append({**one, "side": "front"} if i in beards or inside or bones[i] == "S" and part.get("on") or part.get("on") in turned else one)
    if trunk is not None and "A" in bones:  # wings grow from the sides of the spine: they do not meet over it
        out.append({key: value for key, value in {**deepcopy(parts[trunk]), "side": "back"}.items() if key != "id"})
    return out


def with_back(op):
    """Give a figure that is going to turn around the drawing of its back. Returns whether something had to be guessed: a ghost has only a face to lose."""
    if "back" in op or any("side" in part for part in op.get("parts", [])):
        return False
    known = known_back(op)
    if known:
        op.update(known)
        return False
    if op["op"] == "pixel_figure":
        op["back"] = guess_rows(op["rows"], op["joints"], op.get("map", {}))
        return True
    front, op["parts"] = op["parts"], guess_sides(op["parts"], float(op.get("axis", 16)))
    return op["parts"] != front


def seen_from(op, view):
    """A still of a figure from one direction."""
    if view == "up":
        with_back(op)
    op["pose"] = {"view": view}
    return op
