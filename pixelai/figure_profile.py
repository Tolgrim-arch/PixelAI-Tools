"""A first guess of the profile of a figure, from its front.

A head seen from the side is as tall and as wide as it is from the front. Its front half
is the near half of the face, up to the nose, and its other half is what the nape shows.
The body is made the same way and is narrower. The near arm lies over it, the far leg is
darker, and what hangs loose trails behind.
"""

from __future__ import annotations

from collections import Counter

from pixelai.figure_back import bare_face, guess_back_rows
from pixelai.figure_typed import FACE, Typed, layout
from pixelai.figure_views import LIGHTS

SLIM = .8  # width of a body seen from the side
WIDE = 4  # a shield is held farther back than a hand
SNOUT = 2  # pixels of a muzzle past the edge of the head


def _touching(cells, corners=True):
    """Groups of cells that touch each other."""
    left, groups = set(cells), []
    steps = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if corners or not a or not b]
    while left:
        group, queue = set(), [left.pop()]
        while queue:
            x, y = queue.pop()
            group.add((x, y))
            near = {(x + a, y + b) for a, b in steps} & left
            left -= near
            queue += near
        groups.append(group)
    return sorted(groups, key=min)


def _middle(cells):
    xs = [x for x, _ in cells]
    return (min(xs) + max(xs)) / 2


class _Side:
    """The rows of a figure that looks to the right, painted from the far leg to the near arm."""

    def __init__(self, rows, joints, letters):
        self.figure, self.front = Typed(rows, joints, letters), Typed(rows, joints, letters)  # with its face, and with the face covered
        self.brow, self.chin, _, self.host = bare_face(self.front)
        behind = guess_back_rows(rows, joints, letters)
        self.nape = Typed([row[::-1] for row in behind["rows"]], [row[::-1] for row in behind["joints"]], letters)  # as if the viewer looked through it
        self.head, self.trunk = self.front.rows_of("H"), self.front.rows_of("TK")
        self.body = _middle(self.front.of("TK") or self.front.cells)
        self.lost = max((self._lost(xs) for xs in self.trunk.values()), default=0) if self.head else 0
        self.cells, self.parts = {}, {}
        self.wing(near=False)
        self.loose()
        self.legs()
        self.half(self.trunk, "TK", SLIM if self.head else 1)
        self.skull()
        self.face()
        self.arms()
        self.wing(near=True)

    @staticmethod
    def _lost(xs):
        wide = xs[-1] - xs[0] + 1
        return wide - round(wide * SLIM)

    def paint(self, cells, joints, over=True):
        """``cells`` is {(x, y): letter}; ``joints`` one letter for all of them or {(x, y): letter}."""
        for q, letter in cells.items():
            if 0 <= q[0] < self.figure.wide and q[1] < self.figure.tall and (over or q not in self.cells):
                self.cells[q], self.parts[q] = letter, joints if isinstance(joints, str) else joints[q]

    def moved(self, cells, step, letter=lambda letter: letter):
        """The same cells of the front, ``step`` columns to the right."""
        self.paint({(x + step, y): letter(self.figure.cells[x, y]) for x, y in cells}, {(x + step, y): self.figure.parts[x, y] for x, y in cells})

    def half(self, rows, joints, slim=1.0):
        """The near half of the front ends at the edge and the back fills the rest. The tones stay where the light puts them."""
        for y, xs in rows.items():
            left, right, lost = xs[0], xs[-1], self._lost(xs) if slim < 1 else 0
            start, end, center = left + (lost + 1) // 2, right - lost // 2, (left + right) // 2
            for x in range(start, end + 1):
                source = center - (end - x)
                shown, column = (self.front, source) if x >= (start + end + 1) // 2 and source >= left else (self.nape, x)
                same = [c for c in range(left, right + 1) if shown.parts.get((c, y)) in tuple(joints) and shown.material((c, y)) not in LIGHTS]
                if same:
                    nearest = min(same, key=lambda c: (abs(c - column), c))
                    here = self.front.cells.get((x, y), shown.cells[nearest, y])
                    self.paint({(x, y): here if self.front.said[here][0] in LIGHTS else self.front.toned(shown.material((nearest, y)), here)}, self.front.parts.get((x, y), "") if self.front.parts.get((x, y)) in tuple(joints) else joints[0])

    def skull(self):
        """The head: hats as they are, half a face, and under it the hair behind and the beard in front."""
        if not self.head:
            return
        edge, center = max(xs[-1] for xs in self.head.values()), _middle(self.front.of("H"))
        for y, xs in self.head.items():
            if self.host != "H" or y < self.brow - 1:
                self.paint({(x, y): self.front.cells[x, y] for x in xs}, "H")
            elif y <= self.chin + 1:
                self.half({y: xs}, "H")
            else:
                self.paint({(x, y): self.nape.cells[x, y] for x in range(int(center) + 1) if self.nape.parts.get((x, y)) == "H"}, "H")
                beard = next((run for run in _touching([(x, y) for x in xs]) if min(run)[0] <= center <= max(run)[0]), ())
                size = -(-len(beard) * 3 // 5)
                self.paint({(edge - size + 1 + i, y): self.front.cells[max(beard)[0] - size + 1 + i, y] for i in range(size)}, "H")

    def muzzle(self, group, eyes):
        """Rows of a snout: a patch around the nose or the mouth, of another material than what is around the eyes and with it on both sides."""
        def around(cells):
            near = {(x + a, y + b) for x, y in cells for a, b in ((1, 0), (-1, 0), (0, -1))} - self.figure.of(FACE)
            return Counter(self.front.material(q) for q in near if self.front.parts.get(q) == "H").most_common(1)
        nose, eye = around(group), around(eyes)
        if not nose or not eye or nose[0][0] == eye[0][0]:
            return set()
        patches = _touching({q for q in self.front.of("H") if self.front.material(q) == nose[0][0]}, corners=False)
        patch = max(patches, key=lambda run: len(run & group))
        top = min(y for _, y in patch)
        row = [x for x, y in patch if y == top]
        inside = min(row) > self.head[top][0] and max(row) < self.head[top][-1] and max(y for _, y in patch) <= self.chin + 1
        return {y for _, y in patch} if inside else set()

    def features(self, rows, center):
        """(what lies on the middle of the face, what lies beside it): nose, beak and mouth, or a visor with all its slits; and eyes with their sockets."""
        def crosses(group):
            return min(group)[0] <= center <= max(group)[0]
        marks, eyes = {q for q in self.figure.of(FACE) if q[1] in rows}, {q for q in self.figure.of("E") if q[1] in rows}
        visor = {q for group in _touching(eyes, corners=False) if crosses(group) for q in group}
        middle = [group for group in _touching(marks - (eyes if not visor else set()), corners=False) if crosses(group)]
        return middle, [group for group in _touching(marks.difference(*middle), corners=False) if _middle(group) < center]

    def face(self):
        """One eye, with skin between it and the edge. A nose, a beak or a snout breaks the edge."""
        rows = {y: xs for y, xs in (self.head if self.host == "H" else self.trunk).items() if self.brow <= y <= self.chin} if self.host else {}
        if not rows:
            return
        figure, eyes = self.figure, self.figure.of("E")
        widest = max(rows.values(), key=lambda xs: xs[-1] - xs[0])
        pairs = _touching(eyes)
        center = _middle(eyes) if len(pairs) > 1 else (widest[0] + widest[-1]) / 2  # a head that already turns a little has its face off its middle
        middle, beside = self.features(rows, center)
        sockets = {figure.cells[q] for q in eyes.union(*(group for group in beside if group & eyes))}
        nose = set()
        for group in middle:
            core = {q for q in group if abs(q[0] - center) < 1}
            sticks = not core & eyes and any(figure.parts[q] == "F" for q in core) and not {figure.cells[q] for q in core} <= sockets
            snout = self.muzzle(group, eyes) if not group & eyes else set()
            for y in snout & rows.keys():
                self.paint({(rows[y][-1] + i, y): self.cells[rows[y][-1], y] for i in range(1, SNOUT + 1)}, "H")
            whole = not core & eyes and not sticks and not snout  # a mouth of one pixel on the edge is lost in the outline
            near = {(x, y) for x, y in group if x <= center + whole}
            for y in {y for _, y in near}:
                last, tip = max(x for x, row in near if row == y), rows[y][-1] + (SNOUT if y in snout else 0)
                self.moved({(x, row) for x, row in near if row == y}, tip - last)
                nose |= {(x + tip - last, y) for x, row in near if row == y}
                if sticks and not snout:
                    size = sum(1 for _, row in group if row == y) // 2
                    self.paint({(tip + i, y): figure.cells[last, y] for i in range(1, size + 1)}, figure.parts[last, y])
        for group in beside:
            step = min(widest[-1] - int(center), *(rows[y][-1] - 1 - max(x for x, row in group if row == y) for _, y in group))
            self.moved(group, step - bool({(x + step + 1, y) for x, y in group} & nose))

    def legs(self):
        near, far = self.figure.of("l"), self.figure.of("r")
        if near and far and _middle(near) > _middle(far):
            near, far = far, near
        gap = min(far)[0] - max(near)[0] - 1 if near and far else 0
        self.paint({(x - (gap > 1), y): self.figure.darker(self.figure.cells[x, y]) for x, y in far}, "r")
        self.paint({(x + (gap > 2), y): self.figure.cells[x, y] for x, y in near}, "l")

    def loose(self):
        """A cape, a tail or a plume trails behind; two ears come together."""
        for joint, middle in (("C", self.body), ("P", _middle(self.front.of("H") or self.front.cells))):
            groups = _touching(self.figure.of(joint))
            for group in groups:
                side = _middle(group) - middle
                twin = any(abs(_middle(other) - middle + side) <= 1 for other in groups if other is not group)
                if joint == "C" and twin and side > 0:
                    continue
                if side > 1 and not twin:
                    self.paint({(round(2 * middle - x), y): self.figure.cells[x, y] for x, y in group}, joint)
                else:
                    self.moved(group, round(-.4 * side) if joint == "P" and twin else (self.lost + 1) // 2)

    def arms(self):
        self.moved(self.figure.of("RW"), -(self.lost // 2))
        arm = self.figure.of("LS")
        if arm:
            step = round(self.body - (1.5 if max(arm)[0] - min(arm)[0] + 1 >= WIDE else .5) - _middle(arm))
            under = {self.front.said[self.cells[q]][0] for q in ((x + step, y) for x, y in arm) if self.parts.get(q) in ("T", "K")}
            self.moved(arm, step, lambda letter: self.figure.darker(letter) if self.figure.said[letter][0] in under else letter)

    def wing(self, near):
        """Both wings go back: the near one covers the back of the body up to the face, and a darker edge of the far one shows over it."""
        wing, back = self.figure.of("A"), self.front.of("TKH")
        if not wing or not back:
            return
        left, right = min(back)[0], max(back)[0]
        step = round(left + (right - left) / 4 - max(wing)[0])
        if near:
            face = min((x for (x, _), joint in self.parts.items() if joint in FACE), default=self.figure.wide)
            self.moved({(x, y) for x, y in wing if x + step < face}, step)
        else:
            self.paint({(x + step + 2, y - 1): self.figure.darker(self.figure.cells[x, y]) for x, y in wing if y}, "B")


def guess_profile_rows(rows, joints, letters):
    """{"rows", "joints"} of a typed figure that looks to the right, and a "map" with the tones it adds."""
    side = _Side(rows, joints, letters)
    wide, tall, new = side.figure.wide, side.figure.tall, side.figure.new
    return {**({"map": new} if new else {}), "rows": layout(side.cells, wide, tall), "joints": layout(side.parts, wide, tall)}
