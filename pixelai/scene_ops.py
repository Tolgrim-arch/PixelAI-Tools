"""Procedural scene & environment ops."""

from __future__ import annotations

import math
from typing import Any

from .canvas import Canvas, RGBA
from .color import bayer_threshold, parse_color
from .organic import _hash2d, fbm


def _resolve_colors(raw: Any, default: list[RGBA], palette: dict[str, RGBA]) -> list[RGBA]:
    if not raw:
        return default
    if isinstance(raw, str):
        return [parse_color(raw, palette)]
    out: list[RGBA] = []
    for item in raw:
        if isinstance(item, str):
            out.append(parse_color(item, palette))
        elif isinstance(item, (list, tuple)) and len(item) >= 3:
            a = int(item[3]) if len(item) > 3 else 255
            out.append((int(item[0]), int(item[1]), int(item[2]), a))
    return out or default


def _blend_rgba(dst: RGBA, src: RGBA, alpha: float) -> RGBA:
    a = max(0.0, min(1.0, alpha))
    if dst[3] == 0:
        return (src[0], src[1], src[2], round(a * 255))
    return (
        round(dst[0] * (1.0 - a) + src[0] * a),
        round(dst[1] * (1.0 - a) + src[1] * a),
        round(dst[2] * (1.0 - a) + src[2] * a),
        255,
    )


def draw_sky(canvas: Canvas, spec: dict[str, Any], palette: dict[str, RGBA]) -> None:
    """Draw a banded horizon sky from y0 to y1."""
    cols = _resolve_colors(
        spec.get("colors") or spec.get("cols"),
        [(52, 86, 148, 255), (86, 134, 192, 255), (144, 186, 224, 255), (212, 228, 240, 255)],
        palette,
    )
    y0 = max(0, int(spec.get("y0", 0)))
    y1 = min(canvas.height, int(spec.get("y1", canvas.height)))
    dither_strip = float(spec.get("strip", 0.25))
    n = len(cols)
    span = max(1, y1 - y0)
    for y in range(y0, y1):
        v = (y - y0) / span
        pos = v * (n - 1)
        idx = int(pos)
        frac = pos - idx
        for x in range(canvas.width):
            c_idx = idx
            if dither_strip > 0 and idx < n - 1 and frac > (1.0 - dither_strip):
                t = (frac - (1.0 - dither_strip)) / dither_strip
                if bayer_threshold(x, y) < t:
                    c_idx = idx + 1
            canvas.set_pixel(x, y, cols[min(n - 1, c_idx)])


def draw_clouds(
    canvas: Canvas,
    spec: dict[str, Any],
    palette: dict[str, RGBA],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Draw sun-lit flat-bottomed cumulus clouds."""
    cols = _resolve_colors(
        spec.get("colors") or spec.get("cols"),
        [(136, 152, 178, 255), (192, 206, 222, 255), (242, 246, 250, 255)],
        palette,
    )
    base = int(spec.get("base", canvas.height // 2))
    h = max(4, int(spec.get("h", max(8, canvas.height // 4))))
    seed = int(spec.get("seed", 11))
    amount = float(spec.get("amount", 0.55))
    drift = float(spec.get("drift", 0.0)) * (frame_idx / max(1, total_frames))
    n_cols = len(cols)

    y_start = max(0, base - h)
    y_end = min(canvas.height, base)
    for y in range(y_start, y_end):
        yh = (base - y) / max(1, h)
        for x in range(canvas.width):
            n = fbm((x + drift) * 0.06, y * 0.09, octaves=3, seed=seed)
            thresh = (1.0 - amount) + 0.45 * (yh ** 1.4)
            if n < thresh:
                continue
            lit = yh * 0.65 + (n - thresh) * 1.4
            canvas.set_pixel(x, y, cols[max(0, min(n_cols - 1, int(lit * n_cols)))])


def draw_reflect(
    canvas: Canvas,
    spec: dict[str, Any],
    palette: dict[str, RGBA],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Mirror pixels above ``y0`` into animated rippled water from ``y0`` to ``y1``."""
    y0 = max(1, int(spec.get("y0", canvas.height // 2)))
    y1 = min(canvas.height, int(spec.get("y1", canvas.height)))
    cols = _resolve_colors(
        spec.get("colors") or spec.get("cols"),
        [(62, 112, 148, 255), (36, 72, 108, 255), (22, 46, 78, 255)],
        palette,
    )
    keep = float(spec.get("keep", 0.55))
    squash = float(spec.get("squash", 0.85))
    wob = float(spec.get("wob", 2.0))
    phase = (frame_idx / max(1, total_frames)) * math.pi * 2.0
    span = max(1, y1 - y0)
    n_cols = len(cols)
    w = canvas.width

    above = canvas.pixels[: y0 * w].copy()

    for y in range(y0, y1):
        dy = y - y0
        depth = dy / span
        water_col = cols[min(n_cols - 1, int(depth * n_cols))]
        src_y = y0 - 1 - int(dy / max(0.1, squash))
        ripple = math.sin(dy * 0.55 - phase) * wob * (0.35 + 0.65 * depth)
        for x in range(w):
            if 0 <= src_y < y0:
                sx = max(0, min(w - 1, round(x + ripple)))
                ref_px = above[src_y * w + sx]
                if ref_px[3] > 0:
                    mix_k = keep * (1.0 - 0.55 * depth)
                    canvas.set_pixel(x, y, _blend_rgba(water_col, ref_px, mix_k))
                    continue
            canvas.set_pixel(x, y, water_col)


def draw_mist(
    canvas: Canvas,
    spec: dict[str, Any],
    palette: dict[str, RGBA],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Draw translucent animated mist/spray over a region."""
    x0 = max(0, int(spec.get("x", 0)))
    y0 = max(0, int(spec.get("y", 0)))
    w = int(spec.get("w", canvas.width - x0))
    h = int(spec.get("h", canvas.height - y0))
    cols = _resolve_colors(spec.get("color") or spec.get("col"), [(225, 238, 248, 255)], palette)
    col = cols[0]
    strength = float(spec.get("strength", 0.45))
    seed = int(spec.get("seed", 23))
    t = (frame_idx / max(1, total_frames)) * 2.0

    for py in range(max(0, y0), min(canvas.height, y0 + h)):
        env_y = math.sin(((py - y0) / max(1, h)) * math.pi)
        for px in range(max(0, x0), min(canvas.width, x0 + w)):
            env_x = math.sin(((px - x0) / max(1, w)) * math.pi)
            n = fbm(px * 0.08 + t, py * 0.08, octaves=3, seed=seed)
            a = strength * env_x * env_y * max(0.0, (n - 0.25) / 0.75)
            if a > 0.05:
                canvas.set_pixel(px, py, _blend_rgba(canvas.get_pixel(px, py), col, a))


def _voronoi_crack(x: float, y: float, seed: int = 0) -> tuple[float, float]:
    ix, iy = math.floor(x), math.floor(y)
    f1, f2 = 1e9, 1e9
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            cx, cy = ix + ox, iy + oy
            px = cx + _hash2d(cx * 17 + seed, cy * 31 + seed)
            py = cy + _hash2d(cx * 29 + seed + 7, cy * 13 + seed + 3)
            d = math.hypot(x - px, y - py)
            if d < f1:
                f2 = f1
                f1 = d
            elif d < f2:
                f2 = d
    return f1, f2 - f1


def draw_rock_surface(canvas: Canvas, spec: dict[str, Any], palette: dict[str, RGBA]) -> None:
    """Voronoi cracked-block heightfield with directional slope lighting and optional moss."""
    x0 = max(0, int(spec.get("x", 0)))
    y0 = max(0, int(spec.get("y", 0)))
    w = int(spec.get("w", canvas.width - x0))
    h = int(spec.get("h", canvas.height - y0))
    sx = float(spec.get("sx", 0.12))
    sy = float(spec.get("sy", 0.14))
    seed = int(spec.get("seed", 5))
    crack = float(spec.get("crack", 0.14))
    cols = _resolve_colors(
        spec.get("colors") or spec.get("cols"),
        [(44, 48, 58, 255), (76, 84, 96, 255), (118, 128, 140, 255), (164, 174, 184, 255)],
        palette,
    )
    moss_cols = _resolve_colors(spec.get("moss"), [], palette) if spec.get("moss") else []
    n_cols = len(cols)

    def height_at(px: float, py: float) -> tuple[float, float]:
        _, edge = _voronoi_crack(px * sx, py * sy, seed)
        base = fbm(px * sx * 0.8, py * sy * 0.8, octaves=3, seed=seed + 19)
        crack_drop = max(0.0, 1.0 - edge / max(1e-4, crack))
        return base - crack_drop * 0.55, crack_drop

    for py in range(max(0, y0), min(canvas.height, y0 + h)):
        for px in range(max(0, x0), min(canvas.width, x0 + w)):
            hc, cdrop = height_at(px, py)
            hx, _ = height_at(px + 1, py)
            hy, _ = height_at(px, py + 1)
            lit = 0.55 - ((hx - hc) * 2.4 + (hy - hc) * 2.8) - cdrop * 0.45
            if moss_cols and (hy - hc) > 0.06 and cdrop < 0.25:
                canvas.set_pixel(px, py, moss_cols[max(0, min(len(moss_cols) - 1, int(lit * len(moss_cols))))])
            else:
                v = max(0.0, min(0.999, lit))
                canvas.set_pixel(px, py, cols[max(0, min(n_cols - 1, int(v * n_cols)))])


def generate_leaf_flicker_frames(
    still: Canvas,
    moved: Canvas,
    frames: int = 8,
    density: float = 0.35,
    max_y: int | None = None,
    seed: int = 9,
) -> list[Canvas]:
    """Generate ``frames`` subtle edge-only wind-flicker canvases between ``still`` and ``moved``.

    Only pixels that differ between ``still`` and ``moved`` (and have ``y <= max_y`` when
    ``max_y`` is set) flicker, keeping trunks and interior foliage rock-solid.
    """
    n_frames = max(1, int(frames))
    w, h = still.width, still.height
    y_limit = h - 1 if max_y is None else int(max_y)
    out_frames: list[Canvas] = []
    for f_idx in range(n_frames):
        frame = Canvas(w, h)
        for y in range(h):
            for x in range(w):
                sp = still.pixels[y * w + x]
                mp = moved.pixels[y * moved.width + x] if (x < moved.width and y < moved.height) else sp
                px = sp
                if y <= y_limit and sp != mp and _hash2d(x * 13 + f_idx * 7, y * 19 + seed) < density:
                    px = mp
                if px[3] > 0:
                    frame.set_pixel(x, y, px)
        out_frames.append(frame)
    return out_frames


def draw_leaf_flicker(
    canvas: Canvas,
    spec: dict[str, Any],
    defs: dict[str, Canvas],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Subtle edge-only leaf-pixel wind flicker between ``still`` and ``moved`` defs."""
    still_name = spec.get("still")
    moved_name = spec.get("moved")
    if not still_name or still_name not in defs:
        raise ValueError(f"leaf_flicker requires a valid 'still' def; got {still_name!r}")
    still = defs[still_name]
    moved = defs.get(moved_name) if moved_name else still
    ox = int(spec.get("x", 0))
    oy = int(spec.get("y", 0))
    density = float(spec.get("density", 0.35))
    seed = int(spec.get("seed", 9))
    max_y_raw = spec.get("max_y")
    y_limit = still.height - 1 if max_y_raw is None else int(max_y_raw)

    w, h = still.width, still.height
    for y in range(h):
        for x in range(w):
            sp = still.pixels[y * w + x]
            mp = moved.pixels[y * moved.width + x] if (moved and x < moved.width and y < moved.height) else sp
            px = sp
            if y <= y_limit and sp != mp and _hash2d(x * 13 + frame_idx * 7, y * 19 + seed) < density:
                px = mp
            if px[3] > 0:
                canvas.set_pixel(ox + x, oy + y, px)


def loop_noise(
    x: float,
    y: float,
    t: float,
    period: float = 1.0,
    speed: float = 1.0,
    octaves: int = 3,
    seed: int = 0,
) -> float:
    """Seamless looping 2D FBM noise whose value at t=period matches t=0 exactly."""
    phase = (2.0 * math.pi * t) / max(1e-6, float(period))
    ox = math.cos(phase) * speed
    oy = math.sin(phase) * speed
    val = 0.0
    amp = 0.5
    freq = 1.0
    norm = 0.0
    for i in range(max(1, int(octaves))):
        nx = x * freq + ox * (1.0 + i * 0.35)
        ny = y * freq + oy * (1.0 + i * 0.35)
        ix, iy = int(math.floor(nx)), int(math.floor(ny))
        fx, fy = nx - ix, ny - iy
        ux = fx * fx * (3.0 - 2.0 * fx)
        uy = fy * fy * (3.0 - 2.0 * fy)
        v00 = _hash2d(ix, iy + seed * 31 + i * 17)
        v10 = _hash2d(ix + 1, iy + seed * 31 + i * 17)
        v01 = _hash2d(ix, iy + 1 + seed * 31 + i * 17)
        v11 = _hash2d(ix + 1, iy + 1 + seed * 31 + i * 17)
        top = v00 + (v10 - v00) * ux
        bot = v01 + (v11 - v01) * ux
        val += (top + (bot - top) * uy) * amp
        norm += amp
        amp *= 0.5
        freq *= 2.0
    return val / max(1e-6, norm)


def draw_grass(
    canvas: Canvas,
    spec: dict[str, Any],
    palette: dict[str, RGBA],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Draw animated swaying grass blades along a ground line with seamless loop support."""
    x0 = int(spec.get("x0", 0))
    x1 = int(spec.get("x1", canvas.width))
    ground_y = int(spec.get("ground", canvas.height - 2))
    count = int(spec.get("count", max(8, (x1 - x0) // 2)))
    hmin = int(spec.get("hmin", 4))
    hmax = int(spec.get("hmax", 10))
    sway = float(spec.get("sway", 2.0))
    freq = float(spec.get("freq", 1.0))
    seed = int(spec.get("seed", 17))
    cols = _resolve_colors(
        spec.get("colors", spec.get("cols")),
        [(28, 77, 46, 255), (47, 122, 62, 255), (84, 168, 72, 255), (140, 212, 98, 255)],
        palette,
    )
    t = frame_idx / max(1, total_frames)

    for i in range(max(1, count)):
        r1 = _hash2d(i * 13 + seed, seed * 7 + 1)
        r2 = _hash2d(i * 17 + seed, seed * 11 + 3)
        bx = x0 + int(r1 * max(1, x1 - x0))
        bh = max(2, hmin + int(r2 * max(1, hmax - hmin + 1)))
        phase = 2.0 * math.pi * (t * freq + bx * 0.04)
        bend = math.sin(phase) * sway + (r1 - 0.5) * 1.2
        for s in range(bh):
            u = s / max(1, bh - 1)
            px = int(round(bx + bend * (u * u)))
            py = ground_y - s
            c_idx = min(len(cols) - 1, int(u * len(cols)))
            canvas.set_pixel(px, py, cols[c_idx])


def draw_branch_tree(
    canvas: Canvas,
    spec: dict[str, Any],
    palette: dict[str, RGBA],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Grow a procedural branching tree (oak, poplar, willow) with leaf clumps and optional wind."""
    cx = float(spec.get("x", canvas.width // 2))
    base_y = float(spec.get("base", canvas.height - 4))
    trunk_len = float(spec.get("trunk", max(10.0, canvas.height * 0.28)))
    width = float(spec.get("width", max(2.0, canvas.width * 0.06)))
    depth = max(1, min(6, int(spec.get("depth", 4))))
    spread = float(spec.get("spread", 0.55))
    decay = float(spec.get("decay", 0.72))
    up_bias = float(spec.get("up", 0.15))
    clump_r = float(spec.get("clump_r", max(4.0, trunk_len * 0.35)))
    hang = int(spec.get("hang", 0))
    wind = float(spec.get("wind", 0.0))
    seed = int(spec.get("seed", 23))

    bark_cols = _resolve_colors(
        spec.get("bark"),
        [(61, 38, 24, 255), (92, 59, 36, 255), (122, 81, 52, 255)],
        palette,
    )
    leaf_cols = _resolve_colors(
        spec.get("colors", spec.get("cols")),
        [(26, 71, 42, 255), (45, 110, 58, 255), (79, 160, 76, 255), (132, 201, 96, 255)],
        palette,
    )

    phase = (2.0 * math.pi * frame_idx) / max(1, total_frames)
    wind_dx = math.sin(phase) * wind
    tips: list[tuple[float, float, float]] = []

    def _draw_limb(x0: float, y0: float, x1: float, y1: float, w0: float, w1: float) -> None:
        steps = max(4, int(math.hypot(x1 - x0, y1 - y0) * 1.5))
        for i in range(steps + 1):
            u = i / steps
            px = x0 + (x1 - x0) * u
            py = y0 + (y1 - y0) * u
            rad = max(0.6, (w0 + (w1 - w0) * u) * 0.5)
            r_int = int(math.ceil(rad))
            for dy in range(-r_int, r_int + 1):
                for dx in range(-r_int, r_int + 1):
                    if dx * dx + dy * dy <= rad * rad:
                        c_idx = 0 if dx > 0 else (len(bark_cols) - 1 if dx < 0 else len(bark_cols) // 2)
                        canvas.set_pixel(int(round(px + dx)), int(round(py + dy)), bark_cols[c_idx])

    def _grow(x0: float, y0: float, angle: float, length: float, w: float, d: int, branch_id: int) -> None:
        x1 = x0 + math.cos(angle) * length + wind_dx * (depth - d + 1) * 0.35
        y1 = y0 + math.sin(angle) * length
        _draw_limb(x0, y0, x1, y1, w, max(1.0, w * 0.65))
        if d <= 1:
            tips.append((x1, y1, clump_r))
            return
        for side in (-1, 1):
            jitter = (_hash2d(branch_id * 11 + side * 3, d * 19 + seed) - 0.5) * 0.25
            next_angle = angle + side * spread + jitter
            # Pull toward vertical (-pi/2) according to up_bias
            next_angle = next_angle + (-math.pi * 0.5 - next_angle) * up_bias
            _grow(x1, y1, next_angle, length * decay, max(1.0, w * 0.65), d - 1, branch_id * 2 + (1 if side > 0 else 0))

    _grow(cx, base_y, -math.pi * 0.5, trunk_len, width, depth, 1)

    for idx, (tx, ty, rad) in enumerate(tips):
        r_int = int(math.ceil(rad))
        for dy in range(-r_int, r_int + 1):
            for dx in range(-r_int, r_int + 1):
                dist = math.hypot(dx, dy) / max(1.0, rad)
                if dist > 1.0:
                    continue
                edge_noise = _hash2d(int(tx) + dx + seed, int(ty) + dy + idx * 7)
                if dist > 0.78 and edge_noise < 0.45:
                    continue
                shade = max(0.0, min(0.999, 0.58 - (dx / max(1.0, rad)) * 0.25 - (dy / max(1.0, rad)) * 0.35 + (edge_noise - 0.5) * 0.18))
                c_idx = min(len(leaf_cols) - 1, int(shade * len(leaf_cols)))
                canvas.set_pixel(int(round(tx + dx)), int(round(ty + dy)), leaf_cols[c_idx])
        if hang > 0:
            for s in range(1, hang + 1):
                sx = int(round(tx + math.sin(phase + idx + s * 0.3) * (wind * 0.5 + 0.5)))
                sy = int(round(ty + s))
                canvas.set_pixel(sx, sy, leaf_cols[max(0, min(len(leaf_cols) - 1, 1 + (s % 2)))])


def draw_conifer(
    canvas: Canvas,
    spec: dict[str, Any],
    palette: dict[str, RGBA],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Draw a parametric pine/conifer tree with tiered boughs, bark trunk, wind sway, and optional distance haze."""
    cx = float(spec.get("x", canvas.width // 2))
    base_y = int(spec.get("base", canvas.height - 4))
    height = max(10, int(spec.get("height", spec.get("h", max(20, int(canvas.height * 0.65))))))
    rx = max(4.0, float(spec.get("rx", height * 0.32)))
    tiers = max(3, int(spec.get("tiers", max(4, height // 8))))
    wind = float(spec.get("wind", 0.0))
    haze = max(0.0, min(1.0, float(spec.get("haze", 0.0))))
    seed = int(spec.get("seed", 31))

    bark_cols = _resolve_colors(
        spec.get("bark"),
        [(56, 36, 22, 255), (84, 54, 34, 255), (110, 74, 48, 255)],
        palette,
    )
    leaf_cols = _resolve_colors(
        spec.get("colors", spec.get("cols")),
        [(20, 56, 38, 255), (34, 86, 54, 255), (56, 124, 72, 255), (96, 162, 92, 255)],
        palette,
    )
    haze_col = parse_color(spec["haze_col"], palette) if "haze_col" in spec else (168, 192, 214, 255)

    def _apply_haze(c: RGBA) -> RGBA:
        if haze <= 0.0:
            return c
        return _blend_rgba(c, haze_col, haze)

    phase = (2.0 * math.pi * frame_idx) / max(1, total_frames)
    trunk_h = max(3, int(height * 0.18))
    trunk_w = max(2, int(rx * 0.22))
    # Draw visible trunk base
    for y in range(base_y - trunk_h, base_y + 1):
        for dx in range(-trunk_w // 2, trunk_w // 2 + 1):
            c_idx = 0 if dx > 0 else (len(bark_cols) - 1 if dx < 0 else len(bark_cols) // 2)
            canvas.set_pixel(int(round(cx + dx)), y, _apply_haze(bark_cols[c_idx]))

    crown_bottom = base_y - trunk_h + 2
    crown_top = base_y - height
    crown_h = max(6, crown_bottom - crown_top)

    for y in range(crown_top, crown_bottom + 1):
        u = (y - crown_top) / max(1, crown_h)  # 0 at tip, 1 at base
        tier_pos = (u * tiers) % 1.0
        # Sawtooth bough profile: widens along each tier, steps inward at next tier
        bough = 0.55 + 0.45 * tier_pos
        half_w = max(1.0, rx * (0.12 + 0.88 * u) * bough)
        sway_x = math.sin(phase + (1.0 - u) * 1.4) * wind * (1.0 - u)
        x_start = int(math.floor(cx + sway_x - half_w))
        x_end = int(math.ceil(cx + sway_x + half_w))
        for x in range(x_start, x_end + 1):
            nx = (x - (cx + sway_x)) / max(1.0, half_w)
            n = _hash2d(x + seed, y * 3 + seed)
            if abs(nx) > 0.82 and n < 0.35:
                continue
            # Top-left light + slight tier shadow under each bough lip
            tier_shadow = -0.18 if tier_pos < 0.22 else 0.0
            shade = 0.56 - nx * 0.28 + (1.0 - u) * 0.20 + tier_shadow + (n - 0.5) * 0.16
            shade = max(0.0, min(0.999, shade))
            c_idx = min(len(leaf_cols) - 1, int(shade * len(leaf_cols)))
            canvas.set_pixel(x, y, _apply_haze(leaf_cols[c_idx]))


def draw_flow(
    canvas: Canvas,
    spec: dict[str, Any],
    palette: dict[str, RGBA],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Draw a general-purpose animated procedural flow (waterfall, steam, aura, geyser, or custom)."""
    preset = str(spec.get("preset", "steam")).lower()
    cx = float(spec.get("x", canvas.width // 2))
    ground = int(spec.get("ground", spec.get("y", canvas.height - 2)))
    height = max(6, int(spec.get("height", max(16, int(canvas.height * 0.7)))))
    width = max(3.0, float(spec.get("width", max(8.0, canvas.width * 0.22))))
    speed = float(spec.get("speed", 2.0))
    warp = float(spec.get("warp", 0.35 if preset in ("steam", "aura") else 0.15))
    calm = max(0.0, min(1.0, float(spec.get("calm", 0.25 if preset == "steam" else 0.5))))
    sway = float(spec.get("sway", 3.0 if preset == "steam" else 1.0))
    direction = str(spec.get("direction", "down" if preset == "waterfall" else "up")).lower()
    seed = int(spec.get("seed", 41))

    preset_defaults: dict[str, list[RGBA]] = {
        "waterfall": [(48, 108, 178, 255), (86, 158, 224, 255), (156, 214, 248, 255), (235, 248, 255, 255)],
        "steam": [(150, 158, 170, 255), (195, 202, 214, 255), (232, 236, 244, 255)],
        "aura": [(80, 42, 168, 255), (138, 76, 230, 255), (196, 146, 255, 255), (242, 226, 255, 255)],
        "geyser": [(66, 138, 198, 255), (134, 198, 238, 255), (218, 242, 255, 255)],
    }
    cols = _resolve_colors(
        spec.get("colors", spec.get("cols")),
        preset_defaults.get(preset, preset_defaults["steam"]),
        palette,
    )

    raw_alphas = spec.get("alpha")
    if isinstance(raw_alphas, list) and raw_alphas:
        alphas = [max(0.0, min(1.0, float(a))) for a in raw_alphas]
    elif preset == "steam":
        alphas = [0.28, 0.52, 0.78]
    elif preset == "aura":
        alphas = [0.35, 0.60, 0.82, 0.95]
    else:
        alphas = [0.75, 0.88, 0.96, 1.0]

    t = float(frame_idx)
    T = float(max(1, total_frames))
    flow_sign = -1.0 if direction == "down" else 1.0

    for step_y in range(height):
        h = step_y / max(1, height - 1)  # 0 at origin, 1 at far end
        y = (ground - step_y) if direction != "down" else (ground - height + 1 + step_y)
        if y < 0 or y >= canvas.height:
            continue

        # Width profile per preset
        if preset == "waterfall":
            half_w = width * (0.48 + 0.08 * math.sin(h * math.pi))
        elif preset == "geyser":
            half_w = width * (0.28 + 0.52 * (h ** 0.7))
        elif preset == "aura":
            half_w = width * (0.55 * math.sin(h * math.pi) ** 0.55 + 0.15 * (1.0 - h))
        else:  # steam / custom
            half_w = width * (0.22 + 0.65 * (h ** 0.85)) * (1.0 - 0.25 * (h ** 3))

        if half_w <= 0.5:
            continue

        sway_off = math.sin((2.0 * math.pi * t) / T + h * 3.1) * sway * h
        x0 = int(math.floor(cx + sway_off - half_w - 1))
        x1 = int(math.ceil(cx + sway_off + half_w + 1))

        for x in range(max(0, x0), min(canvas.width, x1 + 1)):
            dx = (x - (cx + sway_off)) / max(1.0, half_w)
            if abs(dx) > 1.15:
                continue
            wx = x * 0.12 + warp * h * math.sin(h * 5.0 + (2.0 * math.pi * t) / T)
            wy = y * 0.12 + flow_sign * (t / T) * speed
            n = loop_noise(wx, wy, t, T, speed=speed * 0.25, octaves=3, seed=seed)
            noise_weight = calm + (1.0 - calm) * h
            base_val = (1.0 - dx * dx) * (1.0 - 0.45 * (h ** 1.6))
            val = base_val + (n - 0.5) * 0.65 * noise_weight
            if val <= 0.18:
                continue
            norm = max(0.0, min(0.999, (val - 0.18) / 0.82))
            c_idx = min(len(cols) - 1, int(norm * len(cols)))
            a_idx = min(len(alphas) - 1, int(norm * len(alphas)))
            a = alphas[a_idx]
            dst = canvas.get_pixel(x, y)
            if dst[3] == 0:
                c = cols[c_idx]
                canvas.set_pixel(x, y, (c[0], c[1], c[2], max(1, int(round(255 * a)))))
            else:
                canvas.set_pixel(x, y, _blend_rgba(dst, cols[c_idx], a))


def tile_x(
    fn: Callable[[float], float],
    x: float,
    period: float,
    margin: float = 24.0,
) -> float:
    """Make a 1D scalar function periodic over ``[0, period)`` with smoothstep seam blending."""
    p = float(period)
    if p <= 0.0:
        return float(fn(x))
    xm = x % p
    m = max(1e-6, min(float(margin), p * 0.5))
    w = max(0.0, min(1.0, (xm - (p - m)) / m))
    if w <= 0.0:
        return float(fn(xm))
    s = w * w * (3.0 - 2.0 * w)
    return float(fn(xm)) * (1.0 - s) + float(fn(xm - p)) * s


def tile_2d(
    fn: Callable[[float, float], float],
    period: float,
    margin: float = 24.0,
) -> Callable[[float, float], float]:
    """Return a horizontally periodic 2D scalar function blended across ``period``."""
    def _wrapped(x: float, y: float) -> float:
        return tile_x(lambda xx: fn(xx, y), x, period, margin=margin)
    return _wrapped


def wrap_blit(dst: Canvas, src: Canvas, shift_x: int = 0, y_offset: int = 0) -> None:
    """Blit ``src`` onto ``dst`` wrapping horizontally with integer pixel shift."""
    if src.width <= 0 or src.height <= 0:
        return
    sw, sh = src.width, src.height
    for sy in range(sh):
        dy = sy + y_offset
        if dy < 0 or dy >= dst.height:
            continue
        for dx in range(dst.width):
            sx = (dx - shift_x) % sw
            px = src.get_pixel(sx, sy)
            if px[3] > 0:
                dst.set_pixel(dx, dy, px)


def blit_scaled(
    dst: Canvas,
    src: Canvas,
    shift_x: float = 0.0,
    scale: int = 1,
    y_offset: int = 0,
) -> None:
    """Blit ``src`` onto ``dst`` scaled by integer ``scale`` with smooth sub-pixel ``shift_x``.

    Keeps pixel blocks crisp at ``scale``x while allowing smooth fractional
    horizontal parallax motion across frames.
    """
    if src.width <= 0 or src.height <= 0:
        return
    s = max(1, int(scale))
    sw, sh = src.width, src.height
    # Convert shift in source-pixel units to destination-pixel units
    shift_px = int(round(shift_x * s))
    period = sw * s
    for dy in range(dst.height):
        rel_y = dy - y_offset
        if rel_y < 0:
            continue
        sy = rel_y // s
        if sy >= sh:
            continue
        for dx in range(dst.width):
            wrapped = (dx - shift_px) % period
            sx = wrapped // s
            px = src.get_pixel(sx, sy)
            if px[3] > 0:
                dst.set_pixel(dx, dy, px)


_BAYER4: tuple[float, ...] = tuple(
    (v + 0.5) / 16.0
    for v in (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)
)


def _band_index(v: float, n: int, x: int, y: int, strip: float = 0.33) -> int:
    """Map scalar v in [0, 1] to one of n palette bands with Bayer dithering strictly at band edges."""
    if n <= 1:
        return 0
    clamped = max(0.0, min(0.999999, v))
    scaled = clamped * (n - 1)
    lo = int(math.floor(scaled))
    frac = scaled - lo
    if strip <= 0.0:
        return min(n - 1, int(round(scaled)))
    half = min(0.5, strip * 0.5)
    if frac < 0.5 - half:
        return lo
    if frac > 0.5 + half:
        return min(n - 1, lo + 1)
    u = (frac - (0.5 - half)) / max(1e-6, 2.0 * half)
    thresh = _BAYER4[((y & 3) << 2) | (x & 3)]
    return min(n - 1, lo + (1 if u > thresh else 0))


def draw_field(
    canvas: Canvas,
    spec: dict[str, Any],
    palette: dict[str, RGBA],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Evaluate a procedural scalar field and map it to a color ramp with band-edge Bayer dithering."""
    mode = str(spec.get("mode", "radial")).lower()
    x0 = max(0, int(spec.get("x0", spec.get("x", 0))))
    y0 = max(0, int(spec.get("y0", spec.get("y", 0))))
    x1 = min(canvas.width, int(spec.get("x1", x0 + int(spec.get("w", canvas.width - x0)))))
    y1 = min(canvas.height, int(spec.get("y1", y0 + int(spec.get("h", canvas.height - y0)))))
    strip = float(spec.get("band_width", spec.get("strip", 0.33)))
    freq = float(spec.get("freq", 0.08))
    seed = int(spec.get("seed", 17))
    speed = float(spec.get("speed", 1.0))

    cols = _resolve_colors(
        spec.get("colors", spec.get("cols")),
        [(24, 32, 64, 255), (48, 86, 148, 255), (104, 168, 214, 255), (206, 238, 252, 255)],
        palette,
    )
    cx = float(spec.get("cx", (x0 + x1) * 0.5))
    cy = float(spec.get("cy", (y0 + y1) * 0.5))
    max_r = max(1.0, float(spec.get("radius", math.hypot(x1 - x0, y1 - y0) * 0.5)))
    t = float(frame_idx)
    T = float(max(1, total_frames))
    phase = (2.0 * math.pi * t) / T

    for y in range(y0, y1):
        for x in range(x0, x1):
            if mode == "radial":
                val = 1.0 - min(1.0, math.hypot(x - cx, y - cy) / max_r)
            elif mode == "linear":
                val = (y - y0) / max(1, y1 - y0 - 1)
            elif mode == "wave":
                val = 0.5 + 0.5 * math.sin((x * freq) + math.cos(y * freq) + phase * speed)
            elif mode == "rings":
                d = math.hypot(x - cx, y - cy) * freq
                val = 0.5 + 0.5 * math.sin(d * 2.0 - phase * speed)
            elif mode == "voronoi":
                f1, f2 = _voronoi_crack(x * freq, y * freq, seed=seed)
                val = max(0.0, min(1.0, f2 - f1))
            else:  # fbm
                val = loop_noise(x * freq, y * freq, t, T, speed=speed * 0.3, octaves=3, seed=seed)

            idx = _band_index(val, len(cols), x, y, strip=strip)
            canvas.set_pixel(x, y, cols[idx])


def draw_foliage(
    canvas: Canvas,
    op: dict[str, Any],
    palette: dict[str, RGBA],
    *,
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Draw multi-cluster shaded foliage canopies with directional light and band-edge dithering.

    Accepts explicit ``clusters`` as ``[[cx, cy, r], ...]`` or generates organic
    overlapping clusters from ``cx``, ``cy``, ``radius``, ``count``, and ``seed``.
    """
    raw_cols = op.get("colors") or op.get("cols") or ["#1b3b24", "#2d5e34", "#4a8a44", "#78b85a", "#b0db7e"]
    cols = [parse_color(c, palette) for c in raw_cols]
    if not cols:
        return

    seed = int(op.get("seed", 17))
    strip = float(op.get("strip", 0.35))
    raw_ld = op.get("light_dir", (-0.65, -0.75))
    ld_len = max(1e-6, math.hypot(float(raw_ld[0]), float(raw_ld[1])))
    lx, ly = float(raw_ld[0]) / ld_len, float(raw_ld[1]) / ld_len

    wind = float(op.get("wind", 0.0))
    phase = (2.0 * math.pi * float(frame_idx)) / float(max(1, total_frames))

    clusters: list[tuple[float, float, float]] = []
    if op.get("clusters"):
        for item in op["clusters"]:
            if isinstance(item, dict):
                clusters.append((float(item["cx"]), float(item["cy"]), max(1.0, float(item.get("r", 6.0)))))
            else:
                clusters.append((float(item[0]), float(item[1]), max(1.0, float(item[2]))))
    else:
        cx0 = float(op.get("cx", canvas.width * 0.5))
        cy0 = float(op.get("cy", canvas.height * 0.45))
        rad = max(2.0, float(op.get("radius", min(canvas.width, canvas.height) * 0.25)))
        count = max(1, int(op.get("count", 7)))
        for i in range(count):
            ang = (2.0 * math.pi * i) / count + (_hash2d(i, 1, seed) - 0.5) * 0.6
            dist = rad * (0.25 + 0.45 * _hash2d(i, 2, seed)) if i > 0 else 0.0
            cr = rad * (0.42 + 0.25 * _hash2d(i, 3, seed))
            clusters.append((cx0 + math.cos(ang) * dist, cy0 + math.sin(ang) * dist * 0.78, cr))

    for ci, (cx, cy, r) in enumerate(clusters):
        sway = math.sin(phase + ci * 0.9) * wind
        ccx = cx + sway
        x0 = max(0, int(math.floor(ccx - r - 2)))
        x1 = min(canvas.width, int(math.ceil(ccx + r + 2)))
        y0 = max(0, int(math.floor(cy - r - 2)))
        y1 = min(canvas.height, int(math.ceil(cy + r + 2)))
        depth_bias = (ci / max(1, len(clusters) - 1)) * 0.12 if len(clusters) > 1 else 0.0
        for y in range(y0, y1):
            for x in range(x0, x1):
                dx = (x - ccx) / r
                dy = (y - cy) / r
                n = fbm(x * 0.18, y * 0.18, octaves=2, seed=seed + ci * 7)
                dist2 = dx * dx + dy * dy + (n - 0.5) * 0.35
                if dist2 > 1.0:
                    continue
                z = math.sqrt(max(0.0, 1.0 - min(1.0, dx * dx + dy * dy)))
                ndotl = dx * lx + dy * ly + z * 0.55
                val = max(0.0, min(1.0, 0.42 + ndotl * 0.45 + (n - 0.5) * 0.22 + depth_bias))
                idx = _band_index(val, len(cols), x, y, strip=strip)
                canvas.set_pixel(x, y, cols[idx])


def draw_surface(
    canvas: Canvas,
    op: dict[str, Any],
    palette: dict[str, RGBA],
    *,
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Render a general procedural heightfield surface with finite-difference slope lighting.

    Modes: ``fbm`` (default), ``voronoi``, ``ridges``, ``dunes``, ``water``, ``terrace``.
    Supports optional upward-facing accent colors (``top_colors`` + ``top_threshold``)
    for moss, snow, or wave-crest foam, and seamless looping animation when ``speed != 0``.
    """
    mode = str(op.get("mode", "fbm")).lower()
    raw_cols = op.get("colors") or op.get("cols") or ["#2a3140", "#455269", "#6c7f99", "#9eb1c7", "#d2dfec"]
    cols = [parse_color(c, palette) for c in raw_cols]
    if not cols:
        return

    top_raw = op.get("top_colors")
    top_cols = [parse_color(c, palette) for c in top_raw] if top_raw else None
    top_thresh = float(op.get("top_threshold", 0.72))

    x0 = max(0, int(op.get("x0", op.get("x", 0))))
    y0 = max(0, int(op.get("y0", op.get("y", 0))))
    x1 = min(canvas.width, int(op.get("x1", x0 + int(op.get("w", canvas.width - x0)))))
    y1 = min(canvas.height, int(op.get("y1", y0 + int(op.get("h", canvas.height - y0)))))
    if x1 <= x0 or y1 <= y0:
        return

    scale = max(1e-4, float(op.get("scale", 0.08)))
    relief = float(op.get("relief", 2.2))
    strip = float(op.get("strip", 0.35))
    seed = int(op.get("seed", 29))
    speed = float(op.get("speed", 0.0))
    steps = max(2, int(op.get("steps", 5)))
    raw_ld = op.get("light_dir", (-0.6, -0.7, 0.5))
    lx = float(raw_ld[0])
    ly = float(raw_ld[1])
    lz = float(raw_ld[2]) if len(raw_ld) > 2 else 0.55
    ld_len = max(1e-6, math.sqrt(lx * lx + ly * ly + lz * lz))
    lx, ly, lz = lx / ld_len, ly / ld_len, lz / ld_len

    t = float(frame_idx)
    T = float(max(1, total_frames))
    phase = (2.0 * math.pi * t) / T

    def _rock_facet(px: float, py: float, ax: float, ay: float, ss: int, crack_w: float, tilt_s: float) -> tuple[float, float]:
        ux, uy = px / max(1e-4, ax), py / max(1e-4, ay)
        ix, iy = math.floor(ux), math.floor(uy)
        f1, f2 = 9.0, 9.0
        cx, cy = ix, iy
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                gx, gy = ix + dx, iy + dy
                vx = gx + _hash2d(gx, gy, ss)
                vy = gy + _hash2d(gx, gy, ss + 1)
                d = math.hypot(ux - vx, uy - vy)
                if d < f1:
                    f2 = f1
                    f1 = d
                    cx, cy = gx, gy
                elif d < f2:
                    f2 = d
        edge = f2 - f1
        tx = (_hash2d(cx, cy, ss + 3) - 0.5) * tilt_s
        ty = (_hash2d(cx, cy, ss + 4) - 0.62) * tilt_s
        h_val = tx * (ux - cx) + ty * (uy - cy) + _hash2d(cx, cy, ss + 2) * 0.35
        c_val = max(0.0, 1.0 - edge / max(1e-4, crack_w))
        return h_val, c_val

    rock_sx = float(op.get("sx", 28.0))
    rock_sy = float(op.get("sy", 14.0))
    rock_crack = float(op.get("crack", 0.12))
    rock_tilt = float(op.get("tilt", 1.3))
    rock_warp = float(op.get("warp", 10.0))
    rock_sub = float(op.get("sub", 0.45))
    ao_strength = float(op.get("ao", 0.55 if mode == "rock" else 0.0))

    def _height(px: float, py: float) -> float:
        ux, uy = px * scale, py * scale
        if mode == "rock":
            wx = px + (fbm(px * 0.03, py * 0.03, octaves=2, seed=seed + 11) - 0.5) * rock_warp * 2.0
            wy = py + (fbm(px * 0.03, py * 0.03, octaves=2, seed=seed + 13) - 0.5) * rock_warp
            ah, ac = _rock_facet(wx, wy, rock_sx, rock_sy, seed, rock_crack, rock_tilt)
            bh, bc = _rock_facet(wx, wy, rock_sx * 0.42, rock_sy * 0.5, seed + 20, rock_crack, rock_tilt)
            keep = max(0.0, min(1.0, (fbm(px * 0.05, py * 0.05, octaves=2, seed=seed + 15) - 0.5) * 4.0 + 0.5))
            h_val = (
                ah
                + bh * rock_sub * 0.6
                + fbm(px * 0.012, py * 0.02, octaves=2, seed=seed + 5) * 1.2
                + fbm(px * 0.09, py * 0.09, octaves=3, seed=seed + 7) * 0.35
                + fbm(px * 0.4, py * 0.4, octaves=2, seed=seed + 9) * 0.07
            )
            h_val -= ac * 0.5 * (0.5 + 0.5 * fbm(px * 0.07, py * 0.07, octaves=2, seed=seed + 17)) + bc * 0.3 * keep
            return max(0.0, min(1.0, 0.35 + h_val * 0.45))
        if mode == "voronoi":
            f1, f2 = _voronoi_crack(ux, uy, seed=seed)
            return max(0.0, min(1.0, f2 - f1))
        if mode == "ridges":
            n = fbm(ux, uy, octaves=3, seed=seed)
            return 1.0 - abs(2.0 * n - 1.0)
        if mode == "dunes":
            w = math.sin(ux * 2.4 + fbm(ux * 0.7, uy * 0.7, octaves=2, seed=seed) * 3.0)
            return 0.5 + 0.5 * w
        if mode == "water":
            w1 = math.sin(ux * 3.0 + phase * (speed or 1.0) + math.cos(uy * 2.2) * 0.8)
            w2 = loop_noise(ux * 1.4, uy * 1.8, t, T, speed=(speed or 0.5) * 0.4, octaves=2, seed=seed)
            return 0.5 + 0.28 * w1 + 0.22 * (w2 * 2.0 - 1.0)
        if mode == "terrace":
            n = fbm(ux, uy, octaves=3, seed=seed)
            return math.floor(n * steps) / float(steps)
        # default: fbm
        if speed != 0.0 and total_frames > 1:
            return loop_noise(ux, uy, t, T, speed=speed * 0.35, octaves=3, seed=seed)
        return fbm(ux, uy, octaves=3, seed=seed)

    for y in range(y0, y1):
        for x in range(x0, x1):
            hc = _height(float(x), float(y))
            hx = (_height(float(x + 1), float(y)) - _height(float(x - 1), float(y))) * relief
            hy = (_height(float(x), float(y + 1)) - _height(float(x), float(y - 1))) * relief
            nlen = math.sqrt(hx * hx + hy * hy + 1.0)
            nx, ny, nz = -hx / nlen, -hy / nlen, 1.0 / nlen
            ndotl = nx * lx + ny * ly + nz * lz
            lit = max(0.0, min(1.0, 0.25 + 0.5 * ndotl + 0.25 * hc))
            if ao_strength > 0.0:
                avg_nb = (
                    _height(float(x - 3), float(y))
                    + _height(float(x + 3), float(y))
                    + _height(float(x), float(y - 3))
                    + _height(float(x), float(y + 3))
                ) * 0.25
                ao = max(0.0, min(1.0, 0.55 + (hc - avg_nb) * 2.2))
                lit = max(0.0, min(1.0, lit * ((1.0 - ao_strength) + ao_strength * ao)))

            if top_cols and hc >= top_thresh and ny <= 0.15:
                t_val = max(0.0, min(1.0, (hc - top_thresh) / max(1e-4, 1.0 - top_thresh) * 0.5 + lit * 0.5))
                idx = _band_index(t_val, len(top_cols), x, y, strip=strip)
                canvas.set_pixel(x, y, top_cols[idx])
            else:
                idx = _band_index(lit, len(cols), x, y, strip=strip)
                canvas.set_pixel(x, y, cols[idx])


def draw_limb(
    canvas: Canvas,
    spec: dict[str, Any],
    palette: dict[str, RGBA],
) -> None:
    """Draw a tapered organic limb/branch/trunk segment with cylindrical shading and band-edge dithering."""
    x0 = float(spec.get("x0", 0.0))
    y0 = float(spec.get("y0", 0.0))
    x1 = float(spec.get("x1", x0))
    y1 = float(spec.get("y1", y0 - 16.0))
    w0 = max(0.5, float(spec.get("w0", spec.get("width0", 3.0))))
    w1 = max(0.5, float(spec.get("w1", spec.get("width1", 1.5))))
    strip = float(spec.get("strip", spec.get("dither_strip", 0.33)))
    light = spec.get("light_dir", spec.get("light", [-0.7, -0.7]))
    lx = float(light[0]) if isinstance(light, (list, tuple)) and len(light) >= 2 else -0.7
    ly = float(light[1]) if isinstance(light, (list, tuple)) and len(light) >= 2 else -0.7
    llen = math.hypot(lx, ly) or 1.0
    lx /= llen
    ly /= llen

    cols = _resolve_colors(
        spec.get("colors", spec.get("cols", spec.get("bark"))),
        [(61, 38, 24, 255), (92, 59, 36, 255), (122, 81, 52, 255), (156, 108, 72, 255)],
        palette,
    )

    dx = x1 - x0
    dy = y1 - y0
    seg_len = math.hypot(dx, dy)
    if seg_len < 1e-4:
        tx, ty = 0.0, -1.0
    else:
        tx, ty = dx / seg_len, dy / seg_len
    nx, ny = -ty, tx
    if nx * lx + ny * ly < 0.0:
        nx, ny = -nx, -ny

    max_r = max(w0, w1) + 1.0
    bx0 = max(0, int(math.floor(min(x0, x1) - max_r)))
    by0 = max(0, int(math.floor(min(y0, y1) - max_r)))
    bx1 = min(canvas.width - 1, int(math.ceil(max(x0, x1) + max_r)))
    by1 = min(canvas.height - 1, int(math.ceil(max(y0, y1) + max_r)))

    len_sq = dx * dx + dy * dy
    for py in range(by0, by1 + 1):
        for px in range(bx0, bx1 + 1):
            rx = px - x0
            ry = py - y0
            u = 0.0 if len_sq < 1e-6 else max(0.0, min(1.0, (rx * dx + ry * dy) / len_sq))
            cx = x0 + dx * u
            cy = y0 + dy * u
            ox = px - cx
            oy = py - cy
            rad = w0 + (w1 - w0) * u
            dist = math.hypot(ox, oy)
            if dist <= rad:
                side = (ox * nx + oy * ny) / max(0.5, rad)
                v = max(0.0, min(1.0, 0.5 + 0.5 * side))
                idx = _band_index(v, len(cols), px, py, strip=strip)
                canvas.set_pixel(px, py, cols[idx])






