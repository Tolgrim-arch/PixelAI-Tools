"""What each kind of place is made of, as a painter writes it down before mixing.

The first material covers most of the picture, the second answers it, and the third is the accent. The light tints every
light tone and the shade every dark one. ``dark`` and ``bright`` are the lightness of the two ends where all ramps meet.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Place:
    words: str  # how people ask for it, without accents
    light: str
    shade: str
    dark: float
    bright: float
    colors: dict[str, str]  # material and its middle tone
    scene: tuple[str, str | None]  # map that shows it: a place of the scene library and its season
    land: dict[str, str]  # landscape that shows it
    rules: bool = False  # its words tell how a place is, so they win: a snowy forest is snow


PLACES = {
    "autumn": Place("otono otonal otonales autumn autumnal fall octubre october", "#ffe0a8", "#4f3f86", 0.17, 0.97,
                    {"leaf": "#c9702f", "soil": "#6e4440", "water": "#4b8f92", "grass": "#9a9a48", "roof": "#a93a35", "gold": "#e6b04a", "stone": "#93897f"},
                    ("forest", "autumn"), {"biome": "forest", "season": "autumn"}, True),
    "snow": Place("nieve snow nevado nevada nevados nevadas snowy invierno winter invernal hielo ice helado helada frozen glaciar glacier artico arctic tundra navidad christmas",
                  "#f4f8ff", "#4a5cb4", 0.18, 0.985,
                  {"ice": "#b4cfe6", "leaf": "#3f6f74", "gold": "#f0913f", "stone": "#7a86a6", "wood": "#6b5560", "water": "#4a83bd", "roof": "#b5494f"},
                  ("village", "winter"), {"biome": "mountains", "season": "winter"}, True),
    "haunted": Place("embrujado embrujada embrujados haunted fantasma fantasmas ghost ghosts halloween cementerio graveyard cemetery terror horror vampiro vampire "
                     "gotico gotica gothic bruja brujas witch witches maldito maldita cursed", "#ded6f2", "#352f78", 0.13, 0.93,
                     {"stone": "#645d80", "leaf": "#4b6660", "gold": "#f0892f", "grass": "#66754f", "wood": "#514052", "magic": "#7fdcd2", "cloth": "#7a4f9a", "roof": "#9a3b55"},
                     ("swamp", None), {"biome": "forest", "hour": "dusk"}, True),
    "crystal": Place("cristal cristales crystal crystals gema gemas gem gems gruta grotto amatista amethyst", "#d2f4ff", "#3f3390", 0.13, 0.97,
                     {"stone": "#5d5585", "soil": "#54466a", "magic": "#45d6dc", "water": "#4272c4", "gold": "#ea86b6", "leaf": "#4aa58c", "sand": "#c0a8c8"},
                     ("forest", None), {"biome": "mountains", "hour": "night"}, True),
    "volcano": Place("volcan volcanes volcano volcanico volcanica volcanic lava magma infierno infernal hell inferno fuego fire ceniza ash demonio demonios demon demons",
                     "#ffcf8c", "#3f345c", 0.12, 0.96,
                     {"stone": "#55484f", "soil": "#7c3f38", "gold": "#f8812f", "roof": "#d63c2b", "sand": "#a39086", "grass": "#7d7046", "wheat": "#ffc652"},
                     ("oasis", None), {"biome": "mountains", "hour": "sunset"}, True),
    "candy": Place("dulce dulces candy caramelo caramelos sweets pastel pasteles kawaii unicornio unicornios unicorn arcoiris rainbow hada hadas fairy",
                   "#fff2f4", "#7a5fc8", 0.33, 0.985,
                   {"cloth": "#f597ba", "water": "#a3d8f0", "magic": "#b45fd0", "grass": "#9be0b8", "sand": "#ffe0b0", "roof": "#ef6f8e", "wood": "#a8685c", "gold": "#ffcb66", "stone": "#c8bfe6"},
                   ("village", None), {"biome": "hills"}, True),
    "neon": Place("neon cyberpunk synthwave arcade ciberpunk discoteca disco", "#b8f0ff", "#2f2288", 0.12, 0.97,
                  {"stone": "#3f3d78", "cloth": "#355fb0", "magic": "#ff4f9f", "water": "#35d8e6", "gold": "#ffd84f", "metal": "#7f8cc6", "grass": "#2f9c94", "roof": "#a83a86"},
                  ("village", None), {"biome": "coast", "hour": "night"}, True),
    "space": Place("espacio espacial espaciales space estacion station nave naves spaceship planeta planetas planet planets alien aliens marte mars scifi futurista "
                   "futuristic laboratorio laboratory lab robot robots tecnologia tech technology", "#dcecff", "#2c3576", 0.13, 0.975,
                   {"metal": "#7d8bab", "cloth": "#3f5288", "gold": "#ff9440", "stone": "#5c6484", "water": "#3fc4d6", "roof": "#c8455a", "magic": "#8a6fe0", "leaf": "#4fa08a", "sand": "#cbb9a4"},
                   ("village", None), {"biome": "desert", "hour": "night"}, True),
    "sea": Place("submarino submarina submarinos underwater undersea profundidades arrecife arrecifes reef coral corales atlantida atlantis oceano ocean", "#d0fff2", "#2a429a", 0.15, 0.96,
                 {"water": "#2b82b0", "stone": "#56708f", "roof": "#f27a5c", "leaf": "#2f8a78", "sand": "#d5cfa8", "magic": "#a878d8", "gold": "#efb95a"},
                 ("beach", None), {"biome": "coast"}, True),
    "blossom": Place("cerezo cerezos sakura cherry blossom blossoms primavera spring japon japan japones japonesa japanese", "#fff0e6", "#5b55a8", 0.19, 0.985,
                     {"leaf": "#ee9cb4", "grass": "#86b963", "roof": "#c8443f", "wood": "#7a5650", "stone": "#9b9bb2", "water": "#6db4cf", "sand": "#ecd6b4", "gold": "#efb650"},
                     ("village", None), {"biome": "hills"}, True),
    "desert": Place("desierto desert dunas dunes oasis sahara egipto egypt piramide piramides pyramid pyramids canyon oeste western sabana savanna", "#ffeabc", "#6a3f80", 0.18, 0.97,
                    {"sand": "#dfae68", "soil": "#b5623f", "water": "#3aa39a", "grass": "#7f9150", "stone": "#a4887c", "roof": "#8f3b3c", "gold": "#f0c053", "wood": "#7d523f"},
                    ("oasis", None), {"biome": "desert"}),
    "beach": Place("playa playas beach costa coast isla islas island islands tropical caribe caribbean verano summer pirata piratas pirate pirates mar sea", "#fff3d0", "#3457a8", 0.18, 0.98,
                   {"water": "#35a9cc", "sand": "#edd09a", "roof": "#f06d55", "leaf": "#3f9a68", "grass": "#8cc255", "wood": "#a3714c", "stone": "#8d9fb0", "gold": "#f5bd4c"},
                   ("beach", None), {"biome": "coast"}),
    "swamp": Place("pantano pantanos swamp cienaga marsh bog alcantarilla alcantarillas sewer sewers", "#e9ebb8", "#3b3a6c", 0.15, 0.92,
                   {"grass": "#6c7c42", "soil": "#5c4a4a", "gold": "#e3cf5c", "leaf": "#43624d", "water": "#47706c", "stone": "#787a70", "roof": "#a8546a"},
                   ("swamp", None), {"biome": "forest", "hour": "fog"}),
    "dungeon": Place("mazmorra mazmorras dungeon dungeons castillo castillos castle castles calabozo fortaleza fortress medieval cripta crypt cueva cuevas cave caves caverna "
                     "cavern mina minas mine mines catacumba catacumbas catacomb", "#ffdcaa", "#39468a", 0.13, 0.95,
                     {"stone": "#626c88", "wood": "#74503e", "gold": "#f2963c", "metal": "#93a0b8", "soil": "#5b4e55", "grass": "#5f7c4f", "roof": "#b23a41", "water": "#3f6f96"},
                     ("village", None), {"biome": "mountains", "hour": "overcast"}),
    "ruins": Place("ruinas ruins ruin templo templos temple temples antiguo antigua ancient azteca aztec maya mayan griego griega greek", "#fff0c0", "#40508c", 0.17, 0.97,
                   {"stone": "#aa9f84", "leaf": "#4c8750", "gold": "#e9b13a", "grass": "#8aa551", "soil": "#8f7056", "water": "#44968f", "roof": "#a84b3d"},
                   ("village", None), {"biome": "forest"}),
    "sky": Place("cielo cielos sky skies nube nubes cloud clouds celestial heaven angel angeles angels", "#fff4dc", "#5f70c8", 0.27, 0.985,
                 {"water": "#8bc0ee", "sand": "#f7dcc2", "gold": "#f5bb48", "stone": "#bcc6e2", "cloth": "#7b84d6", "roof": "#e57d76", "grass": "#93cf8c", "leaf": "#5fab92", "wood": "#b08468"},
                 ("meadow", None), {"biome": "mountains", "hour": "dawn"}),
    "indoors": Place("interior interiores indoor indoors taberna tabernas tavern posada inn casa house hogar home biblioteca library cocina kitchen tienda shop", "#ffdca6", "#5a3d7a", 0.16, 0.96,
                     {"wood": "#96603f", "cloth": "#a5404a", "gold": "#f0b04a", "stone": "#8c8290", "sand": "#dcb98a", "leaf": "#5a8a5a", "water": "#4c7d9e", "metal": "#98a2b4"},
                     ("village", None), {"biome": "hills", "hour": "sunset"}),
    "farm": Place("granja granjas farm farms campo field fields pradera meadow pueblo pueblos village villages town aldea valle valley colina colinas hills cozy acogedor "
                  "acogedora cosecha harvest", "#fff0c8", "#47509c", 0.18, 0.98,
                  {"grass": "#7cb34a", "wood": "#94603d", "roof": "#c94f3b", "sand": "#edc574", "leaf": "#468f54", "stone": "#929aa6", "water": "#4fa0cc", "gold": "#f0b83f"},
                  ("village", None), {"biome": "hills"}),
    "forest": Place("bosque bosques forest forests woods woodland arboleda selva jungle naturaleza nature montana montanas mountain mountains", "#fff0c4", "#3c4f94", 0.17, 0.97,
                    {"leaf": "#3f8a56", "wood": "#7a5540", "roof": "#c9473f", "grass": "#86aa4a", "stone": "#8b8f9e", "water": "#4f93a8", "gold": "#dca544"},
                    ("forest", None), {"biome": "forest"}),
}
WORDS = {word: name for name, place in PLACES.items() for word in place.words.split()}
