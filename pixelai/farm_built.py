"""The two buildings that a farm is known by from far away: the barn and the windmill.

A cottage hides its gable behind the door. A barn shows it: a roof that breaks twice over a front of painted
boards, with white edges that draw its outline before anybody sees a single board.
"""

from __future__ import annotations

import math

from pixelai.color import RGBA, parse_color
from pixelai.scenery_brush import FIRE, WOOD, Brush, Lamp, cloth, gold, stones, woods
from pixelai.scenery_built import SNOW, _course, roof_tones

TRIM = tuple(map(parse_color, ("#fbf4e2", "#d9cbb8", "#9c8a90")))  # white paint: in the sun, in the shade, under an edge
DEEP = parse_color("#2b2033")
EAVE = 3  # how far the roof goes over the wall


def _gambrel(half: float, ridge: int, eave: int):
    """The line of a barn roof at each distance from its middle: flat on top, steep from the break to the eave."""
    knee, fall = 0.60 * half, ridge + 0.42 * (eave - ridge)

    def line(away: float) -> float:
        if away <= knee:
            return ridge + (fall - ridge) * away / knee
        return fall + (eave - fall) * (away - knee) / (half + EAVE - knee)
    return line, knee


def barn(b: Brush, colors: tuple[RGBA, RGBA], light: str, dark: bool, snow: bool) -> list[Lamp]:
    paint, roof = cloth(colors[0], light), roof_tones(colors[1], light)
    wood, stone = woods(parse_color(WOOD[2])), stones(parse_color("#c9c3b4"))
    cx, half, foot = b.w / 2, b.w / 2 - 5, b.h - 4
    eave = foot - round(0.30 * b.h)
    ridge = eave - round(0.30 * b.h)
    back = ridge - 2
    line, knee = _gambrel(half, ridge, eave)
    for x in range(math.floor(cx - half - EAVE), math.ceil(cx + half + EAVE)):
        away, left = abs(x + 0.5 - cx), x + 0.5 < cx
        if away > half + EAVE:
            continue
        top = round(line(away))
        _roof_column(b, x, top, back, away, knee, left, SNOW if snow else roof)
        if away < half:
            _boards(b, x, top, foot, away, paint)
    _edges(b, cx, half, line, foot)
    b.rect(cx - half, foot - 2, 2 * half, 3, stone["2"])
    _course(b, math.floor(cx - half), math.ceil(cx + half), foot - 2, 2, stone, 431)
    b.span(cx - half, cx + half, foot, stone["1"])
    _loft(b, round(cx), eave - round(0.05 * b.h), wood)
    _doors(b, round(cx), foot, paint, wood)
    lamps = [Lamp(round(cx), foot + 4, 26)]
    for x in (round(cx - half) + 6, round(cx + half) - 13):
        _pane(b, x, foot - 15, dark)
        lamps.append(Lamp(x + 3, foot + 3, 20))
    return lamps if dark else []


def _roof_column(b: Brush, x: int, top: int, back: int, away: float, knee: float, left: bool, tones: list[RGBA]) -> None:
    """One column of the roof, which goes back from the front. Its sheets lie side by side, so their joints run away from us."""
    deep, shade, base, lit, sun = tones
    upper = away <= knee
    plain, joint = ((lit if upper else base), (base if upper else shade)) if left else ((base if upper else shade), (shade if upper else deep))
    sheet = int((away if upper else away - knee) // 5)
    for step in range(back):
        y = top - 1 - step
        seam = (away if upper else away - knee) % 5 < 1 and sheet > 0
        patch = b.luck(sheet * (1 if left else -1) + (9 if upper else 30), 433 + step // 7)
        tone = joint if seam or step % 7 == 6 and b.luck(sheet, 434 + step // 7 + 40 * left) < 0.45 else plain
        if not seam and patch > 0.86:
            tone = joint
        b.put(x, y, sun if away < 1 and left else tone)
    if abs(away - knee) < 1:  # the break of the slope catches the light
        for step in range(back):
            b.put(x, top - 1 - step, sun if left else lit)


def _boards(b: Brush, x: int, top: int, foot: int, away: float, paint: dict[str, RGBA]) -> None:
    board = x // 5
    for y in range(top, foot + 1):
        tone = "t" if x % 5 == 0 or y < top + 5 else "u"
        if tone == "u" and x % 5 == 1 and b.luck(board, 441) < 0.5:
            tone = "n"
        if tone == "u" and b.luck(board, 442 + y // 6) < 0.10:
            tone = "t"  # paint that the weather took away
        b.put(x, y, paint[tone])


def _edges(b: Brush, cx: float, half: float, line, foot: int) -> None:
    """White boards along the roof and at both corners."""
    for x in range(math.floor(cx - half - EAVE), math.ceil(cx + half + EAVE)):
        away = abs(x + 0.5 - cx)
        if away <= half + EAVE:
            top = round(line(away))
            for step, tone in enumerate((TRIM[0], TRIM[0] if x < cx else TRIM[1], TRIM[2])):
                b.put(x, top + step - 1, tone)
    for x, tone in ((cx - half, TRIM[0]), (cx - half + 1, TRIM[1]), (cx + half - 2, TRIM[0]), (cx + half - 1, TRIM[1])):
        b.rect(x, line(half) + 3, 1, foot - line(half) - 5, tone)


def _frame(b: Brush, x: int, y: int, w: int, h: int) -> None:
    b.rect(x, y, w, h, TRIM[0])
    b.rect(x + w - 1, y + 1, 1, h - 1, TRIM[1])
    b.rect(x, y + h - 1, w, 1, TRIM[1])


def _loft(b: Brush, cx: int, foot: int, wood) -> None:
    """The door of the hay: dark inside, with straw that comes out, under the beam that lifts the bales."""
    straw = gold()
    _frame(b, cx - 7, foot - 11, 14, 13)
    b.rect(cx - 6, foot - 10, 12, 11, DEEP)
    for x in range(cx - 6, cx + 6):
        tall = 3 + int(3.5 * b.luck(x, 451)) - abs(x - cx) // 3
        for step in range(max(1, tall)):
            b.put(x, foot - step, straw["e" if step == tall - 1 else "O" if b.luck(x, 452 + step) < 0.6 else "o"])
    b.rect(cx - 1, foot - 15, 2, 3, wood["B"])
    b.rect(cx - 1, foot - 15, 1, 3, wood["L"])


def _doors(b: Brush, cx: int, foot: int, paint, wood) -> None:
    """Two leaves with a white cross on each, wide enough for a cart."""
    wide, tall = 11, 19
    _frame(b, cx - wide - 1, foot - tall - 1, 2 * wide + 2, tall + 2)
    for side in (0, 1):
        left = cx - wide + side * wide
        b.rect(left, foot - tall, wide, tall + 1, paint["t"])
        for step in range(tall):
            across = step * (wide - 3) / (tall - 1)
            for x in (left + 1 + across, left + wide - 2 - across):
                b.put(x, foot - tall + 1 + step, TRIM[1])
                b.put(x + 1 if x < left + wide - 2 else x - 1, foot - tall + 1 + step, TRIM[1])
        for x, y, w, h in ((left, foot - tall, wide, 1), (left, foot - 1, wide, 1), (left, foot - tall, 1, tall), (left + wide - 1, foot - tall, 1, tall)):
            b.rect(x, y, w, h, TRIM[0])
    b.rect(cx - 1, foot - tall, 1, tall, TRIM[2])
    b.span(cx - wide - 1, cx + wide + 1, foot, wood["K"])


def _pane(b: Brush, x: int, y: int, dark: bool) -> None:
    _frame(b, x, y, 7, 8)
    b.rect(x + 1, y + 1, 5, 6, FIRE["Y"] if dark else parse_color("#5f9fbe"))
    b.rect(x + 1, y + 1, 5, 2, FIRE["Z"] if dark else parse_color("#3c6f98"))
    b.rect(x + 3, y + 1, 1, 6, TRIM[0])
    b.rect(x + 1, y + 4, 5, 1, TRIM[0])


def windmill(b: Brush, colors: tuple[RGBA, RGBA], light: str, dark: bool, snow: bool, phase: float) -> list[Lamp]:
    """A round tower that gets thinner upward, a cap, and four sails that turn a quarter in each loop, so the last frame meets the first."""
    roof, plaster = roof_tones(colors[0], light), cloth(colors[1], light)
    wood, stone = woods(parse_color(WOOD[2])), stones(parse_color("#c9c3b4"))
    cx, foot, top = b.w // 2, b.h - 4, b.h - 50
    edge = roof_tones(colors[1], light)
    for y in range(top, foot + 1):
        t = (y - top) / (foot - top)
        half = 9 + 5.5 * t
        for x in range(math.floor(cx - half), math.ceil(cx + half)):
            side = (x + 0.5 - cx) / half
            if abs(side) > 1:
                continue
            bend = y - 2.4 * math.sqrt(1 - side * side) + 2.4
            if t > 0.80:  # a foot of stones that goes around the tower
                course, step = divmod(round(bend - top), 4)
                joint = step == 3 or (x + 3 * (course % 2)) % 6 == 0
                b.put(x, y, stone["2" if joint and side < 0.4 else "1" if joint else "5" if side < -0.5 and step == 0 else "4" if side < 0.35 else "3" if side < 0.7 else "2"])
                continue
            worn = b.luck((x + 40) // 5, 461 + round(bend) // 4) > 0.90 and abs(side) < 0.8
            tone = edge[4] if side < -0.62 else plaster["n"] if side < -0.1 else plaster["u"] if side < 0.5 else plaster["t"] if side < 0.84 else edge[0]
            b.put(x, y, stone["3" if side < 0.3 else "2"] if worn else tone)
    for y in range(top, top + 3):  # the shade of the cap
        for x in range(cx - 9, cx + 9):
            b.put(x, y, plaster["t"], {plaster["n"], plaster["u"], edge[4]})
    _arch(b, cx - 4, foot, wood, stone)
    for x, y in ((cx - 2, foot - 24), (cx + 3, top + 12)):
        b.rect(x - 1, y - 1, 5, 7, wood["B"])
        b.rect(x, y, 3, 5, FIRE["Y"] if dark else parse_color("#3c6f98"))
    cap = SNOW if snow else roof
    for y in range(top - 12, top + 1):  # the cap: a round roof with its light on the left
        half = 11.5 * math.sqrt(max(0.0, 1 - ((top + 1 - y) / 14) ** 2)) + 0.8
        for x in range(math.floor(cx - half), math.ceil(cx + half)):
            side = (x + 0.5 - cx) / half
            if abs(side) <= 1:
                row = (top - y) % 4 == 0
                k = 4 if side < -0.55 and not row else 3 if side < 0.0 else 2 if side < 0.55 else 1
                b.put(x, y, cap[max(0, k - row)])
    b.span(cx - 12, cx + 12, top + 1, roof[0])
    _sails(b, cx, top - 3, wood, 0.42 + phase * math.pi / 2)
    return [Lamp(cx, foot + 5, 22)] if dark else []


def _arch(b: Brush, x: int, foot: int, wood, stone) -> None:
    b.rect(x - 1, foot - 12, 10, 13, stone["2"])
    b.span(x, x + 8, foot - 13, stone["4"])
    b.rect(x - 1, foot - 12, 1, 13, stone["4"])
    b.rect(x, foot - 12, 8, 13, wood["D"])
    for board in (0, 3, 5):
        b.rect(x + board, foot - 11, 2, 12, wood["B"])
        b.rect(x + board, foot - 11, 1, 12, wood["L"])
    b.put(x + 6, foot - 5, wood["C"])
    b.span(x - 2, x + 10, foot + 1, stone["3"])


def _sails(b: Brush, cx: int, cy: int, wood, turn: float) -> None:
    """Four arms with cloth on one side of each. The cloth is a lattice: a white slab would hide the tower."""
    for k in range(4):
        angle = turn + k * math.pi / 2
        ax, ay = math.cos(angle), math.sin(angle)
        for y in range(b.h):
            for x in range(b.w):
                along, over = (x + 0.5 - cx) * ax + (y + 0.5 - cy) * ay, -(x + 0.5 - cx) * ay + (y + 0.5 - cy) * ax
                if 0 <= along <= 28 and -1.0 <= over <= 1.0:
                    b.put(x, y, wood["L" if over < 0 else "D"])
                elif 7 <= along <= 27 and 1.0 < over <= 7.4:
                    rib, rail = (along - 7) % 5 < 1.05, over > 6.4
                    b.put(x, y, wood["B"] if rib or rail else TRIM[0] if (along - 7) % 5 < 3.4 else TRIM[1])
    b.disc(cx, cy, 2.6, 2.6, wood["K"])
    b.disc(cx - 0.4, cy - 0.4, 1.6, 1.6, wood["C"])
