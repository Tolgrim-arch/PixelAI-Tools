"""Another palette for a finished drawing, with its volume and its edges.

Taking the nearest paint for each color flattens a drawing: three greens become one and the bands of a chest vanish.
A painter who copies a picture with other paints keeps its steps. What was lighter stays lighter, what stood apart stays
apart, and one material does not split into two hues. So every color weighs three things: how far its paint is from it,
how much the step to each neighbor changes, and each edge that would disappear.
"""

from __future__ import annotations

from collections import Counter
import math
from typing import Any, Iterable

from pixelai.color import RGBA
from pixelai.color_economy import share_colors, touching
from pixelai.mood import apply_mood, kept_colors, palette_at
from pixelai.tone_ramp import to_oklab

Lab = tuple[float, float, float]
Grid = tuple[list[RGBA], int]  # pixels and width

CHROMA, HUE = 1.2, 2.2  # weight beside lightness: a red that gets dull is still red, a red that turns brown is another thing
FOREIGN = 0.05  # most that a wrong hue can cost, so a palette without greens gives a tree its values and not its nearest hue
STEP_HUE = 3.1  # the same for the step between two neighbors, so the greens of a meadow stay in one family
LOST = 0.04  # price of an edge that disappears
SEEN = 0.12  # distance from which that price is paid whole
UPSIDE, UPSIDE_SEEN = 0.04, 0.08  # price of a light tone that ends darker than its shadow, and the step from which it is paid whole
CROWD = 96  # colors of the drawing that are searched one by one; more of them only repeat each other
TILTS = (1.0, 0.6, 1.6, 2.5)  # how much hue counts in each first guess; the search starts from all of them and keeps the best
ROUNDS = 12
EDGE = 0.08  # distance from which two neighbors make an edge that the eye follows
ERASED = 0.28  # share of those edges that may go; above it a tree melts into the grass and a mountain into the sky


def far(one: Lab, other: Lab) -> float:
    """How bad a paint is for a color, both in OKLab."""
    vivid, plain = math.hypot(one[1], one[2]), math.hypot(other[1], other[2])
    turn = max(0.0, 2 * (vivid * plain - one[1] * other[1] - one[2] * other[2]))
    return (one[0] - other[0]) ** 2 + (CHROMA * (vivid - plain)) ** 2 + min(FOREIGN, HUE ** 2 * turn)


def _step(meant: Lab, done: Lab) -> float:
    """How bad it is that the step between two neighbors changes: its size, its hue and, above all, which of them is the light one."""
    drift = [new - old for old, new in zip(meant, done)]
    price = drift[0] ** 2 + STEP_HUE ** 2 * (drift[1] ** 2 + drift[2] ** 2)
    return price + (UPSIDE * min(1.0, abs(meant[0]) / UPSIDE_SEEN) if meant[0] * done[0] < 0 else 0.0)


def _apart(one: Lab, other: Lab, hue: float) -> float:
    return math.hypot(one[0] - other[0], hue * (one[1] - other[1]), hue * (one[2] - other[2]))


def nearest_paint(color: RGBA, paints: list[RGBA]) -> RGBA:
    """The best paint for a color that nobody touches."""
    spot = to_oklab(color)
    return min(paints, key=lambda paint: far(spot, to_oklab(paint)))


def _fitted(spots: dict[RGBA, Lab], paints: list[Lab]) -> dict[RGBA, Lab]:
    """Squeeze the lightness of the drawing into what the palette can show. It is never stretched, so fog stays fog."""
    low, high = (pick(spot[0] for spot in spots.values()) for pick in (min, max))
    dark, light = max(low, min(paint[0] for paint in paints)), min(high, max(paint[0] for paint in paints))
    scale = max(0.0, light - dark) / max(1e-6, high - low)
    return {color: (dark + (spot[0] - low) * scale, *spot[1:]) for color, spot in spots.items()}


def _neighbors(grids: list[Grid], colors) -> dict[RGBA, list[tuple[RGBA, float]]]:
    """Who touches whom, as a share of the border of both, so a small detail counts as much as a wide field."""
    touch, border = touching(grids), Counter()
    for pair, length in touch.items():
        for color in pair:
            border[color] += length
    near: dict[RGBA, list[tuple[RGBA, float]]] = {color: [] for color in colors}
    for pair, length in touch.items():
        one, other = sorted(pair)
        share = length / math.sqrt(border[one] * border[other])
        near[one].append((other, share))
        near[other].append((one, share))
    return near


def _search(goal: dict[RGBA, Lab], seen: dict[RGBA, Lab], near, paints: list[Lab]) -> dict[RGBA, int]:
    """One paint for each color. Colors choose in turns, looking at what their neighbors have chosen, until nobody moves."""
    options = range(len(paints))
    alone = {color: [far(spot, paint) for paint in paints] for color, spot in goal.items()}

    def around(color: RGBA, k: int, now: dict[RGBA, int]) -> float:
        cost, paint, spot = 0.0, paints[k], goal[color]
        for other, share in near[color]:
            beside, meant = paints[now[other]], goal[other]
            cost += share * _step((spot[0] - meant[0], spot[1] - meant[1], spot[2] - meant[2]), (paint[0] - beside[0], paint[1] - beside[1], paint[2] - beside[2]))
            if now[other] == k:
                cost += share * LOST * min(1.0, _apart(seen[color], seen[other], HUE) / SEEN)
        return cost

    best: tuple[float, dict[RGBA, int]] | None = None
    for tilt in TILTS:
        now = {color: min(options, key=lambda k: _apart(spot, paints[k], HUE * tilt)) for color, spot in goal.items()}
        for _ in range(ROUNDS):
            moved = False
            for color in goal:
                pick = min(options, key=lambda k: alone[color][k] + around(color, k, now))
                moved, now[color] = moved or pick != now[color], pick
            if not moved:
                break
        cost = sum(alone[color][k] + around(color, k, now) / 2 for color, k in now.items())
        if best is None or cost < best[0]:
            best = cost, now
    return best[1]


def repaint_map(grids: list[Grid], palette: list[RGBA], hidden: Iterable[RGBA] = ()) -> dict[RGBA, RGBA]:
    """What each color of ``grids`` becomes. One map for all of them, so the frames of a loop or the parts of a set still match.

    ``hidden`` colors are not in the grids, such as what lies behind a hill: they take the nearest paint.
    """
    paints = list(dict.fromkeys((*color[:3], 255) for color in palette if color[3]))
    if len(paints) < 2:
        raise ValueError("A palette needs 2 colors or more to repaint a drawing")
    solid = {color for pixels, _ in grids for color in pixels if color[3] == 255}
    if not solid:
        return {}
    same = share_colors(grids, CROWD)
    joined = [([same.get(color, color) for color in pixels], width) for pixels, width in grids]
    counts = Counter(color for pixels, _ in joined for color in pixels if color[3] == 255)
    seen = {color: to_oklab(color) for color in sorted(counts, key=lambda one: (-counts[one], one))}
    spots = [to_oklab(paint) for paint in paints]
    chosen = _search(_fitted(seen, spots), seen, _neighbors(joined, seen), spots)
    done = {color: paints[chosen[same[color]]] for color in solid}
    clear = {color for pixels, _ in grids for color in pixels if 0 < color[3] < 255}
    for color in (clear | set(hidden)) - set(done):  # glass and glows keep how clear they are
        full = (*color[:3], 255)
        done[color] = (*(done.get(full) or nearest_paint(full, paints))[:3], color[3])
    return done


def erased_edges(grid: Grid, table: dict[RGBA, RGBA]) -> float:
    """Share of the visible edges of a drawing that its new palette cannot show."""
    edges = {pair: length for pair, length in touching([grid]).items() if math.dist(*map(to_oklab, pair)) >= EDGE}
    return sum(length for pair, length in edges.items() if len({table[color] for color in pair}) == 1) / max(1, sum(edges.values()))


def too_few_tones(grid: Grid, table: dict[RGBA, RGBA], name: str = "drawing") -> list[str]:
    """What to tell an agent when a palette is too short for a drawing."""
    gone = erased_edges(grid, table)
    if gone <= ERASED:
        return []
    return [f"The palette erases {gone:.0%} of the edges of this {name}, so shapes melt. Use one with more tones, or with a hue closer to the drawing."]


def repaint(frames: list[Any], palette: list[RGBA], keep: Iterable[tuple[int, int, int]] = ()) -> None:
    """Give another palette to every frame of a drawing, in place. The colors in ``keep`` stay as they are."""
    held = set(keep)
    done = {color: color if color[:3] in held else paint for color, paint in repaint_map([(frame.pixels, frame.width) for frame in frames], palette).items()}
    frames[0].warnings.extend(too_few_tones((frames[0].pixels, frames[0].width), done))
    for frame in frames:
        frame.pixels = [done.get(color, color) for color in frame.pixels]
        frame.attachments = [{**item, "colors": [done.get(tuple(color), color) for color in item["colors"]]} if item.get("type") == "glow" else item
                             for item in frame.attachments]


def recolor(frames: list[Any], palette: list[RGBA] | None = None, mood: Any = None, names: dict[str, RGBA] | None = None) -> None:
    """Another palette, then the hour. A palette is mixed by day: a night painted with its day colors loses houses and trees
    in the few dark ones, while the same drawing moved to the night keeps everything. A landscape comes with its own hour, so
    there the palette moves instead."""
    if palette:
        repaint(frames, palette if mood is not None else palette_at(palette, frames[0].hour), kept_colors(mood, names) if mood is not None else ())
    if mood is not None:
        apply_mood(frames, mood, names)
