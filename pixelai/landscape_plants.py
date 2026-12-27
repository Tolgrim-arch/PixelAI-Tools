"""Trees and shrubs of a side-view landscape, from a hill covered with crowns to a trunk that crosses the picture."""

from __future__ import annotations

import math

from pixelai.landscape_plane import Line, Plane, Tones


def pine(plane: Plane, cx: float, foot: float, h: float, tones: Tones, code: int, snow: Tones | None = None) -> None:
    """A conifer in tiers. Each tier is lit on the left and drops its shade on the next. ``snow``: dim and bright."""
    deep, shade, base, lit, sun = tones
    luck = plane.luck
    h, foot = max(4, round(h)), math.floor(foot)
    tiers = max(2, round(h / (4.2 + h / 26)))
    lean = (luck(code, 1) - 0.5) * 0.08
    fat = 0.21 + 0.08 * luck(code, 2)
    for row in range(h):
        y = foot - h + row
        tier = row * tiers // h
        part = row * tiers / h - tier  # 0 at the top of a tier, 1 at its hem
        left = 0.5 + row * fat * (0.62 + 0.50 * part) + 0.9 * luck(code + tier, 3) * part
        right = 0.5 + row * fat * (0.62 + 0.50 * part) + 0.9 * luck(code + tier, 4) * part
        x0 = cx + lean * (h - row)
        for x in range(math.floor(x0 - left + 0.5), math.floor(x0 + right + 0.5) + 1):
            u = (x - x0) / max(1.0, right if x > x0 else left)
            tone = shade if u > 0.22 or (part > 0.66 and u > -0.45) else base
            if u < -0.30 and part < 0.62 and luck(code + 7 * tier + x, 5) < 0.78:
                tone = lit
            if part > 0.80 and u > -0.10:
                tone = deep
            if snow and part < 0.20 + 0.42 * luck(code + 5 * tier + x // 2, 6) - 0.16 * max(0.0, u):
                tone = snow[0] if u > 0.10 else snow[1]
            plane.put(x, y, tone)
    if h > 18:
        plane.put(cx + lean * h, foot - h, lit)
        plane.span(cx - 1, cx + 1, foot, deep)


def clump(plane: Plane, cx: float, cy: float, rx: float, ry: float, colors: Tones, code: int, leaf: float) -> None:
    """One mass of leaves over its own shade, with a few lit leaves at the upper left. ``colors``: under, body, top."""
    under, body, top = colors
    luck = plane.luck
    plane.mass(cx + 0.25 * leaf, cy + 0.6 * leaf, 0.97 * rx, 0.95 * ry, under, code, leaf)
    plane.mass(cx - 0.10 * leaf, cy - 0.3 * leaf, 0.86 * rx, 0.78 * ry, body, code + 17, 0.9 * leaf)
    for k in range(max(3, round(1.5 * rx * ry / leaf ** 2 / 2.2))):
        turn, away = math.tau * luck(code + k, 7), math.sqrt(luck(code + k, 8))
        dx, dy = away * math.cos(turn), away * math.sin(turn)
        sunny = -0.50 * dx - 0.80 * dy
        if -0.42 < sunny < 0.30:
            continue  # the middle of a mass is calm: marks on its lit side and on its shaded side, nowhere else
        x, y, tone = cx + 0.86 * rx * dx, cy + 0.80 * ry * dy, top if sunny > 0 else under
        plane.span(x - 0.25 * leaf, x + 0.60 * leaf, y, tone, {body})
        plane.span(x - 0.55 * leaf, x + 0.15 * leaf, y + 1, tone, {body})
        if leaf > 2.4:
            plane.span(x + 0.1 * leaf, x + 0.8 * leaf, y - 1, tone, {body})


def leafy(plane: Plane, cx: float, foot: float, h: float, tones: Tones, code: int, bark: Tones | None = None) -> None:
    """A round tree: separate masses with dark gaps between them, on a short trunk that opens at the foot."""
    deep, shade, base, lit, sun = tones
    luck = plane.luck
    wide, heart, leaf = h * (0.34 + 0.08 * luck(code, 1)), foot - 0.60 * h, max(1.1, h / 26)
    if bark:
        for y in range(math.floor(heart), math.floor(foot) + 1):
            half = max(1.0, h / 22) * (1 + 0.8 * math.exp(-(foot - y) / (0.05 * h + 1)))
            plane.span(cx - half, cx + half, y, bark[1])
            plane.span(cx - half, cx - 0.1 * half, y, bark[2])
            plane.span(cx + 0.5 * half, cx + half, y, bark[0])
    masses = [(cx, heart, 0.80 * wide, 0.29 * h)]
    count = 7 + round(h / 20)
    for k in range(count):
        turn = math.tau * (k + 0.5 * luck(code + k, 2)) / count - 1.4
        low = 0.5 + 0.5 * math.sin(turn)
        masses.append((cx + 0.80 * wide * math.cos(turn), heart + 0.24 * h * math.sin(turn),
                       wide * (0.44 - 0.09 * low + 0.10 * luck(code + k, 3)), h * (0.155 - 0.03 * low + 0.04 * luck(code + k, 4))))
    for k, (x, y, rx, ry) in enumerate(masses):  # the shade hangs below the crown
        plane.mass(x + 0.3 * leaf, y + 1.1 * leaf, rx, ry, deep, code + 40 * k, leaf)
    for k, (x, y, rx, ry) in sorted(enumerate(masses), key=lambda one: one[1][1]):  # lower masses lie in front
        low = (y - heart) / (0.5 * h) + 0.25 * (x - cx) / wide
        clump(plane, x, y, rx, ry, (shade, base, lit) if low < 0.20 else (deep, shade, base), code + 40 * k + 5, leaf)


def canopy(plane: Plane, line: Line, tones: Tones, size: float, code: int = 0) -> None:
    """A hill covered with trees seen from far away: small crowns in uneven rows, fewer and calmer toward the foot."""
    deep, shade, base, lit, _ = tones
    for x in range(plane.w):
        for y in range(math.floor(line[x]), plane.h):
            plane.px[x, y] = shade
    low = min(line)
    rows = round((plane.h - low) / (0.86 * size))
    count = max(3, round(plane.w / (1.25 * size)))
    for row in range(rows):
        for k in range(count):
            key = code + row * 131 + k
            x = (k + 0.5 * (row % 2) + 0.7 * plane.luck(key, 41)) * plane.w / count
            y = line[int(x) % plane.w] + (row + 0.5 * plane.luck(key, 42)) * 0.86 * size
            if y > plane.h + size:
                continue
            r = size * (0.42 + 0.26 * plane.luck(key, 43))
            slope = line[(int(x) + 6) % plane.w] - line[(int(x) - 6) % plane.w]
            sunny = plane.dom.noise(x, y * 1.4, 34, 44) - 0.035 * slope
            plane.disc(x, y, r, r * 0.92, base if sunny > 0.34 else shade)
            if sunny > 0.42:
                plane.disc(x - 0.3 * r, y - 0.36 * r, r * 0.52, r * 0.44, lit)
            if sunny < 0.60:
                plane.span(x - 0.3 * r, x + 0.9 * r, y + 0.8 * r, deep)


def grove(plane: Plane, line: Line, h: float, tones: Tones, gap: float, kind=pine, code: int = 0, rows: int = 2, thin: float = 0.0, **more) -> None:
    """Trees along a line, in groups: heights rise and fall together, and ``thin`` opens clearings."""
    count = max(3, round(plane.w / gap))
    for row in range(rows):
        for k in range(count):
            key = code + row * 733 + k
            x = (k + 0.5 * (row % 2) + 0.8 * (plane.luck(key, 51) - 0.5) + 0.5) * plane.w / count
            group = plane.noise(x, 5.5 * gap, 52 + row)
            if group < thin:
                continue
            tall = h * (0.52 + 0.42 * group + 0.34 * plane.luck(key, 53) ** 2)
            kind(plane, x, line[int(x) % plane.w] + (row + 0.6) * 0.20 * h, tall, tones, key * 17, **more)


def bushes(plane: Plane, line: Line, tones: Tones, h: float, gap: float, code: int = 0, thin: float = 0.4) -> None:
    """Low round shrubs that hide the straight line where a wood meets the grass."""
    count = max(3, round(plane.w / gap))
    for k in range(count):
        x = (k + 0.5 + 0.8 * (plane.luck(code + k, 55) - 0.5)) * plane.w / count
        if plane.noise(x, 3.2 * gap, 56) < thin:
            continue
        leafy(plane, x, line[int(x) % plane.w] + 0.32 * h, h * (0.75 + 0.6 * plane.luck(code + k, 57)), tones, code + k * 19)


def frame(plane: Plane, tones: Tones, h: float) -> None:
    """Dark plants at both ends of the front, close to the eye. The middle stays free for the play."""
    deep, shade, base, lit, _ = tones
    for k in range(round(plane.w / 7)):
        x = (k + plane.luck(k, 101)) * 7
        away = min(x, plane.w - x) / plane.w  # 0 at the ends, 0.5 in the middle
        size = h * max(0.0, 1 - away / 0.24) ** 1.3
        if size < 4:
            continue
        for n in range(5):
            side = 2 * (n + 0.5) / 5 - 1
            high = size * (0.55 + 0.6 * plane.luck(k * 5 + n, 102)) * (1 - 0.25 * side * side)
            for step in range(round(high)):
                t = step / high
                cx = x + side * size * (0.10 + 0.42 * t ** 1.7)
                wide = max(1.0, (1 - t) * (1.2 + size / 11))
                tone = (shade if n % 2 else deep) if t < 0.72 else base
                plane.span(cx - wide / 2, cx + wide / 2, plane.h - 1 - step, tone)
                if n % 2 and 0.35 < t < 0.9 and wide > 1.4:
                    plane.put(cx - wide / 2, plane.h - 1 - step, base)


def trunk(plane: Plane, cx: float, foot: float, w: float, tones: Tones, code: int, moss: Tones | None = None) -> None:
    """A trunk that leaves by the top of the picture: lit on the left, with long plates of bark and roots that open at the foot."""
    deep, shade, base, lit, _ = tones
    luck = plane.luck
    lean = (luck(code, 1) - 0.5) * 0.10
    foot = math.floor(foot)
    for y in range(0, foot + 1):
        rise = foot - y
        flare = 0.55 * w * math.exp(-rise / (0.55 * w + 1))
        sway = lean * rise + 0.10 * w * math.sin(rise / (3.1 * w + 6) + 6 * luck(code, 2))
        left, right = cx + sway - w / 2 - flare - 0.4 * luck(code + y // 5, 3), cx + sway + w / 2 + flare + 0.4 * luck(code + y // 4, 4)
        wide = right - left
        plane.span(left, right, y, base)
        plane.span(left + (0.52 + 0.08 * luck(code + y // 6, 5)) * wide, right, y, shade)
        plane.span(left + (0.86 + 0.06 * luck(code + y // 3, 6)) * wide, right, y, deep)
        if w > 3 and luck(code + y // 7, 7) < 0.8:
            plane.span(left, left + 1 + 0.10 * w * luck(code + y // 7, 8), y, lit)
    if w >= 7:
        for k in range(round(foot / 5.5)):  # cracks follow the trunk, and never cross it
            side, start, long = 0.14 + 0.66 * luck(code + k, 9), luck(code + k, 10) * foot, 3 + 0.9 * w * luck(code + k, 11)
            for step in range(round(long)):
                y = round(start) + step
                rise = foot - y
                x = cx + lean * rise + 0.10 * w * math.sin(rise / (3.1 * w + 6) + 6 * luck(code, 2)) + (side - 0.5) * w
                under = plane.get(x, y)
                plane.put(x, y, {base: shade, lit: base, shade: deep}.get(under, under) or shade, {base, lit, shade})
    if moss:
        for y in range(foot + 1):  # thin patches on the damp side that thicken toward the foot
            rise = foot - y
            patch = plane.noise(0.0, 0.10 * foot, 119, y + 37.0 * (code % 50)) - 0.44 + 0.30 * math.exp(-rise / (0.10 * foot))
            if patch > 0:
                left = cx + lean * rise + 0.10 * w * math.sin(rise / (3.1 * w + 6) + 6 * luck(code, 2)) - w / 2 - 0.55 * w * math.exp(-rise / (0.55 * w + 1))
                wide = min(0.20 * w, 1.4 * w * patch) + 1 + 0.10 * w * luck(code + y // 2, 14)
                plane.span(left - 0.5, left + wide, y, moss[1])
                plane.span(left - 0.5, left + 0.55 * wide, y, moss[2])
                if luck(code + y // 2, 15) < 0.3:
                    plane.put(left - 0.5, y, moss[3])


def curtain(plane: Plane, line: Line, tones: Tones, size: float, code: int = 0) -> None:
    """Leaves that hang from the top of the picture, in three rows. ``line`` is their lower edge; the last row takes the light."""
    deep, shade, base, lit, _ = tones
    for x in range(plane.w):
        for y in range(0, max(0, math.floor(line[x] - 0.35 * size))):
            plane.px[x, y] = deep
    leaf, count = max(1.2, 0.15 * size), max(4, round(plane.w / (0.80 * size)))
    for row, (up, colors) in enumerate(((1.30, (deep, deep, shade)), (0.70, (deep, shade, base)), (0.05, (shade, base, lit)))):
        for k in range(count):
            key = code + 199 * row + k
            x = (k + 0.5 * (row % 2) + 0.8 * plane.luck(key, 111)) * plane.w / count
            if row == 2 and plane.noise(x, 2.6 * size, 112) < 0.46:
                continue  # the sun comes in through a few openings, so the lit masses stand together
            big = plane.luck(key, 114)
            y, r = line[int(x) % plane.w] - (up + 0.5 * big) * size + 0.5 * size * plane.luck(key, 113), size * (0.36 + 0.36 * big)
            clump(plane, x, y, 1.15 * r, 0.80 * r, colors, key * 13, leaf)
            for n in range(5):  # sprigs hang under the mass and break its edge
                px = x + (n - 2) * 0.42 * r + leaf * (plane.luck(key + n, 116) - 0.5)
                for drop in range(1 + round(2.4 * leaf * plane.luck(key + n, 115))):
                    plane.span(px - 0.45 * leaf + 0.4 * drop, px + 0.45 * leaf, y + 0.74 * r + drop, colors[0] if n % 2 else colors[1])


def fern(plane: Plane, cx: float, foot: float, h: float, tones: Tones, code: int) -> None:
    """Fronds that open from one point and bend with their own weight, with leaflets on both sides."""
    deep, shade, base, lit, sun = tones
    count = 5 + round(h / 9)
    order = sorted(range(count), key=lambda k: -abs(2 * k + 1 - count))
    for n, k in enumerate(order):
        side = 2 * (k + 0.5) / count - 1
        long = h * (0.85 + 0.35 * plane.luck(code + k, 121))
        tone, tip = (shade, base) if n < count // 2 else (base, lit)
        steps = max(3, round(1.3 * long))
        for step in range(steps):
            t = step / steps
            x = cx + side * long * (0.25 + 0.75 * t) * t ** 0.35
            y = foot - long * (1.25 * t - (0.35 + 0.65 * abs(side)) * t * t)
            leaf = 0.22 * h * math.sin(math.pi * min(1.0, 0.12 + t)) * (0.7 if step % 2 else 1.0)
            plane.span(x - 0.5, x + 0.5, y, tip if t > 0.35 else tone)
            if step % 2 == 0 and leaf >= 1:
                for drop in range(round(leaf)):
                    plane.put(x + (0.35 * drop if side > 0 else -0.35 * drop), y + 1 + drop, tone if drop else tip)


def palm(plane: Plane, cx: float, foot: float, h: float, tones: Tones, code: int, bark: Tones) -> None:
    """A palm: a thin trunk that curves up to the light and a crown of long fronds that fall by their tips."""
    deep, shade, base, lit, sun = tones
    luck = plane.luck
    way = 1 if luck(code, 1) < 0.5 else -1
    bend = way * h * (0.16 + 0.22 * luck(code, 2))
    thick = max(2.0, h / 24)
    for step in range(round(h)):
        t = step / h
        x, wide = cx + bend * t ** 1.8, thick * (1.35 - 0.55 * t) + 1.3 * thick * math.exp(-step / thick)
        ring = step % max(3, round(1.4 * thick)) == 0
        plane.span(x - wide / 2, x + wide / 2, foot - step, bark[1] if ring else bark[2])
        plane.span(x + 0.10 * wide, x + wide / 2, foot - step, bark[0] if ring else bark[1])
        if not ring and thick > 2.2:
            plane.put(x - wide / 2, foot - step, bark[3])
    hx, hy = cx + bend, foot - h
    count = 8
    for n, k in enumerate(sorted(range(count), key=lambda k: (k % 2 == 0, -abs(2 * k + 1 - count)))):  # the ones behind first
        turn = math.pi * (0.04 + 0.92 * (k + 0.5 + 0.35 * (luck(code + k, 3) - 0.5)) / count)  # from the left to the right, over the top
        long = 0.50 * h * (0.80 + 0.32 * luck(code + k, 4)) * (0.70 + 0.30 * abs(math.cos(turn)))
        dx, up, front = -math.cos(turn), 0.30 + 0.55 * math.sin(turn), n >= count // 2
        drop_by = 0.95 + 0.35 * luck(code + k, 5)
        rib, under = (lit, base) if front and dx < 0.35 else (base, shade) if front else (shade, deep)
        steps = max(4, round(1.3 * long))
        for step in range(steps):
            t = step / steps
            x, y = hx + dx * long * t, hy - up * long * t + drop_by * long * t ** 2.2
            leaf = 0.21 * long * math.sin(math.pi * min(1.0, 0.10 + 0.95 * t)) ** 0.8
            for drop in range(round(leaf * (1.0 if step % 3 else 0.45)) + 1):  # one leaflet out of three is short: that is the comb
                plane.put(x - 0.45 * drop * dx, y + drop, rib if drop == 0 else under if drop < 0.7 * leaf else deep if front else under)
            if front and dx < 0.1 and 0.12 < t < 0.6 and h > 40:
                plane.put(x, y - 1, sun if t < 0.4 else lit)
    for k in range(3):  # coconuts
        plane.disc(hx + (k - 1) * 0.8 * thick, hy + 0.8 * thick, 0.6 * thick, 0.6 * thick, bark[0] if k == 2 else bark[1])


def cactus(plane: Plane, cx: float, foot: float, h: float, tones: Tones, code: int) -> None:
    """A column with ribs and one or two arms that turn up at different heights."""
    deep, shade, base, lit, sun = tones
    luck = plane.luck

    def column(x: float, bottom: float, top: float, wide: float) -> None:
        for y in range(math.floor(top), math.floor(bottom) + 1):
            round_top = max(0.0, 1 - (y - top) / (0.55 * wide))
            half = wide / 2 * math.sqrt(max(0.0, 1 - round_top ** 2)) + 0.2
            plane.span(x - half, x + half, y, base)
            plane.span(x + 0.10 * wide, x + half, y, shade)
            plane.span(x + 0.34 * wide, x + half, y, deep)
            plane.span(x - half, x - half + max(1, 0.18 * wide), y, lit)
            if wide >= 6 and (y + code) % 7 < 5:
                plane.put(x - 0.12 * wide, y, lit if y - top < 0.3 * h else shade)

    wide = max(3.0, 0.20 * h)
    arms = [(-1, 0.34 + 0.14 * luck(code, 1), 0.62 + 0.2 * luck(code, 2)), (1, 0.48 + 0.14 * luck(code, 3), 0.70 + 0.2 * luck(code, 4))]
    for side, low, high in arms[: 2 if luck(code, 5) < 0.75 else 1]:
        thin, reach = 0.72 * wide, side * (0.95 + 0.25 * luck(code, 6)) * wide
        for y in range(round(foot - low * h - thin / 2), round(foot - low * h + thin / 2) + 1):
            edge = abs(y - (foot - low * h)) / thin
            plane.span(min(cx, cx + reach * (1 - 0.3 * edge)), max(cx, cx + reach * (1 - 0.3 * edge)), y, base if edge < 0.2 else shade)
        column(cx + reach, foot - low * h + 0.25 * thin, foot - high * h, thin)
    column(cx, foot, foot - h, wide)
    plane.span(cx - 0.7 * wide, cx + 1.1 * wide, foot + 1, deep)
