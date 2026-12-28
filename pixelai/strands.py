"""Loops, and the seams that wrap around a strand: ropes, braids, wrapped grips, hoops, bandages, candy canes.

A rope is one thick line crossed by slanted seams at equal steps. Placed by hand those seams drift, pile up on the
curves and turn into noise, so the engine walks the line and lays them. Everything becomes ordinary strokes.
"""

from __future__ import annotations

import math

STEP, LEAN = 4.0, 0.6
_TURN = 48  # points of a whole loop


def loop_points(part):
    """The middle line of a loop. ``arc`` keeps a stretch of it in degrees: 0 is the right, 90 the bottom, 180 the left."""
    cx, cy, rx, ry = (float(part[key]) for key in ("cx", "cy", "rx", "ry"))
    start, end = part.get("arc", (0, 360))
    count = max(4, round(abs(end - start) / 360 * _TURN))
    turns = (math.radians(start + (end - start) * k / count) for k in range(count + 1))
    return [[cx + rx * math.cos(turn), cy + ry * math.sin(turn)] for turn in turns]


def loop_pace(part):
    """Length of each piece of a loop on the round thing it draws: its flattened sides hold as many seams as its front."""
    start, end = part.get("arc", (0, 360))
    return max(part["rx"], part["ry"]) * math.radians(end - start) / (len(loop_points(part)) - 1)


def as_stroke(part):
    """A loop as the stroke that draws it."""
    return {**{key: value for key, value in part.items() if key not in ("cx", "cy", "rx", "ry", "arc")}, "shape": "stroke", "points": loop_points(part)}


def _walk(points, widths, pace=None):
    """Length of the line, and a function that gives the place, the direction and the width at a distance from its start.

    ``pace`` is the true length of every piece when the drawing shortens some: the steps around a hoop seen at an angle.
    """
    pieces, total = [], 0.0
    for (a, b), pair in zip(zip(points, points[1:]), zip(widths, widths[1:])):
        length = pace or math.dist(a, b)
        if length > 1e-9:
            pieces.append((total, length, a, b, pair))
            total += length

    def at(distance):
        begin, length, a, b, (first, last) = next(piece for piece in reversed(pieces) if piece[0] <= distance)
        share = (distance - begin) / length
        drawn = math.dist(a, b) or 1.0
        return ([a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share],
                ((b[0] - a[0]) / drawn, (b[1] - a[1]) / drawn), first + (last - first) * share)
    return total, at


def expand_wrap(part, points, widths, pace=None, mirror=False):
    """Seams across the line of an earlier stroke or loop, at equal distances and all leaning the same way. They follow its mirror copy."""
    total, at = _walk(points, widths, pace)
    low, high = part.get("span", (0.0, 1.0))
    low, high = low * total, high * total
    count = max(1, round((high - low) / float(part.get("step", STEP))))
    mark = {"mirror": mirror, **{key: value for key, value in part.items() if key not in ("of", "step", "lean", "span", "id")}}
    if "color" in mark:
        mark = {"form": "flat", "cast": False, **mark}
    lean = float(part.get("lean", LEAN))
    for index in range(count):
        (x, y), (ux, uy), width = at(low + (high - low) * (index + 0.5) / count)
        half = width / 2
        across, along = (-uy * half, ux * half), (ux * half * lean, uy * half * lean)
        yield {**mark, "shape": "stroke", "width": part.get("width", 1), "on": part.get("on", part["of"]),
               "points": [[x - across[0] - along[0], y - across[1] - along[1]], [x + across[0] + along[0], y + across[1] + along[1]]]}


def check_strand(part, lines):
    """Say what is wrong with a loop or a wrap, or with a field that only they take. ``lines`` are the ids of earlier strokes and loops."""
    shape = part["shape"]
    for owner, fields in (("loop", {"arc"}), ("wrap", {"step", "lean"})):
        if shape != owner and (extra := sorted(fields & part.keys())):
            raise ValueError(f"{', '.join(extra)} needs a {owner}")
    if shape == "loop":
        start, end = part.get("arc", (0, 360))
        if min(part["rx"], part["ry"]) <= 0 or not 0 < end - start <= 360:
            raise ValueError("a loop needs rx and ry above 0, and arc as [from, to] in degrees, such as [180, 360] for its upper half")
    if shape == "wrap":
        low, high = part.get("span", (0, 1))
        if part["of"] not in lines:
            raise ValueError(f"a wrap goes around an earlier stroke or loop with an id; of names {part['of']!r}")
        if part.get("cut") or part.get("step", STEP) <= 0 or not 0 <= low < high <= 1:
            raise ValueError("a wrap needs a tone or a color, step above 0 and span as [from, to] along the line, from 0 to 1")
