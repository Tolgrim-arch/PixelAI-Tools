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
    "chair_left": 1,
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
    ("plant", 19, 1),
    ("counter", 1, 3),
    ("stool", 2, 4),
    ("stool", 4, 4),
    ("stool", 6, 4),
    ("chair", 15, 3),
    ("cards", 16, 3),
    ("chair_left", 18, 3),
    ("lamp", 1, 6),
    ("lamp", 19, 6),
    ("post", 8, 11),
    ("post", 12, 11),
    ("bench", 3, 7),
    ("table", 3, 8),
    ("bench", 3, 9),
    ("chair_left", 6, 8),
    ("bench", 15, 7),
    ("feast", 15, 8),
    ("bench", 15, 9),
    ("chair", 14, 8),
    ("cask", 1, 11),
    ("cask", 1, 10),
    ("cask", 2, 10),
    ("chest", 4, 11),
    ("stool", 17, 11),
    ("lute", 18, 11),
    ("plant", 19, 11),
]
STOPS = [
    (10, 12),
    (10, 6),
    (5, 5),
    (6, 2),
    (8, 2),
    (10, 3),
    (14, 4),
    (18, 5),
    (18, 9),
    (17, 10),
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
    # Orient side chairs even when reloading a layout saved before left-facing props.
    dining = {
        (u, y)
        for name, x, y in items
        if name in ("cards", "table", "feast")
        for u in range(x, x + NAMES[name])
    }
    oriented = []
    for name, x, y in items:
        if name in ("chair", "chair_left"):
            left = (x - 1, y) in dining
            right = (x + 1, y) in dining
            if left != right:
                name = "chair_left" if left else "chair"
        oriented.append((name, x, y))
    return (
        Course(
            "interior",
            16,
            dict(rows=["".join(row) for row in grid], stops=stops),
        ),
        oriented,
    )


def sprite(name, t):
    w = NAMES[name] * 16
    im = Image.new("RGBA", (w, 48))
    d = ImageDraw.Draw(im)
    R, L, E, P = d.rectangle, d.line, d.ellipse, d.polygon

    # One shared ramp for staves, seating, fittings and small tableware.
    def stamp(x, y, rows, extra=None, flip=False):
        colors = {
            "#": INK,
            "d": "#502435",
            "b": "#80402e",
            "w": "#ac5933",
            "h": "#df8946",
            "g": "#f4bb65",
            "s": "#494052",
            "m": "#807180",
            "l": "#cfb79b",
            "f": IVORY,
        }
        colors.update(extra or {})
        for j, row in enumerate(rows.split()):
            for i, ch in enumerate(row[::-1] if flip else row):
                if ch != ".":
                    d.point((x + i, y + j), colors[ch])

    def wood(x, y, u, v):
        R((x, y, u, v), INK)
        R((x + 1, y + 1, u - 1, v - 1), OAK)
        L((x + 1, y + 1, u - 1, y + 1), "#df8946")
        if v - y >= 4:
            L((x + 1, v - 1, u - 1, v - 1), "#502435")
        if u - x >= 4:
            L((x + 1, y + 2, x + 1, v - 2), "#ac5933")
        if u - x > 10:
            for a in (x + 2, u - 2):
                d.point((a, y + 2), DARK)

    def candle(x, y):
        stamp(x - 3, y - 6, "..###.. ..#fg#. ..#fg#. ..#gg#. .#hwwh# #hgggw# .#####.")
        a = (0, 1, 0, -1)[(t + x) % 4]
        L((x, y - 7, x + a, y - 10), "#ff9d27", 2)
        L((x, y - 7, x, y - 8), IVORY)

    def bottle(x, y, k):
        body, shine = [
            ("#246058", "#73b491"),
            ("#893441", "#ea8261"),
            ("#38517a", "#82a9bc"),
            ("#974f28", "#efac46"),
        ][k % 4]
        stamp(
            x - 2,
            y - 9,
            "..g.. .#a#. .#a#. .#a#. #vaa# #vaa# #aaa# #ggb# #aad# .###.",
            {"a": body, "v": shine},
        )

    def ale(x, y):
        stamp(
            x - 3,
            y - 6,
            ".ff.f... fffff#.. #hwwb### #hwwb#.# #hwwb#g# #mbbs##. .####...",
        )

    if name == "kegs":
        R((0, 3, 47, 46), INK)
        for y in (4, 25, 41):
            wood(0, y, 47, y + 4)
        for x in (8, 23, 38):
            stamp(
                x - 7,
                9,
                """
            ....#######....
            ..##llmmmms##..
            .#lm######sms#.
            .#m#hhwhhwbdm#.
            #l#wwbwwbwwbd##
            #m#wwbwwbwwbdm#
            #m#wwbwwbwwbdm#
            #m#wwbwwbwwbdm#
            #s#wwb###bwbdm#
            #s#bbb#g#bbsds#
            .#sdb#ggg#bds#.
            .#ms##dg###ms#.
            ..##sm#h#ms##..
            ....###g###....
            """,
            )
            ale(x, 40)
        for x in (0, 45):
            wood(x, 4, x + 2, 45)
    if name == "lute":
        # A-frame instrument stand with a broad base and padded neck rest.
        for x in (2, 13):
            L((x, 46, 10, 24), INK, 3)
            L((x, 46, 10, 24), OAK)
        wood(0, 43, 15, 47)
        L((6, 26, 13, 26), GOLD, 2)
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
            for j, x in enumerate((7, 13, 20, 27, 34, 40)):
                if (i, j) in ((1, 1), (2, 4)):
                    continue
                if (i, j) in ((0, 3), (1, 4), (2, 0), (2, 1)):
                    ale(x, y - 1)
                else:
                    bottle(x, y - 1, (j + i * 2) % 4)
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
        # A recessed opening with wedge-shaped stones and reflected firelight.
        for inset, col in (
            (0, INK),
            (1, "#b47c68"),
            (2, "#835058"),
            (5, INK),
            (6, "#492039"),
        ):
            E((4 + inset, 18 + inset, 43 - inset, 47 - inset), col)
            R((4 + inset, 32, 43 - inset, 44), col)
        for x, y, u, v in (
            (8, 23, 13, 27),
            (16, 19, 18, 24),
            (31, 19, 29, 24),
            (39, 23, 34, 27),
        ):
            L((x, y, u, v), DARK)
        for x in (4, 38):
            for y in (32, 38):
                L((x, y, x + 5, y), INK)
        for i in range(3):
            E(
                (10 + i * 2, 32 + i * 2, 37 - i * 2, 44),
                ("#922633", "#cb3c1c", "#ff7922")[i],
            )
        for i, x in enumerate((15, 23, 31)):
            phase = (t + i) % 4
            h = (9, 16, 10)[i] + (1, -2, 0, 2)[phase]
            for j in range(h):
                sway = round((j / h) * (-3, 2, 3, -2)[phase]) + (
                    1 if j < h // 2 else -1
                )
                r = int(5 * (1 - j / h) ** 0.85)
                a = x + sway
                L((a - r, 40 - j, a + r, 40 - j), "#ff7922")
                if r > 1:
                    L((a - r + 2, 40 - j, a + r - 1, 40 - j), "#ffbd36")
                if r >= 3:
                    L((a - 1, 40 - j, a + 1, 40 - j), IVORY)
            if i != 1:
                d.point((x + phase, 27 - phase), GOLD)
        for x, y, k in ((11, 39, 3), (23, 41, -3), (16, 40, 1)):
            L((x, y, x + 12, y + k), INK, 4)
            L((x, y - 1, x + 11, y + k - 1), "#a4422e", 2)
            L((x + 2, y - 2, x + 6, y + k // 2 - 2), "#ff8730")
        for x in (11, 35):
            L((x, 38, x, 43), INK, 2)
        wood(0, 14, 47, 19)
        stamp(
            12,
            0,
            """
        ..g................g...
        ..g..g..........g..g...
        ..hg.h..........h.gh...
        ...ghh..........hhg....
        ....hh...####...hh.....
        .....wh##hwhw##hw......
        ...#hbbwhhhwwbbbwh#....
        ....###whghwbb###......
        .......#dwhwd#.........
        .......#hwgwb#.........
        ........#wgw#..........
        ........#bwb#..........
        .........###...........
        """,
        )
        for x in (1, 12, 24, 36):
            R((x, 43, x + 10, 47), INK)
            R((x + 1, 44, x + 10, 46), "#815056")
            L((x + 1, 44, x + 9, 44), "#ec9250")
    if name == "window":
        # Leaded glass allows repeated arches without repeating a skyline.
        for inset, c in enumerate((INK, "#b9693a", "#793638", DARK, INK, "#395077")):
            E((1 + inset, 2 + inset, 30 - inset, 31 - inset), c)
            R((1 + inset, 16, 30 - inset, 41), c)
        for y in range(8, 38):
            for x in range(6, 26):
                if im.getpixel((x, y))[:3] != (57, 80, 119):
                    continue
                k = (x - 6) % 10
                c = ("#495783", "#6478a0", "#7792ac")[(y - 8) // 10]
                if (k + y) % 10 == 0 or (k - y) % 10 == 0:
                    c = "#2c3151"
                if k in (0, 1) or y == 20:
                    c = INK
                d.point((x, y), c)
        wood(0, 37, 31, 43)
        for x in (2, 26):
            wood(x, 18, x + 3, 36)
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
                d.point((x, 41), GOLD)
            L((1, 44, w - 1, 44), DARK, 2)
        # Top planes have a narrow bevel and a darker vertical apron.
        bottom = y + (8 if bench else 14)
        wood(0, y, w - 1, bottom)
        L((1, bottom - 2, w - 2, bottom - 2), DARK, 2)
        L((1, bottom - 3, w - 2, bottom - 3), "#da8247")
        if not bench:
            for x in (3, w - 5):
                d.point((x, bottom - 1), GOLD)
        for v in range(y + 2, y + (6 if bench else 10), 3):
            L((1, v, w - 2, v), "#bc6035", 2)
            for x in range(3, w - 5, 12):
                L((x, v, x + 3, v), "#e18c45")
        if not bench:
            candle(6, y + 5)
            ale(w - 7, y + 8)
            if name == "cards":
                for x, offset in ((11, 1), (16, 3), (21, 1)):
                    R((x - 1, y + offset, x + 3, y + offset + 6), DARK)
                    R((x, y + offset, x + 2, y + offset + 4), "#ffda90")
                    d.point((x + 1, y + offset + 2), RED if offset == 1 else INK)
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
    if name in ("chair", "chair_left"):
        stamp(
            0,
            22,
            """
        ...####.........
        .##hww#.........
        #hhwbb#.........
        #wwbdb#.........
        #wbd#b#.........
        #wb##b#.........
        #wb##b#.........
        #wb##b#.........
        #wbd#b#.........
        #wwbb#########..
        #wb#hhhhhhhhhw#.
        #wb#wwwbwwwwww#.
        #wb#bbbbbbbbb##.
        #wb#hhhhhhhhw#..
        #wb#wwwwwwwwb#..
        #wbhhhhhhhhhb#..
        #wwbbbbbbbbbd#..
        #wbdddddddddd#..
        #wb########wb#..
        #wb#.#b#..#wb#..
        #wb#.#b#..#wb#..
        #bb#.###..#bb#..
        #bd#......#bd#..
        ####......####..
        """,
            flip=name == "chair_left",
        )
    if name == "stool":
        for x in (3, 10):
            wood(x, 37, x + 3, 46)
        E((1, 31, 14, 41), INK)
        E((2, 32, 13, 39), OAK)
        E((2, 32, 13, 37), "#b26943", outline="#d28a4b")
        L((4, 34, 11, 34), "#955234")
    if name == "cask":
        stamp(
            0,
            25,
            """
        ....########....
        ..##ghhhhhww##..
        .#hhbbbbbbbbww#.
        .#wbbwwwwwbbdb#.
        .#whhbbbbbbwwb#.
        .#bwwhhhhwwbbd#.
        .#llmmmmmmmsss#.
        #mlmmsssssssss##
        #s##bbbbbbbb##s#
        #hwbhwwbwwbwbdd#
        #hwbhwwbwwbwbdd#
        #hwbhwwbwwbwbdd#
        #hwbhwwbwwbwbdd#
        #wwbwwbbwwbbbdd#
        #mlmbbbbbbbbmsd#
        .#smlmmmmmmsss#.
        .#bssssssssssd#.
        .#wbwwbwbbdbbd#.
        .#bbbwbbbbbbdd#.
        ..##dddddddd##..
        ....########....
        """,
        )
    if name == "chest":
        R((2, 30, 29, 45), INK)
        for y, c in enumerate(
            (
                "#df8946",
                "#ac5933",
                OAK,
                DARK,
                OAK,
                "#ac5933",
                OAK,
                DARK,
                INK,
                "#ac5933",
                OAK,
                DARK,
                OAK,
                DARK,
            )
        ):
            L((3, 31 + y, 28, 31 + y), c)
        for x in (4, 23):
            R((x, 31, x + 3, 44), INK)
            L((x + 1, 31, x + 1, 43), "#807180", 2)
            for y in (32, 37, 42):
                d.point((x + 1, y), "#cfb79b")
        stamp(
            12,
            35,
            ".######. #ghhhhw# #hggggw# #hg##gw# #hg##gw# #hgg#gw# .#wwww#. ..####..",
        )
    if name in ("post", "lamp"):
        if name == "post":
            wood(2, 4, 13, 46)
            L((5, 7, 5, 43), "#b46237")
            for y in (3, 36, 42):
                wood(0, y, 15, y + 5)
        else:
            wood(4, 25, 11, 45)
            wood(1, 41, 14, 46)
        stamp(
            1,
            13,
            """
        .....####.....
        ....#mddm#....
        .....#ss#.....
        ....#mlms#....
        ..##lmsssd##..
        .#lmsssssssd#.
        .############.
        ..#mgwwwgms#..
        ..#mgffggms#..
        ..#mgffggms#..
        ..#mgffggms#..
        ..#mgffggms#..
        ..#mgfgwwms#..
        .#sssssssssd#.
        .#llmmmmmmss#.
        ..##########..
        ....#sssd#....
        .....####.....
        """,
        )
        d.point((7 + (0, 1, 0, -1)[t], 20), IVORY)
    if name == "plant":
        stamp(
            0,
            20,
            """
        .......##.......
        ...##.#va#..##..
        ..#va##va#.#va#.
        ..#vvaaav##vaa#.
        ...#vaavaaava#..
        .##.#aavaava#...
        #vva##avaaav###.
        #avva#aavaavvva#
        .#aava#avaaaa##.
        ...##a#ava###...
        .....#aaaa#.....
        ..####aaaa####..
        .#ghhhhhhhwwww#.
        .#wwwwwwwwwbbb#.
        .#bbbbbbbbbddd#.
        ..#hhhhhhwwbb#..
        ..#whhwwwwbbd#..
        ..#whhwwwwbbd#..
        ...#hwwwwbbd#...
        ...#wwwwbbbd#...
        ....#bbbbdd#....
        ....#whhwbb#....
        ....########....
        """,
            {"a": "#235346", "v": "#799757"},
        )
    return im


def floor_tile(k):
    tile = Image.new("RGB", (16, 16), DARK)
    d = ImageDraw.Draw(tile)
    r = Random(82 + k)
    if k == 8:
        for y in (0, 8):
            for x in (0, 8):
                d.rectangle((x, y, x + 6, y + 6), "#674450")
                d.line((x, y, x + 6, y), "#815453")
    elif k == 9:
        d.rectangle((0, 0, 15, 15), "#772237")
        d.line([(7, 1), (14, 7), (7, 14), (1, 7), (7, 1)], "#92303b")
    else:
        # Longer, quieter boards leave the value contrast for the furniture.
        for y in (0, 8):
            c = r.choice(["#754037", "#7e4538", "#804839", "#794135"])
            d.rectangle((0, y, 15, y + 7), c)
            d.line((0, y, 15, y), "#552f33")
            d.line((0, y + 1, 15, y + 1), "#8f513a")
            x = r.randrange(10)
            d.line((x, y + 4, x + 5, y + 4), "#703835")
            if r.random() < 0.45:
                d.line((x, y, x, y + 7), "#552f33")
                d.point((x + 2, y + 3), "#502c30")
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
                or (j < 3 and 8 <= i <= 12)
                else 9 if 8 <= i <= 12 and 4 <= j <= 8 else r.randrange(8)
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
    # Small woven hearth rug with fringe and the banner motif.
    for a, col in enumerate((INK, "#95363a", "#c48143", "#6f2336", "#94373c")):
        d.rectangle((128 + a, 96 + a, 207 - a, 175 - a), outline=col)
    for x in range(130, 207, 3):
        for y, s in ((96, -1), (175, 1)):
            d.line((x, y + s, x, y + 3 * s), "#bd814e")
    # Use the stag emblem from the mantel as a two-tone woven medallion.
    for a, col in ((30, "#ac493d"), (27, "#d4954b"), (24, "#502038"), (21, "#661f32")):
        d.polygon([(168, 135 - a), (168 + a, 135), (168, 135 + a), (168 - a, 135)], col)
    for sign in (-1, 1):

        def stitch(points, col, width):
            d.line([(168 + sign * x, 135 + y) for x, y in points], col, width)

        stitch([(1, 0), (11, -6), (11, -12)], "#e8aa52", 2)
        stitch([(7, -4), (6, -12)], "#e8aa52", 2)
        stitch([(11, -6), (14, -7), (15, -9)], "#e8aa52", 2)
        stitch([(4, 1), (10, 0), (7, 3), (4, 3)], "#de8744", 2)
    d.polygon([(163, 135), (168, 132), (173, 135), (170, 146), (166, 146)], "#edaa4e")
    for x in (165, 171):
        d.line((x, 137, x, 138), DARK)
    d.rectangle((167, 143, 169, 144), DARK)
    for x in (140, 195):
        for y in (108, 163):
            for a, col in ((6, "#bc633d"), (3, "#f1b34f")):
                d.polygon([(x, y - a), (x + a, y), (x, y + a), (x - a, y)], col)
    # Door sill and iron straps frame the open entrance.
    for y in (225, 232):
        d.rectangle((144, y, 191, y + 6), OAK, outline=INK)
        d.line((145, y + 1, 190, y + 1), "#b56c42")
    for x in (145, 186):
        d.rectangle((x, 225, x + 3, 238), DARK)
        for y in (227, 236):
            d.point((x + 1, y), GOLD)
    for x in (1, 321):
        d.rectangle((x, 59, x + 13, 235), INK)
        for j in range(60, 230, 16):
            d.rectangle((x + 2, j, x + 11, j + 14), "#663442")
            d.line((x + 2, j, x + 11, j), "#ae5c45")
    for x, u in ((0, 143), (192, 335)):
        d.rectangle((x, 224, u, 239), INK)
        for j in range(x + 1, u, 16):
            d.rectangle((j, 226, j + 13, 235), "#532837")
            d.line((j, 226, j + 13, 226), "#8f4937")
        d.line((x, 237, u, 237), "#7e3931")
    # Exposed timber joints tie the front posts into the sill.
    for a, b in ((1, 143), (192, 334)):
        wood_y = 226
        d.rectangle((a, wood_y, b, 235), INK)
        d.rectangle((a, 227, b, 231), OAK)
        d.line((a, 227, b, 227), "#bf7743")
        for x in range(a + 3, b, 24):
            d.rectangle((x, 226, x + 3, 233), DARK)
            d.point((x + 1, 228), "#cc9960")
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
    # Window light falls onto the boards behind the seating.
    daylight = ImageDraw.Draw(im, "RGBA")
    for key, x, y in items:
        if key == "window":
            for j in range(3):
                for i in range(4):
                    u = x * 16 + 4 + 6 * i - j * 4
                    v = y * 16 + 47 + 9 * j
                    daylight.polygon(
                        [(u, v), (u + 4, v), (u, v + 7), (u - 4, v + 7)],
                        (112, 157, 205, 68 - 17 * j),
                    )
    windows = []
    lights = []
    for key, x, y in sorted(items, key=lambda item: item[2]):
        u, v, w, h = meta[key]
        obj = atlas.crop((u, v, u + w, v + h))
        a, b = x * 16, y * 16
        if key == "lamp" and x in (1, 19):
            u = 12 if x == 1 else 323
            d.line((u, b + 32, a + 8, b + 39), INK, 5)
            d.line((u, b + 31, a + 8, b + 38), OAK, 2)
        ImageDraw.Draw(im, "RGBA").ellipse(
            (a - 2, b + 37, a + w + 3, b + 49), (28, 12, 35, 144)
        )
        im.paste(obj, (a, b), obj)
        depth.paste(
            c.center((x, y))[1] * 254 // im.height,
            (a, b, a + w, b + h),
            obj.getchannel("A"),
        )
        if key == "window":
            windows.append((a + 16, b + 20, 33))
        if key == "hearth":
            lights.append((a + 24, b + 36, 95))
        if key in ("post", "lamp"):
            lights.append((a + 8, b + 24, 52))
        if key in ("counter", "table", "cards", "feast"):
            lights.append((a + 6, b + 22, 49))
        if key == "counter":
            lights.append((a + 83, b + 18, 35))
    shade = Image.new("L", im.size, 106)
    pen = ImageDraw.Draw(shade)
    for j in range(12, 0, -1):
        for x, y, radius in windows + lights:
            a = radius * j // 12
            pen.ellipse((x - a, y - a, x + a, y + a), round(106 * (j - 1) ** 2 / 144))
    im.paste("#190e29", (0, 0, *im.size), shade)
    d = ImageDraw.Draw(im, "RGBA")
    for x, y, radius in lights:
        for j in range(7, 0, -1):
            a = max(
                1, radius * j // 14 + (0, 1, 0, -1)[(t + x // 16 + 3 * (y // 16)) % 4]
            )
            d.ellipse((x - a, y - a, x + a, y + a), (255, 128, 23, 9))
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
    args.slot = args.slot or 28
    actor = (
        traveler(out, args)
        if args.actor == "@traveler"
        else load(args.actor, args, None)
    )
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


def traveler(out, args):
    """Dress a fresh articulated compact rig without changing the base mannequin."""
    from pixelai.stack_compact import compact, PORCELAIN
    from pixelai.stack_rig import export_articulated_rig
    from pixelai.stack_map import jointed
    from PIL import ImageColor

    parts, motion = compact()
    ramps = {
        "linen": "593247 894348 b46246 d98654 eeae6b f8ce8b",
        "wool": "1c2933 234146 345952 4b7965 8da877 caca89",
        "hair": "261528 472238 753335 a34727 cc6a2e f6ac56",
        "leather": "1c1623 2f1929 452433 603037 803d30 a65b35",
        "brass": "603037 8c4528 b56826 d58a36 e9ad40 fbd674",
    }
    colors = {
        k: [ImageColor.getcolor("#" + v, "RGBA") for v in row.split()]
        for k, row in ramps.items()
    }
    for part in parts:
        n = part.name
        v = part.volume
        for z in range(v.height):
            for y in range(v.depth):
                for x in range(v.width):
                    pixel = v.get(x, y, z)
                    if pixel is None:
                        continue
                    mat = "wool"
                    if n == "head":
                        # Continue the mantle around the head. Leave the face
                        # exposed only inside the front opening of the hood.
                        opening = y >= 10 and z < 12 and abs(x - 9) <= 5
                        mat = "linen" if opening else "wool"
                        if opening and (z >= 10 or abs(x - 9) == 5):
                            mat = "hair"
                        if not opening:
                            v.set(
                                x,
                                y,
                                z,
                                colors[mat][min(4, max(1, PORCELAIN.index(pixel) - 1))],
                            )
                            continue
                    elif n.endswith(("shin", "foot", "thigh")):
                        mat = "leather"
                    elif n.endswith("forearm") and z < 4:
                        mat = "linen"
                    elif n in ("breath", "spine"):
                        mat = "brass" if y > 10 and abs(x - 9) < 2 else "leather"
                    elif n == "neck" or n == "torso" and z >= 6:
                        mat = "brass"
                    v.set(x, y, z, colors[mat][PORCELAIN.index(pixel)])
        # Scalloped wool mantle, with a short fall over the back of the tunic.
        if n == "torso":
            for z in range(10):
                radius = 7 if z < 8 else 6
                for dx in range(-radius, radius + 1):
                    y = 2 + round(3 * (dx / radius) ** 2)
                    color = colors["wool"][min(5, 2 + (dx + radius) // 5 + z // 7)]
                    if z == 0:
                        color = colors["brass"][3]
                    for j in range(y, y + 3):
                        v.set(9 + dx, j, z, color)

    path = export_articulated_rig(
        "traveler", parts, str(out / "traveler"), motion=motion
    )["rig_json"]
    return jointed(
        [
            "--from-manifest",
            str(path),
            "--face",
            "anime",
            "--iris",
            "#50332c",
            "--outline",
            "warm",
        ],
        args,
    )
