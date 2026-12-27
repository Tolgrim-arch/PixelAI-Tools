"""Trees of a map seen from above: crowns made of masses, tiers of boughs, fronds, hanging leaves and bare branches.

A crown is drawn from the back to the front. Each mass lies on its own shade, the lower half is darker,
and the sun touches a few leaves on the upper left. Between two masses there is always a dark gap.
"""

from __future__ import annotations

import math

from pixelai import scenery_art as art
from pixelai.color import RGBA
from pixelai.scenery_brush import Brush, greens, woods

# Heart of the crown (x, y, half width, half height), how far its lumps stand, and their half width and height.
BUILDS = {
    "round": ((16.0, 11.8, 9.5, 7.5), (9.6, 6.4), (5.4, 4.3)),
    "tall": ((16.0, 11.4, 6.6, 8.4), (6.6, 7.2), (4.5, 4.1)),
    "wide": ((16.0, 13.4, 10.6, 5.4), (10.4, 4.4), (4.9, 3.9)),
    "young": ((16.0, 17.6, 5.4, 4.4), (5.6, 3.8), (3.7, 3.0)),
}


def crown(b: Brush, build: str, tones: list[RGBA], size: float = 1.25) -> None:
    sun, base, middle, shade, deep = tones
    (cx, cy, wide, high), (out, up), (lump, low_lump) = BUILDS[build]
    scale = lump / 5.4
    masses = [(cx, cy, wide, high)]
    for k in range(8):  # the lumps of the outline: smaller ones hang at the bottom, over the trunk
        turn = math.tau * (k + 0.5 * b.luck(k, 1)) / 8 - 1.4
        low = 0.5 + 0.5 * math.sin(turn)
        masses.append((cx + out * math.cos(turn), cy + up * math.sin(turn),
                       lump + scale * (b.luck(k, 2) - 1.1 * low), low_lump + scale * (0.8 * b.luck(k, 5) - 0.8 * low)))
    for k, (x, y, rx, ry) in enumerate(masses):  # the shade hangs below the crown; the lit side keeps no dark rim
        b.mass(x + 0.4, y + 1.6 * scale, rx, ry, deep, 40 * k, size)
    reach = 13 * (up + low_lump) / 10.7
    # Lower masses lie in front of higher ones, each over its own shade.
    for k in sorted(range(len(masses)), key=lambda k: masses[k][1]):
        x, y, rx, ry = masses[k]
        low = (y - cy) / reach + 0.02 * (x - cx) + 0.5
        tone, top = (base, sun) if low < 0.62 else (middle, base)
        b.mass(x + 0.5, y + 1.3 * scale, rx * 0.95, ry * 0.92, shade, 40 * k + 17, size, only=None if low < 0.62 else {deep, shade, middle, base, sun})
        b.mass(x - 0.2, y - 0.4, rx * 0.88, ry * 0.80, tone, 40 * k + 23, size)
        for spot in range(4):  # sun on a few leaves, two or three pixels each, on the upper left of the lump
            px, py = x - rx * (0.10 + 0.55 * b.luck(k, 10 + spot)), y - ry * (0.75 * b.luck(k, 20 + spot) - 0.05)
            for dx, dy in ((0, 0), (1, 0), (0, 1), (-1, 1)):
                b.put(px + dx, py + dy, top, {tone})
    b.tidy()


def tree(b: Brush, colors, light: str, build: str) -> None:
    leaf, bark = colors
    if build == "young":
        b.stamp(art.SLIM_TRUNK, 14, 26, woods(bark))
    else:
        b.stamp(art.TRUNK, 12, 21, woods(bark))
    crown(b, build, greens(leaf, light))


def pine(b: Brush, colors, light: str) -> None:
    """Five skirts of boughs. Each one ends in uneven tips and shades the next."""
    leaf, bark = colors
    sun, base, middle, shade, deep = greens(leaf, light)
    b.stamp(art.SLIM_TRUNK, 14, 26, woods(bark))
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


# Fronds of a palm, back to front: bend and tip, measured from the heart of the crown.
FRONDS = (((-4, -8), (-9, -8)), ((5, -8), (9, -7)), ((-9, -8), (-14, 0)), ((9, -8), (14, 0)),
          ((-9, -4), (-11, 8)), ((9, -4), (11, 8)), ((-4, -3), (-5, 9)), ((4, -3), (5, 8)))


def _frond(b: Brush, heart, bend, tip, tones, code: int) -> None:
    """A long leaf that falls by its own weight: a lit rib and leaflets that hang under it like a comb."""
    under, body, rib = tones
    (hx, hy), long = heart, max(abs(bend[0]), abs(tip[0])) + abs(tip[1]) * 0.5 + 6
    steps = round(1.6 * long)
    for step in range(steps + 1):
        t = step / steps
        x = hx + 2 * t * (1 - t) * bend[0] + t * t * tip[0]
        y = hy + 2 * t * (1 - t) * bend[1] + t * t * tip[1]
        hang = 3.4 * math.sin(math.pi * min(1.0, 0.18 + 0.80 * t)) ** 0.8
        if (math.floor(x) + code) % 3 == 0:
            hang *= 0.55
        for drop in range(1, round(hang) + 1):
            b.put(x, y + drop, body if drop < hang - 0.8 else under)
    for step in range(steps + 1):
        t = step / steps
        b.put(hx + 2 * t * (1 - t) * bend[0] + t * t * tip[0], hy + 2 * t * (1 - t) * bend[1] + t * t * tip[1], rib)


def palm(b: Brush, colors, light: str) -> None:
    """A trunk in rings that leans to one side, and eight fronds that open from one point."""
    leaf, bark = colors
    sun, base, middle, shade, deep = greens(leaf, light)
    wood, way = woods(bark), 1 if b.seed % 2 else -1
    foot, heart = b.h - 1, (16 + 2 * way, 11)
    for y in range(heart[1], foot + 1):
        t = (foot - y) / (foot - heart[1])
        x, wide = 16 - 3 * way + 5 * way * t ** 1.6, 3 + (t < 0.12) + (t < 0.04)
        ring = (foot - y) % 3 == 0
        b.span(x - wide / 2, x + wide / 2, y, wood["D" if ring else "B"])
        b.put(x - wide / 2, y, wood["B" if ring else "L"])
        b.put(x + wide / 2 - 0.5, y, wood["K" if ring else "D"])
    for k, (bend, tip) in enumerate(FRONDS):
        stretch = 0.88 + 0.24 * b.luck(k, 1)
        tones = (deep, shade, middle) if k < 2 else (deep, middle, base) if k in (3, 5, 7) else (shade, base, sun)
        _frond(b, heart, (bend[0] * stretch, bend[1]), (tip[0] * stretch, tip[1] * stretch), tones, k + b.seed)
    for dx, dy, tone in ((-1, 1, "L"), (1, 1, "B"), (0, 2, "D")):  # coconuts
        b.put(heart[0] + dx, heart[1] + dy, wood[tone])


def bare(b: Brush, colors, light: str) -> None:
    """Branches without a leaf. Its trunk is the trunk of the other trees."""
    b.stand(art.BARE[b.seed % len(art.BARE)], woods(colors[1]))


# Locks of a willow: x of its middle, y where it hangs from and where it ends, and half its width.
BACK_LOCKS = ((6.5, 9, 25, 2.6), (11.0, 8, 24, 2.6), (21.0, 8, 24, 2.6), (25.5, 9, 25, 2.6))
FRONT_LOCKS = ((15.8, 7, 17, 2.5), (12.0, 6, 19, 2.6), (19.8, 6, 19, 2.6), (8.0, 7, 22, 2.7), (24.0, 7, 22, 2.7), (4.6, 9, 26, 2.3), (27.4, 9, 26, 2.3))


def _lock(b: Brush, lock, tones, code: int) -> None:
    """Leaves that hang together: round where they start, thin where they end, with a dark seam at the right side."""
    lit, body, under = tones
    x, top, foot, wide = lock
    foot += 2.4 * (b.luck(code, 80) - 0.5)
    for y in range(math.floor(top), math.floor(foot) + 1):
        t = (y - top) / (foot - top)
        half = wide * min(1.0, math.sqrt(5 * t + 0.25)) * (1 - 0.85 * max(0.0, t - 0.35) / 0.65)
        mid = x + 0.06 * (x - 16) * math.sin(math.pi * t) + 0.5
        left, right = round(mid - half), max(round(mid - half) + 1, round(mid + half))
        for column in range(left, right):
            tone = under if column == right - 1 or t > 0.86 else lit if column <= left + (t < 0.45) else body
            if tone == body and (column + code) % 2 and (y + 2 * column) % 5 < 2:
                tone = under  # a few short gaps between the strings
            b.put(column, y, tone)


def willow(b: Brush, colors, light: str) -> None:
    """A small dome from which locks of leaves hang almost to the ground, longer at the sides than over the trunk."""
    leaf, bark = colors
    sun, base, middle, shade, deep = greens(leaf, light)
    for k, lock in enumerate(BACK_LOCKS):
        _lock(b, lock, (shade, shade, deep), k)
    b.rect(12, 14, 8, 6, deep)
    wood = woods(bark)
    b.stamp(art.TRUNK, 12, 21, wood)
    for y in range(17, 24):  # the trunk goes up into the shade of the crown
        for x, mark in zip(range(14, 18), "LBDK" if y > 20 else "BDDK" if y > 18 else "DKKK"):
            b.put(x, y, wood[mark])
    for k, lock in enumerate(FRONT_LOCKS):
        _lock(b, lock, (base, middle, shade) if lock[0] < 22 else (middle, middle, shade), 10 + k)
    for x, y, rx, ry in ((16, 6.8, 7.5, 4.4), (9.5, 8.4, 5.0, 3.4), (22.5, 8.4, 5.0, 3.4)):
        b.mass(x + 0.4, y + 1.0, rx, ry, middle, round(x), 1.2)
        b.mass(x, y, rx * 0.92, ry * 0.86, base, round(x) + 5, 1.2)
    for x, y, rx, ry in ((13.0, 4.8, 4.4, 1.7), (7.8, 7.2, 2.6, 1.2), (20.6, 6.6, 2.2, 1.0)):
        b.mass(x, y, rx, ry, sun, round(x) + 9, 1.2, only={base})
    b.tidy()
