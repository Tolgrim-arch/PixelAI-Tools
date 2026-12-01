"""Persistent reusable library for voxel skeleton bodies, items, and animation clips."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pixelai.voxel.organic_builder import ANIM_PRESETS, BODY_PRESETS, ITEM_PRESETS
from pixelai.voxel.skeleton import VoxelAnimationClip, VoxelItem, VoxelSkeleton


DEFAULT_LIBRARY_ROOT = Path("library/voxel_suite")


class VoxelSuiteLibrary:
    """Manages built-in presets and user-saved reusable bodies, items, and animations."""

    def __init__(self, root: str | Path = DEFAULT_LIBRARY_ROOT) -> None:
        self.root = Path(root)

    @property
    def bodies_dir(self) -> Path:
        return self.root / "bodies"

    @property
    def items_dir(self) -> Path:
        return self.root / "items"

    @property
    def anims_dir(self) -> Path:
        return self.root / "animations"

    def list_bodies(self) -> list[dict[str, Any]]:
        out = [{"name": k, "source": "builtin"} for k in sorted(BODY_PRESETS)]
        if self.bodies_dir.is_dir():
            for p in sorted(self.bodies_dir.glob("*.skel.json")):
                out.append({"name": p.name[:-10], "source": "saved", "path": str(p)})
        return out

    def list_items(self) -> list[dict[str, Any]]:
        out = [{"name": k, "source": "builtin"} for k in sorted(ITEM_PRESETS)]
        if self.items_dir.is_dir():
            for p in sorted(self.items_dir.glob("*.item.json")):
                out.append({"name": p.name[:-10], "source": "saved", "path": str(p)})
        return out

    def list_animations(self) -> list[dict[str, Any]]:
        out = [{"name": k, "source": "builtin"} for k in sorted(ANIM_PRESETS)]
        if self.anims_dir.is_dir():
            for p in sorted(self.anims_dir.glob("*.anim.json")):
                out.append({"name": p.name[:-10], "source": "saved", "path": str(p)})
        return out

    def load_body(self, name_or_path: str) -> VoxelSkeleton:
        p = Path(name_or_path)
        if p.is_file():
            return VoxelSkeleton.load(p)
        saved = self.bodies_dir / f"{name_or_path}.skel.json"
        if saved.is_file():
            return VoxelSkeleton.load(saved)
        if name_or_path in BODY_PRESETS:
            return BODY_PRESETS[name_or_path]()
        raise KeyError(f"Unknown voxel body preset or file: {name_or_path}")

    def load_item(self, name_or_path: str) -> VoxelItem:
        p = Path(name_or_path)
        if p.is_file():
            return VoxelItem.load(p)
        saved = self.items_dir / f"{name_or_path}.item.json"
        if saved.is_file():
            return VoxelItem.load(saved)
        if name_or_path in ITEM_PRESETS:
            return ITEM_PRESETS[name_or_path]()
        raise KeyError(f"Unknown voxel item preset or file: {name_or_path}")

    def load_animation(self, name_or_path: str) -> VoxelAnimationClip:
        p = Path(name_or_path)
        if p.is_file():
            return VoxelAnimationClip.load(p)
        saved = self.anims_dir / f"{name_or_path}.anim.json"
        if saved.is_file():
            return VoxelAnimationClip.load(saved)
        if name_or_path in ANIM_PRESETS:
            return ANIM_PRESETS[name_or_path]()
        raise KeyError(f"Unknown voxel animation clip or file: {name_or_path}")

    def save_body(self, skeleton: VoxelSkeleton, name: str | None = None) -> Path:
        safe = _sanitize(name or skeleton.name)
        skeleton.name = safe
        return skeleton.save(self.bodies_dir / f"{safe}.skel.json")

    def save_item(self, item: VoxelItem, name: str | None = None) -> Path:
        safe = _sanitize(name or item.name)
        item.name = safe
        return item.save(self.items_dir / f"{safe}.item.json")

    def save_animation(self, clip: VoxelAnimationClip, name: str | None = None) -> Path:
        safe = _sanitize(name or clip.name)
        clip.name = safe
        return clip.save(self.anims_dir / f"{safe}.anim.json")


def _sanitize(name: str) -> str:
    cleaned = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in name.strip())
    return cleaned or "untitled"
