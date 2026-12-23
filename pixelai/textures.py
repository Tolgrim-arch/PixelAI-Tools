"""Developed surfaces: every stone, shingle, scale or leaf is a small lit solid.

Three separate steps, as a pixel artist works:

1. Texture: decide which block owns each pixel, then give each block a dark
   joint, a lit edge, a shaded edge and a tone of its own.
2. Texturing: wrap that layout around the form, so blocks shrink toward the rim.
3. Both: the light of the form moves whole blocks, joints included, along one
   long ramp from cool ink to warm highlight.

Everything is counted from the part's own center, so a part can move between
frames without its texture crawling.

The idea of textures as whole tone steps comes from pixelcore by Shikhar, MIT.
See THIRD_PARTY_NOTICES.md.
"""

from __future__ import annotations

import math
from typing import Any

from pixelai.organic import _hash2d as _hash
from pixelai.organic import value_noise
from pixelai.tone_ramp import TEXTURE_TONES

# Block width and height, in pixels of a 32px sprite. They grow with the square root of the size.
TEXTURES = {
    "brick": (7, 3.6), "stone": (5.4, 4.4), "planks": (4, 14), "shingles": (4.8, 3.6), "weave": (4.9, 4.9),
    "scales": (5.6, 4), "bark": (3.4, 8), "fur": (3.2, 4), "leaves": (4, 3),
}
LAPPED = {"shingles", "scales", "fur", "leaves"}  # rows that overlap the next one
DEPTH = {"brick": 2, "stone": 3, "planks": 2, "shingles": 2, "weave": 2, "scales": 2, "bark": 3,
         "fur": 2, "leaves": 2}  # tones that a joint sinks
VARIANTS = {"brick": 0.25, "stone": 0.3, "planks": 0.2, "shingles": 0.2, "weave": 0.0, "scales": 0.0,
            "bark": 0.2, "fur": 0.15, "leaves": 0.25}  # share of blocks in the second color of the material
MOODS = {"brick": 0.2, "stone": 0.2, "planks": 0.2, "shingles": 0.16, "weave": 0.06,
         "scales": 0.08, "bark": 0.2, "fur": 0.12, "leaves": 0.2}  # share of blocks one tone lighter, and one darker
_BULGE = 0.9
ALIASES = {
    "bricks": "brick", "rock": "stone", "cobble": "stone", "masonry": "stone", "wood": "planks", "boards": "planks",
    "roof": "shingles", "tiles": "shingles", "wicker": "weave", "basket": "weave", "trunk": "bark", "hair": "fur",
    "foliage": "leaves",
}
FIELDS = {"kind", "scale", "angle", "seed"}
MIN_SIZE = 24  # smaller sprites have no room for joints between blocks
_NEAR = ((1, 0), (-1, 0), (0, 1), (0, -1))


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


# --- Surface coordinates -------------------------------------------------------------------------

def long_axis(mask, axis):
    """Center and unit direction: authored, or the long axis of the silhouette."""
    if axis:
        a, b = axis
        length = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        return a, ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    n = len(mask)
    cx, cy = sum(x for x, _ in mask) / n + 0.5, sum(y for _, y in mask) / n + 0.5
    xx = sum((x + 0.5 - cx) ** 2 for x, _ in mask)
    yy = sum((y + 0.5 - cy) ** 2 for _, y in mask)
    xy = sum((x + 0.5 - cx) * (y + 0.5 - cy) for x, y in mask)
    turn = 0.5 * math.atan2(2 * xy, xx - yy)
    return (cx, cy), (math.cos(turn), math.sin(turn))


def _wrap(mask, form, axis, angle, fan=False, bulge=_BULGE):
    """Surface coordinates (u across, v down the rows) of every pixel, in pixels at the middle of the form.

    A round form bulges, so blocks shrink toward its rim; a cylinder only
    narrows them toward its two sides. Counted from the part's own center.
    """
    xs, ys = [x for x, _ in mask], [y for _, y in mask]
    cx, cy = (min(xs) + max(xs) + 1) / 2, (min(ys) + max(ys) + 1) / 2
    rx, ry = (max(xs) - min(xs) + 1) / 2, (max(ys) - min(ys) + 1) / 2
    if form == "cylinder":
        (cx, cy), (vx, vy) = long_axis(mask, axis)
        if (vy, vx) < (0, 0):
            vx, vy = -vx, -vy
        ux, uy = vy, -vx
        rows: dict[int, list[float]] = {}
        spots = {}
        for x, y in mask:
            px, py = x + 0.5 - cx, y + 0.5 - cy
            spots[x, y] = (px * ux + py * uy, px * vx + py * vy)
            rows.setdefault(round(spots[x, y][1]), []).append(spots[x, y][0])
        spans = {row: (min(vals) - 0.5, max(vals) + 0.5) for row, vals in rows.items()}
        out = {}
        for key, (side, down) in spots.items():
            low, high = spans[round(down)]
            half = (high - low) / 2
            t = max(-1.0, min(1.0, (side - (low + high) / 2) / half))
            out[key] = (math.asin(t * bulge) / bulge * max(half, 1), down)
    else:
        out = {}
        for x, y in mask:
            px, py = x + 0.5 - cx, y + 0.5 - cy
            if form == "round":
                far = min(1.0, math.hypot(px / rx, py / ry)) * bulge
                swell = math.asin(far) / far if far > 1e-6 else 1.0
                px, py = px * swell, py * swell
            out[x, y] = (px, py)
        if fan:  # a coat falls outward from the crown instead of straight down
            out = {key: (px / (1 + 0.45 * py / ry), py + 0.25 * abs(px)) for key, (px, py) in out.items()}
        # A cylinder's rows already follow its axis; other forms turn with the part.
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        return {key: (px * c + py * s, py * c - px * s) for key, (px, py) in out.items()}
    return out


# --- Who owns each point: one function per way of laying blocks ------------------------------------

def _rubble(cw, ch, seed, *, boxy, jitter):
    """Irregular stones or bark plates: each point belongs to the nearest of a set of scattered centers."""
    def owner(u, v):
        row0 = math.floor(v / ch)
        best = None
        for row in range(row0 - 2, row0 + 3):
            slide = 0.5 * (row % 2)
            col0 = math.floor(u / cw - slide)
            for col in range(col0 - 1, col0 + 2):
                cu = (col + slide + 0.5 + jitter * (_hash(col, row, seed) - 0.5)) * cw
                cv = (row + 0.5 + jitter * (_hash(col, row, seed + 1) - 0.5)) * ch
                big = 0.84 + 0.32 * _hash(col, row, seed + 2)
                gap = (abs((u - cu) / cw) ** boxy + abs((v - cv) / ch) ** boxy) ** (1 / boxy) / big
                if best is None or gap < best[0]:
                    best = (gap, (col, row))
        return best[1]
    return owner


def _courses(cw, ch, seed, *, upright=False):
    """Rows of blocks with staggered ends: bricks and boards."""
    def owner(u, v):
        if upright:
            u, v = v, u
        row = math.floor(v / ch)
        shift = _hash(row, 5, seed) if upright else 0.5 * (row % 2)
        col = math.floor(u / cw + shift)
        return col, row
    return owner


def _lapped(cw, ch, seed, *, tip, ragged):
    """Rows that hang over the next one: shingles, scales, fur and leaves. ``tip`` is the drop at the sides."""
    def owner(u, v):
        row = math.floor(v / ch) - 3
        while True:
            place = u / cw + 0.5 * (row % 2) + 0.35 * ragged * (_hash(row, 9, seed) - 0.5)
            col = math.floor(place)
            across = abs(2 * (place - col) - 1)
            hang = 1 + ragged * (_hash(col, row, seed) - 0.5) - tip(across)
            if v < (row + hang) * ch + ch * 0.5:
                return col, row
            row += 1
    return owner


def _surface(kind, cw, ch, seed):
    if kind == "stone":
        return _rubble(cw, ch, seed, boxy=3, jitter=0.62)
    if kind == "bark":
        return _rubble(cw, ch, seed, boxy=2.4, jitter=0.75)
    if kind == "brick":
        return _courses(cw, ch, seed)
    if kind == "weave":
        return lambda u, v: (math.floor(u / cw), math.floor(v / ch))
    if kind == "planks":
        return _courses(ch, cw, seed, upright=True)
    tip = {"shingles": lambda a: 0.4 * a ** 6, "scales": lambda a: 1 - math.sqrt(max(0.0, 1 - a * a)),
           "fur": lambda a: 1.0 * a, "leaves": lambda a: 0.9 * a ** 1.5}[kind]
    return _lapped(cw, ch, seed, tip=tip, ragged={"shingles": 0.0, "scales": 0.0, "fur": 1.0, "leaves": 0.9}[kind])


# --- Relief: light every block from the upper left -------------------------------------------------

def _joints(owners, kind):
    """The dark pixels between blocks. Read from the finished pixels, so they stay one pixel wide on any form."""
    joints = set()
    for (x, y), mine in owners.items():
        if kind in LAPPED:  # the row above throws its shade on this one
            near = (owners.get((x, y - 1)), owners.get((x - 1, y)))
            hit = any(one and one != mine and (one[1] < mine[1] or kind == "fur" and one[1] == mine[1]) for one in near)
        else:
            hit = owners.get((x + 1, y), mine) != mine or owners.get((x, y + 1), mine) != mine
        if hit:
            joints.add((x, y))
    return joints


def _relief(owners, place, cell, kind, seed):
    """Tone steps of each pixel inside its block, lit from the upper left like the form itself."""
    out = {}
    joints = _joints(owners, kind)
    lively = MOODS[kind]
    faces: dict = {}
    for key, mine in owners.items():
        face, total = faces.get(mine, (0, 0))
        faces[mine] = (face + (key not in joints), total + 1)
    for (x, y), mine in owners.items():
        col, row = mine
        calm = kind == "fur" and _hash(col, row, seed + 12) < 0.5  # rest areas keep a coat from turning to noise
        if kind == "shingles" and (x, y) not in joints and owners.get((x + 1, y), mine)[0] != col and owners.get((x + 1, y), mine)[1] == row:
            out[x, y] = -1  # the slit between two tiles of one course is shallower than the course's own shade
            continue
        if (x, y) in joints:
            # Blocks squeezed at the rim get shallow joints, or they would close into a dark smear.
            face, total = faces[mine]
            out[x, y] = 0 if calm else -1 if 3 * face < total else -1 if kind == "fur" and _hash(col, row, seed + 14) < 0.6 or kind == "leaves" and _hash(col, row, seed + 12) < 0.45 else -DEPTH[kind]
            continue
        after = (x + 1, y) in joints or (x, y + 1) in joints
        before = (x - 1, y) in joints or (x, y - 1) in joints
        step = 0
        if kind == "weave":  # a strand is round: lit on one side, dark on the other
            u, v = place[x, y]
            run = v if (col + row) % 2 else u  # bundles of two strands, level and upright by turns
            strand = run % (cell[0] / 2) / (cell[0] / 2)
            step = 1 if strand < 0.4 else 0 if strand < 0.7 else -1
        elif kind == "planks":
            u, v = place[x, y]
            grain = value_noise(u * 0.9 + col * 5.3, v * 0.16 + row * 3.1, seed + 21)
            step = -1 if grain < 0.33 else 1 if before and not after or grain > 0.80 else 0
        elif kind in LAPPED:
            step = 1 if (owners.get((x, y + 1), mine) != mine or after) and not (kind == "fur" and (calm or _hash(col, row, seed + 15) < 0.5)) else 0
        elif before != after:
            step = 1 if before else -1
        mood = _hash(col, row, seed + 11)
        out[x, y] = step + (1 if mood > 1 - lively else -1 if mood < lively else 0)
    return out


def _clumps(levels, place, size, scale, seed):
    """Foliage gathers in masses, each with its own light and shade, before any leaf is drawn."""
    wide = 11 * math.sqrt(size / 32) * scale
    owner = _rubble(wide, wide * 0.8, seed + 31, boxy=2, jitter=0.8)
    groups: dict = {}
    for key, spot in place.items():
        groups.setdefault(owner(*spot), []).append(key)
    out = {}
    for group in groups.values():
        cx, cy = sum(x for x, _ in group) / len(group), sum(y for _, y in group) / len(group)
        reach = max(2.0, math.sqrt(len(group) / math.pi))
        for x, y in group:
            lean = ((cx - x) * 0.5 + (cy - y) * 0.866) / reach
            out[x, y] = max(0, min(4, levels[x, y] + (1 if lean > 0.35 else -1 if lean < -0.45 else 0)))
    return out


def _weathered(levels, owners, seed):
    """A flat wall gets its light block by block: brighter toward the lamp, darker near the ground."""
    top, bottom = min(y for _, y in levels), max(y for _, y in levels)
    left, right = min(x for x, _ in levels), max(x for x, _ in levels)
    groups: dict = {}
    for key in levels:
        groups.setdefault(owners[key], []).append(key)
    out = {}
    for (col, row), group in groups.items():
        fx = (sum(x for x, _ in group) / len(group) - left) / max(1, right - left)
        fy = (sum(y for _, y in group) / len(group) - top) / max(1, bottom - top)
        value = 0.35 * fx + 0.65 * fy + 0.35 * (_hash(col, row, seed + 41) - 0.5)
        out.update(dict.fromkeys(group, 3 if value < 0.24 else 1 if value > 0.74 else 2))
    return out


def roughen(mask, size, texture, *, form="round", axis=None, angle=0.0):
    """Let leaves, locks and shingles break the silhouette; a ruled edge is what makes a sprite look molded."""
    options = check_texture(texture)
    kind = options["kind"]
    if size < MIN_SIZE or kind not in ("leaves", "fur", "shingles") or len(mask) < 60:
        return mask
    owners, _, _ = _layout(mask, size, options, form, axis, angle)
    gone = set()
    rim = {(x, y) for x, y in mask if any((x + dx, y + dy) not in mask for dx, dy in _NEAR)}
    floor = max(y for _, y in mask)
    for x, y in rim:
        col, row = owners[x, y]
        if kind == "shingles":
            if (x, y + 1) not in mask and y >= floor - 1 and owners.get((x + 1, y), (col, row)) != (col, row):
                gone.add((x, y))
        elif _hash(col, row, int(options.get("seed", 0)) + 51) < (0.5 if kind == "leaves" else 0.35):
            gone.add((x, y))
    left = mask - gone
    return {(x, y) for x, y in left if sum((x + dx, y + dy) in left for dx, dy in _NEAR) >= 2}


def _layout(mask, size, options, form, axis, angle):
    grow = math.sqrt(size / 32) * options.get("scale", 1)  # detail gets finer, relative to the sprite, as it grows
    kind, seed = options["kind"], int(options.get("seed", 0))
    along, across = TEXTURES[kind]
    cw, ch = max(3.0, along * grow), max(3.0, across * grow)
    if kind in ("brick", "weave", "shingles", "scales"):
        cw, ch = round(cw), round(ch)  # regular patterns need whole pixels to stay regular
    place = _wrap(mask, form, axis, angle, fan=kind == "fur" and form == "round",
                  bulge=0.7 if kind == "scales" else _BULGE)  # a gentler wrap keeps rows of scales in line
    turn = math.radians(options.get("angle", 0))
    if turn:
        c, s = math.cos(turn), math.sin(turn)
        place = {key: (u * c + v * s, v * c - u * s) for key, (u, v) in place.items()}
    owner = _surface(kind, cw, ch, seed)
    return {key: owner(*spot) for key, spot in place.items()}, place, (cw, ch)


def apply_texture(levels: dict, size: int, texture, *, form: str = "round", axis=None, angle: float = 0) -> tuple[dict, dict]:
    """Return ``(light, relief)`` for one shaded solid.

    ``light`` holds the tone levels of the form and ``relief`` the marks of the
    surface: ``(steps, variant)`` per pixel, for ``textured_tone``. They stay
    apart so a later contact shadow dims the light and leaves the blocks readable.
    """
    options = check_texture(texture)
    if size < MIN_SIZE or not levels:
        return levels, {}
    kind, seed = options["kind"], int(options.get("seed", 0))
    owners, place, cell = _layout(levels, size, options, form, axis, angle)
    if kind == "leaves":
        levels = _clumps(levels, place, size, options.get("scale", 1), seed)
    elif form in ("bevel", "flat"):
        levels = _weathered(levels, owners, seed)
    relief = _relief(owners, place, cell, kind, seed)
    share = VARIANTS[kind]
    return levels, {key: (step, int(_hash(*owners[key], seed + 13) < share)) for key, step in relief.items()}


def textured_tone(level: int, step: int) -> int:
    """Index in ``texture_ramp``: joints sink less in deep shadow, where little light is left to lose."""
    return max(0, min(TEXTURE_TONES - 1, level + 2 + step))
