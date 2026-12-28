"""What a thing without a drawing has to show, so that nobody starts from an empty canvas.

Each idea of ``library/ideas.json`` says in one sentence what a player must see at 16 pixels, and often names the recipe that is
closest in shape. An idea is not a drawing: ``pixelai check`` refuses it while it is still that recipe in other colors, and
``pixelai items save`` takes it off the list once it has a recipe of its own.
"""

from __future__ import annotations

from collections.abc import Collection
from functools import lru_cache
import json
from typing import Any

from pixelai.item_library import SMALL, blank_spec, names_by_word, on_trial, recipe_at, recipe_of
from pixelai.item_request import requested_spec
from pixelai.resources import library_root
from pixelai.subject import match_subject

Idea = dict[str, Any]
Spec = dict[str, Any]

SAME_DRAWING = 0.75  # share of letters or parts in common from which a drawing is still the one it started from
_PAINT = {"color", "cap", "vein", "material"}  # fields of a part that change its looks and not its shape


@lru_cache(maxsize=1)
def _shelf() -> dict[str, dict[str, Idea]]:
    """kind -> name -> idea, as in the file."""
    return json.loads((library_root() / "ideas.json").read_text(encoding="utf-8"))


def ideas() -> dict[str, Idea]:
    """Every idea by its name. What has a recipe is no idea any more."""
    drawn = names_by_word()
    return {name: {"kind": kind, **idea} for kind, group in _shelf().items() for name, idea in group.items() if name not in drawn}


def ideas_by_word() -> dict[str, str]:
    return {word: name for name, idea in ideas().items() for word in (name, *idea["words"])}


def idea_in(text: str) -> tuple[str, Idea] | None:
    """The idea that a request is about, unless the library draws that thing already."""
    known = {**ideas_by_word(), **names_by_word()}
    name = known.get(match_subject(text, known) or "")
    return (name, ideas()[name]) if name in ideas() else None


def _recolored(name: str, idea: Idea) -> dict[str, Any]:
    """The recipe that is closest in shape, with the colors and the names of the idea."""
    recipe = recipe_of(idea["start"])
    recipe.update(name=name, aliases=[name, *idea["words"]])
    for key, color in idea.get("colors", {}).items():
        if key in recipe["colors"]:
            recipe["colors"][key] = color
        if key in recipe["small"]["tones"]:
            recipe["small"].setdefault("colors", {})[key] = color
    return recipe


def idea_spec(name: str, request: str, named: Collection[str], size: int, **look: Any) -> tuple[Spec, list[str]]:
    """Where to start drawing an idea, and the words of the request that the start does not show."""
    idea = ideas()[name]
    if "start" not in idea:
        return {"subject": name, **blank_spec(size, **look)}, []
    recipe = _recolored(name, idea)
    with on_trial(recipe):
        spec, ignored = requested_spec(name, request, named, size, **look)
    return {"subject": name, **spec}, ignored


def _marks(drawing: dict[str, Any]) -> set:
    """What makes the shape of an op or of a recipe, whatever its colors: letters in their place, or parts."""
    if drawing.get("rows"):
        return {(x, y, letter) for y, row in enumerate(drawing["rows"]) for x, letter in enumerate(row) if letter not in ". "}
    return {json.dumps({field: value for field, value in part.items() if field not in _PAINT}, sort_keys=True) for part in drawing.get("parts") or ()}


def _in_common(drawing: dict[str, Any], start: dict[str, Any]) -> float:
    now, before = _marks(drawing), _marks(start)
    if drawing.get("rows"):  # two letters in one place are one place that changed
        return len(now & before) / max(1, len({mark[:2] for mark in now | before}))
    return len(now & before) / max(1, len(now | before))


def names_it(spec: Spec) -> str | None:
    """What a player has to see in the drawing of an idea."""
    idea = ideas().get(str(spec.get("subject")))
    return idea["tell"] if idea else None


def still_the_start(spec: Spec) -> dict[str, str] | None:
    """An issue for ``check`` while an idea is the old recipe in other colors."""
    idea = ideas().get(str(spec.get("subject")), {})
    op = next((op for op in spec.get("ops", []) if isinstance(op, dict) and (op.get("rows") or op.get("parts"))), None)
    if "start" not in idea or op is None:
        return None
    share = _in_common(op, recipe_at(idea["start"], SMALL if op.get("rows") else SMALL * 2))
    if share < SAME_DRAWING:
        return None
    return {"measure": "still_the_start", "problem": f"{share:.0%} of it is still the {idea['start']} it started from.",
            "fix": "Redraw it, outline first, until a player sees at 1x what names_it says. Other colors do not make another thing."}


def format_ideas(shelf: dict[str, dict[str, Idea]]) -> str:
    """One idea per line, so that two agents who draw two things change two lines."""
    groups = (f'  "{kind}": {{\n' + ",\n".join(f"    {json.dumps(name)}: {json.dumps(idea, ensure_ascii=False)}" for name, idea in group.items()) + "\n  }"
              for kind, group in shelf.items() if group)
    return "{\n" + ",\n".join(groups) + "\n}\n"


def take_off(name: str) -> None:
    """Forget an idea that has a recipe now."""
    if not any(name in group for group in _shelf().values()):
        return
    left = {kind: {other: idea for other, idea in group.items() if other != name} for kind, group in _shelf().items()}
    (library_root() / "ideas.json").write_text(format_ideas(left), encoding="utf-8")
    _shelf.cache_clear()
