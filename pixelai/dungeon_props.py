"""Props of dungeons, caves and crypts: what stands on their floor, what lies on it and what hangs on their walls.

The last row of a thing that hangs is the foot of its wall, so a door, a torch and a banner of one wall share the same y.
"""

from __future__ import annotations

import math

from pixelai import dungeon_art as art
from pixelai.color import RGBA, parse_color
from pixelai.scenery_brush import FIRE, IRON, STONE, WOOD, Brush, Lamp, Lamps, Prop, cloth, family, flame, gold, stones, woods
from pixelai.tone_ramp import material_ramp

BONE, WAX, GOLD, CLAY = "#e2d5b5", "#ead9ae", "#e8b04a", "#94504a"
DARK = {"k": parse_color("#241b2c")}  # the same dark as the inside of a wall


def _build(b: Brush, op, versions):
    return versions[op["build"]]


# --- on the floor ------------------------------------------------------------------------------------------------------

def _brazier(b, colors, light, op, now) -> Lamps:
    b.stand(art.BRAZIER, {**IRON, **FIRE})
    flame(b, 4, b.h - len(art.BRAZIER) + 1, 8, 6.5, now.phase)
    return [Lamp(8, b.h - 2, 46)]


def _candles(b, colors, light, op, now) -> Lamps:
    """Three flames of three pixels. Each one ducks or leans in its own time."""
    b.stand(art.CANDLES, stones(colors[0]))
    left, top = (b.w - len(art.CANDLES[0])) // 2, b.h - len(art.CANDLES)
    for k, (x, y) in enumerate(art.WICKS):
        sway = math.sin(math.tau * (now.phase * (1 + k % 2) + 0.37 * k))
        for step, tone in ((1, "X"), (2, "X"), (3, "Y")):
            if step < 3 or sway > -0.6:
                b.put(left + x + (step == 3 and sway > 0.6), top + y - step, FIRE[tone])
    return [Lamp(8, b.h - 3, 26)]


def _chest(b, colors, light, op, now) -> Lamps:
    b.stand(_build(b, op, {"closed": art.CHEST[0], "open": art.CHEST[1]}), {**woods(colors[0]), **IRON, **gold(colors[1])})
    return [Lamp(8, b.h - 5, 22)] if op["build"] == "open" else []  # gold gives light, as every player knows


def _bones(b, colors, light, op, now):
    b.stand(_build(b, op, dict(zip(BONES, art.BONES))), stones(colors[0]))


def _urn(b, colors, light, op, now):
    clay = dict(zip("qch", family(("#5f3440", "#94504a", "#bd7762"), 1, colors[0])))
    b.stand(_build(b, op, dict(zip(URNS, art.URNS))), {**clay, "C": colors[1], "K": woods(parse_color(WOOD[2]))["K"]})


def _pillar(b, colors, light, op, now):
    b.stand(_build(b, op, {"whole": art.PILLAR, "broken": art.PILLAR_BROKEN}), stones(colors[0]))


def _crystals(b, colors, light, op, now) -> Lamps:
    glass = material_ramp(colors[0], "neutral")
    b.stand(_build(b, op, dict(zip(CRYSTALS, art.CRYSTALS))), {**stones(colors[1]), **dict(zip("tun", glass[1:4])), "W": parse_color("#f4fffb")})
    return [Lamp(8, b.h - 3, 30, "cool")]


def _plain(*drawings):
    """A prop of one material whose drawings differ only in shape."""
    def draw(b, colors, light, op, now):
        b.stand(drawings[b.seed % len(drawings)], stones(colors[0]))
    return draw


def _stairs(b, colors, light, op, now):
    b.stand(art.STAIRS_DOWN, {**stones(colors[0]), **DARK, "K": parse_color("#33283d")})


def rug(b: Brush, colors: tuple[RGBA, RGBA], light: str) -> None:
    """A carpet of any length: a border, a thin line inside of it and a woven mark every eight pixels."""
    main, trim = cloth(colors[0], light), cloth(colors[1], light)
    w, h = b.w, b.h
    b.rect(0, 0, w, h, main["u"])
    for inset, tone in ((1, trim["u"]), (3, main["t"])):
        b.rect(inset, inset, w - 2 * inset, 1, tone)
        b.rect(inset, h - 1 - inset, w - 2 * inset, 1, tone)
        b.rect(inset, inset, 1, h - 2 * inset, tone)
        b.rect(w - 1 - inset, inset, 1, h - 2 * inset, tone)
    across, down = max(1, (w - 8) // 8), max(1, (h - 8) // 8)
    left, top = (w - 8 * across) // 2, (h - 8 * down) // 2
    for row in range(down):
        for column in range(across):
            x, y = left + 8 * column + 4, top + 8 * row + 4
            if (row + column) % 2 == 0 or across == 1:
                b.stamp((".n.", "nCn", ".n."), x - 2, y - 2, {"n": main["n"], "C": trim["u"]})
            else:
                b.put(x - 1, y - 1, main["t"])
    b.rect(0, h - 1, w, 1, main["t"])  # its thickness


# --- on the wall -------------------------------------------------------------------------------------------------------

def _torch(b, colors, light, op, now) -> Lamps:
    foot = b.h - 9
    b.stamp(art.TORCH, 5, foot - len(art.TORCH), {**woods(colors[0]), **IRON})
    flame(b, 5, foot - len(art.TORCH) + 1, 6, 7.5, now.phase)
    return [Lamp(8, b.h - 1, 44)]


def _door(b, colors, light, op, now):
    b.stand(art.LEAVES[op["build"]], {**woods(colors[0]), **stones(colors[1]), **IRON, **gold(), **DARK})
    b.stand(art.ARCH, stones(colors[1]))


def _banner(b, colors, light, op, now):
    emblem = _build(b, op, dict(zip(EMBLEMS, art.EMBLEMS)))
    top, trim = b.h - 5 - len(art.BANNER), gold(colors[1])
    b.stamp(art.BANNER, 2, top, {**cloth(colors[0], light), **trim})
    b.stamp(emblem, 8 - (len(emblem[0]) + 1) // 2, top + 4 + (7 - len(emblem)) // 2, trim)


def _web(b, colors, light, op, now):
    rows = art.WEB if b.seed % 2 == 0 else [row[::-1] for row in art.WEB]
    b.stamp(rows, 0 if b.seed % 2 == 0 else b.w - len(rows[0]), 0, stones(colors[0]))


BONES, URNS, CRYSTALS, EMBLEMS = ("skull", "skeleton", "loose"), ("tall", "round", "broken"), ("cluster", "pair"), ("crown", "sun", "sword")
PROPS: dict[str, Prop] = {
    "chest": Prop((16, 16), WOOD[3], GOLD, _chest, (6.4, 1.3), "box", ("closed", "open")),
    "brazier": Prop((16, 16), "#353047", "#353047", _brazier, (5.0, 1.3), "none", moves=True),
    "candles": Prop((16, 16), WAX, WAX, _candles, cast="none", moves=True),
    "bones": Prop((16, 16), BONE, BONE, _bones, (5.4, 1.0), "none", BONES, 3),
    "urn": Prop((16, 16), CLAY, "#d9b26a", _urn, (4.2, 1.2), builds=URNS, wild=3),
    "rubble": Prop((16, 16), STONE[3], STONE[3], _plain(*art.RUBBLE), (6.0, 1.2), "none"),
    "pillar": Prop((16, 32), STONE[3], STONE[3], _pillar, (6.6, 1.4), "box", ("whole", "broken")),
    "statue": Prop((16, 32), STONE[3], STONE[3], _plain(art.STATUE), (6.6, 1.4), "box"),
    "stalagmite": Prop((16, 16), "#a59f9f", "#a59f9f", _plain(*art.STALAGMITES), (6.4, 1.4)),
    "crystal": Prop((16, 16), "#58c6d0", "#a59f9f", _crystals, (6.4, 1.3), "none", CRYSTALS, 2),
    "stairs": Prop((32, 32), STONE[3], STONE[3], _stairs, cast="none", place="lies"),
    "rug": Prop((32, 48), "#a83a48", GOLD, lambda b, c, light, op, now: rug(b, c, light), cast="none", place="lies"),
    "torch": Prop((16, 32), WOOD[3], WOOD[3], _torch, cast="none", place="hangs", moves=True),
    "door": Prop((32, 32), WOOD[3], STONE[3], _door, cast="none", builds=("closed", "open", "bars", "up"), place="hangs"),
    "banner": Prop((16, 32), "#a83a48", GOLD, _banner, cast="none", builds=EMBLEMS, wild=3, place="hangs"),
    "web": Prop((16, 16), STONE[4], STONE[4], _web, cast="none", place="hangs"),
}
