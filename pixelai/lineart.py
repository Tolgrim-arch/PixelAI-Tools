"""Ordered native-pixel raster paths and one-pixel corner thinning."""

from collections import Counter
from itertools import groupby, pairwise
import math

_MAX_TRACE = 131_072


def line_points(x0, y0, x1, y1):
    """Yield the original ordered Bresenham raster, including both endpoints."""
    dx, dy = abs(x1-x0), -abs(y1-y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    while True:
        yield x0, y0
        if (x0, y0) == (x1, y1):
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def whole_points(raw, *, minimum=1):
    if not isinstance(raw, (list, tuple)) or len(raw) < minimum:
        raise ValueError(f"Expected at least {minimum} point(s)")
    if any(not isinstance(p, (list, tuple)) or len(p) != 2 or any(type(v) is not int for v in p)
           for p in raw):
        raise ValueError("Points must be integer [x, y] pairs")
    return [tuple(p) for p in raw]


def bezier_samples(points, *, bounded=False):
    """Sample a Bézier curve on the native grid; legacy raster spacing is unchanged."""
    if bounded and len(points) > 16:
        raise ValueError("A pixel-perfect Bezier accepts at most 16 control points")
    try:
        distance = sum(math.hypot(b[0]-a[0], b[1]-a[1]) for a, b in pairwise(points))
        steps = max(8, int(distance * 2))
    except (OverflowError, ValueError) as exc:
        raise ValueError("Bezier coordinates are too large") from exc
    if bounded and steps > 8192:
        raise ValueError("Pixel-perfect Bezier exceeds the sampling limit; split the curve")
    for step in range(steps + 1):
        t = step / steps
        work = [(float(p[0]), float(p[1])) for p in points]
        while len(work) > 1:
            work = [(a[0] * (1.0-t) + b[0] * t, a[1] * (1.0-t) + b[1] * t)
                    for a, b in pairwise(work)]
        yield round(work[0][0]), round(work[0][1])


def _least_rotation(path):
    """Return the lexicographically least cyclic start in linear time."""
    n = len(path)
    doubled = path + path
    a, b, same = 0, 1, 0
    while a < n and b < n and same < n:
        first, second = doubled[a+same], doubled[b+same]
        if first == second:
            same += 1
            continue
        if first > second:
            a += same + 1
            if a <= b:
                a = b + 1
        else:
            b += same + 1
            if b <= a:
                b = a + 1
        same = 0
    start = min(a, b)
    return doubled[start:start+n]


def stable_path(points, *, closed=False):
    """Choose a common traversal before rasterization and L-turn resolution."""
    if not closed:
        forward = list(points)
        return min(forward, forward[::-1])
    path = [point for point, _ in groupby(points)]
    if len(path) > 1 and path[0] == path[-1]:
        path.pop()
    return min(_least_rotation(path), _least_rotation(path[::-1]))


def stroke_points(vertices, *, closed=False):
    """Connect waypoints with no duplicate adjoining segment endpoints."""
    if not vertices:
        return []
    if len(vertices) > _MAX_TRACE:
        raise ValueError("Stroke has too many waypoints; split the path")
    if closed and len(set(vertices)) < 3:
        raise ValueError("A closed stroke needs at least three distinct waypoints")
    stops = [*vertices, vertices[0]] if closed else vertices
    budget = 1 + sum(max(abs(a[0]-b[0]), abs(a[1]-b[1])) for a, b in pairwise(stops))
    if budget > _MAX_TRACE:
        raise ValueError("Stroke exceeds the native pixel limit; split the path")
    trace = [vertices[0]]
    for a, b in pairwise(stops):
        segment = line_points(*a, *b)
        next(segment)
        trace.extend(segment)
    if closed:
        trace.pop()  # Opening pixel appears once; adjacency wraps during thinning.
    return trace


def thin_corners(trace, *, closed=False, keep=(), drawable=None):
    """Omit redundant orthogonal turns without erasing pixels or disconnecting the path."""
    n = len(trace)
    if n < 3:
        return trace
    counts = Counter(trace)
    occupied = set(counts)
    protected = set(keep)
    prev, following = [(i-1) % n for i in range(n)], [(i+1) % n for i in range(n)]
    dropped = set()
    indices = range(n) if closed else range(1, n-1)
    for i in indices:
        if closed and n-len(dropped) <= 3:
            break
        b = trace[i]
        if b in protected or counts[b] > 1:
            continue
        ni, nj = prev[i], following[i]
        a, c = trace[ni], trace[nj]
        if abs(a[0]-c[0]) != 1 or abs(a[1]-c[1]) != 1:
            continue
        x, y = b
        orthogonal = {(x-1, y), (x+1, y), (x, y-1), (x, y+1)}
        # A local right-angle turn must have exactly its two path neighbors.
        # Check original occupancy so an earlier cut cannot unprotect a junction.
        if not {a, c} <= orthogonal or orthogonal & occupied != {a, c}:
            continue
        if drawable is not None and not (drawable(*a) and drawable(*c)):
            continue
        dropped.add(i)
        following[ni], prev[nj] = nj, ni
    return [p for i, p in enumerate(trace) if i not in dropped]
