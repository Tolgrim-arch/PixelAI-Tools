"""Crops: every plant of ``library/crops`` in each stage of its life, from a seed to a dry stalk.

What makes a field read at a glance, from the games that live on it (docs/farms.md has the sources):

* Each stage has another outline, not only another size. A player looks at a hundred plants at once and never at one.
* Only a ripe plant has the color of its fruit. That accent is the message "pick me", so no other stage may use it.
* Leaves are a few clusters with their light above, over a dark foot that sets them on the earth.

A plant is a file of letters, so a new crop is a new file and no code. ``ripe`` may be the grown plant with fruit on
it: then the plant stays the same after the harvest, as in every game where a bush gives fruit again.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
import math

from pixelai.color import RGBA, parse_color
from pixelai.resources import library_root
from pixelai.scenery_brush import WOOD, Brush, family, leaves, woods

STAGES = ("seeds", "sprout", "young", "grown", "ripe", "dead")
LIFT = 1  # the foot stands on the ridge of its row, over the furrow
LOW, TALL = (16, 16), (16, 32)
FRUIT = "abcd"  # from the lit side of a fruit to its shade: these four follow ``accent``
Rows = tuple[str, ...]

SEEDS = (
    "...dd......",
    "..dabd...d.",
    "...dd...dab",
    ".dd......dd",
    "dabd..dd...",
    ".dd..dabd..",
    "......dd...",
)
SPROUTS = {
    "leaf": ((
        ".yy...yy.",
        "yggy.yggm",
        ".mggygmm.",
        "...mgm...",
        "....g....",
        "...sms...",
    ), (
        "..yy.....",
        ".yggyyy..",
        "..mgggmy.",
        "...mg.m..",
        "...gm....",
        "...sms...",
    )),
    "blade": ((
        "...y...",
        "...g.y.",
        ".y.gyg.",
        ".gygg..",
        "..ggm..",
        "..mgs..",
        "..sms..",
    ), (
        ".y.....",
        ".gy..y.",
        "..g.yg.",
        "..gygm.",
        "..mgm..",
        "..ggs..",
        "..sms..",
    )),
}
DEAD = {LOW: (
    "...L....L....",
    ".L.B...LB..L.",
    ".BL.B..B..LB.",
    "..DB.BB..LB..",
    "....BDB.BB...",
    ".LB..BDBD..L.",
    "L..BB.DB.BB.B",
    "....DBDBD....",
    "....vKDKv....",
), TALL: (
    ".....LL.......",
    "...LBBB.......",
    "..LB..DB......",
    "..B....B......",
    "..D....BL.....",
    ".......DB.....",
    "...LL...B.LL..",
    "..LBBB.DBBBBL.",
    ".LB..DBBD..DB.",
    ".B....DB....B.",
    ".D....BD....D.",
    "...LL.BB......",
    "..LBBBBD.LL...",
    ".LB..DBBBBBL..",
    ".B....BD..DB..",
    ".D....BB...D..",
    "......BD......",
    ".....DBBD.....",
    "....vKDBKv....",
)}


DRY = dict(zip("LBDK", map(parse_color, ("#e0c793", "#bf9a6b", "#94705a", "#4d333d"))))  # lighter than any earth, or nobody finds it


@dataclass(frozen=True)
class Crop:
    """One plant. ``sway`` is how far its top moves with the wind, in pixels."""

    name: str
    words: str
    leaf: str
    tones: tuple[tuple[str, str], ...]
    seeds: str
    sprout: str
    rows: tuple[tuple[str, Rows], ...]  # young, grown and ripe
    fruit: Rows = ()
    at: tuple[tuple[int, int], ...] = ()  # where the fruit hangs on the grown plant
    turns: bool = True  # whether its ripe drawing may face the other way; a pumpkin with its light on the right looks wrong

    @property
    def size(self) -> tuple[int, int]:
        return LOW if max(len(rows) for _, rows in self.rows) <= LOW[1] - 1 - LIFT else TALL

    @property
    def fruit_color(self) -> str:
        return dict(self.tones)["b"]


def _read(path) -> Crop:
    data = json.loads(path.read_text(encoding="utf-8"))
    ripe = data["ripe"]
    hung = isinstance(ripe, dict)
    rows = tuple((stage, tuple(data["grown"] if stage == "ripe" and hung else data[stage])) for stage in ("young", "grown", "ripe"))
    return Crop(data["name"], data["words"], data["leaf"], tuple(data["tones"].items()), data["seeds"], data["sprout"], rows,
                tuple(ripe["fruit"]) if hung else (), tuple(map(tuple, ripe["at"])) if hung else (), data.get("turns", True))


@lru_cache(maxsize=1)
def crops() -> dict[str, Crop]:
    """Every crop of the library by its name, in alphabetical order."""
    return {crop.name: crop for crop in map(_read, sorted((library_root() / "crops").glob("*.json")))}


def _letters(crop: Crop, colors: tuple[RGBA, RGBA], light: str) -> dict[str, RGBA]:
    own = {key: parse_color(code) for key, code in crop.tones}
    ramp = [key for key in FRUIT if key in own]
    own.update(zip(ramp, family(tuple(dict(crop.tones)[key] for key in ramp), ramp.index("b"), colors[1])))
    return {**woods(parse_color(WOOD[2])), **leaves(colors[0], light), **own}


def _bent(rows: Rows, wind: float) -> list[tuple[int, str]]:
    """Each row with how far it leans. The foot never moves and the top moves most."""
    tall = len(rows)
    return [(round(wind * ((tall - 1 - y) / max(1, tall - 1)) ** 1.5), row) for y, row in enumerate(rows)]


def draw_crop(b: Brush, crop: Crop, stage: str, colors: tuple[RGBA, RGBA], light: str, wind: float = 0.0) -> None:
    tones = _letters(crop, colors, light)
    if stage == "seeds":
        b.stand(SEEDS, {"a": tones[crop.seeds], "b": tones[crop.seeds], "d": parse_color("#4d333d")}, lift=3)
        return
    if stage == "sprout":
        rows = SPROUTS[crop.sprout][b.seed % 2]
    elif stage == "dead":
        rows, tones = DEAD[crop.size], {**tones, **DRY}
    else:
        rows = dict(crop.rows)[stage]
    turned = b.seed % 2 == 1 and stage != "sprout" and (stage != "ripe" or crop.turns)
    if turned:
        rows = tuple(row[::-1] for row in rows)
    wide, left, top = len(rows[0]), (b.w - len(rows[0])) // 2, b.h - len(rows) - LIFT
    lean = _bent(rows, wind)
    for y, (dx, row) in enumerate(lean):
        b.stamp((row,), left + dx, top + y, tones)
    if stage == "ripe":
        for x, y in crop.at:  # the fruit keeps its light on the left when the plant turns around
            x = wide - x - len(crop.fruit[0]) if turned else x
            b.stamp(crop.fruit, left + x + lean[min(y, len(lean) - 1)][0], top + y, tones)


def breeze(phase: float, seed: int, crop: Crop) -> float:
    """How far the top of a plant leans at a moment of the loop. Its neighbors follow a little later, so a field moves in waves."""
    reach = 1.6 if crop.size == TALL else 0.8
    return reach * math.sin(math.tau * (phase - 0.17 * seed))
