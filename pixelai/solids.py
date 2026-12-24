"""Expand a ``prism`` part into lit planes: front, top and sides with edge lights.

Books, ingots, crates, cheese, coins, radios and anvils are one outline pushed
back in depth. Painting that shape by hand takes a dozen parts whose values must
agree with each other, and a wrong value there is what makes an object look flat.
"""

from __future__ import annotations

import math

SHINY = ("metal", "gloss")
CARRIED = ("color", "finish", "texture", "note")


def _clockwise(points):
    """Screen order (y down) with the interior on the right of every edge."""
    area = sum(ax * by - bx * ay for (ax, ay), (bx, by) in zip(points, [*points[1:], points[0]]))
    return points if area > 0 else points[::-1]


def _toward(a, b, share):
    return [a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share]


def _sweep(edges, dx, dy):
    """A box around every quad swept by ``edges``; the ``on`` mask trims it to the plane."""
    xs = [x + k * dx for edge in edges for x, _ in edge for k in (0, 1)]
    ys = [y + k * dy for edge in edges for _, y in edge for k in (0, 1)]
    return [[min(xs) - 1, min(ys) - 1], [max(xs) + 1, min(ys) - 1], [max(xs) + 1, max(ys) + 1], [min(xs) - 1, max(ys) + 1]]


def _runs(edges):
    """Group edges that follow each other around the outline."""
    runs = []
    for edge in edges:
        if runs and runs[-1][-1][1] is edge[0]:
            runs[-1].append(edge)
        else:
            runs.append([edge])
    if len(runs) > 1 and runs[-1][-1][1] is runs[0][0][0]:
        runs[0] = runs.pop() + runs[0]
    return runs


def _face_name(nx, ny, turn):
    """Name a plane by where it looks on screen, after the item is rotated."""
    c, s = math.cos(turn), math.sin(turn)
    sx, sy = nx * c - ny * s, nx * s + ny * c
    # Light comes from the upper left and more from above: 'top' catches it, 'side' loses it.
    return "top" if 0.5 * sx + 0.866 * sy < -0.2 else "side"


def expand_prism(part, points, angle=0.0):
    """Ordinary ``shaded_parts`` parts for one prism, back to front.

    Planes get the ids ``ID.top``, ``ID.side`` and ``ID.front`` for later ``on`` marks.
    """
    name = part.get("id") or "prism"
    front = _clockwise([[float(x), float(y)] for x, y in points])
    dx, dy = (float(v) for v in part["depth"])
    base = {key: part[key] for key in CARRIED if key in part}
    shiny = part.get("finish", "satin") in SHINY
    turn = math.radians(angle)
    planes: dict[str, list] = {"top": [], "side": []}
    for a, b in zip(front, [*front[1:], front[0]]):
        length = math.dist(a, b)
        if length < 1e-6:
            continue
        nx, ny = (b[1] - a[1]) / length, (a[0] - b[0]) / length
        if nx * dx + ny * dy > 1e-6:
            planes[_face_name(nx, ny, turn)].append((a, b))

    parts = []
    for kind, edges in planes.items():
        for index, run in enumerate(_runs(edges)):  # one polygon per bend-free run: no seams on curved rims
            rim = [run[0][0], *(b for _, b in run)]
            quad = rim + [[x + dx, y + dy] for x, y in reversed(rim)]
            parts.append({**base, "shape": "polygon", "points": quad, "form": "flat", "cast": False,
                          "id": f"{name}.{kind}", "group": [name], "joins": index > 0})
    lit, dark = planes["top"], planes["side"]
    def mark(face, quad, tone, **more):
        parts.append({"shape": "polygon", "points": quad, "tone": tone, "on": f"{name}.{face}", **more})

    def line(face, a, b, tone, **more):
        parts.append({"shape": "stroke", "points": [a, b], "width": 1, "tone": tone, "on": f"{name}.{face}", **more})

    if lit:
        mark("top", _sweep(lit, dx, dy), 1)
        a, b = max(lit, key=lambda edge: math.dist(*edge))
        back_a, back_b = [a[0] + dx, a[1] + dy], [b[0] + dx, b[1] + dy]
        if math.dist(a, b) >= 8 and part.get("finish", "satin") != "matte" and "texture" not in part:
            # A slanted reflection breaks the plane into clusters; polished surfaces show a wide one.
            near, far = (0.3, 0.62) if shiny else (0.12, 0.3)
            mark("top", [_toward(a, b, near), _toward(a, b, far), _toward(back_a, back_b, far + 0.1), _toward(back_a, back_b, near + 0.1)], 1)
    if dark:
        mark("side", _sweep(dark, dx, dy), -1)
    for a, b in dark:
        low, high = (a, b) if a[1] > b[1] else (b, a)
        low_back, high_back = [low[0] + dx, low[1] + dy], [high[0] + dx, high[1] + dy]
        if len(dark) == 1:  # the far lower corner is the darkest place of the solid
            mark("side", [_toward(low_back, high_back, 0.65), low_back, low, _toward(low, high, 0.12)], -1)
    # Painted after the marks of the other planes, which would otherwise spill over its edge pixels.
    parts.append({**base, "shape": "polygon", "points": front, "form": "flat", "cast": False,
                  "id": f"{name}.front", "group": [name], "color": part.get("front", part["color"])})
    left, right = min(x for x, _ in front), max(x for x, _ in front)
    bottom, top = max(y for _, y in front), min(y for _, y in front)
    if bottom - top >= 5:  # light falls off toward the ground, on a slant so it is not a stripe
        tall = bottom - top
        mark("front", [[left - 1, bottom - 0.18 * tall], [right + 1, bottom - 0.42 * tall], [right + 1, bottom + 1], [left - 1, bottom + 1]], -1)
    for a, b in lit:  # the worn edge between top and front catches the most light
        length = math.dist(a, b)
        if length >= 2:  # tiny edges of a curved rim would leave sparks
            ix, iy = 0.5 * (a[1] - b[1]) / length, 0.5 * (b[0] - a[0]) / length  # half a unit inside the front
            line("front", [a[0] + ix, a[1] + iy], [b[0] + ix, b[1] + iy], 1 if part.get("finish") == "matte" else 2)
    return parts
