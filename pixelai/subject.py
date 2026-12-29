"""What a one-line request is about: the noun that the rest of the sentence describes.

Spanish says the thing first and English says it last, and "de" or "of" put it before them. So "huevo de dragón" and
"dragon egg" are eggs, and the dragon only tells which kind. A thing that nobody knows how to draw stays unknown: an
agent that must draw an egg is better off with an empty canvas than with a dragon.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import re
import unicodedata

from pixelai.item_library import COLOR_WORDS, SPANISH_PAINTS, SUBSTANCES

ARTICLES = {"a", "an", "the", "un", "una", "unas", "unos", "el", "la", "los", "las"}
JOINERS = {"de", "del", "of", "para", "for", "y", "and", "con", "with"}
LINKS = {"de", "del", "of", "para", "for"}  # what comes after them describes what came before
_ASIDE = {"con", "with", "en", "in", "on", "sobre", "under", "bajo"}  # an accessory or a place, never the subject
_AND = {"y", "and"}
_ENGLISH = {"the", "an", "of", "with", "and", "for", "in", "on"}
# They end a request in Spanish too, because both languages share the word or because it says whose the thing is: "huevo dragon", "casco vikingo".
_TRAILING = set("""dragon katana cactus coral banana piano violin radio pizza sushi taco ramen totem kunai pirata vikingo vikinga enano enana elfo elfa demonio
angel zombie vaquero gladiador medico marinero minero cazador rey reina principe princesa bardo monje""".split())
_LOOSE = SUBSTANCES | COLOR_WORDS.keys()  # they name a thing when nothing else does: "orange" is a fruit, and "orange dragonfly" is not
_LUMPS = set("crystal cristal rock roca stone piedra coal carbon ore mineral bone hueso".split())  # but these are things where a noun leads: "star crystal", "piedra luna"
_SPANISH = {*ARTICLES - {"a", "an", "the"}, "de", "del", "con", "y", "para", "en"}
# They present a drawing and say nothing about the thing: "icon of a sword", "dibuja un cofre para mi juego".
PRESENTING = set("""sprite sprites icon icons icono iconos item items objeto objetos object objects dibujo dibujos drawing imagen image picture pixel
pixelart art arte color juego videojuego game videogame rpg draw make create generate need want dibuja dibujame crea haz hazme genera quiero necesito
mi my me""".split())
# They hold or count the thing: "slice of bread", "par de botas", "botella de poción". The others ask for several, and a sprite holds one.
ONE_OF = set("""par pares pair pairs trozo trozos pedazo pedazos pieza piece rebanada slice porcion portion tipo type clase kind version bottle botella vial phial tile
tiles texture textura""".split())
_MEASURES = ONE_OF | set("monton montones pila pilas pile stack heap punado handful grupo group set conjunto coleccion collection".split())
QUALITIES = set("""gran grande grandes big large huge enorme gigante giant pequeno pequena pequenos pequenas small tiny mini little viejo vieja old antiguo
antigua ancient nuevo nueva new magico magica magic magical legendario legendaria legendary epico epica epic raro rara rare comun common roto rota
broken""".split())
# English says whose it is before what it is, so these end the name of a thing even when no recipe draws it: "wolf pelt", "apple pie", "spider web".
_OWNED = set("""egg eggs eye eyes eyeball scale scales claw claws fang fangs tooth teeth tail wing wings skin pelt hide fur wool feather feathers bone bones
skull ribcage leg legs foot paw hoof head hand arm horn horns heart tongue blood venom slime milk oil juice soup stew salad pie cake tart sandwich burger food
jelly leaf root seed seeds petal web nest cage trap house hut den cave tank shelf rack stand holder statue trophy mask costume toy plush doll puppet
banner poster flag cloak cape robe gloves glove belt collar saddle powder dust""".split())


@dataclass(frozen=True)
class Subject:
    """The known word that names the thing, the words of the request that say it, and the whole group of words around it."""

    name: str | None = None
    said: tuple[str, ...] = ()
    group: tuple[str, ...] = ()


def words_of(text: str) -> list[str]:
    """Plain lower-case words, without accents."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z0-9]+", plain.lower())


def known_form(word: str, known) -> str:
    """The word as a table knows it, or its singular: "espadas", "pociones", "azules"."""
    return next((form for form in (word, word[:-1] if word.endswith("s") else word, word[:-2] if word.endswith("es") else word) if form in known), word)


def _phrased(words: list[str], known) -> list[str]:
    """Names of several words become one: "crystal ball" is the crystal_ball of a recipe, and "barra de pan" is not a bar. ``words`` has no articles."""
    phrases = sorted((([part for part in alias.split("_") if part not in ARTICLES], alias) for alias in known if "_" in alias),
                     key=lambda one: len(one[0]), reverse=True)
    out, k = [], 0
    while k < len(words):
        parts, name = next((one for one in phrases if words[k:k + len(one[0])] == one[0]), (words[k:k + 1], words[k]))
        out.append(name)
        k += len(parts)
    return out


def parts_of_names(words: list[str], known) -> set[str]:
    """The words of a request that make a name together, such as the "up" of "thumbs up"."""
    return {part for name in _phrased([word for word in words if word not in ARTICLES], known) if "_" in name for part in name.split("_")}


def _main_group(words: list[str], known) -> list[str]:
    """The words between the first noun and what describes it from outside: "gran espada de hierro con gemas" gives gran, espada."""
    main: list[str] = []
    for word in _phrased([word for word in words if word not in ARTICLES], known):
        if word in _ASIDE and not (word in known and set(main) <= PRESENTING | LINKS):  # "sobre con sello" starts with a thing, an envelope
            break
        main.append(word)
    groups: list[list[str]] = [[]]
    for word in main:
        if word in LINKS:
            groups.append([])
        elif word not in PRESENTING:
            groups[-1].append(word)
    full = [one for one in groups if one]
    group = next((one for one in full if not set(one) <= _MEASURES | QUALITIES), full[0] if full else main)
    return [word for word in group if word not in _MEASURES] or group


def _spanish(words: list[str], first: str, last: str, known) -> bool:
    """Whether the first noun leads. Without a small word that tells the language, a recipe is named by its plain English word: "espada" is not one, and "hook sword" ends in one."""
    if set(words) & _SPANISH:
        return True
    if set(words) & _ENGLISH or not isinstance(known, Mapping):
        return False
    named = lambda word: (known[word] or word) == word  # a table may list words without saying whose they are
    return last in SPANISH_PAINTS or not named(first) and (not named(last) or last in _TRAILING)


def read_subject(text: str, known) -> Subject:
    """What the request is about. ``known`` maps every word that can be drawn to the name of its recipe."""
    words = words_of(text)
    group = _main_group(words, known)
    if len(group) > 1 and group[-1] in _OWNED:
        group = group[-1:]
    for link in [word for word in group if word in _AND][:1]:  # "espada y escudo": one sprite holds one thing
        first = group[:group.index(link)]
        group = first if any(known_form(word, known) in known for word in first) else [word for word in group if word != link]
    names = {word: known_form(word, known) for word in group}
    nouns = [word for word in group if names[word] in known and (names[word] not in _LOOSE or names[word] in _LUMPS)]
    if any(names[word] not in _LOOSE for word in nouns):
        found = nouns[0] if len(nouns) > 1 and _spanish(words, names[nouns[0]], names[nouns[-1]], known) else nouns[-1]
    else:  # "stone golem" is a golem even if nobody can draw one; "mossy rock" and "piedra gris" are rocks
        rest = [word for word in group if word not in {*COLOR_WORDS, *QUALITIES} or word in SUBSTANCES or names[word] in known]
        made = [word for word in rest if names[word] in known]
        alone = all(names[word] in _LOOSE for word in rest)
        found = next((word for word in reversed(made) if alone or word == (rest[0] if names[word] in SPANISH_PAINTS else rest[-1])), None)
    if found is None:
        return Subject(group=tuple(group))
    return Subject(names[found], tuple(found.split("_")), tuple(group))


def match_subject(text: str, known) -> str | None:
    """The word of ``known`` that names the subject, or None when it only describes it."""
    return read_subject(text, known).name
