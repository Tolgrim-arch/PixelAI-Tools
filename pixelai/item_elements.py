"""An element on an item, from the words of a request: "espada de fuego" burns, "daga venenosa" drips and a potion of mana is blue."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from pixelai.color import parse_color
from pixelai.elements import POWER_WORDS, POWERS, body_ramp, clings_of, ramps_of, shelf
from pixelai.item_library import COLOR_WORDS, MATERIAL_WORDS, SPANISH_COLORS, SPANISH_SUBSTANCES, names_by_word
from pixelai.subject import ARTICLES
from pixelai.tone_ramp import to_oklch

AIR = 3.5  # pixels around an item of 32, where its flames and sparks fit
MOVING = set("animated animado animada animados animadas animation animacion loop bucle gif moving movimiento".split())
_LINKS = {"de", "del", "of"}
_DARK = {"dark", "oscuro", "oscura"}
_SPANISH = {word for words in SPANISH_COLORS.values() for word in words.split()} | SPANISH_SUBSTANCES
_ASIDE = {"con", "with"}  # "sword with a red grip" does not ask for red fire


@dataclass(frozen=True)
class Charge:
    """What fills an item: an element, a color, or an element in a color. ``said`` are the words of the request that say it."""

    element: str | None
    color: str | None = None
    said: frozenset = frozenset()


@lru_cache(maxsize=1)
def _names() -> tuple[dict[str, str], dict[str, str]]:
    """The words that name an element beside any item, and those that need a "de" or an "of" before them."""
    table = shelf()
    loose_words = set(table["loose"].split())
    always: dict[str, str] = {}
    loose: dict[str, str] = {}
    for name, one in table["themes"].items():
        for word in one["words"].split():
            if word not in COLOR_WORDS and word not in MATERIAL_WORDS:  # an oak shield is green and a steel sword is steel
                (loose if word in loose_words else always)[word] = name
    for name, one in table["themes"].items():
        always.update(dict.fromkeys(one.get("on_items", "").split(), name))
    return always, loose


def _names_a_shade(words: list[str], k: int) -> bool:
    """ "Azul marino", "electric blue" and "dark steel" say which blue or which steel. "Fuego azul" and "blue fire" are fire."""
    if words[k] not in shelf()["shades"].split():
        return False
    paint = COLOR_WORDS.keys() | (MATERIAL_WORDS.keys() if words[k] in _DARK else set())
    before, after = words[k - 1] if k else "", words[k + 1] if k + 1 < len(words) else ""
    return before in paint and before in _SPANISH or after in paint and after not in _SPANISH


def charge_in(said: list[str], recipe: dict[str, Any], moving: bool = False) -> Charge | None:
    """What a request puts in an item, or None.

    A recipe says with ``charge`` which of its colors can hold it, and with ``element`` that it is one already: lava that moves, burns.
    """
    if "charge" not in recipe:
        return None
    always, loose = _names()
    words = [word for word in said if word not in ARTICLES]
    own = {part for alias in recipe["aliases"] for part in alias.split("_") if part in names_by_word()}  # the rock of a lava rock is no element
    elements: dict[str, str] = {}  # word of the request -> element
    for k, word in enumerate(words):
        if word in own or _names_a_shade(words, k):
            continue
        form = next((form for form in (word, word[:-1], word[:-2]) if form in always), None) if word not in always else word
        if form:
            elements[word] = always[form]
        elif word in loose and k and words[k - 1] in _LINKS:
            elements[word] = loose[word]
    if recipe.get("vessel") and not {*elements.values()} - {"arcane", "nature"}:  # "poción de vida" is health, not leaves
        power = next((word for word in words if word in POWER_WORDS), None)
        if power:
            return Charge(None, POWERS[POWER_WORDS[power]], frozenset({power, *elements}))
    if not elements and moving and "element" in recipe:
        elements = {recipe["element"]: recipe["element"]}
    if not elements:
        return None
    element = min(elements.values(), key=lambda name: name == "arcane")  # a magic sword of fire burns
    end = next((k for k, word in enumerate(words) if word in _ASIDE), len(words))
    tint = next((word for word in words[:end] if word in COLOR_WORDS and word not in elements and word not in own), None)
    if tint is None:
        return Charge(element, None, frozenset(elements))
    return Charge(element, None if _alike(COLOR_WORDS[tint], ramps_of(element)["glow"][2]) else COLOR_WORDS[tint], frozenset({*elements, tint}))


def _alike(one: str, other: str) -> bool:
    """Whether a color adds nothing to an element that has it already: red fire is fire."""
    (_, chroma, hue), (_, _, own) = (to_oklch(parse_color(color)) for color in (one, other))
    return chroma > 0.05 and abs((hue - own + 180) % 360 - 180) < 32


def enchant_item(spec: dict[str, Any], charge: Charge, recipe: dict[str, Any], moving: bool = False) -> None:
    """Put a charge in the spec of an item. The result is a still, unless the request asks for a loop."""
    op, keys = spec["ops"][0], recipe["charge"] if isinstance(recipe["charge"], list) else [recipe["charge"]]
    op["colors"].update({key: body_ramp(charge.element, charge.color) if charge.element else charge.color for key in keys if key in op["colors"]})
    if charge.element is None:
        return
    closed = recipe.get("vessel") == "closed"
    if op["op"] == "shaded_parts" and not closed:
        ways = {one["way"] for one in clings_of(charge.element)}
        up, down = bool(ways & {"climb", "rise"}), "drip" in ways
        op.update({"margin": AIR, **({"y": up - down} if up != down else {})})  # more air where the element goes
    spec["fx"] = [{"type": "enchant", "element": charge.element, **({"color": charge.color} if charge.color else {}), **({"closed": True} if closed else {})}]
    if not moving:
        spec["frame_count"] = 1
