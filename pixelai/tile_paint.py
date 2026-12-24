"""Original test atlases. All coordinates are native pixels."""

import random
from PIL import Image, ImageDraw
from pixelai.tile_courses import MASKS, KEY


def shape(w, h, mode):
    mask = Image.new("L", (w, h))
    for y in range(h):
        for x in range(w):
            dx, dy = abs(2 * x + 1 - w) / w, abs(2 * y + 1 - h) / h
            if mode == "iso" and dx + dy > 1:
                continue
            if mode == "hex" and dx + 2 * dy > 2:
                continue
            mask.putpixel((x, y), 255)
    return mask


def shore(tile, bits):
    n = tile.width
    edge = n // 4
    for y in range(n):
        for x in range(n):
            gap = min(
                (
                    g
                    for i, g in enumerate((y, n - 1 - x, n - 1 - y, x))
                    if not bits & (1 << (2 * i))
                ),
                default=n,
            )
            for k, (u, v) in enumerate(
                ((n - 1 - x, y), (n - 1 - x, n - 1 - y), (x, n - 1 - y), (x, y))
            ):
                if not bits & (2 << (2 * k)):
                    if bits & (1 << (2 * k)) and bits & (1 << ((2 * k + 2) % 8)):
                        gap = min(gap, int((u * u + v * v) ** 0.5))
                    elif not bits & (1 << (2 * k)) and not bits & (
                        1 << ((2 * k + 2) % 8)
                    ):
                        gap = min(
                            gap,
                            n // 2
                            - int(
                                (max(0, n // 2 - u) ** 2 + max(0, n // 2 - v) ** 2)
                                ** 0.5
                            ),
                        )
            if gap <= edge + 1:
                color = (
                    "#288da6"
                    if gap < edge - 3
                    else (
                        "#54c7c5"
                        if gap < edge - 2
                        else (
                            "#b9f4d5"
                            if gap < edge - 1
                            else (
                                "#924f3a"
                                if gap < edge
                                else "#456337" if gap == edge else "#b9de5c"
                            )
                        )
                    )
                )
                ImageDraw.Draw(tile).point((x, y), color)


def make_tile(course, k, t):
    mode = course.mode
    w, h = course.tw, course.th
    key = KEY[k] if mode != "blob47" else ("~" if k == 47 else ".")
    tile = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(tile)
    rect, line = d.rectangle, d.line
    rng = random.Random(81 + k)
    dungeon = mode == "dungeon"
    home = mode == "interior"
    city = mode == "city"
    ground = (
        "#514864"
        if dungeon
        else "#bb7749" if home else "#a09898" if city else "#79b759"
    )
    rect((0, 0, w, h), ground)
    if home:
        for y in range(0, h, h // 4):
            line((0, y, w, y), "#935138")
            line((0, y + 1, w, y + 1), "#d49157")
            x = 2 if y % (h // 2) else w - 5
            line((x, y, x, y + h // 4), "#8d5137")
            d.point((x + 3, y + 2), "#945635")
    elif dungeon or city:
        rect((0, 0, w - 1, h - 1), outline="#413955" if dungeon else "#827b86")
        line((1, 1, w - 2, 1), "#695c78" if dungeon else "#bfb4ac")
        line((1, 1, 1, h - 2), "#625770" if dungeon else "#b3aca8")
        rect((w - 5, h - 5, w - 3, h - 4), "#473f59" if dungeon else "#948b8c")
    else:
        for _ in range(w * h // 32):
            x, y = rng.randrange(2, w - 2), rng.randrange(2, h - 2)
            line((x, y, x + 1, y), "#6bad51")
            d.point((x, y - 1), "#99c959")
    if key == "~":
        rect((0, 0, w, h), "#286498" if dungeon else "#288da6")
        for i in range(3):
            x = (3 + i * 7 + 2 * t) % w
            y = h * (1 + 2 * i) // 6
            for a in range(4):
                d.point(((x + a) % w, y), "#62d6d3" if i == 1 else "#369dbc")
    elif mode == "blob47":
        shore(tile, MASKS[k])
    elif key == "=":
        rect((0, 0, w, h), "#444a61" if city else "#e3b567")
        for i in range(w // 3):
            x, y = rng.randrange(w), rng.randrange(h)
            line((x, y, x + 1, y), "#50526b" if city else "#d79c58")
    elif key == ":":
        rect((0, 0, w, h), "#454961" if city else "#8f3d59")
        if city:
            for x in range(1, w, 5):
                rect((x, 1, x + 2, h - 2), "#eee5c6")
        else:
            d.polygon(
                [(w // 2, 1), (w - 2, h // 2), (w // 2, h - 2), (1, h // 2)],
                outline="#e7a257",
            )
            rect((w // 2 - 1, h // 2 - 1, w // 2 + 1, h // 2 + 1), "#d7684b")
    elif key == "#":
        rect((0, 0, w, h), "#283048" if dungeon else "#633e49")
        for y in range(0, h, h // 2):
            for x in range(-w // 2 if y else 0, w, w):
                rect(
                    (x, y, x + w - 2, y + h // 2 - 2),
                    "#646381" if dungeon else "#b35243" if city else "#925044",
                )
                line((x, y, x + w - 2, y), "#9697ad" if dungeon else "#f08959")
    elif key == "D":
        rect((0, 0, w, h), "#976542")
        for x in range(0, w, 4):
            line((x, 0, x, h), "#693e3b")
        for x in (0, w - 3):
            rect((x, 0, x + 2, h), "#35314c")
            rect((x, 3, x + 2, 5), "#f8c261")
    elif key in "BO":
        rect((1, 1, w - 2, h - 2), "#3b2c41")
        rect((2, 2, w - 3, h - 3), "#93634b" if key == "B" else "#73718c")
        rect((3, 3, w - 4, h - 4), outline="#ebac62" if key == "B" else "#ada6ab")
        if key == "B":
            line((3, 3, w - 4, h - 4), "#e2a455", 2)
            line((3, h - 4, w - 4, 3), "#e2a455", 2)
    tile.putalpha(shape(w, h, mode))
    return tile


def atlas(course, t):
    count = 48 if course.mode == "blob47" else len(KEY)
    cols = 8 if count == 48 else 5
    sheet = Image.new("RGBA", (course.tw * cols, course.th * (count // cols)))
    for i in range(count):
        sheet.paste(
            make_tile(course, i, t), (i % cols * course.tw, i // cols * course.th)
        )
    return sheet


def prop(canvas, course, p, x, y, t):
    """Draw fixtures placed by the built-in layouts, above the cell surface."""
    d = ImageDraw.Draw(canvas)
    rect, line = d.rectangle, d.line
    key = course.token(p)
    if key == "+":
        d.ellipse((x - 7, y - 3, x + 8, y + 3), "#447145")
        rect((x - 2, y - 13, x + 2, y), "#663e36")
        line((x - 1, y - 12, x - 1, y - 1), "#c27d42")
        for i in range(3):
            r = 10 - 2 * i
            v = y - 6 - i * 6
            for j, ink in enumerate(
                ("#20434a", "#246459", "#328a5a", "#65b947", "#a2d64d")
            ):
                if r - j < 1:
                    break
                d.polygon(
                    [
                        (x - r + j, v - j),
                        (x - 1, v - r - 4),
                        (x + r - 2 * j, v - j),
                        (x - 1, v + 2 - j),
                    ],
                    ink,
                )
    if key == "*":
        rect((x - 3, y - 2, x + 3, y + 1), "#302943")
        rect((x - 1, y - 16, x + 1, y), "#44324c")
        rect((x - 4, y - 19, x + 4, y - 12), "#342d43")
        rect((x - 3, y - 18, x + 3, y - 13), "#f08038")
        rect((x - 2, y - 17, x + 2, y - 14), "#ffdf62" if t % 3 else "#fff7ba")
        line((x - 3, y - 20, x + 3, y - 20), "#c9794a")
    if key == "#" and course.mode == "city":
        rect((x - 5, y - 4, x + 5, y + 2), "#442f49")
        rect((x - 4, y - 3, x + 4, y), "#ffcc79" if (p[0] + p[1]) % 3 else "#82acc3")
        line((x, y - 4, x, y + 1), "#49384e")
    if key == "=" and course.mode == "city":
        if p[0] == 6:
            line((x, y - 4, x, y + 4), "#efb556", 2)
        elif p[1] == 5:
            line((x - 4, y, x + 4, y), "#efb556", 2)
    if key == "O" and course.mode == "iso":
        v = y - 7 - (0, 1, 2, 1)[t % 4]
        d.ellipse((x - 6, y - 2, x + 6, y + 2), "#413759")
        d.polygon([(x, v - 12), (x + 6, v - 3), (x, v + 5), (x - 6, v - 3)], "#74f6f1")
        d.polygon([(x, v - 10), (x + 5, v - 3), (x, v + 4)], "#4379da")
        d.polygon([(x - 5, v - 3), (x, v + 4), (x, v - 3)], "#279cbd")
        line((x - 4, v - 5, x - 1, v - 10), "#fffbd3")
    if key == "*" and course.mode == "dungeon":
        v = y - 17
        d.polygon(
            [
                (x - 4, v + 3),
                (x - 3, v - 5),
                (x, v - 3),
                (x + 1, v - 8 + t % 3),
                (x + 4, v + 2),
            ],
            "#f9632f",
        )
        d.polygon([(x - 2, v + 3), (x, v - 4 + t % 3), (x + 2, v + 3)], "#ffee79")


def finishing(scene, c, t):
    """World-space accents kept off the source atlas and its edge diagnostics."""
    d = ImageDraw.Draw(scene, "RGBA")
    for p in c.cells:
        x, y = c.point(p)
        key = c.token(p)
        if key == "*":
            for r in range(17, 4, -3):
                d.ellipse(
                    (x - r, y - 15 - r, x + r, y - 15 + r),
                    (255, 187, 73, 10 + 3 * (t % 3)),
                )
        if key == "~" and (p[0] * 3 + p[1] * 7) % 5 == 0:
            x += t % 4 - 2
            d.line((x - 3, y, x + 2, y), (159, 237, 221, 190))
            d.line((x + 1, y - 2, x + 3, y - 2), (242, 252, 200, 145))
        if c.mode == "blob47" and key != "~":
            rng = random.Random(p[0] * 87 + p[1])
            for i in range(3):
                u = x + rng.randint(-3, 3)
                v = y + rng.randint(-2, 3)
                d.line((u, v, u, v - 2), "#508243")
                d.line(
                    (u - 1, v - 2, u + 1, v - 2),
                    rng.choice(["#ffeb8e", "#ff9a58", "#a8dc59"]),
                )
