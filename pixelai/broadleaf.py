"""Native-resolution broadleaf trees (oak, fruit, sakura): branch-led masses covered with leaf clusters."""

import random
from typing import Any
from pixelai.canvas import Canvas
from pixelai.color import RGBA, brighten, darken, parse_color
from pixelai import foliage as fo
from pixelai.greenery import GREEN, foliage_ramp
from pixelai.leafwork import blade_for, clumps, puff_mass


SAKURA_BANDS = ("#ffe1ed", "#f6a9c7", "#dc6c9f", "#923f76")


def _draw_fruit(local: Canvas, fx: int, fy: int, r: int, base: RGBA, hi: RGBA, sh: RGBA, leaf: RGBA) -> None:
    """Shaded fruit: top-left highlight, bottom-right shade, tiny stem leaf."""
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r:
                local.set_pixel(fx + dx, fy + dy, hi if dx + dy < -r // 2 else sh if dx + dy > r // 2 else base)
    # Apple cleft, short stem and offset leaf keep fruit legible beyond a red dot.
    local.set_pixel(fx, fy - r, sh)
    local.set_pixel(fx, fy - r - 1, (112, 75, 44, 255))
    local.set_pixel(fx + 1, fy - r - 1, leaf)
    if r >= 3:
        local.set_pixel(fx + 2, fy - r - 2, brighten(leaf, 1.3))
        local.set_pixel(fx - 1, fy - 1, (255, 225, 175, 255))


def _draw_orchard_fruit(
    local: Canvas, fx: int, fy: int, r: int, base: RGBA, leaf: RGBA, kind: str,
) -> None:
    highlight, shade = brighten(base, 1.30), darken(base, 0.65)
    eff_r = min(4, max(2, r))
    if kind == "apple":
        _draw_fruit(local, fx, fy, eff_r, base, highlight, shade, leaf)
        return
    # Pear: rounded lower belly + narrower upper neck
    for dy in range(-eff_r, eff_r + 1):
        row_r = max(1, eff_r - 1) if dy < 0 else eff_r
        for dx in range(-row_r, row_r + 1):
            if dx * dx + dy * dy <= row_r * row_r:
                col = highlight if dx + dy < -eff_r // 2 else (shade if dx + dy > eff_r // 2 else base)
                local.set_pixel(fx + dx, fy + dy, col)
    stem_y = fy - eff_r - 1
    local.set_pixel(fx, stem_y, (112, 75, 44, 255))
    local.draw_line(fx + 1, stem_y, fx + 2, stem_y - 1, brighten(leaf, 1.4))


def _draw_sakura(
    local: Canvas, palette: dict[str, RGBA], op: dict[str, Any], frame: int,
    blossom: list[RGBA],
) -> None:
    """Draw an open, branch-led cherry tree rather than a solid recolored broadleaf crown."""
    w, h = local.width, local.height
    rng = random.Random(int(op.get("seed", 29)))
    cx, foot = w // 2, h - max(7, h // 14)
    sway = (-1, 0, 1, 0)[frame % 4] if op.get("sway") else 0
    bark = [parse_color(c, palette) for c in op.get("bark_ramp", fo.BARK)]
    shadow = parse_color(op.get("shadow_color", fo.SHADOW), palette)

    if op.get("shadow", True):
        fo.draw_ground_shadow(local, cx, foot, w, shadow)

    # Low, split trunk with visible boughs: the key cherry-tree silhouette cue.
    trunk_top = int(h * 0.48)
    fo.draw_trunk(local, rng, cx, trunk_top, foot, max(4, w // 10), bark)
    branch_col = bark[2]
    unit = w / 64  # the layout below is authored on a 64px canvas
    for pts in (
        ((0, 12), (-10, -2), (-18, -8)), ((0, 8), (9, -5), (19, -10)), ((-4, 4), (-3, -10), (-8, -17)),
    ):
        spots = [(cx + round(a * unit) + (sway if b < 0 else 0), trunk_top + round(b * unit)) for a, b in pts]
        local.draw_line(*spots[0], *spots[1], branch_col)
        local.draw_line(*spots[1], *spots[2], branch_col)

    # Five airy blossom masses with gaps between them, each with its own light.
    puffs = [(cx + a * unit + sway + 0.5, h * b + 0.5, rx * unit, ry * unit)
             for a, b, rx, ry in ((-18, .29, 7, 5), (-7, .20, 8, 5), (7, .23, 8, 6), (18, .34, 7, 5), (-1, .36, 9, 5))]
    for (px, py), tone in _leafy_crown(puffs, w, int(op.get("seed", 29))).items():
        local.set_pixel(px, py, blossom[3 - min(3, tone)])

    local.mark_no_outline = True
    for i in range(max(3, w // 18)):
        phase = (frame + i * 2) % 8
        px = cx - w // 3 + ((i * 13 + phase * 3) % max(1, w // 2))
        py = int(h * .42) + ((i * 7 + phase * 4) % max(5, foot - int(h * .42)))
        local.set_pixel(px, py, blossom[i % 2])
    local.mark_no_outline = False


def _crown_puffs(cx: int, cy: int, rx: int, ry: int, rng: random.Random) -> list[tuple[float, float, float, float]]:
    """Offset branch crowns, back to front; they leave deep sky notches between the lower boughs."""
    handed = rng.choice((-1, 1))
    lobes = (
        (cx - int(rx * .45), cy + int(ry * .22), int(rx * .40)),
        (cx + int(rx * .48), cy + int(ry * .38), int(rx * .36)),
        (cx + handed * int(rx * .15), cy - int(ry * .53), int(rx * .43)),
        (cx - int(rx * .48), cy - int(ry * .30), int(rx * .36)),
        (cx + int(rx * .46), cy - int(ry * .08), int(rx * .39)),
        (cx - handed * int(rx * .14), cy + int(ry * .04), int(rx * .42)),
    )
    puffs = []
    for lx, ly, lr in lobes:
        lx += rng.randint(-max(1, rx // 9), max(1, rx // 9))
        ly += rng.randint(-max(1, ry // 8), max(1, ry // 8))
        lr = max(2, lr + rng.randint(-max(1, rx // 12), max(1, rx // 12))) + 0.5
        puffs.append((lx + 0.5, ly + 0.5, lr, lr))
    return puffs


def _leafy_crown(puffs, size: int, seed: int) -> dict[tuple[int, int], int]:
    """Weave leaf clusters over the masses: each one lit from above, the whole crown darker below."""
    mask, local = puff_mass(puffs)
    top, bottom = min(y for _, y in mask), max(y for _, y in mask) + 1

    def light(x, y):
        return max(0.8, 3.5 - 2.3 * (y - top) / (bottom - top) + 1.1 * local(x, y))
    return clumps(mask, light, blade_for("leaves", size, 0.8), seed=seed, glow=size >= 64)


def draw_broadleaf(canvas: Canvas, x: int, y: int, palette: dict[str, RGBA], op: dict[str, Any], frame: int = 0) -> None:
    """Draw an oak or fruit tree natively at (w, h); defaults to canvas size."""
    w, h = int(op.get("w", canvas.width)), int(op.get("h", canvas.height))
    variant = str(op.get("variant", "oak")).lower()
    raw_bands = op.get("band_colors")
    if raw_bands is None and isinstance(op.get("ramp"), (list, tuple)) and len(op["ramp"]) >= 4:
        r = op["ramp"]
        raw_bands = [r[-2], r[-3], r[1], r[0]] if len(r) >= 6 else [r[3], r[2], r[1], r[0]]
    if raw_bands is None and variant == "sakura" and "color" not in op:
        raw_bands = SAKURA_BANDS
    if raw_bands:
        colors = [parse_color(c, palette) for c in raw_bands]
        sunlit = colors[0]
    else:
        *shades, sunlit = foliage_ramp(parse_color(op.get("color", GREEN), palette), op.get("light", "warm"))
        colors = shades[::-1]
    bark = fo.get_bark(op, palette)
    seed = int(op.get("seed", 11 if variant == "oak" else 17))
    rng = random.Random(seed)
    local = Canvas(w, h)
    graph = None
    if "growth" in op:
        from pixelai.growth import build_growth_graph
        graph = build_growth_graph(w, h, seed, op["growth"])
        if "trunk_only" in op and type(op["trunk_only"]) is not bool:
            raise ValueError("trunk_only must be a boolean")
        local.attachments.append({"type": "growth_graph", **graph})
    if variant == "sakura" and graph is None:
        _draw_sakura(local, palette, op, frame, colors)
        canvas.blit(local, x, y)
        return
    # Reserve enough bottom margin for the 7px-tall ground shadow and its outline.
    cx, foot = w // 2, h - max(7, h // 14)
    if op.get("shadow", True):
        fo.draw_ground_shadow(local, cx, foot, w, parse_color(op.get("shadow_color", fo.SHADOW), palette))

    off = (-1, 0, 1, 0)[frame % 4] if op.get("sway") else 0
    rx, ry = int(w * 0.36), int(h * 0.28)
    cy = max(ry + 4, int(h * 0.38))
    if graph is not None:
        from pixelai.growth import crown_puffs, draw_growth_trunk
        draw_growth_trunk(local, graph, bark)
        if op.get("trunk_only", False):
            from pixelai.filters import _transform_attachment_points
            canvas.blit(local, x, y)
            canvas.attachments.extend(_transform_attachment_points(local.attachments, dx=x, dy=y))
            return
        puffs = crown_puffs(graph, w, h, seed, off)
    else:
        fo.draw_broadleaf_trunk(local, random.Random(seed ^ 0xACE), cx, cy, rx, ry, foot, bark)
        puffs = _crown_puffs(cx + off, cy, rx, ry, rng)
    stamped = _leafy_crown(puffs, w, seed)
    if graph is not None:
        stamped = {point: tone for point, tone in stamped.items() if 2 <= point[0] < w-2 and 2 <= point[1] < h-7}
    for (px, py) in stamped:  # crown cast shadow on the trunk
        for d in (1, 2, 3, 4):
            q = (px, py + d)
            if q not in stamped and 0 <= q[0] < w and 0 <= q[1] < h and local.get_pixel(*q) in bark[1:]:
                local.set_pixel(q[0], q[1], bark[0])
    for (px, py), b in stamped.items():
        if 0 <= px < w and 0 <= py < h:
            local.set_pixel(px, py, sunlit if b > 3 else colors[3 - b])

    if variant == "fruit":
        accent = parse_color(op.get("accent_color", "#d94e41"), palette)
        fruit = str(op.get("fruit", "apple")).lower()
        if fruit not in {"apple", "pear"}:
            raise ValueError(f"Unknown tree fruit: {fruit!r}; choose apple or pear")
        r = max(2, w // 20)
        limit = 5 if w < 96 else 7
        positions: list[tuple[int, int]] = []
        local.clip_to_opaque = True
        for _ in range(120):
            if len(positions) >= limit:
                break
            fx = cx + off + rng.randint(-int(rx * 0.65), int(rx * 0.65))
            fy = cy + rng.randint(-int(ry * 0.55), int(ry * 0.55))
            if any((fx - px) ** 2 + (fy - py) ** 2 < (2 * r + 3) ** 2 for px, py in positions):
                continue
            if all((fx + a, fy + b) in stamped for a, b in
                   ((-r, 1), (r, 1), (-r + 1, r), (r - 1, r), (0, -r), (2, -r - 3))):
                _draw_orchard_fruit(local, fx, fy, r, accent, colors[2], fruit)
                positions.append((fx, fy))
        local.clip_to_opaque = False
    elif variant == "sakura":
        # Bright blossom flecks break up the pink crown without dark internal linework.
        for _ in range(max(8, w // 5)):
            px = cx + off + rng.randint(-int(rx * 0.72), int(rx * 0.72))
            py = cy + rng.randint(-int(ry * 0.62), int(ry * 0.58))
            if (px, py) in stamped:
                local.set_pixel(px, py, colors[0])
                if (px + 1, py) in stamped and rng.random() < 0.55:
                    local.set_pixel(px + 1, py, colors[1])

        # A few falling petals make every wind frame distinct. They intentionally
        # remain outline-free so the external silhouette rule is not applied to dust-sized details.
        local.mark_no_outline = True
        for i in range(max(3, w // 18)):
            phase = (frame + i * 2) % 8
            px = cx - rx + ((i * 13 + phase * 3) % max(1, rx * 2))
            py = cy + ry // 3 + ((i * 7 + phase * 4) % max(5, foot - (cy + ry // 3)))
            local.set_pixel(px, py, colors[0 if i % 3 == 0 else 1])
        local.mark_no_outline = False
    canvas.blit(local, x, y)
    if graph is not None:
        from pixelai.filters import _transform_attachment_points
        canvas.attachments.extend(_transform_attachment_points(local.attachments, dx=x, dy=y))
