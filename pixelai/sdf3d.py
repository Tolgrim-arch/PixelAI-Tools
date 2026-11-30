"""Deterministic 3D Signed Distance Field (SDF) orthographic pixel-art renderer.

Lets AI agents define a single 3D creature or prop using smooth-blended primitives
(tapered capsules, ellipsoids, rotated fins/wings, mirrored parts, and surface paint
zones) and automatically render consistent 4-, 8-, or 16-direction top-down sprites
with discrete hue-shifted pixel-art shading and 1px external silhouette outlines.
"""

from __future__ import annotations

import math
from typing import Any

from pixelai.canvas import Canvas
from pixelai.color import RGBA, parse_color

Vec3 = tuple[float, float, float]


def _sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _length(v: Vec3) -> float:
    return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])


def _normalize(v: Vec3) -> Vec3:
    ln = _length(v)
    if ln < 1e-8:
        return (0.0, 1.0, 0.0)
    return (v[0] / ln, v[1] / ln, v[2] / ln)


def _rot_x(p: Vec3, rad: float) -> Vec3:
    c, s = math.cos(rad), math.sin(rad)
    return (p[0], p[1] * c - p[2] * s, p[1] * s + p[2] * c)


def _rot_y(p: Vec3, rad: float) -> Vec3:
    c, s = math.cos(rad), math.sin(rad)
    return (p[0] * c + p[2] * s, p[1], -p[0] * s + p[2] * c)


def _rot_z(p: Vec3, rad: float) -> Vec3:
    c, s = math.cos(rad), math.sin(rad)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2])


def _smin(a: float, b: float, k: float) -> tuple[float, float]:
    """Polynomial smooth minimum returning (distance, blend_factor in [0, 1])."""
    if k <= 1e-6:
        return (a, 0.0) if a <= b else (b, 1.0)
    h = max(0.0, min(1.0, 0.5 + 0.5 * (b - a) / k))
    d = b * (1.0 - h) + a * h - k * h * (1.0 - h)
    return d, 1.0 - h


def _sd_ellipsoid(p: Vec3, r: Vec3) -> float:
    rx, ry, rz = max(1e-4, r[0]), max(1e-4, r[1]), max(1e-4, r[2])
    k0 = _length((p[0] / rx, p[1] / ry, p[2] / rz))
    if k0 < 1e-8:
        return -min(rx, ry, rz)
    k1 = _length((p[0] / (rx * rx), p[1] / (ry * ry), p[2] / (rz * rz)))
    return k0 * (k0 - 1.0) / max(1e-8, k1)


def _sd_tapered_capsule(p: Vec3, a: Vec3, b: Vec3, r0: float, r1: float) -> float:
    pa = _sub(p, a)
    ba = _sub(b, a)
    denom = _dot(ba, ba)
    h = 0.0 if denom < 1e-8 else max(0.0, min(1.0, _dot(pa, ba) / denom))
    proj = (pa[0] - ba[0] * h, pa[1] - ba[1] * h, pa[2] - ba[2] * h)
    r = r0 + (r1 - r0) * h
    return _length(proj) - r


def _sd_round_box(p: Vec3, b: Vec3, rad: float) -> float:
    qx = abs(p[0]) - b[0]
    qy = abs(p[1]) - b[1]
    qz = abs(p[2]) - b[2]
    out = _length((max(qx, 0.0), max(qy, 0.0), max(qz, 0.0)))
    inside = min(max(qx, max(qy, qz)), 0.0)
    return out + inside - rad


def _eval_primitive(p: Vec3, part: dict[str, Any]) -> float:
    q = p
    if part.get("mirror_x"):
        q = (abs(q[0]), q[1], q[2])

    kind = part["kind"]
    if kind == "capsule":
        a = tuple(float(v) for v in part["a"])
        b = tuple(float(v) for v in part["b"])
        r0 = float(part.get("r0", part.get("r", 0.2)))
        r1 = float(part.get("r1", r0))
        return _sd_tapered_capsule(q, a, b, r0, r1)

    c = part.get("center", (0.0, 0.0, 0.0))
    q = (q[0] - float(c[0]), q[1] - float(c[1]), q[2] - float(c[2]))
    rot = part.get("rot")
    if rot:
        rx, ry, rz = (math.radians(float(v)) for v in rot)
        if rz:
            q = _rot_z(q, -rz)
        if ry:
            q = _rot_y(q, -ry)
        if rx:
            q = _rot_x(q, -rx)

    if kind == "ellipsoid":
        r = tuple(float(v) for v in part["radii"])
        return _sd_ellipsoid(q, r)
    if kind == "box":
        hs = tuple(float(v) for v in part["half_size"])
        return _sd_round_box(q, hs, float(part.get("round", 0.0)))
    raise ValueError(f"Unknown SDF primitive kind: {kind!r}")


def _eval_scene(p: Vec3, parts: list[dict[str, Any]]) -> tuple[float, str]:
    best_d = 1e9
    best_mat = "default"
    for part in parts:
        op = part.get("op", "union")
        if op == "paint":
            continue
        d = _eval_primitive(p, part)
        mat = str(part.get("material", "default"))
        if op == "subtract":
            if -d > best_d:
                best_d = -d
        elif op == "smooth_union":
            k = float(part.get("k", 0.12))
            nd, blend = _smin(best_d, d, k)
            if blend > 0.5:
                best_mat = mat
            best_d = nd
        else:  # union
            if d < best_d:
                best_d = d
                best_mat = mat

    # Apply surface paint overrides (e.g. belly, eyes, markings)
    for part in parts:
        if part.get("op") != "paint":
            continue
        if _eval_primitive(p, part) <= 0.0:
            best_mat = str(part.get("material", best_mat))

    return best_d, best_mat


def _estimate_normal(p: Vec3, parts: list[dict[str, Any]], eps: float = 0.008) -> Vec3:
    dx = _eval_scene((p[0] + eps, p[1], p[2]), parts)[0] - _eval_scene((p[0] - eps, p[1], p[2]), parts)[0]
    dy = _eval_scene((p[0], p[1] + eps, p[2]), parts)[0] - _eval_scene((p[0], p[1] - eps, p[2]), parts)[0]
    dz = _eval_scene((p[0], p[1], p[2] + eps), parts)[0] - _eval_scene((p[0], p[1], p[2] - eps), parts)[0]
    return _normalize((dx, dy, dz))


def _apply_external_outline(canvas: Canvas, outline_rgba: RGBA) -> None:
    w, h = canvas.width, canvas.height
    to_paint: list[tuple[int, int]] = []
    for y in range(h):
        for x in range(w):
            if canvas.get_pixel(x, y)[3] > 0:
                continue
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and canvas.get_pixel(nx, ny)[3] > 0:
                    to_paint.append((x, y))
                    break
    for x, y in to_paint:
        canvas.set_pixel(x, y, outline_rgba)


def render_sdf_view(
    spec: dict[str, Any],
    yaw_deg: float = 0.0,
    pitch_deg: float = 35.0,
) -> Canvas:
    """Render a single orthographic pixel-art view of a 3D SDF model spec."""
    w = int(spec.get("width", 48))
    h = int(spec.get("height", 48))
    extent = float(spec.get("extent", 1.35))
    parts: list[dict[str, Any]] = list(spec.get("parts", []))

    raw_materials: dict[str, list[str]] = spec.get("materials", {})
    materials: dict[str, list[RGBA]] = {
        name: [parse_color(c) for c in ramp]
        for name, ramp in raw_materials.items()
    }
    if "default" not in materials:
        materials["default"] = [(40, 80, 160, 255), (80, 150, 230, 255), (170, 220, 255, 255)]

    light_raw = spec.get("light", (-0.55, 0.75, 0.45))
    light_dir = _normalize((float(light_raw[0]), float(light_raw[1]), float(light_raw[2])))

    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)

    # Camera basis: looking toward origin from yaw/pitch
    # Local camera: +x right, +y up, -z forward (ray direction)
    def _cam_to_world(v: Vec3) -> Vec3:
        return _rot_y(_rot_x(v, -pitch), yaw)

    ray_dir = _normalize(_cam_to_world((0.0, 0.0, -1.0)))
    right_vec = _normalize(_cam_to_world((1.0, 0.0, 0.0)))
    up_vec = _normalize(_cam_to_world((0.0, 1.0, 0.0)))
    cam_dist = extent * 2.5

    canvas = Canvas(w, h)
    aspect = w / max(1, h)
    bound_r = extent * 1.45

    for py in range(h):
        ny = 1.0 - 2.0 * ((py + 0.5) / h)
        for px in range(w):
            nx = 2.0 * ((px + 0.5) / w) - 1.0
            sx = nx * extent * aspect
            sy = ny * extent
            if sx * sx + sy * sy > bound_r * bound_r:
                continue
            ox = right_vec[0] * sx + up_vec[0] * sy - ray_dir[0] * cam_dist
            oy = right_vec[1] * sx + up_vec[1] * sy - ray_dir[1] * cam_dist
            oz = right_vec[2] * sx + up_vec[2] * sy - ray_dir[2] * cam_dist

            t = max(0.0, cam_dist - bound_r)
            max_t = cam_dist + bound_r
            hit = False
            hit_pos: Vec3 = (ox, oy, oz)
            hit_mat = "default"
            for _ in range(48):
                cur = (ox + ray_dir[0] * t, oy + ray_dir[1] * t, oz + ray_dir[2] * t)
                d, mat = _eval_scene(cur, parts)
                if d < 0.005:
                    hit = True
                    hit_pos = cur
                    hit_mat = mat
                    break
                t += max(0.005, d)
                if t > max_t:
                    break

            if not hit:
                continue

            ramp = materials.get(hit_mat, materials["default"])
            if len(ramp) == 1:
                canvas.set_pixel(px, py, ramp[0])
                continue

            normal = _estimate_normal(hit_pos, parts)
            # Half-Lambert + slight rim boost for crisp pixel-art readability
            ndotl = max(0.0, min(1.0, _dot(normal, light_dir) * 0.55 + 0.45))
            idx = min(len(ramp) - 1, max(0, int(ndotl * len(ramp))))
            canvas.set_pixel(px, py, ramp[idx])

    style = str(spec.get("style", "ext_outline")).lower()
    if style != "lineless":
        outline_hex = str(spec.get("outline_color", "#14203d"))
        _apply_external_outline(canvas, parse_color(outline_hex))

    return canvas


def _animate_parts(parts: list[dict[str, Any]], phase: float) -> list[dict[str, Any]]:
    """Return a phase-evaluated copy of SDF parts using optional per-part 'animate' blocks."""
    out: list[dict[str, Any]] = []
    for part in parts:
        anim = part.get("animate")
        if not anim:
            out.append(part)
            continue
        p_copy = dict(part)
        p_phase = float(anim.get("phase", 0.0))
        s = math.sin(2.0 * math.pi * (phase + p_phase))

        if "offset" in anim:
            ox, oy, oz = (float(v) * s for v in anim["offset"])
            if "center" in p_copy:
                cx, cy, cz = p_copy["center"]
                p_copy["center"] = [cx + ox, cy + oy, cz + oz]
            if "a" in p_copy:
                ax, ay, az = p_copy["a"]
                p_copy["a"] = [ax + ox, ay + oy, az + oz]
            if "b" in p_copy:
                bx, by, bz = p_copy["b"]
                p_copy["b"] = [bx + ox, by + oy, bz + oz]

        if "offset_b" in anim and "b" in p_copy:
            ox, oy, oz = (float(v) * s for v in anim["offset_b"])
            bx, by, bz = p_copy["b"]
            p_copy["b"] = [bx + ox, by + oy, bz + oz]

        if "rot" in anim:
            drx, dry, drz = (float(v) * s for v in anim["rot"])
            rx, ry, rz = p_copy.get("rot", [0.0, 0.0, 0.0])
            p_copy["rot"] = [rx + drx, ry + dry, rz + drz]

        out.append(p_copy)
    return out


def render_sdf_animation(
    spec: dict[str, Any],
    frames: int = 6,
    yaw_deg: float = 45.0,
    pitch_deg: float | None = None,
) -> tuple[list[Canvas], list[str]]:
    """Render a seamless N-frame looping animation of a 3D SDF model at a given yaw/pitch."""
    pitch = float(spec.get("pitch", 35.0) if pitch_deg is None else pitch_deg)
    n = max(1, int(frames))
    base_parts = list(spec.get("parts", []))
    canvases: list[Canvas] = []
    names: list[str] = []
    for i in range(n):
        phase = i / n
        frame_spec = dict(spec)
        frame_spec["parts"] = _animate_parts(base_parts, phase)
        canvases.append(render_sdf_view(frame_spec, yaw_deg=yaw_deg, pitch_deg=pitch))
        names.append(f"f{i}")
    return canvases, names


def direction_specs(directions: int) -> tuple[list[str], list[float]]:
    """Return canonical direction names and yaw angles (degrees) for 4, 8, or N directions."""
    if directions == 4:
        return ["down", "right", "up", "left"], [0.0, 90.0, 180.0, 270.0]
    if directions == 8:
        return (
            ["down", "down_right", "right", "up_right", "up", "up_left", "left", "down_left"],
            [i * 45.0 for i in range(8)],
        )
    return [f"dir_{i:02d}" for i in range(directions)], [i * (360.0 / directions) for i in range(directions)]


def render_sdf_directions(
    spec: dict[str, Any],
    directions: int = 8,
    pitch_deg: float | None = None,
) -> tuple[list[Canvas], list[str]]:
    """Render a full multi-direction turnaround (4, 8, or 16 directions) of a 3D SDF model."""
    pitch = float(spec.get("pitch", 35.0) if pitch_deg is None else pitch_deg)
    names, yaws = direction_specs(directions)
    frames = [render_sdf_view(spec, yaw_deg=y, pitch_deg=pitch) for y in yaws]
    return frames, names


def render_sdf_multidir_animation(
    spec: dict[str, Any],
    directions: int = 8,
    frames: int = 6,
    pitch_deg: float | None = None,
) -> tuple[list[list[Canvas]], list[str]]:
    """Render an N-frame looping animation for EVERY direction (4, 8, or 16).

    Returns (rows_by_direction, direction_names) where rows_by_direction[d][f] is
    direction d at animation frame f.
    """
    pitch = float(spec.get("pitch", 35.0) if pitch_deg is None else pitch_deg)
    n = max(1, int(frames))
    names, yaws = direction_specs(directions)
    base_parts = list(spec.get("parts", []))

    # Pre-evaluate animated part lists once per phase for speed
    phase_specs: list[dict[str, Any]] = []
    for i in range(n):
        fs = dict(spec)
        fs["parts"] = _animate_parts(base_parts, i / n)
        phase_specs.append(fs)

    rows_by_dir: list[list[Canvas]] = []
    for yaw in yaws:
        dir_frames = [render_sdf_view(fs, yaw_deg=yaw, pitch_deg=pitch) for fs in phase_specs]
        rows_by_dir.append(dir_frames)
    return rows_by_dir, names
