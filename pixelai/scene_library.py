"""Finished places seen from above, composed by hand: the ground as rows of letters, and every prop by its feet.

How each one is built, and how to build another:

* One place catches the eye: a square with a well, a bridge, a camp. It has the strongest contrast,
  the paths lead to it and nothing competes with it.
* Trees frame the view in groups of two to four that overlap and leave the picture. Never one by one in a row.
* Small things keep company with big ones: a bush beside a trunk, a barrel against a wall, reeds on a bank.
* The middle and at least a third of the ground stay empty, because somebody has to walk there.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from pixelai.color_economy import PACK_COLORS
from pixelai.scenery import KINDS, native_size

Placed = tuple  # kind, x of its middle, y of its feet, and its own fields if it has any


@dataclass(frozen=True)
class Place:
    rows: tuple[str, ...]
    props: tuple[Placed, ...]
    words: str  # how people ask for it, without accents
    alone: str = ""  # those of its words that name a scene without saying "scene"
    colors: dict[str, str] = field(default_factory=dict)
    hour: str | None = None  # the mood it has when nobody names one
    roof: bool = False  # no snow falls here: in winter only its water changes
    beds: tuple[str, ...] = ()  # what grows in each bed when nobody names a crop, from the back to the front


def _fence(x: int, foot: int, count: int, links: int = 10) -> list[Placed]:
    return [("fence", x + 16 * k + 8, foot, {"links": links}) for k in range(count)]


def _plants(bed: int, foot: int, columns: Iterable[int], *stages: str) -> list[Placed]:
    """A row of one crop. ``stages`` go around, because no two plants of a field are the same age."""
    return [("crop", 16 * a + 8, foot, {"bed": bed, "stage": stages[k % len(stages)]}) for k, a in enumerate(columns)]


PLACES: dict[str, Place] = {
    "village": Place(
        ("gggggggggggggggggggg",
         "gggggggggggggggggggg",
         "gggggggggggggggggggg",
         "gggggggggggggggggggg",
         "gggddggggggggggddggg",
         "gggddddcccccccdddggg",
         "ggggggcccccccccggggg",
         "gggggcccccccccccdddd",
         "ggggdcccccccccccdddd",
         "ggdddgccccccccgggggg",
         "gggggggggdddgggggggg",
         "ggggggggddddgggggggg"),
        (("tree", 118, 40), ("tree", 142, 34), ("pine", 168, 40), ("tree", 188, 46), ("bush", 128, 52), ("bush", 176, 56),
         ("pine", 2, 50), ("tree", 14, 74), ("tree", 300, 44), ("pine", 318, 66), ("bush", 290, 74),
         ("house", 62, 76, {"w": 64, "h": 64}), ("house", 248, 76, {"w": 64, "h": 64, "seed": 3, "wall": "stone", "color": "#5b6f9c"}),
         ("barrel", 104, 78), ("crate", 116, 82), ("pot", 206, 80), ("flowers", 228, 90), ("flowers", 24, 84),
         ("well", 158, 126, {"color": "#c25a3c"}), ("pot", 134, 128), ("pot", 183, 128), ("lamp", 116, 116), ("lamp", 202, 116), ("lamp", 124, 166), ("lamp", 196, 166),
         ("house", 40, 150, {"w": 48, "h": 48, "wall": "logs", "color": "#8a7a4a"}), ("log", 84, 162), ("bush", 10, 154),
         *_fence(236, 162, 1, 6), *_fence(252, 162, 3), *_fence(300, 162, 1, 12),  # a garden that leaves the picture
         *_fence(236, 178, 1, 5), *_fence(300, 178, 1, 5), *_fence(236, 194, 1, 5), *_fence(300, 194, 1, 5),
         *(("flowers", x, foot, {"accent": color}) for foot, color in ((177, "#f0d24f"), (190, "#f0b6cf")) for x in (258, 274, 290)),
         ("sign", 200, 186), ("tree", 6, 196), ("tree", 30, 206), ("bush", 60, 190)),
        "pueblo village plaza aldea town square", "pueblo village plaza aldea town"),
    "meadow": Place(
        ("ggggggggggggggwwwggg",
         "gggggggggggggwwwgggg",
         "ggggggggggggwwwggggg",
         "gggggggggggwwwgggggg",
         "gggggggggggwwwgggggg",
         "dddggggggggwwwgggggg",
         "ddddddddddwwwwdddggg",
         "gggddddddwwwwddddddd",
         "ggggggggwwwwggggdddd",
         "gggggggwwwwggggggggg",
         "ggggggwwwwwggggggggg",
         "ggggggwwwwgggggggggg"),
        (("bridge", 176, 134, {"w": 80, "h": 34, "along": "east"}),
         ("pine", 6, 40), ("pine", 26, 30), ("pine", 46, 44), ("tree", 20, 58), ("bush", 58, 52), ("fern", 40, 62),
         ("tree", 132, 34), ("tree", 154, 46), ("bush", 118, 42), ("tree", 284, 40), ("tree", 306, 54), ("bush", 262, 44), ("rock", 246, 84),
         ("reeds", 206, 44), ("reeds", 168, 60), ("reeds", 222, 84), ("lily", 216, 30), ("lily", 198, 70), ("rock", 170, 92),
         ("sign", 116, 94), ("lamp", 132, 104), ("lamp", 226, 138), ("flowers", 92, 82), ("flowers", 76, 90), ("flowers", 104, 76),
         *_fence(0, 146, 5), ("house", 280, 104, {"w": 48, "h": 48, "wall": "logs", "color": "#b4553f"}), ("barrel", 312, 104),
         ("stump", 30, 176), ("log", 66, 184), ("mushrooms", 46, 184), ("bush", 12, 188), ("tree", 6, 202),
         ("reeds", 98, 172), ("reeds", 184, 178), ("lily", 134, 168), ("lily", 118, 186), ("rock", 190, 166),
         ("tree", 236, 176), ("tree", 260, 190), ("bush", 214, 184), ("flowers", 284, 168), ("flowers", 300, 176), ("flowers", 288, 184),
         ("tree", 320, 196)),
        "pradera meadow campo rio river lago lake field", "pradera meadow"),
    "forest": Place(
        ("ffffffffffffffffffff",
         "ffffffffffffffffffff",
         "ffffffffffffffffffff",
         "ffffffgggggggfffffff",
         "fffffgggggggggffffdd",
         "ffffggggggggggggdddd",
         "ddddggggggggggdddddf",
         "dddddddgggggddddffff",
         "ffdddddddddddddfffff",
         "ffffffdddddddfffffff",
         "fffffffffggfffffffff",
         "ffffffffffffffffffff"),
        (("pine", 4, 34), ("pine", 26, 26), ("tree", 48, 34), ("pine", 70, 24), ("pine", 14, 58), ("tree", 38, 62), ("pine", 88, 40), ("bush", 60, 66),
         ("tree", 114, 28), ("pine", 138, 34), ("tree", 160, 26), ("pine", 184, 36), ("pine", 208, 26), ("tree", 232, 38), ("pine", 256, 28), ("pine", 278, 40),
         ("tree", 304, 32), ("pine", 236, 62), ("pine", 316, 58), ("bush", 220, 68), ("fern", 256, 60), ("mushrooms", 82, 60), ("pine", 2, 88), ("fern", 28, 84),
         ("tent", 126, 84), ("campfire", 162, 96), ("log", 162, 114), ("stump", 188, 92), ("crate", 104, 84), ("flowers", 208, 86), ("flowers", 90, 98),
         ("rock", 74, 84), ("sign", 56, 94),
         ("pine", 4, 160), ("tree", 28, 172), ("pine", 52, 166), ("bush", 76, 164), ("fern", 90, 172), ("mushrooms", 40, 180), ("pine", 14, 190), ("pine", 70, 194),
         ("tree", 106, 198), ("rock", 134, 176), ("bush", 200, 172), ("pine", 222, 166), ("tree", 244, 160), ("pine", 272, 150), ("pine", 294, 140), ("tree", 316, 132),
         ("fern", 232, 180), ("pine", 204, 198), ("tree", 262, 188), ("pine", 288, 178), ("pine", 312, 172), ("tree", 236, 206), ("pine", 304, 206), ("pine", 164, 206)),
        "bosque forest woodland campamento camp campsite", "bosque forest woodland campamento camp campsite"),
    "farm": Place(  # the red barn first, then the path to the rows of the garden, which leave the picture
        ("gggggggggggggggggggg",
         "gggggggggggggggggggg",
         "gggggggggggggggggggg",
         "gggggggggggggggggggg",
         "gggggggggggttttttttt",
         "gddddddddggttttttttt",
         "gdddddddddddTTTTTTTT",
         "ggddddddddddtttttttt",
         "ggggdddggggttttttttt",
         "ggggddddgggttttttttt",
         "gggggdddgggggggggggg",
         "ggggddddgggggggggggg"),
        (("tree", 8, 40), ("pine", 122, 34), ("tree", 146, 40), ("tree", 168, 32), ("bush", 130, 50), ("pine", 310, 34), ("tree", 288, 40), ("bush", 268, 42),
         ("barn", 66, 90), ("haystack", 16, 98), ("hay", 116, 88), ("hay", 129, 92, {"build": "round"}), ("hay", 121, 80),
         *_fence(168, 64, 1, 6), *_fence(184, 64, 9), *_fence(168, 80, 1, 5), *_fence(168, 96, 1, 1), *_fence(168, 144, 1, 6), *_fence(168, 160, 1, 3), *_fence(184, 160, 9),
         *_plants(0, 80, range(11, 20), "ripe", "ripe", "grown"), *_plants(1, 96, range(11, 20), "ripe", "grown", "ripe"),
         *_plants(2, 112, range(12, 20), "ripe"), *_plants(3, 128, range(12, 20), "young", "grown"),
         *_plants(4, 144, range(11, 20), "ripe", "ripe", "grown"), *_plants(5, 160, range(11, 20), "ripe"),
         ("cart", 128, 116, {"build": "pumpkins"}), ("trough", 32, 118), ("barrel", 104, 94), ("well", 40, 156), ("flowers", 18, 160), ("bush", 62, 150),
         ("tree", 6, 196), ("tree", 34, 206), ("bush", 58, 192), ("sign", 134, 176), ("hive", 172, 188), ("hive", 192, 186, {"color": "#e8c46a"}), ("hive", 212, 189, {"color": "#9fc0c4"}),
         ("flowers", 232, 184), ("flowers", 250, 188, {"accent": "#f0d24f"}), ("flowers", 266, 182), ("tree", 300, 200), ("bush", 278, 194)),
        "granja farm rancho ranch finca hacienda", "granja farm rancho ranch finca hacienda", beds=("corn", "tomato", "cabbage", "carrot", "strawberry", "pumpkin")),
    "beach": Place(
        ("gggggggggggggggggggg",
         "gggggggggggggggggggg",
         "gggsssggggggggsssggg",
         "sssssssssgssssssssss",
         "ssssssssssssssssssss",
         "ssssssssssssssssssss",
         "ssssssssssssssssssss",
         "~ssssssssssssssss~~~",
         "~~~ssssssssssss~~~~~",
         "~~~~~~ssssss~~~~~~~~",
         "~~~~~~~~~~~~~~~~~~~~",
         "~~~~~~~~~~~~~~~~~~~~"),
        (("bridge", 256, 192, {"w": 32, "h": 88}),
         ("tree", 8, 26), ("tree", 34, 20), ("bush", 58, 28), ("tree", 150, 18), ("tree", 174, 26), ("bush", 128, 26), ("tree", 292, 22), ("tree", 316, 32), ("bush", 268, 28),
         ("palm", 40, 66), ("palm", 62, 56), ("palm", 22, 86), ("fern", 52, 72), ("bush", 80, 44), ("fern", 112, 44), ("flowers", 98, 32),
         ("palm", 252, 60), ("palm", 278, 74), ("palm", 300, 58), ("fern", 266, 80), ("rock", 314, 80), ("flowers", 226, 30),
         ("tent", 128, 82), ("campfire", 164, 100), ("log", 164, 118), ("crate", 104, 82), ("barrel", 92, 88),
         ("boat", 112, 146, {"accent": "#c9503f"}), ("rock", 10, 116), ("rock", 28, 134), ("rock", 304, 120),
         ("lamp", 236, 112), ("barrel", 279, 108)),
        "playa beach costa coast mar sea isla", "playa beach costa coast"),
    "swamp": Place(
        ("ffffffffffffffffffff",
         "ffffffffffffffffffff",
         "ffffmmmffffffffmmmff",
         "fffmmmmmffffffmmmmmf",
         "ffmmmmmmmffffmmmmmmm",
         "ffmmmmmmmmmmmmmmmmmm",
         "fffmmmmmmmmmmmmmmmmm",
         "ffffffmmmmmmmmmmfffm",
         "dddffffffmmmmmmfffff",
         "ddddddfffffffffffddd",
         "ffffdddddddddddddddd",
         "fffffddddddddddddfff"),
        (("bridge", 176, 148, {"w": 32, "h": 100}),
         ("bare", 10, 34), ("willow", 34, 30), ("pine", 62, 26), ("willow", 104, 30), ("bare", 130, 28), ("willow", 206, 30), ("bare", 232, 38), ("pine", 270, 28), ("willow", 306, 32),
         ("willow", 14, 66), ("bush", 40, 46), ("fern", 82, 30), ("mushrooms", 148, 48), ("log", 138, 62), ("rock", 226, 50),
         ("reeds", 58, 48), ("reeds", 150, 68), ("reeds", 222, 72), ("reeds", 30, 92), ("reeds", 98, 126), ("reeds", 264, 122), ("reeds", 136, 140), ("reeds", 292, 46),
         ("lily", 78, 76), ("lily", 112, 104), ("lily", 96, 88), ("lily", 244, 92), ("lily", 270, 80), ("lily", 216, 116), ("lily", 142, 116),
         ("lamp", 200, 56), ("lamp", 150, 156), ("bare", 44, 136), ("fern", 66, 134), ("mushrooms", 26, 140), ("stump", 86, 146),
         ("bare", 252, 146), ("willow", 296, 140), ("bush", 228, 146), ("mushrooms", 270, 148),
         ("willow", 10, 196), ("bare", 36, 204), ("bush", 60, 190), ("fern", 92, 190), ("willow", 312, 206), ("bush", 288, 194), ("mushrooms", 262, 188)),
        "pantano swamp cienaga marsh", "pantano swamp marsh"),
    "oasis": Place(
        ("ssssssssssssssssssss",
         "ssssssssssssssssssss",
         "ssssssssssssssssssss",
         "sssssssgggggggssssss",
         "sssssggggwwwgggsssss",
         "ssssgggwwwwwwwggssss",
         "ssssggwwwwwwwwggssss",
         "sssssggwwwwwwgggssss",
         "sssssggggggggggsssss",
         "sssssssgggggssssssss",
         "ssssssssssssssssssss",
         "ssssssssssssssssssss"),
        (("palm", 84, 74), ("palm", 104, 62), ("palm", 126, 56), ("palm", 72, 96), ("fern", 98, 78), ("bush", 118, 68),
         ("palm", 222, 72), ("palm", 242, 86), ("fern", 226, 88), ("flowers", 206, 72), ("palm", 250, 122), ("bush", 236, 128),
         ("reeds", 112, 88), ("reeds", 210, 96), ("reeds", 128, 130), ("lily", 150, 94), ("lily", 176, 112), ("lily", 168, 88),
         ("palm", 96, 144), ("flowers", 120, 148), ("fern", 140, 146), ("tent", 184, 162), ("campfire", 152, 168), ("crate", 208, 164), ("barrel", 222, 158),
         ("rock", 34, 52), ("rock", 50, 58), ("rock", 286, 42), ("bare", 298, 60), ("rock", 40, 172), ("bare", 20, 166), ("rock", 292, 178), ("rock", 306, 170)),
        "oasis desierto desert", "oasis"),
    "dungeon": Place(  # one way in: the stairs of the south, the bridge between two guards, the rug, the treasure
        ("####################",
         "####################",
         "########kkkkkkkk####",
         "#kkkkk##kkkkkkkk####",
         "#kkkkk##kkkkkkkk####",
         "#kkkkkkkkkkkkkkkkkk#",
         "#kkkkkkkkkkkkkkkkkk#",
         "wwwwwwwwwwwwwwwwwwww",
         "wwwwwwwwwwwwwwwwwwww",
         "##kkkkkkkkkkkkkkkk##",
         "##kkkkkkkkkkkkkkkk##",
         "##kkk###############"),
        (("rug", 192, 108, {"w": 32, "h": 68}), ("bridge", 192, 150, {"w": 32, "h": 46}),
         ("door", 192, 32), ("torch", 160, 32), ("torch", 224, 32), ("banner", 140, 32, {"build": "crown"}), ("banner", 244, 32, {"build": "crown"}),
         ("chest", 192, 60, {"build": "open"}), ("brazier", 166, 62), ("brazier", 218, 62), ("statue", 142, 70), ("statue", 242, 70),
         ("pillar", 146, 106), ("pillar", 238, 106), ("statue", 154, 170), ("statue", 230, 170),
         ("door", 56, 48, {"build": "bars"}), ("web", 24, 40, {"seed": 0}), ("bones", 84, 62, {"build": "skeleton"}), ("bones", 70, 100, {"build": "skull"}),
         ("urn", 26, 64, {"build": "tall"}), ("urn", 26, 78, {"build": "round"}), ("urn", 40, 84, {"build": "broken"}), ("torch", 92, 48), ("rubble", 100, 104),
         ("door", 280, 80), ("crate", 296, 100), ("barrel", 282, 104), ("pillar", 262, 106, {"build": "broken"}),
         ("brazier", 92, 164), ("candles", 44, 160), ("bones", 126, 166, {"build": "loose"}), ("urn", 250, 160, {"build": "tall"}), ("rubble", 266, 168)),
        "mazmorra dungeon calabozo cripta crypt catacumba catacumbas catacomb catacombs templo temple tumba tomb", "mazmorra dungeon calabozo cripta crypt catacumbas catacombs",
        {"water": "#3b6f7a"}, "cave", True),
    "cave": Place(  # one warm camp and, across a black lake, one group of cold crystals
        ("%%%%%%%%%%%%%%%%%%%%",
         "%%%%%%%%%%%%%%%%%%%%",
         "%%%ddddd%%%%%dddd%%%",
         "%%ddddddd%%ddddddd%%",
         "%%ddddddddddwwwwddd%",
         "%dddddddddwwwwwwwdd%",
         "%ddddddddwwwwwwwwdd%",
         "%%dddddddwwwwwwwdd%%",
         "%%%dddddddwwwwwdd%%%",
         "ddddddddddddddddd%%%",
         "dddddd%%%%ddddd%%%%%",
         "%%%%%%%%%%%%%%%%%%%%"),
        (("campfire", 94, 86), ("log", 92, 104), ("tent", 126, 76), ("torch", 92, 32), ("crate", 62, 78), ("barrel", 48, 84),
         ("crystal", 246, 56), ("crystal", 264, 62), ("crystal", 280, 70), ("crystal", 272, 54), ("crystal", 290, 110),
         ("mushrooms", 200, 60), ("mushrooms", 186, 66), ("stalagmite", 40, 66), ("stalagmite", 40, 124), ("stalagmite", 172, 154), ("stalagmite", 190, 160),
         ("rock", 26, 108), ("rock", 140, 100), ("rubble", 108, 146), ("bones", 60, 156, {"build": "skull"}), ("rock", 224, 154), ("chest", 240, 156)),
        "cueva caverna cave cavern gruta grotto mina mine", "cueva caverna cave cavern gruta grotto mina mine",
        {"water": "#2f6f86", "dirt": "#8f8278"}, "cave", True),
}


# What a season does to a place: letters that change, colors of its grounds, and plants that become others.
WINTER_PLANTS = {"tree": "pine", "willow": "bare", "palm": "pine", "fern": "bush", "flowers": None, "mushrooms": None, "reeds": None, "lily": None}
SEASONS: dict[str, dict[str, Any]] = {
    "winter": {"marks": {"f": "n", "g": "n", "a": "n", "m": "i"}, "colors": {"dirt": "#a18576"}, "plants": WINTER_PLANTS},
    # The floor stays duller than the crowns: with both in orange, nothing stands out.
    "autumn": {"marks": {"f": "a"}, "colors": {"grass": "#a8a34d", "autumn": "#bb7d42"}, "plants": {}},
}
NO_SEASON: dict[str, Any] = {"marks": {}, "colors": {}, "plants": {}}
UNDER_A_ROOF = {"winter": {"marks": {"w": "i"}, "colors": {"ice": "#6fa3bd"}, "plants": {}}}
GOLD = ("#d98a3a", "#c9562f", "#e0a83c")  # a wood in autumn is never one orange


LIQUIDS = {"lava": "v", "swamp": "m", "ice": "i", "pit": "o"}  # what else can fill the canals and lakes of a place


def _beds(place: Place, named: Iterable[str]) -> tuple[str, ...]:
    """What grows in each bed. The crops that somebody named share the beds, with the tall ones behind, where they hide nobody."""
    order = sorted(named, key=lambda crop: -native_size("crop", crop)[1])
    return tuple(order[k * len(order) // len(place.beds)] for k in range(len(place.beds))) if order else place.beds


def place_spec(name: str, season: str | None = None, moving: bool = False, liquid: str | None = None, crops: Iterable[str] = ()) -> dict[str, Any]:
    """The editable spec of a place. ``season`` is winter or autumn, and changes the grounds and the plants.

    ``liquid`` takes the place of its water, and ``crops`` the place of what grows in its beds.
    """
    place = PLACES[name]
    turn = (UNDER_A_ROOF if place.roof else SEASONS).get(season, NO_SEASON)
    marks = {**turn["marks"], **({"w": LIQUIDS[liquid]} if liquid else {})}
    rows = ["".join(marks.get(mark, mark) for mark in row) for row in place.rows]
    colors = {ground: color for ground, color in {**place.colors, **turn["colors"]}.items() if ground != "water" or "w" in "".join(rows)}
    loop = {"animate": True} if moving else {}
    ops: list[dict[str, Any]] = [{"op": "terrain", "kind": "map", "tile_size": 16, "rows": rows, "seed": 1, **({"colors": colors} if colors else {}), **loop}]
    grown = _beds(place, crops)
    for number, (kind, x, foot, *more) in enumerate(sorted(place.props, key=lambda prop: (KINDS[prop[0]].place != "lies", prop[2]))):
        kind, fields = turn["plants"].get(kind, kind), dict(*more)
        if kind is None:
            continue
        if "bed" in fields:
            fields = {"build": grown[fields.pop("bed")], **fields}
        w, h = (fields.get(side, native) for side, native in zip("wh", native_size(kind, fields.get("build"))))
        op = {"op": "scenery", "kind": kind, "x": x - w // 2, "y": foot - h, "seed": number, **fields, "shadow": "cast"}
        if season == "winter" and not place.roof:
            op["snow"] = True
        if season == "autumn" and kind in ("tree", "bush"):
            op["color"] = GOLD[number % len(GOLD)]
        if KINDS[kind].moves:
            op.update(loop)
        ops.append(op)
    return {"width": 16 * len(rows[0]), "height": 16 * len(rows), "ops": ops, "style": "lineless", "auto_pad": False, "color_limit": PACK_COLORS,
            **({"mood": place.hour} if place.hour else {})}
