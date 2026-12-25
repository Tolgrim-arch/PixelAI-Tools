"""The ``face`` op: dialogue faces whose expression changes only brows, eyes, mouth and small marks.

Technique: the head is a tilted three-quarter plane, hair is a fan of tapered
locks with one broken shine band, line work is dark ink tinted by the material
it borders, and eyes and mouths are hand-placed stamps painted above the hair.
"""

from __future__ import annotations

from dataclasses import replace
from functools import lru_cache
import math

from pixelai.color import RGBA, parse_color
from pixelai.face_gear import GEAR, OUTFITS, draw_gear, draw_outfit
from pixelai.face_hair import CROWN, FRINGES, LENGTHS, back, fringe, sides, trace
from pixelai.face_parts import BROWS, EXPRESSIONS, EYE_ROW, EYES, IRISES, MARKS, MOUTHS, SHUT
from pixelai.tone_ramp import _from_oklch, to_oklch

SCALE = 0.62  # head units to pixels: the head frame is authored larger than the 32px canvas it lands on
HEADS = {
    # half outlines from temple to chin, facing the viewer
    "soft": ((14, -8), (14, 2), (12.6, 7), (8.8, 12), (5, 15.4), (2.2, 16.8)),
    "slim": ((13.4, -8), (13.4, 2), (11.8, 7.5), (7.6, 13), (3.9, 17), (2, 18)),
    "square": ((14, -8), (14, 5), (12.8, 11), (8.5, 15.8), (4.6, 17.8), (2, 18)),
    "round": ((14.4, -8), (14.8, 3), (13.4, 9), (9.4, 13.4), (4.6, 15.8), (1.2, 16.2)),
}
LIMIT = 32
TALL_GEAR = {"witch_hat": 6, "horns": 5, "cat_ears": 4, "crown": 4, "halo": 3, "hood": 4, "ribbon": 2}  # pixels the head moves down to make room
MARK_COLORS = {"B": "#ffffff", "b": "#bfe3f7", "d": "#6fa9d8", "R": "#d8344f", "r": "#f08a86", "W": "#ffffff", "k": "#5b6c93", "y": "#ffe27a"}


def _mix(a, b, share):
    return tuple(round(a[i] + (b[i] - a[i]) * share) for i in range(3)) + (255,)


@lru_cache(maxsize=256)
def hair_ramp(base: RGBA) -> tuple[RGBA, ...]:
    """Ink, deep, shade, base, light, shine. Darks turn toward wine, lights toward peach; chroma stays high."""
    light, chroma, hue = to_oklch(base)
    cold = 110 < hue < 300 and chroma > 0.03
    dark_hue, lit_hue = (290, 200) if cold else (5, 75)

    def tone(level, color, target, share):
        turn = (target - hue + 180) % 360 - 180
        return _from_oklch(level, color, (hue + max(-60, min(60, turn)) * share) % 360)

    dull = max(chroma, 0.018)
    room = 1 - light
    return (tone(min(0.20, light * .5), min(0.07, dull * .6), dark_hue, .8), tone(light * .57, dull * .85, dark_hue, .55),
            tone(light * .80, dull * .98, dark_hue, .3), (*base[:3], 255),
            tone(light + room * .34, chroma * .95, lit_hue, .35), tone(light + room * .66, chroma * .62, lit_hue, .6))


@lru_cache(maxsize=256)
def skin_ramp(base: RGBA) -> tuple[RGBA, ...]:
    """Line, deep, shade, base, light. Shadows of skin are redder and more saturated, never gray."""
    light, chroma, hue = to_oklch(base)
    red = (28 - hue + 180) % 360 - 180
    rich = 1 + .22 * max(0.0, min(1.0, (light - .55) / .3))  # brown skin already has the color its shadow needs

    def tone(level, color, share):
        return _from_oklch(level, color, (hue + red * share) % 360)

    return (tone(light * .36, chroma * .8, .8), tone(light * .72, chroma * 1.1 * rich, .75), tone(light * .885, chroma * rich, .5),
            (*base[:3], 255), tone(light + (1 - light) * .5, chroma * .8, -.35))


def polygon_mask(points):
    """Pixels whose center lies inside the polygon."""
    pixels = set()
    ys = [p[1] for p in points]
    for y in range(math.floor(min(ys)), math.ceil(max(ys)) + 1):
        row = y + 0.5
        cuts = sorted(a[0] + (row - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
                      for a, b in zip(points, [*points[1:], points[0]]) if (a[1] <= row) != (b[1] <= row))
        for left, right in zip(cuts[::2], cuts[1::2]):
            pixels.update((x, y) for x in range(math.ceil(left - 0.5), math.ceil(right - 0.5)))
    return pixels


class Sketch:
    """Pixels with the material that owns them, so lines can take the ink of what they border."""

    def __init__(self, origin, tilt):
        self.pixels: dict[tuple[int, int], RGBA] = {}
        self.owner: dict[tuple[int, int], str] = {}
        self.inks: dict[str, RGBA] = {}
        self.origin, self.turn = origin, (math.cos(tilt), math.sin(tilt))

    def head(self, point):
        """Head frame to canvas."""
        cos, sin = self.turn
        x, y = point[0] * SCALE, point[1] * SCALE
        return self.origin[0] + x * cos - y * sin, self.origin[1] + x * sin + y * cos

    def level(self, x, y):
        """Canvas pixel to head frame."""
        cos, sin = self.turn
        px, py = x + 0.5 - self.origin[0], y + 0.5 - self.origin[1]
        return (px * cos + py * sin) / SCALE, (py * cos - px * sin) / SCALE

    def body(self, point):
        """Shoulders do not tilt with the head."""
        return self.origin[0] + point[0] * SCALE, self.origin[1] + point[1] * SCALE

    def put(self, key, color, owner):
        self.pixels[key], self.owner[key] = color, owner

    def border(self, mask, ink, below=True):
        """One line around a mask, only where it covers another painted surface."""
        for x, y in mask:
            for near in ((x + 1, y), (x - 1, y), (x, y + 1)) + (((x, y - 1),) if below else ()):
                if near not in mask and near in self.pixels:
                    self.pixels[near] = ink


def _hair(sketch, locks, ramp, owner="hair"):
    """Paint locks back to front; each one is lit from the upper left and closed by one dark edge."""
    for number, lock in enumerate(locks):
        pixels = trace(replace(lock, width=lock.width * SCALE), sketch.head)
        for (x, y), (t, v) in pixels.items():
            hx, hy = sketch.level(x, y)
            tone = 3 if v < 0.42 else 2
            if (x + 1, y) not in pixels and lock.width > 5:
                tone = 2
            reach = math.hypot(hx - CROWN[0], (hy - CROWN[1]) * 1.15)
            wobble = (number * 7 % 5) * 0.55 + (x * 7 % 5) * 0.62
            if not lock.dark and tone == 3:
                if 9.5 + wobble < reach < 13.2 + wobble:
                    tone = 5 if v < 0.05 and (x * 3 + number) % 4 and 10.4 + wobble < reach < 12.8 + wobble else 4
                elif v < -0.55 and t > 0.35:
                    tone = 4
            elif lock.dark == 1 and tone == 3 and 10.5 + wobble < reach < 13 + wobble:
                tone = 5
            sketch.put((x, y), ramp[max(1 if lock.dark < 3 else 0, tone - lock.dark)], owner)
    return ramp


def _skin(sketch, op, ramp, turn):
    top = ((1.5, -22), (8, -20.8), (12.4, -16.5), (14.4, -11)) if op["hair_length"] == "bald" else ((4, -16.5), (10.5, -14.5), (13.6, -11))
    half = (*top, *HEADS[op["head"]])
    outline = [(x * (0.97 if turn > 0 else 1) + turn * (0.25 if y < 5 else 1.0), y) for x, y in half]
    outline += [(-x * (0.97 if turn < 0 else 1) + turn * (0.25 if y < 5 else 1.0), y) for x, y in reversed(half)]
    face = polygon_mask([sketch.head(p) for p in outline])
    neck = polygon_mask([sketch.body(p) for p in ((-5, 8), (5.5, 8), (5.5, 21), (8, 25), (-7.5, 25), (-5, 21))])
    for key in neck:
        sketch.put(key, ramp[1] if key[1] < sketch.origin[1] + 20.5 * SCALE else ramp[2], "skin")
    sketch.border(face, ramp[0])
    for x, y in face:
        hx, hy = sketch.level(x, y)
        tone = 2 if hx - turn * .6 > 11.2 - max(0, hy) * 0.42 else 3
        sketch.put((x, y), ramp[tone], "skin")
    return face


def _cast(sketch, face, ramp):
    """Shadow of the fringe on the forehead and of side locks on the cheek."""
    shaded = []
    for x, y in face:
        if sketch.owner.get((x, y)) == "skin":
            if any(sketch.owner.get(k) not in ("skin", None) for k in ((x, y - 1), (x, y - 2), (x + 1, y))):
                shaded.append((x, y))
    for key in shaded:
        sketch.pixels[key] = ramp[2]


def _eye(sketch, center, outer, shape, colors, iris, gaze):
    """``outer`` is 1 when the outer corner is on the right."""
    rows = EYES[shape]
    x0, y0 = math.floor(center[0]) - 2, math.floor(center[1]) - EYE_ROW
    inside, first = {}, None
    for r, row in enumerate(rows):
        for c, char in enumerate(row if outer > 0 else row[::-1]):
            key = (x0 + c, y0 + r)
            if char == "o":
                first = r if first is None else first
                inside[key] = r - first
            elif char != ".":
                sketch.put(key, colors[char], "eye")
    for key, depth in inside.items():
        sketch.put(key, colors["w" if depth == 0 else "W"], "eye")
    if not inside:
        return
    pattern = IRISES[iris]
    xs = [k[0] for k in inside]
    top = min(k[1] for k in inside)
    rows_free = max(k[1] for k in inside) - top + 1
    left = round((min(xs) + max(xs) + 1 - len(pattern[0])) / 2) + gaze[0]
    down = gaze[1] + (max(0, (rows_free - len(pattern)) // 2) if len(pattern) < 3 else 0)
    # A lowered lid hides the top of the iris; the catchlight must survive it.
    hidden = max(0, min(1, len(pattern) - rows_free))
    glints = 0
    for r, row in enumerate(pattern[hidden:]):
        for c, char in enumerate(row):
            key = (left + c, top + r + down)
            if char != "." and key in inside:
                sketch.put(key, colors[char], "eye")
                glints += char == "G"
    if not glints and (left, top + down) in inside:
        sketch.put((left, top + down), colors["G"], "eye")


def _stamp(sketch, rows, center, colors, slope=0.0, owner="mark"):
    wide = max(map(len, rows))
    x0, y0 = math.floor(center[0] - wide / 2 + 0.5), math.floor(center[1] - len(rows) / 2 + 0.5)
    for r, row in enumerate(rows):
        for c, char in enumerate(row):
            if char != ".":
                shift = math.floor((c - (wide - 1) / 2) * slope + 0.5)
                sketch.put((x0 + c, y0 + r + shift), colors[char], owner)


def _line(points):
    out = []
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        steps = max(1, math.ceil(max(abs(bx - ax), abs(by - ay))))
        out += [(math.floor(ax + (bx - ax) * i / steps), math.floor(ay + (by - ay) * i / steps)) for i in range(steps + 1)]
    return list(dict.fromkeys(out))


def _pair(value):
    return tuple(value) if isinstance(value, (list, tuple)) else (value, value)


def _choice(name, value, options):
    if value not in options:
        raise ValueError(f"face: unknown {name} {value!r}. Choose from {', '.join(options)}")
    return value


def _settings(op):
    out = {"head": "soft", "hair_style": "sweep", "hair_length": "bob", "eyes": "round", "outfit": "shirt", "facing": "left",
           "expression": "neutral", **{k: v for k, v in op.items() if v is not None}}
    _choice("head", out["head"], HEADS)
    _choice("hair_style", out["hair_style"], FRINGES)
    _choice("hair_length", out["hair_length"], LENGTHS)
    _choice("eyes", out["eyes"], EYES)
    _choice("outfit", out["outfit"], OUTFITS)
    _choice("facing", out["facing"], ("left", "right", "front"))
    _choice("expression", out["expression"], EXPRESSIONS)
    gear = out.get("gear") or []
    out["gear"] = [gear] if isinstance(gear, str) else list(gear)
    for name in out["gear"]:
        _choice("gear", name, GEAR)
    return out


def draw_face(canvas, x, y, palette, op):
    """Draw one face; ``width`` and ``height`` crop the bust, the pixel scale of the features never changes."""
    op = _settings(op)
    width, height = int(op.get("width", canvas.width - x)), int(op.get("height", canvas.height - y))
    if max(width, height) > LIMIT:
        raise ValueError(f"face draws a 32x32 portrait and got {width}x{height}: use a 32x32 canvas, or set width and height to 32 to place it in a bigger scene")

    def color(name, default):
        return parse_color(op.get(name, default), palette)

    hair_color, skin_color = color("hair", "#b5603f"), color("skin", "#f7cfa6")
    hair, skin = hair_ramp(hair_color), skin_ramp(skin_color)
    tips = hair_ramp(color("hair_tips", op.get("hair", "#b5603f")))
    ink = _mix(hair[0], (20, 12, 26), .45)
    turn = {"left": -1.6, "right": 1.6, "front": 0.0}[op["facing"]]
    tilt = math.radians(float(op.get("tilt", {"left": -8, "right": 8, "front": 0}[op["facing"]])))
    tall = max((TALL_GEAR.get(name, 0) for name in op["gear"]), default=0)
    if op["hair_length"] == "buns":
        tall = max(tall, 2)
    origin = (width / 2, 15.5 + float(op.get("drop", tall)))
    sketch = Sketch(origin, tilt)

    # 1. back to front: hair behind, body, head
    long_hair = op["hair_length"] in ("shoulder", "long")
    _hair(sketch, back(op["hair_length"]), tips if long_hair else hair, "back")
    draw_gear(sketch, op, "behind", color, hair, skin, ink)
    behind = set(sketch.pixels)
    outfit = draw_outfit(sketch, op, color, skin)
    face = _skin(sketch, op, skin, turn)
    draw_outfit(sketch, op, color, skin, collar=True)
    draw_gear(sketch, op, "face", color, hair, skin, ink)

    # 2. hair over the face
    under = dict(sketch.owner)
    if op["hair_length"] != "bald":
        style = op["hair_style"]
        dome = {k for k in polygon_mask([sketch.head(p) for p in _dome(style)])}
        for key in dome:
            hx, _ = sketch.level(*key)
            sketch.put(key, hair[3 if abs(hx) < 7 else 2], "hair")
        _hair(sketch, sides(op["hair_length"]), hair)
        _hair(sketch, fringe(style), hair)
    for key, owner in under.items():  # thin line where hair crosses the body, softer on the face
        if sketch.owner[key] == owner and owner != "hair":
            kx, ky = key
            if any(sketch.owner.get(k) == "hair" for k in ((kx + 1, ky), (kx - 1, ky), (kx, ky - 1))):
                if owner in ("cloth", "back"):
                    sketch.pixels[key] = hair[0] if owner == "cloth" else hair[1]
                elif key not in face:
                    sketch.pixels[key] = skin[0]
    draw_gear(sketch, op, "front", color, hair, skin, ink)
    _cast(sketch, face, skin)

    _expression(sketch, op, color, hair, skin, ink, turn, tilt, face)
    draw_gear(sketch, op, "top", color, hair, skin, ink)

    # 3. outline, tinted by the material it closes
    if op.get("outline", True):
        for (px, py) in list(sketch.pixels):
            if sketch.owner[px, py] == "float":
                continue
            for near in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)):
                if near not in sketch.pixels:
                    canvas_ink = {"skin": skin[0], "cloth": outfit[0]}.get(sketch.owner[px, py], ink)
                    if 0 <= near[0] < width and 0 <= near[1] < height:
                        canvas.set_pixel(x + near[0], y + near[1], canvas_ink)
    for (px, py), tone in sketch.pixels.items():
        if 0 <= px < width and 0 <= py < height:
            canvas.set_pixel(x + px, y + py, tone)


def _dome(style):
    """Scalp mass below the front locks, so no gap shows skin above the hairline."""
    low = -11 if style in ("none", "short") else -9
    if style == "curtain":  # the parting shows the forehead
        return [(-16.5, 0), (-17, -8), (-14, -16), (-8, -21), (0, -22.5), (9, -21), (15, -16), (17.5, -8), (16.5, 0),
                (13, -5), (7, -12), (0.5, -15.5), (-6, -12), (-13, -5)]
    return [(-16.5, 0), (-17, -8), (-14, -16), (-8, -21), (0, -22.5), (9, -21), (15, -16), (17.5, -8), (16.5, 0),
            (13.5, -4), (12, low), (0, low - 2), (-12, low), (-13.5, -4)]


def _expression(sketch, op, color, hair, skin, ink, turn, tilt, face):
    mood = EXPRESSIONS[op["expression"]]
    slope = math.tan(tilt)
    iris = color("eye_color", "#7a45c4")
    light, chroma, hue = to_oklch(iris)
    right_iris = color("eye_color_right", op.get("eye_color", "#7a45c4"))
    line = _mix(skin[1], skin[0], .55)

    if mood.get("shade") or op.get("shade"):  # face in shadow: only the eyes stay lit
        cold = (70, 40, 90)
        for key in face:
            if sketch.owner[key] == "skin" and sketch.level(*key)[1] < 7 + sketch.level(*key)[0] * .35:
                sketch.pixels[key] = _mix(sketch.pixels[key], cold, .42)

    blush = max(mood.get("blush", 0), int(op.get("blush", 0)))
    if blush:
        pink = _mix(skin[3], (240, 88, 92), .36)
        for side in (-1, 1):
            bx, by = sketch.head((side * 8.5 + turn * .8, 6.2))
            for dx in range(-3, 4):
                for dy in range(0, 2 if blush < 3 else 3):
                    key = (math.floor(bx) + dx + dy, math.floor(by) + dy)
                    solid = abs(dx) < 3 if blush > 1 else (dx + dy) % 2 == 0 and abs(dx) < 3
                    if solid and sketch.owner.get(key) == "skin" and key in face:
                        sketch.pixels[key] = pink
    # nose: a lit bridge and one shade pixel on the far side, no outline
    nx, ny = (math.floor(v) for v in sketch.head((turn * 1.5, 5.2)))
    side = -1 if turn <= 0 else 1
    for key, tone in (((nx, ny), 4), ((nx + side, ny + 1), 1)):
        if sketch.owner.get(key) == "skin":
            sketch.pixels[key] = skin[tone]

    own, shapes = op["eyes"], _pair(mood.get("eyes"))
    pupils = mood.get("iris") or op.get("iris") or "normal"
    _choice("iris", pupils, IRISES)
    gaze = mood.get("gaze") or op.get("gaze") or ((-1 if turn < 0 else 1 if turn > 0 else 0), 0)
    brows = _pair(mood["brow"])
    heavy = bool(op.get("heavy_brows"))
    brow_color = _mix(hair[1], ink, .6) if op["hair_length"] != "bald" else skin[0]
    for index, side in enumerate((-1, 1)):
        ex = side * 8.2 + turn * .9
        center = sketch.head((ex, 0))
        base = right_iris if index else iris
        light, chroma, hue = to_oklch(base)
        tones = {"K": ink, "k": _mix(ink, hair[2], .45), "s": skin[1], "W": (255, 255, 255, 255), "w": (203, 206, 228, 255),
                 "G": (255, 255, 255, 255), "P": _mix(_from_oklch(light * .38, chroma * .6, hue), ink, .3),
                 "D": _from_oklch(light * .58, chroma * .85, hue), "I": (*base[:3], 255),
                 "L": _from_oklch(light + (1 - light) * .45, chroma * .9, hue)}
        shape = shapes[index] or own
        if side in op.get("_covered", ()):
            continue
        _eye(sketch, center, side, shape, tones, pupils, gaze)
        points = [sketch.head((ex + side * bx, by)) for bx, by in BROWS[brows[index]]]
        stroke = _line(points)
        for number, key in enumerate(stroke):
            sketch.put(key, brow_color, "brow")
            if heavy and number < len(stroke) * .75:
                sketch.put((key[0], key[1] + 1), brow_color, "brow")

    mouth = op.get("mouth") or mood["mouth"]
    _choice("mouth", mouth, MOUTHS)
    lips = {"m": line, "M": _from_oklch(.36, .085, 8), "T": _from_oklch(.62, .13, 18), "W": (255, 250, 246, 255), "w": (206, 200, 216, 255), "r": skin[4]}
    if len(MOUTHS[mouth]) > 3:
        lips["m"] = _mix(skin[0], skin[1], .3)
    _stamp(sketch, MOUTHS[mouth], sketch.head((turn * .9, 10.6)), lips, slope, "mouth")
    _marks(sketch, mood.get("marks", []), turn, face)


def _marks(sketch, marks, turn, face):
    colors = {k: parse_color(v, {}) for k, v in MARK_COLORS.items()}
    for mark in marks:
        if mark == "stream":  # crying rivers: they leave each eye and follow the cheek
            for side in (-1, 1):
                sx, sy = sketch.head((side * 9 + turn * .9, 2))
                for i in range(40):
                    y = math.floor(sy) + i
                    bend = math.floor(side * min(3.0, i * .42) + sx)
                    for dx, char in ((-1, "b"), (0, "B"), (1, "d")):
                        sketch.put((bend + dx, y), colors[char], "mark")
        elif mark == "tear":
            for side in (-1, 1):
                _stamp(sketch, MARKS["tear"], sketch.head((side * 10 + turn * .9, 6 + (side > 0))), colors)
        else:
            spot = {"drop": (13.5, 6), "vein": (11, -13), "bubble": (6 + turn, 8.5), "heart": (15, -15), "question": (17, -17), "shock": (0, -14)}[mark]
            _stamp(sketch, MARKS[mark], sketch.head(spot), colors)


def face_vocabulary():
    """One line per choice, for the guide; built from the tables so it cannot go stale."""
    choices = {"expression": EXPRESSIONS, "hair_style": FRINGES, "hair_length": LENGTHS, "eyes": [k for k in EYES if k not in SHUT | {"blank"}],
               "outfit": OUTFITS, "gear (list)": GEAR, "mouth": MOUTHS}
    return [f"{name}: {' | '.join(options)}" for name, options in choices.items()]
