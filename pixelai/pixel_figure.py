"""The ``pixel_figure`` op: a 16x16 character written as rows of letters.

At this size every pixel is a decision, so nothing is scaled or traced. The rows
hold the body (14x14 or less); the op colors it from material ramps and closes it
with one line of dark ink tinted by the material it borders.
"""

from __future__ import annotations

from functools import lru_cache
import re

from pixelai.acting import advance, pose_at
from pixelai.acting_marks import fading, marks, over_ground, role_color
from pixelai.cel_parts import STYLES, ink_tones, luma
from pixelai.color import parse_color
from pixelai.face import hair_ramp
from pixelai.figure_views import BEHIND, TURNED, relit, turned_over
from pixelai.pose_registration import attach_pose
from pixelai.pixel_actor import INK, SIDES, Actor, into_the_cell, nearest

LIMIT = 32
IDLES = ("breathe", "hover")
_TONE = re.compile(r"(.+?)([+-][12])?$")


def check_rows(rows, letters):
    if not isinstance(rows, list) or not rows or not all(isinstance(row, str) for row in rows):
        raise ValueError("pixel_figure requires 'rows': a list of equally long strings, '.' for empty")
    wide = len(rows[0])
    for index, row in enumerate(rows):
        if len(row) != wide:
            raise ValueError(f"pixel_figure row {index} has {len(row)} letters and row 0 has {wide}: {row!r}")
        unknown = set(row) - set(letters) - {"."}
        if unknown:
            raise ValueError(f"pixel_figure row {index} uses {sorted(unknown)[0]!r}, which is not in 'map'")
    if wide > LIMIT - 2 or len(rows) > LIMIT - 2:
        raise ValueError(f"pixel_figure is for sprites up to {LIMIT}x{LIMIT}: at most {LIMIT - 2} rows and columns plus the outline")


class Paint:
    """Colors of the typed letters: a tone and the ink that closes it."""

    def __init__(self, palette, op):
        self.letters, self.colors = op.get("map", {}), op.get("colors", {})
        self.style = op.get("style", "cel")
        if self.style not in STYLES:
            raise ValueError(f"pixel_figure: unknown style {self.style!r}. Choose from {', '.join(STYLES)}")
        self.palette, self.accent, self.burn = palette, op.get("accent"), set(op.get("burn", ""))
        self.dark = ink_tones(self.color(op.get("tint", "#6a5a8c")))
        self.fixed = self.color(op["line"]) if op.get("line") and self.style == "cel" else None
        self.known = {}

    def color(self, name):
        return parse_color(self.colors.get(name, name), self.palette)

    def material(self, name, step, burning=False):
        """Tone and ink of a material some steps lighter or darker than its color."""
        glow = name == "glow"
        ramp = hair_ramp(self.color(self.accent if glow and self.accent else name))
        tone, ink = ramp[max(1, min(5, 3 + step))], ramp[0]
        if self.style == "ink" and burning:
            tone, ink = hair_ramp(self.color(self.accent or "#ff4060"))[3], self.dark[0]
        elif self.style == "ink" and not glow:
            base = 0 if luma(ramp[3]) < 70 or name == "skin" else 1 if luma(ramp[3]) < 165 else 2
            tone, ink = self.dark[max(0, min(3, base + step))], self.dark[0]
        return tone, self.fixed or ink

    def __call__(self, letter, step=0):
        if (letter, step) not in self.known:
            name, own = _TONE.match(self.letters[letter]).groups()
            tone, ink = self.material(name, int(own or 0) + (0 if step == INK else step), letter in self.burn)
            self.known[letter, step] = (ink if step == INK else tone), ink
        return self.known[letter, step]


@lru_cache(maxsize=64)
def _actor(rows, joints, letters, lid, behind):
    steps = {letter: int(_TONE.match(value).group(2) or 0) for letter, value in letters}
    rows, joints = ([row[::-1] for row in grid] if behind else list(grid) for grid in (rows, joints))
    return Actor(rows, joints, steps, {letter for letter, value in letters if value.startswith("glow")}, lid, behind)


def drawing_of(op, view=None):
    """The op with the rows, joints and letters that a view shows. From behind a figure has a drawing of its own."""
    if view != BEHIND:
        return op
    if "back" not in op:
        raise ValueError("pixel_figure needs 'back' to be seen from behind: {\"rows\": [...], \"joints\": [...]} with the letters of 'map'")
    return {**op, **op["back"], "map": {**op.get("map", {}), **op["back"].get("map", {})}}


def actor_of(op, behind=False):
    """The posable figure of an op. ``joints`` says which part each pixel belongs to."""
    if "joints" not in op:
        raise ValueError("pixel_figure needs 'joints' to act: a grid like 'rows' that names the part of every pixel. "
                         "`pixelai guide --op pixel_figure` lists the letters and `pixelai figures` the recipes that already have it")
    check_rows(op.get("rows"), op.get("map", {}))
    return _actor(tuple(op["rows"]), tuple(op["joints"]), tuple(sorted(op["map"].items())), op.get("acting", {}).get("lid"), behind)


def posed(op, pose, details=None):
    """Pixels of one pose around the figure's own grid: the drawing, and the marks behind and in front of it."""
    view = pose.get("view")
    actor = actor_of(op, view == BEHIND)
    cells, owner, places = actor.pose(pose)
    eyes = [q for q, who in owner.items() if who in "FE"] or list(cells)
    xs, ys = [x for x, _ in cells], [y for _, y in cells]
    places.update(box=(min(xs), min(ys), max(xs), max(ys)), eye=(max(x for x, _ in eyes) + 1, nearest(sum(y for _, y in eyes) / len(eyes))))
    layers = [cells, *marks(pose, places, 1)]
    if view in TURNED:
        layers, owner = [turned_over(layer, actor.axis) for layer in layers], turned_over(owner, actor.axis)
    if view == "left":
        layers[0] = relit(layers[0], owner, lambda letter: _TONE.match(op["map"][letter]).group(1))
    cells = fading(layers[0], float(pose.get("fade", 0)))
    if details is not None:
        details.update(owners={p: owner[p] for p in cells}, places=places, bones=actor.parts,
                       sole=actor.floor, mirror_sum=round(2 * actor.axis))
    return cells, *layers[1:]


def draw_pixel_figure(canvas, x, y, palette, op, frame=0, total=1):
    rows, letters = op.get("rows"), op.get("map", {})
    check_rows(rows, letters)
    paint = Paint(palette, op)
    left = x + int(op.get("dx", (canvas.width - len(rows[0])) // 2))
    top = y + int(op.get("dy", canvas.height - 1 - len(rows)))
    if op.get("act") or "pose" in op:
        pose = pose_at(op, frame) if op.get("act") else op["pose"]
        op = drawing_of(op, pose.get("view"))
        _draw_posed(canvas, Paint(palette, op), op, pose, x, y)
        return
    beat = 1 if op.get("idle") and total > 1 and frame % total >= total / 2 else 0
    idle = op.get("idle_kind", "breathe")
    if idle not in IDLES:
        raise ValueError(f"pixel_figure: unknown idle_kind {idle!r}. Choose from {', '.join(IDLES)}")
    waist = int(op.get("waist", max(1, len(rows) - 4)))
    body = {}
    for r, row in enumerate(rows):
        if beat and idle == "breathe" and r == waist:
            continue  # the chest sinks one pixel onto the hips; the feet stay
        down = beat if idle == "breathe" and r < waist else -beat if idle == "hover" else 0
        for c, letter in enumerate(row):
            if letter != ".":
                body[left + c, top + r + down] = paint(letter)
    _draw_cells(canvas, body, op.get("outline", True))


def _draw_cells(canvas, body, outline=True, over=()):
    if outline:
        for (px, py), (_, ink) in body.items():
            for a, b in SIDES:
                near = px + a, py + b
                if near not in body and near not in over and canvas.in_bounds(*near):
                    canvas.set_pixel(*near, ink)
    for key, (tone, _) in body.items():
        canvas.set_pixel(*key, tone)


def _draw_posed(canvas, paint, op, pose, left, top):
    """A posed figure stands on the ground with its body, not its weapon, in the middle: a game can flip it in place.

    ``below`` keeps rows free under that ground: on a map, a blow toward the viewer passes in front of the feet.
    """
    view, last = pose.get("view"), top + canvas.height - 1 - int(op.get("below", 0))
    left += nearest((canvas.width - 1) / 2 - actor_of(op, view == BEHIND).axis)
    top = last - len(op["rows"]) + nearest(advance(pose)[1])
    details = {} if op.get("act") else None
    cells, *layers = posed(op, pose, details)
    if details:
        attach_pose(canvas, pose=pose, origin=(left, top), **details)
    behind, front = (over_ground(layer, last - top, view) for layer in layers)
    if not op.get("act"):
        left += into_the_cell([px + left for px, _ in cells], canvas.width)

    def spots(layer):
        return {(px + left, py + top): paint.material(role_color(role, paint.colors, op.get("acting")), step) for (px, py), (role, step) in layer.items()}

    body = {(px + left, py + top): paint(*value) for (px, py), value in cells.items()}
    for (px, py), (tone, _) in spots(behind).items():
        if (px, py) not in body and canvas.in_bounds(px, py):
            canvas.set_pixel(px, py, tone)
    _draw_cells(canvas, body, op.get("outline", True))
    light = spots(front)
    solid = {q: value for q, value in light.items() if pose.get("ball")}
    _draw_cells(canvas, solid)
    for (px, py), (tone, _) in light.items():
        if (px, py) not in solid and canvas.in_bounds(px, py):
            canvas.set_pixel(px, py, tone)
