"""The ``cel_parts`` op: characters and enemies from flat shapes, few tones and dark tinted ink.

``shaded_parts`` models volume with six tones, which suits items. Figures read by
silhouette instead: each part gets one base tone, one crisp shadow plane and a thin
lit edge. ``style: "ink"`` rebuilds the same figure from four near-black tones where
only glowing parts keep their color.
"""

from __future__ import annotations

from functools import lru_cache
import json
import math

from pixelai.acting import advance, pose_at
from pixelai.acting_marks import fading, marks, over_ground, role_color
from pixelai.cel_actor import GROUND, MIRRORED, SIDES, CelActor, shown
from pixelai.color import RGBA, parse_color
from pixelai.face import _mix, hair_ramp, polygon_mask
from pixelai.face_hair import Lock, trace
from pixelai.figure_views import BEHIND, TURNED
from pixelai.pose_registration import attach_pose
from pixelai.pixel_actor import into_the_cell, over_the_edge

GRID = 32  # recipes are authored on the 32x32 canvas they are drawn on, feet near y=29
STYLES = ("cel", "ink")
SHAPES = ("polygon", "ellipse", "limb", "stamp")
FIELDS = {"id", "shape", "color", "points", "smooth", "cx", "cy", "rx", "ry", "angle", "width", "root", "peak", "tip", "rows", "map", "at",
          "mirror", "on", "shade", "lit", "line", "glow", "move", "dark", "burn", "bone", "lid", "side"}


def _closed_curve(points, steps=6):
    out = []
    count = len(points)
    for i in range(count):
        a, b, c, d = (points[(i + k) % count] for k in (-1, 0, 1, 2))
        for s in range(steps):
            t = s / steps
            out.append(tuple(0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t
                                    + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
    return out


def _mask(part, place):
    shape = part["shape"]
    if shape == "limb":
        lock = Lock(tuple(map(tuple, part["points"])), part.get("width", 4) * place.scale, part.get("root", 0.9), part.get("peak", 0.4),
                    tip=part.get("tip", 0.7))
        return set(trace(lock, place))
    if shape == "ellipse":
        rx, ry, turn = part["rx"], part.get("ry", part["rx"]), math.radians(part.get("angle", 0))
        points = [(part["cx"] + rx * math.cos(a) * math.cos(turn) - ry * math.sin(a) * math.sin(turn),
                   part["cy"] + rx * math.cos(a) * math.sin(turn) + ry * math.sin(a) * math.cos(turn))
                  for a in (i / 36 * math.tau for i in range(36))]
    else:
        points = _closed_curve(part["points"]) if part.get("smooth") else part["points"]
    return polygon_mask([place(p) for p in points])


class _Place:
    """Authored coordinates to canvas pixels, with an optional mirror around the figure's axis."""

    def __init__(self, scale, mirrored, axis, shift):
        self.scale, self.mirrored, self.axis, self.shift = scale, mirrored, axis, shift

    def __call__(self, point):
        x = 2 * self.axis - point[0] if self.mirrored else point[0]
        return (x + self.shift[0]) * self.scale, (point[1] + self.shift[1]) * self.scale


def luma(color):
    return (54 * color[0] + 183 * color[1] + 19 * color[2]) / 256


def ink_tones(tint: RGBA) -> tuple[RGBA, ...]:
    """Four near-black tones that keep a hint of the tint."""
    return tuple(_mix((v, v, v), tint, share) for v, share in ((13, .05), (40, .09), (80, .12), (138, .14)))


def _ramp(color, part, style, tones):
    """Line, shadow, base and lit tone of one part."""
    ramp = hair_ramp(color)
    dark = int(part.get("dark", 0))
    if part.get("glow"):
        return ramp[1], ramp[2], ramp[3], ramp[5]
    if style == "ink":
        base = max(0, min(2, (0 if luma(color) < 70 else 1 if luma(color) < 165 else 2) - dark))
        if part.get("color") == "skin":  # a face in shadow, so the eyes carry the expression
            base = 0
        return tones[0], tones[max(0, base - 1)], tones[base], tones[base + 1]
    return ramp[0], ramp[max(1, 2 - dark)], ramp[3 - dark], ramp[4 - dark]


def _check(parts):
    if not isinstance(parts, list) or not parts:
        raise ValueError("cel_parts requires a non-empty 'parts' list")
    seen = set()
    for index, part in enumerate(parts):
        label = f"cel_parts part {index} ({part.get('id', part.get('shape'))})"
        if part.get("shape") not in SHAPES:
            raise ValueError(f"{label}: shape must be one of {', '.join(SHAPES)}")
        unknown = set(part) - FIELDS
        if unknown:
            raise ValueError(f"{label}: unknown field {sorted(unknown)[0]!r}. Fields: {', '.join(sorted(FIELDS))}")
        needed = {"polygon": ("points", "color"), "limb": ("points", "color"), "ellipse": ("cx", "cy", "rx", "color"), "stamp": ("rows", "map", "at")}
        for name in needed[part["shape"]]:
            if name not in part:
                raise ValueError(f"{label}: {part['shape']} needs {name!r}")
        if part.get("side", SIDES[0]) not in SIDES:
            raise ValueError(f"{label}: side is front or back, the only side that shows this part. Without it both show it")
        if part.get("on") and part["on"] not in seen:
            raise ValueError(f"{label}: 'on' must name an earlier part, not {part['on']!r}")
        if part.get("id"):
            seen.add(part["id"])


@lru_cache(maxsize=32)
def _actor(parts, axis, tail, behind):
    return CelActor(json.loads(parts), axis, tail, behind)


@lru_cache(maxsize=32)
def _sole(parts, axis, scale):
    """The row a figure stands on, without its outline."""
    return max(y for _, y in _pixels(json.loads(parts), {}, lambda _: (128, 128, 128, 255), scale, axis, 0)[0])


def draw_cel_parts(canvas, x, y, palette, op, frame=0, total=1):
    parts = op.get("parts")
    _check(parts)
    style = op.get("style", "cel")
    if style not in STYLES:
        raise ValueError(f"cel_parts: unknown style {style!r}. Choose from {', '.join(STYLES)}")
    size = int(op.get("size", min(canvas.width, canvas.height)))
    if not 24 <= size <= GRID:
        raise ValueError("cel_parts draws at 24 to 32 pixels: use pixel_figure for 16x16, and never draw a figure larger than 32x32")
    scale, axis = size / GRID, float(op.get("axis", GRID / 2))
    colors = op.get("colors", {})

    def color(name):
        return parse_color(colors.get(name, name), palette)

    behind, front, fade, sole, loose = {}, {}, 0.0, None, ()
    swing = math.sin(math.tau * frame / total) if op.get("idle") and total > 1 else 0.0
    if op.get("act") or "pose" in op:
        pose = pose_at(op, frame) if op.get("act") else op["pose"]
        view = pose.get("view")
        actor = _actor(json.dumps(parts), axis, op.get("acting", {}).get("tail"), view == BEHIND)
        parts, places = actor.pose(pose)
        placed = {key: tuple(v * scale for v in value) if isinstance(value, tuple) else value if isinstance(value, bool) else value * scale for key, value in places.items()}
        behind, front = marks(pose, placed, 2 * scale)
        if view in TURNED:
            behind, front = ({(round(2 * axis * scale) - 1 - px, py): value for (px, py), value in layer.items()} for layer in (behind, front))
        fade, swing = float(pose.get("fade", 0)), 0.0
        sole = _sole(json.dumps(shown(op["parts"])), axis, scale)
        loose = {number for number, part in enumerate(parts, 1) if part["bone"] in over_the_edge(pose, actor.planted)}
        x += round((canvas.width - size) / 2)  # its middle is the one of the drawing, whatever the canvas
        last = y + canvas.height - 1 - int(op.get("below", 0))  # and its ground is the last row, as at 16x16
        y = last - 1 - sole + round(2 * scale * advance(pose)[1])
        behind, front = (over_ground(layer, last - y, view) for layer in (behind, front))
    else:
        parts = shown(parts)
    pixels, owner, lines = _pixels(parts, op, color, scale, axis, swing)
    if sole is not None:  # a shape that turns may round one row higher or lower: it rests on the ground and never goes through it
        fall = sole - round(2 * scale * pose.get("air", 0)) - max(y for _, y in pixels) if pose.get("lie") else 0
        kept = {q for q, number in owner.items() if q[1] + fall <= sole or number in loose}
        pixels, owner = ({(px, py + fall): value for (px, py), value in one.items() if (px, py) in kept} for one in (pixels, owner))
        if not op.get("act"):
            x += into_the_cell([px + x for px, _ in pixels], canvas.width)
    pixels = fading(pixels, fade)
    if op.get("act") and pixels:
        bones = _part_bones(parts)
        attach_pose(canvas, {p: bones[owner[p] - 1] for p in pixels}, placed, pose, (x, y), sole,
                    round(2 * axis * scale) - 1, actor.by)

    ground = op.get("shadow", False)
    if ground is not False and pixels:
        feet = [k for k in pixels if k[1] >= max(j[1] for j in pixels) - max(2, size // 16)]
        left, right = min(k[0] for k in feet), max(k[0] for k in feet)
        base_y = round(29.7 * scale)
        half = max((right - left) / 2 + size * .05, size * .16)
        tone = color(ground) if isinstance(ground, str) else parse_color("#2c2850", palette)
        for px, py in polygon_mask([((left + right + 1) / 2 + half * math.cos(a), base_y + size * .035 * math.sin(a)) for a in (i / 32 * math.tau for i in range(32))]):
            if canvas.in_bounds(x + px, y + py):
                canvas.set_pixel(x + px, y + py, tone)

    def spots(layer, solid=False):
        for (px, py), (role, step) in layer.items():
            ramp = hair_ramp(color(role_color(role, colors, op.get("acting"))))
            if solid:
                for near in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)):
                    if near not in layer:
                        canvas.set_pixel(x + near[0], y + near[1], ramp[0])
            if canvas.in_bounds(x + px, y + py):
                canvas.set_pixel(x + px, y + py, ramp[max(1, min(5, 3 + step))])

    spots(behind)
    if op.get("outline", True):
        for (px, py), who in owner.items():
            if (px, py) in pixels:
                for near in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)):
                    if near not in pixels and canvas.in_bounds(x + near[0], y + near[1]):
                        canvas.set_pixel(x + near[0], y + near[1], lines[who])
    for (px, py), tone in pixels.items():
        if behind or front or op.get("act") or canvas.in_bounds(x + px, y + py):
            canvas.set_pixel(x + px, y + py, tone)
    spots(front, solid=bool(front) and next(iter(front.values()))[0] == "ball")


def part_map(parts, axis=GRID / 2, without=""):
    """Index of the part that owns each pixel of a figure at rest. ``without`` leaves out some bones, to see what they cover."""
    kept = [i for i, part in enumerate(parts) if part.get("bone") not in list(without)]
    index = [i for i in kept for _ in range(2 if parts[i].get("mirror") else 1)]
    owner = _pixels([parts[i] for i in kept], {"style": "cel"}, lambda _: (128, 128, 128, 255), 1, axis, 0)[1] if kept else {}
    return {q: index[number - 1] for q, number in owner.items()}


def _part_bones(parts):
    return [letter for part in parts for letter in ([part["bone"], MIRRORED.get(part["bone"], part["bone"])]
                                                     if part.get("mirror") else [part["bone"]])]


def bone_map(op):
    """The bone that owns each pixel of a figure at rest."""
    parts = shown(op["parts"])
    bones = _part_bones(parts)
    owner = _pixels(parts, {"style": "cel"}, lambda _: (128, 128, 128, 255), 1, float(op.get("axis", GRID / 2)), 0)[1]
    return {q: bones[number - 1] for q, number in owner.items()}


def _pixels(parts, op, color, scale, axis, swing):
    """Every pixel of the figure, the part that owns it and the ink of each part."""
    style, accent = op.get("style", "cel"), op.get("accent")
    tones = ink_tones(color(op.get("tint", "#6a5a8c")))
    pixels: dict[tuple[int, int], RGBA] = {}
    owner: dict[tuple[int, int], int] = {}
    lines: dict[int, RGBA] = {}
    groups: dict[str, set] = {}
    line_color = color(op["line"]) if op.get("line") else None

    number = 0
    for part in parts:
        shift = tuple(v * swing for v in part.get("move", (0, 0)))
        for mirrored in ((False, True) if part.get("mirror") else (False,)):
            number += 1
            place = _Place(scale, mirrored, axis, (-shift[0] if mirrored else shift[0], shift[1]))
            if part["shape"] == "lid":  # a closed eye is a short dark line of whatever is under it
                cx, cy = place(part["at"])
                for step in range(max(2, round(part["width"] * scale))):
                    q = (math.floor(cx), math.floor(cy - part["width"] * scale / 2 + .5) + step) if part.get("upright") else (math.floor(cx - part["width"] * scale / 2 + .5) + step, math.floor(cy))
                    if q in pixels:
                        pixels[q] = hair_ramp(pixels[q])[1]
                continue
            if part["shape"] == "stamp":
                rows = [row[::-1] for row in part["rows"]] if mirrored else part["rows"]
                wide = max(map(len, rows))
                cx, cy = place(part["at"])
                x0, y0 = math.floor(cx - wide / 2 + .5), math.floor(cy - len(rows) / 2 + .5)
                for r, row in enumerate(rows):
                    for c, char in enumerate(row):
                        if char != "." and not (part.get("inside") and (x0 + c, y0 + r) not in pixels):
                            tone = color(accent if accent and part["map"][char] == "glow" else part["map"][char])
                            if style == "ink" and part.get("burn"):  # eyes light up in a dark figure
                                core = len(set("".join(rows)) - {"."}) > 1 and luma(tone) > 225
                                tone = hair_ramp(color(accent or "#ff4060"))[5 if core else 3]
                            elif style == "ink" and not part.get("glow"):
                                tone = tones[0 if luma(tone) < 60 else 1 if luma(tone) < 120 else 2 if luma(tone) < 200 else 3]
                            pixels[x0 + c, y0 + r] = tone
                            owner[x0 + c, y0 + r] = number
                lines[number] = tones[0] if style == "ink" else line_color or tones[0]
                continue
            mask = _mask(part, place)
            if part.get("on"):
                mask &= groups.get(part["on"], set())
            if part.get("inside"):
                mask &= pixels.keys()
            if not mask:
                continue
            base = color(accent if accent and part.get("glow") else part["color"])
            line, low, mid, high = _ramp(base, part, style, tones)
            line = lines[number] = line_color if line_color and style == "cel" else line
            if part.get("line", not part.get("on")):
                for px, py in mask:
                    for near in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)):
                        if near not in mask and near in pixels:
                            pixels[near] = line
            narrow = min(max(k[0] for k in mask) - min(k[0] for k in mask), max(k[1] for k in mask) - min(k[1] for k in mask)) + 1
            depth = max(1, round(narrow * float(part.get("shade", .24)))) if part.get("shade", .24) else 0
            rim = part.get("lit", 1 if narrow > 3 else 0)
            for px, py in mask:
                tone = mid
                # Shadow plane: whatever leaves the shape when it slides toward the light.
                if depth and narrow > 2 and (px + depth, py + max(1, depth * 2 // 3)) not in mask:
                    tone = low
                if rim and ((px - rim, py - rim) not in mask or (px, py - rim) not in mask) and (px + rim, py + rim) in mask:
                    tone = high
                pixels[px, py], owner[px, py] = tone, number
            if part.get("id"):
                groups.setdefault(part["id"], set()).update(mask)
    return pixels, owner, lines
