"""Backend API for the PixelAI Voxel Skeleton Suite GUI."""

from __future__ import annotations

import base64
import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.exporter import export_png
from pixelai.voxel.anim import export_animation_gif, export_animation_sheet
from pixelai.voxel.camera import VoxelCamera
from pixelai.voxel.library import VoxelSuiteLibrary
from pixelai.voxel.ramps import encode_voxel_value
from pixelai.voxel.skeleton import BonePose, VoxelAnimationClip, VoxelSkeleton


def _canvas_to_b64_png(canvas: Canvas) -> str:
    img = Image.new("RGBA", (canvas.width, canvas.height))
    pixels = img.load()
    assert pixels is not None
    for y in range(canvas.height):
        for x in range(canvas.width):
            pixels[x, y] = canvas.get_pixel(x, y)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


@dataclass
class SuiteState:
    """In-memory state for the interactive Voxel Skeleton Suite."""

    library: VoxelSuiteLibrary = field(default_factory=VoxelSuiteLibrary)
    skeleton: VoxelSkeleton = field(default_factory=lambda: VoxelSuiteLibrary().load_body("organic_adventurer"))
    clip: VoxelAnimationClip = field(default_factory=lambda: VoxelSuiteLibrary().load_animation("walk"))
    current_frame: int = 0
    history: list = field(default_factory=list)
    future: list = field(default_factory=list)

    def snapshot(self):
        return {"skeleton": self.skeleton.to_dict(), "clip": self.clip.to_dict()}

    def restore(self, snapshot):
        skeleton = VoxelSkeleton.from_dict(snapshot["skeleton"])
        clip = VoxelAnimationClip.from_dict(snapshot["clip"])
        self.skeleton, self.clip = skeleton, clip
        return self.get_state_payload()

    def checkpoint(self):
        self.history.append(self.snapshot())
        self.history = self.history[-60:]
        self.future.clear()

    def undo(self, redo=False):
        source, target = (self.future, self.history) if redo else (self.history, self.future)
        if source:
            target.append(self.snapshot())
            self.restore(source.pop())
        return self.get_state_payload()

    def get_library_payload(self) -> dict[str, Any]:
        return {
            "bodies": self.library.list_bodies(),
            "items": self.library.list_items(),
            "animations": self.library.list_animations(),
        }

    def get_state_payload(self) -> dict[str, Any]:
        palette_swatches = []
        for idx, ramp in enumerate(self.skeleton.palette.ramps):
            rgba = ramp.colors[min(2, len(ramp.colors) - 1)]
            palette_swatches.append({
                "ramp_index": idx,
                "voxel_value": encode_voxel_value(idx, min(2, len(ramp.colors) - 1)),
                "name": ramp.name,
                "hex": f"#{rgba[0]:02x}{rgba[1]:02x}{rgba[2]:02x}",
            })
        return {
            "skeleton_name": self.skeleton.name,
            "bones": [
                {
                    "name": b.name,
                    "parent": b.parent,
                    "joint": list(b.joint),
                    "tail": list(b.tail),
                    "socket_name": b.socket_name,
                    "part_group": b.part_group,
                    "voxel_count": len(b.voxels),
                    "voxels": [[*coordinate, value] for coordinate, value in b.voxels.items()],
                }
                for b in self.skeleton.bones
            ],
            "attached_items": {
                sock: {"name": it.name, "socket": it.socket, "voxel_count": len(it.voxels)}
                for sock, it in self.skeleton.attached_items.items()
            },
            "palette": palette_swatches,
            "voxel_colors": {
                str(encode_voxel_value(index, shade)): f"#{color[0]:02x}{color[1]:02x}{color[2]:02x}"
                for index, ramp in enumerate(self.skeleton.palette.ramps)
                for shade, color in enumerate(ramp.colors)
            },
            "clip": self.clip.to_dict(),
            "current_frame": self.current_frame,
        }

    def load_body(self, name: str) -> dict[str, Any]:
        prev_items = dict(self.skeleton.attached_items)
        self.skeleton = self.library.load_body(name)
        for sock, item in prev_items.items():
            self.skeleton.attach_item(item, sock)
        return self.get_state_payload()

    def equip_item(self, item_name: str | None, socket: str | None = None, remove: bool = False) -> dict[str, Any]:
        if remove:
            if socket:
                self.skeleton.detach_item(socket)
            elif item_name:
                for k, v in list(self.skeleton.attached_items.items()):
                    if v.name == item_name:
                        self.skeleton.detach_item(k)
        elif item_name:
            item = self.library.load_item(item_name)
            self.skeleton.attach_item(item, socket or item.socket)
        return self.get_state_payload()

    def load_animation(self, name: str) -> dict[str, Any]:
        self.clip = self.library.load_animation(name)
        self.current_frame = 0
        return self.get_state_payload()

    def render_frame(self, payload: dict[str, Any]) -> dict[str, Any]:
        frame = int(payload.get("frame", self.current_frame))
        self.current_frame = frame
        yaw = float(payload.get("yaw", 35.0))
        elev = float(payload.get("elev", 18.0))
        scale = max(1, min(8, int(payload.get("scale", 5))))
        size_w = max(24, min(96, int(payload.get("width", 48))))
        size_h = max(24, min(96, int(payload.get("height", 48))))

        # Start from evaluated clip pose, then apply any live interactive overrides
        pose = self.clip.evaluate(frame)
        if payload.get("rest_pose"):
            pose = {}
        overrides = {} if payload.get("rest_pose") else payload.get("pose_overrides") or {}
        for bname, pdict in overrides.items():
            pose[str(bname)] = BonePose.from_dict(pdict)

        canvas = self.skeleton.render_pose(
            pose,
            yaw=yaw,
            elev=elev,
            scale=scale,
            size=(size_w, size_h),
        )
        cam = VoxelCamera(yaw=yaw, elevation=elev)
        overlay = self.skeleton.project_skeleton_overlay(
            pose, cam, size_w, size_h, scale=scale
        )
        return {
            "image": _canvas_to_b64_png(canvas),
            "width": canvas.width,
            "height": canvas.height,
            "frame": frame,
            "pose": {k: v.to_dict() for k, v in pose.items()},
            "transforms": self.skeleton.compute_world_transforms(pose),
            "overlay": overlay,
        }

    def edit_voxel(self, payload: dict[str, Any]) -> dict[str, Any]:
        bone_name = str(payload["bone"])
        bone = self.skeleton.get_bone(bone_name)
        if bone is None:
            raise KeyError(f"Unknown bone: {bone_name}")
        x, y, z = int(payload["x"]), int(payload["y"]), int(payload["z"])
        action = str(payload.get("action", "add"))
        if action == "erase":
            bone.voxels.pop((x, y, z), None)
        else:
            color_val = int(payload.get("color", encode_voxel_value(1, 2)))
            bone.voxels[(x, y, z)] = color_val
        return {
            "bone": bone.name,
            "voxel_count": len(bone.voxels),
        }

    def update_keyframe(self, payload: dict[str, Any]) -> dict[str, Any]:
        frame = int(payload["frame"])
        action = str(payload.get("action", "set"))
        if action == "delete":
            self.clip.delete_keyframe(frame)
        else:
            bones_raw = payload.get("bones", {})
            bones_pose = {
                str(k): BonePose.from_dict(v)
                for k, v in bones_raw.items()
            }
            easing = str(payload.get("easing", "ease_in_out"))
            self.clip.set_keyframe(frame, bones_pose, easing=easing)
        if "fps" in payload:
            self.clip.fps = max(1, min(30, int(payload["fps"])))
        if "frame_count" in payload:
            self.clip.frame_count = max(2, min(64, int(payload["frame_count"])))
        return {"clip": self.clip.to_dict()}

    def save_asset(self, payload: dict[str, Any]) -> dict[str, Any]:
        kind = str(payload.get("kind", "body"))
        name = str(payload.get("name", "")).strip()
        if kind == "body":
            saved = self.library.save_body(self.skeleton, name or self.skeleton.name)
        elif kind == "animation":
            saved = self.library.save_animation(self.clip, name or self.clip.name)
        elif kind == "item":
            socket = str(payload.get("socket", "hand_r"))
            item = self.skeleton.attached_items.get(socket)
            if item is None:
                raise ValueError(f"No item equipped on socket '{socket}'")
            saved = self.library.save_item(item, name or item.name)
        else:
            raise ValueError(f"Unknown asset kind: {kind}")
        return {"saved": str(saved), "library": self.get_library_payload()}

    def export_asset(self, payload: dict[str, Any]) -> dict[str, Any]:
        kind = str(payload.get("kind", "gif"))
        out_path = Path(str(payload.get("path", f"output/{self.skeleton.name}_{self.clip.name}.{kind}")))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        yaw = float(payload.get("yaw", 35.0))
        elev = float(payload.get("elev", 18.0))
        scale = max(1, min(8, int(payload.get("scale", 4))))
        size = (int(payload.get("width", 48)), int(payload.get("height", 48)))

        if kind == "png":
            frame = int(payload.get("frame", self.current_frame))
            pose = self.clip.evaluate(frame)
            if payload.get("rest_pose"):
                pose = {}
            overrides = {} if payload.get("rest_pose") else payload.get("pose_overrides") or {}
            for name, value in overrides.items():
                pose[name] = BonePose.from_dict(value)
            canvas = self.skeleton.render_pose(pose, yaw=yaw, elev=elev, scale=scale, size=size)
            export_png(canvas, str(out_path))
        elif kind == "sheet":
            frames = self.skeleton.render_clip(self.clip, yaw=yaw, elev=elev, scale=scale, size=size)
            export_animation_sheet(frames, out_path)
        elif kind == "gif":
            frames = self.skeleton.render_clip(self.clip, yaw=yaw, elev=elev, scale=scale, size=size)
            ms = max(20, int(round(1000 / max(1, self.clip.fps))))
            export_animation_gif(frames, out_path, ms=ms)
        else:
            raise ValueError(f"Unknown export kind: {kind}")
        mime = "image/gif" if kind == "gif" else "image/png"
        return {"exported": str(out_path), "kind": kind,
                "download": f"data:{mime};base64," + base64.b64encode(out_path.read_bytes()).decode("ascii"),
                "filename": out_path.name}
