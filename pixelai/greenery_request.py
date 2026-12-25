"""Turn words such as "arbusto rojo" or "grass tile" into an editable plant spec."""

from __future__ import annotations

from pixelai.item_library import COLOR_WORDS

_KIND_WORDS = {
    "tile": "grass hierba pasto cesped lawn turf grama",
    "fade": "fade degradado",
    "edge": "edge ledge overhang borde saliente",
    "island": "island isla mound monticulo",
    "bush": "bush shrub hedge arbusto matorral seto",
    "ball": "topiary topiario",
    "tuft": "tuft mata mechon penacho",
    "leaves": "leaves foliage hojas follaje ivy hiedra",
    "tree": "tree arbol oak roble",
}
WORDS = {word: kind for kind, words in _KIND_WORDS.items() for word in words.split()}
# Words that only repeat what the kind already says.
FILLER = {"tile", "tiles", "texture", "textura", "tileable", "seamless", "pattern", "patron", "suelo", "ground", "flotante",
          "floating", "sprite", "grass", "hierba", "pasto", "cesped", "leaves", "hojas", "platform", "plataforma"}
_LEAF_WORDS = set(_KIND_WORDS["leaves"].split())
# Authored on the 32px grid of shaded_parts: roots, trunk and one crown.
_TREE = [
    {"shape": "polygon", "points": [[13.5, 18], [18.5, 18], [19, 27], [23, 31], [9, 31], [13, 27]], "color": "bark",
     "form": "cylinder", "axis": [[16, 18], [16, 31]], "finish": "matte", "texture": "bark"},
    {"id": "crown", "shape": "polygon", "points": [[3, 14], [5, 8], [10, 5], [13, 2], [19, 2], [23, 5], [28, 8], [29, 15],
                                                   [26, 20], [20, 22], [15, 21], [10, 22], [5, 19]],
     "color": "leaf", "smooth": True, "finish": "matte", "texture": "leaves"},
]


def greenery_spec(word: str, words: list[str], size: int, *, palette="cozy24", outline="neutral", light="warm"):
    """Return the spec and the request words it could not honor."""
    kind = WORDS[word]
    color = next((w for w in words if w in COLOR_WORDS and w not in WORDS), None)
    green = {"color": COLOR_WORDS[color]} if color else {}
    if kind == "tree":
        op = {"op": "shaded_parts", "size": size, "light": light,
              "colors": {"bark": "#80583c", "leaf": green.get("color", "#66bb3c")}, "parts": [dict(part) for part in _TREE]}
    elif kind == "tile" and not _LEAF_WORDS & set(words):  # a floor: the same turf as tilesets and maps
        if size > 32:
            raise ValueError(f"--size {size} is too big for a grass tile; choose 16 or 32. Blades stay small and the tile repeats")
        op = {"op": "terrain", "kind": "tile", "ground": "grass", "tile_size": size, "seed": 0}
        if color:
            op["colors"] = {"grass": COLOR_WORDS[color]}
    else:
        op = {"op": "greenery", "kind": "tile" if kind == "leaves" else kind, "light": light, "seed": 0, **green}
        if op["kind"] in ("tile", "fade", "edge"):
            op.update(w=size, h=size)
        if _LEAF_WORDS & set(words):
            op["leaf"] = "leaves"
    spec = {"width": size, "height": size, "fresh": True, "palette": palette, "style": "ext_outline",
            "outline": outline, "auto_pad": False, "ops": [op]}
    return spec, [w for w in words if w != word and w != color and w not in FILLER | _LEAF_WORDS]
