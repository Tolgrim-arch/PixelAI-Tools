"""Loopable tire smoke from the two moving contact patches of a map actor."""

import math
import random

from pixelai.stack_coast import LANES, PITCH, position


def contact(x, y, heading, setback, offset):
    """Project the axle in the vehicle's local coordinate system."""
    a = math.radians(heading)
    c, s = math.cos(a), math.sin(a)
    return (x - setback * c + offset * s, y + PITCH * (setback * s + offset * c))


def puff(draw, x, y, radius, alpha):
    """Overlapping lobes with a cooler underside and sunlit crest."""
    r = max(1, round(radius))
    x, y = round(x), round(y)

    def blob(dx, dy, w, h, color):
        u, v = x + round(dx * r), y + round(dy * r)
        a, b = round(w * r), round(h * r)
        draw.ellipse((u - a, v - b, u + a, v + b), (*color, alpha))

    blob(0, 0.2, 1, 0.55, (126, 146, 169))
    blob(-0.45, -0.14, 0.65, 0.5, (191, 207, 216))
    blob(0.4, -0.12, 0.67, 0.55, (173, 192, 209))
    blob(-0.07, -0.55, 0.55, 0.5, (224, 230, 229))


def trail(draw, route, phase, duration, axle, *, foreground=False):
    """Replay a bounded history of distance-spaced emissions, including lap wrap."""
    if route == "stand":
        return
    half, radius = LANES[route]
    length = 4 * half + math.tau * radius
    count = round(length / 4)
    cursor = (phase % 1) * count
    setback, half_track = axle
    # Remain visible for up to 0.8 seconds, with a maximum trail of 86 px.
    life = min(0.8, 86 * duration / length)
    for n in range(
        math.floor(cursor - life * count / duration), math.floor(cursor) + 1
    ):
        age = (cursor - n) * duration / count
        if age >= life or (foreground and age > 0.145):
            continue
        t = age / life
        x, y, angle = position(route, (n % count) / count)
        a = math.radians(angle)
        c, s = math.cos(a), math.sin(a)
        bend = abs(s) ** 0.55
        for side in (-1, 1):
            rng = random.Random((n % count) * 2 + (side > 0))
            near = side * c > 0.22 or s > 0.68
            if foreground and not near:
                continue
            ox, oy = contact(x, y, angle, setback, side * half_track)
            # A little drag along the road, then outward diffusion and lift.
            back = age * rng.uniform(6, 19)
            spread = side * age * rng.uniform(3, 17)
            u = ox - back * c + spread * s
            v = oy + PITCH * (back * s + spread * c) - age * rng.uniform(7, 21)
            strength = rng.uniform(0.72, 1)
            if foreground:
                puff(
                    draw,
                    u - 2 * c,
                    v + s,
                    1.4 + age * 10,
                    round(175 * (1 - age / 0.145)),
                )
                continue
            if rng.random() < 0.67 + 0.33 * bend:
                size = (
                    (1.65 + math.sin(t * math.pi) * 3.7) * strength * (1 + 0.45 * bend)
                )
                opacity = round((155 + 62 * bend) * strength * (1 - t) ** 1.65)
                puff(draw, u, v, size, opacity)
            # Small stones bounce out past the smoke before settling.
            for _ in range(2):
                flight = rng.uniform(0.22, 0.61)
                if age >= flight:
                    continue
                q = age / flight
                across = side * rng.uniform(4, 21) * q
                drag = rng.uniform(3, 15) * q
                px = round(ox - drag * c + across * s)
                py = round(
                    oy
                    + PITCH * (drag * s + across * c)
                    - 4 * q * (1 - q) * rng.uniform(2, 10)
                )
                ink = rng.choice(((21, 25, 42), (255, 222, 149), (245, 249, 255)))
                if q < 0.55 and rng.random() < 0.38:
                    draw.point((px - round(c), py + round(s)), (*ink, 145))
                draw.point((px, py), (*ink, round(255 * (1 - q**3))))
