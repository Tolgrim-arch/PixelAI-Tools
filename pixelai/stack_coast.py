"""Native pixel scenery and arc-length paths for the coastal test circuit."""

import math
import random
from PIL import Image, ImageDraw

SIZE = (384, 232)
CX, CY = 192, 124
PITCH = 0.61
LANES = {"circuit": (65, 80), "park": (54, 20)}


def position(route, phase):
    """Screen point and heading (degrees counterclockwise from right)."""
    if route == "stand":
        return CX, CY, 360 * phase
    half, r = LANES[route]
    arc = math.pi * r
    d = (phase % 1) * (4 * half + 2 * arc)
    sign = 1
    if d >= 2 * half + arc:
        d -= 2 * half + arc
        sign = -1
    if d < 2 * half:
        x, y, a = d - half, r, 0
    else:
        a = (d - 2 * half) / r
        x, y = half + r * math.sin(a), r * math.cos(a)
    return (
        round(CX + sign * x),
        round(CY + sign * y * PITCH),
        math.degrees(a) + (180 if sign < 0 else 0),
    )


def distance(x, y, half):
    dx = max(0, abs(x - CX) - half)
    return math.hypot(dx, (y - CY) / PITCH)


def terrain():
    image = Image.new("RGB", SIZE)
    rng = random.Random(71)
    draw = ImageDraw.Draw(image)
    rect = draw.rectangle
    line = draw.line
    for y in range(SIZE[1]):
        for x in range(SIZE[0]):
            if y < 39:
                color = ("#328eaf", "#41afbf", "#58c9ca", "#82dcca")[min(3, y // 11)]
            else:
                d = distance(x, y, 65)
                p = distance(x, y, 54)
                stripe = (x + y // 2) // 22 % 2
                color = ("#75bb68", "#7ec46c")[stripe]
                if d < 43:
                    if p < 9:
                        color = "#65ae60"
                    elif p < 32:
                        color = (
                            "#ecd59c"
                            if (x + (y // 6 % 2) * 8) % 16 and y % 6
                            else "#dbc38e"
                        )
                    elif p < 34:
                        color = "#fff0bc"
                elif d < 50 or 110 < d <= 117:
                    a = math.atan2((y - CY) / PITCH, max(0, abs(x - CX) - 65))
                    step = (
                        int((abs(x - CX) - 65) // 10)
                        if abs(x - CX) < 65
                        else int((math.pi / 2 - abs(a)) * 8)
                    )
                    color = ("#f1624e", "#fff1d5")[step % 2]
                    if d < 44 or d > 116:
                        color = "#995051" if step % 2 == 0 else "#c2aea1"
                elif d <= 110:
                    color = "#50596d"
                    if abs(d - 80) > 26:
                        color = "#41495e"
                    if 25 < abs(d - 80) <= 27:
                        color = "#e1dfcd"
                    if 14 < abs(d - 80) < 15:
                        color = "#4d5669"
                elif d < 121:
                    color = "#529563"
                if y > 39 and rng.random() < 0.025:
                    if color == "#50596d":
                        color = rng.choice(("#5a6375", "#475266"))
                    if color in ("#75bb68", "#7ec46c"):
                        color = rng.choice(("#a3d76f", "#63a45b"))
            draw.point((x, y), color)
    for i in range(36):
        line(
            [position("circuit", (i + j / 10) / 36)[:2] for j in range(5)], "#89919a", 1
        )
    # Start line and starting grid.
    for j in range(8):
        for i in range(3):
            x, y = CX - 6 + i * 4, 157 + j * 4
            rect((x, y, x + 3, y + 3), ("#30384d", "#f4ebcf")[(i + j) % 2])
    for i in range(3):
        x = CX - 22 - i * 18
        y = 163 + 14 * (i % 2)
        line([(x - 9, y), (x, y), (x, y + 6), (x - 9, y + 6)], "#a0a6aa")

    # Sheltered harbor, sun glints and a stone breakwater.
    for _ in range(165):
        x, y = rng.randrange(384), rng.randrange(37)
        line(
            (x, y, x + rng.randrange(2, 12), y),
            rng.choice(("#9ce6da", "#67caca", "#399fae")),
        )
    for x, y in [(73, 23), (306, 16)]:
        line((x - 15, y + 4, x + 14, y + 4), "#e0fff1")
        draw.polygon(
            [(x - 11, y), (x + 11, y), (x + 6, y + 4), (x - 7, y + 4)], "#30526c"
        )
        line((x - 10, y, x + 10, y), "#fc9860", 2)
        line((x, y - 15, x, y), "#34465c")
        draw.polygon([(x - 1, y - 15), (x - 1, y - 2), (x - 9, y - 2)], "#fff6d7")
        draw.polygon([(x + 1, y - 11), (x + 1, y - 2), (x + 8, y - 2)], "#ff7856")
    rect((0, 37, 383, 44), "#746e78")
    rect((0, 37, 383, 41), "#e6cfa4")
    line((0, 37, 383, 37), "#fff3d6")
    for x in range(0, 384, 16):
        line((x, 38, x, 44), "#948b88")
        if x % 48 == 0:
            rect((x - 2, 33, x + 2, 40), "#474358")
            rect((x - 2, 33, x + 2, 34), "#a0a2a1")

    def palm(x, y, h):
        draw.ellipse((x - 8, y - 3, x + 20, y + 3), "#488761")
        for k in range(h):
            u = x - round(4 * math.sin(k / h * 2))
            line((u - 2, y - k, u + 2, y - k), "#554454")
            line((u - 1, y - k, u + 1, y - k), "#b06c49" if k % 4 else "#804947")
            draw.point((u - 1, y - k), "#e09c5c")
        x, y = u, y - h
        for dx, dy in [
            (3, -13),
            (17, -7),
            (-16, -6),
            (19, 6),
            (-19, 7),
            (9, 14),
            (-10, 15),
        ]:
            for i in range(19):
                t = i / 18
                xx = x + round(dx * t)
                yy = y + round(dy * t - 7 * math.sin(t * math.pi))
                w = 1 + round(3 * math.sin(t * math.pi))
                if i in (10, 14, 16):
                    w -= 1
                line((xx, yy - w, xx, yy + w), "#215957", 2)
                line((xx, yy - w, xx, yy), "#39a45f", 2)
                draw.point((xx, yy - w), "#9bdd66")
        draw.ellipse((x - 2, y - 2, x + 2, y + 1), "#b4d753")

    for x, y, h in [
        (23, 58, 30),
        (49, 50, 19),
        (351, 55, 29),
        (370, 65, 21),
        (18, 223, 23),
        (361, 227, 28),
        (330, 227, 17),
    ]:
        palm(x, y, h)
    for x, y in [
        (72, 60),
        (315, 59),
        (67, 199),
        (317, 198),
        (101, 207),
        (277, 207),
        (105, 99),
        (281, 99),
    ]:
        rect((x - 4, y, x + 4, y + 1), "#343a50")
        draw.polygon([(x - 3, y), (x, y - 8), (x + 3, y)], "#fb653e")
        line((x - 1, y - 4, x + 1, y - 4), "#fff5d7", 2)
    for x in (149, 199):
        for i in range(13):
            xx = x + i * 3
            yy = CY + rng.randint(-2, 2)
            draw.ellipse((xx - 2, yy - 2, xx + 2, yy + 2), "#397c55")
            draw.point((xx, yy - 2), rng.choice(("#fff1a9", "#ff9461")))
    for x in range(0, 384, 20):
        rect((x, 223, x + 19, 231), "#414b62")
        rect((x, 223, x + 18, 227), "#91a5a5")
        line((x, 223, x + 18, 223), "#d8ddd0")
    return image
