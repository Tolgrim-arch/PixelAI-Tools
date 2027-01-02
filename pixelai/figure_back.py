"""A first guess of the back of a figure, from its front.

It follows one rule of drawing: what a row shows on both sides of the outline goes
around the figure, and what lies between them (a face, a beard, a buckle, a white belly)
is only in front.
"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy

from pixelai.figure_modelled import Modelled
from pixelai.figure_typed import FACE, Typed, hair_of, layout
from pixelai.figure_views import relit

BODY = "HTK"


def goes_around(core, material):
    """Materials that go around the body: a row that has them shows them on its outline, at least half of the times. The main one needs a single row."""
    rows, ends, area = Counter(), Counter(), Counter(material(x, y) for y, xs in core.items() for x in xs)
    for y, xs in core.items():
        rows.update({material(x, y) for x in xs})
        ends.update({material(xs[0], y), material(xs[-1], y)})
    main = area.most_common(1)[0][0]
    return {name for name, count in ends.items() if name == main or 2 * count >= rows[name]}


def bare_face(figure):
    """Cover the marks of a face with what is around them. Returns its rows, its skin and the part of the body it is on."""
    cells, parts = figure.cells, figure.parts
    face = figure.of(FACE)
    if not face:
        return 0, figure.tall, None, None
    beside = Counter(cells[near] for x, y in face for near in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if parts.get(near, "E") in BODY)
    plain = beside.most_common(1)[0][0] if beside else cells[min(face)]
    host = "H" if any(parts.get((x + a, y)) == "H" for x, y in face for a in (-1, 1)) else "T"
    cells.update(dict.fromkeys(face, plain))
    parts.update(dict.fromkeys(face, host))
    return min(y for _, y in face), max(y for _, y in face), figure.said[plain][0], host


def guess_back_rows(rows, joints, letters):
    """{"rows", "joints"} of the back of a typed figure, as it is seen: the hand of the weapon is now on the left."""
    figure = Typed(rows, joints, letters)
    cells, parts, wide, tall = figure.cells, figure.parts, figure.wide, figure.tall
    brow, chin, skin, host = bare_face(figure)
    if host == "H":
        head = {q: figure.material(q) for q in figure.of("H")}
        hair, falls = hair_of(head, skin, brow, max((y for y, row in enumerate(joints) if "E" in row), default=chin))
        nape = brow + 1 if falls else max(y for (_, y), name in head.items() if name == hair) + 1
        for x, y in sorted(head, key=lambda q: (q[1], q[0])):
            if head[x, y] == skin != hair and y <= max(nape, chin):
                over = figure.material((x, y - 1)) if falls and head.get((x, y - 1)) else hair
                cells[x, y] = figure.toned(over if over != skin else hair, cells[x, y])
    for group in ("H", "TK", "S"):
        core = {y: xs for y, xs in figure.rows_of(group).items() if group != "H" or y >= brow - 1}
        if not core:
            continue
        around = goes_around(core, lambda x, y: figure.material((x, y)))
        for y, xs in core.items():
            left, right = xs[0], xs[-1]
            cape = figure.rows_of("C").get(y, []) if group == "TK" else []
            if cape and cape[0] < left and cape[-1] > right:  # it hangs on both sides, so it covers what is between them
                covered = [(x, y) for x in range(left, right + 1) if (x, y) in cells]
                cells.update({q: figure.toned(figure.material((cape[0], y)), cells[q]) for q in covered})
                parts.update(dict.fromkeys(covered, "C"))
                continue
            for x in range(left, right + 1):
                mine = (x, y) in cells and parts[x, y] in group
                if (x, y) not in cells or parts[x, y] in "lr" or mine and figure.material((x, y)) in around or not mine and y <= chin:
                    continue  # it is also seen on the outline, so it goes around the body; and a head may sink between the shoulders
                near = min((c for c in xs if figure.material((c, y)) in around), key=lambda c: (abs(c - x), c), default=left)
                cells[x, y], parts[x, y] = figure.toned(figure.material((near, y)), cells[x, y]), parts[left, y]
    cells, parts = ({(wide - 1 - x, y): value for (x, y), value in one.items()} for one in (cells, parts))
    cells = relit({q: (letter, 0) for q, letter in cells.items()}, parts, lambda letter: figure.said[letter][0])
    return {"rows": layout({q: letter for q, (letter, _) in cells.items()}, wide, tall), "joints": layout(parts, wide, tall)}


def guess_back_parts(parts, axis=16.0):
    """The parts of a figure with the ones that only its front shows marked, and hair where its face was."""
    figure = Modelled(parts, axis)
    bones, trunk, (skin, hair) = figure.bones, figure.trunk, figure.skin_and_hair()
    out, turned = [], set()
    for i, part in enumerate(parts):
        one, (x0, y0, x1, _) = deepcopy(part), figure.boxes[i]
        behind = {**one, "side": "back", "bone": "H", **({"on": one["on"] + "-back"} if one.get("on") in turned else {})}
        if hair not in (None, skin) and bones[i] == "H" and part.get("color") == skin and not figure.is_beard(i):
            if "id" in one:
                turned.add(one["id"])
                behind["id"] += "-back"
            out += [{**one, "side": "front"}, {**behind, "color": hair}]
        elif figure.wraps(i):
            out += [{**one, "side": "front"}, {key: value for key, value in behind.items() if key != "id"}]
        else:
            belly = figure.boxes[trunk] if trunk is not None and i > trunk and bones[i] in "TK" else None
            inside = belly and x0 >= belly[0] + 1.5 and x1 <= belly[2] - 1.5 and y0 >= belly[1]
            hidden = inside or figure.is_beard(i) or figure.is_inside_of_ear(i) or bones[i] == "S" and part.get("on") or part.get("on") in turned
            out.append({**one, "side": "front"} if hidden else one)
    if trunk is not None and "A" in bones:  # wings grow from the sides of the spine: they do not meet over it
        out.append({key: value for key, value in {**deepcopy(parts[trunk]), "side": "back"}.items() if key != "id"})
    return out
