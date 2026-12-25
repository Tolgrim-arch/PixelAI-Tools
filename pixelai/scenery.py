"""The ``scenery`` op: trees, pines, bushes, rocks, pots, plants and fences built from flat masses.

Every mass is drawn twice: its shade first and its color on top, a little
higher. The shade left between masses does the work an ink line would do, so
these props sit on painted ground without an outline.
"""

from __future__ import annotations

import math
from typing import Any

from pixelai.canvas import Canvas
from pixelai.color import RGBA, ground_shadow_color, parse_color
from pixelai.greenery import foliage_ramp
from pixelai.organic import _hash2d
from pixelai.tone_ramp import LIGHTS, material_ramp

Paint = dict[tuple[int, int], RGBA]
# kind: main color, second color
KINDS = {
    "tree": ("#549241", "#70483c"), "pine": ("#3f8d62", "#5c3d3c"), "bush": ("#4f9146", "#f3e9c4"), "rock": ("#c3beb1", "#8fa86c"),
    "pot": ("#a8604c", "#e87fae"), "fern": ("#79cf74", "#79cf74"), "flowers": ("#5f9f4b", "#f3b9d6"), "stump": ("#94614a", "#d9ae7c"),
    "fence": ("#a0614f", "#d09a78"),
}
LIT, MID, SHADE, DEEP = 0, 1, 2, 3


class _Brush:
    def __init__(self, w: int, h: int, seed: int):
        self.w, self.h, self.seed, self.paint = w, h, seed, {}

    def luck(self, a: int, b: int = 0) -> float:
        return _hash2d(a, b, self.seed * 131 + 7)

    def put(self, x, y, color, only=None):
        x, y = math.floor(x), math.floor(y)
        if 0 <= x < self.w and 0 <= y < self.h and (only is None or self.paint.get((x, y)) in only):
            self.paint[x, y] = color

    def disc(self, cx, cy, rx, ry, color, only=None):
        for y in range(math.floor(cy - ry), math.ceil(cy + ry) + 1):
            for x in range(math.floor(cx - rx), math.ceil(cx + rx) + 1):
                if ((x + 0.5 - cx) / max(rx, 0.5)) ** 2 + ((y + 0.5 - cy) / max(ry, 0.5)) ** 2 <= 1:
                    self.put(x, y, color, only)

    def mass(self, cx, cy, rx, ry, color, code, leaf=2.0, only=None):
        """An ellipse whose border is a row of leaves of uneven size."""
        self.disc(cx, cy, rx, ry, color, only)
        count = max(5, round(math.pi * (rx + ry) / (1.75 * leaf)))
        for k in range(count):
            turn = math.tau * (k + 0.55 * self.luck(code + k, 3)) / count
            r = leaf * (0.65 + 0.6 * self.luck(code + k, 4))
            self.disc(cx + (rx - 0.2 * leaf) * math.cos(turn), cy + (ry - 0.2 * leaf) * math.sin(turn), r, r * 0.9, color, only)

    def polygon(self, points, color, only=None):
        for y in range(math.floor(min(p[1] for p in points)), math.ceil(max(p[1] for p in points)) + 1):
            cuts = []
            for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
                if (ay <= y + 0.5) != (by <= y + 0.5):
                    cuts.append(ax + (y + 0.5 - ay) * (bx - ax) / (by - ay))
            cuts.sort()
            for left, right in zip(cuts[::2], cuts[1::2]):
                for x in range(math.floor(left + 0.5), math.ceil(right - 0.5)):
                    self.put(x, y, color, only)

    def rect(self, x, y, w, h, color):
        for j in range(round(h)):
            for i in range(round(w)):
                self.put(x + i, y + j, color)


def _greens(color: RGBA, light: str) -> list[RGBA]:
    deep, shade, middle, base, sun = foliage_ramp(color, light)
    return [sun, base, middle, shade, deep]


def _trunk(b: _Brush, x, top, foot, wide, color, light):
    deep, shade, base, lit, *_ = material_ramp(color, light)
    for y in range(round(top), round(foot)):
        t = (y - top) / max(1, foot - top)
        half = wide * (0.5 + 0.9 * max(0, t - 0.72) ** 1.5 * 3)
        left, right = round(x - half), round(x + half)
        for px in range(left, right):
            side = (px - left + 0.5) / max(1, right - left)
            b.put(px, y, lit if side < 0.22 and wide >= 5 else base if side < 0.55 else shade)
        if t < 0.30:
            for px in range(left, right):
                b.put(px, y, deep)  # the crown shades its own trunk


def _tree(b: _Brush, colors, light):
    """A crown of separate masses with dark gaps between them; the sun picks a few leaves on each."""
    w, h, (leaf, bark) = b.w, b.h, colors
    sun, base, middle, shade, deep = _greens(leaf, light)
    cx, crown = w / 2, h * 0.37
    size = max(1.3, w / 26)
    _trunk(b, cx, h * 0.55, h - 1, max(3, w * 0.13), bark, light)
    spots = [(0, 0.05, 0.27, 0.23)]
    for k in range(7):
        turn = math.tau * (k + 0.35 * b.luck(k, 1)) / 7 - 1.4
        spots.append((0.27 * math.cos(turn), 0.215 * math.sin(turn) * (h / w) * 0.95, 0.150 + 0.05 * b.luck(k, 2), 0.125 + 0.03 * b.luck(k, 5)))
    masses = [(cx + x * w, crown + y * w, rx * w, ry * w) for x, y, rx, ry in spots]
    for k, (x, y, rx, ry) in enumerate(masses):  # the shade hangs below the crown; the lit side keeps no dark rim
        b.mass(x + 0.012 * w, y + 0.055 * w, rx, ry, deep, 40 * k, size)
    # Lower masses lie in front of higher ones, each over its own shade.
    for k in sorted(range(len(masses)), key=lambda k: masses[k][1]):
        x, y, rx, ry = masses[k]
        low = (y - (crown - 0.3 * w)) / (0.6 * w) + 0.22 * (x - cx) / w
        tone, top = (base, sun) if low < 0.60 else (middle, base)
        b.mass(x + 0.014 * w, y + 0.045 * w, rx * 0.94, ry * 0.90, shade, 40 * k + 17, size, only=None if low < 0.60 else {deep, shade, middle, base, sun})
        b.mass(x - 0.008 * w, y - 0.012 * w, rx * 0.90, ry * 0.84, tone, 40 * k + 23, size)
        spread = 0.36 if low < 0.60 else 0.26
        b.mass(x - 0.26 * rx, y - 0.32 * ry, rx * spread, ry * 0.82 * spread, top, 40 * k + 31, size * 0.8, only={tone})
        if w >= 40:
            b.disc(x + 0.42 * rx, y - 0.02 * ry, size * 1.2, size * 0.9, top, only={tone})
            b.disc(x - 0.05 * rx, y + 0.52 * ry, size * 1.4, size, shade, only={tone})
    for k in range(round(w / 7)):  # gaps where the inside of the crown shows, only between masses
        x, y = cx + 0.62 * w * (b.luck(k, 40) - 0.5), crown + 0.46 * w * (b.luck(k, 41) - 0.4)
        near = sorted(math.hypot((x - a) / rx, (y - c) / ry) for a, c, rx, ry in masses)
        if near[0] > 0.72:
            b.mass(x, y, size, size * 0.8, shade if y < crown else deep, 700 + k, size * 0.6, only={shade, middle, base})


def _pine(b: _Brush, colors, light):
    """Skirts of boughs, each one lobed and shaded where it goes under the next."""
    w, h, (leaf, bark) = b.w, b.h, colors
    sun, base, middle, shade, deep = _greens(leaf, light)
    cx, foot, tip = w / 2, h - 1, 1
    skirt = h * 0.86
    _trunk(b, cx, h * 0.72, foot, max(3, w * 0.12), bark, light)
    tiers = max(4, round(2 + h / 21))
    for k in range(tiers - 1, -1, -1):
        t = (k + 1) / tiers
        low = tip + (skirt - tip) * (0.16 + 0.84 * t)
        high = max(tip, low - (skirt - tip) / tiers * 2.1)
        half = (w / 2 - 1.5) * (0.20 + 0.80 * t ** 0.9) * (0.94 + 0.10 * b.luck(k, 1))
        count = max(3, 2 * round(half / (2.4 + w / 11)) + 1)
        drop = 1.2 + h / 30

        def boughs(color, lift, grow, only=None):
            b.polygon([(cx - 0.8, high - lift * 0.3), (cx + 0.8, high - lift * 0.3), (cx + half * 0.86 * grow, low - drop - lift),
                       (cx - half * 0.86 * grow, low - drop - lift)], color, only)
            for i in range(count):
                side = 2 * (i + 0.5) / count - 1
                x = cx + side * half * grow + 0.8 * (b.luck(k * 20 + i, 2) - 0.5)
                sag = low - lift - drop * (0.55 + 1.3 * side * side * 0.7) + (b.luck(k * 20 + i, 3) - 0.5) * drop
                rx = half * grow / count * 1.15
                b.disc(x, sag, max(1.2, rx), max(1.1, drop), color, only)
                if abs(side) > 0.55 and w >= 24:  # the outer boughs end in a point
                    way = 1 if side > 0 else -1
                    b.polygon([(x, sag - drop), (x + way * (rx + 1.6), sag + 0.6 * drop), (x, sag + drop)], color, only)
        boughs(deep, 0, 1.0)
        boughs(shade, h / 50 + 0.5, 0.99)
        boughs(middle if t > 0.75 else base, h / 28 + 1, 0.95)
        if h >= 40:  # sun on the left shoulder only
            tone = middle if t > 0.7 else base
            b.disc(cx - half * 0.42, low - drop * 2.6 - h / 40, half * 0.24, drop * 0.7, base if tone == middle else sun, only={tone})


def _bush(b: _Brush, colors, light):
    w, h, (leaf, bloom) = b.w, b.h, colors
    sun, base, middle, shade, deep = _greens(leaf, light)
    size = max(1.2, w / 20)
    spots = [(0.27, 0.62, 0.20, 0.25), (0.73, 0.64, 0.20, 0.23), (0.50, 0.40, 0.25, 0.28), (0.50, 0.70, 0.26, 0.22)]
    for k, (x, y, rx, ry) in enumerate(spots):
        b.mass(x * w, y * h + 0.06 * h, rx * w, ry * h * 0.92, deep, 40 * k, size)
    for k, (x, y, rx, ry) in enumerate(spots):
        x += 0.05 * (b.luck(k, 1) - 0.5)
        tone = base if k != 1 else middle
        b.mass(x * w, y * h + 0.03 * h, rx * w * 0.95, ry * h * 0.86, shade, 40 * k + 11, size)
        b.mass(x * w, y * h - 0.05 * h, rx * w * 0.92, ry * h * 0.80, tone, 40 * k + 23, size)
        b.mass((x - 0.05) * w, (y - 0.09) * h, rx * w * 0.36, ry * h * 0.28, sun if tone == base else base, 40 * k + 31, size * 0.8, only={tone})


def _rock(b: _Brush, colors, light):
    """One or two boulders cut in three planes: lit top, face and shaded foot."""
    w, h, (stone, moss) = b.w, b.h, colors
    deep, shade, base, lit, *_ = material_ramp(stone, light)
    rocks = [(0.46, 0.50, 0.40, 0.44)] + ([(0.80, 0.76, 0.17, 0.20)] if w >= 20 and b.luck(1, 1) > 0.35 else [])
    for k, (x, y, rx, ry) in enumerate(rocks):
        count = 7
        ring = []
        for i in range(count):
            turn = math.tau * (i + 0.5 * (b.luck(k * 9 + i, 2) - 0.5)) / count
            reach = 0.86 + 0.24 * b.luck(k * 9 + i, 3)
            ring.append(((x + rx * reach * math.cos(turn)) * w, min(h - 1, (y + ry * reach * math.sin(turn)) * h)))
        b.polygon(ring, shade)
        own = {shade}
        cut = (y + 0.10 * ry) * h
        slope = 0.22 * (b.luck(k, 4) - 0.3)
        for py in range(h):
            for px in range(w):
                if b.paint.get((px, py)) not in own:
                    continue
                along = (px + 0.5) / w - x
                if ((px + 0.5) / w - x) ** 2 / rx ** 2 + ((py + 0.5) / h - y) ** 2 / ry ** 2 > 1.35:
                    continue
                wave = 0.035 * h * math.sin(7 * along / rx + 6 * b.luck(k, 6))
                if py + 0.5 < cut + (slope + 0.9 * abs(along) * (along > 0.3 * rx)) * w * along - 0.10 * h + wave - 0.24 * h * (along > 0.42 * rx):
                    b.put(px, py, lit, own)
                elif along < 0.30 * rx + 0.10 * rx * math.sin(py / h * 14):
                    b.put(px, py, base, own)
        for px in range(w):  # contact with the ground
            column = [py for py in range(h) if (px, py) in b.paint]
            if column and column[-1] > (y + 0.45 * ry) * h:
                b.put(px, column[-1], deep)
        if min(w, h) >= 20 and k == 0:  # one crack that starts on the edge of the top plane
            px, py = (x + 0.10 * rx) * w, cut - 0.16 * h
            for step in range(round(0.20 * h)):
                b.put(px, py + step, shade, {base, lit})
                px += (0, 1, 0, -1)[int(b.luck(step, 8) * 4)]


def _pot(b: _Brush, colors, light):
    w, h, (clay, bloom) = b.w, b.h, colors
    deep, shade, base, lit, *_ = material_ramp(clay, light)
    rim, foot, cx = round(h * 0.60), h, w / 2
    half = max(3, round(w * 0.32))
    tall = max(2, round(h * 0.09))
    for y in range(rim + tall, foot):
        t = (y - rim) / (foot - rim)
        side = round((half - 1) * (1 - 0.30 * t))
        for x in range(round(cx) - side, round(cx) + side):
            u = (x - round(cx) + side) / (2 * side)
            b.put(x, y, deep if y < rim + tall + max(1, tall // 2) else base if u < 0.62 else shade)
    b.rect(round(cx) - half, rim, 2 * half, tall, base)
    b.rect(round(cx) - half, rim, round(2 * half * 0.62), max(1, tall // 2), lit)
    sun, green, middle, dark, _ = _greens(parse_color("#72ad46"), light)
    size = max(1.0, w / 18)
    b.mass(cx, h * 0.43, w * 0.33, h * 0.17, dark, 3, size)
    b.mass(cx, h * 0.39, w * 0.29, h * 0.14, middle, 7, size)
    deep, shade, base, lit, *_ = material_ramp(bloom, light)
    b.mass(cx, h * 0.31, w * 0.30, h * 0.19, shade, 11, size)
    b.mass(cx - 0.02 * w, h * 0.27, w * 0.26, h * 0.15, base, 17, size)
    dot = max(1, round(w / 20))
    for k, (x, y) in enumerate(((-0.17, 0.22), (0.10, 0.17), (-0.03, 0.29), (0.19, 0.29), (-0.24, 0.33))):
        b.rect(round(cx + x * w), round(y * h), dot, dot, lit)


def _fern(b: _Brush, colors, light):
    """Broad leaves that open from one root. Each leaf is folded: one half in light, the other in shade."""
    w, h = b.w, b.h
    sun, base, middle, shade, deep = _greens(colors[0], light)
    root = (w / 2, h - 1)
    leaves = [(-0.20, 0.92, shade, deep), (0.24, 0.88, shade, deep), (-0.40, 0.62, base, middle), (0.42, 0.60, base, middle), (0.03, 0.72, sun, base),
              (-0.47, 0.22, base, middle), (0.47, 0.20, middle, shade)]
    for k, (x, y, face, back) in enumerate(leaves):
        x += 0.08 * (b.luck(k, 1) - 0.5)
        tip = (w / 2 + x * (w - 2), h - y * h * (0.92 + 0.10 * b.luck(k, 2)))
        dx, dy = tip[0] - root[0], tip[1] - root[1]
        length = math.hypot(dx, dy)
        nx, ny = -dy / length, dx / length
        wide = max(1.3, w * 0.115)
        mid = (root[0] + dx * 0.45, root[1] + dy * 0.45)
        b.polygon([root, (mid[0] + nx * wide, mid[1] + ny * wide), tip], back)
        b.polygon([root, (mid[0] - nx * wide, mid[1] - ny * wide), tip, mid], face)


def _flowers(b: _Brush, colors, light):
    w, h, (leaf, bloom) = b.w, b.h, colors
    sun, base, middle, shade, deep = _greens(leaf, light)
    size = max(1.2, w / 16)
    b.mass(w / 2, h * 0.56, w * 0.40, h * 0.32, shade, 1, size)
    b.mass(w / 2, h * 0.50, w * 0.37, h * 0.29, base, 30, size)
    b.mass(w * 0.46, h * 0.46, w * 0.22, h * 0.16, sun, 60, size)
    _, under, petal, bright, *_ = material_ramp(bloom, light)
    for k in range(max(5, w * h // 34)):
        turn, away = math.tau * b.luck(k, 5), 0.32 * math.sqrt(b.luck(k, 6))
        x, y = w / 2 + away * w * math.cos(turn), h * 0.48 + 0.75 * away * h * math.sin(turn)
        b.rect(x, y + 1, 2, 1, under)
        b.rect(x, y, 2, 1, bright if b.luck(k, 7) > 0.5 else petal)


def _stump(b: _Brush, colors, light):
    w, h, (bark, wood) = b.w, b.h, colors
    deep, shade, base, lit, *_ = material_ramp(bark, light)
    cx, top, rx, ry = w / 2, h * 0.32, w * 0.33, h * 0.20
    for y in range(round(top), h - 1):
        t = (y - top) / (h - top)
        half = rx * (1 + 0.42 * max(0, t - 0.6) ** 1.4 * 2)
        for x in range(round(cx - half), round(cx + half)):
            u = (x + 0.5 - cx + half) / (2 * half)
            b.put(x, y, lit if u < 0.16 else base if u < 0.58 else shade)
    for k, side in enumerate((-0.45, 0.05, 0.5)):  # folds of the bark, broken so they are not stripes
        start = top + ry + 1 + k % 2 * 0.1 * h
        for y in range(round(start), round(start + 0.26 * h)):
            b.put(cx + side * rx, y, shade if side < 0.3 else deep)
    b.disc(cx, top + 1, rx, ry, deep)
    b.disc(cx, top, rx, ry, base)
    _, ring, face, glow, *_ = material_ramp(wood, light)
    b.disc(cx, top, rx - 1.2, ry - 1, face)
    b.disc(cx - 0.5, top - 0.3, rx * 0.52, ry * 0.50, ring)
    b.disc(cx - 0.5, top - 0.3, rx * 0.52 - 1, ry * 0.50 - 0.9, face)


def _fence(b: _Brush, colors, light, links: int):
    """One cell of a fence. Bits 1, 2, 4 and 8 of ``links`` join it to the north, east, south and west."""
    n = b.w
    deep, shade, base, lit, *_ = material_ramp(colors[0], light)
    cap = colors[1]
    unit = max(1, n // 16)
    wide = 3 * unit if n >= 16 else 2
    left = (n - wide) // 2
    top, foot = round(0.12 * n), round(0.88 * n)
    rails = (round(0.32 * n), round(0.60 * n))
    if links & 1:  # seen from above, a rail that goes away is a narrow plank
        b.rect(left + (wide - 2 * unit) // 2, 0, 2 * unit, foot - 2, base)
        b.rect(left + (wide - 2 * unit) // 2, 0, unit, foot - 2, lit)
    for start, stop, bit in ((0, left, 8), (left + wide, n, 2)):
        if links & bit:
            for y in rails:
                b.rect(start, y, stop - start, unit, lit)
                b.rect(start, y + unit, stop - start, unit, base)
                b.rect(start, y + 2 * unit, stop - start, max(1, unit // 2), shade)
    b.rect(left, top, wide, foot - top, shade)
    b.rect(left, top, unit, foot - top, base)
    b.rect(left, top, wide, 2 * unit, cap)
    b.rect(left, foot - unit, wide, unit, deep)
    if links & 4:
        b.rect(left + (wide - 2 * unit) // 2, foot, 2 * unit, n - foot, base)
        b.rect(left + (wide - 2 * unit) // 2, foot, unit, n - foot, lit)


def _snow(b: _Brush, gaps: set[RGBA], bare: set[RGBA], sunny: set[RGBA]):
    """Lay snow on the top of the prop, on the ledges that start under a gap color, and on the sunny leaves.

    Bare colors (a trunk under its crown) never catch any.
    """
    white, blue = parse_color("#f6fbfd"), parse_color("#bcd3ea")
    deepest = max(1.6, b.h / 15)
    caps = {}
    for (x, y), color in b.paint.items():
        above = b.paint.get((x, y - 1))
        if color in sunny:
            caps[x, y] = white if (x, y + 1) in b.paint and b.paint[x, y + 1] in sunny else blue
        if color in gaps | bare or not (above is None or above in gaps):
            continue
        lobe = 0.5 + 0.5 * math.sin((x + 5 * b.luck(y // 5, 71)) * 1.9 / (1 + b.w / 30))
        thick = round(deepest * (0.35 + 0.65 * lobe) * (1.0 if above is None else 0.75))
        for step in range(thick + 1):
            spot = (x, y + step)
            if b.paint.get(spot) is None or b.paint[spot] in gaps:
                break
            tone = white if step < max(1, thick) else blue
            if caps.get(spot) != white:
                caps[spot] = tone
    # A flake alone is noise: keep snow only where it is at least two pixels wide.
    b.paint.update({(x, y): tone for (x, y), tone in caps.items() if (x - 1, y) in caps or (x + 1, y) in caps})


_DRAW = {"tree": _tree, "pine": _pine, "bush": _bush, "rock": _rock, "pot": _pot, "fern": _fern, "flowers": _flowers, "stump": _stump}
_SHADOWS = {"tree": 0.30, "pine": 0.34, "bush": 0.40, "rock": 0.42, "pot": 0.26, "stump": 0.40, "fern": 0.30}


def draw_scenery(canvas: Canvas, x: int, y: int, palette: dict[str, RGBA], op: dict[str, Any]) -> None:
    kind = op.get("kind", "tree")
    if kind not in KINDS:
        raise ValueError(f"scenery kind must be one of {', '.join(KINDS)}, not {kind!r}")
    light = op.get("light", "warm")
    if light not in LIGHTS:
        raise ValueError(f"scenery light must be one of {', '.join(LIGHTS)}, not {light!r}")
    w, h = int(op.get("w", canvas.width - x)), int(op.get("h", canvas.height - y))
    if not (12 <= w <= 256 and 12 <= h <= 256):
        raise ValueError("scenery needs w and h between 12 and 256 pixels")
    main, second = KINDS[kind]
    colors = parse_color(op.get("color", main), palette), parse_color(op.get("accent", second), palette)
    before = canvas.mark_shadow, canvas.mark_no_outline
    canvas.mark_no_outline = True
    if kind == "fence":
        if w != h:
            raise ValueError("a scenery fence is a square tile: use the same w and h")
        links = op.get("links", 10)
        if isinstance(links, bool) or not isinstance(links, int) or not 0 <= links <= 15:
            raise ValueError("scenery links is a whole number from 0 to 15: add 1 north, 2 east, 4 south, 8 west")
        brush = _Brush(w, h, 0)
        _fence(brush, colors, light, links)
        gaps, bare, sunny = set(), set(), set()
    else:
        lift = max(1, round(h / 16)) if op.get("shadow", True) and kind in _SHADOWS else 0
        brush = _Brush(w, h - lift, int(op.get("seed", 0)))
        _DRAW[kind](brush, colors, light)
        gaps = set(_greens(colors[0], light)[3:]) if kind == "pine" else set()
        bare = set(material_ramp(colors[1], light)) if kind in ("tree", "pine") else set()
        sunny = {_greens(colors[0], light)[0]} if kind in ("tree", "bush", "flowers") else set()
        if lift:
            canvas.mark_shadow = True
            half = _SHADOWS[kind] * w
            tone = ground_shadow_color(parse_color(op.get("shadow_color", "#1c2a3a"), palette))
            for py in range(h - 2 * lift - 2, h):
                for px in range(w):
                    if ((px + 0.5 - w / 2 - 0.04 * w) / half) ** 2 + ((py + 0.5 - h + lift + 1) / (lift + 1.2)) ** 2 < 1:
                        canvas.set_pixel(x + px, y + py, tone)
            canvas.mark_shadow = before[0]
    if op.get("snow"):
        _snow(brush, gaps, bare, sunny)
    for (px, py), color in brush.paint.items():
        if canvas.in_bounds(x + px, y + py):
            canvas.set_pixel(x + px, y + py, color)
    canvas.mark_shadow, canvas.mark_no_outline = before
