"""Surface textures as whole tone steps on top of a shaded form.

A texture never adds colors: it moves pixels along the material's own ramp, so
light, shadow and palette stay those of the form. Everything is laid out from
the part's own box, which keeps blocks whole at the edges and lets a part move
between frames without its texture crawling.

Idea and several rules (tone steps, patches of similar blocks, joints that
vanish on small cells) come from pixelcore by Shikhar, MIT. See
THIRD_PARTY_NOTICES.md.
"""

from __future__ import annotations

import math
from typing import Any

from pixelai.organic import _hash2d as _hash
from pixelai.organic import value_noise

# Cell along and across the rows, in pixels of a 32px sprite.
TEXTURES = {
    "brick": (7, 4), "stone": (7, 6), "planks": (18, 5), "shingles": (6, 4), "weave": (6, 3),
    "scales": (6, 4), "bark": (9, 4), "fur": (3, 3), "leaves": (6, 6),
}
ALIASES = {
    "bricks": "brick", "rock": "stone", "cobble": "stone", "masonry": "stone", "wood": "planks", "boards": "planks",
    "roof": "shingles", "tiles": "shingles", "wicker": "weave", "basket": "weave", "trunk": "bark", "hair": "fur",
    "foliage": "leaves",
}
FIELDS = {"kind", "scale", "angle", "seed"}
MIN_SIZE = 24  # smaller sprites have no room for joints between blocks
_NEAR = ((1, 0), (-1, 0), (0, 1), (0, -1))
_AROUND = (*_NEAR, (1, 1), (1, -1), (-1, 1), (-1, -1))


def check_texture(texture: Any) -> dict[str, Any]:
    """Normalize ``"brick"`` or ``{"kind": "brick", "scale": 1.5}``; errors name the fix."""
    options = dict(texture) if isinstance(texture, dict) else {"kind": texture}
    kind = options.get("kind")
    kind = options["kind"] = ALIASES.get(kind, kind) if isinstance(kind, str) else None
    if kind not in TEXTURES:
        got = texture.get("kind") if isinstance(texture, dict) else texture
        raise ValueError(f"texture must be one of {', '.join(TEXTURES)}, not {got!r}")
    unknown = sorted(set(options) - FIELDS)
    if unknown:
        raise ValueError(f"texture has unknown field {', '.join(unknown)}; use {', '.join(sorted(FIELDS))}")
    for field, default in (("scale", 1), ("angle", 0), ("seed", 0)):
        value = options.get(field, default)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"texture {field} must be a number")
    if not 0.5 <= options.get("scale", 1) <= 4:
        raise ValueError("texture scale must be between 0.5 and 4")
    return options


class _Surface:
    """Whole-pixel coordinates (u along the rows, v across them) counted from the part's own corner."""

    def __init__(self, levels, angle):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        spun = {(x, y): ((x + 0.5) * c + (y + 0.5) * s, (y + 0.5) * c - (x + 0.5) * s) for x, y in levels}
        left, top = min(u for u, _ in spun.values()), min(v for _, v in spun.values())
        self.at = {key: (math.floor(u - left + 1e-6), math.floor(v - top + 1e-6)) for key, (u, v) in spun.items()}
        self.w = max(u for u, _ in self.at.values()) + 1
        self.h = max(v for _, v in self.at.values()) + 1


def _cuts(length, cell, jitter=0.0, seed=0, row=0, shift=0.0):
    """Block edges along a run: near ``cell`` apart, never leaving a sliver at either end."""
    edges, at = [0], shift * cell or cell
    while at < length:
        edge = round(at + (_hash(len(edges), row, seed) - 0.5) * 2 * jitter * cell)
        if min(edge - edges[-1], length - edge) >= max(3, 0.45 * cell):
            edges.append(edge)
        at += cell
    return [*edges, length]


def _even(length, cell):
    """Edges of equal rows that fill the length exactly."""
    count = max(1, round(length / cell))
    return [round(length * k / count) for k in range(count + 1)]


def _drift(cu, cv, cell, seed, up=0.30, down=0.08):
    """Neighboring blocks share a tone, so a wall reads as weathered and not as a checkerboard."""
    value = value_noise(cu / (cell * 2.2) + 7.3, cv / (cell * 1.3) + 3.1, seed + 61)
    return 1 if value > 1 - up else -1 if value < down else 0


def _blocks(surface, cw, ch, seed, *, stone):
    """Steps for brick and stone, from a list of rectangles."""
    rows = _even(surface.h, ch)
    step = {}
    for row, (top, bottom) in enumerate(zip(rows, rows[1:])):
        shift = 0.35 + 0.65 * _hash(row, 5, seed) if stone else (0.5 if row % 2 else 0)
        edges = _cuts(surface.w, cw, 0.3 if stone else 0, seed + 1, row, shift)
        for left, right in zip(edges, edges[1:]):
            tone = _drift((left + right) / 2, (top + bottom) / 2, cw, seed)
            for v in range(top, bottom):
                for u in range(left, right):
                    joint = (v == bottom - 1 and bottom < surface.h) or (u == right - 1 and right < surface.w)
                    # Cut corners turn a ruled grid into separate stones.
                    corner = (stone and right - left >= 6 and bottom - top >= 5
                              and (u == left > 0 or u == right - 2 < surface.w - 2)
                              and (v == top > 0 or v == bottom - 2 < surface.h - 2))
                    # A joint stays one step under its block, or dark blocks would merge into a hole.
                    step[u, v] = min(tone, 0) - 1 if joint or corner else tone
    return step


def _planks(surface, cw, ch, seed):
    rows = _even(surface.h, ch)
    step = {}
    for row, (top, bottom) in enumerate(zip(rows, rows[1:])):
        edges = [0, surface.w]
        if surface.w >= 1.5 * cw:
            edges = _cuts(surface.w, cw, 0.25, seed + 2, row, 0.3 + 0.7 * ((row * 0.38 + _hash(1, 1, seed)) % 1))
        for index, (left, right) in enumerate(zip(edges, edges[1:])):
            tone = _drift(left * 0.5, row * ch * 2.0, ch, seed + index)
            grain = top + 1 + int(_hash(index, row, seed + 3) * max(1, bottom - top - 3))
            start = left + 2 + int(_hash(index, row, seed + 4) * max(1, (right - left) * 0.5))
            length = 3 + int(_hash(index, row, seed + 5) * ch)
            veined = bottom - top >= 5 and _hash(index, row, seed + 6) < 0.6
            for v in range(top, bottom):
                for u in range(left, right):
                    joint = (v == bottom - 1 and bottom < surface.h) or (u == right - 1 and right < surface.w)
                    vein = veined and v == grain and start <= u < min(start + length, right - 2)
                    step[u, v] = min(tone, 0) - 1 if joint else tone - 1 if vein else tone
    return step


def _shingles(surface, cw, ch, seed):
    """Overlapping courses: each one throws a line of shade and is split by short staggered notches."""
    rows = _even(surface.h, ch)
    step = {}
    for row, (top, bottom) in enumerate(zip(rows, rows[1:])):
        edges = _cuts(surface.w, cw, 0.12, seed + 1, row, 0.5 if row % 2 else 0)
        for left, right in zip(edges, edges[1:]):
            tone = max(0, _drift((left + right) / 2, (top + bottom) / 2, cw, seed, 0.28, 0))
            for v in range(top, bottom):
                for u in range(left, right):
                    lip = v == bottom - 1 and bottom < surface.h
                    notch = u == right - 1 and right < surface.w and v >= bottom - max(2, (bottom - top) // 2 + 1)
                    step[u, v] = -1 if lip or notch else tone
    return step


def _weave(surface, cw, ch, seed):
    """Strands that pass over and under upright stakes: rounded lengths with a dark gap where they dive."""
    rows = _even(surface.h, ch)
    gap = 2 if cw >= 6 else 1
    step = {}
    for row, (top, bottom) in enumerate(zip(rows, rows[1:])):
        for v in range(top, bottom):
            for u in range(surface.w):
                place = (u + (row % 2) * (cw // 2)) % cw - gap
                if place < 0:
                    step[u, v] = -1 if v < bottom - 1 or gap == 1 else 0
                elif v == bottom - 1 and bottom < surface.h:
                    step[u, v] = -1 if 0 < place < cw - gap - 1 else 0
                else:
                    step[u, v] = 1 if v == top and 0 < place < cw - gap - 1 else 0
    return step


def _scales(surface, cw, ch, seed):
    """Only the lower rim of each scale is drawn; the light itself hides the rest."""
    step = {}
    for v in range(surface.h):
        row, inner = divmod(v, ch)
        for u in range(surface.w):
            across = abs((u + (row % 2) * (cw / 2)) % cw + 0.5 - cw / 2) / (cw / 2)
            rim = round((ch - 1) * math.sqrt(max(0.0, 1 - across * across)))
            step[u, v] = -1 if inner == rim else 0
    return step


def _bark(surface, cw, ch, seed):
    """Long broken furrows, each with a lit lip on the side that faces the light."""
    step = {}
    for row in range(1, max(2, round(surface.h / ch))):
        at, u = row * surface.h / max(2, round(surface.h / ch)), -int(_hash(row, 1, seed) * cw)
        while u < surface.w:
            length = round(cw * (0.7 + _hash(u, row, seed + 2)))
            for k in range(length):
                v = round(at + 1.6 * (value_noise((u + k) / 7, row * 3.7, seed) - 0.5) * 2)
                step[u + k, v] = -1
                if 0 < k < length - 1:
                    step.setdefault((u + k, v + 1), 1 if _hash(u, row, seed + 3) > 0.45 else 0)
            u += length + 2 + int(_hash(u, row, seed + 4) * cw * 0.6)
    return step


def _tufts(surface, levels, cw, ch, seed):
    """Fur: the borders between tones break into hanging locks, and a few locks show in the flat middle."""
    tone = {place: levels[key] for key, place in surface.at.items()}
    out = {}
    for key, (u, v) in surface.at.items():
        lock = u // cw
        point = 1 - abs((u % cw) + 0.5 - cw / 2) / (cw / 2)
        reach = round(ch * (0.5 + 1.1 * _hash(lock, v // (ch * 4), seed)) * (0.35 + point))
        level = next((tone[u, v - k] for k in range(reach, -1, -1) if (u, v - k) in tone), levels[key])
        # Loose locks: short slanted ticks on a staggered lattice, about a third of its places filled.
        row, inner = divmod(v, ch * 2)
        col, side = divmod(u + (row % 2) * cw + inner // 2, cw * 2)
        if level in (2, 3) and side == 0 and inner < max(2, ch - 1) and _hash(col, row, seed + 7) < 0.34:
            level -= 1
        out[key] = level
    return out


def _leaves(surface, levels, cw, ch, seed):
    """Foliage: rounded clumps, one tone each; some of them shade the clump underneath."""
    clumps = []
    for row in range(-1, surface.h // ch + 2):
        for col in range(-1, surface.w // cw + 2):
            clumps.append(((col + (row % 2) * 0.5 + 0.5 + 0.7 * (_hash(col, row, seed) - 0.5)) * cw,
                           (row + 0.5 + 0.8 * (_hash(col, row, seed + 1) - 0.5)) * ch,
                           0.62 + 0.3 * _hash(col, row, seed + 2)))
    clumps.sort(key=lambda clump: clump[1])
    tone = {place: levels[key] for key, place in surface.at.items()}

    def owner(u, v):
        gaps = [math.hypot((u + 0.5 - cu) / cw, (v + 0.5 - cv) / ch) / r for cu, cv, r in clumps]
        over = next((k for k, gap in enumerate(gaps) if gap <= 1), None)  # upper clumps lie on top
        return min(range(len(gaps)), key=gaps.__getitem__) if over is None else over

    owners = {place: owner(*place) for place in tone}
    out = {}
    for key, (u, v) in surface.at.items():
        mine = owners[u, v]
        cu, cv, _ = clumps[mine]
        level = min(4, tone.get((round(cu - 0.5), round(cv - 0.5)), levels[key]))
        if level in (2, 3):  # clumps that lean toward the light or away from it
            level += 1 if _hash(mine, 5, seed) > 0.84 else -1 if _hash(mine, 5, seed) < 0.16 else 0
        rim = owners.get((u, v + 1), mine) > mine or owners.get((u + 1, v), mine) > mine
        out[key] = max(0, level - (1 if rim and _hash(mine, 3, seed) < 0.45 else 0))
    return out


def _clean(levels, plain):
    """A mark needs company: lone pixels read as dirt, so they return to the plain form."""
    for key, level in list(levels.items()):
        x, y = key
        if level != plain[key] and not any(levels.get((x + dx, y + dy)) == level for dx, dy in _AROUND):
            levels[key] = plain[key]
    return levels


def apply_texture(levels: dict, size: int, texture, *, angle: float = 0, plate: bool = False) -> dict:
    """Return new tone levels for one shaded solid.

    ``angle`` is the rotation already applied to the part; ``plate`` keeps the
    lit and shaded border of a beveled part unbroken.
    """
    options = check_texture(texture)
    if size < MIN_SIZE or not levels:
        return levels
    kind, seed = options["kind"], int(options.get("seed", 0))
    grow = math.sqrt(size / 32) * options.get("scale", 1)  # detail gets finer, relative to the sprite, as it grows
    along, across = TEXTURES[kind]
    cw, ch = max(2, round(along * grow)), max(2, round(across * grow))
    turn = angle + options.get("angle", 0) + (90 if kind in ("planks", "bark") else 0)
    surface = _Surface(levels, turn)
    if kind in ("fur", "leaves"):
        changed = (_tufts if kind == "fur" else _leaves)(surface, levels, cw, ch, seed)
        return _clean(changed, levels)
    if surface.h < 1.6 * ch or surface.w < 5:
        return levels
    if kind in ("brick", "stone"):
        step = _blocks(surface, cw, ch, seed, stone=kind == "stone")
    else:
        step = {"planks": _planks, "shingles": _shingles, "weave": _weave, "scales": _scales, "bark": _bark}[kind](surface, cw, ch, seed)
    out = {}
    for key, level in levels.items():
        x, y = key
        move = step.get(surface.at[key], 0)
        if plate and any((x + dx, y + dy) not in levels for dx, dy in _NEAR):
            move = 0
        if kind == "scales" and level != 2:
            move = 0  # rims show where the form turns; lit and shaded areas stay calm
        if level >= 4 and move > 0 or level == 5:
            move = 0
        out[key] = max(0, min(4, level + move)) if move else level
    return _clean(out, levels)
