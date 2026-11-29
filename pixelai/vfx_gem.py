"""Procedural game effects & 3D ray-traced cut gem."""

from __future__ import annotations

import math
from typing import Any

from .canvas import Canvas, RGBA
from .color import bayer_threshold, parse_color
from .organic import _hash2d, fbm

RUBY_PALETTE: list[RGBA] = [
    (40, 4, 14, 255),
    (96, 10, 26, 255),
    (168, 18, 42, 255),
    (224, 42, 68, 255),
    (255, 118, 138, 255),
    (255, 210, 220, 255),
    (255, 255, 255, 255),
]

HELLFIRE_PALETTE: list[RGBA] = [
    (30, 6, 6, 255),
    (110, 18, 8, 255),
    (180, 40, 10, 255),
    (222, 80, 14, 255),
    (244, 124, 22, 255),
    (252, 172, 40, 255),
    (255, 214, 90, 255),
    (255, 244, 186, 255),
    (255, 255, 255, 255),
]

BREATH_PALETTE: list[RGBA] = [
    (120, 40, 12, 255),
    (210, 100, 24, 255),
    (255, 170, 40, 255),
    (255, 214, 90, 255),
    (255, 240, 170, 255),
    (255, 252, 226, 255),
    (255, 255, 255, 255),
]

NOVA_SMOKE_PALETTE: list[RGBA] = [
    (18, 42, 34, 255),
    (34, 86, 62, 255),
    (66, 148, 96, 255),
    (126, 212, 138, 255),
    (204, 248, 198, 255),
    (255, 255, 255, 255),
]


def _resolve_colors(raw: Any, default: list[RGBA], palette: dict[str, RGBA]) -> list[RGBA]:
    if not raw:
        return default
    out: list[RGBA] = []
    for item in raw:
        if isinstance(item, str):
            out.append(parse_color(item, palette))
        elif isinstance(item, (list, tuple)) and len(item) >= 3:
            a = int(item[3]) if len(item) > 3 else 255
            out.append((int(item[0]), int(item[1]), int(item[2]), a))
    return out or default


def _build_gem_planes(phi: float, tilt_deg: float, lean_deg: float):
    n_sides = 8
    r_table, y_table = 0.56, 0.42
    r_girdle, y_girdle = 1.0, 0.08
    y_culet = -0.82

    table_v = [(r_table * math.cos(2 * math.pi * i / n_sides), y_table, r_table * math.sin(2 * math.pi * i / n_sides)) for i in range(n_sides)]
    girdle_v = [(r_girdle * math.cos(2 * math.pi * (i + 0.5) / n_sides), y_girdle, r_girdle * math.sin(2 * math.pi * (i + 0.5) / n_sides)) for i in range(n_sides)]
    culet = (0.0, y_culet, 0.0)
    top_c = (0.0, y_table, 0.0)

    tris = []
    for i in range(n_sides):
        ni = (i + 1) % n_sides
        tris.append((top_c, table_v[i], table_v[ni]))
        tris.append((table_v[i], girdle_v[i], table_v[ni]))
        tris.append((table_v[ni], girdle_v[i], girdle_v[ni]))
        tris.append((girdle_v[i], culet, girdle_v[ni]))

    ti, le = math.radians(tilt_deg), math.radians(lean_deg)
    cy, sy = math.cos(phi), math.sin(phi)
    cx, sx = math.cos(ti), math.sin(ti)
    cz, sz = math.cos(le), math.sin(le)

    def rot(v):
        x = v[0] * cy + v[2] * sy
        z = -v[0] * sy + v[2] * cy
        y2 = v[1] * cx - z * sx
        z2 = v[1] * sx + z * cx
        return (x * cz - y2 * sz, x * sz + y2 * cz, z2)

    planes = []
    for t0, t1, t2 in tris:
        a, b, c = rot(t0), rot(t1), rot(t2)
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        nl = math.hypot(nx, ny, nz)
        if nl < 1e-8:
            continue
        nx, ny, nz = nx / nl, ny / nl, nz / nl
        mx, my, mz = (a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0, (a[2] + b[2] + c[2]) / 3.0
        if nx * mx + ny * my + nz * mz < 0:
            nx, ny, nz = -nx, -ny, -nz
        dup = False
        for pn, pp in planes:
            if pn[0] * nx + pn[1] * ny + pn[2] * nz > 0.9999:
                if abs(pn[0] * (a[0] - pp[0]) + pn[1] * (a[1] - pp[1]) + pn[2] * (a[2] - pp[2])) < 1e-5:
                    dup = True
                    break
        if not dup:
            planes.append(((nx, ny, nz), a))
    return planes


def _gem_env(dx: float, dy: float, dz: float) -> float:
    v = 0.08
    if dy > 0.55:
        v += 1.8 * ((dy - 0.55) / 0.45) ** 2
    if dx < -0.35 and dy > 0.1:
        v += 2.6 * min(1.0, (-dx - 0.35) * 2.0)
    if dx > 0.45 and abs(dy) < 0.35:
        v += 1.4
    if dz > 0.65:
        v += 1.1
    return v


def draw_gem(
    canvas: Canvas,
    spec: dict[str, Any],
    palette: dict[str, RGBA],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Render a 3D ray-traced faceted cut gem onto ``canvas``."""
    cx = int(spec.get("x", canvas.width // 2))
    cy = int(spec.get("y", canvas.height // 2))
    size = max(8, int(spec.get("size", min(canvas.width, canvas.height))))
    cols = _resolve_colors(spec.get("colors") or spec.get("cols"), RUBY_PALETTE, palette)
    sigma = spec.get("sigma", [0.32, 5.5, 4.2])
    ior = float(spec.get("ior", 1.77))
    tilt = float(spec.get("tilt", 22.0))
    lean = float(spec.get("lean", 0.0))
    exposure = float(spec.get("exposure", 1.35))
    ss = max(1, min(3, int(spec.get("ss", 2))))
    phi = math.radians(float(spec["angle"])) if "angle" in spec else (frame_idx / max(1, total_frames)) * math.pi * 2.0

    planes = _build_gem_planes(phi, tilt, lean)
    r0 = ((ior - 1.0) / (ior + 1.0)) ** 2
    scale = size / 2.45
    x0 = cx - size // 2
    y0 = cy - size // 2

    def refract(d, n, eta):
        c = -(d[0] * n[0] + d[1] * n[1] + d[2] * n[2])
        k = 1.0 - eta * eta * (1.0 - c * c)
        if k < 0.0:
            return None
        s = eta * c - math.sqrt(k)
        return (d[0] * eta + n[0] * s, d[1] * eta + n[1] * s, d[2] * eta + n[2] * s)

    def reflect(d, n):
        k = -2.0 * (d[0] * n[0] + d[1] * n[1] + d[2] * n[2])
        return (d[0] + n[0] * k, d[1] + n[1] * k, d[2] + n[2] * k)

    def trace(ox, oy, oz):
        d = (0.0, 0.0, -1.0)
        tin, tout = -1e9, 1e9
        nin = None
        for pn, pp in planes:
            dn = pn[0] * d[0] + pn[1] * d[1] + pn[2] * d[2]
            if abs(dn) < 1e-9:
                continue
            t = (pn[0] * (pp[0] - ox) + pn[1] * (pp[1] - oy) + pn[2] * (pp[2] - oz)) / dn
            if dn < 0:
                if t > tin:
                    tin = t
                    nin = pn
            elif t < tout:
                tout = t
        if tin > tout or nin is None:
            return None
        cos_i = 1.0 + (d[0] * nin[0] + d[1] * nin[1] + d[2] * nin[2])
        fr = r0 + (1.0 - r0) * (cos_i ** 5)
        e_ref = _gem_env(*reflect(d, nin))
        col = [fr * e_ref, fr * e_ref, fr * e_ref]
        px, py, pz = ox + d[0] * tin, oy + d[1] * tin, oz + d[2] * tin
        dir_v = refract(d, nin, 1.0 / ior)
        thr = [1.0 - fr, 1.0 - fr, 1.0 - fr]
        for _ in range(5):
            if dir_v is None:
                break
            te, ne = 1e9, None
            for pn, pp in planes:
                dn = pn[0] * dir_v[0] + pn[1] * dir_v[1] + pn[2] * dir_v[2]
                if dn > 1e-6:
                    t = (pn[0] * (pp[0] - px) + pn[1] * (pp[1] - py) + pn[2] * (pp[2] - pz)) / dn
                    if 1e-6 < t < te:
                        te = t
                        ne = pn
            if ne is None:
                break
            for c_i in range(3):
                thr[c_i] *= math.exp(-float(sigma[c_i]) * te)
            px += dir_v[0] * te
            py += dir_v[1] * te
            pz += dir_v[2] * te
            in_n = (-ne[0], -ne[1], -ne[2])
            od = refract(dir_v, in_n, ior)
            if od is not None:
                re = r0 + (1.0 - r0) * ((1.0 - abs(od[0] * ne[0] + od[1] * ne[1] + od[2] * ne[2])) ** 5)
                eo = _gem_env(*od)
                for c_i in range(3):
                    col[c_i] += thr[c_i] * (1.0 - re) * eo
                    thr[c_i] *= re
            dir_v = reflect(dir_v, in_n)
        return col

    for py in range(size):
        gy = y0 + py
        if gy < 0 or gy >= canvas.height:
            continue
        for px in range(size):
            gx = x0 + px
            if gx < 0 or gx >= canvas.width:
                continue
            acc = [0.0, 0.0, 0.0]
            hits = 0
            for j in range(ss):
                for i in range(ss):
                    ox = (px + (i + 0.5) / ss - size / 2.0) / scale
                    oy = -(py + (j + 0.5) / ss - size / 2.0) / scale
                    c = trace(ox, oy, 10.0)
                    if c is not None:
                        hits += 1
                        acc[0] += c[0]
                        acc[1] += c[1]
                        acc[2] += c[2]
            if hits * 2 < ss * ss:
                continue
            rgb = [((1.0 - math.exp(-(acc[k] / hits) * exposure)) ** (1.0 / 2.2)) * 255.0 for k in range(3)]
            best = min(
                range(len(cols)),
                key=lambda k: 2.0 * (rgb[0] - cols[k][0]) ** 2 + 4.0 * (rgb[1] - cols[k][1]) ** 2 + 3.0 * (rgb[2] - cols[k][2]) ** 2,
            )
            canvas.set_pixel(gx, gy, cols[best])


def draw_hellfire(
    canvas: Canvas,
    spec: dict[str, Any],
    palette: dict[str, RGBA],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Classic Doom-style rising wall-of-fire heat-grid simulation."""
    x0 = int(spec.get("x", 0))
    w = max(4, int(spec.get("w", canvas.width - x0)))
    h = max(4, int(spec.get("h", canvas.height)))
    ground = int(spec.get("ground", canvas.height))
    y0 = ground - h
    cols = _resolve_colors(spec.get("colors") or spec.get("cols"), HELLFIRE_PALETTE, palette)
    power = float(spec.get("power", 1.0))
    cool = float(spec.get("cool", 1.6))
    seed = int(spec.get("seed", 7))
    steps = int(spec.get("steps", 18 + frame_idx * 3))

    grid = [[0.0] * w for _ in range(h)]
    for s in range(steps):
        for x in range(w):
            n = _hash2d(x + seed * 31, s * 17 + seed)
            grid[h - 1][x] = max(0.0, min(1.0, power * (0.75 + 0.25 * n)))
        for y in range(h - 1):
            for x in range(w):
                r = _hash2d(x * 13 + s * 7, y * 19 + seed)
                dx = -1 if r < 0.3 else (1 if r > 0.7 else 0)
                sx = max(0, min(w - 1, x + dx))
                decay = (0.04 + 0.08 * _hash2d(x * 5 + y * 11, s + seed)) * cool
                grid[y][x] = max(0.0, grid[y + 1][sx] - decay)

    n_cols = len(cols)
    for y in range(h):
        gy = y0 + y
        if gy < 0 or gy >= canvas.height:
            continue
        for x in range(w):
            gx = x0 + x
            if gx < 0 or gx >= canvas.width:
                continue
            v = grid[y][x]
            if v < 0.08:
                continue
            canvas.set_pixel(gx, gy, cols[min(n_cols - 1, max(0, int(v * n_cols)))])


def draw_fire_breath(
    canvas: Canvas,
    spec: dict[str, Any],
    palette: dict[str, RGBA],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Directional cone fire-breath effect from mouth (hx, hy) between angle_a and angle_b."""
    hx = float(spec.get("hx", spec.get("x", 8)))
    hy = float(spec.get("hy", spec.get("y", canvas.height // 2)))
    length = max(8.0, float(spec.get("length", 40.0)))
    angle_a = math.radians(float(spec.get("angle_a", -18.0)))
    angle_b = math.radians(float(spec.get("angle_b", 18.0)))
    open_amt = max(0.05, min(1.0, float(spec.get("open", 1.0))))
    floor_y = int(spec.get("floor", canvas.height))
    cols = _resolve_colors(spec.get("colors") or spec.get("cols"), BREATH_PALETTE, palette)
    seed = int(spec.get("seed", 13))
    t = float(spec.get("t", frame_idx / max(1, total_frames)))

    mid_a = 0.5 * (angle_a + angle_b)
    half_span = max(0.05, 0.5 * abs(angle_b - angle_a) * open_amt)
    n_cols = len(cols)

    for py in range(min(canvas.height, floor_y)):
        for px in range(canvas.width):
            dx, dy = px - hx, py - hy
            dist = math.hypot(dx, dy)
            if dist < 1.0 or dist > length:
                continue
            ang = math.atan2(dy, dx)
            da = abs(((ang - mid_a + math.pi) % (2.0 * math.pi)) - math.pi)
            span = half_span * (0.4 + 0.8 * (dist / length))
            if da > span:
                continue
            radial = 1.0 - (dist / length)
            angular = 1.0 - (da / max(1e-5, span))
            n = fbm(px * 0.14 - t * 6.0 * math.cos(mid_a), py * 0.14 - t * 6.0 * math.sin(mid_a), octaves=3, seed=seed)
            heat = radial * 0.65 + angular * 0.35 + (n - 0.5) * 0.45
            if heat < 0.22:
                continue
            v = max(0.0, min(0.999, (heat - 0.22) / 0.78))
            idx = max(0, min(n_cols - 1, int(v * (n_cols - 1) + (bayer_threshold(px, py) - 0.5) * 0.45)))
            canvas.set_pixel(px, py, cols[idx])


def draw_nova_smoke(
    canvas: Canvas,
    spec: dict[str, Any],
    palette: dict[str, RGBA],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Multi-phase smoke explosion (gather, light column, shock rings, rising dome & plumes)."""
    cx = float(spec.get("x", canvas.width / 2.0))
    ground = float(spec.get("ground", canvas.height - 4))
    scale = float(spec.get("scale", 0.35))
    te = float(spec.get("te", (frame_idx / max(1, total_frames)) * 2.4))
    cols = _resolve_colors(spec.get("colors") or spec.get("cols"), NOVA_SMOKE_PALETTE, palette)
    seed = int(spec.get("seed", 42))
    n_cols = len(cols)

    max_r = 90.0 * scale
    dome_r = max_r * min(1.0, te * 1.15)
    fade = max(0.0, 1.0 - max(0.0, te - 1.6) / 1.0)
    if fade <= 0.01:
        return

    for py in range(canvas.height):
        if py > ground:
            continue
        for px in range(canvas.width):
            dx = px - cx
            dy = ground - py
            dist = math.hypot(dx, dy * 1.15)
            val = 0.0
            if te < 0.9:
                col_w = max(2.0, (14.0 * scale) * (1.0 - te / 0.9))
                if abs(dx) < col_w:
                    val = max(val, (1.0 - abs(dx) / col_w) * (1.0 - te / 0.9) * 1.2)
            ring_r = te * 110.0 * scale
            if abs(dist - ring_r) < 3.5 * scale and te < 1.2:
                val = max(val, (1.0 - te / 1.2) * 0.9)
            if dome_r > 1.0 and dist < dome_r * 1.35:
                n = fbm(px * 0.09, (py + te * 18.0) * 0.09, octaves=3, seed=seed)
                smoke = (1.0 - dist / max(1.0, dome_r)) + (n - 0.45) * 0.65
                val = max(val, smoke * fade)

            if val < 0.18:
                continue
            v = max(0.0, min(0.999, (val - 0.18) / 0.82))
            idx = max(0, min(n_cols - 1, int(v * (n_cols - 1) + (bayer_threshold(px, py) - 0.5) * 0.35)))
            canvas.set_pixel(px, py, cols[idx])


def volley_beams(
    width_px: int,
    height_px: int,
    count: int = 3,
    *,
    t0: float = 0.0,
    gap: float = 0.12,
    beam_width: float = 4.0,
    warn_dur: float = 0.35,
    fire_dur: float = 0.50,
    origin_x: float | None = None,
    origin_y: float | None = None,
    target_x: float | None = None,
    target_y: float | None = None,
    spread: float = 0.0,
    seed: int = 7,
) -> list[dict[str, float]]:
    """Build a staggered multi-beam volley schedule for ``draw_beams``.

    If ``origin_x``/``origin_y`` or ``target_x``/``target_y`` are given, beams fan
    around the anchor using ``spread`` (in pixels); otherwise beams are distributed
    evenly across the canvas width from top to bottom.
    """
    n = max(1, int(count))
    out: list[dict[str, float]] = []
    for i in range(n):
        frac = (i + 0.5) / n if n > 1 else 0.5
        jitter = (math.sin((i + 1) * 12.9898 + seed * 78.233) * 43758.5453) % 1.0 - 0.5
        offset = (frac - 0.5) * spread + jitter * (spread * 0.15)
        if origin_x is not None or origin_y is not None or target_x is not None or target_y is not None:
            bx0 = (origin_x if origin_x is not None else width_px * frac) + (offset if origin_x is None else 0.0)
            by0 = origin_y if origin_y is not None else 0.0
            bx1 = (target_x if target_x is not None else width_px * frac) + offset
            by1 = target_y if target_y is not None else float(height_px - 1)
        else:
            bx0 = (i + 1) * width_px / (n + 1) + offset
            by0 = 0.0
            bx1 = bx0
            by1 = float(height_px - 1)
        out.append(
            {
                "x0": bx0,
                "y0": by0,
                "x1": bx1,
                "y1": by1,
                "width": float(beam_width),
                "t0": float(t0) + i * float(gap),
                "warn_dur": float(warn_dur),
                "fire_dur": float(fire_dur),
            }
        )
    return out


def draw_beams(
    canvas: Canvas,
    spec: dict[str, Any],
    palette: dict[str, RGBA],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """Warning laser lines transitioning into bright beams with bloom and volley scheduling."""
    cols = _resolve_colors(
        spec.get("colors") or spec.get("cols"),
        [(120, 220, 255, 255), (255, 255, 255, 255)],
        palette,
    )
    t = float(spec.get("t", frame_idx / max(1, total_frames)))
    default_warn = float(spec.get("warn_dur", 0.35))
    default_fire = float(spec.get("fire_dur", 0.50))
    beams_list = spec.get("beams")
    if not beams_list:
        beams_list = volley_beams(
            canvas.width,
            canvas.height,
            count=int(spec.get("count", 3)),
            t0=float(spec.get("t0", 0.0)),
            gap=float(spec.get("gap", 0.12)),
            beam_width=float(spec.get("width", 4.0)),
            warn_dur=default_warn,
            fire_dur=default_fire,
            origin_x=float(spec["origin_x"]) if spec.get("origin_x") is not None else None,
            origin_y=float(spec["origin_y"]) if spec.get("origin_y") is not None else None,
            target_x=float(spec["target_x"]) if spec.get("target_x") is not None else None,
            target_y=float(spec["target_y"]) if spec.get("target_y") is not None else None,
            spread=float(spec.get("spread", 0.0)),
            seed=int(spec.get("seed", 7)),
        )

    warn_col = cols[0]
    core_col = cols[-1]

    for b in beams_list:
        x0, y0 = float(b["x0"]), float(b["y0"])
        x1, y1 = float(b["x1"]), float(b["y1"])
        bw = float(b.get("width", 4.0))
        t0 = float(b.get("t0", 0.0))
        warn_d = max(0.0, float(b.get("warn_dur", default_warn)))
        fire_d = max(1e-4, float(b.get("fire_dur", default_fire)))
        dt = t - t0
        if dt < 0:
            continue
        if dt < warn_d:
            if int(dt * 20) % 2 == 0:
                canvas.draw_line(round(x0), round(y0), round(x1), round(y1), warn_col)
        elif dt < warn_d + fire_d:
            half = fire_d * 0.5
            phase = 1.0 - abs((dt - (warn_d + half)) / max(1e-4, half))
            cur_w = max(1.0, bw * (0.5 + 0.5 * phase))
            dx, dy = x1 - x0, y1 - y0
            l2 = max(1e-6, dx * dx + dy * dy)
            for py in range(canvas.height):
                for px in range(canvas.width):
                    proj = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / l2))
                    d = math.hypot(px - (x0 + proj * dx), py - (y0 + proj * dy))
                    if d <= cur_w * 0.45:
                        canvas.set_pixel(px, py, core_col)
                    elif d <= cur_w:
                        canvas.set_pixel(px, py, warn_col)
