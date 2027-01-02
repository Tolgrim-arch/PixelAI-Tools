"""Pose a 16x16 figure: the same typed rows, moved part by part in whole pixels.

A second grid, ``joints``, says which part each pixel belongs to. A pose then moves
parts, never the whole drawing: hands travel far, the head little, planted feet not at
all. Nothing is resampled. Arms are redrawn as short lines from shoulder to hand,
weapons turn in steps of 45 degrees and a squashed body loses its plainest rows.
"""

from __future__ import annotations

from collections import Counter
import math

from pixelai.acting import FACING, advance

SIDES = ((0, 1), (1, 0), (-1, 0), (0, -1))
AROUND = tuple((a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b)
JOINTS = {
    "H": "head with its hat, hair or helmet", "E": "eyes", "M": "mouth", "F": "other marks of the face", "P": "loose on the head: plume, ears, tip of the hat",
    "T": "body", "L": "arm on the left of the picture", "R": "arm on the right", "S": "what the left hand carries", "W": "what the right hand carries",
    "l": "left leg", "r": "right leg", "K": "hem of a robe, which stays on the ground", "C": "loose on the body: cape, tail, scarf, tentacles",
    "A": "left wing", "B": "right wing",
}
INK = "ink"  # a pixel that separates two parts takes the dark line of its material
LYING = 0.75  # height over length of somebody on the ground: a body is thinner than it is wide


def nearest(value):
    return math.floor(value + .5)


def into_the_cell(columns, width):
    """How far a still moves sideways to show its whole drawing, line included. The frames of an act stay: their body marks the place of the character."""
    low, high = min(columns) - 1, max(columns) + 1
    return max(0, -low) or min(0, width - 1 - high)


def line(start, end):
    (x0, y0), (x1, y1) = start, end
    count = max(abs(x1 - x0), abs(y1 - y0))
    return [(nearest(x0 + (x1 - x0) * i / count), nearest(y0 + (y1 - y0) * i / count)) for i in range(count + 1)] if count else [start]


def check_joints(rows, joints):
    if not isinstance(joints, list) or len(joints) != len(rows) or any(not isinstance(one, str) or len(one) != len(row) for one, row in zip(joints, rows)):
        raise ValueError(f"pixel_figure 'joints' must have the shape of 'rows': {len(rows)} strings of {len(rows[0])} letters")
    for r, (row, parts) in enumerate(zip(rows, joints)):
        for c, (letter, part) in enumerate(zip(row, parts)):
            if (letter == ".") != (part == "."):
                raise ValueError(f"pixel_figure 'joints' row {r} column {c}: rows has {letter!r} and joints has {part!r}. Both grids are empty in the same places")
            if part != "." and part not in JOINTS:
                raise ValueError(f"pixel_figure 'joints' row {r} uses {part!r}. Letters: " + ", ".join(f"{k} {v}" for k, v in JOINTS.items()))


def _darker(value, steps=1):
    letter, step = value
    return value if step == INK else (letter, step - steps)


def over_the_edge(pose, planted):
    """Parts that may go lower than the ground line: a blow toward the viewer lands in front of the feet.

    A pose asks for it by pointing the weapon down or by reaching two pixels lower. A staff that stands stays where it stands.
    """
    if pose.get("view") != "down" or pose.get("lie"):
        return ""
    turn = nearest(pose.get("aim", 0) / 45) % 8
    if not 3 <= turn <= 5 and all(pose.get(key, (0, 0))[0] == "over" or pose.get(key, (0, 0))[1] < 2 for key in ("hand", "off")):
        return ""
    return "RLS" if planted and not turn else "RLSW"


def pounds_with_both(pose, armed, left, right, slack=1):
    """On a map two fists that come down together raise the dust between them; from the side the near one hides the other."""
    return pose.get("view") in FACING and not armed and abs(left - right) <= slack


def lit_end(points, glowing, hand, aim):
    """Where a staff shines: the middle of what glows on it, else the end it points with. The butt can be further from the body than the orb."""
    if glowing:
        xs, ys = [x for x, _ in glowing], [y for _, y in glowing]
        return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    angle = math.radians(aim)
    return max(points, key=lambda q: -(q[0] - hand[0]) * math.sin(angle) - (q[1] - hand[1]) * math.cos(angle), default=hand)


def far_leg(leg, pose):
    """Tones that a leg darkens. From the side it is always the same one; on a map it is the one that is lifted, or both steps look the same."""
    if pose.get("view") in ("down", "up"):
        return int(pose.get({"r": "front", "l": "back"}[leg], (0, 0))[1] < 0)
    return int(pose.get("far", 0)) if leg == "r" else 0


def _groups(cells, near=AROUND):
    """Connected groups of pixels, in reading order."""
    left, out = set(cells), []
    for start in sorted(cells, key=lambda q: (q[1], q[0])):
        if start not in left:
            continue
        group, queue = set(), [start]
        left.discard(start)
        while queue:
            x, y = queue.pop()
            group.add((x, y))
            for a, b in near:
                if (x + a, y + b) in left:
                    left.discard((x + a, y + b))
                    queue.append((x + a, y + b))
        out.append(group)
    return out


def _beside_skin(eye, host, wish=0):
    """How far an eye goes. On the edge of the face it would melt into the outline, so it stops with skin on both sides."""
    if max(x for x, _ in eye) - min(x for x, _ in eye) > 1:  # a visor, not a dot
        return wish
    seen = [s for s in range(-4, 5) if all((x + s + d, y) in host for x, y in eye for d in (-1, 0, 1))]
    return min(seen, key=lambda s: abs(s - wish), default=wish)


class Carried:
    """A weapon or tool typed pointing up. ``turned`` returns its pixels around the hand."""

    def __init__(self, cells, hand, glowing=()):
        self.cells = {(x - hand[0], y - hand[1]): value for (x, y), value in cells.items()}
        levels = {}
        for (dx, dy), value in self.cells.items():
            levels.setdefault(-dy, {})[dx] = value
        self.levels = levels
        count = Counter(dx for dx, _ in self.cells)
        self.axis = max(count, key=lambda dx: (count[dx], -abs(dx))) if count else 0
        widths = [max(row) - min(row) + 1 for row in levels.values()]
        # fists and shields keep their drawing; only long things turn
        self.long = len(levels) >= 4 and len(levels) >= 1.5 * max(widths)
        glow = {q for q, value in self.cells.items() if value[0] in glowing}
        top = {}
        for level in sorted(levels, reverse=True):
            if max(levels[level]) - min(levels[level]) < 2:
                break
            top.update({(dx, -level): value for dx, value in levels[level].items()})
        # an orb or a hammer head is a shape of its own: a diagonal copy of it would be noise
        self.head = {q: self.cells[q] for q in glow} if glow else top if len({q[1] for q in top}) > 1 else {}
        self.orb = bool(glow)

    def turned(self, degrees):
        turn = nearest(degrees / 45) % 8
        if not turn or not self.long:
            return dict(self.cells)
        shaft = {q: value for q, value in self.cells.items() if q not in self.head}
        out = self._slanted(shaft) if turn % 2 else shaft
        for _ in range(turn // 2):
            out = {(y, -x): value for (x, y), value in out.items()}
        if self.head:
            xs, ys = [q[0] for q in self.head], [q[1] for q in self.head]
            cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
            angle = math.radians(turn * 45)
            reach = -cy * (.98 if turn % 2 else 1)
            tx, ty = -math.sin(angle) * reach, -math.cos(angle) * reach
            block = {(x - cx, y - cy): value for (x, y), value in self.head.items()}
            if not self.orb and not turn % 2:
                for _ in range(turn // 2):
                    block = {(y, -x): value for (x, y), value in block.items()}
            out.update({(nearest(tx + x), nearest(ty + y)): value for (x, y), value in block.items()})
        return out

    def _slanted(self, cells):
        """45 degrees counterclockwise: up becomes up and left."""
        levels = {}
        for (dx, dy), value in cells.items():
            levels.setdefault(-dy, {})[dx] = value
        keep = sorted(levels)
        want = max(2, nearest(len(keep) * .74))  # a diagonal step is 1.41 long
        while len(keep) > want:
            plain = [i for i in range(1, len(keep) - 1) if keep[i] != 0 and len(levels[keep[i]]) == 1 and levels[keep[i]] == levels[keep[i - 1]]]
            if not plain:
                break
            keep.pop(plain[len(plain) // 2])
        zero = min(range(len(keep)), key=lambda i: abs(keep[i]))
        out = {}
        for i, level in enumerate(keep):
            step = i - zero
            for dx, value in levels[level].items():
                out[-step + dx - self.axis + self.axis, -step - dx + self.axis] = value
        for i, level in enumerate(keep):  # a darker second pixel closes the staircase, or the blade reads as dots
            if len(levels[level]) == 1:
                (dx, value), = levels[level].items()
                out.setdefault((-(i - zero) + dx + 1, -(i - zero) - dx + self.axis), _darker(value))
        return out


class Actor:
    """The parts of one typed figure, ready to be posed. Pixels are ``(letter, steps lighter or darker)``.

    ``seen`` is "back" when that is what the rows show: what the figure holds is on the far side of its body, and its cape, wings and
    plume are on this one. In "profile" the face already is where it looks, and the left arm is the near one, over everything else.
    """

    def __init__(self, rows, joints, steps=None, glowing=(), lid=None, seen=None):
        check_joints(rows, joints)
        self.steps, self.lid, self.glowing, self.seen = steps or {}, lid, set(glowing), seen
        self.parts = {}
        for y, (row, names) in enumerate(zip(rows, joints)):
            for x, (letter, part) in enumerate(zip(row, names)):
                if letter != ".":
                    self.parts.setdefault(part, {})[x, y] = letter, 0
        self.floor = len(rows) - 1
        part = self.part
        self.face = {**part("F"), **part("M"), **part("E")}
        touching = Counter(name for x, y in self.face for a, b in SIDES for name in "HT" if (x + a, y + b) in part(name))
        self.face_on = max("HT", key=lambda name: touching[name]) if touching else "H" if part("H") else "T"
        body = "TKLS" if seen == "profile" else "T"  # from the side the near arm and its shield hide part of the body, and its middle is still the middle
        trunk = {q for name in body for q in part(name)} or part("H") or {q for one in self.parts.values() for q in one}
        xs = [x for x, _ in trunk]
        self.axis = (min(xs) + max(xs)) / 2
        solid = [q for name in "HTE" for q in part(name)] or list(trunk)
        self.top = min(y for _, y in solid)
        self.right = max(x for x, _ in solid)
        self.torso = self._under("T", "HEMFPLRSW")
        self.skull = self._under("H", "EMFPW")
        self.arms = {name: self._arm(name, other) for name, other in (("L", "S"), ("R", "W"))}
        feet = {name: [x for x, y in part(name) if y == max(b for _, b in part(name))] for name in "lr" if part(name)}
        self.feet = {name: (min(xs) + max(xs)) / 2 - self.axis for name, xs in feet.items()}
        self.stands = sum(self.feet.values()) / 2 if seen == "profile" and len(self.feet) == 2 else 0  # steps go around the place where the legs were drawn
        self.items = {name: Carried(part(name), self.arms[arm][1], glowing) for name, arm in (("S", "L"), ("W", "R"))}
        self.planted = bool(part("W")) and max(y for _, y in part("W")) == self.floor

    def part(self, name):
        return self.parts.get(name, {})

    def _under(self, name, covers):
        """A part continues under whatever is drawn on top of it, so moving the cover never opens a hole."""
        cells = dict(self.part(name))
        over = {q for one in covers for q in self.part(one)}
        for y in sorted({y for _, y in cells}):
            xs = sorted(x for x, r in self.part(name) if r == y)
            for x in range(xs[0], xs[-1]):
                if (x, y) not in cells and (x, y) in over:
                    cells[x, y] = self.part(name)[min(xs, key=lambda c: abs(c - x)), y]
        if name == self.face_on:
            for x, y in sorted(self.face):  # a row that is all face takes the tone of the row above
                if (x, y) not in cells:
                    near = [cells[x + a, y + b] for a, b in SIDES if (x + a, y + b) in cells]
                    cells[x, y] = near[0] if near else next(iter(cells.values()), self.face[x, y])
        return cells

    def _arm(self, name, item):
        """Shoulder and hand of an arm; the hand is the pixel that touches what it carries."""
        cells = self.part(name)
        carried = self.part(item)
        if not cells:
            if not carried:
                return (0, 0), (0, 0)
            hand = min(carried, key=lambda q: (abs(q[0] - self.axis), -q[1]))
            return hand, hand
        body = {**self.part("T"), **self.part("H"), **self.part("K")}
        joined = [q for q in cells if any((q[0] + a, q[1] + b) in body for a, b in SIDES)] or list(cells)
        shoulder = min(joined, key=lambda q: (q[1], abs(q[0] - self.axis)))
        touching = [q for q in cells if any((q[0] + a, q[1] + b) in carried for a, b in AROUND)] or list(cells)
        return shoulder, max(touching, key=lambda q: (abs(q[0] - shoulder[0]) + abs(q[1] - shoulder[1]), q[1]))

    # -- parts under a pose ------------------------------------------------------------------------------------------

    def _limb(self, name, hips, foot, darker=0):
        """A leg between a hip that moves and a foot that has its own place: it shortens or stretches by whole rows."""
        cells = self.part(name)
        if not cells:
            return {}
        top, low = min(y for _, y in cells), max(y for _, y in cells)
        count = low - top + 1
        tall = max(1, count - hips[1] + foot[1])
        out = {}
        for j in range(tall):
            source = low if j == tall - 1 else top + min(j, max(0, count - 2))
            dx = nearest(hips[0] + (foot[0] - hips[0]) * (j / (tall - 1) if tall > 1 else 1))
            for (x, y), value in cells.items():
                if y == source:
                    out[x + dx, low + foot[1] - (tall - 1 - j)] = _darker(value, darker)
        return out

    def _reach(self, name, shift, hand):
        """Pixels of an arm whose hand moved, and the new place of the hand."""
        cells, (shoulder, rest) = self.part(name), self.arms[name]
        end = rest[0] + shift[0] + hand[0], rest[1] + shift[1] + hand[1]
        if not cells or hand == (0, 0):
            return {(x + shift[0], y + shift[1]): value for (x, y), value in cells.items()}, end
        start = shoulder[0] + shift[0], shoulder[1] + shift[1]
        path = line(start, end)
        sleeve, out = cells[shoulder], {}
        if len(cells) == 1:  # only the hand shows: the sleeve is made of what the body wears
            wear = {q: value for part in "TKH" for q, value in self.part(part).items() if value[0] not in self.glowing}
            sleeve = wear[min(wear, key=lambda q: (abs(q[0] - shoulder[0]) + abs(q[1] - shoulder[1]), q))] if wear else sleeve
        if len(cells) >= 4 and len(path) > 1:  # a thick arm keeps its thickness, away from the face
            steep = abs(end[1] - start[1]) > abs(end[0] - start[0])
            side = (-1 if name == "L" else 1, 0) if steep else (0, 1)
            for x, y in path:
                out[x + side[0], y + side[1]] = _darker(sleeve)
        out.update(dict.fromkeys(path, sleeve))
        out[end] = cells[rest]
        if (rest[0], rest[1] - 1) in cells and cells[rest[0], rest[1] - 1] == cells[rest]:
            out[end[0], end[1] - 1] = cells[rest]
        return out, end

    def _trail(self, name, shift, lag, wave, phase):
        """Loose parts are tied at the root and late at the tip."""
        cells = self.part(name)
        if not cells:
            return {}
        solid = {q for one in "HTEMF" for q in self.part(one)}
        far, queue = {}, [(q, 0) for q in sorted(cells) if any((q[0] + a, q[1] + b) in solid for a, b in SIDES)] or [(q, 0) for q in sorted(cells)]
        while queue:
            q, steps = queue.pop(0)
            if q in far:
                continue
            far[q] = steps
            queue += [((q[0] + a, q[1] + b), steps + 1) for a, b in AROUND if (q[0] + a, q[1] + b) in cells and (q[0] + a, q[1] + b) not in far]
        reach = max(far.values()) or 1
        placed = {}
        for q in cells:
            share = far.get(q, reach) / reach
            sway = wave * math.sin(phase - share * 2.4) * share
            placed[q] = q[0] + shift[0] + nearest(lag[0] * share + sway), q[1] + shift[1] + nearest(lag[1] * share)
        out = {}
        for q, value in cells.items():  # what was joined stays joined
            for a, b in SIDES:
                near = q[0] + a, q[1] + b
                if near in placed:
                    out.update(dict.fromkeys(line(placed[q], placed[near])[1:-1], value))
        out.update({placed[q]: value for q, value in cells.items()})
        return out

    def _wing(self, name, shift, beat):
        cells = self.part(name)
        if not cells:
            return {}
        xs = [x for x, _ in cells]
        root, wide = (max(xs), max(xs) - min(xs) + 1) if name == "A" else (min(xs), max(xs) - min(xs) + 1)
        return {(x + shift[0], y + shift[1] - nearest(beat * (abs(x - root) + .5) / wide)): value for (x, y), value in cells.items()}

    def _features(self, pose, shift):
        """Eyes, mouth and marks slide over the head: two pixels turn a front view into a character that looks somewhere."""
        look, host = 0 if self.seen == "profile" else int(pose.get("look", 0)), self.skull if self.face_on == "H" else self.torso
        cells = dict(self.face)
        shut = pose.get("eyes") == "shut"
        if not cells:
            return []
        if shut and self.lid:  # one big eye closes with a lid of its own
            whole = {**self.part("F"), **self.part("E")}
            ys = [y for _, y in whole]
            middle = nearest((min(ys) + max(ys)) / 2 + .25)
            cells.update({q: (self.lid, INK if q[1] == middle else 1 if q[1] == min(ys) else 0) for q in whole})
        elif shut:
            for group in _groups(self.part("E")):
                eyelid = {q: value for q, value in {**host, **self.face}.items() if q not in self.part("E")}
                around = Counter(eyelid[q] for x, y in group for a, b in SIDES if (q := (x + a, y + b)) in eyelid)
                skin = around.most_common(1)[0][0] if around else next(iter(host.values()))
                for q in group:
                    cells[q] = skin
                ys = [y for _, y in group]
                lid = nearest((min(ys) + max(ys)) / 2 + .25)
                for x, y in group:
                    if y == lid:
                        cells[x, y] = (skin[0], INK)
        if pose.get("mouth") == "open":
            for x, y in list(self.part("M")):
                for a, b in ((0, 1), (0, -1)):
                    if (x + a, y + b) in host and (x + a, y + b) not in self.part("E"):
                        cells[x + a, y + b] = self.part("M")[x, y]
        turned = {q: _beside_skin(eye, host, look) for eye in _groups(self.part("E")) if not any(self.part("E")[q][0] in self.glowing for q in eye) for q in eye}
        layers = {"F": {}, "E": {}}
        for (x, y), value in cells.items():
            across = turned.get((x, y), look)
            if (x + across, y) in host:
                layers["E" if (x, y) in self.part("E") else "F"][x + across + shift[0], y + shift[1]] = value
        return list(layers.items())

    def pose(self, pose):
        """Pixels as {(x, y): (letter, step)}, the part that owns each one, and where the hands ended."""
        def pair(key):
            value = pose.get(key, (0, 0))
            return nearest(value[0]), nearest(value[1])

        def foot(name, key, side):
            """A stride says where a foot is; without one the foot moves from where it stands."""
            dx, dy = pair(key)
            if "stride" in pose and name in self.feet:
                place = self.feet[name] - self.stands
                dx += nearest(pose["stride"][side] * min(2.2, max(1.5, abs(place))) - place)
            return dx, dy

        hips, lean, head = pair("hips"), pair("lean"), pair("head")
        body = hips[0] + lean[0], hips[1] + lean[1]
        skull = body[0] + head[0], body[1] + head[1]
        lag, wave, phase = pair("loose"), float(pose.get("wave", 0)), float(pose.get("phase", 0)) * math.tau
        y0, y1 = (min(y for _, y in self.torso), max(y for _, y in self.torso)) if self.torso else (0, 0)

        def bent(y):
            """A body that leans bends: the shoulders go the whole way and the hips stay."""
            return nearest(hips[0] + lean[0] * ((y1 - y) / (y1 - y0) if y1 > y0 else 1))

        trunk = {(x + bent(y), y + body[1]): value for (x, y), value in self.torso.items()}
        neck = {}
        for (x, y), value in self.torso.items():
            if (x, y - 1) in self.skull and (x, y - 1) not in self.torso:
                neck.update(dict.fromkeys(line((x + body[0], y + body[1]), (x + skull[0], y - 1 + skull[1])), value))
        hands = {}
        for name, key in (("L", "off"), ("R", "hand")):
            wanted = pose.get(key, (0, 0))
            if wanted and wanted[0] == "over":  # beside the top of the head, wherever this figure has its head
                rest, side = self.arms[name][1], 1 if name == "R" else -1
                edge = min((self.right - self.axis) + 1, (self.arms[name][0][0] - self.axis) * side + 3)
                wanted = nearest(self.axis + side * edge) + skull[0] - body[0] - rest[0] + int(wanted[1]), self.top + 1 + skull[1] - body[1] - rest[1] + int(wanted[2])
            hands[name] = self._reach(name, body, (nearest(wanted[0]), nearest(wanted[1])))
        carried, loose = {}, over_the_edge(pose, self.planted)
        for name, arm, aim in (("S", "L", pose.get("shield", 0)), ("W", "R", pose.get("aim", 0))):
            if pose.get("lie") or not self.part(name):
                carried[name] = {}
                continue
            end = hands[arm][1]
            cells = {(x + end[0], y + end[1]): value for (x, y), value in self.items[name].turned(aim).items()}
            # a staff stands on the ground and nothing goes below it, unless the blow comes toward the viewer
            sunk = 0 if name in loose else max(y for _, y in cells) - self.floor
            carried[name] = {(x, y - sunk): value for (x, y), value in cells.items()} if sunk > 0 else cells
        middle = sum(y for _, y in self.face) / max(1, len(self.face))
        face = self._features(pose, skull if self.face_on == "H" else (bent(middle), body[1]))
        crown = {(x + skull[0], y + skull[1]): value for (x, y), value in self.skull.items()}
        back = [("C", self._trail("C", body, lag, wave, phase)), ("A", self._wing("A", body, pose.get("wings", 0))), ("B", self._wing("B", body, pose.get("wings", 0)))]
        trunk = [("r", self._limb("r", hips, foot("r", "front", 0), far_leg("r", pose))), ("l", self._limb("l", hips, foot("l", "back", 1), far_leg("l", pose))),
                 ("K", self._limb("K", hips, pair("hem"))), ("T", neck), ("T", trunk)]
        plume = "P", self._trail("P", skull, lag, wave, phase)
        left, right, top = [("L", hands["L"][0]), ("S", carried["S"])], [("R", hands["R"][0]), ("W", carried["W"])], [plume, ("H", crown)]
        if self.seen == "back":
            layers = [*reversed(right), *reversed(left), *trunk, *back, *reversed(top), *face]
        else:
            on_head, aside = self.face_on == "H", self.seen == "profile"
            layers = [*back, *trunk, *(() if on_head else face), *(() if aside else left), *top, *(face if on_head else ()), *right, *(left if aside else ())]
        cells, owner, under = {}, {}, {}
        for name, layer in layers:
            for q, value in layer.items():
                if name in "FE" and q in cells:
                    under[q] = cells[q], owner[q]
                cells[q], owner[q] = value, name
        for name, layer in layers:  # feet and hem stay in sight when the body sinks onto them
            for q, value in layer.items() if name in "rlK" else ():
                if q[1] == max(y for _, y in layer) and owner[q] in "TH":
                    cells[q], owner[q] = value, name
        self._separate(cells, owner, self.seen == "back")
        if pose.get("squash"):
            cells, owner = squashed(cells, owner, nearest(pose["squash"]), under)
        if pose.get("lie"):
            cells, owner = self._lying(cells, owner)
        slide, air = nearest(advance(pose)[0]), nearest(pose.get("air", 0))
        # nothing goes through the ground: a body that sinks is cut there, and its line closes on it
        kept = {q for q in cells if q[1] - air <= self.floor or owner[q] in loose}
        cells, owner = ({(x + slide, y - air): one[x, y] for x, y in kept} for one in (cells, owner))
        end, item = hands["R"][1], carried["W"]
        chest = nearest(self.axis) + body[0] + 1, end[1] - 1
        tip = max(item, key=lambda q: math.hypot(q[0] - chest[0], q[1] - chest[1])) if item else end
        light = lit_end(item, [q for q, (letter, _) in item.items() if letter in self.glowing], end, pose.get("aim", 0))
        low = max((y for _, y in item), default=0)
        if pounds_with_both(pose, self.items["W"].long, hands["L"][1][1], hands["R"][1][1]):
            fall = nearest((hands["L"][1][0] + hands["R"][1][0]) / 2)
        else:
            fall = nearest(sum(x for x, _ in item) / len(item)) if low >= self.floor - 1 else nearest(self.axis) + body[0]
        return cells, owner, {"hand": (end[0] + slide, end[1] - air), "tip": (tip[0] + slide, tip[1] - air), "center": (chest[0] + slide, chest[1] - air), "light": (light[0] + slide, light[1] - air),
                              "fall": fall + slide, "floor": max(self.floor, low), "blade": bool(item) and self.items["W"].long}

    @staticmethod
    def _separate(cells, owner, behind=False):
        """An arm or a weapon that crosses the figure gets a dark line, or it melts into what is behind. The line falls on whichever is further."""
        seams = {}
        for name, family in (("S", "SL"), ("W", "WR"), ("L", "LST"), ("R", "RWT")):
            for q in [q for q, who in owner.items() if who == name]:
                for a, b in SIDES:
                    near = q[0] + a, q[1] + b
                    if near in owner and owner[near] not in family and owner[near] not in "EMF":
                        if behind and owner[near] not in "SWLR":
                            seams[q] = cells[near][0], INK
                        else:
                            seams[near] = cells[q][0], INK
        cells.update(seams)

    def _lying(self, cells, owner):
        """On its back with the head away from the blow. The figure is mirrored first if that keeps the light on top."""
        options = []
        for flip in (1, -1):
            turned = {(y, -flip * x): value for (x, y), value in cells.items()}
            ys = [y for _, y in turned]
            middle = (min(ys) + max(ys)) / 2
            light = sum((0 if step == INK else step + self.steps.get(letter, 0)) * (1 if y < middle else -1) for (_, y), (letter, step) in turned.items())
            options.append((light, flip))
        flip = max(options)[1]
        xs, ys = [y for _, y in cells], [-flip * x for x, _ in cells]
        dx, dy = nearest(self.axis - (min(xs) + max(xs)) / 2), self.floor - max(ys)
        down, who = ({(y + dx, -flip * x + dy): value for (x, y), value in one.items()} for one in (cells, owner))
        return squashed(down, who, max(0, max(ys) - min(ys) + 1 - nearest(LYING * (max(xs) - min(xs) + 1))), wider=False)


def _edge(cells, face, looks):
    """Column where a body ends, beside a face that is all on one side of it. A face in the middle has no side."""
    if looks not in ({1}, {-1}):
        return 0
    rows = {y for (_, y), value in face.items() if value[1] == "E"}
    return max(looks) * max((x * max(looks) for x, y in cells if y in rows), default=0)


def squashed(cells, owner, amount, under=None, wider=True):
    """Volume stays the same: rows that leave the height come back as width. The face keeps its shape.

    ``under`` is what the face covers, as ``{pixel: (value, part)}``: the body widens without it and then gets it back.
    """
    xs = [x for x, _ in cells]
    middle, half = (min(xs) + max(xs)) / 2, (max(xs) - min(xs)) / 2
    grid = {q: (cells[q], owner[q], (under or {}).get(q)) for q in cells}

    def difference(y):
        """What is lost if one row leaves: how unlike the next one it is, and above all the face."""
        first, second = ({q[0]: value[0] for q, value in grid.items() if q[1] == at} for at in (y, y + 1))
        return sum(first.get(k) != second.get(k) for k in set(first) | set(second)) + 40 * sum(1 for q, value in grid.items() if q[1] == y and value[1] in "EMF")

    def edit(axis, at, grow):
        """Repeat or remove one line; what lies beyond it (up, or outwards) moves."""
        out = {}
        for q, value in grid.items():
            if axis:
                beyond = q[1] < at
                moved = (q[0], q[1] - (1 if grow else -1)) if beyond else q
            else:
                beyond = (q[0] - middle) * (at - middle) > 0 and abs(q[0] - middle) > abs(at - middle)
                out_ward = 1 if at > middle else -1
                moved = (q[0] + (out_ward if grow else -out_ward), q[1]) if beyond else q
            if q[axis] == at:
                if grow:
                    out[q] = value
                    out[(q[0], q[1] - 1) if axis else (q[0] + (1 if at > middle else -1), q[1])] = value
                continue
            out[moved] = value
        return out

    used = []
    for _ in range(abs(amount)):
        ys = sorted({y for _, y in grid})
        choices = ys[2:-2] or ys[1:-1] or ys
        row = min(choices, key=lambda y: (difference(y) + (6 if any(abs(y - u) < 2 for u in used) else 0), -y))
        used.append(row)
        grid = edit(1, row, amount < 0)
    face = {q: value for q, value in grid.items() if value[1] in "EMF" and value[2]}
    grid.update({q: value[2] for q, value in face.items()})
    looks = {(x > middle) - (x < middle) for (x, _), value in face.items() if value[1] == "E"}
    edge = _edge(grid, face, looks)
    busy = Counter(x for x, _ in face)  # better the cheeks or the wings than the columns of the eyes
    spread = [round(half * (i + 1) / (abs(amount) + 1)) + (0 if (2 * middle) % 2 == 0 else .5) for i in range(abs(amount) if wider else 0)]
    for wanted in spread:
        options = [d for d in (wanted + k for k in (0, 1, -1, 2, -2)) if 1 <= d <= half - 1] or [wanted]
        best = min(options, key=lambda d: (busy[int(middle + d)] + busy[int(middle - d)], abs(d - wanted)))
        for side in (1, -1):
            grid = edit(0, int(middle + side * best), amount > 0)
    turned = _edge(grid, face, looks) - edge  # a face that looks to one side goes with that side of the body
    face = {(x + turned, y): value for (x, y), value in face.items()}
    eyes = {q: face.pop(q) for q in list(face) if face[q][1] == "E"}
    grid.update({q: value for q, value in face.items() if q in grid})
    for eye in _groups(eyes):
        slip = _beside_skin(eye, grid)
        grid.update({(x + slip, y): eyes[x, y] for x, y in eye if (x + slip, y) in grid})
    return {q: value[0] for q, value in grid.items()}, {q: value[1] for q, value in grid.items()}
