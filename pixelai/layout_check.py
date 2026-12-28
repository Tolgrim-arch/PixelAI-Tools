"""Faults of a map that its spec already shows: what stands in the water, who is painted over whom, what melts into what.

Each issue names the ops by their index, so it can be fixed without guessing. The rules are those of docs/terrain.md.
"""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations
import math
from typing import Any, Iterator, NamedTuple

from pixelai.canvas import Canvas
from pixelai.scenery import KINDS, prop_pixels
from pixelai.tone_ramp import to_oklab
from pixelai.walls import RAISED
from pixelai.world_ops import read_map

LIQUID = {"water", "sea", "swamp", "lava"}
AFLOAT = {"bridge", "boat", "lily", "reeds", "rock"}  # these may stand in a liquid
WAYS = {"dirt", "cobble", "pebbles", "slabs", "brick", "planks", "water", "lava"}  # paths and rivers
LOW = {"flowers", "lily", "reeds", "fern", "mushrooms", "bones", "rubble", "candles"}  # nothing disappears behind them, and nobody walks around them
DECKS = {"bridge", "rug"}  # people walk on them
LINED = {"tree", "pine", "palm", "willow", "bare", "bush", "rock"}
COVERED = 6  # pixels that one prop hides of another before the order matters
MELTS = 0.08  # mean OKLab step along a shared border under which two things look like one
SINKS = 0.12  # the same between a thing and the ground
SHORE = 10  # pixels of shared border that the eye needs to notice it
ROOM = 0.30  # share of the map where somebody can walk


class Stand(NamedTuple):
    """A prop on the map."""

    index: int
    kind: str
    op: dict[str, Any]
    spots: frozenset[tuple[int, int]]
    middle: float
    foot: int
    box: tuple[int, int, int, int]

    @property
    def place(self) -> str:
        return KINDS[self.kind].place

    def __str__(self) -> str:
        return f"ops[{self.index}] ({self.kind})"


Issue = dict[str, Any]


def _issue(measure: str, stands, problem: str, fix: str) -> Issue:
    return {"measure": measure, "ops": [one.index for one in stands], "problem": problem, "fix": fix}


def stands_in(spec: dict[str, Any]) -> list[Stand]:
    found = []
    for index, op in enumerate(spec.get("ops", [])):
        if isinstance(op, dict) and op.get("op") == "scenery":
            paint, _, (w, h) = prop_pixels(op, None)
            x, y = int(op.get("x", 0)), int(op.get("y", 0))
            found.append(Stand(index, op.get("kind", "tree"), op, frozenset((x + px, y + py) for px, py in paint), x + w / 2, y + h, (x, y, w, h)))
    return found


def _wrong_order(stands: list[Stand]) -> Iterator[Issue]:
    for first, later in combinations(stands, 2):
        behind = later.place == "lies" or later.foot < first.foot - 1
        if first.place == "lies" or not behind or len(first.spots & later.spots) < COVERED:
            continue
        yield _issue("paint_order", (later, first), f"{later} {'lies under' if later.place == 'lies' else 'stands behind'} {first} but is painted over it.",
                     "Sort the scenery ops by the y of their feet (y plus height), from back to front, with bridges, rugs and stairs first.")


def _in_the_water(stands: list[Stand], cells: list[list[str]], n: int) -> Iterator[Issue]:
    decks = set().union(*(one.spots for one in stands if one.kind == "bridge"))
    wet = [one for one in stands if one.kind not in AFLOAT and (round(one.middle), one.foot - 2) not in decks
           and _cell(cells, n, one.middle, one.foot - 2) in LIQUID]
    if wet:
        yield _issue("wet_feet", wet, f"{', '.join(map(str, wet))} stand{'s' if len(wet) == 1 else ''} in a liquid.",
                     "Move the feet to dry ground or put a bridge under them. Only boats, lilies, reeds, rocks and bridges belong in the water.")


def _in_the_wall(stands: list[Stand], cells: list[list[str]], n: int) -> Iterator[Issue]:
    """Feet inside a wall, and things of a wall that hang from nothing."""
    def raised(one, y):
        return _cell(cells, n, one.middle, y) in RAISED
    buried = [one for one in stands if one.place != "hangs" and raised(one, one.foot - 2)]
    if buried:
        yield _issue("in_the_wall", buried, f"{', '.join(map(str, buried))} stand{'s' if len(buried) == 1 else ''} inside a wall.",
                     "Move the feet (y plus height) down to a cell of floor. Only torches, doors, banners and webs belong on a wall.")
    loose = [one for one in stands if one.place == "hangs" and not (raised(one, one.foot - 2) and any(
        _cell(cells, n, one.middle, one.foot + step) not in RAISED for step in range(2, 2 * n, n)))]
    if loose:
        yield _issue("hangs_from_nothing", loose, f"{', '.join(map(str, loose))} hang{'s' if len(loose) == 1 else ''} away from the front of a wall.",
                     "A wall shows its front in its own last rows, over a cell of floor. Make y plus height the first row of that floor.")


def _cell(cells, n, x, y) -> str | None:
    column, row = math.floor(x / n), math.floor(y / n)
    return cells[row][column] if 0 <= row < len(cells) and 0 <= column < len(cells[0]) else None


def _in_a_row(stands: list[Stand]) -> Iterator[Issue]:
    """Four or more of one kind on one line, at even steps."""
    for kind in LINED:
        line = sorted((one for one in stands if one.kind == kind), key=lambda one: one.middle)
        for start in range(len(line) - 3):
            run = line[start:start + 4]
            steps = [b.middle - a.middle for a, b in zip(run, run[1:])]
            if max(one.foot for one in run) - min(one.foot for one in run) <= 2 and max(steps) - min(steps) <= 3 and min(steps) > 8:
                yield _issue("in_a_row", run, f"Four of kind {kind} stand on one line at even steps, like a fence.",
                             "Set them in groups of two to four that overlap, at different heights, with gaps of different width.")
                break


def _twins(stands: list[Stand]) -> Iterator[Issue]:
    same = defaultdict(list)
    for one in stands:
        if KINDS[one.kind].size == (32, 32) and one.place == "stands":
            same[one.kind, one.op.get("seed", 0), one.op.get("build"), one.op.get("color")].append(one)
    copies = [group for group in same.values() if len(group) > 1]
    if copies:
        group = max(copies, key=len)
        yield _issue("same_drawing", group, f"{len(group)} props of kind {group[0].kind} are the same drawing.", "Give each one its own seed.")


def _mixed_shadows(stands: list[Stand]) -> Iterator[Issue]:
    solid = [one for one in stands if KINDS[one.kind].cast != "none" and one.kind != "fence"]
    loose = [one for one in solid if one.op.get("shadow", True) != "cast"]
    if loose and len(loose) < len(solid):
        yield _issue("mixed_shadows", loose, "Some props cast their shadow on the ground and others do not, so the light has no direction.",
                     'Set "shadow": "cast" on every prop of a map.')


def _is_thread(cells: list[list[str]], r: int, c: int) -> bool:
    """Whether the ground of a cell goes on along one axis only. The sides of the map say nothing: the path may be wider outside.

    A wall has straight borders, so a corridor of one cell keeps its width.
    """
    if not (0 < r < len(cells) - 1 and 0 < c < len(cells[0]) - 1):
        return False
    along, across = ([cells[r + dy][c + dx] in (cells[r][c], "wall") for dx, dy in axis] for axis in (((-1, 0), (1, 0)), ((0, -1), (0, 1))))
    return all(along) and not any(across) or all(across) and not any(along)


def _threads(cells: list[list[str]], n: int) -> Iterator[Issue]:
    """Paths and rivers one cell wide, which uneven borders shrink to a thread."""
    thin = defaultdict(list)
    for r, row in enumerate(cells):
        for c, name in enumerate(row):
            if name in WAYS and _is_thread(cells, r, c):
                thin[name].append((c, r))
    for name, spots in thin.items():
        if len(spots) >= 3:
            (left, top), (right, bottom) = (tuple(pick(spot[axis] for spot in spots) for axis in (0, 1)) for pick in (min, max))
            yield {"measure": "thin_path", "area": [left * n, top * n, (right - left + 1) * n, (bottom - top + 1) * n],
                   "problem": f"The {name} is one cell wide for {len(spots)} cells and will look like a thread.", "fix": "Give paths and rivers two cells of width."}


def _no_room(stands: list[Stand], cells: list[list[str]], n: int) -> Iterator[Issue]:
    solid = set().union(*(one.spots for one in stands if one.kind not in LOW | DECKS and one.place != "hangs"))
    decks = set().union(*(one.spots for one in stands if one.kind == "bridge"))
    free = total = 0
    for r, row in enumerate(cells):
        for c, name in enumerate(row):
            if name in RAISED:
                continue
            spots = [(c * n + x, r * n + y) for y in range(1, n, 4) for x in range(1, n, 4)]
            total += 1
            free += (name not in LIQUID or any(spot in decks for spot in spots)) and not any(spot in solid for spot in spots)
    if free < ROOM * total:
        yield {"measure": "no_room", "value": round(free / total, 2), "limit": ROOM, "problem": "There is hardly any free ground: nobody can walk here and nothing stands out.",
               "fix": "Clear the middle. Move props to the sides in overlapping groups, and let some of them leave the picture."}


def borders(stands: list[Stand], canvas: Canvas) -> dict[tuple[int, int | None], tuple[int, float]]:
    """Length and mean contrast of the visible border between each prop and what is next to it: another prop, or the ground (None)."""
    owner = {}
    for one in stands:
        owner.update(dict.fromkeys(one.spots, one.index))
    spot, far, steps = {}, {}, defaultdict(list)
    for (x, y), name in owner.items():
        if not canvas.in_bounds(x, y):
            continue
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            other = owner.get((x + dx, y + dy))
            if other == name or not canvas.in_bounds(x + dx, y + dy) or other is not None and other > name:
                continue
            pair = canvas.get_pixel(x, y), canvas.get_pixel(x + dx, y + dy)
            if pair not in far:
                one, two = (spot.setdefault(color, to_oklab(color)) for color in pair)
                far[pair] = math.dist(one, two)
            steps[name, other].append(far[pair])
    return {pair: (len(found), sum(found) / len(found)) for pair, found in steps.items()}


def _melting(stands: list[Stand], canvas: Canvas) -> Iterator[Issue]:
    named = {one.index: one for one in stands}
    for (name, other), (length, step) in borders(stands, canvas).items():
        one, two = named[name], named.get(other)
        if length < SHORE or one.kind == "fence" and two and two.kind == "fence":
            continue
        if two and step < MELTS:
            yield _issue("melted_props", (one, two), f"{one} and {two} have the same tones where they meet, so they look like one thing.",
                         "Move them apart, overlap them clearly, or change the kind, build or color of one.") | {"value": round(step, 3), "limit": MELTS}
        elif not two and step < SINKS:
            yield _issue("sunken_prop", (one,), f"{one} has the tones of the ground around it and cannot be seen.",
                         "Change its color, or stand it on a lighter or darker ground.") | {"value": round(step, 3), "limit": SINKS}


def still_canvas(spec: dict[str, Any], *more: dict[str, Any], **changes: Any) -> Canvas:
    """The first moment of a picture, with other ops on top or other settings."""
    from pixelai.runner import run_frames

    ops = [{**op, "animate": False} if op.get("animate") else op for op in spec["ops"]]
    return run_frames({**spec, "ops": [*ops, *more], "color_limit": None, "repaint": None, **changes})[0][0]


def layout_issues(spec: dict[str, Any]) -> list[Issue]:
    """Every fault found in a spec with a map and props, the ones that spoil the picture first. Other specs have none."""
    stands = stands_in(spec)
    if len(stands) < 2:
        return []
    found = [*_wrong_order(stands), *_in_a_row(stands), *_twins(stands), *_mixed_shadows(stands)]
    ground = next((op for op in spec["ops"] if isinstance(op, dict) and op.get("op") == "terrain" and op.get("kind") == "map"), None)
    if ground and not ground.get("x") and not ground.get("y"):
        cells, n = read_map(ground), int(ground.get("tile_size", 16))
        found = [*_in_the_water(stands, cells, n), *_in_the_wall(stands, cells, n), *found, *_threads(cells, n), *_no_room(stands, cells, n)]
        found += _melting(stands, still_canvas(spec, mood=None))  # by day, because at night all the tones are closer
    return found
