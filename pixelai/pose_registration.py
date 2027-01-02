"""Capture native sockets from the painted pose, before padding or display scaling."""

from __future__ import annotations

from collections import defaultdict
import math

from pixelai.figure_views import TURNED


def attach_pose(canvas, owners, places, pose, origin, sole, mirror_sum, bones):
    """Keep hand identity through turns. A planted foot needs a visible sole."""
    x0, y0 = origin
    visible = defaultdict(list)
    for (x, y), part in owners.items():
        if canvas.in_bounds(x0 + x, y0 + y):
            visible[part].append((x, y))
    if not visible:
        return

    def position(x, y):
        return [x0 + x, y0 + y]

    def closest(points, target):
        x, y = target
        return min(points, key=lambda p: ((p[0]-x)**2 + (p[1]-y)**2, p[1], p[0]))

    def placed(key):
        x, y = map(math.floor, places[key])
        return (mirror_sum-x if pose.get("view") in TURNED else x, y)

    sockets, contacts = {}, []
    body = visible.get("T") or visible.get("H") or list(owners)
    middle = tuple(sum(p[c] for p in body) / len(body) for c in (0, 1))
    sockets["center"] = position(*closest(body, middle))
    for key, arm, held in (("hand", "R", "W"), ("offhand", "L", "S")):
        if arm not in bones and held not in bones:
            continue
        # Occluded joints keep the solved point. A visible hand is snapped to its painted pixels.
        target = placed(key)
        paint = visible[arm] + visible[held]
        point = closest(paint, target) if paint else target
        if canvas.in_bounds(*position(*point)):
            sockets[key] = position(*point)
    for key in ("tip", "light"):
        if "W" in bones:
            target = placed(key)
            point = closest(visible["W"], target) if visible["W"] else target
            if canvas.in_bounds(*position(*point)):
                sockets[key] = position(*point)
    for part, name in (("r", "foot_r"), ("l", "foot_l")):
        if not visible[part]:
            continue
        bottom = max(y for _, y in visible[part])
        xs = sorted(x for x, y in visible[part] if y == bottom)
        sockets[name] = position(xs[len(xs)//2], bottom)
        if bottom == sole and not pose.get("lie") and not pose.get("air"):
            contacts.append(name)
    canvas.attachments.append({"type": "pose", "sockets": sockets, "contacts": contacts,
                               "events": ["hit"] if pose.get("hit") else [],
                               **({"view": pose["view"]} if pose.get("view") else {})})
