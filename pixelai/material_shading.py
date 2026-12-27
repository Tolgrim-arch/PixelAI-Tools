"""How each material answers the light: bands of tone, worn edges, glints and surface marks.

``form_shading`` spreads one smooth run of tones over any solid, so steel, bread
and glass differ only in color. Here a material is a *sequence* of tones from
the far side of a form to the lit one, and the sequence does not have to rise:

* metal alternates light and dark, because it mirrors a sky and a horizon;
* gems, glass and liquids are dark under the glint and glow on the far side,
  where the light that crossed them comes out;
* stone, crystal and ingots are flat planes that meet in a bright worn edge;
* wood, leather, bread and cloth break the edge of every tone with their grain.

The module knows nothing about items or specs. Everything is counted from the
corner of the part, so a part can move between frames without crawling.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math

from pixelai.color import RGBA
from pixelai.organic import _hash2d as _hash
from pixelai.organic import value_noise
from pixelai.tone_ramp import COOL_HUE, LEVELS, LIGHTS, WARM_HUE, _tinted, lit_levels, to_oklch

# Tones past the six of the ramp. Each one stands in for a plain tone when a mark or a shadow falls on it.
BOUNCE, GLOW, PATINA, VEIN, VEIN_CORE = range(LEVELS, LEVELS + 5)
PLAIN = {BOUNCE: 1, GLOW: 3, PATINA: 2, VEIN: 3, VEIN_CORE: 4}
_NEAR = ((1, 0), (-1, 0), (0, 1), (0, -1))
_LIGHT = (-0.5, -0.866)


@dataclass(frozen=True)
class Material:
    """``body`` and ``plane`` list (tone, share of the area) from the far side to the lit one."""

    body: tuple
    plane: tuple
    form: str = "round"
    dark: tuple = (0.46, 0.71)  # lightness kept by deep shadow and shadow
    lit: tuple = (0.24, 0.52, 0.88)  # way to white covered by light, highlight and glint
    chroma: tuple = (0.85, 1.0, 1.0, 0.8, 0.3)  # color kept by the two shadows and the three lights
    rough: float = 0.2  # how much the grain breaks the edge of each tone
    grain: tuple = (3.0, 3.0)  # size of that grain along and across the part, in pixels of a 32px sprite
    rim: float = 0.3  # share of the lit edge that is worn bright
    bounce: float = 0.4  # share of the far edge that catches reflected light
    glint: int = 0  # wet or polished spots
    marks: str = ""
    lean: float = 0.85  # pull of the light over the dome; mirrors and clear bodies need more or their bands close into rings
    patina: float = 0.0  # share of the middle tones that takes a second hue


_SOFT = ((0, 0.08), (1, 0.24), (2, 0.40), (3, 0.21), (4, 0.07))
_CLEAR = ((GLOW, 0.13), (3, 0.12), (2, 0.28), (1, 0.24), (0, 0.05), (2, 0.09), (3, 0.09))
_CUT = ((GLOW, 0.22), (2, 0.40), (1, 0.20), (3, 0.18))
_PLATE = ((1, 0.08), (2, 0.74), (3, 0.18))
MATERIALS = {
    "metal": Material(
        ((BOUNCE, 0.06), (0, 0.09), (1, 0.20), (2, 0.23), (3, 0.16), (2, 0.07), (4, 0.11), (5, 0.04), (3, 0.04)),
        ((1, 0.12), (2, 0.46), (3, 0.12), (2, 0.14), (3, 0.16)),
        dark=(0.38, 0.66), lit=(0.32, 0.66, 0.96), rough=0.05, grain=(6, 3), rim=0.75, bounce=0.7, lean=2.0),
    "glass": Material(
        ((2, 0.30), (3, 0.30), (2, 0.15), (3, 0.15), (4, 0.10)), ((2, 0.4), (3, 0.25), (2, 0.15), (4, 0.2)),
        dark=(0.52, 0.76), lit=(0.34, 0.66, 0.97), rough=0.08, rim=0.9, bounce=0.8, glint=2, lean=2.0),
    "liquid": Material(
        ((GLOW, 0.20), (2, 0.30), (1, 0.34), (0, 0.16)), ((GLOW, 0.20), (2, 0.35), (1, 0.45)),
        dark=(0.50, 0.74), chroma=(1.0, 1.05, 1.05, 0.9, 0.4), rough=0.12, rim=0, bounce=0, marks="bubbles", lean=2.5),
    "gem": Material(
        _CLEAR, _CUT, dark=(0.42, 0.70), lit=(0.28, 0.60, 0.97), chroma=(1.0, 1.05, 1.05, 0.85, 0.2),
        rough=0.06, rim=0.5, bounce=0.5, glint=2, lean=2.0),
    "crystal": Material(
        _CLEAR, _CUT, form="shard", dark=(0.44, 0.71), lit=(0.28, 0.62, 0.97), chroma=(1.0, 1.05, 1.05, 0.8, 0.2),
        rough=0.06, rim=0.5, bounce=0.4, lean=2.0),
    "wood": Material(
        ((BOUNCE, 0.05), (0, 0.07), (1, 0.21), (2, 0.38), (3, 0.22), (4, 0.07)), _PLATE,
        rough=0.22, grain=(9, 1.6), rim=0.45, marks="grain"),
    "stone": Material(
        ((0, 0.12), (1, 0.26), (2, 0.32), (3, 0.22), (4, 0.08)), _PLATE, form="facets",
        rough=0.12, rim=0.55, bounce=0.25, marks="chips", patina=0.04),
    "leather": Material(_SOFT, _PLATE, rough=0.30, grain=(4, 3), rim=0.55, marks="scuffs"),
    "cloth": Material(
        ((0, 0.07), (1, 0.26), (2, 0.42), (3, 0.25)), _PLATE, dark=(0.50, 0.73), lit=(0.20, 0.42, 0.7),
        rough=0.30, grain=(8, 2.4), rim=0.15, bounce=0.25),
    "paper": Material(
        ((1, 0.12), (2, 0.50), (3, 0.38)), ((1, 0.06), (2, 0.54), (3, 0.40)), dark=(0.68, 0.85), lit=(0.45, 0.7, 0.9),
        chroma=(1.5, 1.3, 0.8, 0.6, 0.3), rough=0.12, grain=(10, 3), rim=0.2, bounce=0),
    "fruit": Material(
        ((BOUNCE, 0.04), (0, 0.10), (1, 0.21), (2, 0.36), (3, 0.20), (4, 0.09)), _PLATE,
        dark=(0.45, 0.71), chroma=(0.95, 1.05, 1.0, 0.85, 0.2), rough=0.20, grain=(3, 5), rim=0.1, bounce=0.6, glint=2),
    "baked": Material(
        ((0, 0.07), (1, 0.22), (2, 0.37), (3, 0.25), (4, 0.09)), _PLATE, chroma=(1.0, 1.1, 1.0, 0.85, 0.5),
        dark=(0.50, 0.74), rough=0.28, rim=0.15, marks="pores"),
    "meat": Material(
        ((BOUNCE, 0.05), (0, 0.08), (1, 0.23), (2, 0.36), (3, 0.18), (4, 0.10)), _PLATE,
        chroma=(1.0, 1.1, 1.0, 0.85, 0.3), rough=0.38, grain=(5, 2.5), rim=0.2, glint=1),
    "bone": Material(
        ((0, 0.06), (1, 0.20), (2, 0.34), (3, 0.28), (4, 0.12)), _PLATE, dark=(0.52, 0.76), lit=(0.4, 0.7, 0.92),
        chroma=(1.3, 1.2, 0.8, 0.6, 0.3), rough=0.18, rim=0.3),
}
ALIASES = {
    "steel": "metal", "iron": "metal", "silver": "metal", "gold": "metal", "copper": "metal", "bronze": "metal", "brass": "metal",
    "water": "liquid", "potion": "liquid", "honey": "liquid", "jewel": "gem", "ruby": "gem", "pearl": "gem", "ice": "crystal",
    "quartz": "crystal", "rock": "stone", "ore": "stone", "coal": "stone", "fabric": "cloth", "wool": "cloth", "silk": "cloth",
    "parchment": "paper", "vegetable": "fruit", "berry": "fruit", "bread": "baked", "crust": "baked", "cheese": "baked",
    "flesh": "meat", "ivory": "bone", "horn": "bone", "shell": "bone", "ceramic": "bone",
}


def material_named(name: str) -> Material:
    found = MATERIALS.get(ALIASES.get(name, name)) if isinstance(name, str) else None
    if found is None:
        raise ValueError(f"material must be one of {', '.join(MATERIALS)} (also {', '.join(ALIASES)}), not {name!r}")
    return found


@lru_cache(maxsize=512)
def surface_ramp(base: RGBA, light: str, material: str, vein: RGBA | None = None) -> tuple[RGBA, ...]:
    """Six tones, then bounce, glow, patina and vein. Shadows change hue and keep their color instead of graying."""
    if light not in LIGHTS:
        raise ValueError(f"Unknown light {light!r}. Choose from {LIGHTS}")
    own = material_named(material)
    lit, dark = {"warm": (WARM_HUE, COOL_HUE), "cool": (COOL_HUE - 60, 30.0), "neutral": (None, None)}[light]
    level, chroma, hue = to_oklch(base)
    room = 1 - level
    c, lights = own.chroma, lit_levels(level, *own.lit)
    seam = vein or base
    seam_level, seam_chroma, seam_hue = to_oklch(seam)
    warm = 45.0 if light != "cool" else 250.0
    return (
        _tinted(level * own.dark[0], chroma * c[0], hue, dark, 42),
        _tinted(level * own.dark[1], chroma * c[1], hue, dark, 21),
        (*base[:3], 255),
        _tinted(lights[0], chroma * c[2], hue, lit, 8),
        _tinted(lights[1], chroma * c[3], hue, lit, 18),
        _tinted(lights[2], chroma * c[4], hue, lit, 30),
        _tinted(level * 0.80, max(chroma * 0.72, 0.045), hue, dark, 38),
        _tinted(level + room * 0.34, chroma * 1.12, hue, lit, 15),
        _tinted(level * 0.88, max(chroma * 0.8, 0.012), hue if chroma > 0.05 else warm, warm if light != "neutral" else None, 24),
        (*seam[:3], 255),
        _tinted(seam_level + (1 - seam_level) * 0.6, seam_chroma * 0.8, seam_hue, lit, 20),
    )


def stretched(tones: tuple[RGBA, ...], veins: tuple[RGBA, ...] | None = None) -> tuple[RGBA, ...]:
    """Five tones chosen by hand, in the places of ``surface_ramp``: no color is added to them."""
    six = (*tones, tones[-1])
    return (*six, *(six[PLAIN[place]] for place in (BOUNCE, GLOW, PATINA)), *(veins[VEIN:] if veins else (six[3], six[4])))


def shift(level: int, by: int) -> int:
    """Move a tone up or down; special tones first turn into the plain one they stand for."""
    return max(0, min(LEVELS - 1, PLAIN.get(level, level) + by)) if by else level


class _Noise:
    """Grain in the part's own frame: ``along`` follows the axis and ``across`` crosses it."""

    def __init__(self, mask, direction, grain, size, seed):
        self.left, self.top = min(x for x, _ in mask), min(y for _, y in mask)
        self.ux, self.uy = direction
        zoom = math.sqrt(size / 32)
        self.along, self.across, self.seed = grain[0] * zoom, grain[1] * zoom, seed

    def frame(self, x, y):
        x, y = x - self.left + 0.5, y - self.top + 0.5
        return x * self.ux + y * self.uy, y * self.ux - x * self.uy

    def __call__(self, x, y):
        u, v = self.frame(x, y)
        return 2 * value_noise(u / self.along + 40, v / self.across + 40, self.seed) - 1

    def dots(self, x, y, salt):
        return _hash(x - self.left, y - self.top, self.seed + salt)

    def runs(self, x, y, salt, length=3.0):
        """Slow noise that switches worn edges on and off in runs, never pixel by pixel."""
        return value_noise((x - self.left) / length + 9, (y - self.top) / length + 9, self.seed + salt)


def _bands(values, bands):
    """Hand out the tones of a sequence by area. Equal values stay together, so a facet keeps one tone."""
    order = sorted(values.items(), key=lambda item: (round(item[1], 4), item[0]))
    scale = len(order) / sum(share for _, share in bands)
    limits, total = [], 0.0
    for tone, share in bands:
        total += share * scale
        limits.append((total, tone))
    out, start = {}, 0
    while start < len(order):
        end = start
        while end < len(order) and round(order[end][1], 4) == round(order[start][1], 4):
            end += 1
        middle = (start + end) / 2
        tone = next((tone for limit, tone in limits if middle <= limit + 1e-6), bands[-1][0])
        out.update((key, tone) for key, _ in order[start:end])
        start = end
    return out


def _simple(bands):
    """Three to five rising tones for parts too small to show a reflection."""
    shares = [0.0] * LEVELS
    for tone, share in bands:
        shares[PLAIN.get(tone, tone)] += share
    return ((1, shares[0] + shares[1]), (2, shares[2]), (3, shares[3]), (4, shares[4] + shares[5]))


def _clean(levels, keep=()):
    """Absorb lone pixels, so grain leaves clusters and not sand."""
    for _ in range(2):
        before = dict(levels)
        for (x, y), tone in before.items():
            near = [before[x + dx, y + dy] for dx, dy in _NEAR if (x + dx, y + dy) in before]
            if (x, y) not in keep and len(near) >= 3 and tone not in near:
                levels[x, y] = max(sorted(set(near)), key=near.count)
    return levels


def _cells(mask, seed, scale):
    """Split a silhouette into a few straight-sided planes."""
    pitch = max(3.6, math.sqrt(len(mask)) / 2.7) * scale
    left, top = min(x for x, _ in mask), min(y for _, y in mask)
    wide, high = max(x for x, _ in mask) - left + 1, max(y for _, y in mask) - top + 1
    points = []
    for row in range(-1, int(high / pitch) + 2):
        for column in range(-1, int(wide / pitch) + 2):
            points.append(((column + 0.5 * (row % 2) + 0.15 + 0.7 * _hash(column, row, seed)) * pitch,
                           (row + 0.15 + 0.7 * _hash(column, row, seed + 5)) * pitch))
    out = {}
    for x, y in mask:
        px, py = x - left + 0.5, y - top + 0.5
        out[x, y] = min(range(len(points)), key=lambda k: (points[k][0] - px) ** 2 + (points[k][1] - py) ** 2)
    return out


def facet_tones(mask, values, bands, noise, own, seed, scale=1.0, vein=False):
    """Planes that take one tone each and meet in a worn edge, or in a glowing crack with ``vein``."""
    cells = _cells(mask, seed, scale)
    groups: dict[int, list] = {}
    for key, cell in cells.items():
        groups.setdefault(cell, []).append(key)
    spread = (max(values.values()) - min(values.values())) or 1.0
    flat = {}
    for cell, keys in groups.items():
        mean = sum(values[key] for key in keys) / len(keys) + 0.22 * spread * (_hash(cell, 3, seed) - 0.5)
        flat.update(dict.fromkeys(keys, mean + cell * 1e-3))
    levels = _bands(flat, bands)
    tops = dict(levels)
    crack = (1, 2) if noise.across > 1.2 * own.grain[1] else (1,)  # a crack keeps its weight on a big sprite
    for x, y in mask:
        here = tops[x, y]
        after = [k for k in ((x + 1, y), (x, y + 1)) if k in cells and cells[k] != cells[x, y]]
        if vein:
            if any(k in cells and cells[k] != cells[x, y] for d in crack for k in ((x + d, y), (x, y + d))) and noise.runs(x, y, 61, 4.0) > 0.36:
                levels[x, y] = VEIN_CORE if noise.runs(x, y, 62, 2.5) > 0.62 else VEIN
            continue
        best = max((PLAIN.get(tops[k], tops[k]) for k in after), default=9)
        # Only the lighter plane shows its edge; lines on every seam would read as a net.
        if PLAIN.get(here, here) >= best and noise.runs(x, y, 31) > 0.62 - 0.5 * own.rim:
            levels[x, y] = min(5 if own.lit[2] > 0.9 else 4, PLAIN.get(here, here) + 1)
        elif any(k in cells and cells[k] != cells[x, y] and PLAIN.get(tops[k], tops[k]) > PLAIN.get(here, here)
                 for k in ((x - 1, y), (x, y - 1))) and noise.runs(x, y, 32) > 0.66:
            levels[x, y] = shift(here, -1)
    return levels


def _shard(mask, side, along, noise, clear):
    """A cut column: lit, middle and dark plane, a sharp bright edge and a tip full of light."""
    low, high = min(along.values()), max(along.values())
    levels = {}
    for (x, y), t in side.items():
        end = (along[x, y] - low) / max(high - low, 1e-6)
        tone = 3 if t > 0.30 else 2 if t > -0.30 else 1
        if t <= -0.30 and end < 0.45:
            tone = 0 if noise.runs(x, y, 11) > 0.35 else 1
        elif end > 0.72 and tone > 1:
            tone += 1
        elif clear and -0.30 < t <= 0.30 and 0.15 < end < 0.45:
            tone = GLOW
        levels[x, y] = tone
    for (x, y), t in side.items():
        if t > 0.30 and any((x + dx, y + dy) in side and side[x + dx, y + dy] <= 0.30 for dx, dy in _NEAR):
            if noise.runs(x, y, 12) > 0.30:
                levels[x, y] = 5 if along[x, y] > low + 0.4 * (high - low) else 4
    return levels


def _blade(mask, side, noise, polished):
    """Two planes and an edge that catches the light along the cutting side."""
    levels = {}
    for (x, y), t in side.items():
        u, v = noise.frame(x, y)
        sheen = polished and value_noise((u + 0.8 * v) / (0.9 * noise.along) + 5, 7.5, noise.seed) > 0.60
        levels[x, y] = (4 if sheen else 3) if t > 0 else (2 if sheen else 1)
    for (x, y), t in side.items():
        if t > 0 and any((x + dx, y + dy) not in mask for dx, dy in _NEAR):
            levels[x, y] = 5 if polished and noise.runs(x, y, 13) > 0.28 else 4
        elif t <= 0 and any((x + dx, y + dy) not in mask for dx, dy in _NEAR) and polished and noise.runs(x, y, 14, 5) > 0.5:
            levels[x, y] = BOUNCE
    return levels


def _wear(mask, levels, noise, own, fixed):
    """Bright worn edge toward the light, reflected light on the far one."""
    for x, y in mask:
        if (x, y) in fixed:
            continue
        lit = (x, y - 1) not in mask or (x - 1, y) not in mask
        far = (x, y + 1) not in mask or (x + 1, y) not in mask
        if lit and not far and own.rim and noise.runs(x, y, 21) > 0.80 - 0.62 * own.rim:
            levels[x, y] = min(4, max(3, shift(levels[x, y], 1)))
        elif far and not lit and own.bounce and noise.runs(x, y, 22, 4.0) > 0.80 - 0.62 * own.bounce:
            if PLAIN.get(levels[x, y], levels[x, y]) <= 1:
                levels[x, y] = BOUNCE


def _spot(mask, levels, size, count):
    """The mirrored window of a wet or polished form: a compact spot, never a stripe."""
    left, right = min(x for x, _ in mask), max(x for x, _ in mask) + 1
    top, bottom = min(y for _, y in mask), max(y for _, y in mask) + 1
    small = min(right - left, bottom - top)
    if small < 5:
        return set()
    cx, cy = left + (right - left) * 0.34, top + (bottom - top) * 0.29
    room = {k for k in mask if all((k[0] + dx, k[1] + dy) in mask for dx in (-1, 0, 1) for dy in (-1, 0, 1))}
    if not room:
        return set()
    ax, ay = min(sorted(room), key=lambda k: (k[0] + 0.5 - cx) ** 2 + (k[1] + 0.5 - cy) ** 2)
    wide = max(1, round(small / 9))
    high = max(1, round(small / 11))
    spot = {(ax + i, ay + j) for i in range(wide) for j in range(high)}
    if wide >= 3 and high >= 3:
        spot -= {(ax, ay), (ax + wide - 1, ay + high - 1), (ax + wide - 1, ay), (ax, ay + high - 1)}
    halo = {(x + dx, y + dy) for x, y in spot for dx, dy in _NEAR} - spot
    spot &= mask
    for key in halo & mask:
        if (key[0] - ax) + (key[1] - ay) >= 0:
            levels[key] = max(3, PLAIN.get(levels[key], levels[key]))
    if count > 1 and small >= 12:
        spot |= {(ax + wide + 1, ay + high)} & mask
    levels.update(dict.fromkeys(spot, 5))
    return spot


def _mark(mask, levels, noise, kind, size):
    """Small things a painter adds last. They come in twos and threes, never as an even pattern."""
    before = dict(levels)
    zoom = math.sqrt(size / 32)
    if kind == "grain":
        for x, y in mask:
            u, v = noise.frame(x, y)
            v += 1.1 * zoom * value_noise(u / (7 * zoom) + 3, 0.5, noise.seed)
            line, rest = divmod(v, 2.9 * zoom)
            here = value_noise(u / (4.5 * zoom) + 3, line * 7.3 + 60, noise.seed + 2)
            if rest < zoom and here > 0.42:
                levels[x, y] = shift(before[x, y], -1)
            elif zoom <= rest < 2 * zoom and here > 0.66:
                levels[x, y] = shift(before[x, y], 1)
    elif kind in ("chips", "pores"):
        rate = 0.030 if kind == "chips" else 0.035
        for x, y in sorted(mask):
            if noise.dots(x, y, 41) < rate / zoom and all((x + dx, y + dy) in mask for dx, dy in _NEAR):
                run = 2 if (x + 1, y) in mask else 1
                for k in range(run):
                    if (x + k, y) in mask:
                        levels[x + k, y] = shift(before[x + k, y], -1)
                if kind == "chips" and noise.dots(x, y, 42) > 0.4:
                    for k in range(run):  # the lower lip of a chip faces the light
                        if (x + k, y + 1) in mask:
                            levels[x + k, y + 1] = shift(before[x + k, y + 1], 1)
    elif kind == "scuffs":
        for x, y in sorted(mask):
            if noise.dots(x, y, 43) < 0.016 / zoom:
                for k in range(3 if noise.dots(x, y, 44) > 0.5 else 2):
                    if (x + k, y - k) in mask:
                        levels[x + k, y - k] = shift(before[x + k, y - k], 1)
    elif kind == "bubbles":
        for x, y in mask:
            if (x, y - 1) not in mask:
                levels[x, y] = 4 if noise.runs(x, y, 45) > 0.3 else 3
            elif (x, y - 2) not in mask:
                levels[x, y] = 3
            elif noise.dots(x, y, 46) < 0.030 / zoom and (x, y + 1) in mask:
                levels[x, y] = 4 if noise.dots(x, y, 47) > 0.5 else 3


def shade_surface(mask, size, material, form, *, values, side, along, direction, seed=0, scale=1.0, vein=False, tilt=0):
    """Tone of every pixel of one solid made of ``material``.

    ``values`` is the light on the form, ``side`` the position across its axis
    and ``along`` the position on it. ``tilt`` darkens or lightens a whole face.
    """
    own = material_named(material)
    small = size < 24 or len(mask) < 26
    noise = _Noise(mask, direction, own.grain, size, seed)
    flat = form in ("bevel", "flat", "face")
    bands = own.plane if flat else own.body
    fixed = set()
    if form == "facets" and not (small and len(mask) < 60):
        levels = facet_tones(mask, values, bands, noise, own, seed, scale, vein)
        fixed = {key for key, tone in levels.items() if tone in (VEIN, VEIN_CORE)}
    elif form == "shard":
        levels = _shard(mask, side, along, noise, (GLOW in dict(own.body)))
    elif form == "ridge":
        levels = _blade(mask, side, noise, own.lit[2] > 0.9)
    else:
        spread = (max(values.values()) - min(values.values())) / 2 or 1.0
        rough = 0.0 if small else own.rough * (2.0 if flat else 1.0)
        rise = -1 if form == "face" and tilt <= 0 else 1  # walls darken toward the lit top they meet, so the corner reads
        rippled = {key: rise * value + spread * rough * noise(*key) for key, value in values.items()}
        levels = _clean(_bands(rippled, _simple(bands) if small else bands))
    if tilt:
        floor = 1 if tilt == -1 else 0  # a wall in shade is one quiet tone; ink in it would read as a hole
        levels = {key: max(floor, shift(tone, tilt)) if tone < LEVELS else tone for key, tone in levels.items()}
    if small:
        if own.glint and len(mask) >= 12:
            _spot(mask, levels, size, 1)
        return levels
    if own.patina:
        for x, y in mask:
            if levels[x, y] in (1, 2) and (x, y) not in fixed and noise.runs(x, y, 51, 3.4) > 0.86 - 1.2 * own.patina:
                levels[x, y] = PATINA
    if own.marks:
        _mark(mask - fixed, levels, noise, own.marks, size)
    if form not in ("face", "ridge", "flat"):
        _wear(mask, levels, noise, own, fixed)
    if own.glint and form in ("round", "cylinder"):
        _spot(mask, levels, size, own.glint)
    return levels


def settle(levels, smallest=4):
    """Give crumbs of tone to the area around them. At 32px and below, grain made of single pixels reads as dirt."""
    left = {key for key, tone in levels.items() if tone not in (LEVELS - 1, VEIN, VEIN_CORE)}
    crumbs = []
    while left:
        stack, area = [left.pop()], []
        while stack:
            x, y = stack.pop()
            area.append((x, y))
            for dx, dy in _NEAR:
                key = (x + dx, y + dy)
                if key in left and levels[key] == levels[area[0]]:
                    left.discard(key)
                    stack.append(key)
        if len(area) < smallest:
            crumbs.append(sorted(area))
    for area in sorted(crumbs, key=lambda one: (len(one), one)):
        own = set(area)
        around = [levels[key] for x, y in area for dx, dy in _NEAR
                  if (key := (x + dx, y + dy)) in levels and key not in own and levels[key] < LEVELS - 1]
        if around:
            levels.update(dict.fromkeys(area, max(sorted(set(around)), key=around.count)))
    return levels


def worn_seams(faces, levels, material, size, seed=0):
    """Bright line where the planes of one solid meet: the detail that turns three flat tones into a block."""
    own = material_named(material)
    if not own.rim or size < 16:
        return
    owner = {key: k for k, mask in enumerate(faces) for key in mask}
    noise = _Noise(owner, (1.0, 0.0), own.grain, size, seed)
    before = dict(levels)
    for x, y in owner:
        after = {(x + 1, y), (x, y + 1)} & owner.keys()
        joined = [k for k in after if owner[k] != owner[x, y]]
        if joined and noise.runs(x, y, 71) > 0.66 - 0.62 * own.rim:
            top = max(PLAIN.get(before[k], before[k]) for k in (*joined, (x, y)))
            cap = 5 if own.lit[2] > 0.9 and noise.runs(x, y, 74) > 0.55 else 4
            levels[x, y] = min(cap, max(3, top + (2 if own.rim > 0.4 else 1)))
    lit = {key for key in owner if (key[0], key[1] - 1) not in owner or (key[0] - 1, key[1]) not in owner}
    for x, y in lit:
        if noise.runs(x, y, 72) > 0.80 - 0.62 * own.rim:
            levels[x, y] = min(4, shift(levels[x, y], 1))
    for x, y in owner:
        if own.bounce and ((x + 1, y) not in owner or (x, y + 1) not in owner) and (x, y) not in lit:
            if PLAIN.get(levels[x, y], levels[x, y]) <= 1 and noise.runs(x, y, 73, 4.0) > 0.80 - 0.62 * own.bounce:
                levels[x, y] = BOUNCE
