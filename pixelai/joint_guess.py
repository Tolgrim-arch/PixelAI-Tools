"""Guess which part of a figure each pixel or shape belongs to, so that any drawn figure can act at once.

A guess is a starting point: ``pixelai act`` writes it into the spec, where it can be
corrected letter by letter. Letters are those of ``pixel_actor.JOINTS``.
"""

from __future__ import annotations

from collections import Counter
import re

from pixelai.figure_typed import best_step

_EYE = re.compile(r"eye|glow|pupil|ojo", re.IGNORECASE)
_DARK = 60
BESIDE = ((1, 0), (-1, 0), (0, 1), (0, -1))
SAME, ROOM = .6, 8  # share of the pixels that a figure keeps when somebody corrects it, and how far they may move together
AROUND = tuple((a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b)


def _family(value):
    return re.sub(r"[+-][12]$", "", value)


def _dark(name, colors):
    text = str(colors.get(name, name)).lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", text):
        return False
    r, g, b = (int(text[i:i + 2], 16) for i in (0, 2, 4))
    return .3 * r + .59 * g + .11 * b < _DARK


def _runs(row):
    """(first, last) column of every group of typed letters."""
    return [(found.start(), found.end() - 1) for found in re.finditer(r"[^.]+", row)]


def _groups(cells, near=AROUND):
    left, out = set(cells), []
    while left:
        queue = [min(left)]
        left.discard(queue[0])
        group = set()
        while queue:
            x, y = queue.pop()
            group.add((x, y))
            for a, b in near:
                if (x + a, y + b) in left:
                    left.discard((x + a, y + b))
                    queue.append((x + a, y + b))
        out.append(group)
    return out


def _extent(group, axis):
    values = [q[axis] for q in group]
    return max(values) - min(values) + 1


class _Typed:
    """What can be read from the letters of a small figure without knowing what it is."""

    def __init__(self, rows, letters, burn, colors):
        self.rows, self.tall, self.wide = rows, len(rows), len(rows[0])
        self.family = {letter: _family(value) for letter, value in letters.items()}
        self.cells = {(x, y): letter for y, row in enumerate(rows) for x, letter in enumerate(row) if letter != "."}
        self.runs = [_runs(row) for row in rows]
        self.colors, self.burn = colors, burn
        self.axis, self.legs = self._feet()
        self.eyes = self._eyes()

    def material(self, q):
        return self.family[self.cells[q]]

    def _feet(self):
        """The axis of the body and the rows at the bottom where nothing crosses it."""
        last = self.runs[-1]
        pairs = [(a, b) for a, b in zip(last, last[1:]) if b[0] - a[1] <= 5]
        if not pairs:
            longest = max(last, key=lambda run: run[1] - run[0])
            return (longest[0] + longest[1]) / 2, {}
        a, b = min(pairs, key=lambda pair: abs(pair[0][0] + pair[1][1] - self.wide + 1))
        axis, legs = (a[0] + b[1]) / 2, {}
        for y in range(self.tall - 1, self.tall // 2, -1):
            left = [run for run in self.runs[y] if run[1] < axis and axis - run[1] <= 4]
            right = [run for run in self.runs[y] if run[0] > axis and run[0] - axis <= 4]
            if not left or not right or any(run[0] <= axis <= run[1] for run in self.runs[y]):
                break
            legs[y] = left[-1], right[0]
        return axis, legs

    def _eyes(self):
        """Small dark or glowing groups in the upper part, closed in by the face."""
        if self.burn and any(letter in self.burn for letter in self.cells.values()):
            return {q for q, letter in self.cells.items() if letter in self.burn}
        for wanted in (lambda name: bool(_EYE.search(name)), lambda name: _dark(name, self.colors)):
            found = set()
            for group in _groups({q for q, letter in self.cells.items() if wanted(self.family[letter]) and q[1] < self.tall * .7}):
                closed = sum((x + a, y + b) in self.cells for x, y in group for a, b in BESIDE)
                if _extent(group, 0) <= 3 and _extent(group, 1) <= 3 and closed >= 3.4 * len(group):
                    found |= group
            if found:
                return found
        return set()

    def central(self, y):
        """The run of a row that belongs to the body."""
        return min(self.runs[y], key=lambda run: 0 if run[0] <= self.axis <= run[1] else min(abs(run[0] - self.axis), abs(run[1] - self.axis))) if self.runs[y] else None

    def carried(self):
        """Tall narrow things on one side whose neighbors toward the body are empty or of another material."""
        out = {}
        for name, side in (("S", -1), ("W", 1)):
            outer = {q for q in self.cells if (q[0] - self.axis) * side > 2.5}
            other = {self.cells[q] for q in self.cells if q not in outer}
            own = {q for q in outer if self.cells[q] not in other}
            for group in _groups(own):
                inward = [(x - side, y) for x, y in group if (x - side, y) not in group]
                foreign = sum(q not in self.cells or self.material(q) not in {self.material(p) for p in group} for q in inward)
                if _extent(group, 1) >= 4 and _extent(group, 0) <= 5 and foreign >= .75 * len(inward):
                    # Guards, gems and trims inside the box of the thing are part of it.
                    left, right = min(x for x, _ in group), max(x for x, _ in group)
                    top, low = min(y for _, y in group), max(y for _, y in group)
                    inner = {self.material(q) for q in self.cells if abs(q[0] - self.axis) <= 2 and q[1] >= top}
                    out.update(dict.fromkeys(group, name))
                    out.update({(x, y): name for x, y in outer if left - 1 <= x <= right + 1 and top <= y <= low and self.material((x, y)) not in inner})
        return out

    def neck(self):
        """First row of the body: where its cloth begins under the eyes, or under the narrowest row."""
        below = max((y for _, y in self.eyes), default=round(self.tall * .35))
        last = (min(self.legs) if self.legs else self.tall) - 1
        if last <= below + 1:
            return min(self.tall - 1, below + 2)
        waist = Counter(self.material((x, last - 1)) for x in range(self.wide) if (x, last - 1) in self.cells and abs(x - self.axis) <= 4)
        cloth = waist.most_common(1)[0][0] if waist else None
        face = {self.material(q) for q in self.cells if min(y for _, y in self.eyes or {(0, below)}) <= q[1] <= below and abs(q[0] - self.axis) <= 4}
        if cloth and cloth not in face:
            for y in range(below + 1, last + 1):
                if sum(self.material((x, y)) == cloth for x in range(self.wide) if (x, y) in self.cells) >= 2:
                    return y
        spans = {y: self.central(y)[1] - self.central(y)[0] for y in range(below + 1, min(last, below + 4) + 1) if self.central(y)}  # a chin is short
        slim = min(spans, key=lambda y: (spans[y], y))
        while spans.get(slim + 1) == spans[slim]:
            slim += 1
        return min(slim + 1, last)


def guess_joints(rows, letters, burn="", colors=None, body=None):
    """(joints, body): a grid of the shape of ``rows`` and the kind of body it is said or seems to have."""
    drawn = _Typed(rows, letters, burn, colors or {})
    cells, axis, legs = drawn.cells, drawn.axis, drawn.legs

    def text(parts):
        return ["".join(parts.get((x, y), ".") for x in range(drawn.wide)) for y in range(drawn.tall)]

    held = drawn.carried()
    if body is None and not legs and not held:
        ragged = len(drawn.runs[-1]) >= 3
        if ragged or max(b - a for a, b in drawn.runs[-1]) >= max(b - a for runs in drawn.runs for a, b in runs) - 3:
            body = "floater" if ragged else "hopper"
    if body in ("hopper", "floater"):
        return text({q: "E" if q in drawn.eyes else "T" for q in cells}), body
    if body == "flyer":
        middle, half = (drawn.wide - 1) / 2, max(2, drawn.wide / 5)
        return text({(x, y): "E" if (x, y) in drawn.eyes else "A" if x < middle - half else "B" if x > middle + half else "T" for x, y in cells}), body
    neck = drawn.neck()
    if legs:
        inside = min(run[0][0] for run in legs.values()), max(run[1][1] for run in legs.values())
    else:
        run = drawn.central(min(drawn.tall - 1, neck + 1))
        inside = run[0] + 1, run[1] - 1
    out = {**{(x, y): name for y, pair in legs.items() for name, run in zip("lr", pair) for x in range(run[0], run[1] + 1)}, **held}
    loose = {q for q in cells if q not in out and (run := drawn.central(q[1])) and not run[0] <= q[0] <= run[1]}
    for group in _groups(loose):
        left = sum(x for x, _ in group) / len(group) < axis
        beside = Counter(out.get((x + a, y + b)) for x, y in group for a, b in AROUND)
        touched = next((item for item in "SW" if beside[item]), None)
        if touched:  # the grip and the guard of what a hand carries
            name = touched
        elif max(y for _, y in group) < neck:
            name = "P"
        else:
            name = "L" if left else "R"
        out.update(dict.fromkeys(group, name))
    for x, y in cells:
        if (x, y) not in out or (x, y) in drawn.eyes:
            out[x, y] = ("E" if (x, y) in drawn.eyes else "H" if y < neck
                         else "L" if x < inside[0] else "R" if x > inside[1] else "T" if legs or y < drawn.tall - 2 else "K")
    # A sleeve is of another cloth than the chest: what matches the chest is still the body.
    chest = {drawn.material(q) for q, part in out.items() if part == "T" and abs(q[0] - axis) <= 1.5}
    for arm in "LR":
        mine = [q for q, part in out.items() if part == arm]
        if any(drawn.material(q) not in chest for q in mine):
            out.update({q: "T" for q in mine if drawn.material(q) in chest and any(out.get((q[0] + a, q[1])) == "T" for a in (-1, 1))})
    return text(out), "biped"


def _spread(part, axis):
    """Middle, top, bottom and size of a shape on the 32x32 grid."""
    from pixelai.cel_actor import _box

    x0, y0, x1, y1 = _box([part])
    return (x0 + x1) / 2 - axis, y0, y1, (x1 - x0) * (y1 - y0)


def carried_over(joints, rows, guess):
    """(joints, how many pixels are new) of a figure whose rows changed: what is still there keeps its letter and the rest takes the one of the guess.

    None when most of it is another drawing.
    """
    old, new = ({(x, y): letter for y, row in enumerate(grid) for x, letter in enumerate(row) if letter != "."} for grid in (joints, rows))
    dx, dy = best_step(old, new, ROOM, ROOM)
    kept = {(x + dx, y + dy): letter for (x, y), letter in old.items() if (x + dx, y + dy) in new}
    if len(kept) < SAME * len(new):
        return None
    return ["".join(kept.get((x, y), letter) for x, letter in enumerate(row)) for y, row in enumerate(guess)], len(new) - len(kept)


def guess_bones(parts, axis=16.0, colors=None, body=None):
    """(letters, body): one bone for every shape of a ``cel_parts`` figure. What is painted on a part goes with it."""
    letters, body = _bones_by_place(parts, axis, body)
    hosts = {}
    for i, part in enumerate(parts):
        if part.get("on") in hosts and letters[i] != "E":
            letters[i] = hosts[part["on"]]
        if "id" in part:
            hosts[part["id"]] = letters[i]
    return letters, body


def _bones_by_place(parts, axis, body):
    seen = [_spread(part, axis) for part in parts]
    if body in ("hopper", "floater", "flyer"):
        return ["E" if _is_eye(part, seen[i]) else "T" if body != "flyer" or abs(seen[i][0]) <= 5 else "A" if seen[i][0] < 0 else "B" for i, part in enumerate(parts)], body
    legs = {i for i, (middle, top, low, _) in enumerate(seen) if low >= 27.5 and top >= 18 and abs(middle) >= 1 and parts[i]["shape"] != "stamp"}
    solids = [i for i, part in enumerate(parts) if part["shape"] in ("polygon", "ellipse") and not part.get("on") and i not in legs and abs(seen[i][0]) < 4]
    big = sorted(solids, key=lambda i: -seen[i][3])[:4]
    if not legs and not any(seen[i][2] >= 27 for i in big):
        return _bones_by_place(parts, axis, "floater")
    lowest = max(big, key=lambda i: seen[i][2], default=None)
    head = min(big, key=lambda i: (seen[i][1] + seen[i][2]) / 2, default=None)
    if head is None or head == lowest:
        return _bones_by_place(parts, axis, "hopper")
    eyes = [seen[i][2] for i, part in enumerate(parts) if _is_eye(part, seen[i]) and abs(seen[i][0]) < 7 and seen[i][2] < 22]
    chin = max(eyes) + 5 if eyes else seen[head][2]
    tall = [i for i, (middle, top, low, _) in enumerate(seen) if i not in legs and abs(middle) >= 7 and low - top >= 9 and top <= 13]
    out = []
    for index, part in enumerate(parts):
        middle, top, low, size = seen[index]
        item = next((i for i in tall if abs(seen[i][0] - middle) <= 3 and (i == index or part["shape"] != "limb")), None)
        if _is_eye(part, seen[index]) and abs(middle) < 7:
            letter = "E"
        elif index in legs:
            letter = "l" if middle < 0 else "r"
        elif item is not None:
            letter = "S" if middle < 0 else "W"
        elif index == lowest and not legs:
            letter = "K"
        elif (top + low) / 2 < chin - 1:
            letter = "H" if abs(middle) < 8 else "P"
        elif part["shape"] == "limb" and abs(middle) >= 4:
            letter = "L" if middle < 0 else "R"
        elif abs(middle) >= 7:
            letter = "S" if middle < 0 else "W"
        else:
            letter = "T"
        out.append(letter)
    return out, "biped"


def _is_eye(part, seen):
    named = [part.get("color", ""), *part.get("map", {}).values()]
    return part["shape"] in ("stamp", "ellipse", "polygon") and seen[3] < 40 and (bool(part.get("burn")) or any(_EYE.search(str(name)) for name in named))
