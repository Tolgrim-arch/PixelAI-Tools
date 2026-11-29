"""Visible-area equalization and per-part mask utilities for repeating organic parts.

When repeating parts (leaflets, petals, limbs, feathers) overlap or rotate at
different angles, equal geometric parameters produce unequal visible pixel areas.
``part_areas`` measures the actual unoccluded pixel count of each layer when
composited back-to-front, and ``balance_parts`` iteratively adjusts per-part
scale factors until visible areas match the desired proportions.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Sequence

from .pixelate import smooth_mask

Mask2D = list[list[int]]


def part_areas(masks: Sequence[Mask2D]) -> list[int]:
    """Return the visible (unoccluded) pixel count for each ordered 2D mask.

    Masks are composited in order: later masks occlude earlier ones.
    All masks must share the same dimensions ``(h, w)``.
    """
    n = len(masks)
    if n == 0:
        return []
    h = len(masks[0])
    w = len(masks[0][0]) if h > 0 else 0
    areas = [0] * n
    for y in range(h):
        for x in range(w):
            owner = -1
            for i in range(n - 1, -1, -1):
                if masks[i][y][x]:
                    owner = i
                    break
            if owner >= 0:
                areas[owner] += 1
    return areas


def clean_part_masks(masks: Sequence[Mask2D], fill: bool = True) -> list[Mask2D]:
    """Smooth each binary part mask independently before compositing."""
    cleaned: list[Mask2D] = []
    for m in masks:
        h = len(m)
        w = len(m[0]) if h > 0 else 0
        if w == 0 or h == 0:
            cleaned.append([list(row) for row in m])
        else:
            cleaned.append(smooth_mask(m, w, h, fill=fill))
    return cleaned


def balance_parts(
    make_fn: Callable[[list[float]], list[Mask2D]],
    count: int,
    want: Sequence[float] | None = None,
    iters: int = 12,
    min_scale: float = 0.35,
    max_scale: float = 2.5,
) -> dict[str, Any]:
    """Iteratively adjust per-part scales so visible areas match ``want``.

    Args:
        make_fn: Callable taking a list of ``count`` scale floats and returning
            a list of ``count`` 2D binary masks (drawn back-to-front).
        count: Number of parts.
        want: Desired relative area weights (defaults to equal weights).
        iters: Number of refinement iterations (default: 12).
        min_scale: Lower clamp for each scale factor.
        max_scale: Upper clamp for each scale factor.

    Returns:
        Dict with ``scales``, ``masks``, and ``areas``.
    """
    if count <= 0:
        return {"scales": [], "masks": [], "areas": []}

    weights = [float(v) for v in want] if want is not None else [1.0] * count
    if len(weights) != count:
        raise ValueError(f"want length ({len(weights)}) must match count ({count})")
    total_w = sum(max(0.0, v) for v in weights)
    if total_w <= 0.0:
        weights = [1.0] * count
        total_w = float(count)
    norm_want = [max(0.0, v) / total_w for v in weights]

    scales = [1.0] * count
    masks = make_fn(list(scales))
    areas = part_areas(masks)

    for _ in range(max(0, int(iters))):
        total_area = sum(areas)
        if total_area <= 0:
            break
        changed = False
        for i in range(count):
            target = norm_want[i] * total_area
            if target <= 0.0:
                continue
            cur = max(1.0, float(areas[i]))
            ratio = math.sqrt(target / cur)
            # Damped update for stability when parts overlap
            step = 1.0 + (ratio - 1.0) * 0.65
            new_s = max(min_scale, min(max_scale, scales[i] * step))
            if abs(new_s - scales[i]) > 1e-4:
                changed = True
            scales[i] = new_s
        masks = make_fn(list(scales))
        areas = part_areas(masks)
        if not changed:
            break

    return {"scales": scales, "masks": masks, "areas": areas}
