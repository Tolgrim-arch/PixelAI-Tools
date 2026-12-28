"""Marks that sell a blow: smears, claws, dust, light. Drawn at the size of the figure, one frame each.

They belong to the motion, not to the figure, so they carry no outline and few tones.
Every function returns ``{(x, y): (role, step)}``; the figure decides the color of a role.
Shapes are drawn again for each size: enlarging the pixels of the small one would mix two grids.
"""

from __future__ import annotations

import math

from pixelai.acting import FACING

SPAN = range(-48, 80)


def _disc(center, radius):
    cx, cy = center
    return {(x, y) for y in range(math.floor(cy - radius), math.ceil(cy + radius) + 1) for x in range(math.floor(cx - radius), math.ceil(cx + radius) + 1)
            if math.hypot(x - cx, y - cy) <= radius}


def _ray(center, degrees, start, end, wide):
    """A line that narrows to one pixel."""
    out, angle = set(), math.radians(degrees)
    steps = max(1, math.ceil((end - start) * 2))
    for i in range(steps + 1):
        share = i / steps
        far = start + (end - start) * share
        out |= {(round(x), round(y)) for x, y in _disc((round(center[0] + far * math.cos(angle)), round(center[1] - far * math.sin(angle))), max(.4, wide * (1 - share)))}
    return out


def _swept(angle, start, end):
    """Share of the way from ``start`` to ``end``, clockwise when it goes down and the other way when it goes up. None outside the sweep."""
    if start < end:
        return _swept(-angle, -start, -end)
    while angle > start:
        angle -= 360
    while angle <= start - 360:
        angle += 360
    share = (start - angle) / (start - end)
    return share if 0 <= share <= 1 else None


def arc(center, reach, start, end, thickness):
    """A crescent: a thread where the swing began, full width where the blade is now."""
    out = {}
    for y in SPAN:
        for x in SPAN:
            far = math.hypot(x - center[0], y - center[1])
            if far > reach + .4 or far < reach * .2:
                continue
            share = _swept(math.degrees(math.atan2(center[1] - y, x - center[0])), start, end)
            if share is None:
                continue
            width = reach * thickness * (.1 + .9 * share)
            if far >= reach - width:
                out[x, y] = ("edge", 2 if far > reach - width * .5 else 1)
    return out


def claws(center, reach, start, end, unit):
    """Three scratches, the middle one the longest."""
    out = {}
    for number, (gap, cut) in enumerate(((0, 14), (2.4 * unit, 0), (4.8 * unit, 20))):
        radius, first, last = reach - gap, start - cut, end + cut
        for step in range(200):
            share = step / 199
            angle = math.radians(first + (last - first) * share)
            x, y = round(center[0] + radius * math.cos(angle)), round(center[1] - radius * math.sin(angle))
            for thick in range(round(unit) if .25 < share < .85 else 1):
                out[x, y + thick] = ("edge", 2 if share > .3 or number == 1 else 1)
    return out


def streak(box, length, unit, way=0):
    """Speed lines behind a figure that rushes. Uneven lengths: equal ones look like stripes.

    ``way`` is 0 for a figure that goes to the right, 1 for one that comes down the screen and -1 for one that goes up it.
    """
    out = {}
    left, top, right, low = box
    for share, gap, long in ((.3, 2, .6), (.55, 3, 1), (.8, 2, .45)):
        for i in range(round(length * long)):
            along, tone = gap * unit + i, ("edge", 2 if i < length * long * .5 else 1)
            if way:
                out[round(left + (right - left) * share), round(top - along if way > 0 else low + along)] = tone
            else:
                out[round(left - gap * unit) - i, round(top + (low - top) * share)] = tone
    return out


def _specks(center, unit, places, step):
    return {q: ("glow", step) for dx, dy in places for q in _disc((round(center[0] + dx * unit), round(center[1] + dy * unit)), .6 * unit)}


def burst(tip, size, unit):
    if size == 1:  # specks fly in
        return _specks(tip, unit, ((-3, -1), (3, -2), (-2, 3), (2, 2), (0, -4)), 1)
    center = round(tip[0]), round(tip[1])
    if size == 2:  # a broken ring that leaves
        out = _specks(tip, unit, ((4, 0), (3, -3), (0, -4), (3, 3), (0, 4), (-3, -3), (5, -1)), 1)
        out.update({q: ("glow", 2) for q in _disc(center, .5 * unit)})
        return out
    out = {}  # everything at once
    for degrees, far in ((0, 5), (90, 4), (180, 3), (270, 3), (45, 3.6), (315, 3.6), (135, 3), (225, 2.4)):
        out.update({q: ("glow", 1 if far > 3 else 0) for q in _ray(center, degrees, 0, far * unit, .5 * unit)})
    out.update({q: ("glow", 2) for q in _disc(center, 1.1 * unit)})
    return out


def impact(x, floor, size, unit, wide=0):
    """Dust that leaves the point of contact along the ground. ``wide`` is how much further out it starts, past what would hide it."""
    puffs = ((-5.5, -.3, .8, 1), (5.5, -.3, .8, 1), (-4, 0, .6, 0), (4, 0, .6, 0), (-7, -3, .5, 1), (7, -3, .5, 1)) if size == 2 else ((-7, 0, .5, 0), (-8, -2, .5, 1), (7, 0, .5, 0), (8, -2, .5, 1))
    return {q: ("dust", step) for dx, dy, radius, step in puffs for q in _disc((round(x + dx * unit + math.copysign(wide, dx)), round(floor + dy * unit)), radius * unit)}


def ball(center, unit):
    cx, cy = round(center[0]), round(center[1])
    return {(px, py): ("ball", 1 if px - cx + py - cy < 0 else 0) for px, py in _disc((cx, cy), 1.45 if unit < 1.5 else 1.2 * unit)}


def glare(eye, size, length, unit, way=0):
    out = {}
    half = {3: 1.5, 2: .8, 1: 0}[size] * unit
    for i in range(round(length * unit)):
        if size == 1 and i % round(3 * unit) >= unit:
            continue
        for wide in range(-math.ceil(half), math.ceil(half) + 1):
            if abs(wide) <= half:
                spot = (round(eye[0]) + wide, round(eye[1]) + way * i) if way else (round(eye[0]) + i, round(eye[1]) + wide)
                out[spot] = ("glow", 2 if abs(wide) <= half * .5 else 1)
    return out


def marks(pose, places, unit):
    """(behind the figure, in front of it) for one pose. ``places`` says where hand, tip, center, light, eye, box and floor ended.

    Somebody who comes strikes between the body and the viewer. Somebody who leaves strikes on the far side, where the body hides it.
    """
    behind, front = {}, {}
    way = FACING.get(pose.get("view"), 0)
    hand, tip, center = places["hand"], places["tip"], places["center"]
    if pose.get("arc") or pose.get("claws"):
        reach = max(8 * unit, math.dist(tip, center) + (0 if places["blade"] else 2 * unit))
        if pose.get("arc"):
            behind.update(arc(center, reach, *pose["arc"]))
        else:
            front.update(claws(center, reach + 3 * unit, *pose["claws"], unit))
    if pose.get("streak"):
        behind.update(streak(places["box"], 7 * unit, unit, way))
    if pose.get("impact"):
        wide = max(0, places["box"][2] - places["fall"] - 3 * unit) if way else 0
        behind.update(impact(places["fall"], places["floor"], int(pose["impact"]), unit, wide))
    if pose.get("burst"):
        front.update(burst(places["light"], int(pose["burst"]), unit))
    if pose.get("ball"):
        front.update(ball((hand[0] + pose["ball"][0] * unit, hand[1] + pose["ball"][1] * unit), unit))
    if pose.get("glare"):
        left, top, right, _ = places["box"]
        eye = ((left + right) / 2, places["eye"][1] if way > 0 else top) if way else places["eye"]
        front.update(glare(eye, int(pose["glare"]), 12, unit, way))
    if way < 0:
        return {**behind, **front}, {}
    return behind, front


def over_ground(layer, last, view):
    """Marks without what is under the ground, whose row is ``last``. On a map the ground goes on in front of the feet, so what comes or leaves passes over it."""
    return layer if view in FACING else {(x, y): value for (x, y), value in layer.items() if y <= last}


def fading(cells, share):
    """Pixels that remain when a figure dissolves from the feet up: a ragged edge and a few loose specks, no blur."""
    if not cells or share <= 0:
        return cells
    ys = [y for _, y in cells]
    top, tall = min(ys), max(ys) - min(ys) + 1
    line = top + tall * (1 - share)
    return {(x, y): value for (x, y), value in cells.items()
            if y < line + (x * 5 % 7 - 3) * .7 or (y < line + tall * .22 and (x * 3 + y * 5) % 7 == 0)}


ROLES = {"edge": ("metal", "claw", "bone"), "glow": ("glow",), "dust": (), "ball": ("trim", "nose")}
_PLAIN = {"edge": "#dfe6f2", "glow": "#ffe08a", "dust": "#cdbfa6", "ball": "#e0b04a"}


def role_color(role, colors, acting=None):
    """The color of a mark: the figure's own metal, claws or light when it has them."""
    return (acting or {}).get("marks", {}).get(role) or next((name for name in ROLES[role] if name in colors), _PLAIN[role])
