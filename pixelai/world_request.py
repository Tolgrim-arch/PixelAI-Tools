"""Turn "tileset de playa", "camino de piedra" or "fondo de montañas" into a terrain, prop, scene, landscape or backdrop spec."""

from __future__ import annotations

from pixelai.backdrop import KINDS as BACKDROPS
from pixelai.ground import GROUNDS
from pixelai.item_library import COLOR_WORDS
from pixelai.landscape_biomes import BIOMES
from pixelai.landscape_sky import AIRS
from pixelai.mood import split_mood
from pixelai.scenery import KINDS as PROP_KINDS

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
_PROP_WORDS = {"pine": "pino pinos pine pines abeto abetos fir conifera", "fence": "valla cerca fence vallado", "pot": "maceta macetas flowerpot",
               "rock": "roca rocas rock rocks boulder penasco", "fern": "helecho fern agave planta plant", "flowers": "flores flowers flor flower",
               "stump": "tocon stump", "bridge": "puente bridge muelle dock pier embarcadero"}
PROPS = {word: kind for kind, words in _PROP_WORDS.items() for word in words.split()}
MOVING = {"animado", "animada", "animated"}
_FILLER = SETS | FLOORS | SCENES | BACKS | SIDE | FIGHT | set("rpg juego videojuego game animado animated vista view capas layers".split())

# Two cells of 16 pixels is the narrowest path or river that keeps its shape. Letters: see terrain in pixelai guide.
# Layout: trees frame the view and overlap in groups, one place catches the eye, the middle stays open to walk.
_SCENES = {
    "beach": (["ggggggggggggggg", "ggggggggggggggg", "gsssggggggsssgg", "sssssssssssssss", "sssssssssssssss", "sssssssssssssss",
               "~~ssssssssss~~~", "~~~~sssss~~~~~~", "~~~~~~~~~~~~~~~", "~~~~~~~~~~~~~~~"],
              [("tree", -6, -8), ("tree", 18, -14), ("tree", 192, -10), ("tree", 214, 2), ("bush", 50, 8), ("bush", 172, 10), ("flowers", 118, 10),
               ("fern", 74, 30), ("fern", 150, 34), ("rock", 6, 76), ("rock", 222, 74), ("fern", 206, 64), ("bridge", 164, 82, 32, 64)]),
    "meadow": (["ggggggggggggwww", "gggggggggggwwww", "ggggggggggwwwww", "ddddddggggwwwww", "dddddddgggwwwgg", "gggggdddggggggg", "gggggdddddggggg",
                "ggggggddddggggg", "gggggggddgggggg", "gggggggddgggggg"],
               [("pine", -4, -2), ("pine", 18, -10), ("pine", 40, 2), ("tree", 104, -8), ("tree", 128, 2), ("bush", 84, 24), ("flowers", 112, 52),
                ("rock", 148, 66), ("fern", 166, 70), ("fence", 0, 84), ("fence", 16, 84), ("fence", 32, 84), ("fence", 48, 84), ("stump", 18, 112), ("flowers", 40, 124),
                ("flowers", 172, 96), ("tree", 184, 84), ("tree", 208, 98), ("bush", 168, 126), ("rock", 62, 136)]),
    "forest": (["fffffffffffffff", "fffffffffffffff", "ffffffgggggffff", "ffffggggggggfff", "dddddgggggggggg", "ddddddddggggggg", "ffggddddddddddd",
                "fffgggggddddddd", "ffffggggggfffff", "fffffffffffffff"],
               [("pine", -8, -6), ("pine", 12, -12), ("pine", 32, -4), ("pine", 56, -12), ("tree", 80, -10), ("pine", 134, -12), ("tree", 158, -8), ("pine", 184, -10),
                ("pine", 206, -2), ("pine", 0, 22), ("bush", 66, 26), ("stump", 118, 46), ("fern", 100, 40), ("flowers", 146, 50), ("rock", 186, 42), ("tree", 214, 34),
                ("fern", 34, 108), ("pine", -4, 108), ("pine", 18, 124), ("bush", 58, 120), ("rock", 90, 122), ("tree", 150, 124), ("pine", 178, 118), ("pine", 204, 126)]),
    "village": (["ggggggggggggggg", "ggggggggggggggg", "gggggcccccggggg", "ggggcccccccgggg", "ddddcccccccdddd", "ddddcccccccdddd", "ggggcccccccgggg",
                 "gggggcccccggggg", "ggggggdddgggggg", "ggggggdddgggggg"],
                [("tree", 2, -6), ("tree", 26, 4), ("tree", 184, -2), ("tree", 208, 6), ("pot", 68, 20), ("pot", 156, 20), ("bush", 100, 4), ("bush", 120, 6),
                 ("flowers", 48, 44), ("flowers", 184, 42), ("fence", 0, 98), ("fence", 16, 98), ("fence", 32, 98), ("fence", 48, 98), ("fence", 176, 98), ("fence", 192, 98),
                 ("fence", 208, 98), ("fence", 224, 98), ("pot", 66, 104), ("pot", 158, 104), ("tree", 8, 112), ("stump", 52, 128), ("bush", 164, 134), ("tree", 200, 116)]),
}
_THEMES = {"beach": "playa beach costa coast mar sea isla", "forest": "bosque forest woodland otono autumn nieve snow nevado pantano swamp invierno winter",
           "village": "pueblo village plaza aldea town square", "meadow": "pradera meadow campo rio river lago lake field"}
# A place named alone is a scene: "bosque nevado". A river or a sea alone is a ground.
PLACES = set("playa beach costa coast bosque forest woodland pantano swamp pueblo village plaza aldea town pradera meadow".split())
WINTER = set("nieve snow nevado nevada nevados nevadas snowy invierno winter wintry".split())
FALL = set("otono otonal otonales autumn autumnal fall".split())
THEMES = {word: name for name, words in _THEMES.items() for word in words.split()}
BIOME_WORDS = {word: name for name, biome in BIOMES.items() for word in biome.words.split()}


_JOIN = set("de del of y and con with the a an el la los las un una en in para for al".split())
_GROUND_TALK = _FILLER | set(GROUND_WORDS) | _JOIN | {"madera", "wood", "wooden", "seamless"}


def _themed(rows, words):
    """Swap grounds for a season: the drawing of the map stays the same."""
    swap, tint = {}, None
    if WINTER & words:
        swap, tint = {"f": "n", "g": "n"}, None
    elif FALL & words:
        swap, tint = {"f": "a", "g": "a"}, "#d98a3a"
    elif {"pantano", "swamp"} & words:
        swap, tint = {"d": "m", "g": "f"}, None
    return ["".join(swap.get(mark, mark) for mark in row) for row in rows], tint


# English puts the noun last: "stone golem" is not a stone. Spanish puts it first: "piedra gris" is.
_ENGLISH = set("""sea ocean water river lake pond swamp lava magma ice sand beach desert arena dirt path soil earth autumn grass meadow lawn
forest woodland snow cobble cobblestone stone rock pebble pebbles gravel slab slabs tiles flagstone brick bricks planks wood boards tile floor
ground road scene map landscape level atlas terrain pine fir fence flowerpot boulder fern plant flowers flower stump rocks""".split())


def heads(words: list[str]) -> tuple[str, ...]:
    """Words that can name the subject: the first one ("valla de madera") and the last one ("wooden fence")."""
    main = []
    for word in words:
        if word in ("con", "with"):
            break
        if word not in {"un", "una", "el", "la", "a", "an", "the"} | MOVING:
            main.append(word)
    if not main:
        return ()
    if {"de", "del", "of"} & set(main):
        return (main[0],)
    return (main[-1],) if main[0] in _ENGLISH else (main[0], main[-1])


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


def landscape_in(words: list[str]) -> tuple[dict, list[str]]:
    """The fields of the landscape op that a request names, and the words it cannot draw."""
    words, hour = split_mood(words)
    said = set(words)
    season = "winter" if WINTER & said else "autumn" if FALL & said else None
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


def route_of(words: list[str]) -> str | None:
    """tileset, floor, scene, landscape, backdrop, prop or None when the request is about something else."""
    words, hour = split_mood(words)
    names = set(heads(words))
    stop = next((k for k, word in enumerate(words) if word in ("con", "with")), len(words))
    if _is_landscape(words[:stop], names, hour):
        return "landscape"
    if set(words[:stop]) & BACKS:
        return "backdrop"
    if names & SETS and grounds_in(words):
        return "tileset"
    if names & SCENES and set(words) & set(THEMES):
        return "scene"
    if names & PLACES and not set(words[:stop]) & FLOORS and set(words[:stop]) <= _GROUND_TALK | set(THEMES) | set(PROPS) | WINTER | FALL | MOVING:
        return "scene"
    if names & set(PROPS):
        return "prop"
    if (names & FLOORS or names & set(GROUND_WORDS)) and grounds_in(words) and set(words) <= _GROUND_TALK | set(COLOR_WORDS):
        return "floor"
    return None


def world_spec(route: str, words: list[str], size: int, *, palette="cozy24", light="warm"):
    """Return the spec and the request words it could not honor."""
    words, hour = split_mood(words)
    words = [next((form for form in (word, word[:-1], word[:-2]) if form in COLOR_WORDS), word) for word in words]  # rosas, azules
    color = next((word for word in words if word in COLOR_WORDS and word not in GROUND_WORDS), None)
    known = _FILLER | set(GROUND_WORDS) | {color, "madera", "wood", "wooden"}
    base = {"fresh": True, "palette": palette, "style": "lineless", "auto_pad": False, **({"mood": hour} if hour else {})}
    moving = bool(MOVING & set(words))
    known |= MOVING
    if route == "backdrop":
        kinds = {word: kind for kind, names in _BACK_WORDS.items() for word in names.split()}
        kind = next((kinds[word] for word in words if word in kinds), "flow")
        op = {"op": "backdrop", "kind": kind, "color": COLOR_WORDS.get(color, BACKDROPS[kind]), "contrast": 0.6, "seed": 0, "animate": moving}
        spec, known = {"width": 240, "height": 136, **base, "ops": [op]}, known | set(kinds)
    elif route == "scene":
        rows, props = _SCENES[THEMES[min((word for word in words if word in THEMES), key=lambda word: word not in PLACES)]]
        rows, tint = _themed(rows, set(words))
        winter = any("n" in row for row in rows)
        ops = [{"op": "terrain", "kind": "map", "tile_size": 16, "rows": rows, "seed": 1, "animate": moving}]
        for seed, (kind, x, y, *box) in enumerate(sorted(props, key=lambda prop: (prop[0] != "bridge", prop[2] + PROP_KINDS[prop[0]][0][1]))):
            if winter:  # no green crowns in a winter map: conifers and bare ground
                kind = {"tree": "pine", "fern": "rock", "flowers": "rock"}.get(kind, kind)
            prop = {"op": "scenery", "kind": kind, "x": x, "y": y, "seed": seed, **dict(zip("wh", box))}
            if kind == "fence":
                prop["links"] = 10
            if winter and kind != "bridge":
                prop["snow"] = True
            if tint and kind in ("tree", "bush"):
                prop["color"] = tint
            ops.append(prop)
        spec, known = {"width": 16 * len(rows[0]), "height": 16 * len(rows), **base, "ops": ops}, known | set(THEMES) | WINTER | FALL
    elif route == "prop":
        word = next(name for name in heads(words) if name in PROPS)
        wide, tall = PROP_KINDS[PROPS[word]][0]
        op = {"op": "scenery", "kind": PROPS[word], "light": light, "seed": 0}
        if color:
            op["accent" if PROPS[word] in ("pot", "flowers") else "color"] = COLOR_WORDS[color]
        ops = [op]
        if PROPS[word] == "fence":  # a short run says fence; one post alone does not
            ops = [{**op, "x": 16 * k, "links": links} for k, links in enumerate((2, 10, 8))]
        spec, known = {"width": wide if len(ops) == 1 else 16 * len(ops), "height": tall, **base, "ops": ops}, known | set(PROPS)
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
