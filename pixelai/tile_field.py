"""Terrain and road layers for a deterministic top-down tileset playtest."""

from bisect import bisect_right
import random
from PIL import Image, ImageDraw
from pixelai.tile_junctions import wang_mask

COLS, ROWS = 24, 17
WEST, EAST = 5, 19
NORTH, SOUTH = 5, 12
RIVER = (10, 10, 11, 12, 12, 12, 12, 13, 14, 14, 13, 12, 12, 12, 12, 11, 10, 10)


def corners():
    grid = [[int(abs(x - middle) <= 1) for x in range(COLS + 1)] for middle in RIVER]
    # Two diagonal saddles and narrow inlets away from the walking loop.
    for x, y in [
        (2, 6),
        (2, 7),
        (3, 8),
        (21, 9),
        (22, 8),
        (21, 10),
        (8, 2),
        (9, 2),
        (8, 3),
        (8, 14),
        (8, 15),
        (9, 15),
    ]:
        grid[y][x] = 1
    return grid


def masks(grid):
    return [[wang_mask(grid, x, y) for x in range(COLS)] for y in range(ROWS)]


def field_value(mask, u, v):
    a, b, c, d = [int(bool(mask & bit)) for bit in (1, 2, 4, 8)]
    return (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v


def make_atlas(n, road=False):
    """Sample a continuous corner field. Neighboring tiles share boundary values."""
    if road:
        levels = (0.26, 0.34, 0.4, 0.5)
        inks = ("#92c65b", "#acd365", "#c69653", "#e8bd74", "#f1cd88")
    else:
        levels = (0.31, 0.39, 0.45, 0.53, 0.59, 0.66, 0.76, 0.89)
        inks = (
            "#92c65b",
            "#afda65",
            "#547745",
            "#945c42",
            "#c78950",
            "#abf1cf",
            "#54d3bb",
            "#30b5b4",
            "#279ba9",
        )
    out = Image.new("RGBA", (4 * n, 4 * n))
    for m in range(16):
        tile = Image.new("RGBA", (n, n))
        d = ImageDraw.Draw(tile)
        for j in range(n):
            for i in range(n):
                u, v = i / (n - 1), j / (n - 1)
                z = field_value(m, u, v)
                d.point((i, j), inks[bisect_right(levels, z)])
        rng = random.Random(m * 15 + 47)
        for _ in range(n * n // 48):
            x, y = rng.randrange(2, n - 3), rng.randrange(2, n - 2)
            base = tile.getpixel((x, y))
            if any(
                tile.getpixel((x + dx, y + dy)) != base
                for dx, dy in [(1, 0), (2, 0), (0, -1)]
            ):
                continue
            if base[:3] == (146, 198, 91):
                d.line((x, y, x + 1, y), "#84bb55")
                d.point((x, y - 1), "#a2cf60")
            if base[:3] == (241, 205, 136):
                d.line((x, y, x + 1, y), "#e6b974")
            if base[:3] == (39, 155, 169):
                d.line((x, y, x + 2, y), "#35acb4")
        out.paste(tile, (m % 4 * n, m // 4 * n))
    return out


def build(texture, n, mode, seed):
    w, h = COLS * n, ROWS * n
    base = Image.new("RGBA", (w, h))
    solid = Image.new("L", base.size)
    rng = random.Random(seed)
    count = texture.width // n * (texture.height // n)
    ids = (
        masks(corners())
        if mode == "wang16"
        else [[rng.randrange(count) for _ in range(COLS)] for _ in range(ROWS)]
    )
    cache = {}
    for y, row in enumerate(ids):
        for x, k in enumerate(row):
            if k not in cache:
                i, j = k % (texture.width // n) * n, k // (texture.width // n) * n
                tile = texture.crop((i, j, i + n, j + n))
                collision = Image.new("L", (n, n))
                if mode == "wang16":
                    collision.putdata(
                        [
                            255 * int(field_value(k, u / (n - 1), v / (n - 1)) >= 0.42)
                            for v in range(n)
                            for u in range(n)
                        ]
                    )
                cache[k] = tile, collision
            tile, collision = cache[k]
            base.paste(tile, (x * n, y * n))
            solid.paste(collision, (x * n, y * n))
    return base, solid, ids


def bridges(scene, solid, n):
    d = ImageDraw.Draw(scene)
    for row in (NORTH, SOUTH):
        x0, x1 = 10 * n, 14 * n
        y = row * n
        top, bot = y - n // 2, y + n // 2
        ImageDraw.Draw(solid).rectangle((x0, top, x1 - 1, bot), 0)
        d.rectangle((x0, top, x1 - 1, bot + 3), "#573944")
        step = max(3, n // 3)
        for x in range(x0, x1 - 1, step):
            r = min(x + step - 2, x1 - 2)
            d.rectangle((x, top + 1, r, bot - 1), "#bc7345")
            d.rectangle((x, top + 2, r, bot - 3), "#e4a759" if x % 3 else "#d99850")
            d.line((x, top + 1, x, bot - 2), "#ffcc74")
            d.point((x + 1, bot - 2), "#805044")
        for yy in (top, bot):
            d.rectangle((x0, yy - 3, x1 - 1, yy - 1), "#713c35")
            d.line((x0, yy - 3, x1 - 1, yy - 3), "#f2ac5d")
            for xx in range(x0, x1 + 1, n):
                d.rectangle((xx - 2, yy - 6, xx + 2, yy + 1), "#543444")
                d.rectangle((xx - 1, yy - 5, xx + 1, yy), "#ab5e32")
                d.rectangle((xx - 1, yy - 5, xx + 1, yy - 4), "#ffd77b")


def meadow(scene, solid, n, seed):
    """Dress only the sample meadow. Imported terrain stays visible."""
    rng = random.Random(seed)
    road = make_atlas(n, True)
    path = masks(
        [
            [
                int(
                    (x in (WEST, EAST) and NORTH <= y <= SOUTH)
                    or (y in (NORTH, SOUTH) and WEST <= x <= EAST)
                )
                for x in range(COLS + 1)
            ]
            for y in range(ROWS + 1)
        ]
    )
    for y in (NORTH - 1, NORTH, SOUTH - 1, SOUTH):
        path[y][10:14] = [0] * 4
    for y, row in enumerate(path):
        for x, k in enumerate(row):
            if k:
                i, j = k % 4 * n, k // 4 * n
                scene.paste(road.crop((i, j, i + n, j + n)), (x * n, y * n))
    d = ImageDraw.Draw(scene)
    for _ in range(950):
        x, y = rng.randrange(4, scene.width - 4), rng.randrange(4, scene.height - 4)
        if scene.getpixel((x, y))[:3] == (146, 198, 91):
            color = rng.choice(["#74af4a", "#9fd65a", "#83bc4a"])
            d.line((x - 1, y, x + 1, y), color)
            d.point((x - 1, y - 1), color)
            d.point((x + 1, y - 2), color)
            if rng.random() < 0.15:
                d.line((x, y, x, y - 2), "#518448")
                d.line(
                    (x - 1, y - 2, x + 1, y - 2),
                    rng.choice(["#fff5b0", "#fa8858", "#fffbd7"]),
                )
                d.point((x, y - 3), "#fff9b5")
        elif scene.getpixel((x, y))[:3] == (39, 155, 169):
            d.line((x - 2, y, x + 1, y), "#55d8c9")
    # Fine gravel is scattered in world space to break identical road repeats.
    for _ in range(1800):
        x, y = rng.randrange(4, scene.width - 4), rng.randrange(4, scene.height - 4)
        if scene.getpixel((x, y))[:3] == (241, 205, 136):
            r = rng.choice([0, 1, 1, 2])
            d.line((x - r, y, x + r, y), "#e2b36c")
            d.line((x - r, y - 1, x, y - 1), "#ffe2a1")
    if n >= 14:
        accents(d, n)
    # Clustered evergreen stands with open sightlines between the two bridges.
    trees = []
    for x, y in [
        (1, 2),
        (4, 2),
        (6, 1),
        (16, 2),
        (19, 2),
        (22, 2),
        (1, 11),
        (2, 14),
        (5, 16),
        (8, 17),
        (16, 16),
        (20, 16),
        (23, 14),
        (23, 6),
        (8, 9),
        (17, 9),
    ]:
        for dx, dy in [(-0.83, 0.38), (0.75, 0.62), (0, 0)]:
            trees.append((round((y + dy) * n), round((x + dx) * n)))
    for y, x in sorted(trees):
        tree(d, x, y, rng, solid)
    return road, path


def tree(d, x, y, rng, solid):
    size = rng.randrange(10, 16)
    d.ellipse((x - size + 1, y - 5, x + size + 4, y + 2), "#568646")
    d.rectangle((x - 3, y - 13, x + 3, y), "#51383e")
    d.rectangle((x - 2, y - 8, x, y - 1), "#af6741")
    ImageDraw.Draw(solid).ellipse((x - 5, y - 4, x + 5, y + 1), 255)
    shades = rng.choice(
        [
            ("#204b44", "#26634b", "#388452", "#57ad50", "#92cf59"),
            ("#20434a", "#225c52", "#308569", "#48a862", "#88ce58"),
        ]
    )
    for i in range(3):
        r = size - 3 * i
        base = y - 5 - i * 8
        for t in range(2 * r):
            half = round((t / (2 * r)) ** 1.35 * r)
            for dx in range(-half, half + 1):
                yy = base - 2 * r + t - (abs(dx) // 3) + (abs(dx) % 4) // 2
                shade = (
                    0
                    if t >= 2 * r - 2
                    else (
                        1
                        if dx > half * 0.4
                        else 2 if dx > 0 else 3 if dx > -half + 2 else 4
                    )
                )
                d.point((x + dx, yy), shades[shade])


def accents(d, n):
    for u, v in [(2, 6), (21, 10), (11, 2), (14, 9), (11, 15), (13, 10)]:
        x, y = u * n, v * n
        for dx, dy in [(-3, 2), (2, -2)]:
            d.ellipse((x + dx - 3, y + dy - 1, x + dx + 3, y + dy + 2), "#166973")
            d.ellipse((x + dx - 3, y + dy - 2, x + dx + 3, y + dy + 1), "#76b443")
            d.line((x + dx - 2, y + dy - 2, x + dx + 1, y + dy - 2), "#cae65d")
        d.line((x + 1, y - 4, x + 4, y - 4), "#ff87a0", 2)
        d.line((x + 2, y - 6, x + 3, y - 6), "#fff6cc", 2)
    for u, v in [(6, 4), (18, 13)]:
        x, y = u * n, v * n - 1
        d.ellipse((x - 6, y - 1, x + 7, y + 2), "#6a983c")
        d.rectangle((x - 2, y - 15, x + 2, y), "#593942")
        d.line((x - 1, y - 15, x - 1, y - 1), "#bf7045", 2)
        d.polygon(
            [
                (x - 8, y - 14),
                (x + 6, y - 14),
                (x + 10, y - 10),
                (x + 6, y - 6),
                (x - 8, y - 6),
            ],
            "#573540",
        )
        d.rectangle((x - 7, y - 13, x + 5, y - 8), "#cc7943")
        d.line((x - 7, y - 13, x + 5, y - 13), "#ffc86f")
        d.line((x - 4, y - 10, x + 5, y - 10), "#fff0b4")
        d.line((x + 2, y - 12, x + 5, y - 10, x + 2, y - 8), "#fff0b4")
