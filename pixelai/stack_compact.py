"""Three-head-tall porcelain mannequin with a gently tapered oval head."""

from PIL import ImageColor
from pixelai.stack_core import VoxelVolume
from pixelai.stack_mannequin import movement
from pixelai.stack_rig import RigPartSpec

PORCELAIN = [
    ImageColor.getcolor("#" + v, "RGBA")
    for v in ("797789", "a39faf", "c5bfca", "e1dbdc", "f5f0ed", "fffdfa")
]


def compact():
    parts, joints = [], {}
    palette = PORCELAIN

    def add(name, parent, x, z, pivot, radii, axis="pitch", depth=0, lean=0, ratio=1):
        v = VoxelVolume(19, 17, len(radii))
        joints[name] = [x, 0, pivot]
        for k, r in enumerate(radii):
            for i in range(-9, 10):
                for j in range(-8, 9):
                    u = (i - lean * (len(radii) - 1 - k)) / r
                    t = j / (r * ratio)
                    if u * u + t * t > 1:
                        continue
                    value = 3.95 - 1.55 * u + 0.3 * t
                    if name == "head":
                        value += 2.6 * (k / len(radii) - 0.55)
                    elif name == "neck":
                        value -= 2
                    elif name == "torso":
                        value -= max(0, k - 6) * 0.5
                    elif name.endswith(("foot", "forearm")) and k == 0:
                        value -= 1
                    v.set(i + 9, j + 8, k, palette[max(0, min(5, int(value)))])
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

    add("pelvis", None, 0, 15, 16, [4, 4.7, 5, 5, 5], "yaw", ratio=0.8)
    add("breath", "pelvis", 0, 18, 18, [5, 5, 4.9, 4.8], "lift", ratio=0.8)
    add("spine", "breath", 0, 20, 20, [4.8] * 3, "yaw", ratio=0.8)
    add("torso", "spine", 0, 21, 21, [4.8] * 6 + [5, 4.6, 3.6, 2.5], ratio=0.8)
    add("neck", "torso", 0, 29, 29, [2] * 4, "yaw")
    add(
        "head",
        "neck",
        0,
        31,
        31,
        [
            2.8,
            4.5,
            5.6,
            6.3,
            6.8,
            7.1,
            7.4,
            7.6,
            7.7,
            7.7,
            7.6,
            7.4,
            7,
            6.4,
            5.5,
            4.4,
            2.6,
        ],
    )
    for side, sign in (("left_", 1), ("right_", -1)):
        add(
            side + "arm",
            "torso",
            sign * 5,
            21,
            28,
            [1.8] * 7 + [1.6, 1],
            lean=0.33 * sign,
        )
        add(
            side + "forearm",
            side + "arm",
            sign * 7,
            14,
            21,
            [1.3, 1.9, 1.9, 1.5, 1.6, 1.7, 1.7, 1.8],
            lean=0.32 * sign,
        )
        add(side + "thigh", "pelvis", sign * 3.5, 8, 16, [2.05] * 6 + [2.6] * 4)
        add(side + "shin", side + "thigh", sign * 3.5, 2, 9, [2.05] * 8)
        add(
            side + "foot",
            side + "shin",
            sign * 3.5,
            0,
            2,
            [2.4, 2.5, 2.3, 1.9],
            depth=1,
            ratio=1.5,
        )
    motion = movement(joints)
    motion.update(
        frame_size=[48, 64],
        outline="neutral",
        ground_margin=20,
        face_mark=dict(
            part="head", center=[0, 0, 39], radius=7, color=[67, 62, 72, 255]
        ),
    )
    return parts, motion
