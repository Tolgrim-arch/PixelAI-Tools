"""Expand solids into lit planes: a ``prism`` (front, top and sides) and a ``drum`` (body and round end).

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


LIGHT = (-0.5, -0.866)
DRUM_CARRIED = ("color", "finish", "texture", "material", "seed", "facets", "vein", "detail", "note", "mirror")
OPEN = 0.36  # how round the visible end looks: 0 from the side, 1 from straight above
_ARC = 24


class Drum:
    """A round solid between two points: can, jar, barrel, log, tower, pot. ``at`` runs from the foot (0) to the visible end (1)."""

    def __init__(self, part):
        (fx, fy), (tx, ty) = ((float(v) for v in part[key]) for key in ("foot", "top"))
        self.foot, self.length = (fx, fy), math.dist((fx, fy), (tx, ty))
        self.u = ((tx - fx) / self.length, (ty - fy) / self.length)
        self.v = (-self.u[1], self.u[0])
        raw = part["r"]
        self.ends = (float(raw), float(raw)) if isinstance(raw, (int, float)) else (float(raw[0]), float(raw[1]))
        self.belly, self.open = float(part.get("belly", 0)), float(part.get("open", OPEN))
        self.axis = [[fx, fy], [tx, ty]]

    def radius(self, at):
        return self.ends[0] + (self.ends[1] - self.ends[0]) * at + self.belly * 4 * at * (1 - at)

    def point(self, at, across, bow):
        """``across`` is -1 to 1 between the two sides; ``bow`` is 1 on the near half of the ring and -1 on the far one."""
        r = self.radius(max(0.0, min(1.0, at)))
        along = self.length * at - bow * r * self.open * math.sqrt(max(0.0, 1 - across * across))
        return [self.foot[0] + self.u[0] * along + self.v[0] * r * across, self.foot[1] + self.u[1] * along + self.v[1] * r * across]

    def arc(self, at, start=-1.0, end=1.0, bow=1):
        first, last = math.asin(max(-1, start)), math.asin(min(1, end))
        return [self.point(at, math.sin(first + (last - first) * k / _ARC), bow) for k in range(_ARC + 1)]

    def side(self, across):
        return [self.point(k / 12, across, 1) for k in range(13)]

    def band(self, low, high, start=-1.0, end=1.0):
        return self.arc(low, start, end) + self.arc(high, start, end)[::-1]


def expand_drum(part):
    """Body, then the visible end. Their ids are ``ID.body`` and ``ID.top``; ``cap`` colors the end and ``hollow`` opens it."""
    drum, name = Drum(part), part["id"]
    base = {key: part[key] for key in DRUM_CARRIED if key in part}
    body = drum.arc(0) + drum.side(1)[1:] + drum.arc(1, bow=-1)[::-1] + drum.side(-1)[::-1][1:]
    yield {**base, "shape": "polygon", "points": body, "form": part.get("form", "cylinder"), "axis": drum.axis,
           "id": f"{name}.body", "group": [name], "cast": part.get("cast", True)}
    if drum.open < 0.05:
        return
    lid = drum.arc(1) + drum.arc(1, bow=-1)[::-1]
    yield {**{key: value for key, value in base.items() if key != "texture"}, "color": part.get("cap", part["color"]), "shape": "polygon", "points": lid, "form": "face" if part.get("material") else "flat",
           "id": f"{name}.top", "group": [name], "cast": False}
    faces_light = drum.u[0] * LIGHT[0] + drum.u[1] * LIGHT[1]
    tilt = 1 if faces_light > 0.3 else -1 if faces_light < -0.3 else 0
    if tilt:
        yield {"shape": "polygon", "points": lid, "tone": tilt, "on": f"{name}.top"}
    if part.get("hollow"):  # the far wall is seen through the mouth, darker the deeper it goes
        cx, cy = drum.point(1, 0, 0)
        inner = [[cx + (x - cx) * 0.8, cy + (y - cy) * 0.74] for x, y in lid]
        yield {"shape": "polygon", "points": inner, "tone": -2, "on": f"{name}.top"}
        yield {"shape": "polygon", "points": [[x + drum.u[0] * -0.9, y + drum.u[1] * -0.9] for x, y in inner], "tone": -1, "on": f"{name}.top"}


def expand_ring(part, drum_part):
    """A band painted around a drum: hoops, labels, seams. ``at`` is its middle; ``span`` cuts it to a stretch of the front."""
    drum, half = Drum(drum_part), float(part.get("width", 2)) / 2
    at, (start, end) = float(part["at"]), part.get("span", (-1.0, 1.0))
    out = {key: value for key, value in part.items() if key not in ("of", "at", "width", "span")}
    band = drum.band(at - half / drum.length, at + half / drum.length, start, end)
    if "tone" not in part:
        out.setdefault("form", "cylinder")
        out.setdefault("cast", False)
        out["axis"] = drum.axis
    return {**out, "shape": "polygon", "points": band, "on": part.get("on", f"{part['of']}.body")}
