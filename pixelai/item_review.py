"""What a drawing needs to be a recipe of the library. ``pixelai items save`` and the tests ask the same questions.

A recipe is copied by everybody who asks for that item, so the answer is no until nothing is left to repair.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from functools import lru_cache
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from typing import Any

from pixelai.canvas import Canvas
from pixelai.critique import critique
from pixelai.item_elements import Charge, enchant_item
from pixelai.item_library import SMALL, item_spec, on_trial, recipe_at, recipes
from pixelai.item_parts import UNNAMED, part_keys, words_for
from pixelai.likeness import SAME, difference, glance
from pixelai.runner import run_frames
from pixelai.sizing import SPRITE_SIZES
from pixelai.tone_rows import check_rows

Recipe = dict[str, Any]

ROOM = 14  # widest and tallest drawing at 16: the border takes the last pixel on every side
ELEMENTS = ("fire", "holy", "shadow")  # a ramp that glows, one that is nearly white and one that is nearly black
_BY_ELEMENT = {"near_tones", "value_range"}  # the tones of an element answer for these, and not the drawing
_PROBE = "#00c8ff"  # a color that no recipe has
_NAME = re.compile(r"[a-z][a-z0-9]*(_[a-z0-9]+)*")


def problems(recipe: Recipe) -> list[str]:
    """What keeps a recipe out of the library, each line with its repair. An empty list lets it in."""
    with on_trial(recipe):
        found = [*_fields(recipe), *_names(recipe)]
        if found:
            return found  # a recipe that cannot be read has no picture to look at
        seen: set[str] = set()
        for size in SPRITE_SIZES:
            found += _look(recipe, size, seen)
        return found + [f"keep names {one!r}, but the critique says nothing of it: leave it out" for one in recipe.get("keep", {}) if one not in seen]


def nearest(recipe: Recipe, size: int, count: int = 3) -> list[tuple[float, str]]:
    """The items of the library that look most like this one, closest first."""
    with on_trial(recipe):
        look = glance(_drawn(recipe["name"], size))
        return sorted((round(difference(look, _glance_of(name, size)), 3), name) for name in recipes() if name != recipe["name"])[:count]


def _drawn(name: str, size: int, **colors: Any) -> Canvas:
    """The plain item, with some of its colors changed."""
    spec = item_spec(name, [], size, outline="ink")[0]
    spec["ops"][0]["colors"].update(colors)
    return run_frames(spec)[0][0]


@lru_cache(maxsize=None)
def _glance_of(name: str, size: int) -> tuple:
    return glance(_drawn(name, size))


def _keys(value: str | Iterable[str] | None) -> list[str]:
    return [value] if isinstance(value, str) else list(value or ())


def _fields(recipe: Recipe) -> Iterator[str]:
    """Is there a drawing for each size, and can a request name what it is made of?"""
    if not recipe.get("parts"):
        yield "It has no drawing at 32: make it with shaded_parts"
    if not recipe.get("small", {}).get("rows"):
        yield "It has no drawing at 16: type it with tone_rows"
    if not recipe.get("parts") or not recipe.get("small", {}).get("rows"):
        return
    for size in SPRITE_SIZES:
        drawing, colors = recipe_at(recipe["name"], size), recipe_at(recipe["name"], size)["colors"]
        for field in ("color_key", "material_key"):
            if drawing[field] not in colors:
                yield f"{field} is {drawing[field]!r}, and the colors at {size} are {', '.join(colors)}"
        if "charge" in recipe and not set(_keys(recipe["charge"])) & set(colors):
            yield f"charge is {', '.join(_keys(recipe['charge']))}, and the colors at {size} are {', '.join(colors)}"
        for key in colors:
            if not words_for(key) and key not in UNNAMED | {drawing["color_key"], drawing["material_key"]}:
                yield (f"No request can name the color {key!r} at {size}. Give it one of the names that have words ({', '.join(part_keys())}), "
                       "or write its words in _PARTS of pixelai/item_parts.py")


def _names(recipe: Recipe) -> Iterator[str]:
    """Do its words ask for it, and for nothing else?"""
    name, words = recipe["name"], recipe["aliases"]
    if not _NAME.fullmatch(name) or not all(_NAME.fullmatch(word) for word in words):
        yield "Names are plain lower case words, without accents, joined by '_'"
        return
    if name not in words or len(set(words)) < 2:
        yield "Give it names in English and in Spanish: --words"
    taken = {word: other for other, one in recipes().items() if other != name for word in one["aliases"]}
    for word in words:
        if word in taken:
            yield f"{word!r} asks for {taken[word]} already: choose another name, or take it out of the aliases of library/items/{taken[word]}.json if it belongs here"
        elif not _leads(word, name):
            yield f"pixelai new \"{word.replace('_', ' ')}\" draws another thing, or leaves a word out: choose another name for it"


def _leads(word: str, name: str) -> bool:
    """Whether a request with this word gets this recipe."""
    from pixelai.sprite_cli import new_sprite  # it reads every library, this one too

    with TemporaryDirectory(prefix="pixelai-word-") as folder:
        made = new_sprite(word.replace("_", " "), Path(folder) / "it")
    return made.get("recipe") == name and "warnings" not in made


def _look(recipe: Recipe, size: int, seen: set[str]) -> Iterator[str]:
    """Is the picture clean, does every color show, and can it be told from the other items? Adds to ``seen`` what the critique names."""
    name, keep = recipe["name"], recipe.get("keep", {})
    drawing = recipe_at(name, size)
    if size <= SMALL:
        check_rows({"rows": drawing["rows"], "colors": drawing["colors"], "tones": drawing["tones"]}, ROOM, ROOM)
    plain = _drawn(name, size)
    yield from (f"At {size}: {warning}" for warning in plain.warnings)
    issues = _issues(plain)
    seen.update(measure for measure, _ in issues)
    yield from (f"At {size}, {measure}: {told}" for measure, told in issues if measure not in keep)
    for key in drawing["colors"]:
        if _drawn(name, size, **{key: _PROBE}).pixels == plain.pixels:
            yield f"At {size} no pixel shows the color {key!r}: draw it or delete it"
    look = glance(plain)
    for other in recipes():
        apart = difference(look, _glance_of(other, size)) if other != name else 1.0
        if apart <= SAME:
            yield f"At {size} it looks like {other} ({apart:.3f}; it needs more than {SAME}). Change the silhouette first, then the main color"
    grip = next((one["grip"] for one in plain.attachments if "grip" in one), None)
    if grip and not (0 <= grip[0] < size and 0 <= grip[1] < size and plain.get_pixel(*grip)[3]):
        yield f"At {size} the grip {grip} is not on the item: a hand would hold the air"
    if "charge" in recipe:
        yield from _charged(recipe, size)


def _issues(canvas: Canvas) -> list[tuple[str, str]]:
    found = critique(canvas)
    if found is None:
        return [("size", "it is too small to be seen. Draw it from 10 to 14 pixels long")]
    return [(one["measure"], f"{one['problem']} {one['fix']}") for one in found["issues"]]


def _charged(recipe: Recipe, size: int) -> Iterator[str]:
    """The item under an element, judged without the flames that would hide a bad drawing."""
    for element in ELEMENTS:
        spec = item_spec(recipe["name"], [], size, outline="ink")[0]
        enchant_item(spec, Charge(element), recipe)
        bare = run_frames({key: value for key, value in spec.items() if key not in ("fx", "frame_count")})[0][0]
        for measure, told in _issues(bare):
            if measure not in _BY_ELEMENT | set(recipe.get("keep", {})):
                yield f"At {size}, with {element}, {measure}: {told}"
