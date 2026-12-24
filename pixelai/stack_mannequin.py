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
    from pixelai.slopes import cycle

    run = {k: list(v) for k, v in walk.items()}
    run["torso"] = [-14, -17, -15, -11] * 2
    run["head"] = [11, 12, 14, 13] * 2
    for side, s in (("left_", 0), ("right_", 4)):
        for joint, keys in {
            "arm": [-49, -38, -21, 12, 47, 38, 12, -28],
            "forearm": [24, 29, 38, 47, 47, 58, 47, 29],
            "thigh": [47, 27, 3, -19, -31, -14, 32, 52],
            "shin": [-16, -21, -13, -6, -14, -58, -81, -56],
            "foot": [-22, -4, 9, 18, 21, 25, 33, 13],
        }.items():
            run[side + joint] = keys[s:] + keys[:s]
    # Compression, release, rising stride, tuck, reach, impact and recovery.
    jump = {
        "torso": [-19, -10, -5, 0, 5, 2, -21, -10],
        "head": [14, 2, -3, 2, 5, 8, 16, 8],
        "breath": [-1, 0, 1, 1, 0, 0, -1, 0],
        "left_thigh": [38, 32, 62, 74, 58, 28, 43, 25],
        "left_shin": [-68, -29, -71, -90, -78, -27, -76, -37],
        "right_thigh": [30, -18, -24, 9, 22, -8, 28, 4],
        "right_shin": [-62, -14, -44, -80, -65, -17, -61, -21],
        "left_arm": [-36, -38, -54, -48, -30, -21, 17, 5],
        "right_arm": [-29, 49, 68, 55, 32, 23, 33, 16],
        "left_forearm": [12, 17, 24, 25, 18, 15, 25, 18],
        "right_forearm": [21, 31, 36, 21, 10, 19, 31, 13],
        "left_foot": [30, 0, -5, 4, 10, 2, 33, 10],
        "right_foot": [32, 15, 22, 21, 14, 12, 33, 17],
    }
    return dict(
        joints=joints,
        rounded_voxels=True,
        snap_pivots=["left_foot", "right_foot"],
        frame_size=[52, 72],
        ground_margin=30,
        clips=dict(
            idle=idle,
            walk=walk,
            jump=jump,
            run=run,
            ascent=cycle(run, joints, 1),
            descent=cycle(run, joints, -1),
        ),
        timing=dict(
            idle=dict(frames=32, fps=10),
            walk=dict(frames=12, fps=16),
            jump=dict(frames=8, fps=12),
            run=dict(frames=12, fps=20),
        ),
    )
