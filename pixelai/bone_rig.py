"""General-purpose 2D sprite bone rigging & animation inspired by Codixel's P.Rig."""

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

    def _world_transforms(
        self, pose: dict[str, Any]
    ) -> list[tuple[float, float, float, float, float]]:
        res: list[tuple[float, float, float, float, float]] = []
        for b in self.bones:
            p = pose.get(b.name, 0.0)
            if isinstance(p, dict):
                a = float(p.get("a", 0.0))
                dx = float(p.get("dx", 0.0))
                dy = float(p.get("dy", 0.0))
            else:
                a = float(p)
                dx = 0.0
                dy = 0.0

            if b.parent is None:
                wx = b.x + dx
                wy = b.y + dy
                wa = a
            else:
                pidx = self._bone_index[b.parent]
                pwx, pwy, pwa, _, _ = res[pidx]
                pb = self.bones[pidx]
                rx, ry = b.x - pb.x, b.y - pb.y
                ca, sa = math.cos(pwa), math.sin(pwa)
                wx = pwx + rx * ca - ry * sa + dx
                wy = pwy + rx * sa + ry * ca + dy
                wa = pwa + a

            lx, ly = b.end_x - b.x, b.end_y - b.y
            ca, sa = math.cos(wa), math.sin(wa)
            ewx = wx + lx * ca - ly * sa
            ewy = wy + lx * sa + ly * ca
            res.append((wx, wy, wa, ewx, ewy))
        return res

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
            wx, wy, wa, _, _ = xforms[idx]
            ca, sa = math.cos(wa), math.sin(wa)
            x0, y0, x1, y1 = bbox
            corners = [(x0, y0), (x1 + 1, y0), (x0, y1 + 1), (x1 + 1, y1 + 1)]
            dxs: list[float] = []
            dys: list[float] = []
            for cx, cy in corners:
                rx, ry = cx - b.x, cy - b.y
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
                    sx = b.x + rx * ca + ry * sa
                    sy = b.y - rx * sa + ry * ca
                    ix, iy = int(math.floor(sx)), int(math.floor(sy))
                    if 0 <= ix < sw and 0 <= iy < sh:
                        col = part.pixels[iy * sw + ix]
                        if col[3] > 0:
                            dst.set_pixel(px, py, col)

        if draw_bones:
            for idx, (wx, wy, _, ewx, ewy) in enumerate(xforms):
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
            for idx, (wx, wy, _, ewx, ewy) in enumerate(xforms):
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
