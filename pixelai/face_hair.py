"""Hair for the ``face`` op: every lock is one tapered curve with its own light side, shadow side and shine.

Coordinates live in the head frame: (0, 0) is the point between the eyes, y grows
downward, the crown is near (1, -22) and the chin near (0, 17).
"""

from __future__ import annotations

from dataclasses import dataclass
import math

CROWN = (1.0, -20.5)
FRINGES = ("sweep", "curtain", "blunt", "spiky", "side", "short", "none")
LENGTHS = ("short", "bob", "shoulder", "long", "twintails", "ponytail", "buns", "bald")


@dataclass(frozen=True)
class Lock:
    points: tuple          # path from root to tip
    width: float           # widest full width in pixels
    root: float = 0.75     # share of the width at the root
    peak: float = 0.45     # where along the path the lock is widest
    dark: int = 0          # tones to go down: shadow side, back hair
    tip: float = 0.0       # share of the width at the tip


def curve(points, steps=10):
    """Catmull-Rom curve through every point."""
    pts = [points[0], *points, points[-1]]
    out = []
    for a, b, c, d in zip(pts, pts[1:], pts[2:], pts[3:]):
        for i in range(steps):
            t = i / steps
            out.append(tuple(0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t
                                    + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
    return [*out, tuple(points[-1])]


def trace(lock, to_canvas):
    """Pixels of a lock on the canvas grid as {(x, y): (along 0-1, across -1..1)}."""
    path = [to_canvas(p) for p in curve(lock.points)]
    lengths = [0.0]
    for a, b in zip(path, path[1:]):
        lengths.append(lengths[-1] + math.dist(a, b))
    total = lengths[-1] or 1.0
    pixels = {}
    best = {}
    for i, (a, b) in enumerate(zip(path, path[1:])):
        dx, dy = b[0] - a[0], b[1] - a[1]
        size = dx * dx + dy * dy
        if not size:
            continue
        reach = lock.width / 2 + 1
        for y in range(math.floor(min(a[1], b[1]) - reach), math.ceil(max(a[1], b[1]) + reach) + 1):
            for x in range(math.floor(min(a[0], b[0]) - reach), math.ceil(max(a[0], b[0]) + reach) + 1):
                px, py = x + 0.5 - a[0], y + 0.5 - a[1]
                raw = (px * dx + py * dy) / size
                if (raw < 0 and i == 0) or (raw > 1 and i == len(path) - 2):
                    continue
                u = max(0.0, min(1.0, raw))
                off = math.hypot(px - u * dx, py - u * dy)
                t = (lengths[i] + u * (lengths[i + 1] - lengths[i])) / total
                if t < lock.peak:
                    share = lock.root + (1 - lock.root) * math.sin(t / lock.peak * math.pi / 2)
                else:
                    share = lock.tip + (1 - lock.tip) * math.cos((t - lock.peak) / (1 - lock.peak) * math.pi / 2) ** 0.9
                half = max(0.55, lock.width / 2 * share)
                if off <= half and off < best.get((x, y), 99):
                    best[x, y] = off
                    side = 1 if dx * py - dy * px < 0 else -1  # right of a lock that hangs down
                    pixels[x, y] = (t, side * off / half)
    return pixels


def _from_crown(x, y, width, *, bend=0.0, dark=0, spread=0.16, puff=1.0):
    """A front lock that leaves the crown, follows the dome and ends at (x, y)."""
    cx, cy = CROWN
    return Lock(((cx + x * spread, cy + abs(x) * 0.06), (cx + x * 0.72 * puff, -15.5 + abs(x) * 0.13),
                 (x * 1.06 * puff - bend, -7 + min(0, y) * 0.4), (x, y)), width, dark=dark)


def fringe(kind):
    """Locks over the forehead, painted from the sides toward the center."""
    c = _from_crown
    if kind == "none":  # slicked back: locks rise from the hairline and leave over the crown
        return [Lock(((x * 0.95, -10.5 - 2.5 * math.cos(x / 9)), (x * 1.08, -16), (x * 0.8 + 1, -21), (x * 0.5 + 2, -23)), 6.5, root=0.9, tip=0.5,
                     dark=int(x > 8)) for x in (-13, 13, -8.5, 8.5, -4, 4, 0)]
    if kind == "curtain":
        return [c(17, 5, 7, dark=1), c(-17, 5, 7), c(14, 1, 7, bend=-1, dark=1), c(-14, 1, 7, bend=1), c(10.5, -4, 7, bend=-1.5),
                c(-10, -4, 7, bend=1.5), c(6, -9, 6, bend=-2), c(-5, -9, 6, bend=2)]
    if kind == "blunt":
        return [c(17, 7, 7, dark=1), c(-17, 7, 7), *(Lock(((1 + x * .16, -20.5), (x * .72, -16), (x, -9), (x * 1.0, -3.5 + (i % 2) * .8)), 6.2, tip=0.62,
                                                          dark=int(x > 9)) for i, x in enumerate((13, -13, 9, -9, 5, -5, 0)))]
    if kind == "spiky":
        return [c(18, 0, 7.5, dark=1, puff=1.05), c(-18, 1, 7.5, puff=1.05), c(13.5, -3, 7, bend=2, dark=1), c(-13, -1, 7.5, bend=-2),
                c(9, -4, 6.5, bend=2), c(-7.5, -3, 7, bend=-2), c(4.5, -1, 6.5, bend=2), c(-1.5, 1.5, 6.5, bend=-1.5)]
    if kind == "side":  # one big sweep from a parting on the right
        return [c(17, 4, 7, dark=1), c(-17.5, 6, 7.5), c(14, -3, 7, bend=-2, dark=1), c(-14.5, 1, 7.5, bend=-1),
                *(Lock(((7, -20.5), (3 + x * .3, -17.5), (x * .9 + 1.5, -10.5), (x, y)), 7) for x, y in ((-11, -1), (-6.5, -2), (-1.5, -4), (4, -6)))]
    if kind == "short":
        return [c(15.5, -4, 6, dark=1), c(-15.5, -4, 6), *(Lock(((1 + x * .3, -21), (x * .85, -17), (x + 1, -12.5), (x - 1.5, -7 - abs(x) * .05)), 5.5,
                                                               dark=int(x > 8)) for x in (12, 8, -12, 4, -8, 0, -4))]
    if kind != "sweep":
        raise ValueError(f"Unknown fringe {kind!r}. Choose from {FRINGES}")
    return [c(18, 6, 7.5, dark=1), c(-18, 7, 7.5), c(14, 0, 7, bend=1.5, dark=1), c(-14, 0, 7.5, bend=-1), c(10, -3.5, 6.5, bend=2),
            c(-9.5, -2.5, 7, bend=-1.5), c(5, -3, 6.5, bend=2), c(-4.5, -3, 6, bend=-1), c(-0.5, 3, 7, bend=-1.5)]


def _pair(points, width, **options):
    """The same lock on both sides; the one on the right is in shade."""
    dark = options.pop("dark", 0)
    left = tuple((-x, y) for x, y in points)
    return [Lock(left, width, dark=dark, **options), Lock(tuple(points), width, dark=dark + 1, **options)]


def sides(length):
    """Locks that frame the face, painted over the cheeks."""
    if length in ("short", "buns", "bald"):
        return _pair(((14, -12), (16, -4), (15.5, 3), (13.5, 8)), 4.5) if length != "bald" else []
    if length == "bob":
        return [*_pair(((12, -15), (19, -6), (19.5, 6), (14, 16)), 8, dark=0), *_pair(((12, -13), (16, -3), (16, 7), (11, 14.5)), 5.5)]
    if length == "ponytail":
        return _pair(((13, -12), (16, -3), (15.5, 7), (13, 16)), 4.5)
    end = {"shoulder": 25, "long": 40, "twintails": 17}[length]
    return [*_pair(((12, -15), (19, -5), (18.5, end * .45), (16.5, end)), 8.5, peak=0.55),
            *_pair(((12, -13), (16, -3), (15.5, end * .4), (13.5, end * .82)), 5.5, peak=0.5)]


def back(length):
    """Hair behind the neck. It is already in the shadow of the head."""
    if length == "bald":
        return []
    puff = 1.0 if length in ("short", "ponytail", "buns") else 1.16
    dome = [Lock(((x * .5 + 1, -20), (x * .98, -13), (x * puff, -3), (x * .9, 8)), 8, dark=2, tip=.3) for x in (16, -16, 10, -10, 0)]
    if length == "short":
        return [*dome, *(Lock(((x * .9, 2), (x * .95, 9), (x * .9, 13.5)), 5.5, dark=2) for x in (12, -12, 7, -7))]
    if length == "bob":
        return [*dome, *(Lock(((x * .9, -4), (x * 1.1, 8), (x * .95, 19)), 8, dark=2) for x in (16, -16, 10, -10, 4, -4))]
    if length in ("ponytail", "buns"):
        tails = ([Lock(((10, -17), (21, -19), (25, -6), (21, 10), (25, 24)), 10, root=.4, dark=0),
                  Lock(((10, -16), (20, -14), (21, 0), (17.5, 14)), 7, root=.4, dark=1)] if length == "ponytail" else
                 _pair(((11, -17), (15, -23.5), (20, -22), (19.5, -16), (15, -15.5)), 8, root=.8, tip=.6))
        return [*tails, *dome]
    if length == "twintails":
        return [*_pair(((14, -14), (24, -17), (27, -3), (24, 14), (27, 32)), 10, root=.3), *_pair(((15, -13), (22, -10), (22.5, 6), (19, 24)), 6.5, root=.3), *dome]
    end = 26 if length == "shoulder" else 44
    return [*dome, *(Lock(((x * .8, -6), (x * 1.12, 8), (x * 1.05, end * .7), (x * 1.0 + (1.5 if i % 2 else -1.5), end)), 9, dark=2, peak=.6)
                     for i, x in enumerate((18, -18, 12, -12, 6, -6, 0)))]
