"""Editable inventory-item recipes and the words that select and color them."""

from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from functools import lru_cache
import json

from pixelai.color import COMMON_COLORS, parse_color, rgba_to_hex
from pixelai.color_economy import SPRITE_COLORS
from pixelai.elements import body_ramp
from pixelai.material_shading import ALIASES as MATERIAL_ALIASES, MATERIALS
from pixelai.resources import library_root
from pixelai.tone_ramp import _from_oklch, to_oklch

SMALL = 16  # up to this size items are typed pixel by pixel; shapes only round to lumps

GEM_COLORS = {
    "#d2374f": "ruby rubi", "#35a37c": "emerald esmeralda", "#2f62c9": "sapphire zafiro",
    "#8d55c4": "amethyst amatista", "#e59a2f": "topaz topacio amber ambar", "#8fdcec": "diamond diamante",
}
MATERIAL_COLORS = {
    "#dfa23a": "gold golden oro dorado dorada", "#c3cbd6": "silver plata plateado plateada",
    "#a3adba": "steel acero metal", "#8a93a2": "iron hierro", "#b8693d": "copper cobre", "#a87a3c": "bronze bronce",
    "#94603a": "wood wooden madera", "#9a5b38": "leather cuero", "#8d8b93": "stone piedra", "#4b4660": "obsidian obsidiana",
    "#e6dcc3": "bone hueso", "#7cc4ee": "crystal cristal ice hielo", "#a9cfdc": "glass vidrio", "#d8b25a": "straw paja thatch",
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
MORE_COLORS = {  # English names, then Spanish ones
    "#a3243b": ("crimson burgundy maroon", "carmesi granate burdeos"), "#c8322e": ("scarlet", "escarlata"), "#c2408c": ("magenta fuchsia", "fucsia"),
    "#a98ad0": ("lilac lavender", "lila lavanda"), "#4a45a8": ("indigo", "anil"), "#7d4bb0": ("violet", ""), "#2c3f7c": ("navy", ""), "#2f8f8a": ("teal", ""),
    "#3dbfb4": ("turquoise", ""), "#7a8a3a": ("olive", "oliva"), "#9bcf3c": ("lime", "lima"), "#eadfc4": ("ivory cream beige", "marfil crema"),
    "#b39a68": ("khaki", "caqui"),
}


def _by_word(table):
    return {word: color for color, words in table.items() for word in words.split()}


COLOR_WORDS = {
    **{name: "#" + value for name, value in COMMON_COLORS.items()},
    **{word: "#" + COMMON_COLORS[name] for word, name in _by_word(SPANISH_COLORS).items()},
    **{word: color for color, names in MORE_COLORS.items() for word in " ".join(names).split()},
    # Pure white or black leaves no room for highlights or shadows.
    **dict.fromkeys(("white", "blanco", "blanca"), "#d9d6d2"), **dict.fromkeys(("black", "negro", "negra"), "#3d3a4b"),
    **_by_word(GEM_COLORS),
}
MATERIAL_WORDS = _by_word(MATERIAL_COLORS)
SUBSTANCE_OF = {word: names.split()[0] for names in MATERIAL_COLORS.values() for word in names.split()}
# What each of those words is made of, so "wooden shield" gets grain and not only a brown color.
SURFACE_WORDS = {word: MATERIAL_ALIASES.get(names[0], names[0]) for names in map(str.split, MATERIAL_COLORS.values())
                 for word in names if MATERIAL_ALIASES.get(names[0], names[0]) in MATERIALS}
# Words that name a substance: "stone" alone asks for a rock, "stone golem" does not.
SUBSTANCES = {*MATERIAL_WORDS, *_by_word(GEM_COLORS), *"rock roca quartz cuarzo lava magma coal carbon ore".split()}
SPANISH_SUBSTANCES = SUBSTANCES & set("""rubi esmeralda zafiro amatista topacio ambar diamante oro dorado dorada plata plateado plateada acero hierro cobre
bronce madera cuero piedra obsidiana hueso cristal hielo vidrio roca cuarzo lava magma carbon""".split())  # they lead: "piedra musgosa" is a stone, "stone altar" is not
SPANISH_PAINTS = {*_by_word(SPANISH_COLORS), *(word for _, spanish in MORE_COLORS.values() for word in spanish.split()), *SPANISH_SUBSTANCES}
# How much a word beside a color moves its lightness. The last ones only say which blue or which red it is: "electric blue", "rojo sangre".
SHADES = {**dict.fromkeys("dark deep oscuro oscura".split(), -0.13), **dict.fromkeys("light pale claro clara palido palida".split(), 0.12)}
COLOR_SHADES = {**SHADES, **dict.fromkeys("marino marina blood sangre".split(), -0.12), **dict.fromkeys("sky cielo ice hielo".split(), 0.1),
                **dict.fromkeys("electric electrico fire fuego sea leaf hoja bright brillante".split(), 0.0)}


@lru_cache(maxsize=1)
def _library():
    return {recipe["name"]: recipe for recipe in (
        json.loads(path.read_text(encoding="utf-8")) for path in sorted((library_root() / "items").glob("*.json")))}


def recipes():
    return deepcopy(_library())


def recipe_of(name):
    """One recipe, free to change."""
    return deepcopy(_library()[name])


@contextmanager
def on_trial(recipe):
    """The library as it would be with this recipe in it, until the block ends."""
    shelf, name = _library(), recipe["name"]
    before = shelf.get(name)
    shelf[name] = recipe
    try:
        yield
    finally:
        if before is None:
            del shelf[name]
        else:
            shelf[name] = before


def names_by_word():
    return {alias: name for name, recipe in _library().items() for alias in recipe["aliases"]}


def recipe_at(name, size):
    """A recipe as it is drawn at a size: up to 16 pixels it has its own rows and fewer colors."""
    recipe = recipe_of(name)
    return _small(recipe) if size <= SMALL and "small" in recipe else recipe


def shaded_by(words, k):
    """The place of the color that word ``k`` makes darker, lighter or more exact, or None: "azul marino", "electric blue", "dark steel"."""
    paints = COLOR_WORDS.keys() | (MATERIAL_WORDS.keys() if words[k] in SHADES else set())
    if words[k] not in COLOR_SHADES:
        return None
    if k and words[k - 1] in paints and words[k - 1] in SPANISH_PAINTS:
        return k - 1
    return k + 1 if k + 1 < len(words) and words[k + 1] in paints - SPANISH_PAINTS else None


def color_at(words, k):
    """The color that word ``k`` names, and the words that say it: "azul oscuro" is a darker blue."""
    color = COLOR_WORDS.get(words[k]) or MATERIAL_WORDS[words[k]]
    beside = [i for i in (k - 1, k + 1) if 0 <= i < len(words) and shaded_by(words, i) == k]
    step = sum(COLOR_SHADES[words[i]] for i in beside)
    if step:
        lightness, chroma, hue = to_oklch(parse_color(color))
        color = rgba_to_hex(_from_oklch(max(0.24, min(0.94, lightness + step)), chroma * (0.95 if step < 0 else 0.85), hue))
    return color, {words[k], *(words[i] for i in beside)}


def _dyes(words, tint, stuff):
    """Whether a color says which wood or which iron it is: "madera blanca", "black iron". Gold and silver are colors already."""
    if stuff is None or words[tint] in _by_word(GEM_COLORS) or SUBSTANCE_OF[words[stuff]] in ("gold", "silver", "copper", "bronze"):
        return False
    return tint - stuff == (1 if words[stuff] in SPANISH_PAINTS else -1)


def paint_key(drawing, key, color, surface=None):
    """Give a color of a recipe or of an op another value, and its parts another material. A flame that turns blue still glows."""
    glows = isinstance(drawing["colors"].get(key), list) and isinstance(color, str)
    drawing["colors"][key] = body_ramp("fire", color) if glows else color
    for part in drawing.get("parts", ()) if surface else ():
        if part.get("color") == key and "material" in part:
            part["material"] = surface


def item_spec(name, words, size, *, palette="cozy24", outline="neutral", light="warm", angle=None):
    """Expand a recipe into an editable spec, applying color and material words from the request."""
    recipe = recipe_at(name, size)
    used, subject = set(), set(recipe["aliases"])
    stuff = next((k for k, word in enumerate(words) if word in MATERIAL_WORDS and word not in subject), None)
    tint = next((k for k, word in enumerate(words) if word in COLOR_WORDS), None)  # "ruby" names the gem and its color at once
    clear = stuff is not None and SUBSTANCE_OF[words[stuff]] in ("crystal", "glass") and recipe["color_key"] in ("stone", "orb", "glass")
    body = recipe["color_key" if clear else "material_key"]  # a crystal staff has a crystal orb
    if stuff is not None:
        color, said = color_at(words, stuff)
        used |= said
        paint_key(recipe, body, color, SURFACE_WORDS.get(words[stuff]))
    if tint is not None:
        color, said = color_at(words, tint)
        used |= said
        paint_key(recipe, body if _dyes(words, tint, stuff) else recipe["color_key"], color)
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
    recipe.pop("grip", None)  # given on the 32 grid
    return {**recipe, **small, "colors": colors, "parts": []}  # small may have its own color_key: a glass mug shows the drink, a wooden one does not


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
    """Pretty JSON with one part, one ramp, one list of acts and one fx per line, so an agent can read and edit it cheaply."""
    shallow, lines = deepcopy(spec), []

    def keep(value):
        lines.append(json.dumps(value, ensure_ascii=False))
        return f"@line{len(lines) - 1}@"

    for op in shallow["ops"]:
        for field in ("parts", "profile"):
            if isinstance(op.get(field), list):
                op[field] = [keep(part) for part in op[field]]
        for field in ("act", "views", "auto"):
            if field in op:
                op[field] = keep(op[field])
        if isinstance(op.get("colors"), dict):
            op["colors"] = {name: keep(color) if isinstance(color, list) else color for name, color in op["colors"].items()}
    if "fx" in shallow:
        shallow["fx"] = [keep(one) for one in shallow["fx"]]
    text = json.dumps(shallow, indent=2, ensure_ascii=False)
    for index, line in enumerate(lines):
        text = text.replace(f'"@line{index}@"', line)
    return text + "\n"
