"""Shapes of a side-view landscape: peaks, mesas, dunes, trees, water and the ground at the front.

Every shape is painted on a ``Plane`` that closes on itself from left to right, so any plane can scroll for ever.
Shapes take five tones, dark to light, and one sun at the upper left. They know nothing about hours or distance:
``landscape`` hands them tones that already have the air of their plane.
"""

from __future__ import annotations

import math

from pixelai.color import RGBA, parse_color
from pixelai.landscape_plane import Line, Plane, Tones
from pixelai.mood import GLOW, mix
from pixelai.scenery_art import ROCKS

LAMP_LIT = parse_color(GLOW[1])


def _wall(plane: Plane, code: int, k: int, slope: float) -> float:
    """How much a wall opens in one row: steep runs and ledges take turns."""
    return slope * (0.30 + 1.4 * plane.luck(code + k // 4, 3) ** 1.3 + 0.35 * plane.luck(code + k, 4))


def peak(plane: Plane, cx: float, foot: int, h: float, tones: Tones, code: int, snow: tuple[RGBA, RGBA] | None = None,
         snowline: float = 0.42) -> None:
    """A mountain: a lit and a shaded face that meet in a winding ridge, with ribs that catch the other light."""
    deep, shade, base, lit, _ = tones
    luck = plane.luck
    top = round(foot - h)
    left_slope, right_slope = 0.62 + 0.55 * luck(code, 1), 0.62 + 0.55 * luck(code, 2)
    left, right, ridge, way, until = 0.6, 0.6, float(cx), 1, 0
    rows, turns = {}, []
    for k in range(max(2, round(h)) + 1):
        sharp = min(1.0, 0.45 + 4.5 * k / h)  # a summit is a point, not a dome
        left += sharp * _wall(plane, code, k, left_slope)
        right += sharp * _wall(plane, code + 500, k, right_slope)
        if k >= until:  # the ridge turns more slowly as the mountain gets wider
            way, until = -way, k + 3 + round((3 + 5 * luck(code + k, 5)) * (0.5 + k / h))
            turns.append((ridge, top + k, way))
        ridge = min(cx + 0.7 * right, max(cx - 0.7 * left, ridge + way * (0.35 + 0.65 * luck(code + k, 6)) + 0.16))
        rows[top + k] = cx - left, cx + right, ridge
        plane.span(cx - left, ridge, top + k, base)
        plane.span(ridge, cx + right, top + k, shade)
    for n, (x, y, way) in enumerate(turns[1:], 1):  # a rib leaves the ridge at each turn, on the outer side
        long = h * (0.10 + 0.20 * luck(code + n, 7)) * (0.7 + (y - top) / h)
        color, under = (shade, base) if way > 0 else (base, shade)
        side = -1 if way > 0 else 1
        for step in range(round(long)):
            row = rows.get(y + step)
            if not row:
                break
            x += side * (0.75 + 0.7 * luck(code + 40 * n + step // 3, 8))
            wide = 1 + 0.055 * h * math.sin(math.pi * min(1.0, 1.15 * step / long)) * (0.6 + 0.6 * luck(code + n, 9))
            plane.span(min(x, x + side * wide), max(x, x + side * wide) + 0.5, y + step, color, {under})
    for y, (a, b, middle) in rows.items():  # sun on the left wall, the darkest tone at the far right
        if luck(code + y // 3, 11) < 0.72:
            plane.span(a, a + 1 + 2 * luck(code + y // 3, 12), y, lit, {base})
        if luck(code + y // 4, 13) < 0.66:
            plane.span(b - 0.20 * (b - middle), b, y, deep, {shade})
    if snow:
        bright, dim = snow
        for y, (a, b, _) in rows.items():
            for x in range(math.floor(a + 0.5), math.floor(b + 0.5)):
                gap = 5 + 4 * luck(code + x // 9, 14)
                hang = abs((x / gap + luck(code, 15)) % 2 - 1)  # snow runs down between the ribs
                if y - top < h * snowline * (0.40 + 0.85 * hang ** 1.4):
                    plane.put(x, y, bright if plane.get(x, y) in (base, lit) else dim)


def massif(plane: Plane, foot: int, h: float, tones: Tones, *, focus: float = 0.64, count: int = 5, snow=None, snowline=0.42) -> None:
    """One tall peak off center and lower ones that lean on it: three sizes, never a row of equal cones."""
    peaks = [(focus * plane.w, h, 0)]
    for k in range(1, count):
        x = (focus + (k + 0.42 * (plane.luck(k, 21) - 0.5)) / count) * plane.w
        away = min(abs(x / plane.w - focus) % 1, 1 - abs(x / plane.w - focus) % 1) * 2
        peaks.append((x, h * (0.80 - 0.30 * away) * (0.74 + 0.34 * plane.luck(k, 22)), k))
    for x, tall, k in sorted(peaks, key=lambda one: -one[1]):
        for n, side in enumerate((1, -1)):  # shoulders make a massif out of a cone
            if plane.luck(k * 5 + n, 23) < 0.85:
                share = 0.50 + 0.24 * plane.luck(k * 5 + n, 24)
                peak(plane, x + side * tall * (0.42 + 0.3 * plane.luck(k * 5 + n, 25)), foot, tall * share, tones, k * 911 + n * 97 + 13, snow, snowline * 0.5)
        peak(plane, x, foot, tall, tones, k * 911, snow, snowline)


def mesa(plane: Plane, cx: float, foot: int, w: float, h: float, tones: Tones, code: int) -> None:
    """A flat rock of the desert: a cap, a wall with layers and cracks, and a slope of rubble."""
    deep, shade, base, lit, sun = tones
    luck = plane.luck
    top = round(foot - h)
    edge = cx + w * (0.16 + 0.10 * luck(code, 1))  # where the wall turns away from the sun
    for y in range(top, foot + 1):
        t = (y - top) / h
        bulge = 1.5 * luck(code + y // 3, 2) + (0 if t < 0.62 else (t - 0.62) * h * 1.25)
        for x in range(math.floor(cx - w / 2 - bulge + 0.5), math.floor(cx + w / 2 + bulge + 0.5)):
            turn = edge + 2.5 * luck(code + y // 4, 3) - 1.2
            tone = base if x < turn else shade
            crack = plane.noise(x, 5, code % 71 + 3)
            if t < 0.62 and crack > 0.68:
                tone = shade if x < turn else deep
            if t < 0.62 and luck(code + y // 2, 4) < 0.20 and plane.noise(x, 23, code % 61 + 9, y * 5.0) > 0.40:
                tone = shade if x < turn else deep  # the layers of the stone
            if y - top < 2 and x < turn:
                tone = sun if y == top else lit
            plane.put(x, y, tone)


def dunes(plane: Plane, line: Line, tones: Tones, swell: float) -> None:
    """Long waves of sand. The side that looks away from the sun is one clean shape with a sharp crest."""
    deep, shade, base, lit, sun = tones
    for x in range(plane.w):
        top = math.floor(line[x])
        slope = (line[(x + 4) % plane.w] - line[(x - 4) % plane.w]) / 8  # positive: goes down to the right
        for y in range(top, plane.h):
            deepness = y - top
            tone = base
            if deepness < 2 and slope <= 0.05:
                tone = sun if deepness == 0 else lit
            wave = plane.dom.noise(x + 1.9 * deepness, 3.5, swell, 31)
            if deepness < 34 * max(0.0, slope) * (0.6 + 0.8 * wave):
                tone = shade
            elif wave > 0.70 and deepness > 3:
                tone = lit
            plane.px[x, y] = tone
    for k in range(plane.w // 26):  # wind marks, in families of parallel lines
        x, y = plane.luck(k, 33) * plane.w, plane.luck(k, 34)
        y = line[int(x)] + 5 + y * (plane.h - line[int(x)] - 6)
        for n in range(2 + int(2 * plane.luck(k, 35))):
            half = (4 + 7 * plane.luck(k * 7 + n, 36)) * (0.5 + 0.8 * (y - min(line)) / max(1, plane.h - min(line)))
            plane.span(x - half + 3 * n, x + half + 3 * n, y + 3 * n, shade, {base, lit})


def fill_under(plane: Plane, line: Line, color: RGBA, drop: float = 0.0) -> None:
    for x in range(plane.w):
        for y in range(math.floor(line[x] + drop), plane.h):
            plane.px.setdefault((x, y), color)


# Tufts and flowers are drawn, not computed: s shade, b base, l lit, y sun, p and f petals. Three sizes, from far to near.
_TUFTS = ((
    ("..y", "l.l", ".ls"), (".y.", "ll.", ".sl"), ("y..l", ".ll.", ".sl."),
), (
    ("...y..", "y..l..", ".l.l.l", ".lsll.", "..sls."), ("..y...", "..l..y", "l.l.l.", ".lsll.", ".sls.."), (".y...", ".l..l", "ll.l.", ".lsl.", ".sls."),
), (
    ("....y....", "....l...y", "y..bl..l.", ".l.bl.l..", ".lsbllb..", "..slllb..", "..sslss.."),
    ("...y.....", "...l..y..", "l..lb.l..", ".l.lb.l.y", ".lblsll.l", "..bllsll.", "..ssllss."),
    ("..y......", "..l...y..", "..lb..l..", "l.lb.ll..", ".llbsl..l", ".sllsl.l.", "..sslsls."),
))
_FLOWERS = ((("f", "s"), ("f", "s", "s")), (("pf", "ff", ".s", ".s"), ("ff", "pf", "s.", "s.")), ((".f.", "fyf", "pfp", ".s.", ".s.", "ls."), ("ff.", "fyf", ".pf", ".s.", "sl.", ".s.")))


def _stamp(plane: Plane, rows: tuple[str, ...], x: float, y: float, colors: dict[str, RGBA], flip: bool = False) -> None:
    """A small drawing with its foot at ``y`` and its middle at ``x``."""
    left = math.floor(x) - len(rows[0]) // 2
    for dy, row in enumerate(rows):
        for dx, mark in enumerate(reversed(row) if flip else row):
            if mark != ".":
                plane.put(left + dx, math.floor(y) - len(rows) + 1 + dy, colors[mark])


def turf(plane: Plane, line: Line, tones: Tones, blooms: Tones | None = None) -> None:
    """The ground at the front: a bright rim, wide quiet bands that darken toward the viewer, and a few groups of tufts.

    Bands end in blades, never in a smooth curve, and tufts grow with nearness.
    """
    deep, shade, base, lit, sun = tones
    for x in range(plane.w):
        top = math.floor(line[x])
        depth = max(1.0, plane.h - top)
        blade = 2.6 * plane.luck(x, 64) + 2.0 * plane.luck(x // 2, 65)
        first = 0.11 * depth + 0.10 * depth * plane.noise(x, 26, 62) + 0.7 * blade
        last = 0.62 * depth + 0.26 * depth * (plane.noise(x, 44, 63) - 0.5) + 1.2 * blade
        for y in range(top, plane.h):
            plane.px[x, y] = lit if y - top < first else base if y - top < last else shade
        for k in range(1 + round(2.4 * plane.luck(x, 66) ** 2)):
            plane.put(x + (k > 1 and plane.luck(x // 4, 67) > 0.5), top - 1 - k, sun if k == 2 else lit)
    for k in range(plane.w // 9):  # flat strokes: the ground is seen lying down
        x, near = plane.luck(k, 74) * plane.w, 0.16 + 0.8 * plane.luck(k, 75)
        y = line[int(x)] + near * (plane.h - line[int(x)])
        under = plane.get(x, y)
        plane.span(x, x + 2 + 6 * near * plane.luck(k, 76), y, lit if under == base else base, {base, shade})
    groups = max(3, round(plane.w / 46))
    for k in range(groups):  # tufts stand together, and the ground between two groups stays empty
        gx, depth = (k + 0.8 * plane.luck(k, 68)) * plane.w / groups, 0.24 + 0.70 * plane.luck(k, 69)
        plants = []
        for n in range(2 + int(4 * plane.luck(k, 70))):
            near = min(0.97, max(0.12, depth + 0.24 * (plane.luck(k * 9 + n, 71) - 0.5)))
            x = gx + (plane.luck(k * 9 + n, 72) - 0.5) * (14 + 22 * near)
            plants.append((near, x, n))
        for near, x, n in sorted(plants):
            y = round(line[int(x) % plane.w] + near * (plane.h - line[int(x) % plane.w]))
            size = min(2, int(3.2 * near * (0.75 + 0.4 * plane.luck(k * 9 + n, 73))))
            flowering = bool(blooms) and k % 3 != 1 and plane.luck(k * 9 + n, 77) < 0.42
            drawings = (_FLOWERS if flowering else _TUFTS)[size]
            drawing = drawings[int(len(drawings) * plane.luck(k * 9 + n, 78))]
            colors = {"s": shade, "b": base, "l": lit, "y": sun, **({"p": blooms[0], "f": blooms[1]} if blooms else {})}
            plane.span(x - 1 - size, x + 2 + size, y + 1, shade, {base, lit})
            _stamp(plane, drawing, x, y, colors, plane.luck(k * 9 + n, 79) < 0.5)


def glade(plane: Plane, tones: Tones, foot: float) -> None:
    """The light behind a wood: leafy bands that brighten toward the height of the eyes and one side of the picture."""
    last, leaf = len(tones) - 1, max(3.0, 0.026 * plane.h)
    for y in range(plane.h):
        for x in range(plane.w):
            away = math.hypot(1.15 * math.sin(math.pi * (x / plane.w - 0.42)), (y - 0.74 * foot) / (0.62 * foot))
            level = last * (1.06 - away) + 1.1 * (plane.dom.noise(x, y * 1.6, 0.16 * plane.h, 161) - 0.5)
            level += 1.5 * (plane.dom.noise(x, y * 1.2, leaf, 163) - 0.5)  # leaves far away: no border is a clean curve
            plane.px[x, y] = tones[max(0, min(last, math.floor(level + 0.5)))]
    plane.tidy()


def rays(plane: Plane, light: RGBA, share: float, foot: float, slant: float = 0.55) -> None:
    """Shafts of sun that cross a plane from the upper left. They only lighten what is there, with hard borders."""
    known: dict[RGBA, RGBA] = {}
    reach = plane.w / 5
    for (x, y), color in list(plane.px.items()):
        along = (x - slant * y) % plane.w
        slot = along % reach
        wide = reach * (0.16 + 0.24 * plane.luck(int(along // reach), 171)) * (1 + 0.35 * y / plane.h)
        fade = foot * (0.62 + 0.36 * plane.luck(int(along // reach), 172))
        if slot < wide and y < fade and not wide * 0.62 < slot < wide * 0.74:
            if color not in known:
                known[color] = mix(color, light, share)
            plane.px[x, y] = known[color]


def snowfield(plane: Plane, line: Line, tones: Tones) -> None:
    """Drifts: wide pale shapes with a sharp upper edge and a soft blue shade under it. Most of the snow stays empty."""
    deep, shade, base, lit, sun = tones
    for x in range(plane.w):
        top = math.floor(line[x])
        depth = max(1.0, plane.h - top)
        crests = [top + depth * (0.20 + 0.34 * k + 0.24 * (plane.noise(x, 70 + 20 * k, 81 + k) - 0.5)) for k in range(3)]
        thick = [max(0.0, plane.noise(x, 38, 85 + k) - 0.42) * depth * (0.24 + 0.16 * k) for k in range(3)]
        for y in range(top, plane.h):
            tone = sun if y - top < 2 else lit
            for crest, under in zip(crests, thick):
                if 0 <= y - crest < under:
                    tone = shade if y - crest < 0.28 * under and under > 3 else base
                elif -1.5 <= y - crest < 0 and under > 1:
                    tone = sun
            plane.px[x, y] = tone


def sea(plane: Plane, top: int, tones: Tones, glint: RGBA, sun_x: float | None = None) -> None:
    """Water to the horizon: strokes grow longer and farther apart as they come near. Under the sun they turn to light."""
    deep, shade, base, lit, _ = tones
    depth = max(1, plane.h - top)
    for x in range(plane.w):
        for y in range(top, plane.h):
            near = (y - top) / depth
            band = near + 0.10 * (plane.dom.noise(x, y * 7.0, 48, 85) - 0.5)
            plane.px[x, y] = lit if band < 0.08 else base if band < 0.42 else shade if band < 0.86 else deep
    y, row = top + 1.0, 0
    while y < plane.h:
        near = (y - top) / depth
        count = max(3, round(plane.w / (14 + 46 * near)))
        for k in range(count):
            key = row * 57 + k
            x = (k + plane.luck(key, 86)) * plane.w / count
            half = (1.5 + 9 * near) * (0.5 + 0.8 * plane.luck(key, 87))
            under = plane.get(x, y)
            order = [deep, shade, base, lit]
            color = order[min(3, order.index(under) + 1)] if under in order else lit
            plane.span(x - half, x + half, y, color)
            if near > 0.35:
                plane.span(x - 0.6 * half, x + half, y + 1, order[max(0, order.index(under) - 1)] if under in order else shade)
        if sun_x is not None:  # the path of light: broken strokes that spread as they come near
            for n in range(1 + int(3 * near + 0.7)):
                half = (1.6 + 7 * near) * (0.35 + 0.9 * plane.luck(9 * row + n, 88))
                x = sun_x + (plane.luck(9 * row + n, 89) - 0.5) * (4 + 46 * near)
                plane.span(x - half, x + half, y, glint)
        y, row = y + 1.4 + 2.6 * near, row + 1


def bank(plane: Plane, line: Line, tones: Tones, foam: RGBA) -> None:
    """Sand at the edge of the water: foam, a dark wet band, then dry sand with a few marks."""
    deep, shade, base, lit, sun = tones
    for x in range(plane.w):
        top = math.floor(line[x])
        for y in range(top, plane.h):
            depth = y - top
            plane.px[x, y] = foam if depth < 1 + (plane.noise(x, 12, 91) > 0.55) else shade if depth < 4 + 3 * plane.noise(x, 21, 92) else base
    for k in range(plane.w // 9):  # ripples of wind: a lit back over a short shade, wider as they come near
        x, near = plane.luck(k, 94) * plane.w, 0.30 + 0.66 * plane.luck(k, 95)
        y, half = line[int(x)] + near * (plane.h - line[int(x)]), (2 + 9 * near) * (0.4 + 0.9 * plane.luck(k, 96))
        plane.span(x - half, x + half, y, lit, {base})
        plane.span(x - 0.5 * half, x + 0.8 * half, y + 1, shade if near > 0.75 else base, {base, lit})


def shore(plane: Plane, line: Line, water: int, tones: Tones) -> None:
    """A thin beach where a far island meets the water."""
    for x in range(plane.w):
        if line[x] < water - 1:
            plane.put(x, water, tones[3 if plane.noise(x, 9, 201) > 0.35 else 2])
            if plane.noise(x, 7, 202) > 0.6:
                plane.put(x, water - 1, tones[2])


def meadow(plane: Plane, line: Line, tones: Tones) -> None:
    """A far hill of grass: a lit back, a soft fold or two, and nothing else to look at."""
    deep, shade, base, lit, _ = tones
    for x in range(plane.w):
        top = math.floor(line[x])
        slope = (line[(x + 5) % plane.w] - line[(x - 5) % plane.w]) / 10  # positive: goes down to the right, away from the sun
        for y in range(top, plane.h):
            depth = y - top
            fold = plane.dom.noise(x + 1.5 * depth, 2.4 * y, 0.30 * plane.w, 205)
            sunny = 0.62 - 1.1 * slope - 0.020 * depth + 0.9 * (fold - 0.5) + 0.12 * (plane.luck(x // 2, y) - 0.5)
            plane.px[x, y] = lit if sunny > 0.62 else base if sunny > 0.12 else shade
        plane.px[x, top] = lit if slope < 0.12 else base


_PEBBLES = ((".54.", "4433", ".221"), ("54.", "4332"), (".5.", "443"))


def stones(plane: Plane, line: Line, tones: Tones, shadow: RGBA, count: int) -> None:
    """Loose rocks on the ground, one of them big and the others beside it, each over its shadow."""
    colors = dict(zip("12345", tones))
    spots = []
    for k in range(count):
        x, near = plane.luck(k, 211) * plane.w, 0.22 + 0.66 * plane.luck(k, 212)
        spots.append((near, x, ROCKS, k))
        for n in range(int(2.6 * plane.luck(k, 213))):
            spots.append((near + 0.10 * (plane.luck(k * 5 + n, 214) - 0.3), x + (10 if n else -9) + 5 * plane.luck(k * 5 + n, 215), _PEBBLES, k + n))
    for near, x, drawings, code in sorted(spots, key=lambda spot: spot[0]):
        drawing = drawings[int(len(drawings) * plane.luck(code, 216))]
        y, wide = line[int(x) % plane.w] + near * (plane.h - line[int(x) % plane.w]), len(drawing[0])
        plane.span(x - wide / 2 + 1, x + wide / 2 + 2, y + 1, shadow)
        plane.span(x - 1, x + wide / 2 + 3, y, shadow)
        _stamp(plane, drawing, x, y, colors)


def cottage(plane: Plane, cx: float, foot: float, h: float, wood: Tones, roof: Tones, lamps: bool, snow: Tones | None = None) -> None:
    """A house far away: a gable to the sun, a long roof and a chimney. Its windows are lit when it is dark."""
    h = max(7, round(h))
    foot, wide, wall = math.floor(foot), round(0.62 * h), round(0.48 * h)
    x0 = round(cx - wide)
    for y in range(foot - wall, foot + 1):
        plane.span(x0, x0 + wide, y, wood[4])
        plane.span(x0 + wide, x0 + round(2.3 * wide), y, wood[3])
        plane.span(x0 + round(2.2 * wide), x0 + round(2.3 * wide), y, wood[2])
    for k in range(h - wall + 1):  # the gable closes one pixel per side at each row, and the long roof follows it
        y, half = foot - wall - k, max(0.0, wide / 2 - k * wide / 2 / (h - wall))
        plane.span(x0 + wide / 2 - half, x0 + wide / 2 + half, y, wood[4])
        tones = snow if snow else roof
        plane.span(x0 + wide / 2 + half, x0 + round(2.4 * wide) - 0.4 * k, y, tones[3 if k > 0.6 * (h - wall) else 2])
        plane.span(x0 + wide / 2 - half - 1, x0 + wide / 2 - half + 0.5, y, tones[1])
    plane.span(x0 + wide, x0 + round(2.4 * wide), foot - wall + 1, wood[1])
    for dy in range(max(2, h // 4)):
        plane.span(x0 + 1.7 * wide, x0 + 1.7 * wide + max(2, h // 7), foot - h - dy + 1, wood[1 if dy else 2])
    light = LAMP_LIT if lamps else wood[0]
    size = max(1, round(0.16 * h))
    for x in (x0 + 0.5 * wide - size / 2, x0 + 1.30 * wide, x0 + 1.80 * wide):
        for dy in range(size + (h > 10)):
            plane.span(x, x + size, foot - 0.62 * wall + dy, light)
