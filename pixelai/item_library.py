"""Editable inventory-item recipes and the words that select and color them."""

from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
import json

from pixelai.color import COMMON_COLORS
from pixelai.resources import library_root

GEM_COLORS = {
    "#d2374f": "ruby rubi", "#35a37c": "emerald esmeralda", "#2f62c9": "sapphire zafiro",
    "#8d55c4": "amethyst amatista", "#e59a2f": "topaz topacio amber ambar", "#8fdcec": "diamond diamante",
}
MATERIAL_COLORS = {
    "#dfa23a": "gold golden oro dorado dorada", "#c3cbd6": "silver plata plateado plateada",
    "#a3adba": "steel acero", "#8a93a2": "iron hierro", "#b8693d": "copper cobre", "#a87a3c": "bronze bronce",
    "#94603a": "wood wooden madera", "#9a5b38": "leather cuero", "#8d8b93": "stone piedra", "#4b4660": "obsidian obsidiana",
    "#e6dcc3": "bone hueso",
}
SPANISH_COLORS = {
    "white": "blanco blanca", "black": "negro negra", "red": "rojo roja", "green": "verde", "blue": "azul",
    "yellow": "amarillo amarilla", "orange": "naranja", "purple": "morado morada violeta", "pink": "rosa rosado rosada",
    "brown": "marron cafe", "gray": "gris", "cyan": "celeste turquesa",
}


def _by_word(table):
    return {word: color for color, words in table.items() for word in words.split()}


COLOR_WORDS = {
    **{name: "#" + value for name, value in COMMON_COLORS.items()},
    **{word: "#" + COMMON_COLORS[name] for word, name in _by_word(SPANISH_COLORS).items()},
    # Pure white or black leaves no room for highlights or shadows.
    **dict.fromkeys(("white", "blanco", "blanca"), "#d9d6d2"), **dict.fromkeys(("black", "negro", "negra"), "#3d3a4b"),
    **_by_word(GEM_COLORS),
}
MATERIAL_WORDS = _by_word(MATERIAL_COLORS)


@lru_cache(maxsize=1)
def _library():
    return {recipe["name"]: recipe for recipe in (
        json.loads(path.read_text(encoding="utf-8")) for path in sorted((library_root() / "items").glob("*.json")))}


def recipes():
    return deepcopy(_library())


def names_by_word():
    return {alias: name for name, recipe in _library().items() for alias in recipe["aliases"]}


def item_spec(name, words, size, *, palette="cozy24", outline="neutral", light="warm", angle=None):
    """Expand a recipe into an editable spec, applying color and material words from the request."""
    recipe = recipes()[name]
    used = set()
    subject = set(recipe["aliases"])
    for table, key in ((MATERIAL_WORDS, "material_key"), (COLOR_WORDS, "color_key")):
        # "ruby" names the gem and its color at once, so subject words may still color.
        word = next((w for w in words if w in table), None)
        if word:
            recipe["colors"][recipe[key]] = table[word]
            used.add(word)
    op = {"op": "item_parts", "size": size, "angle": recipe["angle"] if angle is None else angle,
          "light": light, "colors": recipe["colors"], "parts": recipe["parts"]}
    if "grip" in recipe:
        op["grip"] = recipe["grip"]
    return _spec(op, size, palette, outline), [w for w in words if w not in used | subject]


def blank_item_spec(size, *, palette="cozy24", outline="neutral", light="warm", angle=None):
    op = {"op": "item_parts", "size": size, "angle": angle or 0, "light": light,
          "colors": {"main": "#a9713f"}, "parts": []}
    return _spec(op, size, palette, outline)


def _spec(op, size, palette, outline):
    return {"width": size, "height": size, "fresh": True, "palette": palette,
            "style": "ext_outline", "outline": outline, "auto_pad": False, "ops": [op]}


def format_spec(spec):
    """Pretty JSON with one part per line, so an agent can read and edit it cheaply."""
    parts = [json.dumps(part, ensure_ascii=False) for op in spec["ops"] for part in op.get("parts", [])]
    shallow = deepcopy(spec)
    marker = 0
    for op in shallow["ops"]:
        if "parts" in op:
            op["parts"] = [f"@part{marker + k}@" for k in range(len(op["parts"]))]
            marker += len(op["parts"])
    text = json.dumps(shallow, indent=2, ensure_ascii=False)
    for index, part in enumerate(parts):
        text = text.replace(f'"@part{index}@"', part)
    return text + "\n"
