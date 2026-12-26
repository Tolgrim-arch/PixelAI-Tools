"""Point at what separates a finished sprite from commercial icon packs.

The limits come from 154 professional 24-34px sprites measured at native size:
at least nine in ten of them pass each limit. They catch flat, plastic or
muddy rendering. Under 24px only the limits that still make sense apply. They cannot tell whether the subject is recognizable or good.
"""

from __future__ import annotations

from collections import Counter
import math

from pixelai.canvas import Canvas
from pixelai.tone_ramp import to_oklch

SAME = 0.035  # OKLab distance under which two tones read as one
_NEAR = ((1, 0), (-1, 0), (0, 1), (0, -1))
# measure: (limit, median of the professional sprites)
LIMITS = {"value_range": (0.33, 0.55), "tones": (9, 21), "largest_area": (0.30, 0.10),
          "clusters_per_100px": (12, 24), "lone_pixels": (0.50, 0.23), "outline_lightness": (0.36, 0.15),
          "fill": (0.80, 0.94)}
# Under 24px, checked against 113 hand-made 16px icons with `pixelai calibrate` (docs/criterion.md). Those
# icons are a floor, not a goal: a limit stays stricter than they are when the ones beyond it look worse.
SMALL_TONES = 16
SMALL_VALUES = 0.24
SMALL_FILL = 0.69  # nine in ten reach it. An apple or a key is drawn smaller than a sword
GLOOM = 0.77  # share of dark, nearly gray pixels; by eye on our own sprites, where wings, fur and body melted together above it
MIRROR = 0.95  # 2 of 120 professional 24-34px icons are more symmetrical than this
PILLOW = 0.55  # 118 of the same 120 stay under it
SMALL_LONE = 0.30  # single pixels with no diagonal neighbor of their tone


def limits(side):
    """measure: ("min" or "max", limit) for every limit applied to a sprite of that side."""
    if side < 24:
        return {"value_range": ("min", SMALL_VALUES), "tones": ("max", SMALL_TONES), "lone_pixels": ("max", SMALL_LONE),
                "outline_lightness": ("max", LIMITS["outline_lightness"][0]), "fill": ("min", SMALL_FILL),
                "pillow": ("max", PILLOW), "dark_mass": ("max", GLOOM)}
    return {"value_range": ("min", LIMITS["value_range"][0]), "tones": ("min", LIMITS["tones"][0]),
            "largest_area": ("max", LIMITS["largest_area"][0]),
            "clusters_per_100px": ("min", round(LIMITS["clusters_per_100px"][0] * min(1.0, 34 / side), 1)),
            "lone_pixels": ("max", LIMITS["lone_pixels"][0]), "outline_lightness": ("max", LIMITS["outline_lightness"][0]),
            "fill": ("min", LIMITS["fill"][0]), "mirror": ("max", MIRROR), "pillow": ("max", PILLOW), "dark_mass": ("max", GLOOM)}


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
    gloomy = {key: color for key, color in inside.items() if to_oklch(color)[0] < 0.55 and to_oklch(color)[1] < 0.06}
    return {
        "value_range": round(high - low, 2),
        "tones": len(set(tones.values())),
        "largest_area": round(len(biggest) / len(inside), 2),
        "clusters_per_100px": round(100 * len(areas) / len(inside), 1),
        "lone_pixels": round(sum(len(area) == 1 for area in areas) / len(inside), 2),
        "outline_lightness": round(_at([light[solid[key]] for key in edge], 0.5), 2),
        "fill": round(max(right - left + 1, bottom - top + 1) / max(canvas.width, canvas.height), 2),
        "light_offset": [round((bx - sx) / (right - left + 1), 2), round((by - sy) / (bottom - top + 1), 2)],
        "_specks": sum(not any(tones.get((x + dx, y + dy)) == tone for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)
                       for (x, y), tone in tones.items()) / len(inside),
        "mirror": round(sum((left + right - x, y) in solid for x, y in solid) / len(solid), 2),
        "pillow": round(rings, 2) if slope < 0.2 else 0.0,
        "dark_mass": round(len(gloomy) / len(inside), 2),
        "_dark": ["#%02x%02x%02x" % color[:3] for color, _ in Counter(gloomy.values()).most_common(3)],
        "_flat": {"color": "#%02x%02x%02x" % tones[biggest[0]][:3], "pixels": len(biggest),
                  "box": [min(x for x, _ in biggest), min(y for _, y in biggest),
                          max(x for x, _ in biggest), max(y for _, y in biggest)]},
    }


def critique(canvas: Canvas):
    """Measures plus one entry per failed limit, each with the edit that usually fixes it."""
    found = measure(canvas)
    if found is None:
        return None
    flat, specks, dark = found.pop("_flat"), found.pop("_specks"), found.pop("_dark")
    issues = []

    def report(name, problem, fix, limit=None):
        issues.append({"measure": name, "value": found[name], "limit": round(limit or LIMITS[name][0], 2),
                       "professional_median_at_32px": LIMITS[name][1], "problem": problem, "fix": fix})

    small = max(canvas.width, canvas.height) < 24  # icons this small live on three or four tones
    if small:  # the stripes of a small diagonal blade touch only at their corners: lines, not noise
        found["lone_pixels"] = round(specks, 2)
    narrow = SMALL_VALUES if small else LIMITS["value_range"][0]
    noisy = SMALL_LONE if small else LIMITS["lone_pixels"][0]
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
               "Break that area with structure the subject really has: a second plane, a fold, a seam, a dent, a strap, "
               "grain or a texture. Use two or three tone marks with on, of different sizes, not an even pattern.")
    if found["tones"] < LIMITS["tones"][0] and not small:
        report("tones", "Too few tones for the size.",
               "Add a second material (metal fitting, cord, leaf, label) or an accent color, then a light and a dark tone mark on the main part.")
    # Bigger canvases enlarge the shapes as well as adding some, so density falls with the side.
    crowd = LIMITS["clusters_per_100px"][0] * min(1.0, 34 / max(canvas.width, canvas.height))
    if found["clusters_per_100px"] < crowd and not small:
        report("clusters_per_100px", "The shapes inside the silhouette are few and large.",
               "Add medium shapes first (panels, folds, facets, planks), then two or three small accents near the focal point.", crowd)
    if small and found["tones"] > SMALL_TONES:
        issues.append({"measure": "tones", "value": found["tones"], "limit": SMALL_TONES, "problem": "Too many tones for a sprite this "
                       "small: details blur into each other.",
                       "fix": "Remove details until two or three materials remain, with three tones each. Keep the one that names the subject."})
    if found["lone_pixels"] > noisy:
        report("lone_pixels", "Many single pixels: the surface reads as noise.",
               "Drop the texture, or replace dots by strokes of 2 to 4 pixels.", noisy)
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
