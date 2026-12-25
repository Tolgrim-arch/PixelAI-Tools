"""The ``scenery`` op: small map props that share one grid, one light and one set of woods, stones and leaves.

Low resolution is the point. A prop has one native size, 16x16 or 32x32, and
its pixels are placed for that size. Larger things are built from several.
"""

from __future__ import annotations

import math
from typing import Any

from pixelai import scenery_art as art
from pixelai.canvas import Canvas
from pixelai.color import RGBA, ground_shadow_color, parse_color
from pixelai.greenery import foliage_ramp
from pixelai.organic import _hash2d
from pixelai.tone_ramp import LIGHTS, material_ramp, shift_family

Paint = dict[tuple[int, int], RGBA]
WOOD = ("#38222d", "#583540", "#7c4c48", "#a06d57", "#d3a87c", "#b08058")
STONE = ("#4f4658", "#7a7386", "#a59f9f", "#c9c3b4", "#ece9dc")
# kind: size in pixels, main color, second color
KINDS = {
    "tree": ((32, 32), "#549241", WOOD[2]), "pine": ((32, 32), "#3f8d62", WOOD[2]), "bush": ((16, 16), "#4f9146", "#4f9146"),
    "rock": ((16, 16), STONE[3], STONE[3]), "pot": ((16, 16), "#94504a", "#ea9ab4"), "fern": ((16, 16), "#5fae55", "#5fae55"),
    "flowers": ((16, 16), "#5a9a48", "#f0b6cf"), "stump": ((16, 16), WOOD[2], WOOD[4]), "fence": ((16, 16), WOOD[2], WOOD[4]),
    "bridge": ((32, 48), WOOD[3], WOOD[2]),
}


class _Brush:
    def __init__(self, w: int, h: int, seed: int):
        self.w, self.h, self.seed, self.paint = w, h, seed, {}

    def luck(self, a: int, b: int = 0) -> float:
        return _hash2d(a, b, self.seed * 131 + 7)

    def put(self, x, y, color, only=None):
        x, y = math.floor(x), math.floor(y)
        if 0 <= x < self.w and 0 <= y < self.h and (only is None or self.paint.get((x, y)) in only):
            self.paint[x, y] = color

    def stamp(self, rows, x, y, tones):
        for dy, row in enumerate(rows):
            for dx, mark in enumerate(row):
                if mark != ".":
                    self.put(x + dx, y + dy, tones[mark])

    def stand(self, rows, tones, lift=0):
        """Stamp a drawing in the middle of the cell, with its feet on the ground line."""
        self.stamp(rows, (self.w - len(rows[0])) // 2, self.h - len(rows) - lift, tones)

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


def _family(tones: tuple[str, ...], lead: int, color: RGBA) -> list[RGBA]:
    """A hand-picked ramp, moved as a whole when ``color`` replaces its leading tone."""
    ramp = [parse_color(tone) for tone in tones]
    return ramp if color[:3] == ramp[lead][:3] else shift_family(ramp, ramp[lead], color)


def _greens(color: RGBA, light: str) -> list[RGBA]:
    deep, shade, middle, base, sun = foliage_ramp(color, light)
    return [sun, base, middle, shade, deep]


def _wood(color: RGBA, cut: RGBA | None = None) -> dict[str, RGBA]:
    tones = dict(zip("KDBLCR", _family(WOOD, 2, color)))
    if cut and cut[:3] != parse_color(WOOD[4])[:3]:
        tones["C"] = cut
    return tones


def _leaves(color: RGBA, light: str) -> dict[str, RGBA]:
    return dict(zip("ygmsv", _greens(color, light)))


def _tree(b: _Brush, colors, light):
    """A crown of separate masses with dark gaps between them; the sun picks a few leaves on each."""
    w, leaf, bark = b.w, *colors
    sun, base, middle, shade, deep = _greens(leaf, light)
    cx, crown, size = w / 2, 11.8, 1.25
    b.stamp(art.TRUNK, 12, 21, _wood(bark))
    masses = [(cx, crown, 9.5, 7.5)]
    for k in range(8):  # the lumps of the outline: smaller ones hang at the bottom, over the trunk
        turn = math.tau * (k + 0.5 * b.luck(k, 1)) / 8 - 1.4
        low = 0.5 + 0.5 * math.sin(turn)
        masses.append((cx + 9.6 * math.cos(turn), crown + 6.4 * math.sin(turn), 5.4 - 1.1 * low + b.luck(k, 2), 4.3 - 0.8 * low + 0.8 * b.luck(k, 5)))
    for k, (x, y, rx, ry) in enumerate(masses):  # the shade hangs below the crown; the lit side keeps no dark rim
        b.mass(x + 0.4, y + 1.6, rx, ry, deep, 40 * k, size)
    # Lower masses lie in front of higher ones, each over its own shade.
    for k in sorted(range(len(masses)), key=lambda k: masses[k][1]):
        x, y, rx, ry = masses[k]
        low = (y - crown) / 13 + 0.02 * (x - cx) + 0.5
        tone, top = (base, sun) if low < 0.62 else (middle, base)
        b.mass(x + 0.5, y + 1.3, rx * 0.95, ry * 0.92, shade, 40 * k + 17, size, only=None if low < 0.62 else {deep, shade, middle, base, sun})
        b.mass(x - 0.2, y - 0.4, rx * 0.88, ry * 0.80, tone, 40 * k + 23, size)
        for spot in range(4):  # sun on a few leaves, two or three pixels each, on the upper left of the lump
            px, py = x - rx * (0.10 + 0.55 * b.luck(k, 10 + spot)), y - ry * (0.75 * b.luck(k, 20 + spot) - 0.05)
            for dx, dy in ((0, 0), (1, 0), (0, 1), (-1, 1)):
                b.put(px + dx, py + dy, top, {tone})


def _pine(b: _Brush, colors, light):
    """Five skirts of boughs. Each one ends in uneven tips and shades the next."""
    leaf, bark = colors
    sun, base, middle, shade, deep = _greens(leaf, light)
    b.stamp(art.SLIM_TRUNK, 14, 26, _wood(bark))
    skirts = ((0, 6, 3.0), (3, 11, 5.4), (7, 16, 7.8), (12, 21, 10.0), (17, 26, 12.2))  # top, foot, half width
    for k, (top, foot, half) in reversed(list(enumerate(skirts))):
        for y in range(top, foot + 3):
            for x in range(3, 29):
                off = (x + 0.5 - 16) / half
                if abs(off) > 1:
                    continue
                tip = 2.2 * abs(((x + k * 2) % 5) / 2 - 1) * (0.5 + 0.7 * b.luck(k * 9 + (x + k * 2) // 5, 3))
                hem = foot + 1.6 * abs(off) - tip + 1
                roof = top + (foot - top) * abs(off) ** 0.85
                if not roof - 0.5 <= y < hem:
                    continue
                low = hem - y
                tone = deep if low <= 1 else shade if low <= 2 else middle if off > 0.30 or low <= 3 else base
                if tone == base and off < -0.05 and y - roof < 1.6 and b.luck(x // 2 + 31 * k, 5) < 0.65:
                    tone = sun
                b.put(x, y, tone)


def _pick(b: _Brush, drawings):
    return drawings[b.seed % len(drawings)]


def _bush(b, colors, light):
    b.stand(_pick(b, art.BUSHES), _leaves(colors[0], light))


def _rock(b, colors, light):
    b.stand(_pick(b, art.ROCKS), dict(zip("12345", _family(STONE, 3, colors[0]))))


def _pot(b, colors, light):
    clay = _family(("#5f3440", "#94504a", "#bd7762"), 1, colors[0])
    petal = material_ramp(colors[1], light)
    b.stand(art.POT, dict(zip("qch", clay)))
    b.stand(_pick(b, art.POT_PLANTS), {**_leaves(parse_color("#5f9f48"), light), "p": petal[1], "f": petal[2], "w": petal[4]}, lift=6)


def _fern(b, colors, light):
    b.stand(_pick(b, art.FERNS), _leaves(colors[0], light))


def _flowers(b, colors, light):
    petal = material_ramp(colors[1], light)
    b.stand(_pick(b, art.FLOWERS), {**_leaves(colors[0], light), "p": petal[1], "f": parse_color("#eeb94d"), "w": petal[2]})


def _stump(b, colors, light):
    b.stand((art.STUMP, art.STUMP_SPROUT)[b.seed % 2], {**_leaves(parse_color("#5f9f48"), light), **_wood(*colors)})


def _fence(b: _Brush, colors, light, links: int):
    """One cell of a fence. Bits 1, 2, 4 and 8 of ``links`` join it to the north, east, south and west."""
    wood = _wood(*colors)
    if links & 1:  # seen from above, a rail that goes away is a narrow plank
        b.stamp(("LD",) * 5, 7, 0, wood)
    for bit, start, stop in ((8, 0, 6), (2, 9, 16)):
        if links & bit:
            for y in (5, 10):
                b.stamp(("L" * (stop - start), "D" * (stop - start)), start, y, wood)
    if links & 4:
        b.stamp(("LD",) * 4, 7, 12, wood)
    b.stamp(art.POST, 6, 2, wood)


def _bridge(b: _Brush, colors, light, along: str):
    """Boards laid across the way you walk, each cut a little differently, over two beams with posts in the water."""
    boards, posts = _wood(colors[0]), _wood(colors[1])
    w, h = (b.w, b.h) if along == "south" else (b.h, b.w)

    def put(x, y, color):
        b.put(*((x, y) if along == "south" else (y, x)), color)
    for row in range(math.ceil((h - 3) / 4)):
        top, luck = row * 4, [b.luck(row, k) for k in range(6)]
        left, right = 2 - (luck[0] < 0.3), w - 2 + (luck[1] < 0.3)
        face, edge = (("B", "L") if luck[2] < 0.70 else ("D", "B"))
        for x in range(left, right):
            for y in range(4):
                if top + y >= h - 3:
                    continue
                tone = boards["K"] if y == 3 else boards[edge if y == 0 else face]
                put(x, top + y, tone)
        grain = left + 4 + int(luck[3] * (right - left - 12))
        if top + 2 < h - 3:
            for x in range(grain, grain + 4):  # one mark of grain on each board, nails at both ends
                put(x, top + 2, boards["D" if face == "B" else "K"])
            for x in (left + 2, right - 3):
                put(x, top + 1, boards["K"])
    for x in range(2, w - 2):  # the far end shows the thickness of the deck
        put(x, h - 3, boards["D"])
        put(x, h - 2, boards["K"])
    for y in range(1, h - 4, 14):
        for x in (0, w - 3):
            for dy, row in enumerate(("LCL", "LBD", "BDK", "BDK", "DKK")):
                for dx, mark in enumerate(row):
                    put(x + dx, y + dy, posts[mark])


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
_SHADOWS = {"tree": (7.5, 1.9), "pine": (8.5, 1.9), "bush": (6.8, 1.6), "rock": (6.0, 1.5), "pot": (4.0, 1.2), "stump": (4.6, 1.3), "fern": (4.0, 1.2)}
TALLEST = 160


def _size(kind: str, op: dict[str, Any]) -> tuple[int, int]:
    w, h = (op.get(side, native) for side, native in zip("wh", KINDS[kind][0]))
    if kind == "bridge":
        if not all(isinstance(side, int) and 16 <= side <= TALLEST for side in (w, h)):
            raise ValueError(f"a scenery bridge needs w and h from 16 to {TALLEST} pixels")
    elif (w, h) != KINDS[kind][0]:
        raise ValueError("a scenery {} is always {}x{}: leave out w and h. Its pixels are placed for that size, and a larger copy looks "
                         "like plastic. For more presence use several with different seeds".format(kind, *KINDS[kind][0]))
    return w, h


def draw_scenery(canvas: Canvas, x: int, y: int, palette: dict[str, RGBA], op: dict[str, Any]) -> None:
    kind = op.get("kind", "tree")
    if kind not in KINDS:
        raise ValueError(f"scenery kind must be one of {', '.join(KINDS)}, not {kind!r}")
    light = op.get("light", "warm")
    if light not in LIGHTS:
        raise ValueError(f"scenery light must be one of {', '.join(LIGHTS)}, not {light!r}")
    w, h = _size(kind, op)
    _, main, second = KINDS[kind]
    colors = parse_color(op.get("color", main), palette), parse_color(op.get("accent", second), palette)
    seed, gaps, bare, sunny = int(op.get("seed", 0)), set(), set(), set()
    cast = op.get("shadow", True)
    tone = ground_shadow_color(parse_color(op.get("shadow_color", "#1c2a3a"), palette))
    shade: Paint = {}
    if kind == "fence":
        links = op.get("links", 10)
        if isinstance(links, bool) or not isinstance(links, int) or not 0 <= links <= 15:
            raise ValueError("scenery links is a whole number from 0 to 15: add 1 north, 2 east, 4 south, 8 west")
        brush = _Brush(w, h, 0)
        _fence(brush, colors, light, links)
        shade = {(px, 14): tone for px in range(7, 12)}
    elif kind == "bridge":
        along = op.get("along", "south" if h >= w else "east")
        if along not in ("south", "east"):
            raise ValueError("scenery along is south (walk up and down) or east (walk left and right)")
        brush = _Brush(w, h, seed)
        _bridge(brush, colors, light, along)
        shade = {(px + 2, py + 2): tone for px, py in brush.paint}
    else:
        brush = _Brush(w, h - 1, seed)
        _DRAW[kind](brush, colors, light)
        gaps = set(_greens(colors[0], light)[3:]) if kind == "pine" else set()
        bare = set(_wood(colors[1]).values()) if kind in ("tree", "pine") else set()
        sunny = {_greens(colors[0], light)[0]} if kind in ("tree", "bush", "flowers") else set()
        rx, ry = _SHADOWS.get(kind, (0, 0))
        shade = {(px, py): tone for py in range(h - 5, h) for px in range(w)
                 if rx and ((px + 0.5 - w / 2 - 1) / rx) ** 2 + ((py + 0.5 - h + 1.6) / ry) ** 2 < 1}
    if op.get("snow"):
        _snow(brush, gaps, bare, sunny)
    before = canvas.mark_shadow, canvas.mark_no_outline
    canvas.mark_no_outline = True
    for layer, is_shadow in ((shade if cast else {}, True), (brush.paint, False)):
        canvas.mark_shadow = is_shadow or before[0]
        for (px, py), color in layer.items():
            if canvas.in_bounds(x + px, y + py):
                canvas.set_pixel(x + px, y + py, color)
    canvas.mark_shadow, canvas.mark_no_outline = before
