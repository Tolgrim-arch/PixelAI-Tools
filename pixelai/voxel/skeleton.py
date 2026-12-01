"""Blender-style hierarchical 3D voxel skeleton, sockets, and reusable keyframe animations."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pixelai.canvas import Canvas
from pixelai.color import RGBA
from pixelai.filters import scale as scale_nearest
from pixelai.voxel.camera import VoxelCamera
from pixelai.voxel.model import Coord3, VoxelLayer, VoxelModel
from pixelai.voxel.ramps import VoxelPalette, decode_voxel_value, encode_voxel_value, ramp_from_color
from pixelai.voxel.render import render_voxel_model

Mat4 = tuple[
    tuple[float, float, float, float],
    tuple[float, float, float, float],
    tuple[float, float, float, float],
    tuple[float, float, float, float],
]


def _mat4_identity() -> Mat4:
    return (
        (1.0, 0.0, 0.0, 0.0),
        (0.0, 1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )


def _mat4_mul(a: Mat4, b: Mat4) -> Mat4:
    out = []
    for r in range(4):
        row = []
        for c in range(4):
            row.append(
                a[r][0] * b[0][c]
                + a[r][1] * b[1][c]
                + a[r][2] * b[2][c]
                + a[r][3] * b[3][c]
            )
        out.append((row[0], row[1], row[2], row[3]))
    return (out[0], out[1], out[2], out[3])


def _mat4_translate(tx: float, ty: float, tz: float) -> Mat4:
    return (
        (1.0, 0.0, 0.0, tx),
        (0.0, 1.0, 0.0, ty),
        (0.0, 0.0, 1.0, tz),
        (0.0, 0.0, 0.0, 1.0),
    )


def _mat4_rot_x(deg: float) -> Mat4:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return (
        (1.0, 0.0, 0.0, 0.0),
        (0.0, c, -s, 0.0),
        (0.0, s, c, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )


def _mat4_rot_y(deg: float) -> Mat4:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return (
        (c, 0.0, s, 0.0),
        (0.0, 1.0, 0.0, 0.0),
        (-s, 0.0, c, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )


def _mat4_rot_z(deg: float) -> Mat4:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return (
        (c, -s, 0.0, 0.0),
        (s, c, 0.0, 0.0),
        (0.0, 0.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )


def _mat4_transform_point(m: Mat4, x: float, y: float, z: float) -> tuple[float, float, float]:
    return (
        m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3],
        m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3],
        m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3],
    )


@dataclass(slots=True)
class BonePose:
    """Local 3-axis rotation (degrees) and optional translation for a bone."""

    rx: float = 0.0
    ry: float = 0.0
    rz: float = 0.0
    tx: float = 0.0
    ty: float = 0.0
    tz: float = 0.0

    def to_dict(self) -> dict[str, float]:
        d: dict[str, float] = {}
        if self.rx:
            d["rx"] = round(self.rx, 3)
        if self.ry:
            d["ry"] = round(self.ry, 3)
        if self.rz:
            d["rz"] = round(self.rz, 3)
        if self.tx:
            d["tx"] = round(self.tx, 3)
        if self.ty:
            d["ty"] = round(self.ty, 3)
        if self.tz:
            d["tz"] = round(self.tz, 3)
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BonePose:
        return cls(
            rx=float(data.get("rx", 0.0)),
            ry=float(data.get("ry", 0.0)),
            rz=float(data.get("rz", 0.0)),
            tx=float(data.get("tx", 0.0)),
            ty=float(data.get("ty", 0.0)),
            tz=float(data.get("tz", 0.0)),
        )


def _lerp_pose(a: BonePose, b: BonePose, t: float) -> BonePose:
    return BonePose(
        rx=a.rx + (b.rx - a.rx) * t,
        ry=a.ry + (b.ry - a.ry) * t,
        rz=a.rz + (b.rz - a.rz) * t,
        tx=a.tx + (b.tx - a.tx) * t,
        ty=a.ty + (b.ty - a.ty) * t,
        tz=a.tz + (b.tz - a.tz) * t,
    )


def _apply_easing(t: float, easing: str) -> float:
    t = max(0.0, min(1.0, t))
    if easing == "step":
        return 0.0 if t < 1.0 else 1.0
    if easing == "ease_in_out":
        return 0.5 - 0.5 * math.cos(math.pi * t)
    return t


@dataclass(slots=True)
class SkeletonKeyframe:
    """A keyframe storing bone poses at a specific frame index."""

    frame: int
    bones: dict[str, BonePose] = field(default_factory=dict)
    easing: str = "ease_in_out"

    def to_dict(self) -> dict[str, Any]:
        return {
            "frame": self.frame,
            "easing": self.easing,
            "bones": {k: v.to_dict() for k, v in self.bones.items() if v.to_dict()},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SkeletonKeyframe:
        bones = {
            str(k): BonePose.from_dict(v)
            for k, v in data.get("bones", {}).items()
        }
        return cls(
            frame=int(data["frame"]),
            bones=bones,
            easing=str(data.get("easing", "ease_in_out")),
        )


@dataclass(slots=True)
class VoxelAnimationClip:
    """Reusable keyframe animation clip compatible with any matching skeleton."""

    name: str
    frame_count: int = 8
    fps: int = 8
    loop: bool = True
    keyframes: list[SkeletonKeyframe] = field(default_factory=list)

    def evaluate(self, frame_index: int) -> dict[str, BonePose]:
        """Interpolate bone poses at the given frame index."""
        if not self.keyframes:
            return {}
        kfs = sorted(self.keyframes, key=lambda k: k.frame)
        f = frame_index % max(1, self.frame_count) if self.loop else max(0, min(frame_index, self.frame_count - 1))

        # Collect all animated bone names
        all_bones: set[str] = set()
        for kf in kfs:
            all_bones.update(kf.bones.keys())

        # Exact match
        for kf in kfs:
            if kf.frame == f:
                return {b: kf.bones.get(b, BonePose()) for b in all_bones}

        # Find surrounding keyframes
        prev_kf: SkeletonKeyframe | None = None
        next_kf: SkeletonKeyframe | None = None
        for kf in kfs:
            if kf.frame < f:
                prev_kf = kf
            elif kf.frame > f and next_kf is None:
                next_kf = kf

        if prev_kf is None and next_kf is not None:
            if self.loop:
                prev_kf = kfs[-1]
                span = (self.frame_count - prev_kf.frame) + next_kf.frame
                dist = (self.frame_count - prev_kf.frame) + f
            else:
                return {b: next_kf.bones.get(b, BonePose()) for b in all_bones}
        elif next_kf is None and prev_kf is not None:
            if self.loop:
                next_kf = kfs[0]
                span = (self.frame_count - prev_kf.frame) + next_kf.frame
                dist = f - prev_kf.frame
            else:
                return {b: prev_kf.bones.get(b, BonePose()) for b in all_bones}
        elif prev_kf is not None and next_kf is not None:
            span = next_kf.frame - prev_kf.frame
            dist = f - prev_kf.frame
        else:
            return {}

        t = _apply_easing(dist / max(1, span), prev_kf.easing)
        zero = BonePose()
        return {
            b: _lerp_pose(prev_kf.bones.get(b, zero), next_kf.bones.get(b, zero), t)
            for b in all_bones
        }

    def set_keyframe(self, frame: int, bones: dict[str, BonePose], easing: str = "ease_in_out") -> None:
        self.keyframes = [k for k in self.keyframes if k.frame != frame]
        self.keyframes.append(SkeletonKeyframe(frame=frame, bones=bones, easing=easing))
        self.keyframes.sort(key=lambda k: k.frame)

    def delete_keyframe(self, frame: int) -> None:
        self.keyframes = [k for k in self.keyframes if k.frame != frame]

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": "pixelai.voxel_anim.v1",
            "name": self.name,
            "frame_count": self.frame_count,
            "fps": self.fps,
            "loop": self.loop,
            "keyframes": [k.to_dict() for k in sorted(self.keyframes, key=lambda x: x.frame)],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VoxelAnimationClip:
        return cls(
            name=str(data.get("name", "clip")),
            frame_count=int(data.get("frame_count", 8)),
            fps=int(data.get("fps", 8)),
            loop=bool(data.get("loop", True)),
            keyframes=[SkeletonKeyframe.from_dict(k) for k in data.get("keyframes", [])],
        )

    def save(self, path: str | Path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return p

    @classmethod
    def load(cls, path: str | Path) -> VoxelAnimationClip:
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


@dataclass(slots=True)
class VoxelItem:
    """A reusable voxel tool/weapon/accessory that attaches to a bone socket."""

    name: str
    socket: str = "hand_r"
    grip: tuple[float, float, float] = (0.0, 0.0, 0.0)
    voxels: dict[Coord3, int] = field(default_factory=dict)
    palette: VoxelPalette | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": "pixelai.voxel_item.v1",
            "name": self.name,
            "socket": self.socket,
            "grip": list(self.grip),
            "palette": self.palette.to_dict() if self.palette else None,
            "voxels": [[x, y, z, c] for (x, y, z), c in self.voxels.items()],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VoxelItem:
        pal = VoxelPalette.from_dict(data["palette"]) if data.get("palette") else None
        vox = {(int(v[0]), int(v[1]), int(v[2])): int(v[3]) for v in data.get("voxels", [])}
        grip_raw = data.get("grip", (0.0, 0.0, 0.0))
        return cls(
            name=str(data.get("name", "item")),
            socket=str(data.get("socket", "hand_r")),
            grip=(float(grip_raw[0]), float(grip_raw[1]), float(grip_raw[2])),
            voxels=vox,
            palette=pal,
        )

    def save(self, path: str | Path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return p

    @classmethod
    def load(cls, path: str | Path) -> VoxelItem:
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


@dataclass(slots=True)
class Bone:
    """A single bone in a hierarchical skeleton owning a sectioned voxel part."""

    name: str
    parent: str | None = None
    joint: tuple[float, float, float] = (0.0, 0.0, 0.0)
    tail: tuple[float, float, float] = (0.0, 0.0, 1.0)
    voxels: dict[Coord3, int] = field(default_factory=dict)
    socket_name: str | None = None
    part_group: str = "body"

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "parent": self.parent,
            "joint": list(self.joint),
            "tail": list(self.tail),
            "socket_name": self.socket_name,
            "part_group": self.part_group,
            "voxels": [[x, y, z, c] for (x, y, z), c in self.voxels.items()],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Bone:
        vox = {(int(v[0]), int(v[1]), int(v[2])): int(v[3]) for v in data.get("voxels", [])}
        j = data.get("joint", (0.0, 0.0, 0.0))
        t = data.get("tail", (0.0, 0.0, 1.0))
        return cls(
            name=str(data["name"]),
            parent=data.get("parent"),
            joint=(float(j[0]), float(j[1]), float(j[2])),
            tail=(float(t[0]), float(t[1]), float(t[2])),
            voxels=vox,
            socket_name=data.get("socket_name"),
            part_group=str(data.get("part_group", "body")),
        )


@dataclass(slots=True)
class VoxelSkeleton:
    """Hierarchical Blender-style skeleton with sectioned voxel parts and item sockets."""

    name: str
    palette: VoxelPalette
    bones: list[Bone] = field(default_factory=list)
    attached_items: dict[str, VoxelItem] = field(default_factory=dict)

    def get_bone(self, name: str) -> Bone | None:
        for b in self.bones:
            if b.name == name:
                return b
        return None

    def attach_item(self, item: VoxelItem, bone_name: str | None = None) -> None:
        target = bone_name or item.socket
        self.attached_items[target] = item

    def detach_item(self, bone_name: str) -> None:
        self.attached_items.pop(bone_name, None)

    def _ordered_bones(self) -> list[Bone]:
        """Return bones in topological parent-before-child order."""
        by_name = {b.name: b for b in self.bones}
        visited: set[str] = set()
        ordered: list[Bone] = []

        def visit(b: Bone) -> None:
            if b.name in visited:
                return
            if b.parent and b.parent in by_name:
                visit(by_name[b.parent])
            visited.add(b.name)
            ordered.append(b)

        for b in self.bones:
            visit(b)
        return ordered

    def compute_world_transforms(
        self, pose: dict[str, BonePose] | None = None
    ) -> dict[str, Mat4]:
        """Compute Forward Kinematics 4x4 world matrices for every bone."""
        pose = pose or {}
        transforms: dict[str, Mat4] = {}
        for bone in self._ordered_bones():
            parent_m = transforms.get(bone.parent, _mat4_identity()) if bone.parent else _mat4_identity()
            bp = pose.get(bone.name)
            if bp is None or (
                bp.rx == 0.0 and bp.ry == 0.0 and bp.rz == 0.0
                and bp.tx == 0.0 and bp.ty == 0.0 and bp.tz == 0.0
            ):
                transforms[bone.name] = parent_m
                continue

            jx, jy, jz = bone.joint
            # Translate to joint origin, rotate (Z * Y * X), translate back + local offset
            m_to_origin = _mat4_translate(-jx, -jy, -jz)
            m_rot = _mat4_mul(_mat4_rot_z(bp.rz), _mat4_mul(_mat4_rot_y(bp.ry), _mat4_rot_x(bp.rx)))
            m_back = _mat4_translate(jx + bp.tx, jy + bp.ty, jz + bp.tz)
            local_m = _mat4_mul(m_back, _mat4_mul(m_rot, m_to_origin))
            transforms[bone.name] = _mat4_mul(parent_m, local_m)
        return transforms

    def pose_to_model(self, pose: dict[str, BonePose] | None = None) -> VoxelModel:
        """Transform all sectioned bone voxels + attached items into a single VoxelModel."""
        transforms = self.compute_world_transforms(pose)
        # Merge palette with any attached item palettes
        ramps = list(self.palette.ramps)
        item_palette_offsets: dict[str, int] = {}
        for bname, item in self.attached_items.items():
            if item.palette and item.palette.ramps:
                item_palette_offsets[bname] = len(ramps)
                ramps.extend(item.palette.ramps)
        combined_palette = VoxelPalette(ramps=ramps)

        merged: dict[Coord3, int] = {}
        for bone in self._ordered_bones():
            m = transforms[bone.name]
            for (vx, vy, vz), color_idx in bone.voxels.items():
                wx, wy, wz = _mat4_transform_point(m, float(vx), float(vy), float(vz))
                merged[(round(wx), round(wy), round(wz))] = color_idx

            # Render attached item on this bone's socket/tail
            item = self.attached_items.get(bone.name) or (
                self.attached_items.get(bone.socket_name) if bone.socket_name else None
            )
            if item is not None:
                offset_idx = item_palette_offsets.get(bone.name, 0)
                if bone.socket_name and bone.socket_name in item_palette_offsets:
                    offset_idx = item_palette_offsets[bone.socket_name]
                tx, ty, tz = bone.tail
                gx, gy, gz = item.grip
                for (ix, iy, iz), c_idx in item.voxels.items():
                    bx = (ix - gx) + tx
                    by = (iy - gy) + ty
                    bz = (iz - gz) + tz
                    wx, wy, wz = _mat4_transform_point(m, bx, by, bz)
                    if offset_idx > 0:
                        r_i, s_i = decode_voxel_value(c_idx)
                        mapped_c = encode_voxel_value(r_i + offset_idx, s_i)
                    else:
                        mapped_c = c_idx
                    merged[(round(wx), round(wy), round(wz))] = mapped_c

        return VoxelModel(
            palette=combined_palette,
            layers=[VoxelLayer(id=self.name, voxels=merged)],
            pivot=(0, 0, 12),
        )

    def project_skeleton_overlay(
        self,
        pose: dict[str, BonePose] | None,
        camera: VoxelCamera,
        width: int,
        height: int,
        scale: int = 1,
    ) -> list[dict[str, Any]]:
        """Project 3D bone joints and tails into 2D viewport pixel coordinates."""
        transforms = self.compute_world_transforms(pose)
        model = self.pose_to_model(pose)
        px_off, py_off, pz_off = model.pivot

        def proj(pt: tuple[float, float, float]) -> tuple[float, float, float]:
            sx, sy, depth = camera.project(
                pt[0] - px_off, pt[1] - py_off, pt[2] - pz_off, width, height
            )
            return (round(sx * scale, 1), round(sy * scale, 1), round(depth, 2))

        overlay: list[dict[str, Any]] = []
        for bone in self._ordered_bones():
            m = transforms[bone.name]
            wj = _mat4_transform_point(m, *bone.joint)
            wt = _mat4_transform_point(m, *bone.tail)
            x0, y0, d0 = proj(wj)
            x1, y1, d1 = proj(wt)
            overlay.append({
                "name": bone.name,
                "parent": bone.parent,
                "part_group": bone.part_group,
                "socket_name": bone.socket_name,
                "x0": x0,
                "y0": y0,
                "x1": x1,
                "y1": y1,
                "depth": round((d0 + d1) * 0.5, 2),
                "voxel_count": len(bone.voxels),
            })
        return overlay

    def render_pose(
        self,
        pose: dict[str, BonePose] | None = None,
        *,
        yaw: float = 25.0,
        elev: float = 18.0,
        scale: int = 4,
        size: tuple[int, int] = (48, 48),
        outline: str = "outer",
        bg: RGBA | None = None,
    ) -> Canvas:
        """Render the posed skeleton to a crisp pixel-art Canvas."""
        model = self.pose_to_model(pose)
        cam = VoxelCamera(yaw=yaw, elevation=elev)
        canvas = render_voxel_model(
            model,
            width=size[0],
            height=size[1],
            camera=cam,
        ).canvas
        if scale > 1:
            canvas = scale_nearest(canvas, scale)
        if bg is not None:
            for py in range(canvas.height):
                for px in range(canvas.width):
                    if canvas.get_pixel(px, py)[3] == 0:
                        canvas.set_pixel(px, py, bg)
        return canvas

    def render_clip(
        self,
        clip: VoxelAnimationClip,
        *,
        yaw: float = 25.0,
        elev: float = 18.0,
        scale: int = 4,
        size: tuple[int, int] = (48, 48),
        outline: str = "outer",
        bg: RGBA | None = None,
    ) -> list[Canvas]:
        """Render every frame of a VoxelAnimationClip to pixel-art Canvases."""
        frames: list[Canvas] = []
        for i in range(max(1, clip.frame_count)):
            pose = clip.evaluate(i)
            frames.append(
                self.render_pose(
                    pose,
                    yaw=yaw,
                    elev=elev,
                    scale=scale,
                    size=size,
                    outline=outline,
                    bg=bg,
                )
            )
        return frames

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": "pixelai.voxel_skeleton.v1",
            "name": self.name,
            "palette": self.palette.to_dict(),
            "bones": [b.to_dict() for b in self.bones],
            "attached_items": {k: v.to_dict() for k, v in self.attached_items.items()},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VoxelSkeleton:
        palette = VoxelPalette.from_dict(data["palette"])
        bones = [Bone.from_dict(b) for b in data.get("bones", [])]
        items = {
            str(k): VoxelItem.from_dict(v)
            for k, v in data.get("attached_items", {}).items()
        }
        return cls(
            name=str(data.get("name", "skeleton")),
            palette=palette,
            bones=bones,
            attached_items=items,
        )

    def save(self, path: str | Path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return p

    @classmethod
    def load(cls, path: str | Path) -> VoxelSkeleton:
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
