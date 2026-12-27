"""Turn "retrato de una maga de pelo azul" or "shadow wolf enemy" into an editable face or figure spec."""

from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
import hashlib
import json
import re

from pixelai import rig_acts
from pixelai.acting import ALIVE, EVERY, MOTION_WORDS, act_words
from pixelai.color import parse_color
from pixelai.face import hair_ramp
from pixelai.item_library import SPANISH_COLORS
from pixelai.resources import library_root

PORTRAIT_WORDS = set("portrait portraits retrato retratos bust busto avatar face cara rostro headshot".split())
FIGURE_WORDS = set("character personaje enemy enemigo enemiga monster monstruo battler npc boss jefe jefa mascot mascota "
                   "man hombre".split())
# "zorro mago" is a fox: a human recipe would drop the subject, so these are drawn instead.
SPECIES = set("fox zorro zorra cat gato gata rabbit conejo bear oso frog rana mouse raton rat rata lion leon tiger tigre dragon horse caballo "
              "cow vaca pig cerdo sheep oveja chicken gallina duck pato turtle tortuga snake serpiente spider arana crab cangrejo fish pez "
              "shark tiburon monkey mono owl buho lizard lagarto deer ciervo robot elephant elefante panda goblin orc orco troll".split())
# Nobody drew these yet: the spec starts from a plain body.
PEOPLE = set("woman mujer girl chica nina boy chico nino kid villager aldeano aldeana farmer granjero granjera campesino campesina princess princesa prince "
             "principe king rey queen reina guard guardia thief ladron ladrona rogue archer arquero arquera hunter cazador cazadora ranger blacksmith herrero "
             "merchant mercader comerciante sailor marinero pirate pirata cook chef cocinero cocinera doctor medico monk monje priest sacerdote cleric clerigo "
             "elf elfo elfa dwarf enano enana gnome gnomo fairy hada adventurer aventurero aventurera cowboy vaquero bard bardo barbarian barbaro viking vikingo "
             "zombie zombi mummy momia demon demonio devil diablo angel imp gladiator gladiador nun monja detective miner minero fisherman pescador".split())
FARM = {word: species for species, words in {"chicken": "chicken hen gallina pollo", "cow": "cow vaca", "pig": "pig cerdo cerda chancho", "sheep": "sheep oveja",
                                             "duck": "duck pato", "rabbit": "rabbit conejo coneja"}.items() for word in words.split()}
# species -> coat of animal_rig -> colors and breeds that ask for it; the one with more of them wins
COATS = {"chicken": {"white": "white", "brown": "brown red", "golden": "yellow orange", "dark": "black gray dark"},
         "duck": {"white": "white", "mallard": "green mallard azulon silvestre wild", "golden": "yellow orange"},
         "rabbit": {"white": "white", "brown": "brown", "gray": "gray black", "golden": "yellow orange"},
         "cow": {"dark": "black gray", "holstein": "white black holstein lechera", "brown": "brown red orange", "cream": "yellow cream crema"},
         "pig": {"pink": "pink white", "boar": "brown black", "spotted": "spotted manchado manchada", "golden": "yellow orange"},
         "sheep": {"white": "white", "black": "black gray", "cream": "cream crema brown", "golden": "yellow orange"}}
INK_WORDS = set("shadow shadowy sombra oscuro oscura dark silhouette silueta sombrio sombria".split())
FIGURE_SIZES, FACE_SIZES = (16, 32), (32,)  # bigger canvases invite detail that reads as plastic

HAIR_COLORS = {"white": "#dfe0ec", "black": "#3d3752", "red": "#c9403c", "green": "#4a9a62", "blue": "#3f7fc0", "yellow": "#e8c468",
               "orange": "#e0803f", "purple": "#7a4fc0", "pink": "#ee7fae", "brown": "#7a4a30", "gray": "#9aa0ae", "cyan": "#4fb6c4"}
EYE_COLORS = {**HAIR_COLORS, "red": "#d8344a", "green": "#2f9a62", "blue": "#3f78d0", "yellow": "#e0a82e", "purple": "#8a48cc", "brown": "#8a5a34",
              "white": "#b8c6e0", "gray": "#7a8aa4", "black": "#4a3f5c"}
CLOTH_COLORS = {**HAIR_COLORS, "white": "#eae7f0", "black": "#443f58", "red": "#b83a48", "green": "#3f7a5c", "blue": "#4a69a8", "purple": "#5a4585", "yellow": "#d8a83c"}
# "fire mage", "golem de hielo": what a creature is made of, or what it casts, is its color.
ELEMENT_COLORS = {word: color for color, words in {
    "#cf4a32": "fire fuego lava magma", "#6fb8d8": "ice hielo frost escarcha glacial cristal crystal", "#3f7fc0": "water agua", "#5a9a4e": "poison veneno venenoso acid acido",
    "#4f8a50": "nature naturaleza bosque forest moss musgo", "#d8b04a": "electric electrico rayo lightning holy sagrado sagrada", "#8a6a4c": "earth tierra mud barro wood madera",
    "#8a8f9c": "iron hierro stone piedra", "#a83a48": "blood sangre"}.items() for word in words.split()}
_COLOR_NAMES = {**{name: name for name in HAIR_COLORS}, **{w: name for name, words in SPANISH_COLORS.items() for w in words.split()},
                **dict.fromkeys("blond blonde rubio rubia golden gold dorado dorada".split(), "yellow"),
                **dict.fromkeys("castano castana brunette moreno morena".split(), "brown"), **dict.fromkeys("silver plata plateado plateada".split(), "white"),
                **dict.fromkeys("redhead ginger pelirrojo pelirroja".split(), "orange"), "grey": "gray", "violet": "purple", "cafe": "brown"}
SKINS = {"#fbdcc4": "pale fair palida palido clara claro", "#f7cfa6": "", "#d99a66": "tan tanned bronceada bronceado", "#a8683f": "dark brown morena moreno oscura oscuro",
         "#7a4a34": "deep black negra negro", "#9cc07a": "green verde", "#9ab0dc": "blue azul", "#dd8f8f": "red roja rojo"}
_SKIN_WORDS = {w: color for color, words in SKINS.items() for w in words.split()}
HAIR_WORDS = {"short": ("hair_length", "short"), "corto": ("hair_length", "short"), "long": ("hair_length", "long"), "largo": ("hair_length", "long"),
              "bob": ("hair_length", "bob"), "spiky": ("hair_style", "spiky"), "puntas": ("hair_style", "spiky"), "pinchos": ("hair_style", "spiky"),
              "coletas": ("hair_length", "twintails"), "twintails": ("hair_length", "twintails"), "pigtails": ("hair_length", "twintails"),
              "coleta": ("hair_length", "ponytail"), "ponytail": ("hair_length", "ponytail"), "monos": ("hair_length", "buns"), "buns": ("hair_length", "buns"),
              "flequillo": ("hair_style", "blunt"), "bangs": ("hair_style", "blunt"), "bald": ("hair_length", "bald"), "calvo": ("hair_length", "bald"), "calva": ("hair_length", "bald")}
GEAR_WORDS = {w: gear for gear, words in {
    "glasses": "glasses gafas lentes anteojos", "eyepatch": "eyepatch parche", "scar": "scar cicatriz", "freckles": "freckles pecas", "beard": "beard bearded barba barbudo",
    "mustache": "mustache moustache bigote", "crown": "crown corona", "horns": "horns cuernos", "ribbon": "ribbon bow lazo mono", "flower": "flower flor",
    "hood": "hood hooded capucha encapuchado encapuchada", "headband": "headband cinta bandana", "earrings": "earrings pendientes aretes", "halo": "halo aureola",
    "witch_hat": "hat sombrero", "elf_ears": "", "cat_ears": ""}.items() for w in words.split()}
OUTFIT_WORDS = {w: kit for kit, words in {"armor": "armor armour armadura", "robe": "robe tunica capa cloak", "scarf": "scarf bufanda", "hoodie": "hoodie sudadera",
                                          "sailor": "sailor uniform uniforme marinero marinera", "turtleneck": "turtleneck sweater sueter jersey", "shirt": "shirt camisa"}.items() for w in words.split()}
_MALE = {"hair_length": "short", "hair_style": "spiky", "head": "slim", "eyes": "sharp"}
_MEN = set("man boy hombre chico joven nino guy vampiro elfo mago demonio diablo brujo hechicero gato".split())
_OLD = {"hair": "#cfd3da", "gear": ["wrinkles"], "eyes": "narrow"}
# word -> fields of the face; later words do not overwrite what the request states.
ROLES = {w: fields for words, fields in (
    ("brujo hechicero", {"outfit": "robe", "cloth": "#3d3560"}), ("witch bruja hechicera sorceress", {"gear": ["witch_hat"], "outfit": "robe", "hair_length": "long", "cloth": "#3d3560", "accent": "#d9a23c"}),
    ("mage maga wizard mago", {"outfit": "robe", "cloth": "#3f4f9a", "accent": "#5fd0c8", "hair_length": "shoulder"}),
    ("knight caballero paladin", {**_MALE, "hair_style": "side", "outfit": "armor", "cloth": "#4a5a86"}),
    ("soldier soldado warrior guerrero", {**_MALE, "outfit": "armor", "gear": ["headband"]}), ("guerrera heroine heroina", {"outfit": "armor", "hair_length": "ponytail", "eyes": "sharp"}),
    ("hero heroe", {**_MALE, "outfit": "scarf", "gear": ["headband"]}),
    ("elf elfa elfo", {"gear": ["elf_ears", "earrings"], "eyes": "sharp", "hair_length": "long", "hair_style": "side", "outfit": "robe", "cloth": "#3f7a5c"}),
    ("demon demonio diablo diablesa devil", {"gear": ["horns"], "eyes": "sharp", "skin": "#e0a0a0", "eye_color": "#e0a82e", "outfit": "armor", "trim": "#5a4a62", "hair_length": "short", "hair_style": "spiky"}),
    ("angel", {"gear": ["halo"], "hair": "#f0dc9c", "hair_length": "long", "cloth": "#eeeaf4", "eyes": "soft"}),
    ("princess princesa queen reina", {"gear": ["crown"], "hair_length": "long", "eyes": "soft", "hair_style": "curtain", "outfit": "robe", "cloth": "#a8406a"}),
    ("king rey", {"gear": ["crown", "beard"], "head": "square", "eyes": "narrow", "hair_length": "short", "hair_style": "none", "outfit": "robe", "cloth": "#8a2f42", "heavy_brows": True}),
    ("prince principe", {**_MALE, "hair_style": "side", "gear": ["crown"], "outfit": "robe"}),
    ("pirate pirata", {"gear": ["eyepatch", "headband"], "hair_length": "shoulder", "outfit": "shirt", "eyes": "sharp", "skin": "#d99a66"}),
    ("cat catgirl neko gata gato", {"gear": ["cat_ears"], "eyes": "sharp"}), ("student schoolgirl estudiante colegiala alumna", {"outfit": "sailor", "cloth": "#eae7f0", "trim": "#3b4c86"}),
    ("vampire vampiro vampira", {"skin": "#e9dcea", "eye_color": "#d8344a", "hair": "#3d3752", "outfit": "robe", "cloth": "#5a2438", "eyes": "sharp"}),
    ("ninja samurai ronin", {"hair": "#3d3752", "hair_length": "ponytail", "eyes": "sharp", "outfit": "scarf", "gear": ["headband"]}),
    ("blacksmith herrero dwarf enano", {"hair_length": "bald", "gear": ["beard"], "head": "square", "eyes": "narrow", "heavy_brows": True, "outfit": "shirt"}),
    ("monk monje", {"hair_length": "bald", "eyes": "soft", "outfit": "robe", "cloth": "#c8803a"}),
    ("old", _OLD), ("anciano viejo abuelo elder grandpa", {**_OLD, "gear": ["wrinkles", "mustache"], "head": "square", "hair_length": "short", "hair_style": "none", "heavy_brows": True}),
    ("anciana vieja abuela grandma", {**_OLD, "hair_length": "buns", "gear": ["wrinkles", "glasses"], "hair_style": "none", "head": "round"}),
    ("man boy hombre chico joven nino guy", _MALE), ("girl woman mujer chica nina lady dama", {}),
) for w in words.split()}
_MOODS = {  # stems, so that gender and number do not matter
    "neutral": "neutral seri calm", "smile": "smil sonri", "happy": "happy feliz content alegr laugh riend", "wink": "wink guin", "smug": "smug presumid arrogan orgullos",
    "angry": "angry enoj enfad molest", "furious": "furio rabios", "sad": "sad trist", "cry": "crying lloros", "sob": "sobbing lloran sollo", "surprised": "surpris sorprend",
    "scared": "scared asust miedo afraid", "embarrassed": "embarrass avergonz timid shy blush sonroj", "asleep": "asleep sleep dormid durmi", "tired": "tired cansad",
    "love": "love enamor", "menacing": "evil malvad menac amenaz siniestr villan", "determined": "determin decidid", "confused": "confus", "worried": "worri preocup",
    "shout": "shout gritan", "pain": "pain dolor herid", "disgusted": "disgust asquead", "talk": "talking habland"}
_HAIR, _EYES, _SKIN = {"hair", "haired", "pelo", "cabello", "melena"}, {"eyes", "eyed", "ojos"}, {"skin", "skinned", "piel"}
_FILLER = {"young", "expressive", "expresivo", "expresiva", "expresivos", "expressions", "expresiones", "expression", "expresion", "pixel", "art", "pixelart",
           "his", "her", "su", "que", "muy", "very", "style", "estilo", "cat", "ears", "orejas", "dialogue", "dialogo", "rpg", "game", "juego", "battle", "combate", "negra", "negro"}


@lru_cache(maxsize=1)
def _library():
    return {recipe["name"]: recipe for recipe in (
        json.loads(path.read_text(encoding="utf-8")) for path in sorted((library_root() / "figures").glob("*.json")))}


def figures():
    return deepcopy(_library())


def figures_by_word():
    return {alias: name for name, recipe in _library().items() for alias in recipe["aliases"]}


def _color(word, table):
    for form in (word, word[:-1], word[:-2]):
        if form in _COLOR_NAMES:
            return table[_COLOR_NAMES[form]]
    return None


def _near(words, index, stops):
    """Words that qualify the noun at ``index``: before it in English, after it in Spanish."""
    spanish = words[index] in ("pelo", "cabello", "melena", "ojos", "piel")
    step = 1 if spanish else -1
    out = []
    for i in range(index + step, len(words) if spanish else -1, step):
        if words[i] in stops or len(out) == 3:
            break
        out.append(i)
    return out


def _mood(word):
    return next((name for name, stems in _MOODS.items() if any(word.startswith(stem) for stem in stems.split())), None)


def face_op(words):
    """Return the ``face`` op and the words it could not honor. Unstated traits vary with the request, not at random."""
    op, used = {}, set()
    nouns = _HAIR | _EYES | _SKIN
    for index, word in enumerate(words):
        if word not in nouns:
            continue
        used.add(index)
        for near in _near(words, index, nouns):
            other = words[near]
            if word in _HAIR and other in HAIR_WORDS:
                field, value = HAIR_WORDS[other]
                op.setdefault(field, value)
            elif word in _SKIN and other in _SKIN_WORDS:
                op["skin"] = _SKIN_WORDS[other]
            elif word not in _SKIN and _color(other, HAIR_COLORS):
                op["hair" if word in _HAIR else "eye_color"] = _color(other, HAIR_COLORS if word in _HAIR else EYE_COLORS)
            else:
                continue
            used.add(near)
    gear = []
    for index, word in enumerate(words):
        if index in used:
            continue
        if word in GEAR_WORDS:
            gear.append(GEAR_WORDS[word])
        elif word in OUTFIT_WORDS:
            op["outfit"] = OUTFIT_WORDS[word]
        elif word in HAIR_WORDS:
            field, value = HAIR_WORDS[word]
            op.setdefault(field, value)
        elif word in ("rubia", "rubio", "blonde", "blond", "pelirroja", "pelirrojo", "redhead", "morena", "moreno", "brunette"):
            op.setdefault("hair", _color(word, HAIR_COLORS))
        elif _mood(word) and word not in ROLES:
            op["expression"] = _mood(word)
        elif word not in ROLES:
            continue
        used.add(index)
    for index, word in enumerate(words):
        if word in ROLES:
            for field, value in ROLES[word].items():
                if field == "gear":
                    gear += [item for item in value if item not in gear]
                else:
                    op.setdefault(field, value)
        elif index not in used and _color(word, CLOTH_COLORS) and index and words[index - 1] in OUTFIT_WORDS:
            op["cloth"] = _color(word, CLOTH_COLORS)
            used.add(index)
    if "beard" in gear or "mustache" in gear or _MEN & set(words):
        for field, value in _MALE.items():
            op.setdefault(field, value)
    if gear:
        op["gear"] = list(dict.fromkeys(gear))
    seed = hashlib.sha256(" ".join(words).encode()).digest()

    def pick(slot, options):
        return options[seed[slot] % len(options)]

    if "beard" in gear or "mustache" in gear:  # an invented beard color must look natural
        op.setdefault("hair", pick(0, ("#7a4a30", "#3d3752", "#9aa0ae", "#b5603f", "#5a4038")))
    op.setdefault("hair", pick(0, ("#7a4a30", "#c9503c", "#3f7fc0", "#e8c468", "#7a4fc0", "#3d3752", "#4a9a62", "#ee7fae", "#b8c0d0")))
    op.setdefault("eye_color", pick(1, ("#3f78d0", "#2f9a62", "#d08a2a", "#8a48cc", "#d8344a", "#2f9aa8")))
    op.setdefault("skin", pick(2, ("#f7cfa6", "#fbdcc4", "#f2c090", "#d99a66", "#a8683f")))
    op.setdefault("hair_length", pick(3, ("bob", "shoulder", "long", "ponytail", "twintails", "buns")))
    op.setdefault("hair_style", pick(4, ("sweep", "curtain", "blunt", "side", "spiky")))
    op.setdefault("head", pick(5, ("soft", "slim", "round")))
    op.setdefault("eyes", pick(6, ("round", "round", "soft", "sharp")))
    op.setdefault("outfit", pick(7, ("shirt", "hoodie", "scarf", "turtleneck")))
    op.setdefault("cloth", pick(8, ("#4a69a8", "#b83a48", "#3f7a5c", "#6a4c93", "#c8803a", "#5a5f78")))
    op.setdefault("facing", pick(9, ("left", "right")))
    op.setdefault("expression", "neutral")
    ordered = ("expression", "facing", "head", "skin", "eyes", "eye_color", "hair", "hair_style", "hair_length", "outfit", "cloth", "trim", "accent", "gear", "heavy_brows")
    skip = _FILLER | PORTRAIT_WORDS | FIGURE_WORDS | set(ROLES)
    return ({"op": "face", **{k: op[k] for k in ordered if k in op}},
            [w for i, w in enumerate(words) if i not in used and w not in skip])


def face_spec(words, size=32):
    op, ignored = face_op(words)
    return {"width": size, "height": size, "fresh": True, "style": "lineless", "auto_pad": False, "ops": [op]}, ignored


def _front(parts):
    """The parts of a recipe that its front shows, without saying so: most specs never turn around."""
    return [{key: value for key, value in part.items() if key != "side"} for part in parts if part.get("side") != "back"]


def known_back(op):
    """What the recipe that a figure comes from has drawn for its back, as fields of the op. None when no recipe is close enough.

    A figure is still ours with another sword or other colors: the parts it shares keep their side.
    """
    if op["op"] == "pixel_figure":
        for recipe in figures().values():
            tiny = recipe["tiny"]
            if [len(row) for row in tiny["rows"]] == [len(row) for row in op["rows"]]:
                pairs = [(a, b) for one, other in zip(tiny["rows"], op["rows"]) for a, b in zip(one, other) if a + b != ".."]
                if sum(a == b for a, b in pairs) >= .85 * len(pairs):
                    letters = {**{key: value for key, value in tiny["map"].items() if key not in op["map"]}, **tiny["back"].get("map", {})}
                    used = set("".join(tiny["back"]["rows"]))
                    colors = {name: value for name, value in recipe["colors"].items()
                              if name not in op.get("colors", {}) and name in {re.sub("[+-][12]$", "", value) for key, value in letters.items() if key in used}}
                    back = {**tiny["back"], "map": {key: value for key, value in letters.items() if key in used}}
                    return {"back": {key: value for key, value in back.items() if value}, **({"colors": {**op["colors"], **colors}} if colors else {})}
        return None
    for recipe in figures().values():
        own, front = op["parts"], _front(recipe["parts"])
        if sum(part in own for part in front) < .6 * max(len(front), len(own)):
            continue
        out, waiting = [], []
        for part in recipe["parts"]:
            bare = {key: value for key, value in part.items() if key != "side"}
            if part.get("side") == "back":
                waiting.append(part)
            elif bare in own:
                at = own.index(bare)
                out += [one for one in own[:at] if one not in out and one not in front] + waiting + [part]
                waiting = []
        return {"parts": out + [one for one in own if one not in front and one not in out] + waiting}
    return None


def figure_spec(name, words, size=16, *, style=None):
    """At 16 the figure is rows of hand-placed pixels; at 32 it is drawn from parts. One is never a scaled copy of the other."""
    recipe = figures()[name]
    known = set(recipe["aliases"]) | set(recipe.get("wears", ())) | FIGURE_WORDS | INK_WORDS | _FILLER | MOTION_WORDS | set(act_words())
    if style is None:
        style = "ink" if INK_WORDS & set(words) else "cel"
    tint = next((w for w in words if w not in known and (_color(w, CLOTH_COLORS) or w in ELEMENT_COLORS)), None)
    if tint and style == "cel":
        recipe["colors"][recipe["color_key"]] = _color(tint, CLOTH_COLORS) or ELEMENT_COLORS[tint]
        darker = hair_ramp(parse_color(recipe["colors"][recipe["color_key"]], {}))[2]
        for name in recipe.get("follow", ()):  # parts that are a darker version of the main color
            recipe["colors"][name] = "#%02x%02x%02x" % darker[:3]
        known.add(tint)
    look = {"style": style, "idle": False, "colors": recipe["colors"], **({"line": recipe["line"]} if "line" in recipe else {})}
    if size == 16:
        used = {re.sub("[+-][12]$", "", value) for value in recipe["tiny"]["map"].values()}
        look["colors"] = {name: value for name, value in recipe["colors"].items() if name in used}
        op = {"op": "pixel_figure", **look, **{key: value for key, value in recipe["tiny"].items() if key != "back"}}
    else:
        op = {"op": "cel_parts", "size": size, **look, "parts": _front(recipe["parts"])}
    op["acting"] = recipe["acting"]  # how this body moves, for: pixelai act
    return ({"subject": recipe["name"], "width": size, "height": size, "fresh": True, "style": "lineless", "auto_pad": False, "ops": [op]},
            [w for w in words if w not in known])


def animal_spec(species, words, palette="cozy24"):
    """(spec, acts, views, words not drawn) of a farm animal: "gallina marrón durmiendo", "cow walking left"."""
    shared = {word: "walk" if act == "jump" and species == "rabbit" else act for word, act in act_words().items()}  # a rabbit walks by hopping
    acts, views = rig_acts.named(words, rig_acts.ANIMALS, shared)
    if EVERY & set(words):
        acts = [name for name in rig_acts.ANIMALS if name in rig_acts.BASICS]
    elif not acts and ALIVE & set(words):
        acts = ["idle"]
    hues = {word: _color(word, {name: name for name in HAIR_COLORS}) or word for word in words}
    coat, asked = max(((coat, set(names.split()) & set(hues.values())) for coat, names in COATS[species].items()), key=lambda one: len(one[1]))
    op = {"op": "animal_rig", "species": species, "pose": "idle", **({"variant": coat} if asked else {}), **({"dir": views[0]} if views else {})}
    known = {word for word, name in FARM.items() if name == species} | {word for word, hue in hues.items() if hue in asked} | _FILLER | MOTION_WORDS | rig_acts.EVERY_VIEW
    known |= {word for word in words if word in rig_acts.VIEW_WORDS or rig_acts.named([word], rig_acts.ANIMALS, shared)[0]}
    # a request without an act is one still image; the rig animates by default
    spec = {"subject": species, "width": 32, "height": 32, "fresh": True, "palette": palette, "style": "ext_outline", "auto_pad": True, "frame_count": 1, "ops": [op]}
    return spec, acts, views, [word for word in words if word not in known | set("farm granja animal hacia en in to at 4 cuatro four".split())]
