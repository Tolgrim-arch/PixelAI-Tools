"""The ``scenery`` op: small map props that share one grid, one light and one set of woods, stones and leaves.

Low resolution is the point. A prop has one native size, 16x16 or 32x32, and its pixels are placed for
that size. Larger things are built from several, or from more cells of the same planks and tiles.
"""

from __future__ import annotations

from functools import lru_cache
import math
from typing import Any

from pixelai import crops, dungeon_props, farm_props, scenery_art as art, scenery_built as built, scenery_trees as trees
from pixelai.canvas import Canvas
from pixelai.color import RGBA, ground_shadow_color, parse_color
from pixelai.mood import MOODS
from pixelai.scenery_brush import (BLUE, FIRE, IRON, STONE, WHITE, WOOD, Brush, Lamp, Lamps, Moment, Paint, Prop, family, flame, greens, leaves, pick,
                                   stones, woods)
from pixelai.tone_ramp import LIGHTS, material_ramp


# --- props drawn as letters --------------------------------------------------------------------------------------------

def _sprouts(light, op):
    """Grass that grows on wood and stone. Under the snow it is a small mound."""
    return dict(zip("ygmsv", (WHITE, WHITE, WHITE, BLUE, BLUE))) if op.get("snow") else leaves(parse_color("#5f9f48"), light)


def _bush(b, colors, light, op, now):
    b.stand(pick(b, art.BUSHES), leaves(colors[0], light))


def _rock(b, colors, light, op, now):
    b.stand(pick(b, art.ROCKS), stones(colors[0]))


def _pot(b, colors, light, op, now):
    clay = family(("#5f3440", "#94504a", "#bd7762"), 1, colors[0])
    petal = material_ramp(colors[1], light)
    b.stand(art.POT, dict(zip("qch", clay)))
    b.stand(pick(b, art.POT_PLANTS), {**leaves(parse_color("#5f9f48"), light), "p": petal[1], "f": petal[2], "w": petal[4]}, lift=6)


def _fern(b, colors, light, op, now):
    b.stand(pick(b, art.FERNS), leaves(colors[0], light))


def _flowers(b, colors, light, op, now):
    petal = material_ramp(colors[1], light)
    b.stand(pick(b, art.FLOWERS), {**leaves(colors[0], light), "p": petal[1], "f": parse_color("#eeb94d"), "w": petal[2]})


def _stump(b, colors, light, op, now):
    b.stand((art.STUMP, art.STUMP_SPROUT)[b.seed % 2], {**_sprouts(light, op), **woods(*colors)})


def _barrel(b, colors, light, op, now):
    b.stand(art.BARREL, {**woods(*colors), **IRON})


def _crate(b, colors, light, op, now):
    b.stand(art.CRATE, woods(*colors))


def _sign(b, colors, light, op, now):
    b.stand(art.SIGN, {**woods(*colors), **_sprouts(light, op)})


def _mushrooms(b, colors, light, op, now):
    cap = material_ramp(colors[0], light)
    b.stand(pick(b, art.MUSHROOMS), {**stones(parse_color("#d9c9a8")), **_sprouts(light, op),
                                      "t": cap[1], "u": cap[2], "n": cap[3], "w": colors[1]})


def _reeds(b, colors, light, op, now):
    b.stand(pick(b, art.REEDS), {**woods(colors[1]), **leaves(colors[0], light)})


def _lily(b, colors, light, op, now):
    petal = material_ramp(colors[1], light)
    b.stand(pick(b, art.LILY), {**leaves(colors[0], light), "p": petal[1], "f": parse_color("#f2c84f"), "w": petal[3]}, lift=3)


def _log(b, colors, light, op, now):
    b.stand(art.LOG, {**woods(*colors), **_sprouts(light, op)})


def _campfire(b, colors, light, op, now) -> Lamps:
    b.stand(art.FIRE_PIT, {**stones(parse_color("#b9b2ab")), **woods(parse_color(WOOD[2]))})
    flame(b, 4, b.h - 5, 8, 9.5, now.phase)
    return [Lamp(8, b.h - 3, 44)]


def _lamp(b, colors, light, op, now) -> Lamps:
    glass = FIRE if now.dark else dict(zip("XYZ", map(parse_color, ("#dbe9e4", "#a9c3cb", "#7f9cb0"))))
    b.stand(art.LAMP, {**IRON, **stones(parse_color("#b9b2ab")), **glass})
    return [Lamp(b.w // 2, b.h - 3, 40)] if now.dark else []


def _house(b, colors, light, op, now) -> Lamps:
    built.chimney(b, b.w - 21 if b.seed % 2 == 0 else 13, 1, 16, bool(op.get("snow")))
    lamps = built.house(b, colors, light, op["wall"], now.dark, bool(op.get("snow")))
    return lamps if now.dark else []


GREEN = "#5fae55"
OUTDOORS: dict[str, Prop] = {
    "tree": Prop((32, 32), "#549241", WOOD[2], lambda b, c, light, op, now: trees.tree(b, c, light, op["build"]), (7.5, 1.9), builds=tuple(trees.BUILDS), wild=3),
    "pine": Prop((32, 32), "#3f8d62", WOOD[2], lambda b, c, light, op, now: trees.pine(b, c, light), (8.5, 1.9)),
    "palm": Prop((32, 32), "#4f9d4a", "#a57f5a", lambda b, c, light, op, now: trees.palm(b, c, light), (4.5, 1.5), "star"),
    "willow": Prop((32, 32), "#7fae52", WOOD[2], lambda b, c, light, op, now: trees.willow(b, c, light), (8.0, 1.9)),
    "bare": Prop((32, 32), WOOD[2], WOOD[2], lambda b, c, light, op, now: trees.bare(b, c, light), (6.0, 1.6), "star"),
    "bush": Prop((16, 16), "#4f9146", "#4f9146", _bush, (6.8, 1.6)),
    "rock": Prop((16, 16), STONE[3], STONE[3], _rock, (6.0, 1.5)),
    "pot": Prop((16, 16), "#94504a", "#ea9ab4", _pot, (4.0, 1.2)),
    "fern": Prop((16, 16), GREEN, GREEN, _fern, (4.0, 1.2)),
    "flowers": Prop((16, 16), "#5a9a48", "#f0b6cf", _flowers, cast="none"),
    "stump": Prop((16, 16), WOOD[2], WOOD[4], _stump, (4.6, 1.3)),
    "log": Prop((32, 16), WOOD[2], WOOD[4], _log, (14.0, 1.5)),
    "barrel": Prop((16, 16), WOOD[3], WOOD[4], _barrel, (5.2, 1.3)),
    "crate": Prop((16, 16), WOOD[3], WOOD[4], _crate, (5.8, 1.2), "box"),
    "sign": Prop((16, 16), WOOD[3], WOOD[4], _sign, (3.0, 1.0)),
    "mushrooms": Prop((16, 16), "#c8483f", "#f6ead2", _mushrooms, (5.0, 1.0)),
    "reeds": Prop((16, 16), "#7fae4a", WOOD[2], _reeds, cast="none"),
    "lily": Prop((16, 16), "#5fa64f", "#f0a8c4", _lily, cast="none"),
    "campfire": Prop((16, 16), WOOD[2], WOOD[4], _campfire, (6.5, 1.4), moves=True),
    "lamp": Prop((16, 32), "#353047", "#353047", _lamp, (4.0, 1.2), "none"),
    "fence": Prop((16, 16), WOOD[2], WOOD[4], lambda b, c, light, op, now: built.fence(b, c, op["links"])),
    "bridge": Prop((32, 48), WOOD[3], WOOD[2], lambda b, c, light, op, now: built.bridge(b, c, op["along"], bool(op.get("snow"))), place="lies"),
    "well": Prop((32, 32), "#8a5a4a", WOOD[2], lambda b, c, light, op, now: built.well(b, c, light, bool(op.get("snow"))), (11.0, 1.6)),
    "tent": Prop((32, 32), "#e4d3ab", "#b8523f", lambda b, c, light, op, now: built.tent(b, c, light), (13.0, 1.5), "box"),
    "boat": Prop((32, 32), WOOD[2], "#4d8f9a", lambda b, c, light, op, now: built.boat(b, c, light), cast="none"),
    "house": Prop((64, 64), "#b4553f", "#ecdcb9", _house, cast="box"),
}
KINDS: dict[str, Prop] = {**OUTDOORS, **farm_props.PROPS, **dungeon_props.PROPS}
MOVES = tuple(kind for kind, prop in KINDS.items() if prop.moves)
TALLEST = 160
TILE = 16  # no shadow is longer than a tile, or a map turns into stripes


# --- snow and shadows --------------------------------------------------------------------------------------------------

def _snow(b: Brush, gaps: set[RGBA], bare: set[RGBA], sunny: set[RGBA]):
    """Lay snow over the prop, on the ledges that start under a gap color, and on the sunny leaves.

    It rises one pixel over the outline, so the prop keeps its shape on a white ground.
    Bare colors (a trunk under its crown) never catch any.
    """
    deepest = max(1.6, b.h / 15)
    caps = {}
    for (x, y), color in b.paint.items():
        above = b.paint.get((x, y - 1))
        if color in sunny:
            caps[x, y] = WHITE if b.get(x, y + 1) in sunny else BLUE
        if color in gaps | bare or not (above is None or above in gaps):
            continue
        lobe = 0.5 + 0.5 * math.sin((x + 5 * b.luck(y // 5, 71)) * 1.9 / (1 + b.w / 30))
        thick = max(1, round(deepest * (0.35 + 0.65 * lobe) * (1.0 if above is None else 0.75)))
        top = y - (above is None and not gaps)
        for step in range(thick + 1):
            spot = (x, top + step)
            if top + step >= y and (spot not in b.paint or b.paint[spot] in gaps or (x, top + step + 1) not in b.paint):
                break  # something of the ledge must show under the snow, or thin rails and twigs vanish
            if caps.get(spot) != WHITE:
                caps[spot] = WHITE if step < thick else BLUE
    # A flake alone is noise: keep snow only where it is at least two pixels wide.
    for (x, y), tone in caps.items():
        if (x - 1, y) in caps or (x + 1, y) in caps:
            b.put(x, y, tone)


def _oval(spots: set, cx: float, cy: float, rx: float, ry: float) -> None:
    for y in range(math.floor(cy - ry), math.ceil(cy + ry) + 1):
        inside = 1 - ((y + 0.5 - cy) / ry) ** 2
        if inside > 0:
            half = rx * math.sqrt(inside)
            spots.update((x, y) for x in range(math.floor(cx - half + 0.5), math.floor(cx + half + 0.5)))


def contact(prop: Prop, w: int, h: int) -> set[tuple[int, int]]:
    """The dark spot under a prop, inside of its own cell: what a loose sprite carries with it."""
    spots: set[tuple[int, int]] = set()
    if prop.foot[0]:
        _oval(spots, w / 2 + 1, h - 1.6, *prop.foot)
    return {(x, y) for x, y in spots if 0 <= x < w and 0 <= y < h}


def cast(paint: Paint, kind: str, sun: tuple[float, float]) -> set[tuple[int, int]]:
    """The shadow of a prop on the ground of a map. Each row of its silhouette lies down, farther the higher it was."""
    rows: dict[int, list[int]] = {}
    for x, y in paint:
        rows.setdefault(y, []).append(x)
    spans = {y: (min(xs), max(xs) + 1) for y, xs in rows.items()}
    spots: set[tuple[int, int]] = set()
    if kind == "box":
        wide = max(right - left for left, right in spans.values())
        foot = max(y for y, (left, right) in spans.items() if right - left > 0.7 * wide)  # a step at the door is not the wall
        left, right = spans[foot]
        steps = max(1, math.ceil(max(map(abs, sun))))
        for step in range(steps + 1):
            dx, dy = (round(way * step / steps) for way in sun)
            spots.update((x + dx, y + dy) for x in range(left, right) for y in range(foot - 6, foot + 2))
        return spots
    foot, calm = max(rows), 1.0 if any(sun) else 0.82  # without a sun only the ground right under it is dark
    if kind == "tower":
        spans = {y: span for y, span in spans.items() if y > foot - TILE}  # what is up there throws its shade out of reach
    for y, (left, right) in spans.items():
        t, half = min(1.0, (foot - y) / TILE), calm * (right - left) / 2
        _oval(spots, (left + right) / 2 + sun[0] * t, foot - 0.4 + sun[1] * t, 0.94 * half, max(1.0, 0.40 * half))
    return _open(spots) if kind == "star" else spots


def _open(spots: set[tuple[int, int]]) -> set[tuple[int, int]]:
    """Cut wedges into a round shadow, so the light comes in between the fronds."""
    cx = (min(x for x, _ in spots) + max(x for x, _ in spots) + 1) / 2
    cy = (min(y for _, y in spots) + max(y for _, y in spots) + 1) / 2
    wide = max(1.0, max(x for x, _ in spots) - cx)

    def shady(x, y):
        dx, dy = (x + 0.5 - cx) / wide, (y + 0.5 - cy) / (0.42 * wide)
        return math.hypot(dx, dy) < 0.40 or math.cos(9 * math.atan2(dy, dx)) > -0.25
    return {(x, y) for x, y in spots if shady(x, y)}


# --- the op ------------------------------------------------------------------------------------------------------------

def _with_build(kind: str, op: dict[str, Any]) -> dict[str, Any]:
    """The op with the version that it names, or the one that its seed picks."""
    builds, build = KINDS[kind].builds, op.get("build")
    if build is not None and build not in builds:
        those = f"must be one of {', '.join(builds)}, not {build!r}" if builds else f"does not exist: only {', '.join(k for k in KINDS if KINDS[k].builds)} have a build"
        raise ValueError(f"scenery build of a {kind} {those}")
    return {**op, "build": builds[int(op.get("seed", 0)) % KINDS[kind].wild]} if builds and build is None else op


def native_size(kind: str, build: str | None = None) -> tuple[int, int]:
    """The cell of a prop. Corn needs a taller one than cabbage."""
    return crops.crops()[build].size if kind == "crop" and build else KINDS[kind].size


def _size(kind: str, op: dict[str, Any]) -> tuple[int, int]:
    native = native_size(kind, op.get("build"))
    w, h = (op.get(side, default) for side, default in zip("wh", native))
    if kind in ("bridge", "rug"):
        if not all(isinstance(side, int) and 16 <= side <= TALLEST for side in (w, h)):
            raise ValueError(f"a scenery {kind} needs w and h from 16 to {TALLEST} pixels")
    elif kind == "house":
        if not (isinstance(w, int) and isinstance(h, int) and 48 <= w <= 112 and 48 <= h <= 96 and w % 16 == h % 16 == 0):
            raise ValueError("a scenery house needs w from 48 to 112 and h from 48 to 96, in steps of 16")
    elif (w, h) != native:
        raise ValueError("a scenery {} is always {}x{}: leave out w and h. Its pixels are placed for that size, and a larger copy looks "
                         "like plastic. For more presence use several with different seeds".format(kind, *native))
    return w, h


def _checked(kind: str, op: dict[str, Any], w: int, h: int) -> dict[str, Any]:
    """The fields that only one kind uses, with their defaults."""
    op = dict(op)
    if kind == "fence":
        op.setdefault("links", 10)
        if isinstance(op["links"], bool) or not isinstance(op["links"], int) or not 0 <= op["links"] <= 15:
            raise ValueError("scenery links is a whole number from 0 to 15: add 1 north, 2 east, 4 south, 8 west")
    if kind == "bridge":
        op.setdefault("along", "south" if h >= w else "east")
        if op["along"] not in ("south", "east"):
            raise ValueError("scenery along is south (walk up and down) or east (walk left and right)")
    if kind == "house":
        op.setdefault("wall", built.WALLS[0])
        if op["wall"] not in built.WALLS:
            raise ValueError(f"scenery wall must be one of {', '.join(built.WALLS)}, not {op['wall']!r}")
    if kind == "crop":
        plant = crops.crops()[op["build"]]
        op = {"stage": "ripe", "color": plant.leaf, "accent": plant.fruit_color, **op}
        if op["stage"] not in crops.STAGES:
            raise ValueError(f"scenery stage must be one of {', '.join(crops.STAGES)}, not {op['stage']!r}")
    return op


def _shade_of(op: dict[str, Any], paint: Paint, mode: str, sun: tuple[float, float], w: int, h: int) -> set[tuple[int, int]]:
    kind = op.get("kind", "tree")
    prop = KINDS[kind]
    if op.get("stage") == "seeds":
        return set()
    if kind == "fence":
        return {(x, 14) for x in range(7, 12)}
    if kind == "bridge":
        return {(x + 2, y + 2) for x, y in paint}
    if prop.place == "hangs":
        return {(x + 1, y + 1) for x, y in paint}
    if mode == "cast" and prop.cast != "none":
        return cast(paint, prop.cast, sun)
    return contact(prop, w, h)


OWN_FIELDS = ("build", "stage", "wall", "links", "along", "snow", "animate")  # what else changes the pixels of a prop


@lru_cache(maxsize=512)
def _painted(kind: str, w: int, h: int, seed: int, colors, light: str, now: Moment, own) -> tuple[Paint, Lamps]:
    """The pixels of a prop and its lamps. A scene draws the same tree in every frame, so finished ones are kept."""
    op = dict(own)
    brush = Brush(w, h if kind in ("bridge", "fence") else h - 1, seed)  # those two go on in the next cell
    lamps = KINDS[kind].draw(brush, colors, light, op, now) or []
    if op.get("snow") and kind not in ("house", "well", "bridge"):  # those lay their own
        shades = greens(colors[0], light)
        _snow(brush, gaps=set(shades[3:]) if kind == "pine" else set(), bare=set(woods(colors[1]).values()) if kind in ("tree", "pine") else set(),
              sunny={shades[0]} if kind in ("tree", "bush", "flowers") else set())
    return brush.paint, lamps


def prop_pixels(op: dict[str, Any], palette: dict[str, RGBA] | None = None, now: Moment = Moment()) -> tuple[Paint, Lamps, tuple[int, int]]:
    """The pixels of a prop inside of its cell, its lamps and the size of the cell. Raises ValueError with the fix for a wrong field."""
    kind = op.get("kind", "tree")
    if kind not in KINDS:
        raise ValueError(f"scenery kind must be one of {', '.join(KINDS)}, not {kind!r}")
    light = op.get("light", "warm")
    if light not in LIGHTS:
        raise ValueError(f"scenery light must be one of {', '.join(LIGHTS)}, not {light!r}")
    op, prop = _with_build(kind, op), KINDS[kind]
    w, h = _size(kind, op)
    op = _checked(kind, op, w, h)
    colors = parse_color(op.get("color", prop.color), palette), parse_color(op.get("accent", prop.accent), palette)
    paint, lamps = _painted(kind, w, h, int(op.get("seed", 0)), colors, light, now if kind in MOVES else Moment(now.dark),
                            tuple((field, op[field]) for field in OWN_FIELDS if op.get(field) is not None))
    return paint, lamps, (w, h)


def draw_scenery(canvas: Canvas, x: int, y: int, palette: dict[str, RGBA], op: dict[str, Any], frame: int = 0, frames: int = 1) -> None:
    mode, hour = op.get("shadow", True), MOODS[canvas.hour or "noon"]
    if mode not in (True, False, "cast", "contact"):
        raise ValueError(f"scenery shadow must be contact (inside the cell), cast (over the map) or false, not {mode!r}")
    paint, lamps, (w, h) = prop_pixels(op, palette, Moment(hour.lamps >= 0.5, (frame % frames) / frames if op.get("animate") else 0.0))
    if mode:
        tone = ground_shadow_color(parse_color(op.get("shadow_color", "#1c2a3a"), palette))
        for px, py in _shade_of(op, paint, mode, hour.sun, w, h):
            canvas.cast_shadow(x + px, y + py, tone)
    before = canvas.mark_no_outline
    canvas.mark_no_outline = True
    for (px, py), color in paint.items():
        if canvas.in_bounds(x + px, y + py):
            canvas.set_pixel(x + px, y + py, color)
    canvas.mark_no_outline = before
    canvas.attachments += [{"type": "lamp", "at": [x + lamp.x, y + lamp.y], "radius": lamp.radius, "tint": lamp.tint} for lamp in lamps]
