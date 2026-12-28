"""Turn "espada de fuego animada con mango negro" into the spec of an item: its colors, its parts, its element and its loop."""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from pixelai.item_elements import MOVING, charge_in, enchant_item
from pixelai.item_library import item_spec, recipe_at
from pixelai.item_parts import paint_parts, read_parts
from pixelai.subject import ARTICLES, JOINERS, ONE_OF, PRESENTING, words_of


def requested_spec(name: str, request: str, named: Collection[str], size: int, **look: Any) -> tuple[dict[str, Any], list[str]]:
    """The spec of a recipe as a request wants it, and the words that it cannot draw. ``named`` are the words that name the item."""
    recipe, moving = recipe_at(name, size), bool(MOVING & set(words_of(request)))
    reading = read_parts(request, recipe, named)
    charge = charge_in(reading.words, recipe, moving)
    # the "stone" of a precious stone is no material
    skip = ARTICLES | JOINERS | PRESENTING | ONE_OF | MOVING | (set(named) if len(named) > 1 else set()) | (charge.said if charge else set())
    spec, ignored = item_spec(name, [word for word in reading.words if word not in skip], size, **look)
    paint_parts(spec, reading)
    if charge:
        enchant_item(spec, charge, recipe, moving)
    if moving and "fx" not in spec:
        spec["fx"] = [{"type": "sheen_sweep"}]
    return spec, [*ignored, *reading.undrawn]
