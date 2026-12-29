"""The parts that a request names: "espada con empuñadura roja" paints the grip and leaves the blade alone.

The sentence is cut at its commas, at "y" and at "con", in Spanish and in English. Inside a piece a color describes the thing said just
before it in Spanish and the one said just after it in English. A part that the drawing does not have is reported with its color, which
never spills over the rest of the item.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field
import re
from typing import Any

from pixelai.elements import body_ramp
from pixelai.item_elements import MOVING, elements_in
from pixelai.item_library import (
    COLOR_WORDS, GEM_COLORS, MATERIAL_COLORS, MATERIAL_WORDS, SPANISH_PAINTS, SUBSTANCE_OF, SURFACE_WORDS, color_at, paint_key, shaded_by,
)
from pixelai.subject import ARTICLES, LINKS, PRESENTING, QUALITIES, known_form, words_of

# What people call a part, and the colors of a recipe that can be that part, best first: "mango" is the grip of a sword and the handle of an axe.
# "gem+stone" are painted together. A word may stand in several lines.
_PARTS = {
    # weapons and tools
    "grip hilt empunadura agarre pomo pommel": "grip handle wrap", "handle haft mango asa": "handle grip strap", "puno": "grip cuff handle",
    "shaft pole stick asta palo vara": "shaft handle", "wrap venda vendaje": "wrap grip", "blade filo hoja": "blade head", "head cabeza": "head",
    "tip point punta": "tip head", "guard crossguard guarda gavilan guardamano": "guard", "string bowstring cuerda line sedal hilo": "string rope cord",
    "limb": "limb", "fuse mecha": "rope", "spark chispa": "spark", "claw garra": "claw", "earth dirt tierra": "earth",
    # gems, trim and fittings
    "gem jewel gemstone gema joya stone piedra": "gem+stone orb rock", "orb orbe ball bola sphere esfera crystal cristal": "orb crystal gem glass",
    "trim detail accent ornament decoration detalle adorno ornamento filigrana": "trim rim band guard metal buckle claw emblem limb cuff strap cord rope iron grip",
    "rim border edge frame borde marco ribete": "rim trim frame metal band", "band hoop ring aro anillo banda abrazadera": "band iron metal",
    "fitting herraje metalwork": "metal iron band trim", "emblem symbol crest insignia emblema simbolo blason": "emblem cross plume", "cross cruz mark marca": "cross emblem mark",
    "chain cadena necklace collar": "chain cord", "buckle clasp hebilla broche cierre": "buckle", "lace cord rope cordon soga": "cord rope tie strap string chain",
    "ribbon cinta lazo": "band tie cord mark strap", "strap belt correa cinturon": "strap leather band",
    # clothes and armor
    "plume feather pluma penacho cresta fletching": "plume feather vane", "plate placa peto": "plate stand", "cloth fabric canvas tela lona": "cloth",
    "cuff": "cuff", "sole heel suela tacon": "sole", "patch parche": "patch", "bedroll blanket manta saco": "roll",
    # books and papers
    "cover cubierta portada": "cover", "page paper pagina papel hoja": "pages paper", "bookmark marcapaginas": "mark", "seal wax sello lacre": "seal",
    "ink text letter tinta texto letra": "ink", "rod roller varilla rodillo": "rod", "quill raquis": "shaft", "vane": "vane",
    # vessels, food and plants
    "liquid drink content liquido bebida contenido": "liquid drink water soup", "glass bottle flask vial jar vidrio frasco botella tarro": "glass",
    "cork stopper corcho tapon": "cork lid", "lid tapa": "lid cover cork end", "label etiqueta": "label", "foam espuma": "foam", "soup sopa": "soup",
    "leaf foliage hoja follaje husk chala": "leaf", "stem stalk tallo rabo": "stem stalk", "berry baya": "berry", "fruit apple orange fruta manzana naranja": "fruit",
    "cap sombrero": "cap", "spot dot speck pip mancha punto lunar mota": "spot", "skin peel piel cascara": "skin crust shell", "root raiz": "root",
    "crust rind corteza": "crust rind bark", "crumb miga": "crumb", "hole agujero": "hole", "fat grasa": "fat", "bone hueso": "bone", "herb hierba": "herb leaf",
    "meat carne": "meat", "wicker mimbre": "wick", "moss musgo": "moss", "shell cascaron": "shell", "cheese queso": "cheese",
    # animals and toys
    "belly panza vientre barriga": "belly", "wing ala": "wing", "horn cuerno": "horn", "eye ojo": "eye", "fin aleta": "fin", "scale escama": "skin body",
    "muzzle snout hocico": "muzzle", "scarf bufanda": "scarf", "fur pelo pelaje": "fur", "ear oreja": "inner", "body cuerpo": "body skin", "crown corona": "crown",
    # buildings, containers and machines
    "roof techo tejado": "roof", "door puerta": "door", "wall pared muro": "plaster stone", "window ventana": "glass", "flag banner bandera estandarte": "flag",
    "flower flor": "bloom", "beam timber viga": "timber", "water agua": "water", "rock roca": "rock stone", "vein mineral veta": "ore", "ember brasa ascua": "ember",
    "coin moneda": "coin", "panel tabla plank": "panel wood", "tap faucet grifo": "tap", "case caja": "case", "lens lente": "lens", "neck mastil": "neck",
    "pillow cushion cojin": "pillow stand", "stand base pedestal soporte": "stand pillow", "holder dish saucer plato platillo candelero palmatoria": "stand",
    "flame fire llama fuego light luz": "flame fire glow glass", "sand arena": "sand", "wax cera": "wax", "trunk tronco": "bark wood",
    "clapper badajo": "clapper", "cup bowl copa cuenco": "cup", "dial face cara": "dial", "needle hand aguja manecilla": "needle",
    "float bobber flotador boya": "float", "grain kernel grano": "grain seed", "seed semilla pepita": "seed grain", "flesh pulp pulpa": "flesh meat crumb",
    "metal": "metal steel iron tin",
}
# "Con oro", "with ruby": the substance names no part, so it goes where that substance is seen first.
_SUBSTANCES = {
    "gold silver steel iron copper bronze": "trim rim band guard metal iron buckle claw emblem", "wood": "wood handle rod timber", "leather": "leather strap grip wrap",
    "stone obsidian": "gem+stone rock", "bone": "bone grip handle", "crystal": "crystal gem+stone orb", "glass": "glass",
}
# Colors that no request names: the inside of a mouth, the shine of an eye, the glow of hot metal.
UNNAMED = {"dark", "glint", "hot", "core", "prop", "rib", "ridge", "ring", "cut", "end"}
_SECOND = "trim rim band guard metal buckle claw emblem spot tip cuff strap".split()  # where the second color of a thing goes: "red and gold sword"

_WITH, _IN, _WITHOUT, _AND = {"con", "with"}, {"en", "in", "on", "sobre", "under", "bajo"}, {"sin", "without", "no"}, {"y", "and"}
_LOOKS = QUALITIES | set("""glowing shiny shining bright brillante brillantes vivid intenso intensa metallic metalico metalica reluciente polished pulido pulida rusty oxidado
oxidada long short largo larga corto corta thick thin grueso gruesa delgado delgada round redondo redonda""".split())
_ADJECTIVES = {"dorado", "dorada", "plateado", "plateada", "golden", "wooden"}
_WHOLE = ("*",)  # the item itself, and not one of its parts

Place = tuple[int, int]  # a piece of the sentence and a word in it


def _table(lines: dict[str, str]) -> dict[str, list[list[str]]]:
    out: dict[str, list[list[str]]] = {}
    for words, keys in lines.items():
        for word in words.split():
            out.setdefault(word, []).extend(one.split("+") for one in keys.split())
    return out


_KEYS = _table(_PARTS)
_SYNONYMS = {word: {other for line in _PARTS if word in line.split() for other in line.split()} for word in _KEYS}
_STUFF = _table({" ".join(names for names in MATERIAL_COLORS.values() if names.split()[0] in stuff.split()): keys for stuff, keys in _SUBSTANCES.items()}
                | {" ".join(GEM_COLORS.values()): "gem+stone orb emblem"})


@dataclass(frozen=True)
class Paint:
    """What a part is painted with: a color or a ramp, and the material it turns into."""

    color: str | list[str]
    surface: str | None = None


@dataclass
class Reading:
    """A request about an item: what describes all of it, the paint of its parts and what this drawing cannot show."""

    words: list[str] = field(default_factory=list)
    paint: dict[str, Paint] = field(default_factory=dict)
    undrawn: list[str] = field(default_factory=list)


def part_keys() -> list[str]:
    """The names of colors that a request can use."""
    return sorted({key for options in _KEYS.values() for option in options for key in option})


def words_for(key: str) -> list[str]:
    """The words that can name a color of a recipe."""
    return [word for word, options in _KEYS.items() if any(key in option for option in options)]


@dataclass
class _Piece:
    """Some words of the request, with the word that introduced them ("con", "sin"...) and what each place says."""

    way: str
    joined: bool  # to the piece before, by "y" or "and"
    words: list[str]
    things: dict[int, tuple[str, ...]] = field(default_factory=dict)  # _WHOLE, or the colors of a part: none when the drawing does not have it
    paints: list[int] = field(default_factory=list)
    elements: dict[int, str] = field(default_factory=dict)
    strangers: list[int] = field(default_factory=list)


def _cut(text: str) -> list[_Piece]:
    pieces = [_Piece("", False, [])]
    for clause in re.split(r"[,;:.!]+", text):
        for word in words_of(clause):
            if word in _WITH | _IN | _WITHOUT:
                pieces.append(_Piece(word, False, []))
            elif word in _AND:
                pieces.append(_Piece(pieces[-1].way, True, []))
            elif word not in ARTICLES:
                pieces[-1].words.append(_as_paint(word))
        pieces.append(_Piece(pieces[-1].way, False, []))
    return [piece for piece in pieces if piece.words]


def _as_paint(word: str) -> str:
    """ "Azules" is "azul" and "doradas" is "dorada", but "piedras" are stones and not the color of a stone."""
    color, material = known_form(word, COLOR_WORDS), known_form(word, MATERIAL_WORDS)
    return color if color in COLOR_WORDS else material if material in _ADJECTIVES else word


def _find(options: list[list[str]], colors: Collection[str]) -> tuple[str, ...]:
    return next((found for option in options if (found := tuple(key for key in option if key in colors))), ())


def _is_the_part(word: str, keys: tuple[str, ...], piece: _Piece, whole: bool, recipe: dict[str, Any]) -> bool:
    """Whether a word that can be an element is a part here. "Fire potion" burns, "candle with a blue flame" paints its flame.

    The part has that very name, or it is where the element would go: the light of a lantern is its glass, but not that of a potion.
    """
    painted = any(one in COLOR_WORDS for one in piece.words)
    named = bool(_SYNONYMS.get(known_form(word, _KEYS), set()) & set(keys))
    return named and (painted or not whole) or not whole and bool(_charge(recipe) & set(keys))


def _look(piece: _Piece, recipe: dict[str, Any], own: Collection[str]) -> None:
    """Find what each word of a piece is: the item, a part of it, a paint, an element or something else."""
    words, colors = piece.words, recipe["colors"]
    whole = any(word in own for word in words)
    piece.elements = elements_in(words, recipe) if "charge" in recipe else {}
    for k, word in enumerate(words):
        keys = _find(_KEYS.get(known_form(word, _KEYS), []), colors)
        if k in piece.elements and not _is_the_part(word, keys, piece, whole, recipe):
            keys = ()
        if word in own:
            piece.things[k] = _WHOLE
        elif word in LINKS | PRESENTING | MOVING or shaded_by(words, k) is not None:
            continue
        elif (word in COLOR_WORDS or word in MATERIAL_WORDS) and k not in piece.elements:
            piece.paints.append(k)
        elif keys or known_form(word, _KEYS) in _KEYS and not whole and k not in piece.elements:
            piece.things[k] = keys
            piece.elements.pop(k, None)
        elif k not in piece.elements and word not in _LOOKS:
            piece.strangers.append(k)
    if not piece.things:
        _name_the_thing(piece, colors)


def _name_the_thing(piece: _Piece, colors: Collection[str]) -> None:
    """ "Con oro", "with a red stone", "y un rubí": the substance is the thing. "Un león dorado" is something that no part draws."""
    words = piece.words
    stuff = next((k for k in piece.paints if words[k] in _STUFF and words[k] not in _ADJECTIVES and not (k and words[k - 1] in LINKS)
                  and (piece.way in _WITH or words[k] in COLOR_WORDS)), None)
    if stuff is not None:
        piece.things[stuff] = _find(_STUFF[words[stuff]], colors)
        others = [k for k in piece.paints if k != stuff]
        if others or piece.things[stuff] == (SUBSTANCE_OF.get(words[stuff]),):  # a red stone is red, and a bone that is there already needs no paint
            piece.paints = others
    elif piece.strangers and piece.paints:
        piece.things[piece.strangers[0]] = ()


def _owner(pieces: list[_Piece], i: int, k: int) -> Place | None:
    """The thing that a paint describes: the one before it in Spanish and the one after it in English."""
    piece, spanish = pieces[i], pieces[i].words[k] in SPANISH_PAINTS
    if piece.things:
        before, after = [n for n in piece.things if n <= k], [n for n in piece.things if n > k]
        return i, (before[-1] if before and (spanish or before[-1] == k or not after) else after[0])
    ahead = pieces[i + 1] if i + 1 < len(pieces) else None
    if not spanish and ahead and ahead.things and ahead.way == piece.way:  # "a red and black grip"
        return i + 1, min(ahead.things)
    return next(((j, max(pieces[j].things)) for j in range(i - 1, -1, -1) if pieces[j].things), None)


def _colors(pieces: list[_Piece], places: list[Place]) -> list[Place]:
    return [(i, k) for i, k in places if pieces[i].words[k] in COLOR_WORDS]


def _mix(pieces: list[_Piece], places: list[Place]) -> tuple[Paint, set[Place]]:
    """One paint from the words that describe a thing, and the places it took: "cuero rojo" is leather, and red."""
    colors = _colors(pieces, places)
    stuffs = [place for place in places if place not in colors]
    i, k = (colors or stuffs)[0]
    surface = SURFACE_WORDS.get(pieces[stuffs[0][0]].words[stuffs[0][1]]) if stuffs else None
    return Paint(color_at(pieces[i].words, k)[0], surface), {(i, k), *stuffs[:1]}


def _bind(pieces: list[_Piece]) -> dict[Place | None, list[Place]]:
    """The paints of each thing. The blue of "con llamas azules" belongs to the fire, so it stays with the words of the item."""
    said: dict[Place | None, list[Place]] = {}
    for i, piece in enumerate(pieces):
        for k in piece.paints if piece.things or not piece.elements else ():
            said.setdefault(_owner(pieces, i, k), []).append((i, k))
    return said


def _second_colors(pieces: list[_Piece], places: list[Place], recipe: dict[str, Any]) -> list[Place]:
    """The colors that another piece adds to an item that has its own: "red and gold sword". A wooden shield, blue, is only one."""
    first: dict[str, tuple[int, bool]] = {}  # color of the recipe -> the piece that paints it, and whether with a color
    second = []
    for i, k in places:
        plain = pieces[i].words[k] in COLOR_WORDS
        piece, had_color = first.setdefault(recipe["color_key" if plain else "material_key"], (i, plain))
        if piece != i and (had_color or not plain or pieces[i].joined):
            second.append((i, k))
    return second


def _charge(recipe: dict[str, Any]) -> set[str]:
    """The colors that an element fills."""
    return {recipe["charge"]} if isinstance(recipe.get("charge"), str) else set(recipe.get("charge", ()))


def _paint_things(pieces: list[_Piece], recipe: dict[str, Any], paint: dict[str, Paint]) -> tuple[set[Place], set[Place]]:
    """Fill ``paint``. Returns the places that describe a part, which say nothing of the whole, and those that this drawing cannot show."""
    charge = _charge(recipe)
    said, parts, lost = _bind(pieces), set(), set()
    for i, piece in enumerate(pieces):
        for k, keys in piece.things.items():
            if keys is _WHOLE:
                continue
            paints = said.pop((i, k), [])
            parts |= {(i, k), *paints}
            if not keys:
                lost |= {(i, k), *paints, *((i, n) for n in piece.strangers)}
            elif paints:
                colors, used = _colors(pieces, paints), set()
                for n, key in enumerate(keys):  # "gemas rojas y azules": the big one is red and the small ones are blue
                    paint[key], took = _mix(pieces, colors[n:n + 1] + paints)
                    used |= took
                lost |= set(paints) - used
            elif piece.elements and _WHOLE not in piece.things.values() and not charge & set(keys):  # "con gema de fuego"
                n, element = next(iter(piece.elements.items()))
                paint.update(dict.fromkeys(keys, Paint(body_ramp(element))))
                parts.add((i, n))
    whole = sorted(place for places in said.values() for place in places)
    if recipe["color_key"] in paint and recipe["material_key"] not in paint:  # "corona negra con rubíes": black is the metal
        for place in _colors(pieces, whole)[:1]:
            paint[recipe["material_key"]] = _mix(pieces, [place])[0]
            whole.remove(place)
            parts.add(place)
    free = [key for key in _SECOND if key in recipe["colors"] and key not in {*paint, recipe["color_key"], recipe["material_key"]}]
    for place in _second_colors(pieces, whole, recipe):
        (parts if free else lost).add(place)
        if free:
            paint[free.pop(0)] = _mix(pieces, [place])[0]
    return parts, lost


def read_parts(text: str, recipe: dict[str, Any], own: Collection[str]) -> Reading:
    """Tell what describes the whole item from what describes its parts. ``own`` are the words of the request that name the item."""
    pieces, reading = _cut(text), Reading()
    for piece in pieces:
        if piece.way not in _WITHOUT:
            _look(piece, recipe, {_as_paint(word) for word in own})
    parts, lost = _paint_things(pieces, recipe, reading.paint)
    for i, piece in enumerate(pieces):
        absent = piece.way in _WITHOUT
        reading.undrawn += [piece.way] if absent else []
        for k, word in enumerate(piece.words):
            beside = shaded_by(piece.words, k)  # "oscuro" goes with its color
            place = (i, k if beside is None else beside)
            if absent or place in lost:
                reading.undrawn.append(word)
            elif place not in parts:
                reading.words.append(word)
    return reading


def paint_parts(spec: dict[str, Any], reading: Reading) -> None:
    """Paint the parts that a request names in the spec of an item."""
    for key, paint in reading.paint.items():
        paint_key(spec["ops"][0], key, paint.color, paint.surface)
