"""The ``greenery`` op: grass tiles, hanging edges, islands, bushes, topiary balls and tufts.

Each kind only decides a silhouette and where the light falls; ``leafwork``
weaves the blades. Colors are four tones grown from one green (or any color).
"""

from __future__ import annotations

from functools import lru_cache
import math
from typing import Any

from pixelai.canvas import Canvas
from pixelai.color import RGBA, ground_shadow_color, parse_color
from pixelai.leafwork import Point, blade_for, clumps, light_by_share, puff_mass, weave
from pixelai.organic import _hash2d as _hash
from pixelai.organic import value_noise
from pixelai.tone_ramp import COOL_HUE, LIGHTS, WARM_HUE, _from_oklch, to_oklch, _turn

Tones = dict[Point, int]
GREEN = "#76b945"  # sits on the grass of ``terrain`` without glowing
# kind: tile width and height (other kinds fill the canvas), usual leaf
KINDS = {
    "tile": (32, 32, "grass"), "fade": (32, 32, "grass"), "edge": (32, 32, "grass"),
    "island": (0, 0, "grass"), "bush": (0, 0, "leaves"), "ball": (0, 0, "grass"), "tuft": (0, 0, "grass"),
}
ALIASES = {"ground": "tile", "gradient": "fade", "overhang": "edge", "mound": "island", "patch": "island",
           "shrub": "bush", "hedge": "bush", "topiary": "ball", "blades": "tuft"}
SEAMLESS = ("tile", "fade", "edge")
LEAVES = ("grass", "leaves")
FRAMES = 4


@lru_cache(maxsize=256)
def foliage_ramp(lit: RGBA, light: str = "warm") -> tuple[RGBA, ...]:
    """Deep shade, shade, middle, lit and sunlit tones. Shade turns far in hue, which is what keeps greens alive."""
    if light not in LIGHTS:
        raise ValueError(f"light must be one of {', '.join(LIGHTS)}, not {light!r}")
    toward = {"warm": COOL_HUE, "cool": WARM_HUE, "neutral": None}[light]
    level, chroma, hue = to_oklch(lit)
    # Greens gray out into teal; reds, pinks and golds must keep their color or their shade looks like ash.
    vivid = 1 + 0.65 * min(1.0, max(0.0, abs((hue - 140 + 180) % 360 - 180) - 25) / 65)
    tones = [(*lit[:3], 255)]
    for fall, keep, turn in ((0.775, 0.60, 18), (0.585, 0.34, 40), (0.40, 0.15, 66)):
        angle = hue if toward is None else _turn(hue, toward, turn if light == "warm" else turn / 3)
        tones.insert(0, _from_oklch(level * fall, chroma * keep * vivid, angle))
    warm = hue if toward is None else _turn(hue, WARM_HUE if light == "warm" else COOL_HUE - 60, 14 if light == "warm" else 5)
    return (*tones, _from_oklch(level + (1 - level) * 0.36, chroma * (0.94 if light == "warm" else 0.8), warm))


def _floor_ramp(ramp: tuple[RGBA, ...]) -> tuple[RGBA, ...]:
    """The same family with its shades drawn halfway to the lit tone: a floor lies behind everything and must stay quiet."""
    lit = ramp[3]
    return tuple((*(round(a + (b - a) * 0.55) for a, b in zip(tone[:3], lit[:3])), 255) for tone in ramp[:3]) + ramp[3:]


def _box(w, h):
    return {(x, y) for x in range(w) for y in range(h)}


def _tile(op, w, h, blade, seed, sway) -> Tones:
    """Seamless on all four sides."""
    calm = _number(op, "calm", 0, 0, 1)

    def light(x, y):  # calm turf keeps its blades in patches; whole waves let the patches close on themselves
        waves = sum(math.sin(math.tau * (a * x / w + b * y / h + _hash(a, b + 9, seed))) for a, b in ((1, 1), (2, -1), (-1, 2)))
        return max(3.0 - 0.3 * calm, 3.0 + calm * (1.25 + 0.55 * waves))
    return weave(_box(w, h), light, blade, seed=seed, wrap=(w, h), sway=sway)


def _fade(op, w, h, blade, seed, sway) -> Tones:
    """From a lit plane down to deep shade; seamless left to right."""
    return weave(_box(w, h), lambda x, y: 4.6 - 4.7 * y / h, blade, seed=seed, wrap=(w, 0), sway=sway)


def _edge(op, w, h, blade, seed, sway) -> Tones:
    """Turf that hangs over a ledge: solid above, loose blades below; seamless left to right."""
    deep = min(0.6 * h, 4.2 * blade.length)

    def hem(x):  # whole waves only, so the end of the tile meets its start
        return deep * (1 + 0.14 * math.sin(math.tau * (x / w + _hash(1, 1, seed)))
                       + 0.12 * math.sin(math.tau * (round(w / 14) * x / w + _hash(2, 1, seed))))
    mask = {(x, y) for x, y in _box(w, h) if y < hem(x) + blade.length * 0.5}
    core = {(x, y) for x, y in mask if y < hem(x) - blade.length * 0.6}
    tones = weave(mask, lambda x, y: 4.9 - 3.6 * y / hem(x), blade, seed=seed, wrap=(w, 0), sway=sway,
                  core=core, fray=1.0, stretch=lambda x, y: 1 if y > 0.6 * hem(x) else 0)
    return {(x, y): tone for (x, y), tone in tones.items() if y < h}


def _island(op, w, h, blade, seed, sway) -> Tones:
    """A lit cap whose blades spill over the rim, on a body that hangs down to an uneven point."""
    slack = max(0, h - round(0.86 * w))  # taller than that it stops reading as an island
    if slack:
        return {(x, y + slack // 2): tone for (x, y), tone in _island(op, w, h - slack, blade, seed, sway).items()}
    cx, rx, cy, ry = w / 2, w / 2 - 1.5, h * 0.36, h * 0.36 - 1.5
    point = cx + w * 0.16 * (_hash(3, 3, seed) - 0.5)
    bottom = h - 1.5

    def side(x):
        return min(1.0, abs(x - point) / (cx + rx - point if x > point else point - cx + rx))

    def floor(x):
        drip = 0.045 * h * (math.sin(x * 26 / w + 6 * _hash(4, 3, seed)) + math.sin(x * 14 / w + 6 * _hash(5, 3, seed)))
        return cy + (bottom - cy) * (1 - side(x)) ** 0.5 + drip * min(1, 4 * side(x), 4 - 4 * side(x))

    mask = set()
    for x, y in _box(w, h):
        px, py = x + 0.5, y + 0.5
        if abs(px - cx) < rx and (((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 < 1 or cy <= py < floor(px)):
            mask.add((x, y))

    def light(x, y):
        across = (x - cx) / rx
        # Patches of taller grass break up the cap of a big island; a small one needs its calm.
        patch = 3.4 * max(0.0, value_noise(x / 9 + 5.3, y / 5 + 2.1, seed) - 0.52) if min(w, h) >= 40 else 0.0
        if y < cy:
            return 5.0 - patch - 2.0 * math.hypot(across + 0.05, (y - cy) / ry) ** 2.5
        rim = cy + 0.55 * ry * math.sqrt(max(0.0, 1 - across ** 2))
        if y < rim:
            return 5.0 - patch - 1.7 * max(abs(across) ** 2.5, ((y - cy) / (rim - cy)) ** 2)
        return max(0.7, 3.2 - 4.0 * (y - rim) / (bottom - rim) - 0.6 * across)
    return weave(mask, light, blade, seed=seed, sway=sway, fray=0.75, flow=lambda x, y: (x - cx) / (0.55 * rx),
                 stretch=lambda x, y: 1 if y > cy + 0.2 * ry else 0)


def _dome(w, h, seed, *, square=2.0, floor=1.0, wild=1.0):
    """Rounded mass with a gently irregular border."""
    cx, cy, rx, ry = w / 2, h / 2, w / 2 - 1.5, h / 2 - 1.5
    mask = set()
    for x, y in _box(w, h):
        dx, dy = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
        turn = math.atan2(dy, dx)
        reach = 1 - wild * (0.05 * (1 + math.sin(3 * turn + 6 * _hash(1, 2, seed))) - 0.04 * (1 + math.sin(5 * turn + 6 * _hash(2, 2, seed))))
        if abs(dx) ** square + abs(dy) ** square < reach ** square and dy < floor:
            mask.add((x, y))
    return mask


def _ball(op, w, h, blade, seed, sway) -> Tones:
    mask = _dome(w, h, seed, wild=0.3)
    near = light_by_share({(x, y): -math.hypot((x - 0.34 * w) / w, (y - 0.28 * h) / h) for x, y in mask})
    shape = clumps if blade.round else weave
    extra = {"glow": min(w, h) >= 40} if blade.round else {"flow": lambda x, y: 2.4 * (x - w / 2) / w}
    return shape(mask, near, blade, seed=seed, sway=sway, fray=0.5, **extra)


def _bush(op, w, h, blade, seed, sway) -> Tones:
    """Clusters of leaves: lit crown, dark heart, a flat foot on the ground."""
    if min(w, h) < 40:
        mask = _dome(w, h, seed, square=2.2, floor=0.96)
        local = None
    else:  # room for several masses, each with its own light
        spread = [(-0.50, 0.30, 0.46), (0.50, 0.34, 0.44), (-0.20, -0.38, 0.52), (0.36, -0.22, 0.46), (0.02, 0.36, 0.50)]
        puffs = [((0.5 + 0.5 * (a + 0.12 * (_hash(k, 1, seed) - 0.5))) * w, (0.5 + 0.5 * (b + 0.12 * (_hash(k, 2, seed) - 0.5))) * h,
                  0.5 * r * w * (0.92 + 0.12 * _hash(k, 3, seed)), 0.5 * r * h * 1.12) for k, (a, b, r) in enumerate(spread)]
        mask, local = puff_mass(puffs, floor=h - 2)
        mask = {(x, y) for x, y in mask if 1 <= x < w - 1 and 1 <= y}

    def light(x, y):
        whole = (3.6 if local else 3.9) - 4.1 * (y / h - 0.06) - 0.55 * (2 * x / w - 1)
        return max(0.8, whole + (local(x, y) if local else 0))
    if blade.round:
        return clumps(mask, light, blade, seed=seed, sway=sway, glow=bool(local))
    return weave(mask, light, blade, seed=seed, sway=sway, fray=0.6, flow=lambda x, y: 2.4 * (x - w / 2) / w)


def _tuft(op, w, h, blade, seed, sway) -> Tones:
    """Standing blades that fan out from one root: dark ones behind, short lit ones in front.

    Few broad blades that end in a point read at 16px; many thin ones turn into wire.
    """
    foot, thick = h - 1, 1.5 + w / 18
    out: Tones = {}
    for layer, (tall, spread, count) in enumerate(((1.0, 1.0, 4), (0.76, 1.2, 4), (0.5, 0.9, 3))):
        count = max(3, count - (w < 20))
        for k in sorted(range(count), key=lambda k: -abs(2 * k + 1 - count)):  # the middle blades stand in front
            side = 2 * (k + 0.5) / count - 1
            code = k * 7 + layer
            length = (h - 1) * tall * (1 - 0.40 * side * side) * (0.74 + 0.26 * _hash(code, 3, seed))
            root = w / 2 + side * w * 0.20
            bend = (side * spread + 0.4 * (_hash(code, 4, seed) - 0.5)) * w * 0.34
            if sway is not None:
                bend += 0.08 * w * math.sin(math.tau * (sway + 0.1 * k))
            steps = max(3, round(length))
            lift = round(0.10 * h * side * side)
            for s in range(steps):
                t = s / (steps - 1)
                x, y = root + bend * t ** 1.8, foot - s - lift
                wide = max(1, round(thick * (1 - t ** 3) * (0.7 + 0.3 * min(1, 4 * t))))
                start = math.floor(x - wide / 2 + 0.5)
                for i in range(wide):
                    # One edge of a blade and its root turn away from the light.
                    dark = (t < 0.16) + (wide > 1 and i == wide - 1)
                    if 0 <= start + i < w and y >= 0:
                        out[start + i, y] = max(2, layer + 1) - (dark if wide > 1 else layer == 0)
    return out


_DRAW = {"tile": _tile, "fade": _fade, "edge": _edge, "island": _island, "bush": _bush, "ball": _ball, "tuft": _tuft}


def _choice(value: Any, options, field: str) -> str:
    text = ALIASES.get(value, value) if field == "kind" and isinstance(value, str) else value
    if text not in options:
        raise ValueError(f"greenery {field} must be one of {', '.join(options)}, not {value!r}")
    return text


def _number(op, field, default, low, high):
    value = op.get(field, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ValueError(f"greenery {field} must be a number between {low} and {high}, not {value!r}")
    return value


def _colors(op, palette) -> tuple[RGBA, ...]:
    raw = op.get("ramp")
    if raw is None:
        return foliage_ramp(parse_color(op.get("color", GREEN), palette), op.get("light", "warm"))
    if not isinstance(raw, (list, tuple)) or len(raw) < 4:
        raise ValueError("greenery ramp needs at least four colors, dark to light")
    return tuple(parse_color(raw[min(len(raw) - 1, round(k * (len(raw) - 1) / 4) if len(raw) > 4 else k)], palette) for k in range(5))


def _ground_shadow(canvas: Canvas, left: int, top: int, w: int, h: int, lift: int, color: RGBA) -> None:
    """A soft pool to the lower right, with a broken hem that echoes the leaves above."""
    before = canvas.mark_shadow, canvas.mark_no_outline
    canvas.mark_shadow = canvas.mark_no_outline = True
    cy, ry = h - lift - 1.5, lift + 1.0
    for x, y in _box(w, h):
        dent = 0.9 if (x // 3) % 3 == 1 else 0
        if ((x + 0.5 - w / 2 - 0.5) / (w / 2 - 0.5)) ** 2 + ((y + 0.5 - cy) / (ry - dent)) ** 2 < 1:
            canvas.set_pixel(left + x, top + y, ground_shadow_color(color))
    canvas.mark_shadow, canvas.mark_no_outline = before


def draw_greenery(canvas: Canvas, x: int, y: int, palette: dict[str, RGBA], op: dict[str, Any], frame: int = 0) -> None:
    kind = _choice(op.get("kind", "bush"), KINDS, "kind")
    dw, dh, usual = KINDS[kind]
    seamless = kind in SEAMLESS
    if not seamless:  # a finished sprite fills its canvas
        dw, dh = max(8, canvas.width - x), max(8, canvas.height - y)
    w, h = int(_number(op, "w", dw, 8, 512)), int(_number(op, "h", dh, 8, 512))
    leaf = _choice(op.get("leaf", usual), LEAVES, "leaf")
    size = 32 if seamless else max(24, min(w, h))  # neighboring tiles must share one blade size
    blade = blade_for(leaf, size, _number(op, "scale", 1, 0.5, 4))
    ramp = _colors(op, palette)
    if kind == "tile" and leaf == "grass" and "ramp" not in op:
        ramp = _floor_ramp(ramp)
    sway = (frame % FRAMES) / FRAMES if op.get("sway") else None
    lift = max(2, round(h / 11)) if kind == "bush" and op.get("shadow", True) else 0
    if lift:
        _ground_shadow(canvas, x, y, w, h, lift, parse_color(op.get("shadow_color", "#1c2a3a"), palette))
    # Leaves reach past their shape: the margin leaves room for them and for the outline.
    margin = 0 if seamless or kind == "tuft" else 1
    tones = _DRAW[kind](op, w - 2 * margin, h - lift - 2 * margin, blade, int(op.get("seed", 0)), sway)
    before = canvas.mark_no_outline
    # Tiles must meet edge to edge, and an outline would swallow the thin blades of a tuft.
    canvas.mark_no_outline = before or seamless or kind == "tuft"
    for (px, py), tone in tones.items():
        px, py = px + margin, py + margin
        if margin <= px < w - margin and margin <= py < h - margin and canvas.in_bounds(x + px, y + py):
            canvas.set_pixel(x + px, y + py, ramp[tone])
            # Borders grow from the shade under the leaf they touch, never from its lit tone.
            canvas.outline_sources[(y + py) * canvas.width + x + px] = (ramp[tone], ramp[max(0, tone - 1)])
    canvas.mark_no_outline = before
