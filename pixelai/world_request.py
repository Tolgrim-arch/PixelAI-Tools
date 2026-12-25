"""Turn "tileset de playa", "camino de piedra" or "fondo de combate" into a terrain, prop, scene or backdrop spec."""

from __future__ import annotations

from pixelai.backdrop import KINDS as BACKDROPS
from pixelai.ground import GROUNDS
from pixelai.item_library import COLOR_WORDS
from pixelai.sizing import MAX_SIZE

GROUND_WORDS = {word: name for name, ground in GROUNDS.items() for word in ground.words.split()}
# The ground each one meets most often in a game.
PARTNER = {"sea": "sand", "water": "grass", "swamp": "forest", "lava": "dirt", "ice": "snow", "sand": "sea", "snow": "dirt",
           "grass": "dirt", "forest": "dirt", "autumn": "dirt", "dirt": "grass"}
SETS = set("tileset tilesets autotile atlas transicion transition terreno terrain".split())
FLOORS = set("suelo piso floor ground tile tiles baldosa textura texture camino sendero path road".split())
SCENES = set("escena scene escenario mapa map paisaje landscape nivel level".split())
BACKS = set("fondo backdrop background battleback".split())
_BACK_WORDS = {"flow": "flujo flow marmol fuego fire sueno dream", "swirl": "remolino espiral swirl spiral vortice vortex magia magic",
               "rays": "rayos rays sunburst jefe boss duelo duel", "ridges": "montana montanas mountains hills colinas exterior outdoors bosque forest"}
_PROP_WORDS = {"pine": "pino pinos pine pines abeto abetos fir conifera", "fence": "valla cerca fence vallado", "pot": "maceta macetas flowerpot",
               "rock": "roca rocas rock rocks boulder penasco", "fern": "helecho fern agave planta plant", "flowers": "flores flowers flor flower",
               "stump": "tocon stump"}
PROPS = {word: kind for kind, words in _PROP_WORDS.items() for word in words.split()}
SIZES = {"pine": (1, 1.5), "pot": (0.75, 1), "stump": (1, 0.9)}
MOVING = {"animado", "animada", "animated"}
_FILLER = SETS | FLOORS | SCENES | BACKS | set("combate battle rpg juego game animado animated pelea fight".split())

# Two cells is the narrowest path or river that keeps its shape. Letters: see terrain in pixelai guide.
_SCENES = {
    "beach": (["gggggggggggg", "gggggggggggg", "gsssssssgggg", "ssssssssssss", "ssssssss==ss", "~~ssssss==~~", "~~~~ss~~==~~", "~~~~~~~~~~~~"],
              [("tree", 6, -10, 64, 80), ("tree", 300, -20, 64, 80), ("bush", 236, 28, 36, 30), ("fern", 88, 62, 24, 22), ("rock", 24, 122, 32, 28),
               ("rock", 330, 112, 24, 20), ("fern", 290, 92, 24, 22)]),
    "meadow": (["ggggggggggww", "gggggggggwww", "ddddggggwwww", "ddddddggwwwg", "ggggddggwwwg", "ggggddddgggg", "ggggddddgggg", "gggggddggggg"],
               [("pine", 4, -18, 56, 84), ("pine", 52, -26, 56, 84), ("tree", 196, -12, 64, 80), ("bush", 140, 58, 36, 30), ("flowers", 74, 140, 32, 24),
                ("fence", 0, 156, 32, 32), ("fence", 32, 156, 32, 32), ("fence", 64, 156, 32, 32), ("rock", 300, 150, 32, 28), ("tree", 300, 170, 64, 80),
                ("stump", 20, 214, 28, 26)]),
    "forest": (["ffffffffffff", "fffffffggfff", "fffggggggggf", "ddddddgggggf", "ddddddddddgg", "ffggggdddddd", "ffffggggdddd", "ffffffffffff"],
               [("pine", 0, -24, 56, 84), ("pine", 44, -16, 56, 84), ("pine", 110, -30, 56, 84), ("pine", 316, -20, 56, 84), ("tree", 238, -18, 64, 80),
                ("stump", 200, 74, 28, 26), ("fern", 150, 66, 24, 22), ("bush", 60, 152, 36, 30), ("pine", 4, 160, 56, 84), ("pine", 232, 168, 56, 84),
                ("rock", 180, 176, 32, 28)]),
    "village": (["gggggggggggg", "ggggccccgggg", "gggccccccggg", "ddddcccccddd", "ddddcccccddd", "gggccccccggg", "ggggddddgggg", "gggggddggggg"],
                [("tree", 10, -8, 64, 80), ("tree", 306, -14, 64, 80), ("pot", 118, 38, 24, 32), ("pot", 242, 38, 24, 32), ("fence", 0, 160, 32, 32),
                 ("fence", 32, 160, 32, 32), ("fence", 320, 160, 32, 32), ("fence", 352, 160, 32, 32), ("flowers", 262, 196, 32, 24), ("bush", 56, 208, 36, 30)]),
}
_THEMES = {"beach": "playa beach costa coast mar sea isla", "forest": "bosque forest woodland otono autumn nieve snow nevado pantano swamp invierno winter",
           "village": "pueblo village plaza aldea town square", "meadow": "pradera meadow campo rio river lago lake field"}
# A place named alone is a scene: "bosque nevado". A river or a sea alone is a ground.
PLACES = set("playa beach costa coast bosque forest woodland pantano swamp pueblo village plaza aldea town pradera meadow".split())
WINTER = set("nieve snow nevado nevada snowy invierno winter".split())
FALL = set("otono otonal autumn autumnal".split())
THEMES = {word: name for name, words in _THEMES.items() for word in words.split()}


_GROUND_TALK = _FILLER | set(GROUND_WORDS) | set("de del of y and con with the a el la un una madera wood wooden seamless animated".split())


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
    found = grounds_in(words)
    if not found:
        return None
    return (found[0], found[1]) if len(found) > 1 else (found[0], PARTNER.get(found[0], "grass"))


def route_of(words: list[str]) -> str | None:
    """tileset, floor, scene, backdrop, prop or None when the request is about something else."""
    names = set(heads(words))
    stop = next((k for k, word in enumerate(words) if word in ("con", "with")), len(words))
    if set(words[:stop]) & BACKS:
        return "backdrop"
    if names & SETS and grounds_in(words):
        return "tileset"
    if names & SCENES and set(words) & set(THEMES):
        return "scene"
    if names & PLACES and not set(words) & FLOORS and set(words) <= _GROUND_TALK | set(THEMES) | set(PROPS) | WINTER | FALL | MOVING:
        return "scene"
    if names & set(PROPS):
        return "prop"
    if (names & FLOORS or names & set(GROUND_WORDS)) and grounds_in(words) and set(words) <= _GROUND_TALK | set(COLOR_WORDS):
        return "floor"
    return None


def world_spec(route: str, words: list[str], size: int, *, palette="cozy24", light="warm"):
    """Return the spec and the request words it could not honor."""
    words = [word[:-1] if word not in COLOR_WORDS and word[:-1] in COLOR_WORDS else word for word in words]  # "flores rosas"
    color = next((word for word in words if word in COLOR_WORDS and word not in GROUND_WORDS), None)
    known = _FILLER | set(GROUND_WORDS) | {color, "madera", "wood", "wooden"}
    base = {"fresh": True, "palette": palette, "style": "lineless", "auto_pad": False}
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
        ops = [{"op": "terrain", "kind": "map", "tile_size": 32, "rows": rows, "seed": 1, "animate": moving}]
        for seed, (kind, x, y, w, h) in enumerate(sorted(props, key=lambda prop: prop[2] + prop[4])):
            prop = {"op": "scenery", "kind": kind, "x": x, "y": y, "w": w, "h": h, "seed": seed}
            if kind == "fence":
                prop["links"] = 10
            if winter:  # no green crowns in a winter map: conifers and bare ground
                prop.update({"snow": True, **({"kind": "pine"} if kind == "tree" else {"kind": "rock"} if kind in ("fern", "flowers") else {})})
            if tint and kind in ("tree", "bush"):
                prop["color"] = tint
            ops.append(prop)
        spec, known = {"width": 384, "height": 256, **base, "ops": ops}, known | set(THEMES) | WINTER | FALL
    elif route == "prop":
        word = next(name for name in heads(words) if name in PROPS)
        wide, tall = SIZES.get(PROPS[word], (1, 1))
        fit = min(1, MAX_SIZE / (size * max(wide, tall)))  # a tall pine is narrower at 32, never longer
        wide, tall = wide * fit, tall * fit
        op = {"op": "scenery", "kind": PROPS[word], "light": light, "seed": 0}
        if color:
            op["accent" if PROPS[word] in ("pot", "flowers") else "color"] = COLOR_WORDS[color]
        if PROPS[word] == "fence":
            op["links"] = 10
        spec, known = {"width": round(size * wide), "height": round(size * tall), **base, "ops": [op]}, known | set(PROPS)
    else:
        found = grounds_in(words)
        op = {"op": "terrain", "kind": "tile", "ground": found[0], "tile_size": size, "seed": 0, "animate": moving}
        if color:
            op["colors"] = {found[0]: COLOR_WORDS[color]}
        spec = {"width": size, "height": size, **base, "ops": [op]}
        if len(found) > 1:
            known -= {word for word, name in GROUND_WORDS.items() if name in found[1:]}
    if not moving:
        spec["ops"][0].pop("animate", None)
    return spec, [word for word in words if word not in known]
