"""Clothes and accessories for the ``face`` op, as flat planes with one shade side and colored ink."""

from __future__ import annotations

import math

OUTFITS = ("shirt", "turtleneck", "robe", "armor", "hoodie", "scarf", "sailor", "bare")
GEAR = ("elf_ears", "cat_ears", "horns", "glasses", "headband", "witch_hat", "flower", "eyepatch", "scar", "freckles", "beard",
        "mustache", "crown", "ribbon", "earrings", "hood", "wrinkles", "face_paint", "halo")


def _plane(sketch, points, ramp, owner="cloth", frame="body", shade=None, line=True, light=None):
    """Fill a polygon with base tone, a shaded right side and an optional lit edge."""
    from pixelai.face import polygon_mask

    mask = polygon_mask([getattr(sketch, frame)(p) for p in points])
    if line:
        sketch.border(mask, ramp[0])
    if not mask:
        return mask
    xs = [k[0] for k in mask]
    left, wide = min(xs), max(1, max(xs) - min(xs))
    top = min(k[1] for k in mask)
    tall = max(1, max(k[1] for k in mask) - top)
    for x, y in mask:
        tone = 3
        # The terminator leans and steps by whole clusters; a vertical cut would read as two fabrics.
        lean = 0.0 if wide < 14 else (0.16 - (y - top) / tall * 0.30 + 0.05 * ((y // 3) % 3 == 1))
        if (x - left) / wide > (0.72 if shade is None else shade) + lean or (x + 1, y) not in mask:
            tone = 2
        elif (x, y - 1) not in mask and light is not False:
            tone = 4
        sketch.put((x, y), ramp[tone], owner)
    return mask


def _stroke(sketch, points, color, frame="body", owner="cloth", only=None):
    from pixelai.face import _line

    for key in _line([getattr(sketch, frame)(p) for p in points]):
        if key in sketch.pixels and (only is None or sketch.owner[key] in only):
            sketch.put(key, color, owner)


def draw_outfit(sketch, op, color, skin, height, collar=False):
    from pixelai.face import hair_ramp

    kind = op["outfit"]
    ramp = hair_ramp(color("cloth", "#4f6f9a"))
    trim = hair_ramp(color("trim", "#e8dcc0"))
    low = height - sketch.origin[1] + 2
    waist = 14 + max(0, low - 52) * .25
    body = [(-8, 21.5), (8, 21.5), (15, 24), (20, 27), (19, 40), (15.5, 52), (waist + 2, low), (-waist - 2, low), (-15.5, 52), (-19, 40), (-20, 27), (-15, 24)]
    if not collar:
        if kind == "bare":
            _plane(sketch, body, skin + (skin[4],), "skin")
            _stroke(sketch, ((-9, 26), (-3, 27.5)), skin[2], owner="skin")
            _stroke(sketch, ((3, 27.5), (9, 26)), skin[2], owner="skin")
            return skin
        for side in (-1, 1):  # arms hang behind the torso, clear of the waist
            arm = ((side * 13, 23.5), (side * 20, 26), (side * 24, 31), (side * 26, 41), (side * 27.5, max(low, 54)), (side * 19, max(low, 54)), (side * 17, 36))
            _plane(sketch, arm, ramp, shade=.75 if side < 0 else .35)
        torso = _plane(sketch, body, ramp)
        for side in (-1, 1):
            _stroke(sketch, ((side * 11, 27), (side * 14, 31)), ramp[2])
            if low > 48:  # cloth pulls toward the waist
                _stroke(sketch, ((side * 13, 46), (side * 7, 49)), ramp[2 if side < 0 else 1])
        if low > 54:
            belt = hair_ramp(color("belt", "#6a4a3a"))
            for x, y in torso:
                row = y - math.floor(sketch.origin[1] + 51)
                if 0 <= row < 3:
                    sketch.put((x, y), belt[(4, 3, 2)[row] if x < sketch.origin[0] + 6 else 2], "cloth")
        return ramp
    if kind == "shirt":
        _plane(sketch, ((-6, 20.5), (6.5, 20.5), (1, 30), (-1, 30)), skin + (skin[4],), "skin", line=False, light=False)
        _plane(sketch, ((-6, 19), (-9, 23), (-7, 29), (-.5, 31)), trim, shade=.9)
        _plane(sketch, ((6.5, 19), (9.5, 23), (7.5, 29), (.5, 31)), trim, shade=.35)
    elif kind == "sailor":
        _plane(sketch, ((-7, 20), (-16, 24), (-13, 32), (-1, 33)), trim, shade=.9)
        _plane(sketch, ((7, 20), (16, 24), (13, 32), (1, 33)), trim, shade=.4)
        _stroke(sketch, ((-14, 25.5), (-11.5, 30.5), (-3, 31.5)), ramp[3])
        _stroke(sketch, ((14, 25.5), (11.5, 30.5), (3, 31.5)), ramp[2])
        _plane(sketch, ((-6, 30), (0, 32), (6, 30), (7, 37), (0, 34.5), (-7, 37)), hair_ramp(color("accent", "#c8384a")))
    elif kind == "turtleneck":
        _plane(sketch, ((-7.5, 17.5), (-3, 19), (3, 19), (8, 17.5), (8.5, 25), (-8, 25)), ramp, shade=.6)
        for x in (-4.5, -1, 2.5, 5.5):
            _stroke(sketch, ((x, 20.5), (x, 24)), ramp[2 if x < 2 else 1])
    elif kind == "robe":
        accent = hair_ramp(color("accent", "#e0b24a"))
        _plane(sketch, ((-9, 18), (-5, 21), (0, 31), (-3, 33), (-14, 25)), ramp, shade=.95)
        _plane(sketch, ((9.5, 18), (5.5, 21), (0, 31), (3, 33), (14, 25)), ramp, shade=.2)
        _stroke(sketch, ((-6, 21.5), (-.5, 31)), trim[3])
        _stroke(sketch, ((6, 21.5), (.5, 31)), trim[2])
        gem = _plane(sketch, ((-3, 30), (0, 27.5), (3, 30), (0, 33.5)), accent, shade=.6)
        if gem:
            x, y = min(gem, key=lambda k: (k[1], k[0]))
            sketch.put((x, y + 1), (255, 255, 255, 255), "cloth")
    elif kind == "armor":
        metal = hair_ramp(color("trim", "#aeb7c6"))
        _plane(sketch, ((-8.5, 17.5), (-3, 20.5), (4, 20.5), (9, 17.5), (10, 25), (0, 28), (-10, 25)), metal, shade=.6)
        for side in (-1, 1):
            _plane(sketch, ((side * 9, 25), (side * 18, 23.5), (side * 25, 28), (side * 27, 36), (side * 12, 33)), metal, shade=.55 if side < 0 else .3)
            _stroke(sketch, ((side * 12, 30.5), (side * 25, 33)), metal[1])
            _stroke(sketch, ((side * 13, 26), (side * 18, 25)), metal[5 if side < 0 else 4])
    elif kind == "hoodie":
        _plane(sketch, ((-6, 21), (-13, 17.5), (-15, 23), (-7, 29), (0, 30.5), (0, 27)), ramp, shade=.95)
        _plane(sketch, ((6, 21), (13.5, 17.5), (15.5, 23), (8, 29), (0, 30.5), (0, 27)), ramp, shade=.3)
        _stroke(sketch, ((-3.5, 30), (-4, 37)), trim[4])
        _stroke(sketch, ((4, 30), (4.5, 36)), trim[3])
    elif kind == "scarf":
        cloth = hair_ramp(color("accent", "#c8384a"))
        _plane(sketch, ((3, 25), (10, 25), (11, 40), (5, 41)), cloth, shade=.5)
        _plane(sketch, ((-11, 17), (-3, 20), (4, 20), (12, 16.5), (13, 23), (6, 28), (-5, 28), (-12, 24)), cloth, shade=.65)
        _stroke(sketch, ((-10, 21.5), (-2, 24), (6, 23.5)), cloth[1])
        _stroke(sketch, ((-6, 26), (2, 26.5)), cloth[2])
    return ramp


def draw_gear(sketch, op, stage, color, hair, skin, ink):
    """``stage`` is behind (back hair), face, front (over the hair) or top (over the eyes)."""
    from pixelai.face import _line, _mix, hair_ramp, polygon_mask

    gear = op["gear"]
    accent = hair_ramp(color("accent", "#c8384a"))
    trim = hair_ramp(color("trim", "#e8dcc0"))
    bone = hair_ramp(color("horn_color", "#c9b79a"))

    def has(name, at):
        return name in gear and stage == at

    def dots(points, tone, owner="skin"):
        for p in points:
            key = tuple(math.floor(v) for v in sketch.head(p))
            if sketch.owner.get(key) == "skin":
                sketch.put(key, tone, owner)

    if has("halo", "behind"):
        for i in range(120):
            a = i / 120 * math.tau
            key = tuple(math.floor(v) for v in sketch.head((1 + 13 * math.cos(a), -24 + 3.2 * math.sin(a))))
            sketch.put(key, (255, 226, 122, 255) if math.sin(a) < .4 else (255, 247, 205, 255), "float")
    if has("hood", "behind"):
        cloth = hair_ramp(color("cloth", "#4f6f9a"))
        _plane(sketch, ((-22, 24), (-24, 4), (-21, -14), (-11, -25), (1, -29), (13, -25), (22, -14), (25, 4), (23, 24)), cloth, "gear", "head")
        _plane(sketch, ((-19, 24), (-20, 2), (-17, -13), (-8, -22), (1, -24), (10, -22), (18, -13), (21, 2), (20, 24)),
               (cloth[0], cloth[0], cloth[1], cloth[1], cloth[1], cloth[1]), "gear", "head", line=False)
    if has("cat_ears", "front"):
        for side in (-1, 1):
            _plane(sketch, ((side * 5, -20), (side * 8, -25), (side * 14.5, -30), (side * 17, -21), (side * 16, -13), (side * 10, -17)), hair, "hair", "head",
                   shade=.6 if side < 0 else .35)
            _plane(sketch, ((side * 9.5, -20), (side * 13.5, -26), (side * 15, -17)), (skin[1], skin[1], skin[1], skin[2], skin[2]), "hair", "head", line=False)
    if "elf_ears" in gear and stage == "front":
        for side in (-1, 1):
            _plane(sketch, ((side * 13.5, -1.5), (side * 18, -4.5), (side * 24, -7), (side * 19.5, 1), (side * 14, 4.5)), (skin[0], skin[1], skin[2], skin[3], skin[4]), "skin", "head",
                   shade=.8 if side < 0 else .3)
            _stroke(sketch, ((side * 15.5, .5), (side * 20, -3.5)), skin[1], "head", "skin")
    if has("earrings", "front"):
        gold = hair_ramp((224, 178, 74, 255))
        for side in (-1, 1):
            _plane(sketch, ((side * 14, 9), (side * 16.5, 11), (side * 15, 15), (side * 12.5, 12)), gold, "gear", "head")
    if has("horns", "front"):
        for side in (-1, 1):
            _plane(sketch, ((side * 7, -18), (side * 12.5, -15), (side * 19, -18), (side * 22, -25), (side * 20.5, -31), (side * 17, -25), (side * 12, -23)), bone, "gear", "head",
                   shade=.7 if side < 0 else .45)
            for a, b in (((12, -22), (13.5, -17)), ((16, -23.5), (18.5, -19))):
                _stroke(sketch, ((side * a[0], a[1]), (side * b[0], b[1])), bone[1], "head", "gear", ("gear",))
    if has("headband", "front"):
        _plane(sketch, ((-17.5, -9), (-10, -11.5), (0, -12.5), (10, -11.5), (18, -9), (17.8, -5), (10, -7.8), (0, -8.8), (-10, -7.8), (-17.3, -5)), accent, "gear", "head", shade=.75)
    if has("crown", "front"):
        gold = hair_ramp((226, 176, 66, 255))
        _plane(sketch, ((-12, -17), (-14, -27), (-7.5, -22), (0, -30), (7.5, -22), (15, -27), (13, -17), (0, -14.5)), gold, "gear", "head", shade=.65)
        _plane(sketch, ((-2, -19.5), (0, -22), (2, -19.5), (0, -17)), accent, "gear", "head")
    if has("witch_hat", "front"):
        cloth = hair_ramp(color("hat_color", op.get("cloth", "#4f6f9a")))
        _plane(sketch, ((-12, -17.5), (-8.5, -27.5), (-4, -34.5), (4, -38), (13, -36.5), (17, -32.5), (10, -33), (11.5, -26.5), (14, -17.5)), cloth, "gear", "head", shade=.6)
        _stroke(sketch, ((-4, -30.5), (2, -29), (8, -32)), cloth[1], "head", "gear")
        _plane(sketch, ((-13, -22.5), (0, -20.5), (14.5, -22.5), (15, -16.5), (0, -14.5), (-14, -16.5)), accent, "gear", "head", shade=.7)
        _plane(sketch, ((-29, -12.5), (-24, -16.5), (-13, -18), (0, -16.5), (14, -18), (25, -16.5), (30, -12.5), (20, -11), (8, -12.5), (0, -13), (-8, -12.5), (-20, -11)), cloth, "gear", "head", shade=.72)
    if has("flower", "front"):
        petal = accent
        cx, cy = 12, -14
        for i in range(5):
            a = i / 5 * math.tau - 1.57
            _plane(sketch, [(cx + 3.1 * math.cos(a) + 2.4 * math.cos(b / 8 * math.tau), cy + 3.1 * math.sin(a) + 2.4 * math.sin(b / 8 * math.tau)) for b in range(8)], petal, "gear", "head")
        _plane(sketch, ((cx - 1.5, cy - 1.5), (cx + 1.5, cy - 1.5), (cx + 1.5, cy + 1.5), (cx - 1.5, cy + 1.5)), hair_ramp((240, 200, 90, 255)), "gear", "head", line=False)
    if has("ribbon", "front"):
        for side in (-1, 1):
            _plane(sketch, ((1, -21), (1 + side * 8, -27), (1 + side * 11, -22), (1 + side * 9, -16)), accent, "gear", "head", shade=.6 if side < 0 else .3)
        _plane(sketch, ((-1, -23.5), (3, -23.5), (3.5, -18.5), (-1.5, -18.5)), accent, "gear", "head")
    if has("freckles", "face"):
        dots([(-11, 5), (-9, 6), (-7, 5), (6, 5), (8, 6), (10, 5)], skin[2])
    if has("face_paint", "face"):
        for side in (-1, 1):
            for dx in (0, 2.4):
                for dy in (4, 5, 6, 7, 8, 9):
                    dots([(side * (7 + dx) - (1.4 if op["facing"] == "left" else 0), dy)], accent[3])
    if has("beard", "face"):
        turn = {"left": -1.6, "right": 1.6, "front": 0}[op["facing"]]
        mask = polygon_mask([sketch.head(p) for p in ((-14.5, 2), (-11.5, 6), (-7, 8.4), (turn, 8), (7, 8.4), (11.5, 6), (14.5, 2), (14, 10), (9.5, 17), (4 + turn, 22), (turn, 24.5), (-4 + turn, 22), (-9.5, 17), (-14, 10))])
        sketch.border(mask, hair[0])
        for x, y in mask:
            hx, hy = sketch.level(x, y)
            groove = math.floor(hx - turn + 40 + (hy * .12 * (1 if hx > turn else -1))) % 4 == 0 and hy > 9
            sketch.put((x, y), hair[1 if groove or (x, y + 1) not in mask else 2 if hx > 5 else 3], "beard")
        for x, y in polygon_mask([sketch.head(p) for p in ((-5 + turn, 9.6), (5 + turn, 9.6), (3.5 + turn, 13), (-3.5 + turn, 13))]):
            sketch.put((x, y), skin[2], "skin")
    if has("mustache", "top"):
        turn = {"left": -1.6, "right": 1.6, "front": 0}[op["facing"]]
        for side in (-1, 1):
            _plane(sketch, ((turn, 7), (turn + side * 4, 7), (turn + side * 8, 10.5), (turn + side * 4, 10), (turn, 9.5)), hair, "beard", "head", line=False)
    if has("scar", "face"):
        side = 1 if op["facing"] != "right" else -1
        dots([(side * 9, 4), (side * 8.4, 5), (side * 8, 6), (side * 7.4, 7), (side * 7, 8), (side * 9.4, 6.4), (side * 6.6, 6)], _mix(skin[1], (168, 44, 58, 255), .7))
    if has("wrinkles", "face"):
        for side in (-1, 1):
            dots([(side * 5, 7.4), (side * 6, 8.4), (side * 6.6, 9.6), (side * 6.8, 10.8), (side * 6, 5), (side * 7.2, 5.8), (side * 8.4, 6)], skin[2])
        dots([(x, -10.5) for x in range(-5, 6)], skin[2])
    if has("glasses", "top"):
        turn = {"left": -1.6, "right": 1.6, "front": 0}[op["facing"]]
        rim = color("glasses_color", "#3a3350")
        for side in (-1, 1):
            cx = side * 8.2 + turn * .9
            box = [(cx - 6, -4), (cx + 6, -4), (cx + 6, 4.5), (cx + 4, 6), (cx - 4, 6), (cx - 6, 4.5), (cx - 6, -4)]
            for key in _line([sketch.head(p) for p in box]):
                sketch.put(key, rim, "gear")
            gx, gy = (math.floor(v) for v in sketch.head((cx + 3.5, -2)))
            for d in range(3):
                sketch.put((gx - d + 1, gy + d), (255, 255, 255, 255), "gear")
        for key in _line([sketch.head((turn * .9 - 2.4, 0)), sketch.head((turn * .9 + 2.4, 0))]):
            sketch.put(key, rim, "gear")
    if has("eyepatch", "top"):
        side = 1 if op["facing"] == "left" else -1
        cx = side * 8.2 + (-1.4 if op["facing"] == "left" else 1.4)
        for key in _line([sketch.head((-side * 14, -13)), sketch.head((cx, -4)), sketch.head((side * 16, -1))]):
            if key in sketch.pixels:
                sketch.put(key, ink, "gear")
        _plane(sketch, ((cx - 6, -5), (cx + 6, -5), (cx + 6, 1), (cx + 2, 6), (cx - 2, 6), (cx - 6, 1)), hair_ramp((62, 54, 80, 255)), "gear", "head")
