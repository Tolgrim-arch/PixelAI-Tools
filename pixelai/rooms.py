"""Small room fixtures and quantized pools of light on the built-in maps."""

from random import Random
from PIL import Image, ImageDraw


def fixture(d, c, p, x, y):
    key = c.token(p)
    rect, line = d.rectangle, d.line
    if c.mode == "interior" and key == "#":
        u = x - c.tw // 2
        v = y - c.th // 2
        for off, col in (
            (0, "#683346"),
            (1, "#bb6747"),
            (2, "#ffb356"),
            (4, "#6c3540"),
            (5, "#4b283f"),
        ):
            line((u, v + off, u + c.tw - 1, v + off), col)
        if p[0] % 4 == 0:
            rect((x - 3, v + 3, x + 3, v + c.th + 10), "#552a3e")
            rect((x - 2, v + 3, x + 1, v + c.th + 9), "#874039")
            line((x - 1, v + 4, x - 1, v + c.th + 8), "#bf693e")
            for j in (4, c.th + 6):
                line((x - 3, v + j, x + 3, v + j), "#382841", 2)
        return True
    if c.mode == "interior" and key == "B" and p[1] == 4:
        rect((x - 7, y - 7, x + 6, y + 6), "#45243a")
        rect((x - 6, y - 8, x + 5, y + 4), "#a83f51")
        rect((x - 5, y - 7, x + 4, y - 3), "#f5bb77")
        line((x - 4, y - 6, x + 3, y - 6), "#ffe7a1")
        line((x - 5, y, x + 4, y), "#e76950")
        return True
    if c.mode == "dungeon" and key == "O":
        rect((x - 6, y - 6, x + 5, y + 6), "#323146")
        d.polygon([(x, y - 6), (x + 4, y), (x, y + 5), (x - 4, y)], outline="#51bbb5")
        line((x, y - 2, x, y + 2), "#b4ffe4")
        return True
    if (
        c.mode == "dungeon"
        and key == "#"
        and p[1] + 1 < len(c.grid)
        and c.grid[p[1] + 1][p[0]] == "."
        and (p[0] + p[1] * 7) % 5 == 1
    ):
        rect((x - 5, y - 4, x + 5, y + 16), "#331e3a")
        rect((x - 4, y - 3, x + 4, y + 14), "#942e4d")
        line((x - 5, y - 5, x + 5, y - 5), "#c38455", 2)
        d.polygon(
            [(x, y), (x - 3, y + 5), (x, y + 9), (x + 3, y + 5)], outline="#e9a460"
        )
        return True
    if c.mode == "interior" and key == "+":
        rect((x - 5, y - 6, x + 4, y + 1), "#523041")
        rect((x - 4, y - 5, x + 3, y), "#c3613e")
        line((x - 5, y - 6, x + 4, y - 6), "#fda755", 2)
        for i in range(-6, 7, 3):
            v = y - 16 + abs(i)
            line((x, y - 6, x + i, v), "#245249", 3)
            line((x, y - 8, x + i, v - 2), "#8ebb57", 2)
        return True
    if c.mode == "interior" and key == "B":
        if p[1] == 1:
            rect((x - 8, y - 16, x + 7, y + 6), "#42263d")
            for v in (y - 14, y - 5):
                for j in range(6):
                    u = x - 6 + j * 2
                    line(
                        (u, v + j % 3, u, v + 6),
                        ("#bb4852", "#7f9b69", "#cb7043", "#469385", "#ebaa5a")[
                            (j + p[0] + v) % 5
                        ],
                        2,
                    )
                    d.point((u, v + 5), "#efbe88")
                line((x - 7, v + 7, x + 7, v + 7), "#e18a50", 2)
        else:
            rect((x - 7, y - 6, x + 6, y + 6), "#8d4839")
            rect((x - 7, y - 6, x + 6, y + 4), "#e39151", outline="#783b3d")
            rect((x - 4, y - 4, x + 1, y + 1), "#fff0ad")
            line((x - 3, y - 2, x, y - 2), "#b27045")
            rect((x + 3, y - 5, x + 5, y - 2), "#582d44")
            line((x + 3, y - 5, x + 5, y - 5), "#f6c88a")
        return True
    if c.mode == "city" and key == "#":
        u = x - c.tw // 2
        v = y - c.th // 2
        if p[1] == 0 or p[1] == 9:
            for j in range(5):
                a = v - 8 + j * 4
                rect((u, a, u + c.tw - 1, a + 3), "#403958")
                for i in range(0, c.tw, 4):
                    line((u + i, a, u + i + 2, a), "#8a79a2")
                    line((u + i, a + 1, u + i + 2, a + 1), "#645684")
            line((u, v + 12, u + c.tw - 1, v + 12), "#251f3a", 2)
            if p[0] % 4 == 1:
                rect((x - 4, v - 12, x + 2, v + 2), "#402944")
                rect((x - 3, v - 11, x, v + 1), "#a95048")
                line((x - 5, v - 11, x + 3, v - 11), "#e49359", 2)
            if p[0] % 4 == 2:
                rect((x - 5, v - 4, x + 4, v + 5), "#332744")
                rect((x - 3, v - 2, x + 2, v + 3), "#ed9a57")
                line((x, v - 2, x, v + 3), "#845064")
                d.polygon([(x - 7, v - 3), (x, v - 10), (x + 6, v - 3)], "#aa5253")
                line((x - 7, v - 3, x, v - 10), "#ff9d65")
        else:
            rect((x - 6, y - 5, x + 5, y + 5), "#462644")
            rect((x - 4, y - 4, x + 3, y + 3), "#ffb25c")
            line((x, y - 4, x, y + 4), "#954854")
            line((x - 5, y, x + 5, y), "#954854")
            for i in range(4):
                rect(
                    (x - 6 + 3 * i, y - 8, x - 4 + 3 * i, y - 5),
                    "#f07252" if i % 2 else "#ffe1a2",
                )
            line((x - 6, y + 5, x + 5, y + 5), "#e1955d")
        return True
    return False


def light(scene, c, t):
    d = ImageDraw.Draw(scene, "RGBA")
    r = Random(764)
    for p in c.cells:
        key = c.token(p)
        x, y = c.point(p)
        if key == "." and c.mode == "interior" and r.random() < 0.28:
            d.line((x - 5, y + 2, x + 6, y + 2), (245, 181, 91, 85))
            d.line((x - 1, y + 3, x + 3, y + 3), (95, 43, 43, 110))
        if key == "." and c.mode == "dungeon" and (p[0] * 7 + 5 * p[1]) % 16 == 2:
            d.ellipse((x - 4, y - 3, x + 3, y + 3), "#c6afa0")
            d.rectangle((x - 3, y, x - 2, y + 1), "#473247")
            d.rectangle((x + 1, y, x + 2, y + 1), "#473247")
            d.line((x - 2, y + 4, x + 1, y + 4), "#dfc9a5")
        if key in ".=" and r.random() < 0.26:
            if c.mode == "dungeon":
                d.line(
                    [(x - 4, y - 8), (x - 2, y - 4), (x - 3, y - 2), (x + 1, y + 1)],
                    "#30273e",
                )
                for i in range(4):
                    u = x + r.randint(-5, 5)
                    v = y + r.randint(0, 5)
                    d.line((u, v, u + 2, v), "#827189")
                    d.line((u, v + 1, u + 2, v + 1), "#342940")
            elif c.mode == "city":
                d.line((x - 4, y + 3, x + 2, y + 3), (255, 201, 144, 60))
                d.line((x - 1, y + 1, x + 4, y + 1), (255, 213, 164, 40))
    if c.mode not in ("city", "dungeon", "interior"):
        return
    shade = Image.new(
        "L", scene.size, {"dungeon": 170, "city": 87, "interior": 85}[c.mode]
    )
    pen = ImageDraw.Draw(shade)
    dark = shade.getpixel((0, 0))
    for j in range(8, 0, -1):
        for p in c.cells:
            if c.token(p) != "*":
                continue
            x, y = c.point(p)
            y -= 13
            a = j * c.n // 2 + (0, 1, 2, 1)[t % 4]
            pen.ellipse((x - a, y - a, x + a, y + a), int(dark * ((j - 1) / 8) ** 2))
    scene.paste("#171636", (0, 0, *scene.size), shade)
