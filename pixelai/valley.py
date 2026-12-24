"""Dusk valley. Work in integer world pixels so formations can cross cell edges."""

from math import sin, cos, tau
from random import Random
from PIL import Image, ImageDraw

SKY = ("#56528d", "#8365a0", "#b57aa7", "#e9969f", "#ffb184", "#ffdc99")
STONE = ("#191933", "#26203e", "#362746", "#4c304f", "#693950", "#884852", "#ad5d50")
LEAVES = ("#18233a", "#1d3844", "#215050", "#337055", "#61964d", "#afbc49", "#f8d762")


def mix(a, b, t):
    return tuple(
        round(int(a[i : i + 2], 16) * (1 - t) + int(b[i : i + 2], 16) * t)
        for i in (1, 3, 5)
    )


def pine(d, x, y, h, r, c):
    lean = r.uniform(-0.08, 0.08)
    d.line((x, y, int(x + lean * h), y - h), c, max(1, h // 19))
    for j in range(2, h * 4 // 5, 2):
        u = x + int(lean * (h - j))
        v = y - h + j
        for sign in (-1, 1):
            a = int(j * r.uniform(0.11, 0.32))
            d.polygon(
                [
                    (u, v - 3),
                    (u + sign * a, v + a // 2),
                    (u + sign * a // 2, v + a // 3),
                    (u, v + 3),
                ],
                c,
            )


def landscape(track):
    w, h = track.size
    n = track.n
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    r = Random(98)
    for y in range(7 * n):
        z = min(4.99, round(y * 24 / (6 * n)) / 5)
        d.line((0, y, w, y), mix(SKY[int(z)], SKY[int(z) + 1], z % 1))
    x, y = w * 5 // 8, 3 * n
    for rad, color in [(n + 5, "#ffac85"), (n + 2, "#ffcb89"), (n, "#fff3bd")]:
        d.ellipse((x - rad, y - rad, x + rad, y + rad), color)
    for _ in range(w // 13):
        x, y = r.randrange(w), r.randrange(1, 5 * n)
        u = x
        for j in range(r.randint(3, 9)):
            a = r.randrange(3, 14)
            b = r.randrange(1, 6)
            d.ellipse(
                (u - a, y - b, u + a, y + b), "#e88b98" if y < 3 * n else "#ffc187"
            )
            d.line((u - a - 4, y + b, u + a, y + b), "#ffcf98")
            u += a
        d.line((x - 16, y + 7, x + 6, y + 7), "#ffe2a2")
    for x in range(3, w, 13):
        y = r.randrange(2, n * 2)
        d.point((x, y), "#fff3c3")
    for k in range(7):
        x = w // 2 + k * 6
        y = 2 * n + int(5 * sin(k * 0.9)) + r.randrange(4)
        d.line([(x - 2, y - 1), (x, y), (x + 2, y - 2)], "#794d73")
    for layer, (base, light, deep) in enumerate(
        [
            ("#c07892", "#f49b89", "#a56688"),
            ("#855886", "#b86b89", "#674e7d"),
            ("#484577", "#714f7e", "#393b68"),
        ]
    ):
        drift = 0
        for x in range(w):
            drift = drift * 0.88 + r.choice([-1, 0, 0, 1])
            y = int(
                n
                * (
                    4.6
                    + 1.35 * layer
                    + 0.82 * sin(x / n * 0.57 + layer)
                    + 0.39 * sin(x / n * 1.24 + 3 * layer)
                    + 0.13 * cos(x * 0.37)
                )
                + drift
            )
            d.line((x, y, x, h), base)
            if sin(x / n * 0.57 + layer + 1.57) < -0.2:
                d.line(
                    (
                        x,
                        y,
                        x,
                        y + int(n * (0.5 + 0.4 * sin(x * 0.31))) + r.randrange(4),
                    ),
                    light,
                )
            if sin(x * 0.21 + layer) > 0.35:
                d.line((x, y + r.randrange(2, 9), x, h), deep)
            if layer and r.random() < 0.38:
                pine(d, x, y + 5, r.randint(6, 11 + layer * 4), r, base)
        if layer == 1:
            # A broken aqueduct spans the distant ravine.
            for x in range(w // 3, w // 3 + 5 * n, n):
                y = 5 * n + x % 3
                d.rectangle((x, y, x + 4, 9 * n), deep)
                d.line((x + 4, y, x + 4, 9 * n), light)
                for j in range(n):
                    a = round(
                        n * 0.47 - (max(0, (n * 0.47) ** 2 - (j - n // 2) ** 2)) ** 0.5
                    )
                    d.line((x + j, y, x + j, y + 3 + a), deep)
                d.line((x, y, x + n, y), light)
    for x in range(-4, w + 6, 4):
        y = int(n * (9.1 + 0.52 * sin(x * 0.076)))
        pine(d, x, y, r.randint(n, 3 * n), r, "#303158")
        d.line((x, y, x, h), "#303158", 5)
    for x in (0, w - 1):
        pine(d, x, track.floor[x], n * 6, r, "#1c203c")
    return im


def rock(d, x, y, a, b, k):
    # Chipped cap, bevel and recessed underside.
    pts = [
        (x - a, y),
        (x - a + 2, y - b),
        (x + a // 2, y - b),
        (x + a, y - b // 2),
        (x + a - 2, y + b),
        (x - a // 2, y + b),
    ]
    d.polygon(pts, STONE[k])
    d.line(pts[:3], STONE[k + 1])
    d.line(pts[3:] + [pts[0]], STONE[max(0, k - 1)])


def terrain(im, track):
    w, h = im.size
    n = track.n
    r = Random(201)
    d = ImageDraw.Draw(im)
    floor = track.floor
    layer = Image.new("RGB", im.size, STONE[1])
    pen = ImageDraw.Draw(layer)
    for y in range(3 * n, h + 10, 7):
        for x in range(-10, w + 15, 12):
            a = r.randint(6, 15)
            v = y + int(4 * sin(x * 0.062) + 2 * sin(x * 0.13)) + r.randint(-2, 2)
            k = max(
                1,
                min(5, 4 - (v - floor[min(w - 1, max(x, 0))]) // 14 + r.randint(-1, 1)),
            )
            rock(pen, x, v, a, r.randint(3, 7), k)
            if r.random() < 0.36:
                rock(pen, x + 3, v + 3, 3, 2, k)
    for x in range(0, w, 13):
        y = floor[x]
        for i in range(r.randrange(6, 24)):
            u = x + round(3 * sin(i * 0.3 + x))
            pen.line((u, y + i, u + 1, y + i + 1), STONE[1 if i < 10 else 2])
    for x, y in enumerate(floor):
        if y >= h:
            continue
        im.paste(layer.crop((x, y, x + 1, h)), (x, y))
        b = r.randint(0, 2) + int(2 * sin(x * 0.25) + sin(x * 0.59))
        for j, c in [
            (10 + b, STONE[1]),
            (7 + b, LEAVES[1]),
            (5 + b, LEAVES[3]),
            (3 + b // 2, LEAVES[4]),
            (1, LEAVES[5]),
            (0, LEAVES[6]),
        ]:
            d.line((x, y, x, y + max(0, j)), c)
        if r.random() < 0.6:
            a = r.randrange(1, 5)
            d.line((x, y - 1, x + r.randint(-2, 2), y - a), r.choice(LEAVES[4:]))
        if r.random() < 0.09:
            v = y - r.randint(4, 8)
            d.line((x, y - 1, x, v), LEAVES[3])
            d.rectangle((x - 1, v - 1, x + 1, v + 1), "#e55956")
            d.line((x - 1, v - 1, x, v - 1), "#ffdda0")
    for a, b in track.gaps:
        for x, s in ((a - 1, -1), (b, 1)):
            for i in range(min(n, 12)):
                y = floor[x + s * i]
                for j in range(5, r.randint(8, 37)):
                    u = x + s * i
                    d.point((u, y + j), LEAVES[1 + (i + j // 4) % 3])
                    if j % 5 == 0:
                        d.line((u, y + j, u + s, y + j + 1), LEAVES[4])
    return im


def water(im, track, t):
    d = ImageDraw.Draw(im)
    n = track.n
    for a, b in track.gaps:
        for x in range(a, b):
            y = 10 * n + round(sin(tau * (x / n - t / 4)))
            for j, c in [
                (2 * n, "#25315b"),
                (n, "#235176"),
                (5, "#24869a"),
                (2, "#46baba"),
                (0, "#adefd6"),
            ]:
                d.line((x, 10 * n, x, 10 * n + j), c)
            d.point((x, y + 1), "#e7ffd3")
        for i in range((b - a) // 2):
            x = a + (i * 19 + t * (1 + i % 2)) % (b - a)
            y = 10 * n + 3 + i * 13 % (2 * n - 4)
            d.line((x, y, min(b - 1, x + i % 6), y), "#53bfc0" if i % 3 else "#ffbf87")


def pack(layer, n):
    """Deduplicate native-size RGBA cells, returning atlas and row-major IDs."""
    ids = {}
    cells = []
    rows = []
    for y in range(0, layer.height, n):
        row = []
        for x in range(0, layer.width, n):
            tile = layer.crop((x, y, x + n, y + n))
            key = tile.tobytes()
            if key not in ids:
                ids[key] = len(cells)
                cells.append(tile)
            row.append(ids[key])
        rows.append(row)
    sheet = Image.new("RGBA", (16 * n, ((len(cells) + 15) // 16) * n))
    for i, tile in enumerate(cells):
        sheet.paste(tile, (i % 16 * n, i // 16 * n))
    return sheet, rows


def unpack(sheet, rows, n):
    layer = Image.new("RGBA", (len(rows[0]) * n, len(rows) * n))
    for y, row in enumerate(rows):
        for x, i in enumerate(row):
            u, v = i % 16 * n, i // 16 * n
            layer.paste(sheet.crop((u, v, u + n, v + n)), (x * n, y * n))
    return layer
