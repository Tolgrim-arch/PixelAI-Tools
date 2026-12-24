"""Turn a flat silhouette into a lit form made of a few connected tone clusters.

This is the shading engine for any subject. It knows nothing about items,
parts or specs: it receives a set of pixels and returns a tone for each one.
"""

from __future__ import annotations

import math

from pixelai.canvas import Canvas
from pixelai.color import RGBA, parse_color
from pixelai.greenery import foliage_ramp
from pixelai.leafwork import blade_for, clumps, light_by_share, masses, weave
from pixelai.material_shading import material_named, shade_surface, surface_ramp
from pixelai.textures import LEAFY, MIN_SIZE, apply_texture, check_texture, long_axis, textured_tone
from pixelai.tone_ramp import LEVELS, material_ramp, texture_ramp

Mask = set  # of (x, y)
FORMS = ("round", "cylinder", "ridge", "bevel", "flat", "face", "facets", "shard")
CUT_FORMS = ("face", "facets", "shard")  # planes of a material; without one there is nothing to cut
# finish: ramp contrast, then the share of each part given to deep shadow, shadow, base, light, highlight, glint.
# Fixed shares keep the local color dominant whatever the shape or size of the part.
FINISHES = {
    "matte": (0.85, (0.05, 0.22, 0.50, 0.23, 0.0, 0.0)),
    "satin": (0.95, (0.06, 0.21, 0.47, 0.22, 0.04, 0.0)),
    "gloss": (1.0, (0.08, 0.20, 0.45, 0.20, 0.055, 0.015)),
    "metal": (1.1, (0.10, 0.23, 0.33, 0.23, 0.09, 0.02)),
}
_LIGHT = (-0.5, -0.866)  # upper left, more from above than from the side
_NEAR = ((1, 0), (-1, 0), (0, 1), (0, -1))


def _toward_light(mask):
    """Position along the light, -1 at the far edge and 1 at the near one."""
    reach = {(x, y): x * _LIGHT[0] + y * _LIGHT[1] for x, y in mask}
    low, high = min(reach.values()), max(reach.values())
    return {key: 2 * (value - low) / max(high - low, 1e-6) - 1 for key, value in reach.items()}


def _round_values(mask, pull=0.85):
    """Tone contours that echo the silhouette: an inflated dome leaning toward the light."""
    height = dict.fromkeys(mask, 0.0)
    cells = sorted(mask)
    for _ in range(max(30, int(3 * math.sqrt(len(mask))))):
        for x, y in cells:
            old = height[x, y]
            height[x, y] = old + 1.7 * ((sum(height.get((x + dx, y + dy), 0.0) for dx, dy in _NEAR) + 1) / 4 - old)
    peak = max(height.values())
    lean = _toward_light(mask)
    return {key: math.sqrt(max(0.0, h) / peak) + pull * lean[key] for key, h in height.items()}


def _across_values(mask, axis):
    """Position across the axis, scaled by a smoothed local width so tones run in clean lines."""
    (cx, cy), (ux, uy) = long_axis(mask, axis)
    if -uy * _LIGHT[0] + ux * _LIGHT[1] < 0:
        ux, uy = -ux, -uy
    side = {(x, y): (x + 0.5 - cx) * -uy + (y + 0.5 - cy) * ux for x, y in mask}
    along = {(x, y): round((x + 0.5 - cx) * ux + (y + 0.5 - cy) * uy) for x, y in mask}
    rows: dict[int, list[float]] = {}
    for key, value in side.items():
        rows.setdefault(along[key], []).append(value)
    span = {}
    for row in rows:
        near = [rows[row + k] for k in range(-3, 4) if row + k in rows]
        span[row] = (sum(min(v) for v in near) / len(near) - 0.5, sum(max(v) for v in near) / len(near) + 0.5)
    return {key: 2 * (value - span[along[key]][0]) / (span[along[key]][1] - span[along[key]][0]) - 1
            for key, value in side.items()}


def _by_share(values, shares):
    """Hand out tones by area, from the darkest value up; equal values stay together."""
    order = sorted(values.items(), key=lambda item: (round(item[1], 4), item[0]))
    limits, total = [], 0.0
    for share in shares:
        total += share
        limits.append(total * len(order))
    levels, tied = {}, (None, 0)
    for position, (key, value) in enumerate(order):
        value = round(value, 4)
        if value != tied[0]:
            tone = next((k for k, limit in enumerate(limits) if position + 0.5 <= limit + 1e-6), LEVELS - 1)
            tied = (value, tone)
        levels[key] = tied[1]
    return levels


def _tidy(levels):
    """Absorb spurs and lone pixels so each tone is one readable cluster."""
    for _ in range(2):
        previous = dict(levels)
        for (x, y), level in previous.items():
            near = [previous[x + dx, y + dy] for dx, dy in _NEAR if (x + dx, y + dy) in previous]
            if level < 5 and len(near) >= 3 and near.count(level) <= 1:
                common = max(sorted(set(near)), key=near.count)
                if near.count(common) >= 2:
                    levels[x, y] = common
    return levels


def shade_mask(mask: Mask, size: int, form: str = "round", finish: str = "satin", axis=None) -> dict[tuple[int, int], int]:
    """Tone index of every pixel of one solid. ``axis`` is a pair of pixel points for cylinders and ridges."""
    if form in ("flat", "bevel"):
        levels = dict.fromkeys(mask, 2)
        if form == "bevel":
            width = max(1, round(size / 40))
            for x, y in mask:
                lit = any((x - k, y) not in mask or (x, y - k) not in mask for k in range(1, width + 1))
                dark = any((x + k, y) not in mask or (x, y + k) not in mask for k in range(1, width + 1))
                if lit != dark:
                    levels[x, y] = 3 if lit else 1
        return levels
    if form == "ridge":
        levels = {key: 3 if side > 0 else 1 for key, side in _across_values(mask, axis).items()}
        for x, y in mask:  # the lit cutting edge catches the light
            if levels[x, y] == 3 and finish in ("metal", "gloss") and (x - 1, y) not in mask and (x, y - 1) not in mask:
                levels[x, y] = 4
        return levels
    shares = FINISHES[finish][1]
    if size < 24 or len(mask) < 40:  # small shapes have room for three or four tones
        shares = (0.0, shares[0] + shares[1], shares[2], shares[3], shares[4] + shares[5], 0.0)
    values = _across_values(mask, axis) if form == "cylinder" else _round_values(mask)
    levels = _tidy(_by_share(values, shares))
    if form == "round" and finish in ("gloss", "metal") and len(mask) >= 60:
        # Light bounced from below opens the deepest shadow along the far edge.
        for x, y in mask:
            if levels[x, y] == 0 and ((x + 1, y) not in mask or (x, y + 1) not in mask):
                levels[x, y] = 1
    return levels


def material_mask(mask: Mask, size: int, material: str, form=None, axis=None, *, seed=0, scale=1.0, vein=False, tilt=0):
    """Tone index of every pixel of one solid made of a named material (see ``material_shading``)."""
    form = form or material_named(material).form
    (cx, cy), (ux, uy) = long_axis(mask, axis)
    if axis is None and uy > 0:
        ux, uy = -ux, -uy  # an unmarked column stands on its foot, so its tip is up
    along = {(x, y): (x + 0.5 - cx) * ux + (y + 0.5 - cy) * uy for x, y in mask}
    side = _across_values(mask, axis) if form in ("cylinder", "ridge", "shard") else {}
    values = side if form == "cylinder" else _round_values(mask, material_named(material).lean) if form in ("round", "facets") else _toward_light(mask)
    return shade_surface(mask, size, material, form, values=values, side=side, along=along, direction=(ux, uy),
                         seed=seed, scale=scale, vein=vein, tilt=tilt)


def is_leafy(texture, size: int) -> bool:
    """Leaves and grass are woven from whole blades instead of being marked on a lit form."""
    return bool(texture) and size >= MIN_SIZE and check_texture(texture)["kind"] in LEAFY


def leafy_mask(mask: Mask, size: int, texture, form: str = "round", axis=None, *, fray: float = 0.8):
    """Tones and five-color ramp source for one leafy solid. The result may reach a pixel past ``mask``."""
    options = check_texture(texture)
    seed = int(options.get("seed", 0))
    left, top = min(x for x, _ in mask), min(y for _, y in mask)
    here = {(x - left, y - top) for x, y in mask}  # counted from its own corner, so it can move without crawling
    values = (_round_values(here) if form == "round" else _across_values(here, axis and [(x - left, y - top) for x, y in axis])
              if form in ("cylinder", "ridge") else _toward_light(here))
    whole, local = light_by_share(values), masses(here, seed) if form == "round" else None

    def light(x, y):
        return max(0.8, 0.75 * whole(x, y) + 0.4 + 0.9 * local(x, y)) if local else whole(x, y)
    inner = {(x, y) for x, y in here if all((x + dx, y + dy) in here for dx, dy in _NEAR)} if fray else here
    # Leaves follow the size of what they cover: a small crown on a big canvas needs small leaves.
    reach = min(max(x for x, _ in here), max(y for _, y in here)) + 1
    blade = blade_for(options["kind"], min(size, round(1.15 * reach)), options.get("scale", 1))
    if len(inner) < 2 * blade.width * blade.length:
        inner = here
    if blade.round:
        tones = clumps(inner, light, blade, seed=seed, fray=fray, glow=local is not None)
    else:
        # Blades fall to both sides of a mound; on a wall or a ledge they are all combed one way.
        middle = max(x for x, _ in here) / 2 + 0.5
        flow = (lambda x, y: (x - middle) / (0.7 * middle)) if form == "round" else None
        tones = weave(inner, light, blade, seed=seed, fray=fray, flow=flow)
    return {(x + left, y + top): tone for (x, y), tone in tones.items()}


def leafy_ramp(base: RGBA, light: str) -> tuple[RGBA, ...]:
    ramp = foliage_ramp(base, light)
    return (*ramp, ramp[-1])  # leaves have no glint: the top level repeats the sunlit tone


def ramp_for(base: RGBA, light: str, finish: str) -> tuple[RGBA, ...]:
    return material_ramp(base, light, FINISHES[finish][0])


def paint(canvas: Canvas, x: int, y: int, ramp: tuple[RGBA, ...], tone: int) -> None:
    canvas.set_pixel(x, y, ramp[tone])
    if canvas.in_bounds(x, y):
        # Borders start from the material's shadow, not from whatever glint happens to touch them.
        canvas.outline_sources[y * canvas.width + x] = (ramp[tone], ramp[1 if tone >= 2 else 0])


def paint_textured(canvas: Canvas, x: int, y: int, ramp: tuple[RGBA, ...], level: int, step: int) -> None:
    """Paint one pixel of a surface: ``step`` is its relief, ``ramp`` a ``texture_ramp``."""
    color = ramp[textured_tone(level, step)]
    canvas.set_pixel(x, y, color)
    if canvas.in_bounds(x, y):
        canvas.outline_sources[y * canvas.width + x] = (color, ramp[2])


def _regions(canvas):
    """Connected areas of one opaque color, skipping ground shadows and unlit effects."""
    skip = canvas.shadow_pixels | canvas.no_outline
    left = {(i % canvas.width, i // canvas.width) for i, pixel in enumerate(canvas.pixels) if pixel[3] == 255 and i not in skip}
    for start in sorted(left):
        if start not in left:
            continue
        color, stack, mask = canvas.get_pixel(*start), [start], set()
        left.discard(start)
        while stack:
            x, y = stack.pop()
            mask.add((x, y))
            for dx, dy in _NEAR:
                near = (x + dx, y + dy)
                if near in left and canvas.get_pixel(*near) == color:
                    left.discard(near)
                    stack.append(near)
        yield color, mask


def _natural_form(mask: Mask) -> str:
    """Walls, doors and crates read as plates; everything else as a volume."""
    rows: dict[int, list[int]] = {}
    for x, y in mask:
        rows.setdefault(y, []).append(x)
    columns = [x for x, _ in mask]
    spans = sum(max(row) - min(row) + 1 for row in rows.values())
    return "bevel" if spans >= 0.92 * len(rows) * (max(columns) - min(columns) + 1) else "round"


def shade_flat_canvas(canvas: Canvas, palette, *, light="warm", form="auto", finish="satin", min_area=12, colors=None) -> Canvas:
    """Light a drawing made of flat colors, whatever ops produced it.

    Each connected area of one color becomes a solid. Areas under ``min_area``
    (eyes, buttons, lettering) stay as drawn. ``colors`` overrides form and
    finish per color, adds a ``texture``, or keeps one flat with ``{"form": "flat"}``. The form
    ``auto`` makes rectangular areas plates and every other area round.
    """
    rules = {parse_color(key, palette): rule for key, rule in (colors or {}).items()}
    for rule in ({"form": form, "finish": finish}, *rules.values()):
        shape = rule.get("form", form)
        check_material("round" if shape == "auto" else shape, rule.get("finish", finish), rule.get("material"))
        if "texture" in rule:
            check_texture(rule["texture"])
    out = canvas.copy()
    out.mark_no_outline = out.mark_shadow = out.clip_to_opaque = False
    size = min(canvas.width, canvas.height)
    for color, mask in list(_regions(canvas)):
        rule = rules.get(color, {})
        if len(mask) < min_area:
            continue
        if rule.get("material"):
            shape = rule.get("form", form)
            shape = (None if material_named(rule["material"]).form != "round" else _natural_form(mask)) if shape == "auto" else shape
            ramp = surface_ramp(color, light, rule["material"])
            for (x, y), tone in material_mask(mask, size, rule["material"], shape, seed=int(rule.get("seed", 0))).items():
                paint(out, x, y, ramp, tone)
            continue
        how = rule.get("finish", finish)
        leafy = is_leafy(rule.get("texture"), size)
        ramp = leafy_ramp(color, light) if leafy else ramp_for(color, light, how)
        shape = rule.get("form", form)
        if shape == "auto":
            shape = _natural_form(mask)
        if leafy:  # leaves may spill over empty canvas, never over a neighbor
            tones = {key: tone for key, tone in leafy_mask(mask, size, rule["texture"], shape).items()
                     if key in mask or canvas.in_bounds(*key) and not canvas.get_pixel(*key)[3]}
            for x, y in mask - tones.keys():
                if any((x + dx, y + dy) not in mask and canvas.get_pixel(x + dx, y + dy)[3] for dx, dy in _NEAR):
                    tones[x, y] = 0  # the dark seam where leaves meet a trunk or a wall
                else:
                    out.pixels[y * out.width + x] = (0, 0, 0, 0)
        else:
            tones = shade_mask(mask, size, shape, how)
        if rule.get("texture") and not leafy:
            tones, marks = apply_texture(tones, size, rule["texture"], form=shape)
            for (x, y), mark in marks.items():
                paint_textured(out, x, y, texture_ramp(color, light), tones[x, y], mark)
            if marks:
                continue
        for (x, y), tone in tones.items():
            paint(out, x, y, ramp, tone)
    return out


def check_material(form: str, finish: str, material: str | None = None) -> None:
    if form not in FORMS:
        raise ValueError(f"form must be one of {', '.join(FORMS)}, not {form!r}")
    if finish not in FINISHES:
        raise ValueError(f"finish must be one of {', '.join(FINISHES)}, not {finish!r}")
    if material is not None:
        material_named(material)
    elif form in CUT_FORMS:
        raise ValueError(f"form {form!r} needs a material, such as \"material\": \"stone\"")
