"""Places that a landscape can show. Each one is a function that asks a ``View`` for planes, from the sky to the front.

To add a place, write its function and one line in ``BIOMES``. The recipe that works: sky, one far shape off center that
the eye finds first, one or two calm planes, one plane with the detail, the ground, and a dark front that leaves the middle free.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Callable

from pixelai import landscape_art as art, landscape_plants as plants
from pixelai.landscape_view import View
from pixelai.mood import mix

_BLOOMS = ("#a8506e", "#e58aa8")


def _ground(view: View) -> None:
    """The plane where the game happens: grass, or snow in winter, with a dark front at both ends."""
    if not view.floor:
        return
    plane = view.plane("ground", 0.0, 8)
    line = view.crest(0.0, 0.02, 120, 5)
    if view.winter:
        art.snowfield(plane, line, view.tones("grass"))
    else:
        art.turf(plane, line, view.tones("grass"), tuple(view.lit(code) for code in _BLOOMS))


def _front(view: View, material: str) -> None:
    if view.floor:
        plants.frame(view.plane("front", -0.30, 3), view.tones("rock" if view.winter else material, 0.0), 0.17 * view.h)


def _snow_on_trees(view: View) -> dict:
    if not view.winter:
        return {}
    snow = view.tones("snow")
    return {"snow": (snow[1], snow[3])}


def _mountains(view: View) -> None:
    """Snowy peaks, wooded hills and two rows of pines."""
    h, w = view.h, view.w
    view.sky(0.185, [(0.88, 0.42, 0.17, 0.075, True), (0.13, 0.30, 0.20, 0.11, False), (0.50, 0.25, 0.33, 0.19, False)])
    plane = view.plane("peaks", 0.58, 9)
    snow = view.tones("snow", 0.30)
    art.massif(plane, int(view.y(0.105)), 0.47 * h, view.tones("rock"), snow=(snow[1], snow[3]), snowline=0.75 if view.winter else 0.42)
    view.fog(0.105, 0.17)
    plane.tidy()
    plane = view.plane("wooded_hills", 0.44)
    line = [y - 0.10 * h * max(0.0, math.cos((x / w - 0.12) * math.tau)) ** 1.5 for x, y in enumerate(view.crest(0.145, 0.05, 90, 1))]
    plants.canopy(plane, line, view.tones("leaf" if view.winter else "pine"), 0.0256 * h)
    view.fog(0.045, 0.12)
    plane = view.plane("far_trees", 0.27)
    line = view.crest(0.08, 0.05, 90, 1)
    plants.grove(plane, line, 0.095 * h, view.tones("pine"), 0.034 * h, **_snow_on_trees(view))
    art.fill_under(plane, line, view.tones("pine")[1])
    view.fog(0.005, 0.07, (0.14, 0.28))
    plane = view.plane("near_trees", 0.06)
    plants.grove(plane, view.crest(0.0, 0.03, 120, 3), 0.23 * h, view.tones("pine"), 0.072 * h, thin=0.42, **_snow_on_trees(view))
    _ground(view)
    _front(view, "pine")


def _forest(view: View) -> None:
    """Inside a wood: the light is in the distance, and every row of trunks in front of it is darker."""
    h, w = view.h, view.w
    leaf = view.tones("leaf", 0.0)
    glow = mix(view.sky_tones[5], leaf[4], 0.35)  # the sun comes through leaves
    plane = view.plane("depth", 0.90)
    art.glade(plane, tuple(mix(leaf[k], glow, share) for k, share in ((1, 0.42), (2, 0.50), (2, 0.66), (3, 0.72), (3, 0.88))), view.y(0.02))
    if view.clear:
        art.rays(plane, glow, 0.30, view.y(0.0))
    for name, far, count, wide, low, foot in (("far_trunks", 0.62, 17, 0.018, 0.20, 0.035), ("trunks", 0.38, 9, 0.042, 0.13, 0.015),
                                              ("near_trunks", 0.10, 4, 0.095, 0.07, -0.005)):
        plane = view.plane(name, far, 8)
        tones, wood = view.toward("leaf", glow, far), view.toward("wood", glow, far)
        for k in range(count):
            x = (k + 0.5 + 0.75 * (plane.luck(k, 131) - 0.5)) * w / count
            plants.trunk(plane, x, view.y(foot) + 0.02 * h * plane.luck(k, 132), wide * h * (0.65 + 0.7 * plane.luck(k, 133)), wood, k * 71,
                         tones if wide > 0.03 else None)
        size = h * (0.035 + 0.6 * wide)
        plants.curtain(plane, [h * low * (0.45 + 1.1 * plane.noise(x, 3.4 * size, 141)) for x in range(w)], tones, size)
        plants.bushes(plane, [view.y(foot)] * w, tones, h * (0.05 + 0.7 * wide), 0.16 * h, thin=0.25)
        if far > 0.3 and view.clear:
            art.rays(plane, glow, 0.22, view.y(0.0))
        if far > 0.5:
            art.fill_under(plane, [view.y(foot) + 0.02 * h] * w, tones[1])
    _ground(view)
    if view.floor:
        plane = view.layers[-1].plane
        for k in range(round(w / 40)):
            plants.fern(plane, plane.luck(k, 151) * w, view.y(-0.02 - 0.09 * plane.luck(k, 152)), h * (0.06 + 0.05 * plane.luck(k, 153)), view.tones("leaf"), k * 31)
    _front(view, "pine")


def _hills(view: View) -> None:
    """Open country: hills behind hills, trees in groups, and one house that gives the size of everything."""
    h, w = view.h, view.w
    view.sky(0.20, [(0.10, 0.46, 0.20, 0.09, True), (0.80, 0.40, 0.30, 0.17, False), (0.34, 0.27, 0.34, 0.20, False)])
    plane = view.plane("mountains", 0.74, 5)
    art.massif(plane, int(view.y(0.17)), 0.17 * h, view.tones("rock"), focus=0.30, count=7)
    view.fog(0.17, 0.10)
    for name, far, up, rise, gap, size in (("far_hills", 0.56, 0.15, 0.17, 100, 0.035), ("hills", 0.34, 0.07, 0.17, 140, 0.075)):
        plane = view.plane(name, far, 7)
        line = view.crest(up, rise, gap, 193 + round(100 * far), 0.10)
        art.meadow(plane, line, view.tones("grass"))
        plants.grove(plane, line, size * h, view.tones("leaf"), 0.62 * size * h, plants.leafy, rows=1, thin=0.56)
        if name == "hills":
            spot = min(range(round(0.50 * w), round(0.76 * w)), key=lambda x: line[x])
            art.cottage(plane, spot, line[spot] + 0.02 * h, 0.085 * h, view.tones("wood"), view.tones("red_rock"), view.dark, view.tones("snow") if view.winter else None)
        view.fog(up - 0.12, 0.09, (0.16, 0.32))
    plane = view.plane("near_trees", 0.10, 9)
    line = view.crest(0.0, 0.05, 150, 197, 0.1)
    art.meadow(plane, line, view.tones("grass"))
    for k, (x, tall) in enumerate(((0.08, 0.34), (0.17, 0.25), (0.90, 0.30))):
        foot = line[int(x * w)] + 0.03 * h
        if view.winter:
            plants.pine(plane, x * w, foot, 1.1 * tall * h, view.tones("pine"), k * 53, **_snow_on_trees(view))
        else:
            plants.leafy(plane, x * w, foot, tall * h, view.tones("leaf"), k * 53, view.tones("wood"))
    _ground(view)
    _front(view, "pine")


def _desert(view: View) -> None:
    """Two rows of flat rocks and long dunes, with the cacti alone against the light."""
    h, w = view.h, view.w
    view.sky(0.12, [(0.80, 0.30, 0.16, 0.06, True), (0.36, 0.20, 0.22, 0.08, True)])
    for name, far, foot, rocks in (("far_mesas", 0.62, 0.10, ((0.10, 0.16, 0.15), (0.43, 0.105, 0.22), (0.56, 0.19, 0.13), (0.90, 0.12, 0.20))),
                                   ("mesas", 0.38, 0.055, ((0.22, 0.08, 0.17), (0.72, 0.185, 0.34), (0.90, 0.08, 0.18)))):
        plane = view.plane(name, far)
        tones = view.tones("red_rock")
        for k, (x, wide, tall) in enumerate(rocks):
            art.mesa(plane, x * w, round(view.y(foot)), wide * w, tall * h * (0.85 + 0.3 * plane.luck(k, 181)), tones, k * 57)
        art.fill_under(plane, view.crest(foot - 0.01, 0.03, 80, 183), tones[2])
        view.fog(foot - 0.02, 0.10, (0.22, 0.42))
        plane.tidy()
    plane = view.plane("far_dunes", 0.22, 7)
    line = view.crest(0.02, 0.09, 120, 185, 0.12)
    art.dunes(plane, line, view.tones("sand"), 0.22 * w)
    for k in range(5):
        x = (k + 0.2 + 0.6 * plane.luck(k, 187)) * w / 5
        plants.cactus(plane, x, line[int(x) % w] + 0.02 * h, h * (0.05 + 0.05 * plane.luck(k, 188)), view.tones("cactus"), k * 23)
    if view.floor:
        plane = view.plane("ground", 0.0, 10)
        line = view.crest(-0.01, 0.035, 150, 5, 0.15)
        art.dunes(plane, line, view.tones("sand"), 0.30 * w)
        for k, (x, tall) in enumerate(((0.16, 0.25), (0.80, 0.17), (0.92, 0.11))):
            x = (x + 0.05 * (plane.luck(k, 189) - 0.5)) * w
            plants.cactus(plane, x, line[int(x) % w] + 0.02 * h, tall * h, view.tones("cactus"), k * 37 + 3)
        art.stones(plane, line, view.tones("red_rock"), view.tones("sand")[1], round(w / 50))
    _front(view, "dry_grass")


def _coast(view: View) -> None:
    """The sea up to the horizon, an island in the haze and a beach with palms at both sides."""
    h, w = view.h, view.w
    view.sky(0.30, [(0.86, 0.44, 0.20, 0.10, False), (0.60, 0.48, 0.14, 0.05, True), (0.62, 0.25, 0.30, 0.17, False)], sun_at=0.36)
    horizon = round(view.y(0.27))
    plane = view.plane("islands", 0.66)

    def hump(x: float, middle: float, half: float) -> float:
        return max(0.0, 1 - abs((x / w - middle + 0.5) % 1 - 0.5) / half)

    line = [horizon + 1 - 0.16 * h * hump(x, 0.74, 0.15) ** 0.8 * (0.62 + 0.6 * plane.noise(x, 0.053 * w, 191)) - 0.06 * h * hump(x, 0.10, 0.09) for x in range(w)]
    plants.canopy(plane, line, view.tones("leaf"), 0.0233 * h)
    plane.px = {(x, y): color for (x, y), color in plane.px.items() if y <= horizon and line[x] < horizon}
    art.shore(plane, line, horizon, view.tones("beach"))
    plane = view.plane("sea", 0.30)
    glint = view.sun_color()
    water = tuple(mix(tone, view.sky_tones[min(5, k + 1)], 0.32 + 0.12 * k) for k, tone in enumerate(view.tones("sea", 0.0)))  # the sea repeats the sky
    art.sea(plane, horizon, water, glint, view.sun[0] if view.sun else None)
    if view.floor:
        plane = view.plane("ground", 0.0, 12)
        line = view.crest(-0.015, 0.045, 130, 5, 0.12)
        art.bank(plane, line, view.tones("beach"), mix(view.tones("sea")[4], glint, 0.35))
        leaf, bark = view.tones("leaf"), view.tones("wood")
        for k, (x, tall) in enumerate(((0.055, 0.52), (0.165, 0.40), (0.93, 0.46))):
            foot = line[int(x * w)] + 0.07 * h
            plants.palm(plane, x * w, foot, tall * h, leaf, k * 41 + 5, bark)
            plants.fern(plane, x * w - 3, foot + 0.01 * h, 0.07 * h, leaf, k * 41)
        art.stones(plane, line, view.tones("rock"), view.tones("beach")[1], round(w / 80))
    _front(view, "pine")


@dataclass(frozen=True)
class Biome:
    draw: Callable[[View], None]
    words: str  # how people ask for it, without accents
    note: str
    shared: bool = False  # the same words also name a map seen from above


BIOMES = {
    "mountains": Biome(_mountains, "montana montanas mountain mountains cordillera alpes alps alpine cumbre cumbres peak peaks",
                       "snowy peaks, wooded hills and two rows of pines"),
    "forest": Biome(_forest, "bosque bosques forest woods woodland arboleda selva jungle",
                    "inside a wood: three rows of trunks against the light of a clearing", True),
    "hills": Biome(_hills, "colina colinas hill hills pradera praderas meadow campo campos campina valle valley llanura countryside",
                   "open country with groups of trees and a house", True),
    "desert": Biome(_desert, "desierto desert dunas dunes canyon oeste western", "flat red rocks, dunes and cacti"),
    "coast": Biome(_coast, "costa coast mar sea oceano ocean playa beach isla island islas tropical", "the sea, an island and a beach with palms", True),
}
