"""Editable inventory-item recipes and the words that select and color them."""

from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
import json

from pixelai.color import COMMON_COLORS
from pixelai.color_economy import SPRITE_COLORS
from pixelai.material_shading import ALIASES as MATERIAL_ALIASES, MATERIALS
from pixelai.resources import library_root

SMALL = 16  # up to this size items are typed pixel by pixel; shapes only round to lumps

GEM_COLORS = {
    "#d2374f": "ruby rubi", "#35a37c": "emerald esmeralda", "#2f62c9": "sapphire zafiro",
    "#8d55c4": "amethyst amatista", "#e59a2f": "topaz topacio amber ambar", "#8fdcec": "diamond diamante",
}
MATERIAL_COLORS = {
    "#dfa23a": "gold golden oro dorado dorada", "#c3cbd6": "silver plata plateado plateada",
    "#a3adba": "steel acero", "#8a93a2": "iron hierro", "#b8693d": "copper cobre", "#a87a3c": "bronze bronce",
    "#94603a": "wood wooden madera", "#9a5b38": "leather cuero", "#8d8b93": "stone piedra", "#4b4660": "obsidian obsidiana",
    "#e6dcc3": "bone hueso", "#7cc4ee": "crystal cristal ice hielo", "#a9cfdc": "glass vidrio",
}
MATERIAL_SAMPLES = {  # a mid tone that suits each material
    "metal": "#8f9bb0", "glass": "#a9cfdc", "liquid": "#cf2f48", "gem": "#2f7fd8", "crystal": "#8d4fd0", "wood": "#a5683a",
    "stone": "#85838f", "leather": "#8a4b34", "cloth": "#3f56b8", "paper": "#ecd0a0", "fruit": "#cf2a34", "baked": "#c47a34",
    "meat": "#c05a2c", "bone": "#eedcc0",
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
# What each of those words is made of, so "wooden shield" gets grain and not only a brown color.
SURFACE_WORDS = {word: MATERIAL_ALIASES.get(names[0], names[0]) for names in map(str.split, MATERIAL_COLORS.values())
                 for word in names if MATERIAL_ALIASES.get(names[0], names[0]) in MATERIALS}
# Words that name a substance: "stone" alone asks for a rock, "stone golem" does not.
SUBSTANCES = {*MATERIAL_WORDS, *_by_word(GEM_COLORS), *"rock roca quartz cuarzo lava magma coal carbon ore".split()}
SPANISH_SUBSTANCES = SUBSTANCES & set("""rubi esmeralda zafiro amatista topacio ambar diamante oro dorado dorada plata plateado plateada acero hierro cobre
bronce madera cuero piedra obsidiana hueso cristal hielo vidrio roca cuarzo lava magma carbon""".split())  # they lead: "piedra musgosa" is a stone, "stone altar" is not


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
    if size <= SMALL and "small" in recipe:
        recipe = _small(recipe)
    used = set()
    subject = set(recipe["aliases"])
    for table, key in ((MATERIAL_WORDS, "material_key"), (COLOR_WORDS, "color_key")):
        # "ruby" names the gem and its color at once, so subject words may still color.
        word = next((w for w in words if w in table and (key == "color_key" or w not in subject)), None)
        if word:
            recipe["colors"][recipe[key]] = table[word]
            used.add(word)
            surface = SURFACE_WORDS.get(word) if key == "material_key" else None
            for part in recipe["parts"] if surface else ():
                if part.get("color") == recipe[key] and "material" in part:
                    part["material"] = surface
    if "rows" in recipe:
        op = {"op": "tone_rows", "light": light, "colors": recipe["colors"], "tones": recipe["tones"], "rows": recipe["rows"]}
        if "grip" in recipe:
            op["grip"] = recipe["grip"]
        return _spec(op, size, palette, outline), [w for w in words if w not in used | subject]
    op = {"op": "shaded_parts", "size": size, "angle": recipe["angle"] if angle is None else angle,
          "light": light, "colors": recipe["colors"], "parts": recipe["parts"]}
    if "grip" in recipe:
        op["grip"] = recipe["grip"]
    return _spec(op, size, palette, outline), [w for w in words if w not in used | subject]


def _small(recipe):
    """The 16px drawing of a recipe: its own pixels, not the 32px design made smaller."""
    small = recipe["small"]
    colors = {name: {**recipe["colors"], **small.get("colors", {})}[name] for name in small["tones"]}
    keys = {key: small.get(key, recipe[key]) for key in ("color_key", "material_key")}  # the two drawings may name their colors apart
    keys = {key: name if name in colors else next(iter(colors)) for key, name in keys.items()}
    recipe.pop("grip", None)  # given on the 32 grid
    return {**recipe, **small, **keys, "colors": colors, "parts": []}


def material_spec(name, size, form="round", *, outline="neutral", light="warm"):
    """One solid of a material, to compare how each of them takes the light."""
    shape = ({"shape": "prism", "points": [[3, 13], [19, 17], [19, 30], [3, 25]], "depth": [10, -9]} if form == "prism"
             else {"shape": "ellipse", "cx": 16, "cy": 16, "rx": 14, "ry": 14, "form": form})
    op = {"op": "shaded_parts", "size": size, "light": light, "colors": {"main": MATERIAL_SAMPLES[name]},
          "parts": [{**shape, "color": "main", "material": name}]}
    return _spec(op, size, "cozy24", outline)


def blank_spec(size, *, palette="cozy24", outline="neutral", light="warm", angle=None):
    if size <= SMALL:
        side = size - 2  # the border needs the last pixel on every side
        op = {"op": "tone_rows", "light": light, "colors": {"main": "#a9713f", "trim": "#8f9bb0"},
              "rows": ["." * side] * side}
        return _spec(op, size, palette, outline)
    op = {"op": "shaded_parts", "size": size, "angle": angle or 0, "light": light,
          "colors": {"main": "#a9713f"}, "parts": []}
    return _spec(op, size, palette, outline)


def _spec(op, size, palette, outline):
    return {"width": size, "height": size, "fresh": True, "palette": palette,
            "style": "ext_outline", "outline": outline, "auto_pad": False, "color_limit": SPRITE_COLORS, "ops": [op]}


def format_spec(spec):
    """Pretty JSON with one part, one ramp and one fx per line, so an agent can read and edit it cheaply."""
    shallow, lines = deepcopy(spec), []

    def keep(value):
        lines.append(json.dumps(value, ensure_ascii=False))
        return f"@line{len(lines) - 1}@"

    for op in shallow["ops"]:
        if "parts" in op:
            op["parts"] = [keep(part) for part in op["parts"]]
        if isinstance(op.get("colors"), dict):
            op["colors"] = {name: keep(color) if isinstance(color, list) else color for name, color in op["colors"].items()}
    if "fx" in shallow:
        shallow["fx"] = [keep(one) for one in shallow["fx"]]
    text = json.dumps(shallow, indent=2, ensure_ascii=False)
    for index, line in enumerate(lines):
        text = text.replace(f'"@line{index}@"', line)
    return text + "\n"
