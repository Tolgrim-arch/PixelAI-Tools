"""The Ember Stag. Native 16px floor cells and bottom-aligned furniture sprites."""

import json
from random import Random
from PIL import Image, ImageDraw
from pixelai.tile_courses import Course

INK = "#241423"
DARK = "#422034"
OAK = "#884032"
GOLD = "#fcae48"
IVORY = "#fff2af"
RED = "#ad3140"
NAMES = {
    "hearth": 3,
    "shelf": 3,
    "counter": 6,
    "table": 3,
    "bench": 2,
    "stool": 1,
    "cask": 1,
    "window": 2,
    "banner": 1,
    "post": 1,
    "lamp": 1,
    "chest": 2,
    "cards": 2,
    "chair": 1,
    "plant": 1,
    "lute": 1,
    "feast": 3,
    "kegs": 3,
}
PLAN = [
    ("shelf", 1, 1),
    ("kegs", 4, 1),
    ("banner", 7, 1),
    ("hearth", 9, 1),
    ("banner", 13, 1),
    ("window", 14, 1),
    ("window", 17, 1),
    ("cask", 19, 1),
    ("counter", 1, 3),
    ("cask", 1, 2),
    ("cask", 1, 4),
    ("stool", 2, 4),
    ("stool", 4, 4),
    ("stool", 6, 4),
    ("plant", 19, 3),
    ("chair", 15, 3),
    ("cards", 16, 3),
    ("chair", 18, 3),
    ("lamp", 1, 6),
    ("post", 7, 6),
    ("post", 13, 6),
    ("lamp", 19, 6),
    ("bench", 3, 7),
    ("table", 3, 8),
    ("bench", 4, 9),
    ("bench", 15, 7),
    ("feast", 15, 8),
    ("bench", 16, 9),
    ("cask", 1, 10),
    ("cask", 2, 10),
    ("chest", 1, 11),
    ("plant", 6, 11),
    ("lute", 17, 10),
    ("stool", 16, 10),
    ("chest", 18, 11),
    ("plant", 14, 11),
    ("lamp", 8, 11),
    ("lamp", 12, 11),
]
STOPS = [
    (10, 12),
    (10, 6),
    (5, 5),
    (5, 2),
    (8, 2),
    (10, 3),
    (14, 4),
    (18, 5),
    (18, 9),
    (15, 10),
    (10, 9),
    (6, 9),
    (3, 10),
    (7, 10),
    (10, 10),
]


def course(layout):
    items = layout.get("items", PLAN)
    grid = [list("#" + "." * 19 + "#") for _ in range(13)]
    grid[0] = list("#" * 21)
    grid[12] = list("#" * 9 + "DDD" + "#" * 9)
    if not isinstance(items, list):
        raise ValueError("Provide an items array")
    stops = layout.get("stops", STOPS)
    if not isinstance(stops, list) or any(
        not isinstance(p, (list, tuple))
        or len(p) != 2
        or any(type(i) != int for i in p)
        for p in stops
    ):
        raise ValueError("Provide [x,y] stops in the tavern")
    for item in items:
        if not isinstance(item, (tuple, list)) or len(item) != 3:
            raise ValueError("Use [name,x,y]")
        name, x, y = item
        if (
            not isinstance(name, str)
            or name not in NAMES
            or type(x) != int
            or type(y) != int
            or not (1 <= x <= 20 - NAMES[name] and 1 <= y <= 11)
        ):
            raise ValueError(f"Invalid furniture placement {item}")
        for u in range(x, x + NAMES[name]):
            if grid[y][u] != ".":
                raise ValueError(f"Overlapping furniture at {u},{y}")
            grid[y][u] = "B"
    return (
        Course(
            "interior",
            16,
            dict(rows=["".join(row) for row in grid], stops=stops),
        ),
        items,
    )


def sprite(name, t):
    w = NAMES[name] * 16
    im = Image.new("RGBA", (w, 48))
    d = ImageDraw.Draw(im)
    R, L, E, P = d.rectangle, d.line, d.ellipse, d.polygon

    def wood(x, y, u, v):
        R((x, y, u, v), INK)
        R((x + 1, y + 1, u - 1, v - 1), OAK)
        L((x + 1, y + 1, u - 1, y + 1), "#e38945")
        L((x + 1, v - 2, u - 1, v - 2), "#5c2930")

    def flame(x, y, k):
        a = (0, 1, 0, -1)[(t + k) % 4]
        P([(x - 2, y), (x + a, y - 6 - abs(a)), (x + 2, y), (x, y + 1)], "#ff7122")
        L((x, y, x + a, y - 3), IVORY, 2)

    def candle(x, y):
        E((x - 3, y - 1, x + 3, y + 1), INK)
        L((x, y, x, y - 5), IVORY, 2)
        flame(x, y - 6, x)

    def bottle(x, y, k):
        c = ["#369877", "#a83047", "#438199", "#d77a26"][k % 4]
        R((x - 2, y - 5, x + 2, y), INK)
        R((x - 1, y - 5, x + 1, y - 1), c)
        L((x, y - 8, x, y - 5), c, 2)
        L((x, y - 9, x + 1, y - 9), GOLD)
        L((x - 1, y - 4, x - 1, y - 3), "#f4db9b")

    def ale(x, y):
        R((x - 3, y - 5, x + 4, y), INK)
        R((x - 2, y - 4, x + 1, y - 1), "#df7521")
        L((x + 3, y - 3, x + 3, y - 2), GOLD)
        L((x - 2, y - 5, x + 1, y - 5), IVORY, 2)
        d.point((x - 2, y - 3), IVORY)

    if name == "kegs":
        R((0, 3, 47, 46), INK)
        for y in (4, 25):
            wood(0, y, 47, y + 4)
        for x in (8, 23, 38):
            E((x - 7, 9, x + 7, 24), "#959097", outline=INK)
            E((x - 5, 11, x + 5, 22), "#964632", outline=DARK)
            L((x - 3, 14, x + 3, 14), "#bb6938")
            L((x, 19, x, 24), GOLD, 2)
            ale(x, 40)
        wood(0, 41, 47, 46)
    if name == "lute":
        E((0, 31, 11, 45), INK)
        E((1, 32, 10, 43), "#d67930")
        E((2, 31, 10, 41), GOLD)
        L((5, 36, 13, 15), INK, 5)
        L((5, 36, 13, 15), "#bc6632", 3)
        L((5, 36, 13, 15), IVORY)
        E((3, 35, 7, 39), DARK)
        L((2, 41, 6, 42), INK)
        for y in (15, 18, 21):
            L((9, y, 15, y), GOLD)
    if name == "shelf":
        R((0, 5, w - 1, 46), INK)
        for i in range(3):
            y = 17 + 12 * i
            wood(1, y, w - 2, y + 4)
            for j in range(6):
                x = 6 + 7 * j
                if (j + i) % 4 == 1:
                    ale(x, y - 1)
                else:
                    bottle(x, y - 1, j + 2 * i)
        for x in (0, w - 4):
            wood(x, 5, x + 3, 46)
        wood(0, 2, w - 1, 7)
    if name == "hearth":
        R((3, 0, 44, 46), INK)
        for j in range(8):
            for x in range(-4 if j % 2 else 4, 44, 10):
                a, b = max(4, x), min(43, x + 8)
                R((a, j * 6, b, j * 6 + 4), "#755063" if (j + x) % 3 else "#67465c")
                L((a, j * 6, b, j * 6), "#aa7370")
        E((8, 18, 39, 45), INK)
        R((8, 29, 39, 45), INK)
        for i in range(4):
            R(
                (9 + i * 2, 30 + i * 3, 38 - i * 2, 43),
                ["#582336", "#98252d", "#e74319", "#ff9622"][i],
            )
        for i in range(6):
            x = 13 + i * 4
            a = (i * 7 + 3 * t) % 11
            P(
                [(x - 3, 41), (x + 1, 35), (x - 1, 26 + a), (x + 4, 33), (x + 3, 41)],
                "#ff7b19",
            )
            P([(x - 2, 41), (x + 2, 32 + a // 2), (x + 3, 41)], "#ffeb65")
        for x in (11, 23):
            L((x, 40, x + 11, 42), "#572337", 3)
        wood(0, 14, 47, 19)
        # Carved stag head with antlers.
        for s in (-1, 1):
            L([(24, 10), (24 + s * 7, 6), (24 + s * 9, 1)], "#f4b568", 2)
            L((24 + s * 6, 6, 24 + s * 5, 2), "#f4b568")
        P([(19, 6), (28, 6), (25, 14), (22, 14)], "#c46a34")
        L((23, 12, 25, 12), INK)
        R((1, 44, 46, 47), "#633747")
        L((1, 44, 46, 44), "#e38b51")
    if name == "window":
        E((2, 3, 29, 31), INK)
        R((2, 15, 29, 44), INK)
        E((5, 6, 26, 29), "#475cb1")
        R((5, 16, 26, 38), "#556db5")
        E((17, 10, 22, 15), "#ffefae")
        for i in range(4):
            x = 6 + 5 * i
            P([(x - 2, 34), (x + 2, 18 + i % 3 * 4), (x + 5, 34)], "#223761")
        for x in (10, 16, 22):
            L((x, 8, x, 39), INK, 2)
        for y in (16, 27):
            L((4, y, 27, y), INK, 2)
        wood(0, 37, 31, 43)
        for x in (1, 27):
            R((x, 7, x + 3, 36), RED)
    if name == "banner":
        P([(1, 5), (14, 5), (14, 33), (8, 42), (1, 33)], "#641638")
        P([(3, 6), (12, 6), (12, 32), (8, 38), (3, 32)], RED)
        L((0, 4, 15, 4), GOLD, 2)
        L([(8, 12), (12, 21), (8, 29), (4, 21), (8, 12)], GOLD)
        L((8, 18, 8, 23), IVORY)
    if name in ("counter", "table", "bench", "cards"):
        bench = name == "bench"
        y = 34 if bench else 23 if name == "counter" else 27
        for x in (2, w - 7):
            wood(x, y + 5, x + 4, 46)
        if name == "counter":
            for x in range(0, w, 8):
                wood(x, 31, x + 7, 45)
            for x in range(3, w, 16):
                R((x, 39, x + 2, 41), GOLD)
            L((1, 44, w - 1, 44), DARK, 2)
        wood(0, y, w - 1, y + (7 if bench else 11))
        for v in range(y + 2, y + (6 if bench else 10), 3):
            L((1, v, w - 2, v), "#bc6035", 2)
            for x in range(3, w - 5, 12):
                L((x, v, x + 3, v), "#e18c45")
        if not bench:
            candle(6, y + 5)
            ale(w - 7, y + 8)
            if name == "cards":
                for x in (11, 16, 20):
                    R((x, y + 2, x + 3, y + 7), IVORY)
                    d.point((x + 1, y + 4), RED)
            else:
                for x in range(17, w - 12, 32):
                    E((x - 5, y + 2, x + 5, y + 8), "#f3c282")
                    E((x - 4, y + 3, x + 4, y + 6), "#9e4a26")
                    L((x - 2, y + 3, x, y + 5), GOLD)
                    bottle(x + 10, y + 6, x)
                if name == "counter":
                    candle(83, y + 4)
                    ale(36, y + 9)
    if name == "feast":
        im = sprite("table", t)
        d = ImageDraw.Draw(im)
        d.rectangle((12, 27, 35, 38), "#a3293f")
        for x in (13, 34):
            d.line((x, 27, x, 38), GOLD)
        d.ellipse((14, 26, 33, 35), IVORY, outline=INK)
        d.ellipse((16, 24, 29, 33), "#aa4825", outline=DARK)
        d.ellipse((18, 25, 26, 29), "#ed9634")
        d.line((27, 28, 32, 23), IVORY, 2)
        d.line((20, 33, 24, 33), "#75b246", 2)
        return im
    if name in ("stool", "chair"):
        if name == "chair":
            wood(2, 24, 13, 38)
        for x in (3, 10):
            wood(x, 37, x + 3, 46)
        E((1, 31, 14, 41), INK)
        E((2, 32, 13, 38), "#bf5536", outline=GOLD)
    if name == "cask":
        R((0, 28, 15, 43), INK)
        E((0, 37, 15, 46), INK)
        for x in range(2, 14, 3):
            L((x, 30, x, 43), "#ae5833", 2)
        for y in (33, 41):
            L((1, y, 14, y), "#574457", 3)
            L((2, y - 1, 12, y - 1), "#aea08b")
        E((0, 23, 15, 32), "#71352a", outline=INK)
        E((2, 25, 13, 30), outline="#ef9950")
        d.point((9, 27), GOLD)
    if name == "chest":
        wood(2, 28, 29, 45)
        wood(1, 26, 30, 35)
        for x in (5, 24):
            R((x, 27, x + 2, 44), "#444052")
        R((13, 33, 18, 39), GOLD)
        L((15, 35, 15, 37), INK)
    if name == "lamp":
        wood(4, 29, 11, 45)
        wood(1, 41, 14, 46)
        R((2, 18, 13, 32), INK)
        R((4, 19, 11, 29), "#f78822")
        flame(7, 28, 1)
        P([(0, 18), (7, 11), (15, 18)], INK)
        L((3, 17, 7, 13), "#c57942")
        L((2, 30, 13, 30), GOLD)
    if name == "post":
        wood(4, 6, 11, 45)
        for y in (4, 34, 41):
            wood(1, y, 14, y + 5)
        R((2, 15, 13, 30), INK)
        R((4, 17, 11, 28), "#ee6e21")
        R((5, 18, 10, 26), "#ffe266")
        L((7, 19, 7, 25), IVORY, 2)
        for y in (15, 29):
            L((1, y, 14, y), GOLD)
    if name == "plant":
        E((2, 31, 13, 45), "#c15a3a", outline=INK)
        for i in range(-6, 7, 3):
            P([(8, 35), (8 + i, 17 + abs(i)), (8 + i + 1, 30)], "#48835c")
            L((8, 34, 8 + i, 21 + abs(i)), "#8eb450")
    return im


def floor_tile(k):
    tile = Image.new("RGB", (16, 16), DARK)
    d = ImageDraw.Draw(tile)
    r = Random(82 + k)
    if k == 8:
        for y in (0, 8):
            for x in (0, 8):
                d.rectangle((x, y, x + 6, y + 6), "#714853")
                d.line((x, y, x + 6, y), "#986054")
    elif k == 9:
        d.rectangle((0, 0, 15, 15), "#842339")
        d.line([(7, 1), (14, 7), (7, 14), (1, 7), (7, 1)], "#c45b3e")
        d.rectangle((6, 6, 8, 8), "#ed9850")
    else:
        for y in range(0, 16, 4):
            d.rectangle(
                (0, y, 15, y + 2),
                r.choice(["#8d4737", "#854137", "#904938", "#9a503c"]),
            )
            x = r.randrange(12)
            d.line((x, y, x + 3, y), "#ac5c40")
            if r.random() < 0.38:
                d.line((x, y, x, y + 2), "#542834")
    return tile


def build(c, items, t, out, grid):
    im = Image.new("RGB", c.size, "#181221")
    depth = Image.new("L", im.size)
    d = ImageDraw.Draw(im)
    r = Random(5)
    base = [floor_tile(i) for i in range(10)]
    ids = []
    for j in range(13):
        row = []
        for i in range(21):
            k = (
                8
                if j == 0
                or i in (0, 20)
                or j == 12
                and i not in range(9, 12)
                or (j < 4 and 8 <= i <= 12)
                else 9 if 9 <= i <= 11 and j >= 5 else r.randrange(8)
            )
            row.append(k)
            im.paste(base[k], (16 * i, 32 + 16 * j))
        ids.append(row)
    for y in range(4, 54, 7):
        for x in range(-8 if y % 2 else 0, 336, 16):
            d.rectangle(
                (x, y, x + 14, y + 5), r.choice(["#673a49", "#78434b", "#563244"])
            )
            d.line((x, y, x + 14, y), "#95534c")
    for x in (0, 14, 112, 128, 192, 208, 318, 328):
        d.rectangle((x, 3, x + 6, 62), INK)
        d.rectangle((x + 1, 4, x + 4, 61), OAK)
        d.line((x + 1, 5, x + 1, 61), "#bc643b")
    for y in (2, 54):
        d.rectangle((0, y, 335, y + 6), INK)
        d.rectangle((1, y + 1, 334, y + 3), OAK)
        d.line((1, y + 1, 334, y + 1), "#bf7445")
    for x in (145, 189):
        for off, col in enumerate((DARK, GOLD, RED)):
            d.line((x + off, 112, x + off, 239), col)
    for x in (1, 321):
        d.rectangle((x, 59, x + 13, 235), INK)
        for j in range(60, 230, 16):
            d.rectangle((x + 2, j, x + 11, j + 14), "#663442")
            d.line((x + 2, j, x + 11, j), "#ae5c45")
    atlas = Image.new("RGBA", (128, 48 * len(NAMES)))
    meta = {}
    u = v = 0
    for key, count in NAMES.items():
        w = count * 16
        if u + w > 128:
            u = 0
            v += 48
        atlas.paste(sprite(key, t), (u, v))
        meta[key] = [u, v, w, 48]
        u += w
    atlas = atlas.crop((0, 0, 128, v + 48))
    atlas.save(out / f"furniture-{t}.png")
    if not t:
        (out / "objects").mkdir(exist_ok=True)
        for key, (u, v, w, h) in meta.items():
            atlas.crop((u, v, u + w, v + h)).save(out / "objects" / f"{key}.png")
        im.save(out / "room.png")
        sheet = Image.new("RGB", (80, 32))
        for k, tile in enumerate(base):
            sheet.paste(tile, (k % 5 * 16, k // 5 * 16))
        sheet.save(out / "atlas.png")
        (out / "furniture.json").write_text(
            json.dumps(dict(items=items, stops=c.stops, rects=meta, ids=ids), indent=2),
            encoding="utf8",
        )
    lights = []
    for key, x, y in sorted(items, key=lambda item: item[2]):
        u, v, w, h = meta[key]
        obj = atlas.crop((u, v, u + w, v + h))
        a, b = x * 16, y * 16
        ImageDraw.Draw(im, "RGBA").ellipse(
            (a - 2, b + 37, a + w + 3, b + 49), (28, 12, 35, 144)
        )
        im.paste(obj, (a, b), obj)
        depth.paste(
            c.center((x, y))[1] * 254 // im.height,
            (a, b, a + w, b + h),
            obj.getchannel("A"),
        )
        if key == "hearth":
            lights.append((a + 24, b + 36, 68))
        if key in ("post", "lamp"):
            lights.append((a + 8, b + 22, 42))
        if key in ("counter", "table", "cards", "feast"):
            lights.append((a + 6, b + 22, 35))
        if key == "counter":
            lights.append((a + 83, b + 18, 35))
    shade = Image.new("L", im.size, 82)
    pen = ImageDraw.Draw(shade)
    for j in range(12, 0, -1):
        for x, y, radius in lights:
            a = radius * j // 12
            pen.ellipse((x - a, y - a, x + a, y + a), round(82 * (j - 1) ** 2 / 144))
    im.paste("#190e29", (0, 0, *im.size), shade)
    d = ImageDraw.Draw(im, "RGBA")
    for x, y, radius in lights:
        for j in range(7, 0, -1):
            a = max(
                1, radius * j // 14 + (0, 1, 0, -1)[(t + x // 16 + 3 * (y // 16)) % 4]
            )
            d.ellipse((x - a, y - a, x + a, y + a), (255, 128, 23, 15))
    if grid:
        for p in c.cells:
            x, y = c.point(p)
            d.rectangle((x - 8, y - 8, x + 7, y + 7), outline=(255, 245, 200, 80))
    return im, depth


def create(args, out):
    from pixelai import tile_trials, course_light
    from pixelai.tile_trial_view import viewer
    from pixelai.stack_map import load

    if (
        args.mode != "interior"
        or args.tile_size not in (None, 16)
        or args.source
        or args.replace is not None
    ):
        raise ValueError(
            "Use --mode interior --tavern with native 16px cells and no external source"
        )
    layout = json.loads(args.layout.read_text(encoding="utf8")) if args.layout else {}
    if not isinstance(layout, dict) or "rows" in layout:
        raise ValueError("Tavern layouts use items and stops")
    c, items = course(layout)
    scenes = []
    for t in range(4):
        image, depth = build(c, items, t, out, args.grid)
        scenes.append((course_light.grade(image, args.light), depth))
    scenes[0][0].save(out / "map.png")
    args.slot = args.slot or 24
    actor = load(args.actor, args, None)
    course_light.actors(out, args.light, actor)
    poses = [c.pose(i / args.frames) for i in range(args.frames)]
    tile_trials.movie(out, args, scenes, actor, poses, args.hold)
    viewer(out, c, scenes, actor, args.hold)
    report = dict(
        mode="interior",
        theme="tavern",
        tile_size=16,
        qa=dict(objects=len(items), types=len(NAMES), route_steps=len(c.path)),
    )
    (out / "map.json").write_text(
        json.dumps(dict(**report, rows=c.grid, stops=c.stops, path=c.path), indent=2),
        encoding="utf8",
    )
    return report
