"""A figure typed as rows of letters, read cell by cell. The guesses of its other sides work on it."""

from __future__ import annotations

from collections import Counter
import re
import string

FACE = "EMF"
_TONE = re.compile(r"(.+?)([+-][12])?$")


def material_of(value):
    """("steel", -1) for "steel-1"."""
    name, step = _TONE.match(value).groups()
    return name, int(step or 0)


def layout(cells, wide, tall):
    """{(x, y): letter} written as rows again."""
    return ["".join(cells.get((x, y), ".") for x in range(wide)) for y in range(tall)]


def best_step(shape, place, across=8, down=3):
    """(dx, dy) that puts the most of a shape on another, the shortest one if several do."""
    if not shape or not place:
        return 0, 0
    steps = [(dx, dy) for dx in range(-across, across + 1) for dy in range(-down, down + 1)]
    return max(steps, key=lambda step: (sum((x + step[0], y + step[1]) in place for x, y in shape), -abs(step[0]) - abs(step[1])))


def hair_of(head, skin, brow, eyes):
    """(material, whether it comes down from above) that covers a head from behind. ``head`` is {(x, y): material} without the marks of the face.

    Hair falls beside the face, or a beard longer than the face says its color. Else it is what lies over the eyes: short hair, a hat, a hood, a bald skull.
    """
    beside, size = Counter(), Counter(head.values())
    for y in {y for _, y in head if y >= brow}:
        xs = [x for x, r in head if r == y]
        beside.update({name for name in (head[min(xs), y], head[max(xs), y]) if name != skin and (y <= eyes or size[name] > size[skin])})
    above = Counter(name for (_, y), name in head.items() if y < brow)
    return (beside.most_common(1)[0][0], False) if beside else (above.most_common(1)[0][0], True) if above else (skin, False)


class Typed:
    """``cells`` and ``parts`` are the letter and the joint of every pixel; ``said`` is what each letter means."""

    def __init__(self, rows, joints, letters):
        self.wide, self.tall = len(rows[0]), len(rows)
        self.cells = {(x, y): letter for y, row in enumerate(rows) for x, letter in enumerate(row) if letter != "."}
        self.parts = {(x, y): joints[y][x] for x, y in self.cells}
        self.said, self.new = {letter: material_of(value) for letter, value in letters.items()}, {}

    def material(self, q):
        return self.said[self.cells[q]][0]

    def toned(self, name, like):
        """The letter of a material that is as light as another letter."""
        return min((letter for letter, (one, _) in self.said.items() if one == name), key=lambda letter: (abs(self.said[letter][1] - self.said[like][1]), letter))

    def darker(self, letter):
        """The same material one tone down. It gets a letter of its own if nobody wrote it."""
        name, step = self.said[letter]
        wanted = name, max(-2, step - 1)
        if name.startswith("#"):
            return letter
        for one, meaning in self.said.items():
            if meaning == wanted:
                return one
        free = next(one for one in string.ascii_letters if one not in self.said)
        self.said[free], self.new[free] = wanted, f"{wanted[0]}{wanted[1]:+d}" if wanted[1] else wanted[0]
        return free

    def of(self, joints):
        return {q for q, joint in self.parts.items() if joint in joints}

    def rows_of(self, joints):
        """{row: columns} of some joints, left to right."""
        out = {}
        for x, y in sorted(self.of(joints)):
            out.setdefault(y, []).append(x)
        return out
