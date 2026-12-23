"""Shade inventory items from described parts instead of hand-placed pixels.

An author gives each part a shape, a color, a form and a finish. This module
rasterizes the shapes at native size, lights the forms from the upper left and
paints connected tone clusters from warm/cool ramps. It never draws outlines.
"""

from __future__ import annotations

import math
from typing import Any

from pixelai.canvas import Canvas
from pixelai.color import RGBA, parse_color
from pixelai.tone_ramp import LEVELS, LIGHTS, material_ramp

GRID = 32.0
SHAPES = {
    "polygon": ("points",), "ellipse": ("cx", "cy", "rx", "ry"), "rect": ("x", "y", "w", "h"),
    "stroke": ("points",), "inset": ("of", "by"),
}
FORMS = ("round", "cylinder", "ridge", "bevel", "flat")
# finish: ramp contrast, tone thresholds (shadow, base, light, highlight, glint), light bounced into the shadow edge
FINISHES = {
    "matte": (0.88, (-0.05, 0.38, 0.86, 2.0, 2.0), False),
    "satin": (1.0, (0.02, 0.40, 0.80, 0.972, 2.0), False),
    "gloss": (1.05, (0.06, 0.42, 0.78, 0.94, 0.988), True),
    "metal": (1.18, (0.12, 0.46, 0.74, 0.90, 0.985), True),
}
PART_FIELDS = {
    "id", "shape", "color", "form", "finish", "tone", "on", "cut", "cast", "smooth", "mirror", "width",
    "axis", "below", "above", "detail", "note", *(field for fields in SHAPES.values() for field in fields),
}
_LIGHT = tuple(v / math.sqrt(0.55 ** 2 + 0.62 ** 2 + 0.60 ** 2) for v in (-0.55, -0.62, 0.60))
_NEAR = ((1, 0), (-1, 0), (0, 1), (0, -1))
Mask = set  # of (x, y)


def _spline(points, closed, steps=8):
    """Catmull-Rom curve through every authored point."""
    n = len(points)
    if n < 3:
        return points
    out = []
    for i in range(n if closed else n - 1):
        if closed:
            a, b, c, d = (points[(i + k) % n] for k in (-1, 0, 1, 2))
        else:
            a, b, c, d = (points[max(0, min(n - 1, i + k))] for k in (-1, 0, 1, 2))
        for step in range(steps):
            t = step / steps
            out.append(tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t
                                    + (3 * q - p - 3 * r + s) * t ** 3) for p, q, r, s in zip(a, b, c, d)))
    return out if closed else [*out, points[-1]]


def _outline_points(part):
    """Vector outline of a part in grid units, before mirroring."""
    shape = part["shape"]
    if shape == "ellipse":
        cx, cy, rx, ry = (float(part[k]) for k in SHAPES["ellipse"])
        return [(cx + rx * math.cos(math.tau * k / 48), cy + ry * math.sin(math.tau * k / 48)) for k in range(48)]
    if shape == "rect":
        x, y, w, h = (float(part[k]) for k in SHAPES["rect"])
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    points = [(float(x), float(y)) for x, y in part["points"]]
    return _spline(points, shape == "polygon") if part.get("smooth") else points


def _widths(part, count):
    raw = part.get("width", 2)
    start, end = (raw, raw) if isinstance(raw, (int, float)) else (raw[0], raw[-1])
    return [start + (end - start) * k / max(1, count - 1) for k in range(count)]


class _Frame:
    """Map grid units to canvas pixels: rotate, then fit inside the outline margin."""

    def __init__(self, size, angle, parts, fit):
        self.size, self.angle = size, math.radians(angle)
        self.scale, self.dx, self.dy = size / GRID, 0.0, 0.0
        if not fit:
            return
        xs, ys = [], []
        for part in parts:
            if part["shape"] == "inset" or part.get("cut") or part.get("on") or "tone" in part:
                continue
            points = _outline_points(part)
            half = [w / 2 for w in _widths(part, len(points))] if part["shape"] == "stroke" else [0.0] * len(points)
            for flip in ((False, True) if part.get("mirror") else (False,)):
                for (x, y), r in zip(points, half):
                    px, py = self._spin(GRID - x if flip else x, y)
                    xs += (px - r, px + r)
                    ys += (py - r, py + r)
        if not xs:
            return
        margin = 1 if size < 24 else 2 if size < 48 else 3
        self.scale = (size - 2 * margin) / max(max(xs) - min(xs), max(ys) - min(ys), 1e-6)
        self.dx = size / 2 - self.scale * (min(xs) + max(xs)) / 2
        self.dy = size / 2 - self.scale * (min(ys) + max(ys)) / 2

    def _spin(self, x, y):
        c, s, half = math.cos(self.angle), math.sin(self.angle), GRID / 2
        x, y = x - half, y - half
        return x * c - y * s + half, x * s + y * c + half

    def __call__(self, point):
        x, y = self._spin(*point)
        return x * self.scale + self.dx, y * self.scale + self.dy

    def row(self, y):
        """Screen row of a level cut, such as a liquid surface; ignores rotation."""
        return y * self.scale + self.dy


def _fill(points, size) -> Mask:
    """Pixels at least half covered by a polygon (exact spans on 8 sub-rows)."""
    cover: dict[tuple[int, int], float] = {}
    rows = 8
    edges = list(zip(points, [*points[1:], points[0]]))
    top, bottom = min(p[1] for p in points), max(p[1] for p in points)
    for sub in range(max(0, int(top * rows)), min(size * rows, int(bottom * rows) + 1)):
        y = (sub + 0.5) / rows
        hits = sorted(ax + (y - ay) * (bx - ax) / (by - ay)
                      for (ax, ay), (bx, by) in edges if (ay <= y) != (by <= y))
        for left, right in zip(hits[::2], hits[1::2]):
            for x in range(max(0, int(left)), min(size, int(math.ceil(right)))):
                key = (x, sub // rows)
                cover[key] = cover.get(key, 0.0) + max(0.0, min(right, x + 1) - max(left, x)) / rows
    mask = {key for key, amount in cover.items() if amount >= 0.499}
    # A pixel hanging by a corner turns into a detached dot once the item is outlined.
    # Thin diagonal parts are made of such pixels, so only stray ones go.
    stray = {(x, y) for x, y in mask if not any((x + dx, y + dy) in mask for dx, dy in _NEAR)}
    return mask - stray if len(stray) * 10 <= len(mask) else mask


def _stroke(points, widths, size) -> Mask:
    mask: Mask = set()
    thin = max(widths) <= 1.35
    for (a, b), (wa, wb) in zip(zip(points, points[1:]), zip(widths, widths[1:])):
        if thin:
            canvas = Canvas(size, size)
            canvas.draw_line(*(int(math.floor(v)) for v in (*a, *b)), (255, 255, 255, 255))
            mask |= {(i % size, i // size) for i, p in enumerate(canvas.pixels) if p[3]}
            continue
        reach = max(wa, wb, 1.0) / 2 + 1
        length = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 or 1e-9
        for y in range(max(0, int(min(a[1], b[1]) - reach)), min(size, int(max(a[1], b[1]) + reach) + 1)):
            for x in range(max(0, int(min(a[0], b[0]) - reach)), min(size, int(max(a[0], b[0]) + reach) + 1)):
                px, py = x + 0.5, y + 0.5
                t = max(0.0, min(1.0, ((px - a[0]) * (b[0] - a[0]) + (py - a[1]) * (b[1] - a[1])) / length))
                gap = math.hypot(px - a[0] - t * (b[0] - a[0]), py - a[1] - t * (b[1] - a[1]))
                if gap <= max(0.72, (wa + (wb - wa) * t) / 2) + 1e-6:
                    mask.add((x, y))
    return mask


def _erode(mask: Mask, steps: int) -> Mask:
    for step in range(steps):
        ring = _NEAR if step % 2 == 0 else (*_NEAR, (1, 1), (1, -1), (-1, 1), (-1, -1))
        mask = {(x, y) for x, y in mask if all((x + dx, y + dy) in mask for dx, dy in ring)}
    return mask


def _axis(part, mask, frame):
    """Center and unit direction: authored, or the long axis of the silhouette."""
    if part.get("axis"):
        a, b = (frame(p) for p in part["axis"])
        length = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        return a, ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    n = len(mask)
    cx, cy = sum(x for x, _ in mask) / n + 0.5, sum(y for _, y in mask) / n + 0.5
    xx = sum((x + 0.5 - cx) ** 2 for x, _ in mask)
    yy = sum((y + 0.5 - cy) ** 2 for _, y in mask)
    xy = sum((x + 0.5 - cx) * (y + 0.5 - cy) for x, y in mask)
    turn = 0.5 * math.atan2(2 * xy, xx - yy)
    return (cx, cy), (math.cos(turn), math.sin(turn))


def _lambert(nx, ny):
    flat = math.hypot(nx, ny)
    if flat > 0.999:
        nx, ny, flat = nx / flat * 0.999, ny / flat * 0.999, 0.999
    return nx * _LIGHT[0] + ny * _LIGHT[1] + math.sqrt(1 - flat * flat) * _LIGHT[2]


def _round_values(mask):
    """Inflate the silhouette like a balloon so any outline gets one smooth volume."""
    height = dict.fromkeys(mask, 0.0)
    cells = sorted(mask)
    for _ in range(max(30, int(3 * math.sqrt(len(mask))))):
        for x, y in cells:
            old = height[x, y]
            height[x, y] = old + 1.7 * ((sum(height.get((x + dx, y + dy), 0.0) for dx, dy in _NEAR) + 1) / 4 - old)
    dome = {key: math.sqrt(max(0.0, h)) for key, h in height.items()}
    peak = max(dome.values())
    values = {}
    for x, y in mask:
        gx = (dome.get((x + 1, y), 0.0) - dome.get((x - 1, y), 0.0)) / 2
        gy = (dome.get((x, y + 1), 0.0) - dome.get((x, y - 1), 0.0)) / 2
        steep = math.hypot(gx, gy)
        # Height sets how far the surface has turned; the gradient sets which way.
        turned = math.sqrt(max(0.0, 1 - (dome[x, y] / peak) ** 2))
        values[x, y] = _lambert(-gx / steep * turned, -gy / steep * turned) if steep > 1e-6 else _lambert(0, 0)
    return values


def _values(form, part, mask, frame):
    if form == "round":
        return _round_values(mask)
    (cx, cy), (ux, uy) = _axis(part, mask, frame)
    if ux * _LIGHT[1] - uy * _LIGHT[0] < 0:
        ux, uy = -ux, -uy
    across = {(x, y): (x + 0.5 - cx) * -uy + (y + 0.5 - cy) * ux for x, y in mask}
    if form == "ridge":
        return {key: (0.89 if side > 0.01 else 0.45) for key, side in across.items()}
    along: dict[int, list[float]] = {}
    for (x, y), side in across.items():
        along.setdefault(round((x + 0.5 - cx) * ux + (y + 0.5 - cy) * uy), []).append(side)
    values = {}
    for (x, y), side in across.items():
        row = along[round((x + 0.5 - cx) * ux + (y + 0.5 - cy) * uy)]
        low, high = min(row) - 0.5, max(row) + 0.5
        t = 2 * (side - low) / (high - low) - 1
        values[x, y] = _lambert(-uy * t, ux * t)
    return values


def _levels(part, mask, frame):
    form, finish = part.get("form", "round"), part.get("finish", "satin")
    if form in ("flat", "bevel"):
        levels = dict.fromkeys(mask, 2)
        if form == "bevel":
            width = max(1, round(frame.size / 40))
            for x, y in mask:
                lit = any((x - k, y) not in mask or (x, y - k) not in mask for k in range(1, width + 1))
                dark = any((x + k, y) not in mask or (x, y + k) not in mask for k in range(1, width + 1))
                if lit != dark:
                    levels[x, y] = 3 if lit else 1
        return levels
    _, limits, bounce = FINISHES[finish]
    values = _values(form, part, mask, frame)
    levels = {key: sum(value >= limit for limit in limits) for key, value in values.items()}
    if bounce and form != "ridge" and frame.size >= 24:
        levels.update({key: 1 for key, value in values.items() if value < -0.34})
    if len(mask) < 40:  # a glint on a small knob outshines the whole item
        levels = {key: min(4, level) for key, level in levels.items()}
    if frame.size < 24:
        levels = {key: max(1, min(4, level)) for key, level in levels.items()}
    # A lone tone reads as noise at 1x: give it its neighbors' tone.
    for _ in range(2):
        for (x, y), level in list(levels.items()):
            near = [levels[x + dx, y + dy] for dx, dy in _NEAR if (x + dx, y + dy) in levels]
            if len(near) >= 2 and level not in near:
                levels[x, y] = sorted(near)[len(near) // 2]
    return levels


def check_parts(op: dict[str, Any]) -> None:
    """Reject unusable parts with a message that names the part and the fix."""
    parts = op.get("parts")
    if not isinstance(parts, list):
        raise ValueError("item_parts requires a 'parts' list")
    if op.get("light", "warm") not in LIGHTS:
        raise ValueError(f"light must be one of {', '.join(LIGHTS)}")
    known: set[str] = set()
    for index, part in enumerate(parts):
        name = f"parts[{index}] ({part.get('id', part.get('shape'))})"
        shape = part.get("shape")
        if shape not in SHAPES:
            raise ValueError(f"{name}: shape must be one of {', '.join(SHAPES)}")
        missing = [field for field in SHAPES[shape] if field not in part]
        if missing:
            raise ValueError(f"{name}: shape {shape!r} also needs {', '.join(missing)}")
        unknown = sorted(set(part) - PART_FIELDS)
        if unknown:
            raise ValueError(f"{name}: unknown field {', '.join(unknown)}; use {', '.join(sorted(PART_FIELDS))}")
        if part.get("form", "round") not in FORMS:
            raise ValueError(f"{name}: form must be one of {', '.join(FORMS)}")
        if part.get("finish", "satin") not in FINISHES:
            raise ValueError(f"{name}: finish must be one of {', '.join(FINISHES)}")
        if not part.get("cut") and "tone" not in part and "color" not in part:
            raise ValueError(f"{name}: needs a color, a tone (-2..2) or cut:true")
        for field in ("on", "of"):
            if field in part and part[field] not in known:
                raise ValueError(f"{name}: {field} names {part[field]!r}, which is not the id of an earlier part")
        if "points" in part and len(part["points"]) < (2 if shape == "stroke" else 3):
            raise ValueError(f"{name}: not enough points")
        if part.get("id"):
            known.add(part["id"])


def draw_item_parts(canvas: Canvas, x: int, y: int, palette: dict[str, RGBA], op: dict[str, Any]) -> None:
    check_parts(op)
    size = int(op.get("size", min(canvas.width, canvas.height)))
    if size < 8:
        raise ValueError("item_parts needs a size of at least 8")
    parts = [part for part in op["parts"] if size >= 24 or not part.get("detail")]
    frame = _Frame(size, float(op.get("angle", 0)), parts, bool(op.get("fit", True)))
    colors = {**palette, **{key: parse_color(value, palette) for key, value in op.get("colors", {}).items()}}
    masks: dict[str, Mask] = {}
    owner: dict[tuple[int, int], int] = {}
    level: dict[tuple[int, int], int] = {}
    ramps: dict[int, tuple[RGBA, ...]] = {}
    drop = max(1, round(size / 40))

    for index, part in enumerate(parts):
        if part["shape"] == "inset":
            mask = _erode(set(masks[part["of"]]), max(1, round(float(part["by"]) * frame.scale)))
        else:
            points = _outline_points(part)
            mask = set()
            for flip in ((False, True) if part.get("mirror") else (False,)):
                placed = [frame((GRID - px if flip else px, py)) for px, py in points]
                mask |= (_stroke(placed, [w * frame.scale for w in _widths(part, len(placed))], size)
                         if part["shape"] == "stroke" else _fill(placed, size))
        if "below" in part:
            mask = {p for p in mask if p[1] + 0.5 >= frame.row(part["below"])}
        if "above" in part:
            mask = {p for p in mask if p[1] + 0.5 < frame.row(part["above"])}
        if "on" in part:
            mask &= masks[part["on"]]
        if "tone" in part:
            for key in mask & owner.keys():
                level[key] = max(0, min(LEVELS - 1, level[key] + int(part["tone"])))
            continue
        if part.get("id"):
            masks[part["id"]] = mask
        if part.get("cut"):
            for key in mask:
                owner.pop(key, None)
                level.pop(key, None)
            continue
        if not mask:
            canvas.warnings.append(f"item part {part.get('id', index)!r} covers no pixels at size {size}")
            continue
        if part.get("cast", True):
            below = {(px + k, py + k) for px, py in mask for k in range(1, drop + 1)} - mask
            for key in below & owner.keys():
                level[key] = max(0, level[key] - 1)
        base = parse_color(part["color"], colors)
        ramps[index] = material_ramp(base, op.get("light", "warm"), FINISHES[part.get("finish", "satin")][0])
        level.update(_levels(part, mask, frame))
        owner.update(dict.fromkeys(mask, index))

    if "grip" in op:
        gx, gy = frame(op["grip"])
        canvas.attachments.append({"type": "item", "grip": [x + math.floor(gx), y + math.floor(gy)]})
    for (px, py), index in owner.items():
        canvas.set_pixel(x + px, y + py, ramps[index][level[px, py]])
