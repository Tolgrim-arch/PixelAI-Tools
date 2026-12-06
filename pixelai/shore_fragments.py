"""Optional sparse shore texture on the inner side of Wang terrain transitions."""

from collections import deque
from dataclasses import dataclass
from random import Random

from pixelai.color import RGBA, darken, parse_color


@dataclass(frozen=True)
class ShoreFragments:
    color: RGBA
    shadow: RGBA
    reach: int
    density: int


def parse_fragments(value, palette):
    if not isinstance(value, dict) or "color" not in value:
        raise ValueError("autotile.shore_fragments requires an object with a color")
    unknown = value.keys() - {"color", "shadow", "reach", "density"}
    if unknown:
        raise ValueError(f"unknown autotile.shore_fragments field: {min(unknown)}")
    reach, density = value.get("reach", 5), value.get("density", 45)
    if type(reach) is not int or not 2 <= reach <= 8:
        raise ValueError("autotile.shore_fragments reach must be an integer from 2 to 8")
    if type(density) is not int or not 0 <= density <= 100:
        raise ValueError("autotile.shore_fragments density must be an integer from 0 to 100")
    color = parse_color(value["color"], palette)
    shadow = parse_color(value["shadow"], palette) if "shadow" in value else darken(color, 0.8)
    if color[3] != 255 or shadow[3] != 255:
        raise ValueError("autotile.shore_fragments colors must be opaque")
    return ShoreFragments(color, shadow, reach, density)


def _distances(mask, limit):
    size = len(mask)
    distances = [[-1] * size for _ in range(size)]
    queue = deque()
    for y, row in enumerate(mask):
        for x, inner in enumerate(row):
            if not inner:
                distances[y][x] = 0
                queue.append((x, y))
    while queue:
        x, y = queue.popleft()
        step = distances[y][x] + 1
        if step > limit:
            continue
        for px, py in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= px < size and 0 <= py < size and distances[py][px] < 0:
                distances[py][px] = step
                queue.append((px, py))
    return distances


def draw_fragments(canvas, tx, ty, mask, inner, style, seed):
    size = len(mask)
    if not style.density:
        return
    reach = style.reach
    distances = _distances(mask, reach)
    available = {
        (x, y) for y in range(2, size - 2) for x in range(2, size - 2)
        if 2 <= distances[y][x] <= reach and canvas.get_pixel(tx + x, ty + y) == inner
    }
    # Sorted input before shuffling keeps the result independent of set order.
    candidates = sorted(available, key=lambda p: (p[1], p[0]))
    rng = Random(seed)
    rng.shuffle(candidates)
    for x, y in candidates:
        if (x, y) not in available or rng.randrange(400 * (reach - 1)) >= style.density * (reach - distances[y][x] + 1):
            continue
        dx, dy = rng.choice(((1, 0), (-1, 0), (0, 1), (0, -1)))
        shape = [(x, y), (x + dx, y + dy)]
        if rng.randrange(3) == 0:
            shape.append((x + dx + dy, y + dy - dx))
        if not all(point in available for point in shape):
            continue
        shaded = max(shape, key=lambda point: (point[1], point[0]))
        for px, py in shape:
            canvas.set_pixel(tx + px, ty + py, style.shadow if (px, py) == shaded else style.color)
            # Keep a one-pixel gap between separate clusters.
            available.difference_update(((px, py), (px - 1, py), (px + 1, py), (px, py - 1), (px, py + 1)))
