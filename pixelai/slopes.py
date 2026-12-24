"""Planar two-bone contact targets for a 45 degree platform ramp."""

import math


def solve(upper, lower, forward, down):
    distance = math.hypot(forward, down)
    bend = (distance**2 - upper**2 - lower**2) / (2 * upper * lower)
    knee = -math.acos(max(-1, min(1, bend)))
    thigh = math.atan2(forward, down) - math.atan2(
        lower * math.sin(knee), upper + lower * math.cos(knee)
    )
    return math.degrees(thigh), math.degrees(knee)


def cycle(walk, joints, grade):
    result = {k: list(v) for k, v in walk.items()}
    result["torso"] = [a - grade * 10 for a in result["torso"]]
    result["head"] = [a + grade * 6 for a in result["head"]]
    for prefix, offset in (("left_", 0), ("right_", 4)):
        hip, knee, ankle = [joints[prefix + k][2] for k in ("thigh", "shin", "foot")]
        length = hip - ankle
        for i in range(8):
            phase = (i + offset) % 8
            forward = (
                length * [0.12, 0.04, -0.04, -0.12, -0.16, -0.07, 0.06, 0.16][phase]
            )
            lift = length * [0, 0, 0, 0, 0.03, 0.10, 0.11, 0.04][phase]
            down = length * 0.82 - forward * grade - lift
            a, b = solve(hip - knee, knee - ankle, forward, down)
            result[prefix + "thigh"][i] = min(90, a)
            result[prefix + "shin"][i] = max(-90, b)
            result[prefix + "foot"][i] = max(-90, min(90, grade * 39 - a - b))
    return result
