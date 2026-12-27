"""Point at what professional pixel artists repair first and can be counted.

Sources of the limits, all explained in docs/criterion.md: what the artists teach
(single pixels with a job, tones that can be told apart, few tones at 16px) and
the references the user chose (value range, border, outline, fill). A limit here
never asks for more detail: counting shapes in compressed references did that,
and it made agents add marks where the artists would remove them.
They cannot tell whether the subject is recognizable or good.
"""

from __future__ import annotations

from collections import Counter
import math

from pixelai.canvas import Canvas
from pixelai.tone_ramp import to_oklch

SAME = 0.035  # OKLab distance under which two tones read as one
_NEAR = ((1, 0), (-1, 0), (0, 1), (0, -1))
# measure: (limit, median of the references the user chose, 24-34px)
LIMITS = {"value_range": (0.33, 0.55), "largest_area": (0.30, 0.10), "outline_lightness": (0.36, 0.15), "fill": (0.80, 0.94)}
SMALL_TONES = 14  # under 24px: four materials with three tones each, an eye and a glint
SMALL_VALUES = 0.24
SMALL_FILL = 0.75  # a 10px drawing plus its border, the smallest object docs/small-items.md asks for
GLOOM = 0.77  # share of dark, nearly gray pixels; by eye on our own sprites, where wings, fur and body melted together above it
MIRROR = 0.95  # 2 of 120 reference icons are more symmetrical than this
PILLOW = 0.55  # 118 of the same 120 stay under it
LONE = 0.30  # single pixels with no neighbor of their tone, diagonals included
IDLE = 0.08  # those of them that neither soften a step nor stand out
NEAR_TONES = 0.18  # share of the borders between tones that the eye cannot see
_FAINT, _ACCENT = 0.07, 0.15  # OKLab distances: two tones that blur together, a pixel that stands out


def limits(side):
    """measure: ("min" or "max", limit) for every limit applied to a sprite of that side."""
    small = side < 24
    found = {"value_range": ("min", SMALL_VALUES if small else LIMITS["value_range"][0]), "outline_lightness": ("max", LIMITS["outline_lightness"][0]),
             "fill": ("min", SMALL_FILL if small else LIMITS["fill"][0]), "lone_pixels": ("max", LONE), "idle_pixels": ("max", IDLE),
             "near_tones": ("max", NEAR_TONES), "pillow": ("max", PILLOW), "dark_mass": ("max", GLOOM)}
    more = {"tones": ("max", SMALL_TONES)} if small else {"largest_area": ("max", LIMITS["largest_area"][0]), "mirror": ("max", MIRROR)}
    return {**found, **more}


def _lab(color):
    light, chroma, hue = to_oklch(color)
    return light, chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))


def _merge(counts):
    """Give near-identical tones one representative, the most used first."""
    kept, same = [], {}
    for color in sorted(counts, key=lambda one: (-counts[one], one)):
        spot = _lab(color)
        near = min(kept, key=lambda one: math.dist(one[1], spot), default=None)
        if near and math.dist(near[1], spot) < SAME:
            same[color] = near[0]
        else:
            kept.append((color, spot))
            same[color] = color
    return same


def _clusters(tones):
    left = set(tones)
    for start in sorted(tones):
        if start not in left:
            continue
        left.discard(start)
        stack, area = [start], []
        while stack:
            x, y = stack.pop()
            area.append((x, y))
            for dx, dy in _NEAR:
                key = (x + dx, y + dy)
                if key in left and tones[key] == tones[start]:
                    left.discard(key)
                    stack.append(key)
        yield area


def _at(values, share):
    return sorted(values)[min(len(values) - 1, int(share * len(values)))]


def _center(keys):
    return sum(x for x, _ in keys) / len(keys), sum(y for _, y in keys) / len(keys)


def _together(one, other):
    """Correlation of two lists; 0 when one of them never changes."""
    a, b = sum(one) / len(one), sum(other) / len(other)
    spread = math.sqrt(sum((x - a) ** 2 for x in one) * sum((y - b) ** 2 for y in other))
    return sum((x - a) * (y - b) for x, y in zip(one, other)) / spread if spread > 1e-9 else 0.0


def _depths(solid):
    """Steps from each pixel to the outside, up to 6."""
    depth, layer = {}, set(solid)
    for step in range(1, 7):
        rim = {(x, y) for x, y in layer if any((x + dx, y + dy) not in layer for dx, dy in _NEAR)}
        depth.update(dict.fromkeys(rim if step < 6 else layer, step))
        layer -= rim
    return depth


def _single(tones):
    """Pixels with no neighbor of their tone, and those of them that do no work.

    A single pixel earns its place in two ways: it softens a step (its value lies
    between its neighbors) or it is an accent (it stands out from all of them).
    """
    spots = {tone: _lab(tone) for tone in set(tones.values())}
    alone, idle = 0, []
    for (x, y), tone in tones.items():
        if any(tones.get((x + dx, y + dy)) == tone for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy):
            continue
        alone += 1
        around = [spots[tones[x + dx, y + dy]] for dx, dy in _NEAR if (x + dx, y + dy) in tones]
        if len(around) < 3:  # a link of a chain, a cord, the tip of a blade
            continue
        lights = [spot[0] for spot in around]
        softens = min(lights) + 0.01 < spots[tone][0] < max(lights) - 0.01
        if not softens and min(math.dist(spots[tone], spot) for spot in around) < _ACCENT:
            idle.append((x, y))
    return alone, idle


def _faint(tones):
    """Share of the borders between two tones that are too alike to be seen, and the pair that does it most."""
    pairs = Counter(tuple(sorted((tone, tones[x + dx, y + dy]))) for (x, y), tone in tones.items() for dx, dy in ((1, 0), (0, 1))
                    if tones.get((x + dx, y + dy), tone) != tone)
    faint = Counter({pair: count for pair, count in pairs.items() if math.dist(_lab(pair[0]), _lab(pair[1])) < _FAINT})
    return sum(faint.values()) / max(1, sum(pairs.values())), max(faint, key=lambda pair: (faint[pair], pair), default=())


def measure(canvas: Canvas):
    """Measures of one still sprite on transparency, or None when they do not apply."""
    skip = canvas.shadow_pixels | canvas.no_outline
    solid = {(i % canvas.width, i // canvas.width): p for i, p in enumerate(canvas.pixels) if p[3] == 255 and i not in skip}
    if len(solid) < 40 or len(solid) == canvas.width * canvas.height:
        return None
    edge = {(x, y) for x, y in solid if any((x + dx, y + dy) not in solid for dx, dy in _NEAR)}
    inside = {key: color for key, color in solid.items() if key not in edge}
    if len(inside) < 16:
        return None
    same = _merge(Counter(inside.values()))
    tones = {key: same[color] for key, color in inside.items()}
    light = {color: to_oklch(color)[0] for color in set(solid.values())}
    areas = sorted(_clusters(tones), key=lambda area: (-len(area), area[0]))
    values = [light[color] for color in inside.values()]
    low, high = _at(values, 0.05), _at(values, 0.95)
    left, right = min(x for x, _ in solid), max(x for x, _ in solid)
    top, bottom = min(y for _, y in solid), max(y for _, y in solid)
    bright = [key for key, color in inside.items() if light[color] >= _at(values, 0.85)]
    dim = [key for key, color in inside.items() if light[color] <= _at(values, 0.15)]
    (bx, by), (sx, sy) = _center(bright), _center(dim)
    biggest = areas[0]
    keys, depth = list(inside), _depths(solid)
    shades = [light[inside[key]] for key in keys]
    rings, slope = _together(shades, [depth[key] for key in keys]), _together(shades, [-x - y for x, y in keys])
    alone, idle = _single(tones)
    faint, alike = _faint(tones)
    gloomy = {key: color for key, color in inside.items() if to_oklch(color)[0] < 0.55 and to_oklch(color)[1] < 0.06}
    return {
        "value_range": round(high - low, 2),
        "tones": len(set(tones.values())),
        "largest_area": round(len(biggest) / len(inside), 2),
        "clusters_per_100px": round(100 * len(areas) / len(inside), 1),
        "lone_pixels": round(alone / len(inside), 2),
        "idle_pixels": round(len(idle) / len(inside), 2),
        "near_tones": round(faint, 2),
        "outline_lightness": round(_at([light[solid[key]] for key in edge], 0.5), 2),
        "fill": round(max(right - left + 1, bottom - top + 1) / max(canvas.width, canvas.height), 2),
        "light_offset": [round((bx - sx) / (right - left + 1), 2), round((by - sy) / (bottom - top + 1), 2)],
        "mirror": round(sum((left + right - x, y) in solid for x, y in solid) / len(solid), 2),
        "pillow": round(rings, 2) if slope < 0.2 else 0.0,
        "dark_mass": round(len(gloomy) / len(inside), 2),
        "_dark": ["#%02x%02x%02x" % color[:3] for color, _ in Counter(gloomy.values()).most_common(3)],
        "_idle": [list(key) for key in sorted(idle, key=lambda key: (key[1], key[0]))[:6]],
        "_alike": ["#%02x%02x%02x" % color[:3] for color in alike],
        "_flat": {"color": "#%02x%02x%02x" % tones[biggest[0]][:3], "pixels": len(biggest),
                  "box": [min(x for x, _ in biggest), min(y for _, y in biggest),
                          max(x for x, _ in biggest), max(y for _, y in biggest)]},
    }


def critique(canvas: Canvas):
    """Measures plus one entry per failed limit, each with the edit that usually fixes it."""
    found = measure(canvas)
    if found is None:
        return None
    flat, dark, idle, alike = (found.pop(name) for name in ("_flat", "_dark", "_idle", "_alike"))
    issues = []

    def report(name, problem, fix, limit=None):
        issues.append({"measure": name, "value": found[name], "limit": round(limit or LIMITS[name][0], 2),
                       "references_median_at_32px": LIMITS[name][1], "problem": problem, "fix": fix})

    small = max(canvas.width, canvas.height) < 24  # icons this small live on three or four tones
    narrow = SMALL_VALUES if small else LIMITS["value_range"][0]
    if found["value_range"] < narrow:
        report("value_range", "Lights and shadows are too close: the sprite looks washed out and flat.",
               "Give each plane its own value: a light top, a mid front and a dark side (shape prism does it), or use "
               "finish gloss or metal. Push the darkest part with a tone -2 mark where parts overlap.", narrow)
    if found["dark_mass"] > GLOOM:
        issues.append({"measure": "dark_mass", "value": found["dark_mass"], "limit": GLOOM,
                       "problem": f"Nearly everything is dark and grayish ({', '.join(dark)}): neighboring parts melt into one blob.",
                       "fix": "Keep one material dark. Make the largest other part clearly lighter or more colorful, and put pale pixels where "
                              "two parts meet (a ruff, a belly, a rim). Adding tones between the dark ones makes it worse."})
    if found["largest_area"] > LIMITS["largest_area"][0] and not small:
        report("largest_area", f"{flat['pixels']} connected pixels of {flat['color']} inside box {flat['box']} have no "
               "drawing in them: this is what reads as plastic.",
               "Turn part of it away from the light: a second plane with a hard edge, a fold, a cast shadow. One plane, "
               "not a texture and not scattered marks.")
    if small and found["tones"] > SMALL_TONES:
        issues.append({"measure": "tones", "value": found["tones"], "limit": SMALL_TONES, "problem": "Too many tones for a sprite this "
                       "small: details blur into each other.",
                       "fix": "Remove details until two or three materials remain, with three tones each. Keep the one that names the subject."})
    if found["lone_pixels"] > LONE:
        issues.append({"measure": "lone_pixels", "value": found["lone_pixels"], "limit": LONE, "problem": "Many single pixels: the surface reads as noise.",
                       "fix": "Drop the texture, or join dots into shapes of three pixels or more."})
    if found["idle_pixels"] > IDLE:
        issues.append({"measure": "idle_pixels", "value": found["idle_pixels"], "limit": IDLE,
                       "problem": f"Single pixels that neither soften a step nor stand out, first ones at {idle}.",
                       "fix": "Give each the tone of its largest neighbor. Keep only eyes, glints and the pixels that smooth a curve."})
    if found["near_tones"] > NEAR_TONES:
        issues.append({"measure": "near_tones", "value": found["near_tones"], "limit": NEAR_TONES,
                       "problem": f"Tones too alike to be told apart ({' and '.join(alike)} most of all): the form turns soft and blurry.",
                       "fix": "Merge the two tones, or move one until the step is visible at 1x. Fewer tones, farther apart."})
    if found["outline_lightness"] > LIMITS["outline_lightness"][0]:
        report("outline_lightness", "The border is pale and the sprite will sink into a mid-tone background.",
               'Set "outline": "ink" for icons that must stand out; keep neutral, warm or cool for scenery that should blend in.')
    empty = SMALL_FILL if small else LIMITS["fill"][0]
    if found["fill"] < empty:
        report("fill", "The subject leaves much of the canvas empty.",
               "Leave fit on, or enlarge the silhouette until its longest side reaches the margin.", empty)
    if found["mirror"] > MIRROR and not small:
        issues.append({"measure": "mirror", "value": found["mirror"], "limit": MIRROR, "problem": "The outline is the same on both sides, like clip "
                       "art: almost no professional icon of this size is.",
                       "fix": "Turn it to 3/4, tilt it, or break one side with a part that sticks out. Keep it only for a heart or a crest."})
    if found["pillow"] > PILLOW:
        issues.append({"measure": "pillow", "value": found["pillow"], "limit": PILLOW, "problem": "Tones get lighter toward the middle and ignore "
                       "the light: pillow shading.",
                       "fix": "Light the upper left planes and leave the lower right dark. Ignore it only for things that glow from inside."})
    dx, dy = found["light_offset"]
    if dx > 0.15 and dy > 0.15:
        issues.append({"measure": "light_offset", "value": [dx, dy], "problem": "The light gathers at the lower right, "
                       "against the upper-left light of every other sprite.",
                       "fix": "Swap the values of the planes, or move pale parts and highlights up and left. Ignore it for things that glow."})
    return {"measures": found, "issues": issues}
