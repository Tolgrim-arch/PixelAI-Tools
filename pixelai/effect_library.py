"""Effect recipes, the elements that color them, and the words that choose both."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from functools import lru_cache
import json
from typing import Any

from pixelai.elements import ramps_from, ramps_of, shelf
from pixelai.item_library import COLOR_WORDS, names_by_word
from pixelai.resources import library_root

START = "spell"  # it gathers, bursts and fades: a start for an effect that no recipe names
_TRIGGERS = set("efecto efectos effect effects vfx fx".split())
_OF, _WITH = {"de", "del", "of"}, {"con", "with"}
_SMALL_TALK = _TRIGGERS | _OF | _WITH | set("""animacion animation animated animado animada loop bucle pixel art pixelart sprite spritesheet icon icono item juego game color
for para y and a an the un una unos unas el la los las lo al en in on over sobre por by big small grande pequeno pequena gigante giant enorme huge fuerte strong rapido rapida fast lento lenta
slow suave soft""".split())


@dataclass(frozen=True)
class Request:
    """What a sentence asks for. ``exact`` is False when no recipe has that name and the recipe is only a start."""

    name: str
    theme: str | None = None
    color: str | None = None
    ignored: tuple[str, ...] = ()
    exact: bool = True


@lru_cache(maxsize=1)
def _library() -> dict[str, dict[str, Any]]:
    found = (json.loads(path.read_text(encoding="utf-8")) for path in sorted((library_root() / "effects").glob("*.json")))
    return {recipe["name"]: recipe for recipe in found if "marks" in recipe}


def recipes() -> dict[str, dict[str, Any]]:
    return deepcopy(_library())


def recipe(name: str) -> dict[str, Any]:
    if name not in _library():
        raise ValueError(f"effect name {name!r} is not a recipe; choose from {', '.join(_library())}, or give marks")
    return deepcopy(_library()[name])


# ---------------------------------------------------------------- from a sentence to a recipe


@lru_cache(maxsize=1)
def _index() -> dict[str, Any]:
    """Every word that means something, by language: Spanish puts the noun first and English puts it last."""
    library = _library().items()
    names = {tongue: {word: name for name, one in library for word in one["words"][tongue].split()} for tongue in ("en", "es")}
    phrases = {tongue: {frozenset(phrase.split()): name for name, one in library for phrase in one["phrases"][tongue]} for tongue in ("en", "es")}
    subjects = {word: name for name, one in library for word in one["effect_of"].split()}
    elements = {word: name for name, one in shelf()["themes"].items() for word in one["words"].split()}
    known = {*names["en"], *names["es"], *subjects, *elements, *shelf()["carriers"], *(word for table in phrases.values() for phrase in table for word in phrase)}
    return {"names": names, "phrases": phrases, "subjects": subjects, "elements": elements, "known": known}


def _singular(word: str) -> str:
    known = _index()["known"]
    return next((form for form in (word, word[:-1] if word.endswith("s") else word, word[:-2] if word.endswith("es") else word) if form in known), word)


def _named(groups: list[list[str]]) -> tuple[str, set[str]] | None:
    """The recipe that the head noun names, and the words that name it. ``groups`` are the words between one "of" and the next."""
    index, main = _index(), [word for group in groups for word in group]
    heads = {tongue: main[0] if len(groups) > 1 or tongue == "es" else main[-1] for tongue in ("es", "en")}
    for tongue, head in heads.items():
        for phrase, name in index["phrases"][tongue].items():
            if head in phrase and phrase <= set(main):
                return name, set(phrase)
    if len(groups[0]) > 1 and groups[0][-1] in names_by_word():  # "explosion staff" and "spell book of fire" are things, and the effect only says which
        return None
    for tongue, head in heads.items():
        name = index["names"][tongue].get(head)
        if name and not set(_library()[name].get("not_with", "").split()) & set(main):  # a "laser gun" is a gun
            return name, {head}
    return None


def _carried(main: list[str]) -> tuple[str, set[str]] | None:
    """ "Wall of fire", "magic attack": the first noun has no shape of its own, the second one does."""
    index, table = _index(), shelf()
    carrier = next((word for word in (main[0], main[-1]) if word in table["carriers"]), None)
    if carrier is None:
        return None
    rest = [word for word in main if word != carrier]
    for tongue in ("es", "en"):
        name = next((index["names"][tongue][word] for word in rest if word in index["names"][tongue]), None)
        if name:
            return name, {carrier, *(word for word in rest if index["names"][tongue].get(word) == name)}
    element = next((index["elements"][word] for word in rest if word in index["elements"]), None)
    return (table["carriers"][carrier] or table["defaults"][element], {carrier}) if element else None


def _any(main: list[str]) -> tuple[str, set[str]] | None:
    """After the word "effect" every noun counts: "efecto de espada" is the smear of a sword."""
    index = _index()
    for table in (index["names"]["es"], index["names"]["en"], index["subjects"]):
        word = next((word for word in main if word in table), None)
        if word:
            return table[word], {word}
    element = next((index["elements"][word] for word in main if word in index["elements"]), None)
    return (shelf()["defaults"][element], set()) if element else None


def asked(words: list[str]) -> bool:
    """Whether a request says that it wants an effect: "slash effect" is one, "knight slash" is a knight."""
    return bool(_TRIGGERS & set(words))


def read(words: list[str]) -> Request | None:
    """What effect a request asks for, or None when it asks for something else, such as "fire sword"."""
    stop = next((k for k, word in enumerate(words) if word in _WITH and k), len(words))
    asked = bool(_TRIGGERS & set(words[:stop]))
    groups: list[list[str]] = [[]]
    for word in words[:stop]:
        if word in _OF:
            groups.append([])
        elif word not in _SMALL_TALK and word not in COLOR_WORDS:
            groups[-1].append(_singular(word))
    groups = [group for group in groups if group]
    main = [word for group in groups for word in group]
    found = (_named(groups) or _carried(main) or (_any(main) if asked else None)) if main else None
    if found is None and not asked:
        return None
    name, used = found or (START, set())
    elements, own = _index()["elements"], _library()[name]["theme"]
    left = [word for word in words if word not in _SMALL_TALK and _singular(word) not in used]
    theme = next((elements[word] for word in map(_singular, left) if elements.get(word, own) != own), None)
    color = None if theme else next((COLOR_WORDS[word] for word in left if word in COLOR_WORDS and word not in elements), None)
    drawn = {theme or own, "arcane"}  # "magic" beside another element adds nothing to draw
    one = _library()[name]
    told = set(" ".join((*one["words"].values(), one["effect_of"])).split())
    ignored = tuple(word for word in left if elements.get(_singular(word)) not in drawn and COLOR_WORDS.get(word, "") != color and _singular(word) not in told)
    return Request(name, theme, color, ignored, found is not None)


# ---------------------------------------------------------------- from a recipe to a spec


def effect_spec(request: Request, size: int = 32) -> dict[str, Any]:
    """An editable spec of a recipe: its own marks and colors, so nothing is hidden behind a name."""
    one = recipe(request.name)
    ramps = ramps_from(request.color) if request.color else ramps_of(request.theme or one["theme"])
    marks = [{field: value for field, value in mark.items() if field != "only"} for mark in one["marks"] if mark.get("only", size) == size]
    needed = {mark.get("ramp", "glow") for mark in marks}
    count, loop = len(one["durations_ms"]), one["loop"]
    return {"width": size, "height": size, "fresh": True, "style": "lineless", "auto_pad": False,
            "animation_qa": {"profile": "vfx"}, "frame_count": count, "durations_ms": one["durations_ms"],
            "clips": {"play": {"frames": list(range(count)), "loop": loop}},
            "ops": [{"op": "effect", "size": size, "loop": loop, "frames": count,
                     "colors": {name: colors for name, colors in ramps.items() if name in needed}, "marks": marks}]}


def format_effect(spec: dict[str, Any]) -> str:
    """JSON with one mark, one ramp and one list of times per line, so that an agent edits it cheaply."""
    shallow, lines = deepcopy(spec), []

    def keep(value):
        lines.append(json.dumps(value, ensure_ascii=False))
        return f"@line{len(lines) - 1}@"

    shallow["durations_ms"] = keep(shallow["durations_ms"])
    shallow["clips"] = keep(shallow["clips"])
    for op in shallow["ops"]:
        op["colors"] = {name: keep(value) for name, value in op["colors"].items()}
        op["marks"] = [keep(value) for value in op["marks"]]
    text = json.dumps(shallow, indent=2, ensure_ascii=False)
    for index, line in enumerate(lines):
        text = text.replace(f'"@line{index}@"', line)
    return text + "\n"
