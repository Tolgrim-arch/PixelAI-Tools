"""How alike two icons look at a glance.

A player finds an item in a full inventory by its shape and its main colors, long
before reading any detail. So two sprites are compared as small blurred pictures
over the same ground: only what is left at that distance can tell them apart.
"""

from __future__ import annotations

from functools import lru_cache
import math

from pixelai.canvas import Canvas
from pixelai.color import RGBA
from pixelai.tone_ramp import to_oklch

CELLS = 8
SAME = 0.115  # at or under this, two items of one inventory get mixed up
_GROUND = (0.42, 0.0, 0.0)  # OKLab of a mid gray slot
_HUE = 1.6  # color says more than light about what an item is
_SEEN = 0.15  # difference from the ground from which a cell counts as occupied


@lru_cache(maxsize=4096)
def _spot(color: RGBA) -> tuple[float, float, float]:
    light, chroma, hue = to_oklch(color)
    return light, _HUE * chroma * math.cos(math.radians(hue)), _HUE * chroma * math.sin(math.radians(hue))


def glance(canvas: Canvas) -> tuple:
    """The sprite centered in its tile and reduced to a few cells, as the corner of the eye keeps it."""
    solid = [(k % canvas.width, k // canvas.width) for k, color in enumerate(canvas.pixels) if color[3] == 255]
    if not solid:
        return ()
    (left, right), (top, bottom) = ((min(axis), max(axis)) for axis in zip(*solid))
    side = max(canvas.width, canvas.height, CELLS)
    side += -side % CELLS
    step, dx, dy = side // CELLS, (left + right + 1 - side) // 2, (top + bottom + 1 - side) // 2
    filled = {(x - dx, y - dy): _spot(canvas.pixels[y * canvas.width + x]) for x, y in solid}
    cells = []
    for row in range(CELLS):
        for column in range(CELLS):
            seen = [filled.get((column * step + x, row * step + y), _GROUND) for x in range(step) for y in range(step)]
            cells.append(tuple(sum(axis) / len(seen) for axis in zip(*seen)))
    return tuple(cells)


def difference(one: tuple, other: tuple) -> float:
    """0 for the same picture. Only the cells that one of the two occupies count, or thin items would all look alike."""
    used = sum(max(min(1.0, math.dist(a, _GROUND) / _SEEN), min(1.0, math.dist(b, _GROUND) / _SEEN)) for a, b in zip(one, other))
    return sum(math.dist(a, b) for a, b in zip(one, other)) / used if used else 0.0


def confusable(sprites: list[tuple[str, Canvas]], limit: float = SAME) -> list[tuple[float, str, str]]:
    """Pairs that a player would mix up, closest first."""
    seen = [(label, look) for label, look in ((label, glance(canvas)) for label, canvas in sprites) if look]
    pairs = [(difference(look, other), label, name) for k, (label, look) in enumerate(seen) for name, other in seen[k + 1:]]
    return sorted(pair for pair in pairs if pair[0] <= limit)
