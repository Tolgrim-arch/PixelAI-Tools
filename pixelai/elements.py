"""The elements that effects and items share: fire, ice, venom and the rest, with their flat ramps and how each one clings to an item."""

from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
import json
from typing import Any

from pixelai.color import parse_color
from pixelai.resources import library_root
from pixelai.tone_ramp import COOL_HUE, WARM_HUE, _tinted, to_oklch

NOT_RAMPS = ("words", "on_items", "clings")  # what a theme says besides its colors


@lru_cache(maxsize=1)
def shelf() -> dict[str, Any]:
    return json.loads((library_root() / "effects" / "themes.json").read_text(encoding="utf-8"))


def themes() -> tuple[str, ...]:
    return tuple(shelf()["themes"])


def ramps_of(theme: str) -> dict[str, list[str]]:
    """The color ramps of an element, dark to light."""
    if theme not in shelf()["themes"]:
        raise ValueError(f"effect theme {theme!r} is unknown; choose from {', '.join(shelf()['themes'])}, or give colors")
    return deepcopy({**shelf()["extras"], **{name: colors for name, colors in shelf()["themes"][theme].items() if name not in NOT_RAMPS}})


def body_ramp(theme: str, color: str | None = None) -> list[str]:
    """The five tones of an item that is made of an element, or of an element in another color, such as blue fire."""
    ramps = ramps_from(color) if color else ramps_of(theme)
    return ramps.get("body", ramps["glow"])


def clings_of(theme: str, closed: bool = False) -> list[dict[str, Any]]:
    """How an element shows on an item: its ways to move, with their typed shapes. ``closed`` is for matter behind glass."""
    ramps_of(theme)  # says which elements there are
    ways = shelf()["closed"] if closed else shelf()["themes"][theme]["clings"]
    return [{**one, "shapes": shelf()["shapes"][one["shapes"]]} if "shapes" in one else dict(one) for one in ways]


def ramps_from(color: str) -> dict[str, list[str]]:
    """Ramps around one color: "blue fire". The hot end turns to warm, the cold end to violet. Black and white move the whole ramp."""
    asked, chroma, hue = to_oklch(parse_color(color))
    chroma = min(max(chroma, 0.0), 0.2)
    energy, rest = ((0.17, 0.25, 0.36, 0.6, 0.95), (0.2, 0.28, 0.37, 0.48)) if asked < 0.42 else (
        (0.5, 0.67, 0.83, 0.94, 0.99), (0.55, 0.7, 0.84, 0.95)) if asked > 0.84 else ((0.31, 0.48, 0.68, 0.87, 0.985), (0.33, 0.47, 0.63, 0.8))

    def tone(light, share, target, turn):
        return "#%02x%02x%02x" % _tinted(light, chroma * share, hue, target, turn)[:3]

    turns = ((0.62, COOL_HUE, 30), (0.95, COOL_HUE, 16), (1.0, None, 0), (0.6, WARM_HUE, 14), (0.12, WARM_HUE, 24))
    return deepcopy({**shelf()["extras"], "glow": [tone(light, *turn) for light, turn in zip(energy, turns)],
                     "smoke": [tone(light, 0.3, COOL_HUE, 14) for light in rest]})


# ---------------------------------------------------------------- what a potion, an orb or a gem holds


def _by_word(**groups: str) -> dict[str, str]:
    return {word: name for name, words in groups.items() for word in words.split()}


RESOURCES = {"health": "#c8262c", "mana": "#2c62d0", "stamina": "#3fa648", "xp": "#e0a52a"}  # the bars of an interface
RESOURCE_WORDS = _by_word(
    health="health vida vidas salud hp life", mana="mana mp magia energia energy", stamina="stamina aguante resistencia vigor",
    xp="xp exp experiencia experience")
POWERS = {**RESOURCES, "speed": "#4fb4dc", "strength": "#a8412c", "luck": "#8fbf3a", "invisibility": "#c9cede", "sleep": "#6a5ac0"}
POWER_WORDS = {**RESOURCE_WORDS, **_by_word(
    health="heal healing cura curacion curativa curativo sanacion regeneration regeneracion", stamina="endurance", speed="speed velocidad rapidez haste agility agilidad",
    strength="strength fuerza power poder rage furia might", luck="luck suerte fortune fortuna", invisibility="invisibility invisibilidad invisible",
    sleep="sleep sueno dormir dream")}
