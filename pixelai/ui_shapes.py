"""Pixel masks, contour rings and surface directions shared by every interface part."""

from __future__ import annotations

import math

Mask = set[tuple[int, int]]

SHAPES = ("heart", "orb", "gem", "drop", "shield")
# Pixels removed from each row of a corner, from the edge inward.
_CORNERS = {0: (), 1: (1,), 2: (2, 1), 3: (3, 1, 1), 4: (4, 2, 1, 1), 5: (5, 3, 2, 1, 1)}


def rounded(w: int, h: int, corner: int = 2, x: int = 0, y: int = 0) -> Mask:
    """Rectangle whose corners step the same way at any size, so it can be sliced."""
    insets = _CORNERS[max(0, min(5, corner, min(w, h) // 2 - 1))]
    out = set()
    for row in range(h):
        edge = min(row, h - 1 - row)
        inset = insets[edge] if edge < len(insets) else 0
        out.update((x + col, y + row) for col in range(inset, w - inset))
    return out


def _disc(w: int, h: int) -> Mask:
    cx, cy = (w - 1) / 2, (h - 1) / 2
    return {(x, y) for y in range(h) for x in range(w)
            if ((x - cx) / (w / 2)) ** 2 + ((y - cy) / (h / 2)) ** 2 <= 1.0 - 0.12 / max(w, h)}


def _heart(w: int) -> Mask:
    """Two lobes over 45 degree sides. An odd width keeps a one-pixel notch and tip."""
    half = (w - 1) // 2
    notch = max(1, round(half * 0.3))
    side = notch + max(1, round(half * 0.32))
    out = set()
    for c in range(half + 1):
        off = abs(c - half / 2) / (half / 2 + 0.5)
        top = round((1 - math.sqrt(max(0.0, 1 - off * off))) * half * 0.5)
        if c < half / 2:
            top = min(notch, top)
        if c == 0:
            top = notch
        for y in range(top, side + half - c + 1):
            out.update({(half - c, y), (half + c, y)})
    return out


def _gem(w: int) -> Mask:
    half = (w - 1) / 2
    crown = max(1, round(w * 0.24))
    out = set()
    for y in range(crown + math.ceil(half) + 1):
        reach = half - (crown - y) if y < crown else half - (y - crown)
        out.update((x, y) for x in range(w) if abs(x - half) <= reach)
    return out


def _drop(w: int) -> Mask:
    out = {(x, y + round(w * 0.3)) for x, y in _disc(w, w)}
    half, top = (w - 1) / 2, round(w * 0.3)
    for y in range(top + round(w * 0.35)):
        reach = half * 0.86 * (y / (top + w * 0.35)) ** 0.85
        out.update((x, y) for x in range(w) if abs(x - half) <= max(0.5 if w % 2 == 0 else 0, reach))
    return out


def _shield(w: int) -> Mask:
    half, straight = (w - 1) / 2, round(w * 0.45)
    total = round(w * 1.1)
    out = set()
    for y in range(total):
        fall = max(0.0, (y - straight) / (total - straight))
        reach = half * (1 - fall ** 1.6)
        out.update((x, y) for x in range(w) if abs(x - half) <= max(0.5, reach))
    return out - {(0, 0), (w - 1, 0)}


def shape_mask(name: str, w: int) -> Mask:
    if name not in SHAPES:
        raise ValueError(f"Unknown shape {name!r}. Choose from {SHAPES}")
    if w < 7:
        raise ValueError(f"A {name} needs a width of at least 7 pixels, got {w}")
    if name == "orb":
        return _disc(w, w)
    return {"heart": _heart, "gem": _gem, "drop": _drop, "shield": _shield}[name](w)


def bounds(mask: Mask) -> tuple[int, int, int, int]:
    xs, ys = [p[0] for p in mask], [p[1] for p in mask]
    return min(xs), min(ys), max(xs), max(ys)


def peel(mask: Mask, count: int) -> tuple[list[Mask], Mask]:
    """Split a mask into ``count`` one-pixel rings from the outside in, and what is left."""
    rings, rest = [], set(mask)
    for _ in range(count):
        ring = {(x, y) for x, y in rest
                if not {(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)} <= rest}
        rings.append(ring)
        rest = rest - ring
    return rings, rest


_NEAR = [(dx, dy) for dx in range(-3, 4) for dy in range(-3, 4) if 0 < dx * dx + dy * dy <= 10]


def facing(mask: Mask, x: int, y: int) -> float:
    """How much the edge of ``mask`` near a pixel faces the upper left light: 1 lit, -1 in shade."""
    nx = ny = 0.0
    for dx, dy in _NEAR:
        if (x + dx, y + dy) not in mask:
            weight = 1 / (dx * dx + dy * dy)
            nx, ny = nx + dx * weight, ny + dy * weight
    size = math.hypot(nx, ny)
    return 0.0 if size < 1e-9 else (-0.45 * nx - 0.89 * ny) / size
