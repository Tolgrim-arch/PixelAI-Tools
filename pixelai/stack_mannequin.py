"""A light-skinned artist's mannequin built from tapered elliptical sections."""

from PIL import ImageColor
from pixelai.stack_core import VoxelVolume
from pixelai.stack_rig import RigPartSpec


def mannequin():
    parts, joints = [], {}
    ramp = [
        ImageColor.getcolor("#" + c, "RGBA")
        for c in ("995653", "bf7460", "dc9273", "efb18b", "ffd1a6", "ffe2bb")
    ]

    def limb(name, parent, x, z, pivot, sections, axis="pitch", depth=0):
        # Each section gives horizontal and front-to-back radii from bottom up.
        w = int(max(a for a, b in sections))
        d = int(max(b for a, b in sections))
        v = VoxelVolume(2 * w + 1, 2 * d + 1, len(sections))
        for k, (a, b) in enumerate(sections):
            for i in range(-w, w + 1):
                for j in range(-d, d + 1):
                    u, t = i / a, j / b
                    if u * u + t * t > 1:
                        continue
                    light = 2.85 - 1.85 * u + 0.35 * t
                    if (
                        k == len(sections) - 1
                        or (i / sections[k + 1][0]) ** 2 + (j / sections[k + 1][1]) ** 2
                        > 1
                    ):
                        light += 1.0
                    if k == 0:
                        light -= 1
                    if name == "neck" or (name == "head" and k < 2):
                        light -= 1
                    if name == "torso" and k >= 9 and abs(i) <= 2:
                        light -= 1
                    v.set(i + w, j + d, k, ramp[max(0, min(5, int(light)))])
        joints[name] = [x, 0, pivot]
        parts.append(
            RigPartSpec(
                name,
                v,
                parent,
                z,
                hinge_axis=axis,
                offset=(x, depth),
                min_deg=-90,
                max_deg=90,
            )
        )
        return v

    limb(
        "pelvis", None, 0, 23, 25, [(4, 3), (5, 3.5), (5, 4), (5, 4), (4.5, 3.5)], "yaw"
    )
    limb("breath", "pelvis", 0, 26, 26, [(4, 3)] * 4, "lift")
    limb("spine", "breath", 0, 28, 28, [(4, 3)] * 3, "yaw")
    limb(
        "torso",
        "spine",
        0,
        29,
        28,
        [
            (4, 3),
            (4.5, 3),
            (5, 3.4),
            (5, 3.6),
            (5.5, 4),
            (6, 4),
            (6, 4),
            (6, 3.6),
            (6, 3),
            (5, 2.6),
            (3, 2),
        ],
        "pitch",
    )
    limb("neck", "torso", 0, 38, 38, [(2, 2)] * 4, "yaw")
    head = limb(
        "head",
        "neck",
        0,
        41,
        41,
        [
            (2, 3),
            (3, 3.6),
            (3.5, 4),
            (4, 4),
            (4, 4.4),
            (4, 4.4),
            (4, 4),
            (3.5, 3.6),
            (2.5, 2.5),
        ],
    )
    head.set(4, 8, 3, ramp[5])
    head.set(4, 8, 2, ramp[1])
    for side, sign in (("left", 1), ("right", -1)):
        arm, fore, thigh, shin, foot = [
            side + "_" + n for n in ("arm", "forearm", "thigh", "shin", "foot")
        ]
        limb(
            arm,
            "torso",
            sign * 7,
            28,
            36,
            [(1.6, 1.6)] * 2 + [(2, 2)] * 4 + [(2.3, 2.5)] * 4 + [(1.5, 1.6)],
        )
        limb(
            fore,
            arm,
            sign * 7,
            18,
            28,
            [
                (1, 1),
                (1.5, 2),
                (1.5, 2),
                (1.1, 1.2),
                (1.2, 1.3),
                (1.4, 1.6),
                (1.6, 1.8),
                (2, 2),
                (2, 2),
                (1.7, 1.8),
                (1.5, 1.5),
            ],
        )
        limb(
            thigh,
            "pelvis",
            sign * 3,
            12,
            25,
            [(2, 2)] * 3 + [(2.4, 2.6)] * 3 + [(2.7, 3)] * 4 + [(3, 3.4)] * 4,
        )
        limb(
            shin,
            thigh,
            sign * 3,
            2,
            13.5,
            [(1.5, 1.5)] * 3 + [(1.8, 1.9)] * 2 + [(2, 2.3)] * 4 + [(1.9, 2)] * 3,
        )
        limb(foot, shin, sign * 3, 0, 2, [(2, 4), (2, 4), (1.6, 2.5)], depth=1.5)

    return parts, movement(joints)


def movement(joints):
    """Shared articulated cycles for mannequins with matching joint names."""
    idle = {
        "spine": [-2, -2, -1, 0, 2, 2, 1, 0],
        "breath": [0, 0.25, 1, 1.35, 1.2, 0.6, 0.15, 0],
        "torso": [-4, -3, 0, 2, 1, -1, -3, -4],
        "neck": [-5, -5, -3, 2, 7, 8, 3, -3],
        "head": [-3, -4, -3, 0, 2, 1, -1, -2],
    }
    walk = {
        "spine": [9, 6, 0, -6, -9, -6, 0, 6],
        "breath": [-0.6, -1.2, -0.4, 0] * 2,
        "torso": [-5, -8, -6, -4] * 2,
        "neck": [-6, -4, 0, 4, 6, 4, 0, -4],
        "head": [4, 5, 7, 6] * 2,
    }
    for side, sign in (("left", 1), ("right", -1)):
        arm, fore, thigh, shin, foot = [
            side + "_" + n for n in ("arm", "forearm", "thigh", "shin", "foot")
        ]

        def phase(keys):
            return keys if sign == 1 else keys[4:] + keys[:4]

        idle[arm] = [v + sign * 2 for v in (-6, -6, -8, -10, -9, -7, -6, -5)]
        idle[fore] = [12, 12, 14, 17, 18, 16, 14, 13]
        idle[thigh] = phase([2, 2, 3, 5, 6, 6, 4, 3])
        idle[shin] = [-2 * v for v in idle[thigh]]
        idle[foot] = idle[thigh]
        walk[thigh] = phase([24, 13, 0, -12, -21, -10, 16, 31])
        walk[shin] = phase([-7, -12, -6, -5, -10, -40, -54, -32])
        walk[foot] = phase([-8, -1, 6, 17, 20, 15, 18, 10])
        walk[arm] = phase([-26, -18, -5, 11, 21, 14, -4, -19])
        walk[fore] = phase([9, 12, 18, 24, 30, 24, 16, 10])
    return dict(
        joints=joints,
        rounded_voxels=True,
        snap_pivots=["left_foot", "right_foot"],
        frame_size=[52, 72],
        ground_margin=30,
        clips=dict(idle=idle, walk=walk),
        timing=dict(idle=dict(frames=32, fps=10), walk=dict(frames=12, fps=16)),
    )
