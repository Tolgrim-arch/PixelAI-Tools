"""World-coordinate material passes for built-in course art."""

from math import sin, cos, tau
from random import Random
from PIL import Image, ImageDraw, ImageFilter


def grove(d, x, y, seed):
    r = Random(seed)
    d.ellipse((x - 6, y - 3, x + 8, y + 2), "#326052")
    h = r.randint(13, 20)
    d.line((x, y, x - 1, y - h), "#4c3242", 4)
    d.line((x - 1, y - 1, x - 2, y - h), "#ae6044")
    for sign in (-1, 1):
        d.line((x, y - 6, x + sign * 5, y - 12), "#653746", 2)
    colors = r.choice(
        [
            ("#213c47", "#21534a", "#307351", "#62a34b", "#add355"),
            ("#263850", "#264d54", "#337b66", "#52ab65", "#a0d360"),
            ("#493343", "#8a4640", "#cd663d", "#ed9743", "#ffcf62"),
        ]
    )
    for u, v, a in [(0, 2, 8), (-4, -1, 6), (4, -2, 6), (-1, -6, 7)]:
        u += x
        v += y - h
        for j, c in enumerate(colors):
            b = a - j
            u -= int(j == 3)
            d.ellipse((u - b, v - b - j, u + b, v + b - j), c)
            for _ in range(4):
                m = u + r.randint(-b, b)
                q = v + r.randint(-b, b) - j
                d.line((m - 1, q, m + 1, q), c, 2)


def coast(scene, t):
    # Measure shore distance on the assembled map, including diagonal neighbors.
    sea = {
        (40, 141, 166),
        (98, 214, 211),
        (54, 157, 188),
        (84, 199, 197),
        (185, 244, 213),
    }
    land = {
        (121, 183, 89),
        (107, 173, 81),
        (153, 201, 89),
        (185, 222, 92),
        (69, 99, 55),
    }
    w, h = scene.size
    mask = Image.new("L", scene.size)
    px = scene.load()
    for y in range(h):
        for x in range(w):
            if px[x, y] in sea or px[x, y] == (32, 32, 57):
                mask.putpixel((x, y), 255)
    near = mask.filter(ImageFilter.MinFilter(7))
    mid = near.filter(ImageFilter.MinFilter(11))
    far = mid.filter(ImageFilter.MinFilter(13))
    d = ImageDraw.Draw(scene)
    r = Random(753)
    for y in range(h):
        for x in range(w):
            c = px[x, y]
            if c in sea:
                z = sin(x * 0.09 + y * 0.15) + cos(y * 0.31 - x * 0.034)
                wave = sin(0.17 * x + 0.11 * y + t * tau / 4 + z * 0.5)
                if not near.getpixel((x, y)):
                    ink = "#6ecfb9" if wave > 0.15 else "#54c9b4"
                elif not mid.getpixel((x, y)):
                    ink = "#26a9ab" if z > -0.5 else "#2994a2"
                elif not far.getpixel((x, y)):
                    ink = "#218299" if z < 0.6 else "#2793a2"
                else:
                    ink = "#215e82" if z < 0.3 else "#266e8d"
                if c == (185, 244, 213) and wave > -0.6:
                    ink = "#e6f4c2"
                if (
                    y + round(0.9 * sin(x * 0.06 + t * tau / 4))
                ) % 9 == 0 and wave > 0.88:
                    ink = "#a0efcf" if z > 0 else "#5fcac0"
                d.point((x, y), ink)
            elif c in land:
                z = (
                    sin(x * 0.13 + y * 0.05)
                    + cos(y * 0.19)
                    + sin(x * 0.29 - y * 0.18) * 0.4
                )
                ink = "#518c55" if z < -0.9 else "#69a64f" if z < 0.6 else "#85b950"
                if c == (69, 99, 55):
                    ink = "#386649"
                if c == (185, 222, 92):
                    ink = "#c5d65a" if z > 0 else "#93bc4a"
                d.point((x, y), ink)
    for _ in range(w * h // 170):
        x, y = r.randrange(w), r.randrange(h)
        if px[x, y] in [(81, 140, 85), (105, 166, 79), (133, 185, 80)]:
            color = r.choice(["#b2d661", "#4a8d48", "#518c55", "#ffe18b", "#eef6b1"])
            for i in range(r.randint(2, 5)):
                u, v = x + r.randint(-4, 4), y + r.randint(-3, 3)
                if (
                    1 <= u < w - 1
                    and 2 <= v < h
                    and px[u, v] in [(81, 140, 85), (105, 166, 79), (133, 185, 80)]
                ):
                    d.line((u - 1, v, u + 1, v), "#407949")
                    d.line((u, v - 1, u + 1, v - 1), color)


def relics(scene, c, t):
    d = ImageDraw.Draw(scene, "RGBA")
    for p in c.cells:
        x, y = c.point(p)
        if c.token(p) == "O" and c.mode == "iso":
            y -= c.n + 9
            for a in range(23, 2, -3):
                d.ellipse(
                    (x - a, y - a, x + a, y + a), (73, 238, 248, 14 + 3 * (t % 3))
                )
            for j in range(5):
                u = x + round(11 * cos(j * 2.5))
                v = y + 9 - ((t * 3 + 5 * j) % 12)
                d.line((u, v, u, v + 1), "#b4fcfc")
        if c.token(p) == "=":
            r = Random(716 * p[0] + p[1])
            for _ in range(4):
                u = x + r.randint(-c.n // 3, c.n // 3)
                v = y + r.randint(-c.n // 5, c.n // 5)
                d.line((u, v, u + 2, v), (158, 101, 64, 98))
                d.line((u, v - 1, u + 1, v - 1), (255, 234, 137, 149))


def erode(scene, n):
    """Break up long straight beaches, protecting the walkable tile cores."""
    if n < 12:
        return
    src = scene.copy().load()
    dst = scene.load()
    w, h = scene.size
    rng = Random(27)
    pebbles = []
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            if abs(x % n - n // 2) < 3 and abs(y % n - n // 2) < 3:
                continue
            u = x + round(0.81 * sin(y * 0.4 + x * 0.08) + 0.18 * sin(x * 0.71))
            v = y + round(0.8 * sin(x * 0.34 + y * 0.08) + 0.17 * cos(y * 0.4))
            if (255, 245, 194) in (src[x, y], src[u, v]):
                continue
            dst[x, y] = src[u, v]
            if src[u, v] == (146, 79, 58) and rng.random() < 0.028:
                pebbles.append((x, y))
    d = ImageDraw.Draw(scene)
    for x, y in pebbles:
        d.ellipse((x - 2, y - 1, x + 2, y + 2), "#395263")
        d.line((x - 1, y, x + 1, y), "#918078", 2)
        d.line((x - 1, y - 1, x, y - 1), "#eab978")
