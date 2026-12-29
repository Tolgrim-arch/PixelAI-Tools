"""The walls, floors, canals and pits of a dungeon as loose tiles, and the table that says which one goes in each cell.

A tile is the middle cell of a very small map, painted by the code that paints the maps, with stones that close on the sides of
the cell. So a level made of tiles looks like a finished map, and the table has an answer for every plan that somebody can draw.

Three layers lie one over the other: ``ground`` has floors, walls and liquids, ``edges`` the kerbs around whatever is lower, and
``shade`` what a wall darkens on the cell below it and on the one to its right.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import random
from typing import Any, Iterable, NamedTuple

from pixelai.color import RGBA, parse_color
from pixelai.ground import GROUNDS, tones_of
from pixelai.ground_tiles import BLOCK, LEGEND, paint_block
from pixelai.kerbs import DOWN, FLOOR, SHADOW, bank
from pixelai.terrain import AROUND
from pixelai.walls import MARKS, RAISED, SHADE, look, wall_tones
from pixelai.wear_art import FLOOR_MARKS, MOSS, PUDDLE

Pixels = tuple[RGBA, ...]
Tones = dict[str, dict[str, RGBA]]
COLUMNS = 16  # of the sheet
FIELD = 8  # tiles on each side of the floor before it repeats: a room is seldom wider
LAYERS = ("ground", "edges", "shade")
CLEAR: RGBA = (0, 0, 0, 0)
SHORE: RGBA = (255, 255, 255, 96)  # the line of light where a liquid touches a kerb
FAMILIES = {"lava": "lava", "pit": "pit"}  # whose edges are their own; the other liquids share those of water
WALL_NEAR = tuple((i, j) for j in (-1, 0, 1, 2) for i in (-1, 0, 1) if (i, j) != (0, 0))  # a front is taller than a cell, so a wall looks two rows down
SHADE_NEAR = ((0, -1), (-1, 0))
PLAIN = {"low": ("###", "###", "...", "..."), "high": ("###", "###", "###", "...")}  # the two cells of a front that goes on at both sides
VERSIONS = {"low": (5, 5, 1, 1, 1), "high": (6, 6, 1, 1)}  # how often each version comes: two plain ones, moss, a crack, a stone that fell out
APART = 7  # cells between two equal marks
WORN = (6, 1)  # the clean floor, and the one with marks

# Two drawings of a place that hold every usual joint, so whoever looks for a tile finds it where it would be in a level.
ROOMS = ("################",
         "################",
         "###....#####..##",
         "###....#####..##",
         "#........##....#",
         "#..##....##....#",
         "#..##..........#",
         "#......##......#",
         "#####..##..##..#",
         "#####......##..#",
         "##.....##......#",
         "################")
POOLS = ("................",
         ".ooooo.o.ooo.oo.",
         ".oo.oo.o.o.o.oo.",
         ".ooooo.o.ooo....",
         ".oo.oo.o...o.oo.",
         ".......o.oooooo.",
         ".ooooooo.o...o..",
         "................")


class Choice(NamedTuple):
    """The tiles that may fill a cell: versions that take turns by weight. Each one is a block ``wide`` tiles across that repeats."""

    versions: tuple[tuple[int, ...], ...]
    weights: tuple[int, ...] = (1,)
    wide: int = 1


class Rule(NamedTuple):
    """How a kind of cell finds its tile: bit ``i`` of the answer is on when the cell at ``near[i]`` is one of ``asks``."""

    near: tuple[tuple[int, int], ...]
    asks: tuple[str, ...]
    table: tuple[int, ...]  # for each answer, which choice; -1 leaves the cell empty
    choices: tuple[Choice, ...]


@dataclass
class Kit:
    """The sheet of a place and the rules that lay it. A tile is a number: its row times ``COLUMNS`` plus its column."""

    n: int
    tiles: dict[int, Pixels] = field(default_factory=dict)
    rules: dict[str, dict[str, Rule]] = field(default_factory=lambda: {layer: {} for layer in LAYERS})
    kinds: dict[int, str] = field(default_factory=dict)  # what each tile of the ground is
    moves: dict[int, tuple[int, ...]] = field(default_factory=dict)  # the frames of a tile of water, itself first
    known: dict[Pixels, int] = field(default_factory=dict)

    @property
    def rows(self) -> int:
        return max(self.tiles) // COLUMNS + 1

    @property
    def usable(self) -> list[int]:
        """Every tile but the later frames of one that moves."""
        later = {frame for frames in self.moves.values() for frame in frames[1:]}
        return [tile for tile in sorted(self.tiles) if tile not in later]

    def put(self, column: int, row: int, pixels: Pixels, kind: str = "") -> int:
        number = row * COLUMNS + column
        self.tiles[number] = pixels
        self.known.setdefault(pixels, number)
        if kind:
            self.kinds[number] = kind
        return number

    def add(self, pixels: Pixels, row: int, kind: str = "") -> int:
        """The number of a tile, in the first free place from ``row`` on if it is new."""
        if pixels in self.known:
            return self.known[pixels]
        number = next(k for k in range(row * COLUMNS, 10 ** 6) if k not in self.tiles)
        return self.put(number % COLUMNS, number // COLUMNS, pixels, kind)


# --- one tile ----------------------------------------------------------------------------------------------------------

def _answer(near: Iterable[tuple[int, int]], asked) -> int:
    return sum(1 << bit for bit, (i, j) in enumerate(near) if asked(i, j))


def wall_answer(plan: tuple[str, ...], a: int, b: int) -> int:
    """What a cell of wall sees around it. Outside of the plan the wall goes on."""
    return _answer(WALL_NEAR, lambda i, j: not (0 <= b + j < len(plan) and 0 <= a + i < len(plan[0])) or plan[b + j][a + i] == "#")


def _needed(answer: int) -> int:
    """The same answer without what cannot be seen: below the floor under a front, and beside a column that is floor already."""
    sees = {spot: bool(answer >> bit & 1) for bit, spot in enumerate(WALL_NEAR)}
    for i in (-1, 0, 1):
        for j in (0, 1, 2):
            if not sees.get((i, j), True):
                sees.update({(i, k): False for k in range(j, 3) if (i, k) in sees})
                break
        if not sees.get((i, 0), True):
            sees[i, -1] = False
    return _answer(WALL_NEAR, lambda i, j: sees[i, j])


def wall_tile(answer: int, n: int, tones: dict[str, RGBA], *, seed: int = 0, version: int = 0) -> Pixels:
    """The cell of a built wall that sees ``answer`` around it."""
    rows = [["wall"] * 3 for _ in range(4)]
    for bit, (i, j) in enumerate(WALL_NEAR):
        if not answer >> bit & 1:
            rows[1 + j][1 + i] = ""
    seen = look(tuple(map(tuple, rows)), n, 0)._replace(tile=True, variant=version)
    front, top = RAISED["wall"].front(seen, tones, seed), RAISED["wall"].top(seen, tones, seed)
    return tuple((front if seen.front[i] else top)(i) for y in range(n, 2 * n) for x in range(n, 2 * n) for i in [y * seen.w + x])


def edge_tile(name: str, answer: int, n: int, tones: Tones, *, seed: int = 0) -> Pixels:
    """The kerb and the side of the floor on a lower cell, clear where the liquid shows. Light runs along the shore, and lava gives its own."""
    floor = frozenset(spot for bit, spot in enumerate(AROUND) if answer >> bit & 1)
    drawn = {(u, v): color for u, v, color in bank(name, floor, n, tones[FLOOR], tones["wall"], wide=n, loop=n, seed=seed)}
    solid = {spot for spot, color in drawn.items() if color != SHADOW}
    for u, v in [(u, v) for v in range(n) for u in range(n) if (u, v) not in drawn] if name != "pit" else ():
        if any((u + i, v + j) in solid for i, j in AROUND) and (name == "lava" or (u + v) % n not in (3, 4, 11)):
            drawn[u, v] = tones["lava"]["lit"] if name == "lava" else SHORE
    return tuple(drawn.get((u, v), CLEAR) for v in range(n) for u in range(n))


def shade_tile(answer: int, n: int) -> Pixels:
    under, beside = SHADE
    return tuple(SHADOW if answer & 1 and v < under or answer & 2 and u < beside else CLEAR for v in range(n) for u in range(n))


def _moss(out: list[RGBA], side: int, spots: list[tuple[int, int]], joint: RGBA, tones: dict[str, RGBA], luck: random.Random) -> None:
    """Moss along the joints between the stones, around one of them."""
    joints = [(x, y) for x, y in spots if out[y * side + x] == joint]
    if not joints:
        return
    a, b = luck.choice(joints)
    near = [(x, y) for x, y in joints if abs(x - a) + abs(y - b) < 9]
    for x, y in near:
        out[y * side + x] = tones["n" if luck.random() < 0.35 else "m"]
    for x, y in near:
        for spot in ((x, y - 1), (x - 1, y)):
            if spot in spots and spot not in joints and luck.random() < 0.5:
                out[spot[1] * side + spot[0]] = tones["M" if luck.random() < 0.4 else "m"]


def _worn_floor(clean: list[RGBA], n: int, tones: dict[str, RGBA], seed: int) -> list[RGBA]:
    """The same stones with a mark inside of each tile, so a worn tile can take the place of a clean one."""
    colors = {"d": tones["dark"], "e": tones["deep"], "l": tones["lit"], "b": tones["warm"], **{key: parse_color(value) for key, value in {**MOSS, **PUDDLE}.items()}}
    luck, out, side = random.Random(f"worn:{seed}"), list(clean), FIELD * n
    bag: list[int] = []
    for k in range(FIELD * FIELD):
        left, top = k % FIELD * n, k // FIELD * n
        if k % 3 == k // FIELD % 3:
            _moss(out, side, [(left + u, top + v) for v in range(1, n - 1) for u in range(1, n - 1)], tones["dark"], colors, luck)
            continue
        bag = bag or luck.sample(range(len(FLOOR_MARKS)), len(FLOOR_MARKS))
        rows = FLOOR_MARKS[bag.pop()]
        if luck.random() < 0.5:
            rows = tuple(row[::-1] for row in rows)
        x, y = left + luck.randint(1, n - 1 - len(rows[0])), top + luck.randint(1, n - 1 - len(rows))
        for v, row in enumerate(rows):
            for u, mark in enumerate(row):
                if mark != ".":
                    out[(y + v) * side + x + u] = colors[mark]
    return out


# --- the whole kit -----------------------------------------------------------------------------------------------------

def _put_block(kit: Kit, column: int, row: int, wide: int, block: list[RGBA], kind: str = "") -> tuple[int, ...]:
    """Cut a painted square of ``wide`` tiles and put it on the sheet as it is."""
    n, side = kit.n, wide * kit.n

    def tile(left, top):
        return tuple(block[(top + v) * side + left + u] for v in range(n) for u in range(n))
    return tuple(kit.put(column + a, row + b, tile(a * n, b * n), kind) for b in range(wide) for a in range(wide))


def _put_liquid(kit: Kit, column: int, row: int, frames: list[list[RGBA]], name: str) -> tuple[int, ...]:
    """A block of water and, after it, the same block at every moment of its loop, four in a row."""
    across = COLUMNS // BLOCK
    moments = [_put_block(kit, column + k % across * BLOCK, row + k // across * BLOCK, BLOCK, block, "" if k else name) for k, block in enumerate(frames)]
    if len(frames) > 1:
        kit.moves.update({tile: tuple(moment[k] for moment in moments) for k, tile in enumerate(moments[0])})
    return moments[0]


def _add_walls(kit: Kit, row: int, tones: Tones, seed: int) -> int:
    """Every look that a wall can have: first the drawing of two rooms, then the joints that they do not show."""
    plain = {name: wall_answer(plan, 1, 1) for name, plan in PLAIN.items()}
    painted: dict[int, Pixels] = {}

    def paint(answer, version=0):
        return wall_tile(answer, kit.n, tones["wall"], seed=seed, version=version)

    def tile_of(answer):
        answer = _needed(answer)
        if answer not in painted:
            painted[answer] = paint(answer)
        return painted[answer]

    versions = {name: [tile_of(answer), *(paint(answer, k) for k in range(1, len(VERSIONS[name])))] for name, answer in plain.items()}
    turns = {versions[name][0]: iter(versions[name][1:]) for name in PLAIN}
    for b, marks in enumerate(ROOMS):
        for a, mark in enumerate(marks):
            if mark == "#":
                tile = tile_of(wall_answer(ROOMS, a, b))
                if tile in kit.known:
                    tile = next(turns.get(tile, iter(())), tile)
                kit.put(a, row + b, tile, "wall")
    below = row + len(ROOMS)
    choices, places, table = [], {}, []
    for answer in range(1 << len(WALL_NEAR)):
        tile = tile_of(answer)
        if tile not in places:
            places[tile] = len(choices)
            name = next((name for name in PLAIN if versions[name][0] == tile), "")
            own = [kit.add(one, below, "wall") for one in versions[name]] if name else [kit.add(tile, below, "wall")]
            choices.append(Choice(tuple((number,) for number in own), VERSIONS[name] if name else (1,)))
        table.append(places[tile])
    kit.rules["ground"]["wall"] = Rule(WALL_NEAR, ("wall",), tuple(table), tuple(choices))
    return kit.rows


def _add_edges(kit: Kit, row: int, family: str, kinds: list[str], tones: Tones, seed: int) -> int:
    """Kerbs: first the drawing of some pools, then the joints that it does not show."""
    def tile_of(answer):
        return edge_tile(family, answer, kit.n, tones, seed=seed)

    for b, marks in enumerate(POOLS):
        for a, mark in enumerate(marks):
            if mark == "o":
                kit.put(a, row + b, tile_of(_answer(AROUND, lambda i, j: POOLS[b + j][a + i] == ".")))
    choices, table = [], [-1]
    for answer in range(1, 1 << len(AROUND)):
        number = kit.add(tile_of(answer), row + len(POOLS))
        if Choice(((number,),)) not in choices:
            choices.append(Choice(((number,),)))
        table.append(choices.index(Choice(((number,),))))
    for kind in kinds:
        kit.rules["edges"][kind] = Rule(AROUND, ("floor",), tuple(table), tuple(choices))
    return kit.rows


def build_kit(n: int = 16, *, floor: str = FLOOR, liquids: Iterable[str] = ("water", "lava"), pit: bool = True, seed: int = 0, frames: int = 1,
              tones: Tones | None = None) -> Kit:
    """Paint the sheet of a dungeon and write its rules. ``tones`` replaces the colors of a material."""
    lower = [*liquids, *(["pit"] if pit else [])]
    colors = {name: (tones or {}).get(name) or (wall_tones(name) if name in RAISED else tones_of(name)) for name in {"wall", FLOOR, floor, *lower}}
    kit, ground = Kit(n), {}
    clean = paint_block(floor, n, FIELD, seed=seed, tones=colors)
    blocks = [clean] + ([_worn_floor(clean, n, colors[FLOOR], seed)] if floor == FLOOR else [])
    ground["floor"] = Choice(tuple(_put_block(kit, k * FIELD, 0, FIELD, block, "floor") for k, block in enumerate(blocks)), WORN[:len(blocks)], FIELD)
    shades = tuple(Choice(((kit.put(k, FIELD, shade_tile(k + 1, n)),),)) for k in range(3))
    row = _add_walls(kit, FIELD + 1, colors, seed)
    for family in dict.fromkeys(FAMILIES.get(name, "water") for name in lower):
        row = _add_edges(kit, row, family, [name for name in lower if FAMILIES.get(name, "water") == family], colors, seed)
    if pit:
        ground["pit"] = Choice(((kit.put(4, FIELD, (colors["pit"]["base"],) * (n * n), "pit"),),))
    for k, name in enumerate(name for name in lower if name != "pit"):
        steps = frames if GROUNDS[name].animated else 1
        moments = [paint_block(name, n, seed=seed, phase=frame / steps, tones=colors) for frame in range(steps)]
        spot = (0, kit.rows if k else row) if frames > 1 else (k * BLOCK, row)
        ground[name] = Choice((_put_liquid(kit, *spot, moments, name),), (1,), BLOCK)
    for name, choice in ground.items():
        kit.rules["ground"][name] = Rule((), (), (0,), (choice,))
        kit.rules["shade"][name] = Rule(SHADE_NEAR, ("wall",), (-1, 0, 1, 2), shades)
    return kit


# --- laying a plan -----------------------------------------------------------------------------------------------------

def kinds_of(rows: list[str], legend: dict[str, str] | None = None) -> list[list[str]]:
    """What each letter of a plan is. Every ground that is no liquid counts as floor."""
    names = {**LEGEND, **MARKS, ".": "floor", " ": "wall", **(legend or {})}
    unknown = sorted({mark for row in rows for mark in row} - set(names))
    if unknown:
        raise ValueError(f"The plan uses {unknown[0]!r}. Its letters are: " + ", ".join(f"{mark} {name}" for mark, name in names.items() if mark != " "))
    return [[name if (name := names[mark]) in DOWN or name in RAISED else "floor" for mark in row] for row in rows]


def choice_at(rule: Rule, plan: list[list[str]], a: int, b: int) -> int:
    """Which choice of its rule a cell takes, or -1. Outside of the plan everything is wall."""
    def asked(i, j):
        inside = 0 <= b + j < len(plan) and 0 <= a + i < len(plan[0])
        return (plan[b + j][a + i] if inside else "wall") in rule.asks
    return rule.table[_answer(rule.near, asked)]


def _version(choice: Choice, a: int, b: int, used: dict[int, list[tuple[int, int]]], luck: random.Random) -> int:
    """A version by luck. One that is rare does not come again nearby: two equal cracks side by side look like a stamp."""
    number = luck.choices(range(len(choice.versions)), choice.weights)[0]
    if choice.weights[number] == max(choice.weights) or choice.wide > 1:
        return number
    places = used.setdefault(choice.versions[number][0], [])
    if any(math.dist((a, b), place) < APART for place in places):
        return choice.weights.index(max(choice.weights))
    places.append((a, b))
    return number


def lay(kit: Kit, plan: list[list[str]], seed: int = 1) -> dict[str, list[list[int | None]]]:
    """The tile of every cell in each layer, as a game would choose them."""
    luck, used = random.Random(seed), {}

    def tile(rule, a, b):
        which = choice_at(rule, plan, a, b)
        if which < 0:
            return None
        choice = rule.choices[which]
        return choice.versions[_version(choice, a, b, used, luck)][(b * choice.wide + a % choice.wide) % len(choice.versions[0])]

    return {layer: [[tile(rules[kind], a, b) if kind in rules else None for a, kind in enumerate(row)] for b, row in enumerate(plan)]
            for layer, rules in kit.rules.items()}


def table_of(kit: Kit, letters: dict[str, str]) -> dict[str, Any]:
    """The rules as plain data, for any engine."""
    return {"letters": letters, "layers": [{"name": layer, "rules": {kind: {
        "near": [list(spot) for spot in rule.near], "asks": list(rule.asks), "table": list(rule.table),
        "choices": [{"versions": [list(version) for version in choice.versions], "weights": list(choice.weights), "wide": choice.wide} for choice in rule.choices],
    } for kind, rule in rules.items()}} for layer, rules in kit.rules.items()]}
