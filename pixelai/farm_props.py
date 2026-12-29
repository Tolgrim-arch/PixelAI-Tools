"""Props of a farm: its crops, what guards them, what carries them and where they are kept."""

from __future__ import annotations

import math

from pixelai import crops, farm_art as art, farm_built as built
from pixelai.color import RGBA, parse_color
from pixelai.scenery_brush import WOOD, Brush, Prop, cloth, gold, leaves, woods

STRAW, SACK = "#e2b04c", {"p": parse_color("#e6cd9c"), "q": parse_color("#b9925f")}


def _straw(color: RGBA) -> dict[str, RGBA]:
    return gold(color) | {"D": parse_color("#8a5434")}


def _crop(b, colors, light, op, now):
    crop = crops.crops()[op["build"]]
    crops.draw_crop(b, crop, op["stage"], colors, light, crops.breeze(now.phase, b.seed, crop) if op.get("animate") else 0.0)


def _scarecrow(b, colors, light, op, now):
    b.stand(art.SCARECROW, {**woods(parse_color(WOOD[2])), **leaves(parse_color("#5f9f48"), light), **_straw(colors[1]), **SACK, **cloth(colors[0], light)})


def _hay(b, colors, light, op, now):
    b.stand(dict(zip(HAY, art.HAY))[op["build"]], {**woods(parse_color(WOOD[3])), **_straw(colors[0])})


def _straw_pile(b: Brush, cx: float, top: float, half: float, foot: int, tone: dict[str, RGBA], code: int) -> None:
    """Straw thrown on a heap: strands that fall from its top in layers, each layer lit where it starts and dark where the next one begins."""
    tall = foot - top
    for x in range(math.floor(cx - half), math.ceil(cx + half) + 1):
        rough = 1.8 * b.luck(x // 2, code)
        for y in range(math.floor(top), foot):
            t = (y + 0.5 - top - rough) / (tall - rough)
            if t <= 0:
                continue
            u = (x + 0.5 - cx) / (half * t ** 0.42)
            if abs(u) > 1:
                continue
            strand = math.floor(u * half / 1.7)
            step = (3.4 * t + 0.8 * b.luck(strand, code + 1)) % 1  # 0 where a layer comes out, 1 where it ends
            shade = 0.95 * step + 0.42 * u + 0.35 * t + 0.35 * (b.luck(strand, code + 2) - 0.5)
            b.put(x, y, tone["e" if shade < 0.38 else "O" if shade < 0.98 else "o" if shade < 1.42 else "D"])


def _haystack(b, colors, light, op, now):
    """A heap that somebody made with the fork that still leans on it."""
    foot, wood = b.h, woods(parse_color(WOOD[3]))
    _straw_pile(b, 15.0, foot - 24, 14.0, foot, _straw(colors[0]), 401)
    for step in range(20):  # the handle, and its tines in the straw
        x, y = 20 + 0.5 * step, foot - 26 + 1.25 * step
        b.put(x, y, wood["C" if step % 4 == 0 else "L"])
        b.put(x + 1, y, wood["K"])


def _cart(b, colors, light, op, now):
    wood, load = woods(colors[0]), op["build"]
    floor = b.h - 9
    if load == "hay":
        _straw_pile(b, 16, floor - 15, 11, floor - 3, _straw(parse_color(STRAW)), 411)
    elif load == "pumpkins":
        skin = dict(zip("abcd", map(parse_color, ("#ffc062", "#f28c30", "#c65e2e", "#83423a"))))
        for x, y in ((8, 13), (14, 12), (20, 13), (11, 10), (17, 10), (5, 11), (22, 11)):
            b.stamp(("...g...", ".abbbc.", "abcbbcc", "abcbbcc", ".bcbcd."), x, floor - y, {**skin, "g": parse_color("#4f9550")})
    for k, tall in enumerate((1, 2, 1, 2)):  # the box: a rim that catches the light and boards under it
        y = floor - 5 + sum((1, 2, 1, 2)[:k])
        b.rect(4, y, 24, tall, wood["C" if k == 0 else "K" if k == 2 else "B"])
    b.rect(4, floor - 4, 24, 1, wood["L"])
    for x in (4, 15, 27):
        b.rect(x, floor - 5, 1, 7, wood["L" if x == 4 else "D"])
    b.rect(5, floor + 1, 22, 1, wood["K"])
    for step in range(5):  # the shaft rests on the ground
        b.put(28 + step * 0.8, floor + step * 1.4, wood["L"])
        b.put(28 + step * 0.8, floor + 1 + step * 1.4, wood["K"])
    b.stamp(art.WHEEL, 9, b.h - len(art.WHEEL), wood)


def _hive(b, colors, light, op, now):
    b.stand(art.HIVE, {**woods(colors[1]), **cloth(colors[0], light)})
    for k in range(2):  # two bees that never leave
        turn = math.tau * (now.phase + 0.5 * k + 0.13 * b.seed)
        x, y = 8 + (6.5 - 2 * k) * math.cos(turn), 6 + 3 * math.sin(2 * turn)
        b.put(x, y, parse_color("#ffd84f"))
        b.put(x + 1, y, parse_color("#3a2a35"))


def _trough(b, colors, light, op, now):
    water = dict(zip("uW", map(parse_color, ("#3fa3d0", "#c9f3f2")))) | {"n": parse_color("#5fc3dc")}
    b.stand(art.TROUGH, {**woods(colors[0]), **water})


HAY, LOADS = ("bale", "round"), ("empty", "hay", "pumpkins")
PROPS: dict[str, Prop] = {
    "crop": Prop((16, 16), "#5a9f48", "#f58f35", _crop, (4.4, 1.2), builds=tuple(crops.crops()), wild=len(crops.crops()), moves=True),
    "scarecrow": Prop((16, 32), "#b8523f", STRAW, _scarecrow, (4.0, 1.2)),
    "hay": Prop((16, 16), STRAW, STRAW, _hay, (6.6, 1.3), "box", HAY, 1),
    "haystack": Prop((32, 32), STRAW, STRAW, _haystack, (14.0, 1.8)),
    "cart": Prop((32, 32), WOOD[2], WOOD[4], _cart, (12.0, 1.5), "box", LOADS, 1),
    "hive": Prop((16, 16), "#ecdcb9", WOOD[3], _hive, (5.4, 1.2), "box", moves=True),
    "barn": Prop((80, 80), "#b04a3e", "#6d6a80", lambda b, c, light, op, now: built.barn(b, c, light, now.dark, bool(op.get("snow"))), cast="box"),
    "windmill": Prop((64, 80), "#b4553f", "#ecdcb9", lambda b, c, light, op, now: built.windmill(b, c, light, now.dark, bool(op.get("snow")), now.phase), (14.0, 1.8), "tower", moves=True),
    "trough": Prop((32, 16), WOOD[2], WOOD[4], _trough, (13.5, 1.3), "box"),
}
