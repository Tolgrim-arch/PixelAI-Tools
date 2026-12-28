"""From two finished drawings to a recipe of the library: what ``pixelai items save`` reads and writes."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
import json
from pathlib import Path
from typing import Any

from pixelai.item_library import SMALL, item_spec, recipes
from pixelai.resources import library_root
from pixelai.sizing import MAX_SIZE, SPRITE_SIZES
from pixelai.subject import words_of
from pixelai.tone_rows import tone_keys

Op = dict[str, Any]
Recipe = dict[str, Any]

ORDER = ("name", "aliases", "color_key", "material_key", "charge", "vessel", "element", "keep", "angle", "colors", "grip", "parts", "small")
KEPT = {"tone_rows": {"op", "light", "colors", "tones", "rows", "grip"}, "shaded_parts": {"op", "size", "light", "angle", "colors", "parts", "grip"}}
LOOK = {"subject", "width", "height", "fresh", "palette", "style", "outline", "auto_pad", "color_limit", "ops"}  # what every item gets from ``new``
_PAINTED = ("color", "cap", "vein")  # fields of a part that hold a color


def plain_name(text: str) -> str:
    """ "Huevo de dragón" as the library writes it: huevo_de_dragon."""
    return "_".join(words_of(text))


def read_drawing(source: str | Path) -> tuple[int, Op]:
    """The size and the op of a finished item, given its spec.json or the folder that holds it."""
    from pixelai.cli import _read_spec

    path = Path(source) / "spec.json" if Path(source).is_dir() else Path(source)
    spec = _read_spec(str(path))
    ops = [op for op in spec.get("ops", []) if isinstance(op, dict)]
    if len(ops) != 1 or ops[0].get("op") not in KEPT:
        raise ValueError(f"{path}: a recipe is one tone_rows op at {SMALL} or one shaded_parts op at {MAX_SIZE}, and this spec has "
                         f"{', '.join(str(op.get('op')) for op in ops) or 'no ops'}. Put the whole item in one of them")
    op, size = ops[0], int(spec.get("width", 0))
    wanted = SMALL if op["op"] == "tone_rows" else MAX_SIZE
    if size != wanted or spec.get("height") != wanted:
        raise ValueError(f"{path}: {op['op']} draws the item at {wanted}x{wanted}, and this one is {size}x{spec.get('height')}")
    lost = [*(f"ops[0].{field}" for field in sorted(op.keys() - KEPT[op["op"]])), *sorted(spec.keys() - LOOK)]
    if lost:
        raise ValueError(f"{path}: a recipe is the plain item and cannot keep {', '.join(lost)}. Delete them, run pixelai check and look at it again")
    return size, op


def _short(value: Any) -> Any:
    """Numbers as an author writes them: a hundredth of a pixel is more than any size shows."""
    if isinstance(value, float):
        return int(value) if value == int(value) else round(value, 2)
    if isinstance(value, dict):
        return {key: _short(one) for key, one in value.items()}
    return [_short(one) for one in value] if isinstance(value, (list, tuple)) else value


def _painted(op: Op) -> dict[str, int]:
    """How often each color of an op is used: pixels at 16 and parts at 32."""
    if op["op"] == "tone_rows":
        text = "".join(op["rows"])
        return {name: sum(map(text.count, keys)) for name, keys in tone_keys(op).items()}
    used = [part[field] for part in op["parts"] for field in _PAINTED if field in part]
    strange = sorted({color for color in used if color not in op["colors"]})
    if strange:
        raise ValueError(f"The parts use {', '.join(strange)}. Give each color a name in ops[0].colors, so that a request can paint it")
    return {name: used.count(name) for name in op["colors"]}


def _of_library(name: str) -> dict[int, Op]:
    return {size: item_spec(name, [], size)[0]["ops"][0] for size in SPRITE_SIZES} if name in recipes() else {}


def recipe_from(name: str, drawings: Mapping[int, Op], words: Iterable[str] = (), *, color: str | None = None, material: str | None = None,
                charge: Iterable[str] = (), vessel: str | None = None, keep: Mapping[str, str] | None = None) -> Recipe:
    """The recipe of some drawings. What a recipe of that name has already stays, unless it is given again."""
    old = recipes().get(name, {})
    ops = {size: _short(op) for size, op in {**_of_library(name), **drawings}.items()}
    missing = [size for size in SPRITE_SIZES if size not in ops]
    if missing:
        raise ValueError(f"{name} has no drawing at {missing[0]}. Draw it: pixelai new \"{name.replace('_', ' ')}\" --size {missing[0]} -o DIR, "
                         "and give both folders. One size is never the other one scaled")
    small, large = ops[SMALL], ops[MAX_SIZE]
    pixels, parts = _painted(small), _painted(large)
    colors = {key: large["colors"][key] for key, count in parts.items() if count}
    tones = {key: keys for key, keys in tone_keys(small).items() if pixels[key]}
    own = {key: small["colors"][key] for key in tones if colors.get(key) != small["colors"][key]}
    body = color or old.get("color_key") or max((key for key in tones if key in colors), key=pixels.get, default=next(iter(colors), ""))
    recipe = {
        **old, "name": name, "aliases": list(dict.fromkeys([*old.get("aliases", [name]), *map(plain_name, words)])),
        "color_key": body, "material_key": material or old.get("material_key") or body, "angle": large.get("angle", 0),
        "colors": colors, "parts": large["parts"],
        "small": {**({"colors": own} if own else {}), **{key: old["small"][key] for key in ("color_key", "material_key") if key in old.get("small", {})},
                  "tones": tones, **({"grip": small["grip"]} if "grip" in small else {}), "rows": list(small["rows"])},
    }
    held = list(charge)
    recipe.update({"charge": held[0] if len(held) == 1 else held} if held else {})
    recipe.update({"vessel": vessel} if vessel else {})
    recipe.update({"keep": dict(keep)} if keep else {})
    recipe.update({"grip": large["grip"]} if "grip" in large else {})
    return {field: recipe[field] for field in ORDER if field in recipe}


def format_recipe(recipe: Recipe) -> str:
    """One part and one row of pixels per line, so that an agent can read and edit the file."""
    def line(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False)

    def listed(values: Iterable[Any], room: str) -> str:
        return "[\n" + ",\n".join(f"{room}  {line(value)}" for value in values) + f"\n{room}]"

    def drawn(field: str, value: Any) -> str:
        if field == "parts":
            return listed(value, "  ")
        if field != "small":
            return line(value)
        inside = [f'    "{key}": {listed(one, "    ") if key == "rows" else line(one)}' for key, one in value.items()]
        return "{\n" + ",\n".join(inside) + "\n  }"

    return "{\n" + ",\n".join(f'  "{field}": {drawn(field, recipe[field])}' for field in ORDER if field in recipe) + "\n}\n"


def shelf_path(name: str) -> Path:
    return library_root() / "items" / f"{name}.json"
