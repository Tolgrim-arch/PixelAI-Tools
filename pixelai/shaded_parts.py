"""Build any subject from described parts instead of hand-placed pixels.

An author gives each part a shape, a color, a form and a finish. This module
rasterizes the shapes at native size, lights the forms from the upper left and
paints connected tone clusters from warm/cool ramps. It never draws outlines.
"""

from __future__ import annotations

import math
from typing import Any

from pixelai.canvas import Canvas
from pixelai.color import RGBA, parse_color
from pixelai.form_shading import (
    _LIGHT, _NEAR, Mask, check_material, is_leafy, leafy_mask, leafy_ramp, material_mask, paint, paint_textured, ramp_for, shade_mask,
)
from pixelai.material_shading import settle, shift, stretched, surface_ramp, worn_seams
from pixelai.solids import expand_drum, expand_prism, expand_ring
from pixelai.strands import as_stroke, check_strand, expand_wrap, loop_pace
from pixelai.textures import MIN_SIZE, apply_texture, check_texture, quiet, roughen, textured_tone
from pixelai.tone_ramp import LEVELS, LIGHTS, shared_colors, texture_ramp
from pixelai.tone_rows import chosen_tones

GRID = 32.0
BOX_FACES = ("front", "top", "bottom", "left", "right")
PLAIN_FACES = ("front", "top", "side")  # planes of a prism without a material
SMALL_MARK = 5.5  # pixels: under this, one row more or less is another shape
SHAPES = {
    "polygon": ("points",), "ellipse": ("cx", "cy", "rx", "ry"), "rect": ("x", "y", "w", "h"),
    "stroke": ("points",), "inset": ("of", "by"), "prism": ("points", "depth"),
    "drum": ("foot", "top", "r"), "ring": ("of", "at"), "loop": ("cx", "cy", "rx", "ry"), "wrap": ("of",),
}
PART_FIELDS = {
    "id", "shape", "color", "form", "finish", "tone", "on", "cut", "cast", "smooth", "mirror", "width",
    "axis", "below", "above", "detail", "note", "texture", "front",
    "material", "vein", "facets", "seed", "taper", "facing", "belly", "open", "hollow", "cap", "span", "arc", "step", "lean",
    *(field for fields in SHAPES.values() for field in fields),
}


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


def _far_side(points, part):
    """The other end of a prism: its front moved by ``depth`` and scaled by ``taper``."""
    cx, cy = sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points)
    k, (dx, dy) = float(part.get("taper", 1)), part["depth"]
    return [(cx + (x - cx) * k + dx, cy + (y - cy) * k + dy) for x, y in points]


def _box_faces(near, far, size, facing_up=False):
    """Visible planes of a prism as (name, tone shift, mask). ``near`` and ``far`` are matching corners in pixels."""
    def turn(points):
        return sum(ax * by - bx * ay for (ax, ay), (bx, by) in zip(points, [*points[1:], points[0]]))
    facing = 1 if turn(near) > 0 else -1
    faces = [("front", 1 if facing_up else 0, _fill(near, size))]
    taken = set(faces[0][2])
    for k in range(len(near)):
        a, b, c, d = near[k], near[(k + 1) % len(near)], far[(k + 1) % len(near)], far[k]
        if turn([a, b, c, d]) * facing >= -1e-6:
            continue  # hidden behind the front
        nx, ny = (b[1] - a[1]) * facing, (a[0] - b[0]) * facing
        length = math.hypot(nx, ny) or 1.0
        nx, ny = nx / length, ny / length
        light = nx * _LIGHT[0] + ny * _LIGHT[1]
        name = ("bottom" if ny > 0 else "top") if abs(ny) > abs(nx) else "right" if nx > 0 else "left"
        mask = _fill([a, b, c, d], size) - taken
        taken |= mask
        if facing_up:  # seen from above, the walls differ by the side they look to
            tilt = 0 if nx < 0 else -1
        else:
            tilt = 1 if light > 0.3 else -2 if light < -0.8 else -1
        faces.append((name, tilt, mask))
    # A corner shared by three planes may be under half covered by each of them.
    holes = {(x + dx, y + dy) for x, y in taken for dx, dy in _NEAR} - taken
    for hole in sorted(holes):
        around = [next(k for k, face in enumerate(faces) if near_by in face[2])
                  for dx, dy in _NEAR if (near_by := (hole[0] + dx, hole[1] + dy)) in taken]
        if len(around) >= 3:
            faces[max(set(around), key=around.count)][2].add(hole)
    return [face for face in faces if face[2]]


def _widths(part, count):
    raw = part.get("width", 2)
    start, end = (raw, raw) if isinstance(raw, (int, float)) else (raw[0], raw[-1])
    return [start + (end - start) * k / max(1, count - 1) for k in range(count)]


class _Frame:
    """Map grid units to canvas pixels: rotate, then fit inside the outline margin."""

    def __init__(self, size, angle, parts, fit, margin=None):
        self.size, self.angle = size, math.radians(angle)
        self.scale, self.dx, self.dy = size / GRID, 0.0, 0.0
        if not fit:
            return
        xs, ys = [], []
        for part in parts:
            if part["shape"] == "inset" or part.get("cut") or part.get("on") or "tone" in part:
                continue
            points = _outline_points(part)
            if part["shape"] == "prism":
                points = [*points, *_far_side(points, part)]
            half = [w / 2 for w in _widths(part, len(points))] if part["shape"] == "stroke" else [0.0] * len(points)
            for flip in ((False, True) if part.get("mirror") else (False,)):
                for (x, y), r in zip(points, half):
                    px, py = self._spin(GRID - x if flip else x, y)
                    xs += (px - r, px + r)
                    ys += (py - r, py + r)
        if not xs:
            return
        margin = margin if margin is not None else 1 if size < 24 else 2 if size < 48 else 3
        self.scale = (size - 2 * margin) / max(max(xs) - min(xs), max(ys) - min(ys), 1e-6)
        self.dx = size / 2 - self.scale * (min(xs) + max(xs)) / 2
        self.dy = size / 2 - self.scale * (min(ys) + max(ys)) / 2
        native = size / GRID
        if angle % 90 == 0 and 1 <= native <= self.scale <= 1.1 * native:
            # Already fills the canvas: keep the authored pixels exact, so eyes and rivets stay regular.
            self.scale = native
            self.dx = round(size / 2 - native * (min(xs) + max(xs)) / 2)
            self.dy = round(size / 2 - native * (min(ys) + max(ys)) / 2)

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
    if not mask and cover:  # an eye glint that straddles pixels still deserves one
        return {max(sorted(cover), key=cover.get)}
    # A pixel hanging by a corner turns into a detached dot once the item is outlined.
    # Thin diagonal parts are made of such pixels, so only stray ones go.
    stray = {(x, y) for x, y in mask if not any((x + dx, y + dy) in mask for dx, dy in _NEAR)}
    return mask - stray if len(stray) * 10 <= len(mask) else mask


def _snap(points):
    """Fit an upright ellipse to whole pixels: a half-pixel edge leaves a one-pixel nub at each end.

    A small one gets a whole size first and its place later, so equal rivets, pips or eyes stay equal wherever they fall."""
    out = []
    for axis in (0, 1):
        low, high = min(p[axis] for p in points), max(p[axis] for p in points)
        if high - low < SMALL_MARK:
            side = max(1, math.floor(high - low + 0.5))
            start = math.floor((low + high - side) / 2 + 0.5)
            end = start + side
        else:
            start, end = math.floor(low + 0.5), math.floor(high + 0.5)
        out.append([start + (p[axis] - low) * (end - start) / (high - low) for p in points])
    return list(zip(*out))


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


def check_parts(op: dict[str, Any]) -> None:
    """Reject unusable parts with a message that names the part and the fix."""
    parts = op.get("parts")
    if not isinstance(parts, list):
        raise ValueError("shaded_parts requires a 'parts' list")
    if op.get("light", "warm") not in LIGHTS:
        raise ValueError(f"light must be one of {', '.join(LIGHTS)}")
    known: set[str] = set()
    drums: set[str] = set()
    lines: set[str] = set()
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
        try:
            check_material(part.get("form", "round"), part.get("finish", "satin"), part.get("material"))
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from None
        if part.get("material") and part.get("texture"):
            raise ValueError(f"{name}: use a material or a texture, not both; a material already brings its own grain")
        if part.get("facing", "viewer") not in ("viewer", "top"):
            raise ValueError(f"{name}: facing must be viewer or top")
        if shape != "prism" or not part.get("material"):
            extra = sorted({"taper", "facing"} & part.keys())
            if extra:
                raise ValueError(f"{name}: {', '.join(extra)} needs a prism with a material")
        elif "front" in part:
            raise ValueError(f"{name}: with a material, color the front by painting a part on: '{part.get('id', 'ID')}.front'")
        if not part.get("cut") and "tone" not in part and "color" not in part:
            raise ValueError(f"{name}: needs a color, a tone (-2..2) or cut:true")
        if "tone" in part and "color" in part:
            raise ValueError(f"{name}: color paints a new surface and tone lightens or darkens the one below; use one of them")
        if "texture" in part:
            try:
                check_texture(part["texture"])
            except ValueError as error:
                raise ValueError(f"{name}: {error}") from None
        if not isinstance(part.get("detail", 0), (bool, int)):
            raise ValueError(f"{name}: detail must be true or the smallest sprite size that shows the part, such as 48")
        for field in ("on", "of"):
            if field in part and part[field] not in known:
                faces = sorted(one for one in known if one.startswith(f"{str(part[field]).partition('.')[0]}."))
                raise ValueError(f"{name}: {field} names {part[field]!r}, which is not the id of an earlier part"
                                 + (f"; it has {', '.join(faces)}" if faces else ""))
        if shape == "prism" and (part.get("cut") or "tone" in part or not any(part["depth"]) or len(part["depth"]) != 2):
            raise ValueError(f"{name}: a prism needs a color and depth [dx, dy], such as [6, -5]; mark its planes with on: 'ID.top'")
        if shape == "drum":
            ends = part["r"] if isinstance(part["r"], list) else [part["r"]]
            if part.get("cut") or "tone" in part or not part.get("id") or part["foot"] == part["top"] or len(ends) > 2 or min(ends) <= 0:
                raise ValueError(f"{name}: a drum needs an id, a color, foot [x, y] away from top [x, y] and r above 0 (or [r at the foot, r at the top])")
            if not 0 <= part.get("open", 0.3) <= 1:
                raise ValueError(f"{name}: open goes from 0 (seen from the side) to 1 (seen from above)")
        elif extra := sorted({"belly", "open", "hollow", "cap"} & part.keys()):
            raise ValueError(f"{name}: {', '.join(extra)} needs a drum")
        if shape == "ring":
            if part["of"] not in drums:
                raise ValueError(f"{name}: a ring goes around an earlier drum; of names {part['of']!r}")
            if not (len(part.get("span", (-1, 1))) == 2 and -1 <= part.get("span", (-1, 1))[0] < part.get("span", (-1, 1))[1] <= 1):
                raise ValueError(f"{name}: span is [start, end] across the front, from -1 to 1")
        elif "span" in part and shape != "wrap":
            raise ValueError(f"{name}: span needs a ring or a wrap")
        try:
            check_strand(part, lines)
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from None
        if "points" in part and len(part["points"]) < (2 if shape == "stroke" else 3):
            raise ValueError(f"{name}: not enough points")
        if part.get("id"):
            known.add(part["id"])
            if shape in ("stroke", "loop"):
                lines.add(part["id"])
            if shape == "drum":
                drums.add(part["id"])
                known.update((f"{part['id']}.body", f"{part['id']}.top"))
            if shape == "prism":
                known.update(f"{part['id']}.{plane}" for plane in (("side", *BOX_FACES) if part.get("material") else PLAIN_FACES))


def _expand(parts, angle):
    """Replace drums, rings, loops, wraps and plain prisms with what draws them. Levels and visibility rules apply to each plane."""
    out, drums, lines = [], {}, {}
    for index, part in enumerate(parts):
        if part["shape"] == "wrap":
            out += expand_wrap(part, *lines[part["of"]])
            continue
        pace = loop_pace(part) if part["shape"] == "loop" else None
        if pace:
            part = as_stroke(part)
        if part["shape"] == "stroke" and part.get("id"):
            path = _outline_points(part)
            lines[part["id"]] = path, _widths(part, len(path)), pace, bool(part.get("mirror"))
        if part["shape"] == "drum":
            drums[part["id"]] = part
            out += [{**{key: part[key] for key in ("on", "below", "above") if key in part and "on" not in piece}, **piece} for piece in expand_drum(part)]
            continue
        if part["shape"] == "ring":
            out.append(expand_ring(part, drums[part["of"]]))
            continue
        if part["shape"] != "prism" or part.get("material"):  # a material lights its own planes, in _box_faces
            out.append(part)
            continue
        carried = {key: part[key] for key in ("on", "below", "above", "mirror") if key in part}
        part = {"id": f"prism {index}", **part}
        for piece in expand_prism(part, _outline_points({**part, "shape": "polygon"}), angle):
            out.append({**carried, **piece})
    return out


def _close_gaps(owner, level, cut):
    """Fill single pixels lost between touching parts; the outline would turn them into ink dots."""
    around = {(x + dx, y + dy) for x, y in owner for dx, dy in _NEAR} - owner.keys() - cut
    for x, y in sorted(around):
        near = [(x + dx, y + dy) for dx, dy in _NEAR]
        if all(key in owner for key in near):
            source = sorted(near, key=lambda key: level[key])[1]
            owner[x, y], level[x, y] = owner[source], level[source]


def _least_size(part) -> int:
    """Smallest sprite that shows a part: ``detail: true`` means 24px, a number names the size."""
    detail = part.get("detail", 0)
    return 24 if detail is True else int(detail)


def _shown(parts, size):
    """The parts that a sprite of this size shows. What is drawn on a skipped part goes with it."""
    shown, skipped = [], set()
    for part in parts:
        hosts = {name for field in ("on", "of") if field in part for name in (part[field], str(part[field]).partition(".")[0])}
        if size < _least_size(part) or hosts & skipped:
            skipped.add(part.get("id"))
        else:
            shown.append(part)
    return shown


def _material_tones(part, mask, faces, size, axis, vein, index):
    options = {"seed": int(part.get("seed", 0)) + index, "scale": float(part.get("facets", 1)), "vein": vein}
    if not faces:
        levels = material_mask(mask, size, part["material"], part.get("form"), axis, **options)
        return settle(levels) if size <= 32 and len(mask) >= 60 and part.get("form") != "cylinder" else levels
    levels, shown = {}, [face & mask for _, _, face in faces]
    for (_, tilt, _), area in zip(faces, shown):
        if area:  # a face is a plane unless the author asks for a rough one
            face = material_mask(area, size, part["material"], part.get("form", "face"), axis, tilt=tilt, **options)
            levels.update(settle(face) if size <= 32 and len(area) >= 30 else face)
    worn_seams(shown, levels, part["material"], size, options["seed"])
    return levels


def draw_shaded_parts(canvas: Canvas, x: int, y: int, palette: dict[str, RGBA], op: dict[str, Any]) -> None:
    check_parts(op)
    size = int(op.get("size", min(canvas.width, canvas.height)))
    if size < 8:
        raise ValueError("shaded_parts needs a size of at least 8")
    parts = _expand(_shown(op["parts"], size), float(op.get("angle", 0)))
    frame = _Frame(size, float(op.get("angle", 0)), parts, bool(op.get("fit", True)), op.get("margin"))
    chosen = {key: tones for key, value in op.get("colors", {}).items() if (tones := chosen_tones(key, value, palette))}
    colors = {**palette, **{key: chosen[key][2] if key in chosen else parse_color(value, palette) for key, value in op.get("colors", {}).items()}}
    masks: dict[str, Mask] = {}
    owner: dict[tuple[int, int], int] = {}
    level: dict[tuple[int, int], int] = {}
    ramps: dict[int, tuple[RGBA, ...]] = {}
    marks: dict[int, dict] = {}
    drop = max(1, round(size / 40))
    removed: Mask = set()

    for index, part in enumerate(parts):
        faces = []
        if part["shape"] == "prism":
            outline = _outline_points(part)
            faces = _box_faces([frame(p) for p in outline], [frame(p) for p in _far_side(outline, part)], size, part.get("facing") == "top")
            mask = set().union(*(face for _, _, face in faces))
        elif part["shape"] == "inset":
            mask = _erode(set(masks[part["of"]]), max(1, round(float(part["by"]) * frame.scale)))
        else:
            points = _outline_points(part)
            mask = set()
            for flip in ((False, True) if part.get("mirror") else (False,)):
                placed = [frame((GRID - px if flip else px, py)) for px, py in points]
                if part["shape"] == "ellipse" and (float(op.get("angle", 0)) % 90 == 0 or part["rx"] == part["ry"]):  # a circle has no tilt
                    placed = _snap(placed)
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
                level[key] = shift(level[key], int(part["tone"]))
            if part.get("id"):
                masks[part["id"]] = mask & owner.keys()
            continue
        form = part.get("form", "round")
        axis = [frame(p) for p in part["axis"]] if part.get("axis") else None
        surface = {"form": form, "axis": axis, "angle": float(op.get("angle", 0))}
        whole = mask
        leafy = is_leafy(part.get("texture"), size)
        if leafy and mask and not part.get("cut"):
            leaves = leafy_mask(mask, size, part["texture"], form, axis, fray=0.0 if "on" in part else 0.8)
            mask = set(leaves)
        elif part.get("texture") and mask:
            mask = roughen(mask, size, part["texture"], **surface)
        if part.get("id"):
            masks[part["id"]] = mask | masks.get(part["id"], set()) if part.get("joins") else mask
            masks.update((f"{part['id']}.{face}", set()) for face in ("side", *BOX_FACES) if faces)
            for face, _, area in faces:
                masks[f"{part['id']}.{face}"] |= area & mask
                if face in ("right", "bottom"):
                    masks[f"{part['id']}.side"] |= area & mask
        for group in part.get("group", ()):
            masks[group] = masks.get(group, set()) | mask
        if part.get("cut"):
            removed |= mask
            for key in mask:
                owner.pop(key, None)
                level.pop(key, None)
            continue
        if not mask:
            canvas.warnings.append(f"part {part.get('id', index)!r} covers no pixels at size {size}")
            continue
        if part.get("cast", True):
            # The notches of a ragged edge are in its shade too, or they would glow between the shingles.
            below = ({(px + k // 2, py + k) for px, py in mask for k in range(1, drop + 1)} | whole) - mask
            for key in below & owner.keys():
                level[key] = shift(level[key], -2 if key in whole else -1)
        base = parse_color(part["color"], colors)
        if part.get("material"):
            vein = parse_color(part["vein"], colors) if part.get("vein") else None
            ramps[index] = surface_ramp(base, op.get("light", "warm"), part["material"], vein)
            if part["color"] in chosen:
                ramps[index] = stretched(chosen[part["color"]], ramps[index] if vein else None)
            level.update(_material_tones(part, mask, faces, size, axis, vein is not None, index))
            owner.update(dict.fromkeys(mask, index))
            continue
        ramps[index] = ramp_for(base, op.get("light", "warm"), part.get("finish", "satin"))
        finish = part.get("finish", "satin")
        if leafy:
            ramps[index] = leafy_ramp(base, op.get("light", "warm"))
        tones = leaves if leafy else shade_mask(mask, size, form, finish, axis)
        if part.get("texture") and not leafy:
            if size >= MIN_SIZE:
                ramps[index] = texture_ramp(base, op.get("light", "warm"))
            tones, marks[index] = apply_texture(tones, size, part["texture"], **surface)
        if part["color"] in chosen:
            tones_of = stretched(chosen[part["color"]])[:LEVELS]
            ramps[index] = tones_of if len(ramps[index]) == LEVELS else (tones_of[0], *tones_of)
        level.update(tones)
        owner.update(dict.fromkeys(mask, index))

    _close_gaps(owner, level, removed)
    if "grip" in op:
        gx, gy = frame(op["grip"])
        canvas.attachments.append({"type": "item", "grip": [x + math.floor(gx), y + math.floor(gy)]})

    for index in marks:  # parts painted later cut blocks into new crumbs
        seen = {key: marks[index].get(key, 0) for key, one in owner.items() if one == index and marks[index]}
        marks[index] = quiet(level, seen)
    used: dict[RGBA, int] = {}
    for key, index in owner.items():
        tone = textured_tone(level[key], marks[index].get(key, 0)) if marks.get(index) else level[key]
        used[ramps[index][tone]] = used.get(ramps[index][tone], 0) + 1
    same = shared_colors(used)
    ramps = {index: tuple(same.get(color, color) for color in ramp) for index, ramp in ramps.items()}
    for (px, py), index in owner.items():
        if marks.get(index):
            paint_textured(canvas, x + px, y + py, ramps[index], level[px, py], marks[index].get((px, py), 0))
        else:
            paint(canvas, x + px, y + py, ramps[index], level[px, py])
