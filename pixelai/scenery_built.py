"""What people build on a map: fences, bridges, wells, tents and houses, all from the same planks and stones."""

from __future__ import annotations

import math

from pixelai import scenery_art as art
from pixelai.color import RGBA, parse_color
from pixelai.scenery_brush import FIRE, WOOD, Brush, Lamp, greens, stones, woods
from pixelai.tone_ramp import material_ramp


def fence(b: Brush, colors, links: int) -> None:
    """One cell of a fence. Bits 1, 2, 4 and 8 of ``links`` join it to the north, east, south and west."""
    wood = woods(*colors)
    if links & 1:  # seen from above, a rail that goes away is a narrow plank
        b.stamp(("LD",) * 5, 7, 0, wood)
    for bit, start, stop in ((8, 0, 6), (2, 9, 16)):
        if links & bit:
            for y in (5, 10):
                b.stamp(("L" * (stop - start), "D" * (stop - start)), start, y, wood)
    if links & 4:
        b.stamp(("LD",) * 4, 7, 12, wood)
    b.stamp(art.POST, 6, 2, wood)


def bridge(b: Brush, colors, along: str, snow: bool = False) -> None:
    """Boards laid across the way you walk, each cut a little differently, over two beams with posts in the water.

    Snow stays on the posts: people walk on the boards.
    """
    boards, posts = woods(colors[0]), woods(colors[1])
    w, h = (b.w, b.h) if along == "south" else (b.h, b.w)

    def put(x, y, color):
        b.put(*((x, y) if along == "south" else (y, x)), color)
    for row in range(math.ceil((h - 3) / 4)):
        top, luck = row * 4, [b.luck(row, k) for k in range(6)]
        left, right = 2 - (luck[0] < 0.3), w - 2 + (luck[1] < 0.3)
        face, edge = (("B", "L") if luck[2] < 0.70 else ("D", "B"))
        for x in range(left, right):
            for y in range(4):
                if top + y >= h - 3:
                    continue
                tone = boards["K"] if y == 3 else boards[edge if y == 0 else face]
                put(x, top + y, tone)
        grain = left + 4 + int(luck[3] * (right - left - 12))
        if top + 2 < h - 3:
            for x in range(grain, grain + 4):  # one mark of grain on each board, nails at both ends
                put(x, top + 2, boards["D" if face == "B" else "K"])
            for x in (left + 2, right - 3):
                put(x, top + 1, boards["K"])
    for x in range(2, w - 2):  # the far end shows the thickness of the deck
        put(x, h - 3, boards["D"])
        put(x, h - 2, boards["K"])
    for y in range(1, h - 4, 14):
        for x in (0, w - 3):
            for dy, row in enumerate(("LCL", "LBD", "BDK", "BDK", "DKK")):
                for dx, mark in enumerate(row):
                    put(x + dx, y + dy, posts[mark])
            if snow:  # always on the side of the sky, whichever way the bridge goes
                top, left = (y, x) if along == "south" else (x, y)
                wide = 3 if along == "south" else 5
                b.rect(left, top, wide, 1, SNOW[4])
                b.rect(left, top + 1, wide, 1, SNOW[2])


def roof_tones(color: RGBA, light: str) -> list[RGBA]:
    """Deep, shade, base, lit and sun of a roof."""
    return list(material_ramp(color, light)[:5])


def shingles(b: Brush, corners, tones: list[RGBA], code: int, row: int = 4, wide: int = 6) -> None:
    """A roof slope in rows of tiles. Each row drops a line of shade on the next, and only a few tiles say what they are.

    ``corners`` are the ends of the ridge and of the eave, from left to right: (ridge, ridge, eave, eave).
    """
    deep, shade, base, lit, sun = tones
    (x0, top), (x1, _), (x3, foot), (x2, _) = corners[0], corners[1], corners[3], corners[2]
    b.polygon([corners[0], corners[1], corners[2], corners[3]], base)
    count = max(1, round((foot - top) / row))
    for k in range(count):
        y0, y1 = round(top + k * (foot - top) / count), round(top + (k + 1) * (foot - top) / count)
        t = (y1 - 1 - top) / max(1, foot - top)
        left, right = x0 + (x3 - x0) * t, x1 + (x2 - x1) * t
        shift = wide / 2 * (k % 2) + 1.4 * b.luck(code + k, 1)
        n = math.floor((left - shift) / wide)
        while n * wide + shift < right:
            a, z = n * wide + shift, (n + 1) * wide + shift
            chance = b.luck(code + 31 * k + n, 2)
            tone = lit if chance < 0.20 else shade if chance > 0.88 else None
            for y in range(y0, y1):
                if tone:
                    b.span(a, z - 1, y, tone, {base})
            b.span(a, z, y1 - 1, shade, {base, lit})
            b.put(z - 0.5, y1 - 1, deep, {base, shade, lit})  # the corner between two tiles
            if chance < 0.62:
                b.put(z - 0.5, y1 - 2, shade, {base, lit})
            n += 1


def _window(b: Brush, x: int, y: int, wood, glass, shutter, petals, green, dark: bool) -> None:
    """Nine by nine, with a cross, shutters and a box of flowers. ``dark``: there is somebody at home."""
    b.rect(x, y, 9, 9, wood["C"])
    pane = [FIRE["Y"], FIRE["X"], FIRE["Z"]] if dark else glass
    b.rect(x + 1, y + 1, 7, 7, pane[0])
    if dark:
        b.rect(x + 2, y + 5, 5, 3, pane[2])
        b.rect(x + 3, y + 2, 3, 2, pane[1])
    else:
        b.rect(x + 1, y + 1, 7, 2, pane[2])  # the frame shades the top of the glass
        for step in range(3):
            b.put(x + 2 + step, y + 6 - step, pane[1])
        b.put(x + 6, y + 6, pane[1])
    b.rect(x + 4, y + 1, 1, 7, wood["L"])
    b.rect(x + 1, y + 4, 7, 1, wood["L"])
    b.span(x, x + 9, y + 9, wood["D"])
    for side in (x - 3, x + 9):
        b.rect(side, y, 3, 9, shutter[1])
        b.rect(side, y, 1, 9, shutter[2])
        b.rect(side + 2, y, 1, 9, shutter[0])
        for row in (2, 4, 6):
            b.span(side + 1, side + 3, y + row, shutter[0])
    for step in range(11):  # flowers hang over the box
        px = x - 1 + step
        tall = 1 + (b.luck(px, 61) > 0.45)
        for row in range(tall):
            b.put(px, y + 9 - row, green["g" if b.luck(px, 62 + row) < 0.6 else "m"])
        if step % 3 == 1:
            b.put(px, y + 8 - (tall > 1), petals[1])
            b.put(px + 1, y + 8 - (tall > 1), petals[0])
    b.span(x - 1, x + 10, y + 10, wood["B"])
    b.span(x, x + 10, y + 11, wood["K"])


def _door(b: Brush, x: int, foot: int, wood, stone, dark: bool) -> None:
    """Ten by sixteen, with a round top, a stone frame and a step."""
    b.rect(x - 1, foot - 15, 12, 16, stone["2"])
    b.rect(x - 1, foot - 15, 1, 16, stone["4"])
    b.span(x, x + 10, foot - 16, stone["4"])
    b.rect(x, foot - 15, 10, 16, wood["D"])
    for board in (0, 3, 6):
        b.rect(x + 1 + board, foot - 14, 2, 14, wood["B"])
        b.rect(x + 1 + board, foot - 14, 1, 14, wood["L"])
    for corner in (x, x + 9):
        b.put(corner, foot - 15, stone["2"])
    b.span(x + 1, x + 9, foot - 11, wood["K"])
    b.span(x + 1, x + 9, foot - 4, wood["K"])
    b.put(x + 7, foot - 7, wood["C"])
    b.put(x + 7, foot - 6, wood["K"])
    b.span(x - 2, x + 12, foot + 1, stone["5"])
    b.span(x - 2, x + 12, foot + 2, stone["3"])
    b.span(x - 1, x + 12, foot + 3, stone["1"])


WALLS = ("plaster", "logs", "stone")
SNOW = tuple(map(parse_color, ("#8ea9cc", "#a9c1de", "#c4d6ea", "#dbe7f2", "#fbfdfe")))  # deep, shade, base, lit, sun


def _wall(b: Brush, kind: str, left: int, right: int, top: int, foot: int, plaster, wood, stone) -> None:
    """The front of a house between its corners, over a foot of whole stones."""
    if kind == "logs":
        for k, y in enumerate(range(top, foot - 2, 4)):
            b.rect(left, y, right - left, 4, wood["B"])
            b.span(left, right, y, wood["L"])
            b.span(left, right, y + 3, wood["K"])
            b.span(left, right, y + 2, wood["D"])
            mark = left + 4 + int(b.luck(k, 74) * (right - left - 14))
            b.span(mark, mark + 5, y + 1, wood["D"])
        for x in (left - 1, right - 3):  # the round ends of the logs, at both corners
            for y in range(top, foot - 2, 4):
                b.rect(x, y, 4, 4, wood["C"])
                b.rect(x + 1, y + 1, 2, 2, wood["R"])
                b.span(x, x + 4, y + 3, wood["D"])
    elif kind == "stone":
        b.rect(left, top, right - left, foot - top, stone["2"])
        for row, y in enumerate(range(top, foot - 2, 4)):
            _course(b, left, right, y, 3, stone, 80 + row)
    else:
        b.rect(left, top, right - left, foot - top, plaster[2])
        for x in range(left, right):
            if b.luck(x // 3, 71) < 0.55:
                b.put(x, foot - 4, plaster[1])
        for x in (left, right - 3):
            b.rect(x, top, 3, foot - top - 3, wood["B"])
            b.rect(x, top, 1, foot - top - 3, wood["L"])
            b.rect(x + 2, top, 1, foot - top - 3, wood["D"])
        b.rect(left + 3, foot - 6, right - left - 6, 2, wood["B"])
        b.span(left + 3, right - 3, foot - 5, wood["D"])
    b.rect(left, foot - 3, right - left, 4, stone["2"])
    _course(b, left, right, foot - 3, 3, stone, 72)
    b.span(left, right, foot, stone["1"])


def _course(b: Brush, left: int, right: int, y: int, tall: int, stone, code: int) -> None:
    """One row of stones of uneven length, each lit along its top."""
    x, n = left - int(4 * b.luck(code, 70)), 0
    while x < right:
        long, tone = 4 + int(4 * b.luck(n, code)), "34"[b.luck(n, code + 1) < 0.6]
        for row in range(tall):
            b.span(max(left, x), min(x + long, right), y + row, stone[("5" if tone == "4" else "4") if row == 0 else tone])
        x, n = x + long + 1, n + 1


def _snowy(b: Brush, slope: set, top: int, foot: int) -> None:
    """Snow over a roof: whole near the ridge, melting in lobes above the eave, with a blue edge where it ends."""
    deep, shade, base, lit, sun = SNOW

    def edge(x):
        return foot - (foot - top) * (0.10 + 0.26 * b.luck(x // 5, 91)) + 1.2 * math.sin(1.3 * x)
    for x, y in slope:
        rest = edge(x) - y
        if rest < 0:
            continue
        soft = b.luck(x // 7, 92 + y // 4)
        b.put(x, y, deep if rest < 1 else shade if rest < 2 else lit if y - top < 5 + 4 * b.luck(x // 6, 93) or soft < 0.16 else base)


def house(b: Brush, colors, light: str, wall_kind: str, dark: bool, snow: bool) -> list[tuple[int, int, int]]:
    """A cottage: a roof with a gable over the door, a wall on a stone foot, flowers and ivy. Returns its lights."""
    roof, plaster = roof_tones(colors[0], light), material_ramp(colors[1], light)
    wood, stone = woods(parse_color("#7c4c48")), stones(parse_color("#c9c3b4"))
    green = dict(zip("ygmsv", greens(parse_color("#5a9a48"), light)))
    petals = material_ramp(parse_color(("#ea8fa8", "#f0d24f", "#e8683f")[b.seed % 3]), light)[1:4]
    glass = [parse_color(tone) for tone in ("#5f9fbe", "#c9ecef", "#3c6f98")]
    shutter = material_ramp(parse_color(("#4d7f8a", "#6a8a4a", "#a8503f")[b.seed % 3]), light)[1:4]
    w, foot = b.w, b.h - 4
    left, right, wall = 4, w - 4, foot - 21
    eave, ridge = wall + 4, 7
    _wall(b, wall_kind, left, right, wall, foot, plaster, wood, stone)
    front = {spot: tone for spot, tone in b.paint.items()}
    spread = max(4, round(0.17 * (eave - ridge)))
    corners = [(1 + spread, ridge), (w - 1 - spread, ridge), (w - 1, eave), (1, eave)]
    shingles(b, corners, roof, 100)
    for y in range(ridge, eave):  # the lit side of the roof and the shaded one
        t = (y - ridge) / (eave - ridge)
        b.put(1 + spread * (1 - t), y, roof[3])
        b.put(w - 2 - spread * (1 - t), y, roof[1])
    if snow:
        _snowy(b, {spot for spot, tone in b.paint.items() if front.get(spot) != tone and spot[1] < eave}, ridge, eave)
    cap = SNOW if snow else roof
    b.span(1 + spread, w - 1 - spread, ridge - 1, cap[3])
    b.span(1 + spread, w - 1 - spread, ridge, cap[4])
    b.span(1, w - 1, eave, roof[1])
    b.span(1, w - 1, eave + 1, roof[0])
    for x in range(left, right):  # its shade on the wall
        for step in range(2, 5):
            tone = b.get(x, eave + step)
            b.put(x, eave + step, {plaster[2]: plaster[1], wood["L"]: wood["B"], wood["B"]: wood["D"], wood["C"]: wood["R"],
                                   stone["5"]: stone["4"], stone["4"]: stone["3"], stone["3"]: stone["2"]}.get(tone, tone))
    door = w // 2 - 5 if w < 64 or b.seed % 3 == 0 else 13 if b.seed % 3 == 1 else w - 23
    if w >= 64:
        _gable(b, door + 5, wall, eave, roof, plaster, wood, glass, dark, snow)
    _door(b, door, foot, wood, stone, dark)
    lights, x = [Lamp(door + 5, foot + 6, 20)], left + 7
    while x + 9 <= right - 6:
        if x + 13 < door - 3 or x - 4 > door + 13:
            _window(b, x, foot - 17, wood, glass, shutter, petals, green, dark)
            lights.append(Lamp(x + 4, foot + 5, 22))
            x += 18
        x += 1
    if not snow:
        _ivy(b, left if door > w // 2 else right, foot, eave, green)
    return lights


def _ivy(b: Brush, side: int, foot: int, eave: int, green) -> None:
    """Leaves that climb a corner of the wall and get over the edge of the roof: a house where somebody lives."""
    way = 1 if side < b.w / 2 else -1
    for y in range(eave - 6, foot + 2):
        low = (y - eave) / (foot - eave)  # 0 at the eave, 1 at the ground
        wide = 2.2 + 2.6 * b.luck(y // 2, 301) + (3.0 * low ** 2 if low > 0 else 5.0 + 1.2 * low * (foot - eave))
        for step in range(-1, round(wide)):
            if b.luck(step, 302 + y) < 0.16 and step > 1:
                continue  # the wall shows between the leaves
            chance = b.luck(step // 2, 303 + y // 2) + 0.10 * step / wide
            b.put(side + way * step - (way < 0), y, green["y" if chance < 0.16 else "g" if chance < 0.52 else "m" if chance < 0.86 else "s"])


def _gable(b: Brush, cx: int, wall: int, eave: int, roof, plaster, wood, glass, dark: bool, snow: bool) -> None:
    """A small roof that comes forward over the door, with its own ridge going back into the main one."""
    half, rise, back = 12, 15, 11
    top, front = eave - rise, plaster[2]
    if snow:
        roof = (SNOW[1], SNOW[1], SNOW[3], SNOW[3], SNOW[4])  # smooth: no tiles show on these two slopes
    b.polygon([(cx, top - back), (cx, top), (cx - half - 2, eave + 2), (cx - half - 2, eave + 2 - back)], roof[3])
    b.polygon([(cx, top - back), (cx, top), (cx + half + 2, eave + 2), (cx + half + 2, eave + 2 - back)], roof[1])
    for k in range(1, 4):  # rows of tiles follow both slopes
        for step in range(half + 2):
            y = top + (eave + 2 - top) * (step + 0.5) / (half + 2) - back * k / 4
            b.put(cx - 1 - step, y, roof[2], {roof[3]})
            b.put(cx + step, y, roof[0], {roof[1]})
    b.polygon([(cx, top + 2), (cx - half, eave + 4), (cx + half, eave + 4)], front)
    b.rect(cx - half, eave + 3, 2 * half, wall + 6 - eave, front)
    for step in range(half + 3):  # boards along the edge, light on the left and dark on the right
        y = top + (eave + 2 - top) * step / (half + 2)
        for thick, (one, two) in enumerate((("C", "B"), ("L", "D"), ("D", "K"))):
            b.put(cx - 1 - step, y + thick, wood[one])
            b.put(cx + step, y + thick, wood[two])
    pane = FIRE["Y"] if dark else glass[0]
    b.disc(cx, top + 9.5, 3, 3, wood["B"])
    b.disc(cx, top + 9.5, 2, 2, pane)


def chimney(b: Brush, x: int, top: int, foot: int, snow: bool = False) -> None:
    stone = stones(parse_color("#c9c3b4"))
    for y in range(top, foot):
        b.span(x, x + 7, y, stone["3"])
        b.put(x, y, stone["4"])
        b.span(x + 5, x + 7, y, stone["2"])
        if (y - top) % 3 == 2:
            b.span(x, x + 7, y, stone["2"])
            b.span(x + 5, x + 7, y, stone["1"])
        else:
            b.put(x + 2 + 2 * ((y - top) // 3 % 2), y, stone["2"])
    b.rect(x - 1, top, 9, 2, stone["4"])
    b.span(x - 1, x + 8, top, stone["5"])
    b.span(x + 1, x + 6, top, stone["1"])
    if snow:
        b.span(x - 1, x + 1, top, SNOW[4])
        b.span(x + 6, x + 8, top, SNOW[4])
        b.span(x - 1, x + 8, top + 1, SNOW[3])


def well(b: Brush, colors, light: str, snow: bool) -> None:
    """A round wall of stones, dark water, two posts and a little roof with a bucket under it."""
    roof, wood, stone = roof_tones(colors[0], light), woods(colors[1]), stones(parse_color("#c9c3b4"))
    cx, rim, tall = 16, 19, 7
    for x in range(cx - 11, cx + 11):  # the wall goes round: its courses bend and its right side is in shade
        side = (x + 0.5 - cx) / 11
        bend = 4.4 * math.sqrt(1 - side * side)
        foot = round(rim + bend + tall)
        for y in range(rim, foot + 1):
            course, step = divmod(round(y - rim - bend + 8), 4)
            joint = step == 3 or (x + 3 * (course % 2)) % 6 == 0
            tone = "543"[min(2, step)] if side < -0.45 else "433"[min(2, step)] if side < 0.35 else "322"[min(2, step)]
            b.put(x, y, stone["1" if y == foot else "2" if joint and side < 0.35 else "1" if joint else tone])
    b.disc(cx, rim, 11, 4.6, stone["4"])
    b.disc(cx + 0.6, rim + 0.6, 9.6, 3.5, stone["2"])
    b.disc(cx, rim - 0.2, 8.4, 3.0, stone["1"])
    b.disc(cx, rim + 0.8, 7.4, 2.0, parse_color("#2d4a78"))
    b.span(cx - 4, cx + 1, rim + 1, parse_color("#5f9fbe"))
    for k in range(7):  # joints of the rim
        turn = math.tau * (k + 0.5) / 7
        b.put(cx + 9.6 * math.cos(turn), rim + 3.9 * math.sin(turn), stone["2"], {stone["4"], stone["2"]})
    for x in (6, 24):
        b.rect(x, 7, 2, rim - 7, wood["B"])
        b.rect(x, 7, 1, rim - 7, wood["L"])
        b.span(x, x + 2, rim, wood["K"])
    b.rect(7, 11, 18, 2, wood["D"])
    b.span(8, 24, 11, wood["L"])
    b.rect(cx, 13, 1, 2, wood["C"])  # rope and bucket
    b.stamp(("CKKC", "LBBD", "LBBD", ".DK."), cx - 2, 15, wood)
    shingles(b, [(6, 1), (26, 1), (30, 10), (2, 10)], SNOW if snow else roof, 40, row=3, wide=5)
    b.span(6, 26, 1, (SNOW if snow else roof)[4])
    b.span(2, 30, 10, roof[0])


def tent(b: Brush, colors, light: str) -> None:
    """Canvas over a ridge pole, seen from its open end: a lit side, a shaded side and a dark way in."""
    deep, shade, base, lit, sun = roof_tones(colors[0], light)
    wood, stripe = woods(parse_color(WOOD[2])), material_ramp(colors[1], light)
    top, foot, cx = 5, 29, 16
    for y in range(top, foot + 1):
        t = (y - top) / (foot - top)
        sag = 1.2 * math.sin(math.pi * t)
        left, right = cx - 13.5 * t + sag, cx + 13.5 * t - sag
        b.span(left, cx + 0.5, y, base)
        b.span(cx + 0.5, right, y, shade)
        if t > 0.30:  # a stripe of the second color down each side
            b.span(cx - 0.76 * (cx - left), cx - 0.76 * (cx - left) + 2, y, stripe[2])
            b.span(cx + 0.66 * (right - cx), cx + 0.66 * (right - cx) + 2, y, stripe[1])
        b.put(left, y, sun if t < 0.8 else lit)
        b.put(left + 1, y, lit)
        b.put(right - 1, y, deep)
        if t > 0.30:  # the way in, with one flap folded back
            half = 6.0 * (t - 0.30) / 0.70
            b.span(cx - half, cx + half + 0.5, y, parse_color("#2f2440"))
            b.span(cx - half - 1.6 * t, cx - half + 0.6, y, sun)
            b.span(cx + half * 0.72, cx + half + 0.8, y, lit)
    b.span(cx - 13, cx - 5, foot, shade)
    b.span(cx + 6, cx + 13, foot, deep)
    b.stamp(("CK", "LK", "BK"), cx - 1, top - 2, wood)
    for x in (1, 30):  # pegs
        b.put(x, foot, wood["L"])
        b.put(x, foot - 1, wood["C"])


def boat(b: Brush, colors, light: str) -> None:
    """A rowing boat from above: the hull is a leaf, the light falls on the far inside wall, and an oar rests across."""
    hull, inner = woods(colors[0]), material_ramp(colors[1], light)
    cy = 17
    def half(x: float) -> float:
        t = (x - 15.5) / 14.5
        return 6.4 * math.sqrt(max(0.0, 1 - abs(t) ** 2.6))
    for x in range(1, 31):
        high = half(x + 0.5)
        if high < 0.8:
            continue
        for y in range(math.floor(cy - high), math.floor(cy + high) + 6):
            b.put(x, y, hull["K"] if y > cy + high + 4 else hull["D"] if y > cy + high + 2 else hull["B"])
        b.put(x, cy + high + 3, hull["K"])
        for y in range(math.floor(cy - high), math.floor(cy + high) + 1):
            b.put(x, y, hull["C"])
        inside = high - 1.6
        if inside > 0.5 and 2 < x < 29:
            for y in range(math.floor(cy - inside), math.floor(cy + inside) + 1):
                b.put(x, y, hull["K"] if y < cy - inside + 2 else hull["D"] if y < cy else hull["B"])
        b.put(x, cy + high + 1, inner[2])  # a painted line under the gunwale
        b.put(x, cy + high + 2, inner[1])
    for x in (8, 15, 22):  # benches
        inside = half(x + 0.5) - 1.6
        for y in range(math.floor(cy - inside), math.floor(cy + inside) + 1):
            b.span(x, x + 3, y, hull["L"])
            b.put(x + 2, y, hull["D"])
    for step in range(17):  # the oar
        x, y = 6 + step, cy + 3 - 0.42 * step
        b.put(x, y, hull["C"])
        b.put(x, y + 1, hull["K"])
    b.span(21, 26, cy - 5, hull["C"])
    b.span(21, 27, cy - 4, hull["L"])
