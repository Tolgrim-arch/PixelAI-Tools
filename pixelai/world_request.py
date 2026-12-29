"""Turn "tileset de playa", "camino de piedra" or "fondo de montañas" into a terrain, prop, scene, landscape or backdrop spec."""

from __future__ import annotations

import re
from typing import Any, Iterable

from pixelai.backdrop import KINDS as BACKDROPS
from pixelai.color import parse_color
from pixelai.ground import GROUNDS
from pixelai.ground_tiles import LEGEND
from pixelai.item_library import COLOR_WORDS
from pixelai.kerbs import DOWN, FLOOR
from pixelai.landscape_biomes import BIOMES
from pixelai.landscape_sky import AIRS
from pixelai.mood import split_mood
from pixelai.scene_library import GOLD, LIQUIDS, PLACES as LIBRARY, place_spec
from pixelai.scenery import KINDS as PROP_KINDS
from pixelai.tone_ramp import _from_oklch, to_oklch
from pixelai.walls import RAISED

GROUND_WORDS = {word: name for name, ground in GROUNDS.items() for word in ground.words.split()}
# The ground each one meets most often in a game.
PARTNER = {"sea": "sand", "water": "grass", "swamp": "forest", "lava": "dirt", "ice": "snow", "sand": "sea", "snow": "dirt",
           "grass": "dirt", "forest": "dirt", "autumn": "dirt", "dirt": "grass"}
SETS = set("tileset tilesets autotile atlas transicion transition terreno terrain".split())
FLOORS = set("suelo piso floor ground tile tiles baldosa textura texture camino sendero path road".split())
SCENES = set("escena scene escenario mapa map nivel level".split())
SIDE = set("paisaje landscape panorama panoramica parallax horizonte horizon lateral plataformas platformer".split())
FIGHT = set("combate batalla battle pelea fight lucha duelo duel".split())
FIGHT_FLOOR = 0.36  # share of a battle picture that is ground: two rows of fighters fit
BACKS = set("fondo backdrop background battleback".split())
_BACK_WORDS = {"flow": "flujo flow marmol fuego fire sueno dream", "swirl": "remolino espiral swirl spiral vortice vortex magia magic",
               "rays": "rayos rays sunburst jefe boss duelo duel"}
_PROP_WORDS = {
    "tree": "arbol arboles tree trees roble robles oak oaks", "pine": "pino pinos pine pines abeto abetos fir firs conifera coniferas",
    "palm": "palmera palmeras palm palms cocotero cocoteros", "willow": "sauce sauces willow willows", "bare": "arbolseco",
    "bush": "arbusto arbustos bush bushes matorral matorrales shrub shrubs", "fern": "helecho helechos fern ferns agave planta plant",
    "flowers": "flores flowers flor flower", "reeds": "juncos juncal totora totoras reeds cattail cattails", "lily": "nenufar nenufares lilypad lilypads",
    "mushrooms": "hongos setas mushrooms toadstools", "rock": "roca rocas rock rocks boulder boulders penasco", "stump": "tocon tocones stump stumps",
    "pot": "maceta macetas flowerpot flowerpots", "fence": "valla vallas cerca fence fences vallado", "bridge": "puente bridge muelle dock pier embarcadero",
    "sign": "cartel letrero sign signpost", "lamp": "farola farolas streetlamp streetlamps lamppost", "tent": "carpa carpas tent tents",
    "boat": "bote botes barca barcas boat boats rowboat",
    "door": "puerta puertas porton reja rejas door doors gate gates portcullis", "stairs": "escalera escaleras stairs staircase stairway",
    "candles": "velas candelabro candles", "brazier": "brasero braseros brazier braziers", "statue": "estatua estatuas statue statues",
    "pillar": "columna columnas pilar pilares pillar pillars column columns", "banner": "estandarte estandartes banner banners",
    "bones": "huesos osamenta bones", "urn": "urna urnas vasija vasijas jarron jarrones anfora anforas urn urns vase vases amphora",
    "rubble": "escombros rubble debris", "stalagmite": "estalagmita estalagmitas stalagmite stalagmites",
    "rug": "alfombra alfombras rug rugs carpet carpets", "web": "telarana telaranas cobweb cobwebs spiderweb spiderwebs"}
PROPS = {word: kind for kind, words in _PROP_WORDS.items() for word in words.split()}
# An icon owns these words, so a request must say that it wants the prop: "casa para mapa".
_SHARED_WORDS = {"house": "casa casas house houses cabana cabin cottage", "well": "pozo well", "barrel": "barril barriles barrel barrels",
                 "crate": "caja cajas crate crates", "log": "tronco troncos log logs", "lamp": "farol faroles lamp", "campfire": "fogata hoguera campfire bonfire",
                 "chest": "cofre cofres chest chests", "torch": "antorcha antorchas torch torches", "candles": "vela candle",
                 "crystal": "cristal cristales crystal crystals",
                 "bones": "esqueleto esqueletos calavera calaveras craneo skeleton skeletons skull skulls"}
SHARED_PROPS = {word: kind for kind, words in _SHARED_WORDS.items() for word in words.split()}
MAP_TALK = set("mapa map prop props topdown cenital overworld".split())
# Two words that name one thing. The first ones lose their usual meaning.
_PHRASES = tuple((re.compile(rf"\b{pattern}\b"), word) for pattern, word in (
    ("tiendas? (?:de )?campana", "carpa"), ("palm trees?", "palm"), ("(?:pine|fir) trees?", "pine"), ("willow trees?", "willow"), ("oak trees?", "tree"),
    ("(?:dead|bare|leafless) trees?", "arbolseco"), ("arbol(?:es)? (?:secos?|muertos?|pelados?)", "arbolseco"), ("(?:street|post) lamps?", "streetlamp"),
    ("farol(?:es)? (?:de )?calle", "farola"), ("lily pads?", "lilypad"), ("(?:row|rowing|fishing) boats?", "boat"), ("spider webs?", "spiderweb"), ("luz (?:de )?(?:las? )?velas?", "candlelight"),
    ("top down", "topdown")))
MOVING = {"animado", "animada", "animated"}
_WALL_WORDS = {"logs": "tronco troncos madera log logs wood wooden", "stone": "piedra piedras stone stones"}
WALLS = {word: wall for wall, words in _WALL_WORDS.items() for word in words.split()}  # what a house is made of
WALL_NAMES = set(RAISED["wall"].words.split())
CASTLES = set("castillo castillos castle palacio palace fortaleza fortress".split())  # rooms with the same walls
BRICKS = "#a35f4c"  # what the wall of "pared de ladrillo" is made of
STONE_CHROMA = 0.085
_BUILD_WORDS = {"open": "abierto abierta abiertos abiertas open", "closed": "cerrado cerrada closed", "bars": "reja rejas barrotes portcullis bars barred",
                "up": "sube suben subir up", "broken": "roto rota rotos rotas broken", "young": "joven young sapling", "tall": "alto alta tall", "wide": "ancho ancha wide",
                "round": "redondo redonda round", "skeleton": "esqueleto esqueletos skeleton skeletons", "skull": "calavera calaveras craneo skull skulls",
                "crown": "corona crown", "sun": "sol sun", "sword": "espada sword"}
BUILDS = {word: build for build, words in _BUILD_WORDS.items() for word in words.split()}  # versions of a prop
_FILLER = SETS | FLOORS | SCENES | BACKS | SIDE | FIGHT | MAP_TALK | set("rpg juego videojuego game animado animated vista view capas layers".split())

THEMES = {word: name for name, place in LIBRARY.items() for word in place.words.split()}
# A place named alone is a scene: "bosque nevado". A river or a sea alone is a ground.
PLACES = {word for place in LIBRARY.values() for word in place.alone.split()}
_ENGLISH_PLACES = set("village town meadow forest woodland camp campsite beach coast swamp marsh oasis dungeon crypt catacombs cave cavern grotto mine".split())
WINTER = set("nieve snow nevado nevada nevados nevadas snowy invierno winter wintry".split())
FALL = set("otono otonal otonales autumn autumnal fall".split())
BIOME_WORDS = {word: name for name, biome in BIOMES.items() for word in biome.words.split()}


_ON = set("en in on sobre over contra against".split())
_JOIN = _ON | set("de del of y and con with the a an el la los las un una para for al".split())
_GROUND_TALK = _FILLER | set(GROUND_WORDS) | _JOIN | {"madera", "wood", "wooden", "seamless"}


def season_in(words) -> str | None:
    said = set(words)
    return "winter" if WINTER & said else "autumn" if FALL & said else None


def place_in(words) -> str | None:
    """The place of the scene library that a request names. A season without a place is a wood."""
    found = [word for word in words if word in THEMES]
    if found:
        return THEMES[min(found, key=lambda word: word not in PLACES)]
    return "forest" if season_in(words) else None


# English puts the noun last: "stone golem" is not a stone. Spanish puts it first: "piedra gris" is.
_ENGLISH = set("""sea ocean water river lake pond swamp lava magma ice sand beach desert arena dirt path soil earth autumn grass meadow lawn
forest woodland snow cobble cobblestone stone rock pebble pebbles gravel slab slabs tiles flagstone brick bricks planks wood boards tile floor
ground road scene map landscape level atlas terrain pine fir fence flowerpot boulder fern plant flowers flower stump rocks tree oak palm willow
bush shrub reeds cattail lilypad sign signpost streetlamp lamppost tent boat rowboat toadstools house cabin cottage well barrel crate log lamp
campfire bonfire door gate portcullis stairs staircase stairway candle candles brazier statue pillar column banner bones urn vase amphora rubble debris
stalagmite rug carpet cobweb spiderweb chest torch crystal wall walls""".split())


def merged(words: list[str]) -> list[str]:
    """Join the names of two words: "tienda de campaña" is a tent, and "palm tree" is not any tree."""
    text = " ".join(words)
    for pattern, word in _PHRASES:
        text = pattern.sub(word, text)
    return text.split()


def props_in(words: list[str]) -> dict[str, str]:
    """The words that mean a map prop in this request."""
    return {**PROPS, **SHARED_PROPS} if MAP_TALK & set(words) else PROPS


_NOT_A_NAME = {"un", "una", "el", "la", "a", "an", "the", "up", "open", "closed", "broken"} | MOVING | MAP_TALK - SCENES
_NAMES = {**THEMES, **PROPS, **SHARED_PROPS}  # a cave is a place before it is a kind of dark, and candles are a thing before they are a light


def heads(words: list[str]) -> tuple[str, ...]:
    """Words that can name the subject: the first one ("valla de madera") and the last one ("wooden fence")."""
    main = []
    for word in words:
        if word in ("con", "with", "para", "for"):
            break
        if word in _NOT_A_NAME or not main and word in ("de", "del", "of"):
            continue
        main.append(word)
    if not main:
        return ()
    if {"de", "del", "of"} & set(main):
        return (main[0],)
    return (main[-1],) if main[0] in _ENGLISH else (main[0], main[-1])


def is_map_prop(words: list[str], size: int | None, exact: bool = False) -> bool:
    """Whether the prop that ``route_of`` found comes before an icon or a plant of the same name.

    Only a loose rock is an icon first, and a tree of 16 pixels, because a map tree needs 32. ``exact`` tells that an icon has the
    longer name: "planta medicinal" is more than a plant.
    """
    words = merged(words)
    kind = next((PROPS[word] for word in heads(words) if word in PROPS), None)
    return bool(MAP_TALK & set(words)) or not exact and kind not in (None, "rock") and not (kind == "tree" and size == 16)


def grounds_in(words: list[str]) -> list[str]:
    """Grounds named in a request, in order. "Camino de piedra" is a stone path, so its material wins over the word path."""
    found = [GROUND_WORDS[word] for word in words if word in GROUND_WORDS]
    if any(word in words for word in ("madera", "wood", "wooden")) and FLOORS & set(words):
        found = ["planks", *found]
    if "dirt" in found and len(set(found)) > 1 and {"cobble", "pebbles", "slabs", "brick", "planks"} & set(found) \
            and not {"tierra", "dirt", "soil", "earth"} & set(words):
        found = [name for name in found if name != "dirt"]
    if {"playa", "beach"} & set(words):
        found = [name for name in found if name != "sand"] + ["sand", "sea"]
    return list(dict.fromkeys(found))


def pair_in(words: list[str]) -> tuple[str, str] | None:
    """The two grounds of a tileset request; one ground gets its usual neighbor."""
    found = grounds_in(split_mood(words)[0])
    if not found:
        return None
    return (found[0], found[1]) if len(found) > 1 else (found[0], PARTNER.get(found[0], "grass"))


def _color_words(words: list[str]) -> list[str]:
    """The same words with the colors in the form that the tool knows: "rosas", "azules"."""
    return [next((form for form in (word, word[:-1], word[:-2]) if form in COLOR_WORDS), word) for word in words]


def _stone_color(code: str) -> str:
    """A named color on stone, which is never as vivid as cloth."""
    light, chroma, hue = to_oklch(parse_color(code))
    return "#{:02x}{:02x}{:02x}".format(*_from_oklch(light, min(chroma, STONE_CHROMA), hue)[:3])


def _names_a_room(words: Iterable[str]) -> bool:
    return any(word in WALL_NAMES | CASTLES or THEMES.get(word) == "dungeon" for word in words)


def _is_a_wall(words: list[str]) -> bool:
    """"Pared de ladrillo" is one, "hiedra en la pared" is not."""
    stop = next((k for k, word in enumerate(words) if word in _ON), len(words))
    return bool(WALL_NAMES & set(heads(words[:stop])))


def room_in(words: list[str]) -> tuple[dict[str, Any], list[str]] | None:
    """What the tiles of a place with walls are made of, and the words that they cannot show. None when a request names no such place.

    "Mazmorra con lava" has lava in its canals, "muro sobre hierba" stands on grass, and the brick of "pared de ladrillo" is its wall.
    """
    words = _color_words(split_mood(merged(words), _NAMES)[0])
    if not _names_a_room(words):
        return None
    talk = _FILLER | _JOIN | MOVING | WALL_NAMES | CASTLES | set(LIBRARY["dungeon"].words.split()) | set("piedra piedras stone stones".split())
    grounds, floor_said = [name for name in grounds_in([word for word in words if word not in talk - FLOORS]) if name != FLOOR], FLOORS & set(words)
    floor = next((name for name in grounds if name not in DOWN and (floor_said or name not in ("brick", "planks"))), FLOOR)
    lower = [name for name in grounds if name in DOWN]
    color = next((word for word in words if word in COLOR_WORDS), None)
    wall = _stone_color(COLOR_WORDS[color]) if color else BRICKS if "brick" in grounds and floor != "brick" else None
    shown = {word for word, name in GROUND_WORDS.items() if name in (floor, *lower) or wall and name == "brick"} | {color}
    return {"floor": floor, "liquids": [name for name in lower if name != "pit"] if lower else ["water", "lava"], "pit": not lower or "pit" in lower,
            "colors": {"wall": wall} if wall else {}}, [word for word in words if word not in talk | shown]


def landscape_in(words: list[str]) -> tuple[dict, list[str]]:
    """The fields of the landscape op that a request names, and the words it cannot draw."""
    words, hour = split_mood(words)
    said = set(words)
    season = season_in(words)
    biome = next((BIOME_WORDS[word] for word in words if word in BIOME_WORDS), "mountains" if season == "winter" else None)
    found = {"biome": biome, "hour": hour if hour in AIRS else None, "season": season, "floor": FIGHT_FLOOR if FIGHT & said else None}
    known = _FILLER | set(BIOME_WORDS) | WINTER | FALL | MOVING | _JOIN
    return {key: value for key, value in found.items() if value is not None}, [word for word in words if word not in known]


def _is_landscape(words: list[str], names: set[str], hour: str | None) -> bool:
    """A background or a side view of a place outdoors. Places that also have a map from above need one of those words."""
    said, fields = set(words), landscape_in(words)[0]
    if said & (SIDE | BACKS):
        return "biome" in fields
    alone = [word for word in names if word in BIOME_WORDS and not BIOMES[BIOME_WORDS[word]].shared]
    return bool(alone) and said <= _GROUND_TALK | set(BIOME_WORDS) | WINTER | FALL | MOVING and (hour is not None or not grounds_in(words))


def _is_scene(words: list[str], names: set[str]) -> bool:
    """A place named without saying "map". It is first in Spanish ("bosque encantado") and last in English ("haunted forest")."""
    if not names & PLACES or set(words) & FLOORS:
        return False
    main = [word for word in words if word not in _NOT_A_NAME]
    if {"de", "del", "of"} & set(main):
        return main[0] in PLACES
    return main[0] in PLACES - _ENGLISH_PLACES or main[-1] in _ENGLISH_PLACES or set(words) <= _GROUND_TALK | set(THEMES) | set(PROPS) | WINTER | FALL | MOVING


def route_of(words: list[str]) -> str | None:
    """room, tileset, floor, scene, landscape, backdrop, prop or None when the request is about something else."""
    words, hour = split_mood(merged(words), _NAMES)
    names = set(heads(words))
    stop = next((k for k, word in enumerate(words) if word in ("con", "with")), len(words))
    if _is_landscape(words[:stop], names, hour):
        return "landscape"
    if set(words[:stop]) & BACKS:
        return "backdrop"
    if _is_a_wall(words) or names & SETS and _names_a_room(words):
        return "room"
    if names & SETS and grounds_in(words):
        return "tileset"
    if names & SCENES and place_in(words) and not names & set(props_in(words)):
        return "scene"
    if _is_scene(words[:stop], names):
        return "scene"
    if names & set(props_in(words)):
        return "prop"
    if (names & FLOORS or names & set(GROUND_WORDS)) and grounds_in(words) and set(words) <= _GROUND_TALK | set(COLOR_WORDS):
        return "floor"
    return None


def names_a_place(words: list[str]) -> bool:
    """Whether a request is about a whole picture that somebody walks through or looks into."""
    return route_of(words) in ("scene", "landscape", "backdrop") or bool((SCENES | SIDE | BACKS) & set(heads(merged(words))))


def place_names() -> list[str]:
    """The words of each place that the tool can draw, from above and from the side."""
    return [place.words for place in LIBRARY.values()] + [biome.words for biome in BIOMES.values()]


def world_spec(route: str, words: list[str], size: int, *, palette="cozy24", light="warm"):
    """Return the spec and the request words it could not honor."""
    words, hour = split_mood(merged(words), _NAMES)
    words = _color_words(words)
    color = next((word for word in words if word in COLOR_WORDS and word not in GROUND_WORDS), None)
    known = _FILLER | set(GROUND_WORDS) | {color, "madera", "wood", "wooden"} | _JOIN
    base = {"fresh": True, "palette": palette, "style": "lineless", "auto_pad": False, **({"mood": hour} if hour else {})}
    moving = bool(MOVING & set(words))
    known |= MOVING
    if route == "backdrop":
        kinds = {word: kind for kind, names in _BACK_WORDS.items() for word in names.split()}
        kind = next((kinds[word] for word in words if word in kinds), "flow")
        op = {"op": "backdrop", "kind": kind, "color": COLOR_WORDS.get(color, BACKDROPS[kind]), "contrast": 0.6, "seed": 0, "animate": moving}
        spec, known = {"width": 240, "height": 136, **base, "ops": [op]}, known | set(kinds)
    elif route == "scene":
        name = place_in(words)
        liquid = next((GROUND_WORDS[word] for word in words if GROUND_WORDS.get(word) in LIQUIDS), None) if "w" in "".join(LIBRARY[name].rows) else None
        spec = {**place_spec(name, season_in(words), moving, liquid), **base}
        drawn, grounds = {op["kind"] for op in spec["ops"][1:]}, {LEGEND.get(mark) for mark in "".join(spec["ops"][0]["rows"])}
        known -= {word for word, ground in GROUND_WORDS.items() if ground not in grounds}
        known |= set(LIBRARY[name].words.split()) | WINTER | FALL | {word for word, kind in (*PROPS.items(), *SHARED_PROPS.items()) if kind in drawn}
    elif route == "prop":
        names = props_in(words)
        kind = next(names[name] for name in (*heads(words), *words) if name in names)
        wide, tall = PROP_KINDS[kind].size
        op = {"op": "scenery", "kind": kind, "light": light, "seed": 0}
        if color:
            op["accent" if kind in ("pot", "flowers", "lily", "boat") else "color"] = COLOR_WORDS[color]
        elif FALL & set(words) and kind in ("tree", "bush"):
            op["color"] = GOLD[0]
        if WINTER & set(words):
            op["snow"] = True
        if moving and PROP_KINDS[kind].moves:
            op["animate"] = True
        made_of = next((word for word in words if word in WALLS), None) if kind == "house" else None
        if made_of:
            op["wall"] = WALLS[made_of]
            known.add(made_of)
        version = next((word for word in words if BUILDS.get(word) in PROP_KINDS[kind].builds), None)
        if version:
            op["build"] = BUILDS[version]
            known.add(version)
        ops = [op]
        if kind == "fence":  # a short run says fence; one post alone does not
            ops = [{**op, "x": 16 * k, "links": links} for k, links in enumerate((2, 10, 8))]
        spec = {"width": wide if len(ops) == 1 else 16 * len(ops), "height": tall, **base, "ops": ops}
        shown = {kind, "flowers"} if kind == "pot" else {kind}
        known |= {name for name in names if names[name] in shown} | WINTER | (FALL if kind in ("tree", "bush") else set())
    else:
        found = grounds_in(words)
        op = {"op": "terrain", "kind": "tile", "ground": found[0], "tile_size": size, "variant": int(found[0] != "planks"), "seed": 0, "animate": moving}
        if color:
            op["colors"] = {found[0]: COLOR_WORDS[color]}
        spec = {"width": size, "height": size, **base, "ops": [op]}
        if len(found) > 1:
            known -= {word for word, name in GROUND_WORDS.items() if name in found[1:]}
    if not moving:
        spec["ops"][0].pop("animate", None)
    return spec, [word for word in words if word not in known]
