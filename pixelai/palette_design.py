"""A palette for a place, mixed the way painters do it: few materials, and ramps that meet in shared darks and lights.

DawnBringer, author of DB16 and DB32, saw that the darkest and the brightest tones of all ramps are so alike that they can
be one color each, and that neutral tones are the crossroads between ramps. So every material of a place starts from one
middle tone, turns toward the shade as it darkens and toward the light as it brightens, and close tones become one color.
A palette is always mixed by day. Hours move it (see ``mood``).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import replace
import re

from pixelai.color import RGBA, parse_color
from pixelai.color_economy import share_colors
from pixelai.mood import WORDS as HOUR_WORDS, mix
from pixelai.palette_places import PLACES, WORDS, Place
from pixelai.repaint import repaint_map
from pixelai.subject import words_of
from pixelai.tone_ramp import _from_oklch, _tinted, shared_colors, to_oklch

COLORS, FEW, MANY = 24, 8, 48
TWIN = 0.035  # OKLab distance under which two tones read as one
#     tone: share of the way from the middle to the end, chroma that is kept, degrees toward the shade or the light
_DARK = {"_dd": (0.66, 0.74, 17), "_d": (0.34, 0.94, 8)}
_LIGHT = {"_l": (0.34, 0.90, 6), "_ll": (0.66, 0.55, 13)}
_FIVE, _FOUR, _THREE = ("_dd", "_d", "", "_l", "_ll"), ("_dd", "_d", "", "_l"), ("_d", "", "_l")
_WEIGHTS = (20, 13, 9, 4)  # how much of a picture the first materials cover: that decides which tones survive
_ALWAYS = 400  # more than all of them together, because the color that covers more survives when two join
_RICH = 36  # colors from which every material gets its five tones
SKIN = "#dd9f78"  # there are people everywhere
# So that a spec can name any material: those that a place does not have take the closest colors that it does have.
COMMON = {"leaf": "#4a8f55", "grass": "#7fae4b", "soil": "#855a42", "wood": "#8a5c40", "roof": "#c24b38", "wheat": "#efbe52", "stone": "#8b93a2", "metal": "#93a0b8",
          "water": "#4f9fc8", "sand": "#e3c489", "cloth": "#7a6fc0", "gold": "#e8b040", "magic": "#9a5fd0", "ice": "#b4d6ee"}
_LIGHTS = ("light", "shade")
_NAME = re.compile(r"[a-z][a-z0-9]*$")
_FILLER = set("""paleta palette paletas palettes colores colors color juego game videojuego videogame pack pixel pixelart art rpg mapa map nivel level escena scene un una el la los
las de del en con al a an the of in at on with y and para for tipo estilo style""".split())
Ramps = list[tuple[dict[str, RGBA], int]]  # names and colors of each material, and how much of a picture it covers


def _known(word: str, table: Mapping[str, str]) -> str | None:
    return next((form for form in (word, word[:-1], word[:-2]) if form in table), None)


def read_place(request: str) -> tuple[str | None, str | None, list[str]]:
    """The place and the hour that a request names, and the words that mean neither. "Castillo embrujado" is haunted first and a castle after."""
    words = [word for word in words_of(request) if word not in _FILLER]
    named = {word: WORDS[known] for word in words if (known := _known(word, WORDS))}
    hours = {word: HOUR_WORDS[word] for word in words if word in HOUR_WORDS and word not in named}
    place = min(named.values(), key=lambda name: not PLACES[name].rules, default=None)
    return place, next(iter(hours.values()), None), [word for word in words if word not in named and word not in hours]


def with_colors(place: Place | None, colors: Mapping[str, str]) -> Place:
    """The same place with other materials. Without a place, all of them come from ``colors``, the main one first."""
    wrong = next((name for name in colors if not _NAME.match(name)), None)
    if wrong is not None:
        raise ValueError(f"{wrong!r} cannot name a material: use small letters and digits, such as stone or gold2")
    codes = {name: "#%02x%02x%02x" % parse_color(code)[:3] for name, code in colors.items()}
    own = {name: code for name, code in codes.items() if name not in _LIGHTS}
    if place is None and len(own) < 3:
        raise ValueError(f"No place is named here. Name one of {', '.join(PLACES)}, or give 3 materials or more, the main one first: "
                         "--color metal=#7d8bab --color cloth=#3f5288 --color gold=#ff9440")
    base = place or replace(PLACES["farm"], colors={})
    return replace(base, colors={**base.colors, **own}, **{name: codes[name] for name in _LIGHTS if name in codes})


def _ramp(code: str, place: Place, tones: Iterable[str]) -> dict[str, RGBA]:
    """Tones of one material, from the dark end of the place to its bright one."""
    base = parse_color(code)
    level, chroma, hue = to_oklch(base)
    shade, light = (to_oklch(parse_color(one))[2] for one in (place.shade, place.light))
    ways = {**{tone: (place.dark, shade, *way) for tone, way in _DARK.items()}, **{tone: (place.bright, light, *way) for tone, way in _LIGHT.items()}}
    ramp = {"": base, **{tone: _tinted(level + (end - level) * share, chroma * keep, hue, toward, turn) for tone, (end, toward, share, keep, turn) in ways.items()}}
    return {tone: ramp[tone] for tone in tones}


def _ends(place: Place) -> Ramps:
    """The tones where all ramps meet."""
    light, shade = to_oklch(parse_color(place.light)), to_oklch(parse_color(place.shade))
    return [({"ink": _from_oklch(place.dark, 0.03, shade[2])}, 14), ({"shadow": _from_oklch(place.dark + 0.13, 0.045, shade[2])}, 8),
            ({"cream": _from_oklch(place.bright, min(0.03, light[1]), light[2])}, 12)]


def _materials(place: Place, rich: bool) -> Ramps:
    skin = "#%02x%02x%02x" % mix(parse_color(SKIN), parse_color(place.light), 0.22)[:3]
    found = []
    for rank, (name, code) in enumerate({**place.colors, "skin": place.colors.get("skin", skin)}.items()):
        tones = _FIVE if rich or rank == 0 else _FOUR if rank == 1 else _THREE
        found.append(({name + tone: color for tone, color in _ramp(code, place, tones).items()}, _WEIGHTS[min(rank, len(_WEIGHTS) - 1)]))
    return found


def _board(ramps: Ramps) -> tuple[list[RGBA], int]:
    """Ramps side by side, as a picture would show them, so what shares colors for sprites also shares them here."""
    lines = [[color for color in names.values() for _ in range(size)] for names, size in ramps]
    width = max(map(len, lines)) + 1
    return [color for line in lines for color in line + [(0, 0, 0, 0)] * (width - len(line))], width


def _held(place: Place, ramps: Ramps) -> Ramps:
    """What a palette never gives away, however short it is: its ends, the main color and the accent. The most used color survives."""
    names = {name: color for ramp, _ in ramps for name, color in ramp.items()}
    main, _, accent = list(place.colors)[:3]
    return ramps + [({name: names[name]}, _ALWAYS) for name in ("ink", "cream", main, accent)] + [({"shadow": names["shadow"]}, _ALWAYS // 2)]


def _without_twins(ramps: Ramps) -> Ramps:
    same = shared_colors({color: size for names, size in ramps for color in names.values()}, TWIN)
    return [({name: same.get(color, color) for name, color in names.items()}, size) for names, size in ramps]


def design(place: Place, colors: int = COLORS) -> dict[str, RGBA]:
    """Named colors for everything that a game draws in that place: its own materials first. Many names share one of the ``colors``.

    There may be fewer than asked, because no color is spent on a tone that nobody can tell from another.
    """
    if not FEW <= colors <= MANY:
        raise ValueError(f"A palette of this command has {FEW} to {MANY} colors, not {colors}")
    ramps = _without_twins(_held(place, _ends(place) + _materials(place, colors >= _RICH)))
    same = share_colors([_board(ramps)], colors)
    found = {name: same[color] for names, _ in ramps for name, color in names.items()}
    others = [({name + tone: color for tone, color in _ramp(place.colors.get(name, code), place, _THREE).items() if name + tone not in found}, 4) for name, code in COMMON.items()]
    others = [(names, size) for names, size in others if names]
    table = repaint_map([_board(others)], list(found.values()))
    return {**found, **{name: table[color] for names, _ in others for name, color in names.items()}}


def own_colors(place: Place, names: Mapping[str, RGBA]) -> dict[str, RGBA]:
    """The part of a design that belongs to the place, without the names that borrow a color."""
    return {name: color for name, color in names.items() if name.partition("_")[0] in {*place.colors, "ink", "shadow", "cream", "skin"}}
