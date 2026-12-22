"""Armored courier, facing +Y. Coordinates are in rest-pose voxel units."""

from PIL import ImageColor
from pixelai.stack_core import VoxelVolume


def courier():
    from pixelai.stack_rig import RigPartSpec

    parts = []
    joints = {}
    walk = {}
    ink = "232139"
    steel = "455073"
    teal = "208d96"
    mint = "61dbbf"
    gold = "ffac46"
    red = "dc4437"
    ivory = "ffedbd"

    def part(name, parent, x, z, pivot, size, axis="pitch"):
        v = VoxelVolume(*size)
        joints[name] = [x, 0, pivot]
        parts.append(
            RigPartSpec(
                name,
                v,
                parent,
                z,
                hinge_axis=axis,
                offset=(x, 0),
                min_deg=-90,
                max_deg=90,
            )
        )

        def paint(color, *bounds, r=0):
            v.rrect_prism(
                *bounds,
                r,
                ImageColor.getcolor("#" + color, "RGBA"),
                emissive=color in ("57ffef", ivory),
            )

        return paint

    b = part("torso", None, 0, 15, 16, (13, 11, 14), "yaw")
    b(ink, 1, 2, 0, 12, 10, 11, r=2)
    b(teal, 0, 1, 5, 13, 11, 12, r=3)
    b(mint, 1, 2, 10, 12, 11, 12, r=2)
    b(steel, 2, 0, 3, 11, 3, 11, r=1)
    b("824335", 1, 1, 2, 12, 11, 4, r=2)
    b(gold, 5, 10, 2, 8, 11, 4)
    b(red, 0, 0, 11, 13, 11, 14, r=2)
    b(gold, 1, 2, 13, 12, 11, 14, r=2)
    b(red, 1, 9, 7, 4, 11, 12)
    b = part("head", "torso", 0, 29, 29, (17, 15, 13), "yaw")
    b(steel, 1, 1, 0, 16, 14, 11, r=4)
    b(teal, 0, 0, 2, 17, 15, 11, r=4)
    b(mint, 1, 1, 10, 16, 14, 12, r=4)
    b(teal, 3, 3, 12, 14, 12, 13, r=3)
    b(gold, 7, 1, 9, 10, 15, 13)
    b(ink, 1, 9, 2, 16, 15, 9, r=2)
    b("344267", 3, 14, 7, 14, 15, 8)
    for x in (5, 10):
        b("57ffef", x, 14, 4, x + 2, 15, 7)
        b(ivory, x, 14, 6, x + 2, 15, 7)
    for x in (0, 15):
        b(gold, x, 5, 3, x + 2, 10, 8, r=1)
    for side, sign in (("left", 1), ("right", -1)):
        arm = side + "_arm"
        wrist = side + "_forearm"
        thigh = side + "_thigh"
        shin = side + "_shin"
        b = part(arm, "torso", sign * 9, 19, 25, (5, 7, 8))
        b(steel, 0, 1, 0, 5, 6, 7, r=1)
        b(teal, 0, 0, 3, 5, 7, 8, r=1)
        b(mint, 0, 0, 7, 5, 7, 8, r=1)
        b = part(wrist, arm, sign * 9, 12, 19, (5, 7, 8))
        b(ink, 0, 1, 0, 5, 7, 8, r=1)
        b(gold, 0, 0, 4, 5, 7, 6, r=1)
        b(red, 0, 0, 2, 5, 7, 4, r=1)
        b = part(thigh, "torso", sign * 3, 8, 16, (5, 7, 9))
        b(steel, 0, 0, 0, 5, 7, 9, r=1)
        b = part(shin, thigh, sign * 3, 0, 8, (5, 11, 10))
        b(ink, 0, 2, 3, 5, 9, 10, r=1)
        b(teal, 0, 2, 5, 5, 9, 9, r=1)
        b(gold, 1, 8, 7, 4, 9, 8)
        boot = side + "_boot"
        b = part(boot, shin, sign * 3, 0, 3, (5, 11, 5))
        b(steel, 0, 2, 0, 5, 11, 4, r=1)
        b(ink, 0, 2, 0, 5, 11, 1, r=1)

        def phase(keys):
            return keys if sign == 1 else keys[4:] + keys[:4]

        walk[thigh] = phase([24, 13, 0, -12, -21, -10, 16, 31])
        walk[shin] = phase([-7, -12, -6, -5, -10, -40, -54, -32])
        walk[boot] = phase([-8, -1, 6, 17, 20, 15, 18, 10])
        walk[arm] = phase([-26, -18, -5, 11, 21, 14, -4, -19])
        walk[wrist] = phase([9, 12, 18, 24, 30, 24, 16, 10])
    for p in parts:
        p.volume.shade_surface(cool_shadow=0.89)
    return parts, dict(
        joints=joints,
        frame_size=[48, 60],
        ground_margin=24,
        clips={
            "walk": walk,
            "idle": {
                "head": [0, 12, 0, -12],
                "left_forearm": [12, 18],
                "right_forearm": [12, 18],
            },
        },
    )
