"""General-purpose 2D sprite bone rigging & animation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .canvas import Canvas, RGBA

BONE_DEBUG_COLORS: list[RGBA] = [
    (255, 70, 70, 255),
    (70, 190, 255, 255),
    (255, 220, 50, 255),
    (110, 230, 80, 255),
    (200, 100, 255, 255),
    (255, 140, 30, 255),
    (40, 230, 200, 255),
    (255, 100, 200, 255),
    (150, 150, 255, 255),
    (240, 240, 240, 255),
]


def _seg_dist2(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 <= 1e-9:
        return (px - ax) ** 2 + (py - ay) ** 2
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    cx = ax + t * dx
    cy = ay + t * dy
    return (px - cx) ** 2 + (py - cy) ** 2


def _in_poly(x: float, y: float, pts: list[list[float]] | list[tuple[float, float]]) -> bool:
    inside = False
    n = len(pts)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = pts[i][0], pts[i][1]
        xj, yj = pts[j][0], pts[j][1]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _canvas_bbox(canvas: Canvas) -> tuple[int, int, int, int] | None:
    w, h = canvas.width, canvas.height
    x0, y0, x1, y1 = w, h, -1, -1
    for y in range(h):
        off = y * w
        for x in range(w):
            if canvas.pixels[off + x][3] > 0:
                if x < x0:
                    x0 = x
                if x > x1:
                    x1 = x
                if y < y0:
                    y0 = y
                if y > y1:
                    y1 = y
    return (x0, y0, x1, y1) if x1 >= 0 else None


def solve_ik(
    hx: float,
    hy: float,
    fx: float,
    fy: float,
    l1: float,
    l2: float,
    bend_dir: float = 1.0,
) -> tuple[float, float]:
    """Solve 2-bone analytic inverse kinematics in 2D.

    Given a root joint ``(hx, hy)``, target end-effector ``(fx, fy)``,
    upper segment length ``l1``, lower segment length ``l2``, and bend
    direction ``bend_dir`` (``+1.0`` or ``-1.0``), returns the middle
    joint ``(jx, jy)`` (knee or elbow).
    """
    l1 = max(1e-4, float(l1))
    l2 = max(1e-4, float(l2))
    dx = fx - hx
    dy = fy - hy
    d = math.hypot(dx, dy)
    base = math.atan2(dy, dx) if d > 1e-8 else 0.0
    min_d = abs(l1 - l2) + 1e-4
    max_d = l1 + l2 - 1e-4
    d = max(min_d, min(max_d, d))
    cos_a = (l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d)
    cos_a = max(-1.0, min(1.0, cos_a))
    a = math.acos(cos_a)
    sign = 1.0 if bend_dir >= 0 else -1.0
    ang = base - sign * a
    return (hx + math.cos(ang) * l1, hy + math.sin(ang) * l1)


@dataclass
class Bone:
    name: str
    parent: str | None
    x: float
    y: float
    end_x: float
    end_y: float
    z: int = 0


class BoneRig:
    """Hierarchical 2D sprite bone rig with Voronoi binding and seam overlap."""

    def __init__(self, sprite: Canvas):
        self.sprite = sprite
        self.bones: list[Bone] = []
        self._bone_index: dict[str, int] = {}
        self._parts: list[Canvas] = []
        self._owners: list[int] = []
        self._overlap: list[bool] = []
        self._bound = False

    def add_bone(
        self,
        name: str,
        parent: str | None,
        x: float,
        y: float,
        end_x: float,
        end_y: float,
        z: int = 0,
    ) -> "BoneRig":
        if parent is not None and parent not in self._bone_index:
            raise ValueError(f"Parent bone '{parent}' must be declared before child '{name}'")
        idx = len(self.bones)
        self.bones.append(Bone(name=name, parent=parent, x=x, y=y, end_x=end_x, end_y=end_y, z=z))
        self._bone_index[name] = idx
        self._bound = False
        return self

    def bind(
        self,
        joint: float = 2.0,
        paint: dict[str, list[list[float]]] | None = None,
    ) -> "BoneRig":
        w, h = self.sprite.width, self.sprite.height
        nb = len(self.bones)
        if nb == 0:
            self._parts = []
            self._owners = [-1] * (w * h)
            self._overlap = [False] * (w * h)
            self._bound = True
            return self

        paint = paint or {}
        owners = [-1] * (w * h)
        overlap = [False] * (w * h)
        parts = [Canvas(w, h) for _ in range(nb)]
        j2 = float(joint) * float(joint)

        for y in range(h):
            off = y * w
            for x in range(w):
                pidx = off + x
                px = self.sprite.pixels[pidx]
                if px[3] == 0:
                    continue
                chosen = -1
                for b_name, poly in paint.items():
                    if b_name in self._bone_index and _in_poly(x + 0.5, y + 0.5, poly):
                        chosen = self._bone_index[b_name]
                        break
                if chosen < 0:
                    best_d = float("inf")
                    for idx, b in enumerate(self.bones):
                        d = _seg_dist2(x + 0.5, y + 0.5, b.x, b.y, b.end_x, b.end_y)
                        if d < best_d:
                            best_d = d
                            chosen = idx
                owners[pidx] = chosen
                parts[chosen].pixels[pidx] = px

                if joint > 0:
                    for idx, b in enumerate(self.bones):
                        if idx == chosen:
                            continue
                        if (x + 0.5 - b.x) ** 2 + (y + 0.5 - b.y) ** 2 <= j2:
                            parts[idx].pixels[pidx] = px
                            overlap[pidx] = True

        self._parts = parts
        self._owners = owners
        self._overlap = overlap
        self._bound = True
        return self

    def bind_parts(self, parts: dict[str, Canvas]) -> "BoneRig":
        """Bind separately drawn, full-canvas PNG layers to named bones."""
        expected = set(self._bone_index)
        if set(parts) != expected:
            raise ValueError(f"Rig parts must match bones; missing={sorted(expected - set(parts))}, unknown={sorted(set(parts) - expected)}")
        size = (self.sprite.width, self.sprite.height)
        if any((part.width, part.height) != size for part in parts.values()):
            raise ValueError("Every rig part must match the source canvas dimensions")
        self._parts = [parts[b.name] for b in self.bones]
        self._owners = [-1] * (size[0] * size[1])
        self._overlap = [False] * (size[0] * size[1])
        composite = Canvas(*size)
        for idx in sorted(range(len(self.bones)), key=lambda i: (self.bones[i].z, i)):
            for pidx, color in enumerate(self._parts[idx].pixels):
                if color[3]:
                    self._overlap[pidx] = self._owners[pidx] >= 0
                    self._owners[pidx] = idx
                    composite.pixels[pidx] = color
        self.sprite = composite
        self._bound = True
        return self

    def resolve_ik(
        self,
        pose: dict[str, Any],
        ik_targets: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Resolve 2-bone IK targets into local bone angles on a copy of ``pose``.

        Each target entry specifies ``upper`` (bone name), ``lower`` (child bone
        name), ``target`` (``[tx, ty]`` or ``x``/``y``), and optional ``dir``
        (``+1.0`` or ``-1.0`` bend direction).
        """
        targets = ik_targets if ik_targets is not None else pose.get("ik")
        if not targets:
            return pose
        out = dict(pose)
        out.pop("ik", None)
        for item in targets:
            upper_name = str(item["upper"])
            lower_name = str(item["lower"])
            if upper_name not in self._bone_index or lower_name not in self._bone_index:
                raise ValueError(f"IK target references unknown bone(s): {upper_name!r}, {lower_name!r}")
            uidx = self._bone_index[upper_name]
            lidx = self._bone_index[lower_name]
            ub = self.bones[uidx]
            lb = self.bones[lidx]
            if "target" in item:
                tx, ty = float(item["target"][0]), float(item["target"][1])
            else:
                tx, ty = float(item["x"]), float(item["y"])
            bend_dir = float(item.get("dir", 1.0))

            # Compute current world transforms to locate upper bone root & parent angle.
            xforms = self._world_transforms_fk(out)
            hx, hy = xforms[uidx][0], xforms[uidx][1]
            parent_wa = xforms[self._bone_index[ub.parent]][2] if ub.parent is not None else 0.0

            # Segment lengths in rest space.
            l1 = math.hypot(lb.x - ub.x, lb.y - ub.y)
            if l1 < 1e-4:
                l1 = math.hypot(ub.end_x - ub.x, ub.end_y - ub.y)
            l2 = math.hypot(lb.end_x - lb.x, lb.end_y - lb.y)

            jx, jy = solve_ik(hx, hy, tx, ty, l1, l2, bend_dir=bend_dir)

            rest_a1 = math.atan2(lb.y - ub.y, lb.x - ub.x) if math.hypot(lb.x - ub.x, lb.y - ub.y) >= 1e-4 else math.atan2(ub.end_y - ub.y, ub.end_x - ub.x)
            rest_a2 = math.atan2(lb.end_y - lb.y, lb.end_x - lb.x)

            desired_wa1 = math.atan2(jy - hy, jx - hx) - rest_a1
            desired_wa2 = math.atan2(ty - jy, tx - jx) - rest_a2

            local_a1 = desired_wa1 - parent_wa
            local_a2 = desired_wa2 - desired_wa1

            if isinstance(out.get(upper_name), dict):
                up_entry = dict(out[upper_name])
                up_entry["a"] = local_a1
                out[upper_name] = up_entry
            else:
                out[upper_name] = local_a1

            if isinstance(out.get(lower_name), dict):
                lo_entry = dict(out[lower_name])
                lo_entry["a"] = local_a2
                out[lower_name] = lo_entry
            else:
                out[lower_name] = local_a2
        return out

    def _world_transforms(
        self, pose: dict[str, Any]
    ) -> list[tuple[float, float, float, float, float, float, float]]:
        resolved = self.resolve_ik(pose) if pose and "ik" in pose else pose
        return self._world_transforms_fk(resolved)

    def _world_transforms_fk(
        self, pose: dict[str, Any]
    ) -> list[tuple[float, float, float, float, float, float, float]]:
        res: list[tuple[float, float, float, float, float, float, float]] = []
        for b in self.bones:
            p = pose.get(b.name, 0.0)
            if isinstance(p, dict):
                a = float(p.get("a", 0.0))
                dx = float(p.get("dx", 0.0))
                dy = float(p.get("dy", 0.0))
                bsx = float(p.get("sx", 1.0))
                bsy = float(p.get("sy", 1.0))
            else:
                a = float(p)
                dx = 0.0
                dy = 0.0
                bsx = 1.0
                bsy = 1.0
            if abs(bsx) < 1e-4:
                bsx = 1e-4
            if abs(bsy) < 1e-4:
                bsy = 1e-4

            if b.parent is None:
                wx = b.x + dx
                wy = b.y + dy
                wa = a
            else:
                pidx = self._bone_index[b.parent]
                pwx, pwy, pwa, _, _, pbsx, pbsy = res[pidx]
                pb = self.bones[pidx]
                rx, ry = (b.x - pb.x) * pbsx, (b.y - pb.y) * pbsy
                ca, sa = math.cos(pwa), math.sin(pwa)
                wx = pwx + rx * ca - ry * sa + dx
                wy = pwy + rx * sa + ry * ca + dy
                wa = pwa + a

            lx, ly = (b.end_x - b.x) * bsx, (b.end_y - b.y) * bsy
            ca, sa = math.cos(wa), math.sin(wa)
            ewx = wx + lx * ca - ly * sa
            ewy = wy + lx * sa + ly * ca
            res.append((wx, wy, wa, ewx, ewy, bsx, bsy))
        return res

    def bone_color(self, name: str) -> RGBA:
        """Return the debug RGBA color assigned to the named bone."""
        idx = self._bone_index.get(name, 0)
        return BONE_DEBUG_COLORS[idx % len(BONE_DEBUG_COLORS)]

    def legend(self, scale: int = 2) -> Canvas:
        """Render a color-coded legend listing every bone name next to its swatch."""
        s = max(1, int(scale))
        pad = 4 * s
        row_h = 8 * s
        swatch = 5 * s
        max_len = max((len(b.name) for b in self.bones), default=4)
        w = pad * 2 + swatch + 4 * s + max_len * 4 * s
        h = max(row_h + pad * 2, pad * 2 + len(self.bones) * row_h)
        out = Canvas(w, h)
        bg: RGBA = (24, 26, 34, 255)
        fg: RGBA = (238, 240, 246, 255)
        out.draw_rect(0, 0, w, h, bg, filled=True)
        for i, bone in enumerate(self.bones):
            y = pad + i * row_h
            col = BONE_DEBUG_COLORS[i % len(BONE_DEBUG_COLORS)]
            out.draw_rect(pad, y, swatch, swatch, col, filled=True)
            out.draw_bitmap_text(pad + swatch + 3 * s, y, bone.name.upper(), fg, scale=s)
        return out

    def draw_bones(
        self,
        dst: Canvas,
        ox: int = 0,
        oy: int = 0,
        pose: dict[str, Any] | None = None,
        scale: int = 1,
    ) -> None:
        """Draw the posed bone skeleton (segments + joint markers) onto ``dst`` at ``scale``."""
        s = max(1, int(scale))
        world = self._world_transforms(pose or {})
        for idx, (wx, wy, _, ewx, ewy, _, _) in enumerate(world):
            x0 = int(round(ox + wx * s))
            y0 = int(round(oy + wy * s))
            x1 = int(round(ox + ewx * s))
            y1 = int(round(oy + ewy * s))
            col = BONE_DEBUG_COLORS[idx % len(BONE_DEBUG_COLORS)]
            dst.draw_line(x0, y0, x1, y1, col)
            r = max(1, s // 2)
            dst.draw_rect(x0 - r, y0 - r, r * 2 + 1, r * 2 + 1, (255, 255, 255, 255), filled=True)
            dst.set_pixel(x0, y0, col)

    def owner_map(self) -> Canvas:
        """Return sprite tinted by each bone's debug color (overlap tinted lighter)."""
        if not self._bound:
            self.bind()
        w, h = self.sprite.width, self.sprite.height
        out = Canvas(w, h)
        for pidx, idx in enumerate(self._owners):
            if idx < 0:
                continue
            base = self.sprite.pixels[pidx]
            col = BONE_DEBUG_COLORS[idx % len(BONE_DEBUG_COLORS)]
            mix = 0.65 if not self._overlap[pidx] else 0.85
            r = round(base[0] * (1.0 - mix) + col[0] * mix)
            g = round(base[1] * (1.0 - mix) + col[1] * mix)
            b = round(base[2] * (1.0 - mix) + col[2] * mix)
            if self._overlap[pidx]:
                r = min(255, r + 45)
                g = min(255, g + 45)
                b = min(255, b + 45)
            out.pixels[pidx] = (r, g, b, 255)
        return out

    def draw(
        self,
        dst: Canvas,
        ox: int = 0,
        oy: int = 0,
        pose: dict[str, Any] | None = None,
        flip: bool = False,
        draw_bones: bool = False,
    ) -> None:
        if not self._bound:
            self.bind()
        pose = pose or {}
        xforms = self._world_transforms(pose)
        order = sorted(range(len(self.bones)), key=lambda i: (self.bones[i].z, i))
        sw, sh = self.sprite.width, self.sprite.height
        dw, dh = dst.width, dst.height

        for idx in order:
            part = self._parts[idx]
            bbox = _canvas_bbox(part)
            if bbox is None:
                continue
            b = self.bones[idx]
            wx, wy, wa, _, _, bsx, bsy = xforms[idx]
            ca, sa = math.cos(wa), math.sin(wa)
            x0, y0, x1, y1 = bbox
            corners = [(x0, y0), (x1 + 1, y0), (x0, y1 + 1), (x1 + 1, y1 + 1)]
            dxs: list[float] = []
            dys: list[float] = []
            for cx, cy in corners:
                rx, ry = (cx - b.x) * bsx, (cy - b.y) * bsy
                tx = wx + rx * ca - ry * sa
                ty = wy + rx * sa + ry * ca
                if flip:
                    tx = sw - tx
                dxs.append(tx + ox)
                dys.append(ty + oy)
            min_x = max(0, int(math.floor(min(dxs))) - 1)
            max_x = min(dw - 1, int(math.ceil(max(dxs))) + 1)
            min_y = max(0, int(math.floor(min(dys))) - 1)
            max_y = min(dh - 1, int(math.ceil(max(dys))) + 1)

            for py in range(min_y, max_y + 1):
                for px in range(min_x, max_x + 1):
                    tx = (px + 0.5) - ox
                    ty = (py + 0.5) - oy
                    if flip:
                        tx = sw - tx
                    rx = tx - wx
                    ry = ty - wy
                    sx = b.x + (rx * ca + ry * sa) / bsx
                    sy = b.y + (-rx * sa + ry * ca) / bsy
                    ix, iy = int(math.floor(sx)), int(math.floor(sy))
                    if 0 <= ix < sw and 0 <= iy < sh:
                        col = part.pixels[iy * sw + ix]
                        if col[3] > 0:
                            dst.set_pixel(px, py, col)

        if draw_bones:
            for idx, (wx, wy, _, ewx, ewy, _, _) in enumerate(xforms):
                x0 = round((sw - wx if flip else wx) + ox)
                y0 = round(wy + oy)
                x1 = round((sw - ewx if flip else ewx) + ox)
                y1 = round(ewy + oy)
                col = BONE_DEBUG_COLORS[idx % len(BONE_DEBUG_COLORS)]
                dst.draw_line(x0, y0, x1, y1, col)
                dst.set_pixel(x0, y0, (255, 255, 255, 255))


def draw_bone_rig(
    canvas: Canvas,
    spec: dict[str, Any],
    defs: dict[str, Canvas],
    frame_idx: int = 0,
    total_frames: int = 1,
) -> None:
    """DSL op ``bone_rig`` handler."""
    src_name = spec.get("def") or spec.get("src")
    if not src_name or src_name not in defs:
        raise ValueError(f"bone_rig requires a valid 'def' name; got {src_name!r}")
    sprite = defs[src_name]
    rig = BoneRig(sprite)
    for b in spec.get("bones", []):
        rig.add_bone(
            name=str(b["name"]),
            parent=b.get("parent"),
            x=float(b["x"]),
            y=float(b["y"]),
            end_x=float(b.get("end_x", b["x"])),
            end_y=float(b.get("end_y", b["y"])),
            z=int(b.get("z", 0)),
        )
    rig.bind(
        joint=float(spec.get("joint", 2.0)),
        paint=spec.get("paint"),
    )
    ox = int(spec.get("x", 0))
    oy = int(spec.get("y", 0))
    if spec.get("debug_owners", False):
        omap = rig.owner_map()
        for y in range(omap.height):
            for x in range(omap.width):
                col = omap.pixels[y * omap.width + x]
                if col[3] > 0:
                    canvas.set_pixel(ox + x, oy + y, col)
        if spec.get("draw_bones", True):
            xforms = rig._world_transforms({})
            for idx, (wx, wy, _, ewx, ewy, _, _) in enumerate(xforms):
                col = BONE_DEBUG_COLORS[idx % len(BONE_DEBUG_COLORS)]
                canvas.draw_line(round(wx + ox), round(wy + oy), round(ewx + ox), round(ewy + oy), col)
                canvas.set_pixel(round(wx + ox), round(wy + oy), (255, 255, 255, 255))
        return

    pose = spec.get("pose", {})
    poses_list = spec.get("poses")
    if isinstance(poses_list, list) and poses_list:
        pose = poses_list[frame_idx % len(poses_list)]

    rig.draw(
        canvas,
        ox=ox,
        oy=oy,
        pose=pose,
        flip=bool(spec.get("flip", False)),
        draw_bones=bool(spec.get("draw_bones", False)),
    )


def _load_json_arg(raw: str) -> Any:
    import json
    from pathlib import Path

    p = Path(raw)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return json.loads(raw)


def _cmd_rig(args) -> int:
    import json
    from pathlib import Path
    from . import compose, exporter, filters
    from .pixelate import load_image_canvas

    sprite = load_image_canvas(args.sprite)
    rig_data = json.loads(Path(args.rig).read_text(encoding="utf-8"))

    rig = BoneRig(sprite)
    for b in rig_data.get("bones", []):
        rig.add_bone(
            str(b["name"]),
            b.get("parent"),
            float(b["x"]),
            float(b["y"]),
            float(b.get("ex", b.get("end_x", b["x"]))),
            float(b.get("ey", b.get("end_y", b["y"]))),
            int(b.get("z", 0)),
        )
    if "parts" in rig_data:
        part_paths = rig_data["parts"]
        if not isinstance(part_paths, dict) or not all(isinstance(path, str) for path in part_paths.values()):
            raise ValueError("rig.parts must map every bone name to a PNG path")
        rig.bind_parts({name: load_image_canvas(Path(args.rig).parent / path) for name, path in part_paths.items()})
    else:
        rig.bind(
            joint=float(rig_data.get("joint", 2.0)),
            paint=rig_data.get("paint"),
        )

    poses: list[dict[str, Any]] = []
    if args.poses:
        loaded = _load_json_arg(args.poses)
        if not isinstance(loaded, list):
            raise ValueError("--poses must be a JSON array of pose objects.")
        poses = [dict(p) for p in loaded]
    elif args.pose:
        loaded = _load_json_arg(args.pose)
        if isinstance(loaded, list):
            poses = [dict(p) for p in loaded]
        else:
            poses = [dict(loaded)]
    elif isinstance(rig_data.get("poses"), list) and rig_data["poses"]:
        poses = [dict(p) for p in rig_data["poses"]]
    else:
        poses = [dict(rig_data.get("pose", {}))]

    out_summary: dict[str, Any] = {
        "ok": True,
        "sprite": str(args.sprite),
        "bones": [b.name for b in rig.bones],
        "frame_count": len(poses),
    }

    if args.owner_map:
        s = max(1, int(args.scale))
        if getattr(args, "ruler", False):
            from pixelai.inspect_tool import bitmap_text_width, render_ruler
            omap_base = rig.owner_map()
            omap_scaled = render_ruler(omap_base, scale=s, step=max(2, int(getattr(args, "ruler_step", 8))))
            ml = bitmap_text_width(str(max(omap_base.width, omap_base.height)), scale=1) + 4
            mt = 9
            rig.draw_bones(omap_scaled, ml, mt, {}, scale=s)
        else:
            omap_scaled = filters.scale(rig.owner_map(), s)
            rig.draw_bones(omap_scaled, 0, 0, {}, scale=s)
        leg = rig.legend(scale=max(1, min(3, s // 2 or 1)))
        sheet = compose.compose_sheet(
            [
                (omap_scaled, "OWNER MAP + RULER" if getattr(args, "ruler", False) else "OWNER MAP + BONES"),
                (leg, "BONE LEGEND"),
            ],
            cols=2,
            scale=1,
            gap=10,
        )
        exporter.export_png(sheet, args.owner_map)
        out_summary["owner_map"] = str(args.owner_map)

    rendered_frames: list[Canvas] | None = None
    if args.output or args.sheet or args.pack:
        from .color import parse_color
        from .pixelate import quantize_canvas, resize_pixel

        pix_w = getattr(args, "pixelate_width", None)
        pix_h = getattr(args, "pixelate_height", None)
        pix_colors = getattr(args, "pixelate_colors", None)
        pix_mode = bool(getattr(args, "pixelate_mode", False))
        pix_dither = bool(getattr(args, "pixelate_dither", True))
        outline_hex = getattr(args, "outline", None)
        use_selout = bool(getattr(args, "selout", False))
        outline_col = parse_color(outline_hex, {}) if outline_hex else None

        shared_pal: list[RGBA] | None = None
        rendered_frames = []
        for idx, pose in enumerate(poses):
            out_c = Canvas(sprite.width, sprite.height)
            rig.draw(out_c, ox=0, oy=0, pose=pose, flip=args.flip, draw_bones=args.draw_bones)

            # High-res rig -> shared-palette pixelation pipeline
            if pix_mode and pix_colors:
                out_c, extracted = quantize_canvas(
                    out_c,
                    n=int(pix_colors),
                    palette=shared_pal,
                    dither=pix_dither,
                )
                if idx == 0 and shared_pal is None and extracted:
                    shared_pal = extracted

            if pix_w or pix_h:
                tw = pix_w or max(1, round(out_c.width * (pix_h / max(1, out_c.height))))
                out_c = resize_pixel(out_c, w=tw, h=pix_h, mode=pix_mode)

            if not pix_mode and pix_colors:
                out_c, extracted = quantize_canvas(
                    out_c,
                    n=int(pix_colors),
                    palette=shared_pal,
                    dither=pix_dither,
                )
                if idx == 0 and shared_pal is None and extracted:
                    shared_pal = extracted

            if getattr(args, "cleanup", False):
                out_c = filters.cleanup(out_c)
            if getattr(args, "smooth_edge", False):
                out_c = filters.smooth_edge(out_c, fill=True)
            if outline_col is not None:
                out_c = filters.outline(out_c, outline_col, selout=use_selout, auto_pad=True)
            if args.scale > 1:
                out_c = filters.scale(out_c, args.scale)
            rendered_frames.append(out_c)

        if shared_pal is not None:
            out_summary["palette_colors"] = len(shared_pal)

    if args.output and rendered_frames is not None:
        out_path = Path(args.output)
        if out_path.suffix.lower() == ".gif":
            exporter.export_gif(rendered_frames, str(out_path), fps=max(1, int(args.fps)))
        elif len(rendered_frames) > 1:
            packed, _ = compose.pack_frames(rendered_frames, cols=args.cols or len(rendered_frames))
            exporter.export_png(packed, str(out_path))
        else:
            exporter.export_png(rendered_frames[0], str(out_path))
        out_summary["output"] = str(args.output)

    if args.sheet and rendered_frames is not None:
        labeled = [(f, f"F{i}") for i, f in enumerate(rendered_frames)]
        sheet_img = compose.compose_sheet(
            labeled,
            cols=args.cols or min(4, len(labeled)),
            scale=1,
            gap=8,
        )
        exporter.export_png(sheet_img, args.sheet)
        out_summary["sheet"] = str(args.sheet)

    if args.pack and rendered_frames is not None:
        packed_img, _ = compose.pack_frames(
            rendered_frames,
            cols=args.cols or len(rendered_frames),
        )
        exporter.export_png(packed_img, args.pack)
        out_summary["pack"] = str(args.pack)

    if args.json:
        print(json.dumps(out_summary, indent=2))
    return 0


def register(sub) -> None:
    """Register the ``rig`` CLI subcommand."""
    p = sub.add_parser(
        "rig",
        help="Inspect bone weight owner maps + legend or render posed PNG/GIF/sheet animations for a PNG sprite using a 2D bone rig JSON.",
    )
    p.add_argument("sprite", help="Path to the source PNG sprite.")
    p.add_argument("--rig", required=True, help="Path to JSON rig definition (bones, optional per-bone parts PNGs, joint, paint, pose or poses).")
    p.add_argument("--pose", default=None, help="Optional pose JSON string or path to pose JSON file.")
    p.add_argument("--poses", default=None, help="Optional JSON array of pose objects (string or file) for multi-frame GIF/sheet animation.")
    p.add_argument("-o", "--output", default=None, help="Optional output PNG or animated GIF path for posed frame(s).")
    p.add_argument("--sheet", default=None, help="Optional output PNG path for a labeled contact sheet of all posed frames.")
    p.add_argument("--pack", default=None, help="Optional output PNG path for a transparent game spritesheet of all posed frames.")
    p.add_argument("--cols", type=int, default=None, help="Column count for --sheet or --pack.")
    p.add_argument("--fps", type=int, default=8, help="Animation FPS when exporting a .gif (default: 8).")
    p.add_argument("--owner-map", default=None, help="Optional output PNG path for the owner-map + bone-legend inspection sheet.")
    p.add_argument("--ruler", action="store_true", help="Overlay a pixel coordinate ruler on --owner-map for joint placement.")
    p.add_argument("--ruler-step", type=int, default=8, help="Coordinate grid step for --ruler (default: 8).")
    p.add_argument("--pixelate-width", type=int, default=None, help="Downscale each posed frame to this pixel-art width (ideal for rigging high-res sprites).")
    p.add_argument("--pixelate-height", type=int, default=None, help="Downscale each posed frame to this pixel-art height.")
    p.add_argument("--pixelate-colors", type=int, default=None, help="Quantize posed frames to N colors using a shared palette locked from frame 0.")
    p.add_argument("--pixelate-mode", action="store_true", help="Quantize at full size first then downscale by most-common color per cell.")
    p.add_argument("--pixelate-dither", action="store_true", default=True, help="Enable Bayer dithering during --pixelate-colors (default: on).")
    p.add_argument("--no-pixelate-dither", dest="pixelate_dither", action="store_false", help="Disable dithering during --pixelate-colors.")
    p.add_argument("--cleanup", action="store_true", help="Remove stray 1px rotation speckles on posed frames.")
    p.add_argument("--smooth-edge", action="store_true", help="Smooth jagged rotated silhouette edges on posed frames.")
    p.add_argument("--outline", default=None, help="Apply 1px external outline hex color after posing/pixelation.")
    p.add_argument("--selout", action="store_true", help="Use selective outline (selout) when --outline is set.")
    p.add_argument("--flip", action="store_true", help="Flip posed sprite horizontally.")
    p.add_argument("--draw-bones", action="store_true", help="Overlay bone lines on the posed output.")
    p.add_argument("--scale", type=int, default=4, help="Upscale factor for owner-map and output (default: 4).")
    p.add_argument("--json", action="store_true", help="Print JSON summary to stdout.")
    p.set_defaults(func=_cmd_rig)

