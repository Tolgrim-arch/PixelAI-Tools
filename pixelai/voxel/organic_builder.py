"""Organic rounded voxel sculpting primitives, character presets, items, and reusable animation clips."""

from __future__ import annotations

import math
from typing import Iterable

from pixelai.voxel.model import Coord3
from pixelai.voxel.ramps import VoxelPalette, encode_voxel_value, ramp_from_color


def _c(ramp_idx: int, shade: int = 2) -> int:
    return encode_voxel_value(ramp_idx, shade)
from pixelai.voxel.skeleton import (
    Bone,
    BonePose,
    SkeletonKeyframe,
    VoxelAnimationClip,
    VoxelItem,
    VoxelSkeleton,
)


# ---------------------------------------------------------------------------
# Organic / Rounded Voxel Sculpting Primitives (Anti-Minecraft)
# ---------------------------------------------------------------------------

def vox_ellipsoid(
    cx: float,
    cy: float,
    cz: float,
    rx: float,
    ry: float,
    rz: float,
    color: int,
    *,
    p: float = 2.0,
) -> dict[Coord3, int]:
    """Generate a smooth rounded ellipsoid or superellipsoid (p=2.0 sphere, p=2.4 soft organic)."""
    out: dict[Coord3, int] = {}
    x0, x1 = math.floor(cx - rx - 0.5), math.ceil(cx + rx + 0.5)
    y0, y1 = math.floor(cy - ry - 0.5), math.ceil(cy + ry + 0.5)
    z0, z1 = math.floor(cz - rz - 0.5), math.ceil(cz + rz + 0.5)
    inv_rx = 1.0 / max(rx, 0.1)
    inv_ry = 1.0 / max(ry, 0.1)
    inv_rz = 1.0 / max(rz, 0.1)
    for x in range(x0, x1 + 1):
        dx = abs((x - cx) * inv_rx) ** p
        if dx > 1.0:
            continue
        for y in range(y0, y1 + 1):
            dy = abs((y - cy) * inv_ry) ** p
            if dx + dy > 1.0:
                continue
            for z in range(z0, z1 + 1):
                dz = abs((z - cz) * inv_rz) ** p
                if dx + dy + dz <= 1.0:
                    out[(x, y, z)] = color
    return out


def vox_tapered_capsule(
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    r0: float,
    r1: float,
    color: int,
) -> dict[Coord3, int]:
    """Generate a smooth tapered rounded capsule between p0 and p1 (ideal for organic limbs & handles)."""
    out: dict[Coord3, int] = {}
    ax, ay, az = p0
    bx, by, bz = p1
    vx, vy, vz = bx - ax, by - ay, bz - az
    seg_len2 = vx * vx + vy * vy + vz * vz
    rmax = max(r0, r1) + 0.5

    x0 = math.floor(min(ax, bx) - rmax)
    x1 = math.ceil(max(ax, bx) + rmax)
    y0 = math.floor(min(ay, by) - rmax)
    y1 = math.ceil(max(ay, by) + rmax)
    z0 = math.floor(min(az, bz) - rmax)
    z1 = math.ceil(max(az, bz) + rmax)

    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            for z in range(z0, z1 + 1):
                if seg_len2 < 1e-6:
                    t = 0.0
                else:
                    t = ((x - ax) * vx + (y - ay) * vy + (z - az) * vz) / seg_len2
                    t = max(0.0, min(1.0, t))
                px = ax + t * vx
                py = ay + t * vy
                pz = az + t * vz
                r = r0 + (r1 - r0) * t
                dx, dy, dz = x - px, y - py, z - pz
                if dx * dx + dy * dy + dz * dz <= r * r:
                    out[(x, y, z)] = color
    return out


def _merge(dst: dict[Coord3, int], *sources: dict[Coord3, int]) -> dict[Coord3, int]:
    for src in sources:
        dst.update(src)
    return dst


# ---------------------------------------------------------------------------
# Organic Humanoid Character Builder
# ---------------------------------------------------------------------------

def _build_organic_humanoid(
    name: str,
    palette: VoxelPalette,
    *,
    skin: int = 1,
    hair: int = 2,
    tunic: int = 3,
    accent: int = 4,
    pants: int = 5,
    boots: int = 6,
    eye: int = 0,
    helmet_style: str = "hair",  # "hair" | "knight_helm" | "wizard_hat"
    pauldron_size: float = 0.0,
) -> VoxelSkeleton:
    """Build a rounded, organic voxel humanoid with a Blender-style hierarchical skeleton."""
    # Coordinate convention: +X = forward (face), +Y = right, +Z = up
    skin = _c(skin)
    hair = _c(hair)
    tunic = _c(tunic)
    accent = _c(accent)
    pants = _c(pants)
    boots = _c(boots)
    eye = _c(eye, 1)

    # 1. Pelvis (rounded hips)
    pelvis_vox = vox_ellipsoid(0.0, 0.0, 7.5, 2.2, 3.0, 1.8, pants, p=2.2)
    # Belt band
    belt_vox = vox_ellipsoid(0.0, 0.0, 8.6, 2.4, 3.2, 0.9, accent, p=2.2)
    _merge(pelvis_vox, belt_vox)

    # 2. Torso (contoured rounded chest + tapered waist)
    torso_vox: dict[Coord3, int] = {}
    _merge(
        torso_vox,
        vox_ellipsoid(0.0, 0.0, 11.2, 2.5, 3.4, 3.0, tunic, p=2.2),
        vox_ellipsoid(0.3, 0.0, 12.2, 2.4, 3.6, 2.0, tunic, p=2.0),
        # Collar / chest trim
        vox_ellipsoid(1.2, 0.0, 13.0, 1.3, 1.8, 0.9, accent, p=2.0),
    )
    if pauldron_size > 0.0:
        _merge(
            torso_vox,
            vox_ellipsoid(0.0, -4.0, 13.3, 1.8 + pauldron_size, 1.8 + pauldron_size, 1.5, accent, p=2.0),
            vox_ellipsoid(0.0, 4.0, 13.3, 1.8 + pauldron_size, 1.8 + pauldron_size, 1.5, accent, p=2.0),
        )

    # 3. Head (rounded cranium, subtle chin, eyes, organic hair / helmet / hat)
    head_vox: dict[Coord3, int] = {}
    _merge(
        head_vox,
        # Neck
        vox_tapered_capsule((0.0, 0.0, 13.8), (0.0, 0.0, 15.2), 1.3, 1.1, skin),
        # Rounded head sphere
        vox_ellipsoid(0.1, 0.0, 17.6, 3.1, 3.1, 3.2, skin, p=2.0),
    )
    # Eyes on +X face
    head_vox[(3, -1, 18)] = eye
    head_vox[(3, 1, 18)] = eye

    if helmet_style == "hair":
        # Rounded organic hair cap + back hair
        hair_cap = vox_ellipsoid(-0.3, 0.0, 18.6, 3.3, 3.3, 2.8, hair, p=2.0)
        for (x, y, z), c in hair_cap.items():
            if z >= 19 or x <= 0 or abs(y) >= 3:
                head_vox[(x, y, z)] = c
        # Soft bangs
        for y in (-2, -1, 0, 1, 2):
            head_vox[(3, y, 20)] = hair
    elif helmet_style == "knight_helm":
        # Rounded closed visor helmet + crest plume
        helm = vox_ellipsoid(0.0, 0.0, 18.0, 3.4, 3.4, 3.5, tunic, p=2.1)
        _merge(head_vox, helm)
        # Dark visor slit
        for y in (-2, -1, 0, 1, 2):
            head_vox[(3, y, 18)] = eye
        # Rounded plume crest on top
        _merge(head_vox, vox_tapered_capsule((1.0, 0.0, 21.5), (-2.5, 0.0, 22.0), 1.0, 0.7, accent))
    elif helmet_style == "wizard_hat":
        # Wide rounded brim + tapered curved cone
        _merge(
            head_vox,
            vox_ellipsoid(0.0, 0.0, 20.2, 4.8, 4.8, 0.9, tunic, p=2.0),
            vox_tapered_capsule((0.0, 0.0, 20.8), (-0.8, 0.0, 24.5), 2.8, 1.3, tunic),
            vox_tapered_capsule((-0.8, 0.0, 24.5), (-2.2, 0.0, 26.5), 1.3, 0.4, tunic),
            vox_ellipsoid(0.0, 0.0, 21.0, 3.0, 3.0, 0.6, accent, p=2.0),
        )

    # 4. Left & Right Arms (upper arm + forearm with rounded elbow/hand joints)
    arm_l_vox = vox_tapered_capsule((0.0, -4.1, 13.0), (0.0, -4.4, 9.8), 1.35, 1.15, tunic)
    forearm_l_vox: dict[Coord3, int] = {}
    _merge(
        forearm_l_vox,
        vox_tapered_capsule((0.0, -4.4, 9.8), (0.4, -4.4, 7.0), 1.15, 0.95, skin),
        vox_ellipsoid(0.5, -4.4, 6.6, 1.1, 1.1, 1.1, skin, p=2.0),
    )

    arm_r_vox = vox_tapered_capsule((0.0, 4.1, 13.0), (0.0, 4.4, 9.8), 1.35, 1.15, tunic)
    forearm_r_vox: dict[Coord3, int] = {}
    _merge(
        forearm_r_vox,
        vox_tapered_capsule((0.0, 4.4, 9.8), (0.4, 4.4, 7.0), 1.15, 0.95, skin),
        vox_ellipsoid(0.5, 4.4, 6.6, 1.1, 1.1, 1.1, skin, p=2.0),
    )

    # 5. Left & Right Legs (thigh + shin + rounded boot)
    thigh_l_vox = vox_tapered_capsule((0.0, -1.7, 7.4), (0.0, -1.8, 3.8), 1.55, 1.3, pants)
    shin_l_vox: dict[Coord3, int] = {}
    _merge(
        shin_l_vox,
        vox_tapered_capsule((0.0, -1.8, 3.8), (0.0, -1.8, 1.0), 1.25, 1.1, boots),
        vox_ellipsoid(0.6, -1.8, 0.8, 1.7, 1.2, 1.0, boots, p=2.1),
    )

    thigh_r_vox = vox_tapered_capsule((0.0, 1.7, 7.4), (0.0, 1.8, 3.8), 1.55, 1.3, pants)
    shin_r_vox: dict[Coord3, int] = {}
    _merge(
        shin_r_vox,
        vox_tapered_capsule((0.0, 1.8, 3.8), (0.0, 1.8, 1.0), 1.25, 1.1, boots),
        vox_ellipsoid(0.6, 1.8, 0.8, 1.7, 1.2, 1.0, boots, p=2.1),
    )

    bones = [
        Bone(name="root", parent=None, joint=(0.0, 0.0, 0.0), tail=(0.0, 0.0, 7.5), part_group="root"),
        Bone(name="pelvis", parent="root", joint=(0.0, 0.0, 7.5), tail=(0.0, 0.0, 9.2), voxels=pelvis_vox, part_group="body"),
        Bone(name="torso", parent="pelvis", joint=(0.0, 0.0, 9.2), tail=(0.0, 0.0, 14.0), voxels=torso_vox, socket_name="back", part_group="body"),
        Bone(name="head", parent="torso", joint=(0.0, 0.0, 14.2), tail=(0.0, 0.0, 20.5), voxels=head_vox, socket_name="head", part_group="head"),
        Bone(name="arm_l", parent="torso", joint=(0.0, -4.1, 13.0), tail=(0.0, -4.4, 9.8), voxels=arm_l_vox, part_group="limb"),
        Bone(name="forearm_l", parent="arm_l", joint=(0.0, -4.4, 9.8), tail=(0.5, -4.4, 6.6), voxels=forearm_l_vox, socket_name="hand_l", part_group="limb"),
        Bone(name="arm_r", parent="torso", joint=(0.0, 4.1, 13.0), tail=(0.0, 4.4, 9.8), voxels=arm_r_vox, part_group="limb"),
        Bone(name="forearm_r", parent="arm_r", joint=(0.0, 4.4, 9.8), tail=(0.5, 4.4, 6.6), voxels=forearm_r_vox, socket_name="hand_r", part_group="limb"),
        Bone(name="thigh_l", parent="pelvis", joint=(0.0, -1.7, 7.4), tail=(0.0, -1.8, 3.8), voxels=thigh_l_vox, part_group="limb"),
        Bone(name="shin_l", parent="thigh_l", joint=(0.0, -1.8, 3.8), tail=(0.6, -1.8, 0.8), voxels=shin_l_vox, part_group="limb"),
        Bone(name="thigh_r", parent="pelvis", joint=(0.0, 1.7, 7.4), tail=(0.0, 1.8, 3.8), voxels=thigh_r_vox, part_group="limb"),
        Bone(name="shin_r", parent="thigh_r", joint=(0.0, 1.8, 3.8), tail=(0.6, 1.8, 0.8), voxels=shin_r_vox, part_group="limb"),
    ]
    return VoxelSkeleton(name=name, palette=palette, bones=bones)


def preset_organic_adventurer() -> VoxelSkeleton:
    palette = VoxelPalette(
        ramps=[
            ramp_from_color((28, 24, 36, 255), name="eye"),
            ramp_from_color((245, 204, 166, 255), name="skin"),
            ramp_from_color((128, 72, 48, 255), name="hair"),
            ramp_from_color((64, 138, 96, 255), name="tunic"),
            ramp_from_color((214, 164, 68, 255), name="gold_belt"),
            ramp_from_color((62, 76, 112, 255), name="pants"),
            ramp_from_color((92, 56, 42, 255), name="boots"),
        ]
    )
    return _build_organic_humanoid("organic_adventurer", palette, helmet_style="hair")


def preset_organic_knight() -> VoxelSkeleton:
    palette = VoxelPalette(
        ramps=[
            ramp_from_color((20, 22, 32, 255), name="visor"),
            ramp_from_color((168, 178, 196, 255), name="gauntlet"),
            ramp_from_color((140, 152, 172, 255), name="steel_dark"),
            ramp_from_color((188, 198, 214, 255), name="armor"),
            ramp_from_color((206, 62, 62, 255), name="plume_crimson"),
            ramp_from_color((112, 122, 142, 255), name="greaves"),
            ramp_from_color((78, 84, 102, 255), name="boots"),
        ]
    )
    return _build_organic_humanoid(
        "organic_knight", palette, helmet_style="knight_helm", pauldron_size=0.45
    )


def preset_organic_mage() -> VoxelSkeleton:
    palette = VoxelPalette(
        ramps=[
            ramp_from_color((24, 20, 38, 255), name="eye"),
            ramp_from_color((242, 208, 182, 255), name="skin"),
            ramp_from_color((215, 218, 232, 255), name="hair"),
            ramp_from_color((92, 62, 168, 255), name="robe"),
            ramp_from_color((244, 196, 74, 255), name="arcane_gold"),
            ramp_from_color((64, 44, 122, 255), name="robe_lower"),
            ramp_from_color((54, 38, 72, 255), name="boots"),
        ]
    )
    return _build_organic_humanoid("organic_mage", palette, helmet_style="wizard_hat")


BODY_PRESETS = {
    "organic_adventurer": preset_organic_adventurer,
    "organic_knight": preset_organic_knight,
    "organic_mage": preset_organic_mage,
}


# ---------------------------------------------------------------------------
# Reusable Sculpted Voxel Items (Tools & Weapons)
# ---------------------------------------------------------------------------

def item_sword() -> VoxelItem:
    pal = VoxelPalette(
        ramps=[
            ramp_from_color((118, 72, 46, 255), name="grip"),
            ramp_from_color((224, 178, 66, 255), name="guard"),
            ramp_from_color((206, 220, 236, 255), name="blade"),
        ]
    )
    vox: dict[Coord3, int] = {}
    _merge(
        vox,
        vox_ellipsoid(-1.5, 0.0, 0.0, 0.8, 0.8, 0.8, _c(1)),
        vox_tapered_capsule((-1.0, 0.0, 0.0), (1.5, 0.0, 0.0), 0.7, 0.7, _c(0)),
        vox_tapered_capsule((1.8, -2.0, 0.0), (1.8, 2.0, 0.0), 0.75, 0.75, _c(1)),
        vox_tapered_capsule((2.2, 0.0, 0.0), (9.5, 0.0, 0.0), 1.0, 0.35, _c(2)),
    )
    return VoxelItem(name="sword", socket="hand_r", grip=(0.0, 0.0, 0.0), voxels=vox, palette=pal)


def item_axe() -> VoxelItem:
    pal = VoxelPalette(
        ramps=[
            ramp_from_color((128, 82, 48, 255), name="haft"),
            ramp_from_color((182, 194, 210, 255), name="steel"),
        ]
    )
    vox: dict[Coord3, int] = {}
    _merge(
        vox,
        vox_tapered_capsule((-2.0, 0.0, 0.0), (7.5, 0.0, 0.0), 0.7, 0.75, _c(0)),
        vox_ellipsoid(6.0, 0.0, -1.5, 2.2, 0.7, 2.2, _c(1), p=2.0),
        vox_ellipsoid(6.2, 0.0, 1.2, 1.4, 0.7, 1.2, _c(1), p=2.0),
    )
    return VoxelItem(name="axe", socket="hand_r", grip=(0.0, 0.0, 0.0), voxels=vox, palette=pal)


def item_staff() -> VoxelItem:
    pal = VoxelPalette(
        ramps=[
            ramp_from_color((116, 74, 44, 255), name="wood"),
            ramp_from_color((232, 186, 68, 255), name="ring"),
            ramp_from_color((84, 224, 248, 255), name="crystal", emissive=True),
        ]
    )
    vox: dict[Coord3, int] = {}
    _merge(
        vox,
        vox_tapered_capsule((0.0, 0.0, -5.0), (0.0, 0.0, 8.0), 0.75, 0.85, _c(0)),
        vox_ellipsoid(0.0, 0.0, 8.2, 1.3, 1.3, 0.8, _c(1)),
        vox_ellipsoid(0.0, 0.0, 10.0, 1.8, 1.8, 1.8, _c(2, 3)),
    )
    return VoxelItem(name="staff", socket="hand_r", grip=(0.0, 0.0, 0.0), voxels=vox, palette=pal)


def item_shield() -> VoxelItem:
    pal = VoxelPalette(
        ramps=[
            ramp_from_color((178, 188, 204, 255), name="rim"),
            ramp_from_color((64, 104, 178, 255), name="face"),
            ramp_from_color((232, 188, 68, 255), name="emblem"),
        ]
    )
    vox: dict[Coord3, int] = {}
    _merge(
        vox,
        vox_ellipsoid(0.8, -0.5, 0.0, 0.9, 2.8, 3.4, _c(0), p=2.2),
        vox_ellipsoid(1.2, -0.5, 0.0, 0.6, 2.1, 2.7, _c(1), p=2.2),
        vox_ellipsoid(1.6, -0.5, 0.3, 0.5, 0.9, 1.0, _c(2), p=2.0),
    )
    return VoxelItem(name="shield", socket="hand_l", grip=(0.0, 0.0, 0.0), voxels=vox, palette=pal)


def item_pickaxe() -> VoxelItem:
    pal = VoxelPalette(
        ramps=[
            ramp_from_color((132, 86, 52, 255), name="handle"),
            ramp_from_color((164, 178, 198, 255), name="iron"),
        ]
    )
    vox: dict[Coord3, int] = {}
    _merge(
        vox,
        vox_tapered_capsule((-1.5, 0.0, 0.0), (6.5, 0.0, 0.0), 0.7, 0.75, _c(0)),
        vox_tapered_capsule((6.2, 0.0, 0.0), (4.8, 0.0, 3.8), 1.0, 0.4, _c(1)),
        vox_tapered_capsule((6.2, 0.0, 0.0), (4.8, 0.0, -3.8), 1.0, 0.4, _c(1)),
    )
    return VoxelItem(name="pickaxe", socket="hand_r", grip=(0.0, 0.0, 0.0), voxels=vox, palette=pal)


def item_lantern() -> VoxelItem:
    pal = VoxelPalette(
        ramps=[
            ramp_from_color((68, 72, 86, 255), name="iron"),
            ramp_from_color((255, 214, 96, 255), name="glow", emissive=True),
        ]
    )
    vox: dict[Coord3, int] = {}
    _merge(
        vox,
        vox_ellipsoid(0.5, 0.0, -0.5, 1.2, 1.2, 0.6, _c(0)),
        vox_ellipsoid(0.5, 0.0, -2.0, 1.3, 1.3, 1.4, _c(1, 3)),
        vox_ellipsoid(0.5, 0.0, -3.5, 1.3, 1.3, 0.6, _c(0)),
    )
    return VoxelItem(name="lantern", socket="hand_l", grip=(0.0, 0.0, 0.0), voxels=vox, palette=pal)


ITEM_PRESETS = {
    "sword": item_sword,
    "axe": item_axe,
    "staff": item_staff,
    "shield": item_shield,
    "pickaxe": item_pickaxe,
    "lantern": item_lantern,
}


# ---------------------------------------------------------------------------
# Reusable Keyframe Animation Clips (Compatible with ANY Humanoid Skeleton)
# ---------------------------------------------------------------------------

def clip_idle() -> VoxelAnimationClip:
    return VoxelAnimationClip(
        name="idle",
        frame_count=6,
        fps=6,
        loop=True,
        keyframes=[
            SkeletonKeyframe(
                frame=0,
                bones={
                    "root": BonePose(tz=0.0),
                    "torso": BonePose(ry=0.0),
                    "arm_l": BonePose(ry=4.0),
                    "arm_r": BonePose(ry=-4.0),
                },
            ),
            SkeletonKeyframe(
                frame=3,
                bones={
                    "root": BonePose(tz=0.6),
                    "torso": BonePose(ry=3.0),
                    "head": BonePose(ry=-3.0),
                    "arm_l": BonePose(ry=-5.0, rx=-5.0),
                    "arm_r": BonePose(ry=5.0, rx=5.0),
                },
            ),
        ],
    )


def clip_walk() -> VoxelAnimationClip:
    return VoxelAnimationClip(
        name="walk",
        frame_count=8,
        fps=10,
        loop=True,
        keyframes=[
            SkeletonKeyframe(
                frame=0,
                bones={
                    "root": BonePose(tz=0.0),
                    "torso": BonePose(rz=6.0, ry=4.0),
                    "thigh_l": BonePose(ry=-28.0),
                    "shin_l": BonePose(ry=14.0),
                    "thigh_r": BonePose(ry=26.0),
                    "shin_r": BonePose(ry=8.0),
                    "arm_l": BonePose(ry=24.0),
                    "forearm_l": BonePose(ry=-14.0),
                    "arm_r": BonePose(ry=-24.0),
                    "forearm_r": BonePose(ry=-18.0),
                },
            ),
            SkeletonKeyframe(
                frame=2,
                bones={
                    "root": BonePose(tz=1.0),
                    "torso": BonePose(rz=0.0, ry=2.0),
                    "thigh_l": BonePose(ry=0.0),
                    "shin_l": BonePose(ry=0.0),
                    "thigh_r": BonePose(ry=0.0),
                    "shin_r": BonePose(ry=18.0),
                    "arm_l": BonePose(ry=0.0),
                    "arm_r": BonePose(ry=0.0),
                },
            ),
            SkeletonKeyframe(
                frame=4,
                bones={
                    "root": BonePose(tz=0.0),
                    "torso": BonePose(rz=-6.0, ry=4.0),
                    "thigh_l": BonePose(ry=26.0),
                    "shin_l": BonePose(ry=8.0),
                    "thigh_r": BonePose(ry=-28.0),
                    "shin_r": BonePose(ry=14.0),
                    "arm_l": BonePose(ry=-24.0),
                    "forearm_l": BonePose(ry=-18.0),
                    "arm_r": BonePose(ry=24.0),
                    "forearm_r": BonePose(ry=-14.0),
                },
            ),
            SkeletonKeyframe(
                frame=6,
                bones={
                    "root": BonePose(tz=1.0),
                    "torso": BonePose(rz=0.0, ry=2.0),
                    "thigh_l": BonePose(ry=0.0),
                    "shin_l": BonePose(ry=18.0),
                    "thigh_r": BonePose(ry=0.0),
                    "shin_r": BonePose(ry=0.0),
                    "arm_l": BonePose(ry=0.0),
                    "arm_r": BonePose(ry=0.0),
                },
            ),
        ],
    )


def clip_run() -> VoxelAnimationClip:
    return VoxelAnimationClip(
        name="run",
        frame_count=8,
        fps=12,
        loop=True,
        keyframes=[
            SkeletonKeyframe(
                frame=0,
                bones={
                    "root": BonePose(tz=0.2),
                    "torso": BonePose(ry=14.0, rz=10.0),
                    "head": BonePose(ry=-10.0),
                    "thigh_l": BonePose(ry=-44.0),
                    "shin_l": BonePose(ry=28.0),
                    "thigh_r": BonePose(ry=38.0),
                    "shin_r": BonePose(ry=32.0),
                    "arm_l": BonePose(ry=40.0),
                    "forearm_l": BonePose(ry=-45.0),
                    "arm_r": BonePose(ry=-42.0),
                    "forearm_r": BonePose(ry=-45.0),
                },
            ),
            SkeletonKeyframe(
                frame=2,
                bones={
                    "root": BonePose(tz=2.0),
                    "torso": BonePose(ry=12.0, rz=0.0),
                    "head": BonePose(ry=-8.0),
                    "thigh_l": BonePose(ry=-6.0),
                    "shin_l": BonePose(ry=10.0),
                    "thigh_r": BonePose(ry=8.0),
                    "shin_r": BonePose(ry=42.0),
                    "arm_l": BonePose(ry=0.0),
                    "forearm_l": BonePose(ry=-35.0),
                    "arm_r": BonePose(ry=0.0),
                    "forearm_r": BonePose(ry=-35.0),
                },
            ),
            SkeletonKeyframe(
                frame=4,
                bones={
                    "root": BonePose(tz=0.2),
                    "torso": BonePose(ry=14.0, rz=-10.0),
                    "head": BonePose(ry=-10.0),
                    "thigh_l": BonePose(ry=38.0),
                    "shin_l": BonePose(ry=32.0),
                    "thigh_r": BonePose(ry=-44.0),
                    "shin_r": BonePose(ry=28.0),
                    "arm_l": BonePose(ry=-42.0),
                    "forearm_l": BonePose(ry=-45.0),
                    "arm_r": BonePose(ry=40.0),
                    "forearm_r": BonePose(ry=-45.0),
                },
            ),
            SkeletonKeyframe(
                frame=6,
                bones={
                    "root": BonePose(tz=2.0),
                    "torso": BonePose(ry=12.0, rz=0.0),
                    "head": BonePose(ry=-8.0),
                    "thigh_l": BonePose(ry=8.0),
                    "shin_l": BonePose(ry=42.0),
                    "thigh_r": BonePose(ry=-6.0),
                    "shin_r": BonePose(ry=10.0),
                    "arm_l": BonePose(ry=0.0),
                    "forearm_l": BonePose(ry=-35.0),
                    "arm_r": BonePose(ry=0.0),
                    "forearm_r": BonePose(ry=-35.0),
                },
            ),
        ],
    )


def clip_attack_slash() -> VoxelAnimationClip:
    return VoxelAnimationClip(
        name="attack_slash",
        frame_count=8,
        fps=12,
        loop=True,
        keyframes=[
            SkeletonKeyframe(
                frame=0,
                bones={
                    "torso": BonePose(rz=0.0),
                    "arm_r": BonePose(ry=-15.0),
                    "forearm_r": BonePose(ry=-20.0),
                },
            ),
            SkeletonKeyframe(
                frame=2,
                bones={
                    "root": BonePose(tz=-0.5),
                    "torso": BonePose(rz=-24.0, ry=-8.0),
                    "arm_r": BonePose(ry=-125.0, rx=15.0),
                    "forearm_r": BonePose(ry=-25.0),
                    "arm_l": BonePose(ry=20.0),
                },
            ),
            SkeletonKeyframe(
                frame=4,
                bones={
                    "root": BonePose(tx=1.2, tz=-0.4),
                    "torso": BonePose(rz=28.0, ry=14.0),
                    "arm_r": BonePose(ry=38.0, rx=-15.0),
                    "forearm_r": BonePose(ry=-10.0),
                    "arm_l": BonePose(ry=-28.0),
                },
            ),
            SkeletonKeyframe(
                frame=6,
                bones={
                    "root": BonePose(tx=0.5, tz=0.0),
                    "torso": BonePose(rz=12.0, ry=6.0),
                    "arm_r": BonePose(ry=10.0),
                    "forearm_r": BonePose(ry=-15.0),
                },
            ),
        ],
    )


def clip_jump() -> VoxelAnimationClip:
    return VoxelAnimationClip(
        name="jump",
        frame_count=8,
        fps=10,
        loop=True,
        keyframes=[
            SkeletonKeyframe(
                frame=0,
                bones={
                    "root": BonePose(tz=-1.2),
                    "torso": BonePose(ry=14.0),
                    "thigh_l": BonePose(ry=-26.0),
                    "shin_l": BonePose(ry=34.0),
                    "thigh_r": BonePose(ry=-26.0),
                    "shin_r": BonePose(ry=34.0),
                    "arm_l": BonePose(ry=32.0),
                    "arm_r": BonePose(ry=32.0),
                },
            ),
            SkeletonKeyframe(
                frame=3,
                bones={
                    "root": BonePose(tz=4.5),
                    "torso": BonePose(ry=-6.0),
                    "thigh_l": BonePose(ry=-18.0),
                    "shin_l": BonePose(ry=24.0),
                    "thigh_r": BonePose(ry=10.0),
                    "shin_r": BonePose(ry=14.0),
                    "arm_l": BonePose(ry=-110.0, rx=-20.0),
                    "arm_r": BonePose(ry=-110.0, rx=20.0),
                },
            ),
            SkeletonKeyframe(
                frame=6,
                bones={
                    "root": BonePose(tz=-0.8),
                    "torso": BonePose(ry=10.0),
                    "thigh_l": BonePose(ry=-16.0),
                    "shin_l": BonePose(ry=22.0),
                    "thigh_r": BonePose(ry=-16.0),
                    "shin_r": BonePose(ry=22.0),
                    "arm_l": BonePose(ry=15.0),
                    "arm_r": BonePose(ry=15.0),
                },
            ),
        ],
    )


def clip_wave() -> VoxelAnimationClip:
    return VoxelAnimationClip(
        name="wave",
        frame_count=8,
        fps=8,
        loop=True,
        keyframes=[
            SkeletonKeyframe(
                frame=0,
                bones={
                    "head": BonePose(rx=6.0),
                    "arm_r": BonePose(ry=-135.0, rx=18.0),
                    "forearm_r": BonePose(rx=20.0),
                },
            ),
            SkeletonKeyframe(
                frame=4,
                bones={
                    "head": BonePose(rx=-6.0),
                    "arm_r": BonePose(ry=-135.0, rx=18.0),
                    "forearm_r": BonePose(rx=-24.0),
                },
            ),
        ],
    )


ANIM_PRESETS = {
    "idle": clip_idle,
    "walk": clip_walk,
    "run": clip_run,
    "attack_slash": clip_attack_slash,
    "jump": clip_jump,
    "wave": clip_wave,
}
