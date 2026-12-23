"""Multi-part articulated sprite-stack rig builder and interactive HTML5 viewer.

Supports building and exporting articulated fake-3D pixel-art assets (e.g.
turret over hull, hinged chest lid, spinning rotor over fuselage) as:
- Per-part horizontal slice strips (`<part>_slices.png`, `<part>_normals.png`,
  `<part>_emissive.png`, `<part>_materials.png`).
- A declarative `rig.json` manifest with shared parent ground Y, `z_base`,
  pivot coordinates, and hinge limits.
- A standalone self-contained HTML5 interactive rig viewer with body yaw and
  per-part articulation controls.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image

from pixelai.stack_core import (
    MAT_CHROME,
    MAT_GLASS,
    MAT_MATTE,
    MAT_SATIN,
    VoxelVolume,
)
from pixelai.stack_render import (
    DEFAULT_OUTLINE_COLOR,
    _apply_external_outline,
    _img_to_data_uri,
    _split_strip,
)


@dataclass
class DecalSpec:
    """Crisp 2D decal plane attached to a rig part (screens, dials, logos)."""

    name: str
    image: Image.Image
    part: str
    position: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    normal: Tuple[float, float, float] = (0.0, 1.0, 0.0)
    width_vox: float = 4.0
    height_vox: float = 4.0


def export_decal(decal: DecalSpec, out_dir: str) -> Dict[str, Any]:
    """Save a crisp 2D decal PNG and return its manifest dictionary entry."""
    os.makedirs(out_dir, exist_ok=True)
    decal_file = f"{decal.name}_decal.png"
    decal.image.convert("RGBA").save(os.path.join(out_dir, decal_file))
    return {
        "name": decal.name,
        "path": decal_file,
        "part": decal.part,
        "position": [float(decal.position[0]), float(decal.position[1]), float(decal.position[2])],
        "normal": [float(decal.normal[0]), float(decal.normal[1]), float(decal.normal[2])],
        "width_vox": float(decal.width_vox),
        "height_vox": float(decal.height_vox),
    }


@dataclass
class RigPartSpec:
    """Metadata describing one articulated part inside a sprite-stack rig."""

    name: str
    volume: VoxelVolume
    parent: Optional[str] = None
    z_base: int = 0
    pivot: Tuple[float, float] = (0.0, 0.0)
    hinge_axis: str = "yaw"  # "yaw" (spin around Z) or "pitch" (hinged lid)
    default_deg: float = 0.0
    min_deg: float = -180.0
    max_deg: float = 180.0
    offset: Tuple[float, float] = (0.0, 0.0)


@dataclass
class ExportedRigPart:
    """Serialized manifest entry for an exported rig part."""

    name: str
    slices_path: str
    normals_path: str
    emissive_path: str
    materials_path: str
    width: int
    depth: int
    slices: int
    parent: Optional[str] = None
    z_base: int = 0
    pivot: List[float] = field(default_factory=lambda: [0.0, 0.0])
    hinge_axis: str = "yaw"
    default_deg: float = 0.0
    min_deg: float = -180.0
    max_deg: float = 180.0
    offset: List[float] = field(default_factory=lambda: [0.0, 0.0])

    def to_dict(self) -> Dict[str, object]:
        return {
            "name": self.name,
            "slices_path": self.slices_path,
            "normals_path": self.normals_path,
            "emissive_path": self.emissive_path,
            "materials_path": self.materials_path,
            "width": self.width,
            "depth": self.depth,
            "slices": self.slices,
            "parent": self.parent,
            "z_base": self.z_base,
            "pivot": self.pivot,
            "hinge_axis": self.hinge_axis,
            "default_deg": self.default_deg,
            "min_deg": self.min_deg,
            "max_deg": self.max_deg,
            "offset": self.offset,
        }


def export_rig_part(part: RigPartSpec, out_dir: str) -> ExportedRigPart:
    """Export all slice strips (albedo, normals, emissive, materials) for a rig part."""
    os.makedirs(out_dir, exist_ok=True)
    slices_file = f"{part.name}_slices.png"
    normals_file = f"{part.name}_normals.png"
    emissive_file = f"{part.name}_emissive.png"
    materials_file = f"{part.name}_materials.png"

    part.volume.to_slice_strip().save(os.path.join(out_dir, slices_file))
    part.volume.compute_normal_strip().save(os.path.join(out_dir, normals_file))
    part.volume.compute_emissive_strip().save(os.path.join(out_dir, emissive_file))
    part.volume.compute_material_strip().save(os.path.join(out_dir, materials_file))

    return ExportedRigPart(
        name=part.name,
        slices_path=slices_file,
        normals_path=normals_file,
        emissive_path=emissive_file,
        materials_path=materials_file,
        width=part.volume.width,
        depth=part.volume.depth,
        slices=part.volume.height,
        parent=part.parent,
        z_base=part.z_base,
        pivot=[float(part.pivot[0]), float(part.pivot[1])],
        hinge_axis=part.hinge_axis,
        default_deg=float(part.default_deg),
        min_deg=float(part.min_deg),
        max_deg=float(part.max_deg),
        offset=[float(part.offset[0]), float(part.offset[1])],
    )


def build_articulated_preset(preset: str) -> List[RigPartSpec]:
    """Build deterministic multi-part VoxelVolume presets for articulated sprite stacks."""
    if preset == "tank":
        hull = VoxelVolume(18, 24, 10)
        # Tracks
        hull.fill_box(1, 2, 0, 5, 22, 5, (48, 52, 58, 255), material=MAT_MATTE)
        hull.fill_box(13, 2, 0, 17, 22, 5, (48, 52, 58, 255), material=MAT_MATTE)
        # Main armored hull
        hull.rrect_prism(3, 3, 2, 15, 21, 9, radius=2.0, color=(86, 114, 78, 255), material=MAT_SATIN)
        # Headlights (emissive)
        hull.fill_box(4, 20, 5, 6, 22, 7, (255, 240, 150, 255), material=MAT_GLASS, emissive=True)
        hull.fill_box(12, 20, 5, 14, 22, 7, (255, 240, 150, 255), material=MAT_GLASS, emissive=True)
        hull.shade_surface()

        turret = VoxelVolume(14, 22, 7)
        turret.rrect_prism(3, 4, 0, 11, 13, 6, radius=2.0, color=(98, 128, 88, 255), material=MAT_SATIN)
        # Cannon barrel extending toward +Y (front)
        turret.tube((7.0, 12.0, 3.0), (7.0, 21.0, 3.0), radius=1.3, color=(70, 82, 76, 255), material=MAT_CHROME)
        turret.shade_surface()

        return [
            RigPartSpec(
                name="hull",
                volume=hull,
                parent=None,
                z_base=0,
                pivot=(8.5, 11.5),
            ),
            RigPartSpec(
                name="turret",
                volume=turret,
                parent="hull",
                z_base=9,
                pivot=(6.5, 8.5),
                hinge_axis="yaw",
                default_deg=0.0,
                min_deg=-180.0,
                max_deg=180.0,
            ),
        ]

    if preset == "chest":
        base = VoxelVolume(16, 12, 8)
        base.rrect_prism(1, 1, 0, 15, 11, 8, radius=1.5, color=(138, 88, 48, 255), material=MAT_MATTE)
        # Hollow interior + gold coins
        base.fill_box(3, 3, 4, 13, 9, 8, (245, 202, 68, 255), material=MAT_CHROME, emissive=True)
        # Brass lock plate on front
        base.fill_box(6, 10, 4, 10, 12, 7, (218, 178, 66, 255), material=MAT_CHROME)
        base.shade_surface()

        lid = VoxelVolume(16, 12, 5)
        lid.rrect_prism(1, 1, 0, 15, 11, 5, radius=1.5, color=(154, 100, 56, 255), material=MAT_MATTE)
        lid.fill_box(1, 1, 0, 3, 11, 5, (196, 158, 58, 255), material=MAT_CHROME)
        lid.fill_box(13, 1, 0, 15, 11, 5, (196, 158, 58, 255), material=MAT_CHROME)
        lid.shade_surface()

        return [
            RigPartSpec(name="base", volume=base, parent=None, z_base=0, pivot=(7.5, 5.5)),
            RigPartSpec(
                name="lid",
                volume=lid,
                parent="base",
                z_base=8,
                pivot=(7.5, 1.0),
                hinge_axis="pitch",
                default_deg=0.0,
                min_deg=0.0,
                max_deg=75.0,
            ),
        ]

    if preset == "rotorcraft":
        body = VoxelVolume(16, 22, 12)
        body.rrect_prism(3, 4, 2, 13, 19, 10, radius=2.5, color=(74, 120, 168, 255), material=MAT_SATIN)
        # Cockpit canopy
        body.rrect_prism(4, 14, 5, 12, 19, 9, radius=1.5, color=(150, 220, 245, 255), material=MAT_GLASS)
        # Tail boom
        body.tube((8.0, 4.0, 6.0), (8.0, 1.0, 8.0), radius=1.4, color=(64, 102, 144, 255), material=MAT_SATIN)
        # Skids
        body.tube((4.0, 6.0, 0.5), (4.0, 17.0, 0.5), radius=0.8, color=(56, 60, 66, 255), material=MAT_CHROME)
        body.tube((12.0, 6.0, 0.5), (12.0, 17.0, 0.5), radius=0.8, color=(56, 60, 66, 255), material=MAT_CHROME)
        body.shade_surface()

        rotor = VoxelVolume(20, 20, 3)
        rotor.fill_box(9, 9, 0, 11, 11, 3, (90, 96, 104, 255), material=MAT_CHROME)
        rotor.fill_box(1, 9, 1, 19, 11, 2, (46, 50, 56, 255), material=MAT_SATIN)
        rotor.fill_box(9, 1, 1, 11, 19, 2, (46, 50, 56, 255), material=MAT_SATIN)
        rotor.shade_surface()

        return [
            RigPartSpec(name="fuselage", volume=body, parent=None, z_base=0, pivot=(7.5, 10.5)),
            RigPartSpec(
                name="rotor",
                volume=rotor,
                parent="fuselage",
                z_base=11,
                pivot=(9.5, 9.5),
                hinge_axis="yaw",
                default_deg=0.0,
                min_deg=-180.0,
                max_deg=180.0,
            ),
        ]

    raise ValueError(f"Unknown articulated rig preset '{preset}'. Choose from: tank, chest, rotorcraft.")


def export_articulated_rig(
    name: str,
    parts: List[RigPartSpec],
    out_dir: str,
    html_path: Optional[str] = None,
    title: Optional[str] = None,
    decals: Optional[List[DecalSpec]] = None,
    motion: Optional[dict] = None,
) -> Dict[str, object]:
    """Export a multi-part articulated rig directory (`rig.json` + slice strips + optional decals & HTML viewer)."""
    os.makedirs(out_dir, exist_ok=True)
    exported = [export_rig_part(p, out_dir) for p in parts]
    exported_decals = [export_decal(d, out_dir) for d in (decals or [])]
    manifest: Dict[str, object] = {
        "schema": "pixelai.stack_rig.v1",
        "name": name,
        "parts": [e.to_dict() for e in exported],
        "decals": exported_decals,
    }
    if motion:
        manifest.update(motion)
    rig_json_path = os.path.join(out_dir, "rig.json")
    with open(rig_json_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)

    if html_path:
        html = generate_rig_viewer_html(parts, title=title or f"PixelAI Rig Viewer — {name}")
        parent_dir = os.path.dirname(os.path.abspath(html_path))
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        with open(html_path, "w", encoding="utf-8") as fh:
            fh.write(html)

    return {
        "ok": True,
        "name": name,
        "out_dir": out_dir,
        "rig_json": rig_json_path,
        "parts": [e.to_dict() for e in exported],
        "decals": exported_decals,
        "html": html_path,
    }


def load_rig_manifest(manifest_path: str) -> Tuple[Dict[str, Any], str]:
    """Load a rig.json manifest and return (manifest_dict, base_dir)."""
    with open(manifest_path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data, os.path.dirname(os.path.abspath(manifest_path))


def render_rig_angle_from_manifest(
    manifest_path: str,
    angle_deg: float = 0.0,
    part_angles: Optional[Dict[str, float]] = None,
    squash: float = 0.5,
    spacing: float = 1.0,
    scale: int = 1,
    style: str = "ext_outline",
    canvas_size: Optional[Tuple[int, int]] = None,
    outline: Optional[str] = None,
    face=None,
    deferred=None,
    layers=None,
    perfect=None,
    defer_cleanup=False,
) -> Image.Image:
    """Render all parts of a rig.json into one shared depth-buffered 1x pass before tracing a single outer 1px outline."""
    manifest, base_dir = load_rig_manifest(manifest_path)
    parts_meta = manifest.get("parts", [])
    if not parts_meta:
        raise ValueError("Rig manifest contains no parts.")

    overrides = part_angles or {}
    tone = outline if outline is not None else manifest.get("outline", "classic")
    if "joints" in manifest:
        from pixelai.stack_motion import project

        size = canvas_size or tuple(manifest["frame_size"])
        if face is None:
            face=manifest.get("face_mark",{}).get("anime")
        frame = project(
            manifest, base_dir, overrides, angle_deg, squash, spacing, size,
            face=face or None, deferred=deferred, layers=layers, projection=perfect,
        )
        if perfect and not defer_cleanup:
            frame = perfect.frame(frame)
        if style == "ext_outline":
            frame = _apply_external_outline(frame, outline_color=DEFAULT_OUTLINE_COLOR, tone=tone)
        if scale > 1:
            frame = frame.resize((frame.width * scale, frame.height * scale), Image.Resampling.NEAREST)
        return frame

    max_w = max(int(p["width"]) for p in parts_meta)
    max_d = max(int(p["depth"]) for p in parts_meta)
    max_z = max(int(p.get("z_base", 0)) + int(p["slices"]) for p in parts_meta)

    if canvas_size is None:
        diag = int(math.ceil(math.hypot(max_w, max_d))) + 6
        fw = diag + 6
        fh = int(math.ceil(diag * max(0.2, squash) + max_z * spacing)) + 12
    else:
        fw, fh = canvas_size

    # Shared depth buffer (stores highest world_z written per pixel)
    color_buf: List[Tuple[int, int, int, int]] = [(0, 0, 0, 0)] * (fw * fh)
    depth_buf: List[float] = [-1e9] * (fw * fh)

    diag_f = math.hypot(max_w, max_d)
    base_cx = fw * 0.5
    base_cy = fh - (diag_f * max(0.15, squash)) * 0.5 - 3.0

    # Collect all slices across all parts sorted by world_z (bottom-to-top)
    draw_ops: List[Tuple[int, Image.Image, float, float, float]] = []
    for p in parts_meta:
        strip_path = os.path.join(base_dir, p["slices_path"])
        with Image.open(strip_path) as im:
            strip = im.convert("RGBA")
        slice_count = int(p["slices"])
        z_base = int(p.get("z_base", 0))
        local_deg = float(overrides.get(p["name"], p.get("default_deg", 0.0)))
        part_yaw = angle_deg + (local_deg if p.get("hinge_axis", "yaw") == "yaw" else 0.0)
        off_x, off_y = p.get("offset", [0.0, 0.0])
        slices = _split_strip(strip, slice_count)
        for z_idx, sl in enumerate(slices):
            if sl.getbbox() is None:
                continue
            draw_ops.append((z_base + z_idx, sl, part_yaw, float(off_x), float(off_y)))

    draw_ops.sort(key=lambda item: item[0])

    for world_z, sl, part_yaw, off_x, off_y in draw_ops:
        rot = sl.rotate(part_yaw, resample=Image.Resampling.NEAREST, expand=True)
        rw, rh = rot.size
        sq_h = max(1, int(round(rh * max(0.15, squash))))
        squashed = (perfect.resize(rot, (rw, sq_h)) if perfect else
                    rot.resize((rw, sq_h), Image.Resampling.NEAREST))
        paste_x = int(round(base_cx - rw * 0.5 + off_x))
        paste_y = int(round(base_cy - sq_h * 0.5 - world_z * spacing + off_y))
        px = squashed.load()
        for sy in range(sq_h):
            ty = paste_y + sy
            if ty < 0 or ty >= fh:
                continue
            row_off = ty * fw
            for sx in range(rw):
                tx = paste_x + sx
                if tx < 0 or tx >= fw:
                    continue
                r, g, b, a = px[sx, sy]
                if a < 128:
                    continue
                # Depth combines world_z and screen-space y so front-facing slices win
                d_val = world_z * 1000.0 + sy
                idx = row_off + tx
                if d_val >= depth_buf[idx]:
                    depth_buf[idx] = d_val
                    color_buf[idx] = (r, g, b, a)

    frame = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    frame.putdata(color_buf)

    if perfect and not defer_cleanup:
        frame = perfect.frame(frame)
    if style == "ext_outline":
        frame = _apply_external_outline(frame, outline_color=DEFAULT_OUTLINE_COLOR, tone=tone)

    if scale > 1:
        frame = frame.resize((frame.width * scale, frame.height * scale), Image.Resampling.NEAREST)
    return frame


def bake_rig_directions_sheet(
    manifest_path: str,
    directions: int = 16,
    cols: Optional[int] = None,
    part_angles: Optional[Dict[str, float]] = None,
    squash: float = 0.5,
    spacing: float = 1.0,
    scale: int = 1,
    style: str = "ext_outline",
    outline: Optional[str] = None,
    perfect=None,
) -> Tuple[Image.Image, Dict[str, Any]]:
    """Bake a multi-directional spritesheet PNG from a rig.json manifest using shared depth buffering."""
    n = max(1, int(directions))
    grid_cols = cols if (cols is not None and cols > 0) else int(math.ceil(math.sqrt(n)))
    grid_rows = int(math.ceil(n / float(grid_cols)))

    frames: List[Image.Image] = []
    angles: List[float] = []
    base_size: Optional[Tuple[int, int]] = None
    for i in range(n):
        ang = (360.0 * i) / float(n)
        angles.append(round(ang, 2))
        fr = render_rig_angle_from_manifest(
            manifest_path,
            angle_deg=ang,
            part_angles=part_angles,
            squash=squash,
            spacing=spacing,
            scale=scale,
            style=style,
            outline=outline,
            perfect=perfect,
            canvas_size=base_size,
        )
        if base_size is None:
            base_size = (fr.width // max(1, scale), fr.height // max(1, scale))
        frames.append(fr)

    fw, fh = frames[0].size
    sheet = Image.new("RGBA", (fw * grid_cols, fh * grid_rows), (0, 0, 0, 0))
    for i, fr in enumerate(frames):
        r = i // grid_cols
        c = i % grid_cols
        sheet.paste(fr, (c * fw, r * fh), fr)

    meta: Dict[str, Any] = {
        "directions": n,
        "cols": grid_cols,
        "rows": grid_rows,
        "frame_width": fw,
        "frame_height": fh,
        "squash": squash,
        "spacing": spacing,
        "scale": scale,
        "style": style,
        "angles_deg": angles,
    }
    if style == "ext_outline":
        if outline is None:
            manifest, _ = load_rig_manifest(manifest_path)
            outline = manifest.get("outline", "classic")
        meta["outline"] = outline
    return sheet, meta


def render_rig_turntable_gif(
    manifest_path: str,
    out_path: str,
    frames: int = 24,
    fps: int = 12,
    squash: float = 0.5,
    spacing: float = 1.0,
    scale: int = 2,
    style: str = "ext_outline",
    animate_hinges: bool = False,
    outline: Optional[str] = None,
    perfect=None,
) -> Dict[str, Any]:
    """Render a 360-degree depth-buffered turntable GIF from a rig.json manifest."""
    n = max(4, int(frames))
    manifest, _ = load_rig_manifest(manifest_path)
    parts = manifest.get("parts", [])
    rendered: List[Image.Image] = []
    base_size: Optional[Tuple[int, int]] = None

    for i in range(n):
        t = i / float(n)
        ang = 360.0 * t
        part_angles: Dict[str, float] = {}
        if animate_hinges:
            wave = 0.5 * (1.0 - math.cos(2.0 * math.pi * t))
            for p in parts:
                lo = float(p.get("min_deg", 0.0))
                hi = float(p.get("max_deg", 0.0))
                if hi > lo:
                    part_angles[str(p["name"])] = lo + (hi - lo) * wave
        fr = render_rig_angle_from_manifest(
            manifest_path,
            angle_deg=ang,
            part_angles=part_angles or None,
            squash=squash,
            spacing=spacing,
            scale=scale,
            style=style,
            outline=outline,
            perfect=perfect,
            canvas_size=base_size,
        )
        if base_size is None:
            base_size = (fr.width // max(1, scale), fr.height // max(1, scale))
        rendered.append(fr)

    duration_ms = max(20, int(round(1000.0 / max(1, fps))))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    rendered[0].save(
        out_path,
        save_all=True,
        append_images=rendered[1:],
        duration=duration_ms,
        loop=0,
        disposal=2,
        transparency=0,
    )
    return {
        "path": out_path,
        "frames": n,
        "fps": fps,
        "animate_hinges": animate_hinges,
        "width": rendered[0].width,
        "height": rendered[0].height,
    }


def generate_rig_viewer_html_from_manifest(
    manifest_path: str,
    title: Optional[str] = None,
) -> str:
    """Generate a standalone self-contained HTML5 viewer directly from a rig.json manifest on disk."""
    manifest, base_dir = load_rig_manifest(manifest_path)
    embedded_parts = []
    for p in manifest.get("parts", []):
        strip_path = os.path.join(base_dir, p["slices_path"])
        with Image.open(strip_path) as im:
            strip_uri = _img_to_data_uri(im.convert("RGBA"))
        embedded_parts.append(
            {
                "name": p["name"],
                "parent": p.get("parent"),
                "z_base": int(p.get("z_base", 0)),
                "width": int(p["width"]),
                "depth": int(p["depth"]),
                "slices": int(p["slices"]),
                "pivot": p.get("pivot", [0.0, 0.0]),
                "hinge_axis": p.get("hinge_axis", "yaw"),
                "default_deg": float(p.get("default_deg", 0.0)),
                "min_deg": float(p.get("min_deg", -180.0)),
                "max_deg": float(p.get("max_deg", 180.0)),
                "strip": strip_uri,
            }
        )
    rig_name = str(manifest.get("name", "Rig"))
    return _render_rig_viewer_from_embedded(embedded_parts, title=title or f"PixelAI Rig Viewer — {rig_name}")


def generate_rig_viewer_html(parts: List[RigPartSpec], title: str = "PixelAI Articulated Rig Viewer") -> str:
    """Generate a standalone self-contained HTML5 viewer for an articulated multi-part sprite stack."""
    embedded_parts = []
    for p in parts:
        embedded_parts.append(
            {
                "name": p.name,
                "parent": p.parent,
                "z_base": p.z_base,
                "width": p.volume.width,
                "depth": p.volume.depth,
                "slices": p.volume.height,
                "pivot": [p.pivot[0], p.pivot[1]],
                "hinge_axis": p.hinge_axis,
                "default_deg": p.default_deg,
                "min_deg": p.min_deg,
                "max_deg": p.max_deg,
                "strip": _img_to_data_uri(p.volume.to_slice_strip()),
            }
        )
    return _render_rig_viewer_from_embedded(embedded_parts, title=title)


def _render_rig_viewer_from_embedded(embedded_parts: List[Dict[str, Any]], title: str) -> str:
    parts_json = json.dumps(embedded_parts)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{title}</title>
<style>
  body {{ margin:0; background:#141820; color:#e6ecf5; font-family:system-ui,sans-serif; display:flex; flex-direction:column; align-items:center; padding:16px; }}
  h1 {{ font-size:18px; margin:0 0 12px; }}
  canvas {{ background:#1d2430; border:1px solid #303a4b; image-rendering:pixelated; }}
  .controls {{ display:flex; flex-wrap:wrap; gap:12px; margin-top:12px; max-width:640px; justify-content:center; }}
  label {{ font-size:13px; display:flex; align-items:center; gap:6px; background:#1d2430; padding:6px 10px; border-radius:6px; }}
</style>
</head>
<body>
<h1>{title}</h1>
<canvas id="cv" width="384" height="384"></canvas>
<div class="controls" id="controls">
  <label>Body Yaw <input id="yaw" type="range" min="-180" max="180" value="35" /></label>
  <label>Pitch <input id="squash" type="range" min="25" max="100" value="55" /></label>
  <label><input id="spin" type="checkbox" checked /> Auto-Spin</label>
</div>
<script>
const PARTS = {parts_json};
const cv = document.getElementById('cv');
const ctx = cv.getContext('2d');
ctx.imageSmoothingEnabled = false;
const controls = document.getElementById('controls');
const yawEl = document.getElementById('yaw');
const squashEl = document.getElementById('squash');
const spinEl = document.getElementById('spin');

const partAngles = {{}};
const images = {{}};
let loaded = 0;

PARTS.forEach(p => {{
  partAngles[p.name] = p.default_deg || 0;
  if (p.parent) {{
    const lbl = document.createElement('label');
    lbl.textContent = p.name + ' (' + p.hinge_axis + ') ';
    const inp = document.createElement('input');
    inp.type = 'range';
    inp.min = p.min_deg;
    inp.max = p.max_deg;
    inp.value = p.default_deg;
    inp.oninput = () => {{ partAngles[p.name] = Number(inp.value); }};
    lbl.appendChild(inp);
    controls.appendChild(lbl);
  }}
  const img = new Image();
  img.onload = () => {{ loaded++; }};
  img.src = p.strip;
  images[p.name] = img;
}});

let autoYaw = 35;
function draw() {{
  requestAnimationFrame(draw);
  if (loaded < PARTS.length) return;
  if (spinEl.checked) {{
    autoYaw = (autoYaw + 0.6) % 360;
    yawEl.value = ((autoYaw + 180) % 360) - 180;
  }} else {{
    autoYaw = Number(yawEl.value);
  }}
  const bodyRad = autoYaw * Math.PI / 180;
  const squash = Number(squashEl.value) / 100;
  const scale = 6;
  ctx.clearRect(0, 0, cv.width, cv.height);

  // Sort parts by z_base ascending so child parts render cleanly above parents
  const ordered = [...PARTS].sort((a, b) => a.z_base - b.z_base);
  const cx = cv.width / 2;
  const cy = cv.height * 0.65;

  ordered.forEach(p => {{
    const img = images[p.name];
    const extraRad = (partAngles[p.name] || 0) * Math.PI / 180;
    const rad = p.hinge_axis === 'yaw' ? (bodyRad + extraRad) : bodyRad;
    const liftPitch = p.hinge_axis === 'pitch' ? (partAngles[p.name] || 0) * 0.04 : 0;
    for (let z = 0; z < p.slices; z++) {{
      const totalZ = p.z_base + z + liftPitch * (z / Math.max(1, p.slices));
      ctx.save();
      ctx.translate(cx, cy - totalZ * scale);
      ctx.scale(scale, scale * squash);
      ctx.rotate(rad);
      ctx.drawImage(img, z * p.width, 0, p.width, p.depth, -p.pivot[0], -p.pivot[1], p.width, p.depth);
      ctx.restore();
    }}
  }});
}}
requestAnimationFrame(draw);
</script>
</body>
</html>
"""
