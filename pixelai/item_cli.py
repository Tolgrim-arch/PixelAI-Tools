"""``pixelai items``: the shelf of editable items, and the way to put a finished one on it."""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Mapping, Sequence
import json
from pathlib import Path
from tempfile import gettempdir
from typing import Any

from pixelai.item_ideas import ideas, ideas_by_word, take_off
from pixelai.item_library import MATERIAL_SAMPLES, recipes
from pixelai.item_parts import words_for
from pixelai.item_recipe import format_recipe, plain_name, read_drawing, recipe_from, shelf_path
from pixelai.item_review import nearest, problems
from pixelai.item_sheets import items_sheet, materials_sheet, proof_sheet
from pixelai.sizing import DEFAULT_SIZE, SPRITE_SIZES
from pixelai.sprite_cli import add_look

TESTS = "python -m pytest -q tests/test_item_review.py tests/test_item_parts.py tests/test_subject.py"


def _home(source: str | Path) -> Path:
    """The folder of a drawing, given the folder or its spec.json."""
    return Path(source) if Path(source).is_dir() else Path(source).parent


def _unjudged(source: str | Path) -> str | None:
    """A warning when the drawing is not the one that won the blind rounds."""
    drawn = Path(source) / "spec.json" if Path(source).is_dir() else Path(source)
    won = _home(source) / "judge" / "best.json"
    if won.is_file() and won.read_bytes() == drawn.read_bytes():
        return None
    return f"{drawn} did not win a blind round. Everybody who asks for this item gets this drawing, so compare it first: pixelai judge {_home(source)}"


def save_item(name: str, sources: Sequence[str | Path] = (), words: Iterable[str] = (), *, color: str | None = None, material: str | None = None,
              charge: Iterable[str] = (), vessel: str | None = None, keep: Mapping[str, str] | None = None, replace: bool = False,
              sheet: str | Path | None = None) -> dict[str, Any]:
    """Write a recipe of the library from finished drawings, or say everything that keeps them out."""
    name = plain_name(name)
    idea = ideas_by_word().get(name)
    if name in recipes() and not replace:
        raise ValueError(f"The library has {name} already. Add --replace to change it, or give this item another name")
    drawings: dict[int, dict[str, Any]] = {}
    for source in sources:
        size, op = read_drawing(source)
        if size in drawings:
            raise ValueError(f"Two drawings at {size}: give one for each size, {' and '.join(map(str, SPRITE_SIZES))}")
        drawings[size] = op
    recipe = recipe_from(name, drawings, [*((idea, *ideas()[idea]["words"]) if idea else ()), *words], color=color, material=material, charge=charge, vessel=vessel, keep=keep)
    found = problems(recipe)
    if found:
        raise ValueError(f"{name} was not saved. To repair:\n" + "\n".join(f"- {one}" for one in found))
    path = shelf_path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(format_recipe(recipe), encoding="utf-8")
    if idea:
        take_off(idea)
    picture = proof_sheet(recipe, sheet or (_home(sources[0]) if sources else Path(gettempdir()) / f"pixelai-{name}") / "recipe.png")
    warnings = [one for one in map(_unjudged, sources) if one]
    if not (path.parents[2] / ".git").exists():
        warnings.append(f"{path} is in an installed copy, and the next update deletes it. Save the item from a clone of the repository")
    return {"ok": True, "schema_version": 1, "command": "items save", "recipe": name, "file": str(path.resolve()), "words": recipe["aliases"],
            "changes": {"color": recipe["color_key"], "material": recipe["material_key"], "element": recipe.get("charge")},
            "parts": {key: " ".join(words_for(key)) for key in {**recipe["colors"], **recipe["small"].get("colors", {})}},
            "looks_like": {str(size): {other: apart for apart, other in nearest(recipe, size)} for size in SPRITE_SIZES},
            "sheet": str(picture.resolve()), **({"warnings": warnings} if warnings else {}),
            "next": f"Open the sheet: 16 above, 32 below. If blue or gold paints the wrong part, or fire does not show, run this again with --replace and --color, "
                    f"--material or --charge. If one of the items on the right could be taken for it, change the silhouette. \"parts\" has the words that paint each color: "
                    f"if a usual one is missing, give that color another key. Then run: {TESTS}, add a line to CHANGELOG.md under its area and commit the file."}


def _reason(text: str) -> tuple[str, str]:
    measure, _, why = text.partition("=")
    if not measure or len(why.split()) < 4:
        raise argparse.ArgumentTypeError(f"{text!r} is not MEASURE=REASON with a reason of four words or more, such as pillow=\"it glows from the inside\"")
    return measure, why.strip()


def _list_ideas(kind: str) -> dict[str, Any]:
    """What games ask for and nobody has drawn. All the names by kind, or everything about one kind."""
    groups: dict[str, dict[str, Any]] = {}
    for name, idea in ideas().items():
        groups.setdefault(idea.pop("kind"), {})[name] = idea
    if kind != "all" and kind not in groups:
        raise ValueError(f"No ideas of kind {kind!r}; choose from {', '.join(groups)}")
    return {"ok": True, "schema_version": 1, "command": "items", "ideas": {one: " ".join(group) for one, group in groups.items()} if kind == "all" else groups[kind],
            "next": ("One kind with what names each thing: pixelai items --ideas food. " if kind == "all" else "") +
                    "Draw one at 16 and at 32: pixelai new \"NAME\" -o DIR. Once both are approved, pixelai items save NAME DIR16/ DIR32/ takes it off this list"}


def _list_items(args: argparse.Namespace) -> int:
    if args.ideas:
        print(json.dumps(_list_ideas(args.ideas)))
        return 0
    if args.materials:
        result: dict[str, Any] = {"ok": True, "schema_version": 1, "command": "items", "materials": MATERIAL_SAMPLES}
        draw = materials_sheet
    else:
        result = {"ok": True, "schema_version": 1, "command": "items",
                  "items": [{"name": name, "words": recipe["aliases"], "colors": recipe["colors"]} for name, recipe in recipes().items()]}
        draw = items_sheet
    if args.output:
        result["sheet"] = str(draw(args.output, args.size, args.outline, args.light).resolve())
    print(json.dumps(result, ensure_ascii=True))
    return 0


def _save_item(args: argparse.Namespace) -> int:
    print(json.dumps(save_item(args.name, args.drawing, args.words, color=args.color, material=args.material, charge=args.charge or (),
                               vessel=args.vessel, keep=dict(args.keep or ()), replace=args.replace, sheet=args.output)))
    return 0


def register(sub) -> None:
    items = sub.add_parser("items", help="List the editable inventory-item recipes, render them on one sheet, or save a finished drawing as a new one.")
    items.add_argument("-o", "--output", default=None, help="Optional PNG sheet with every recipe.")
    items.add_argument("--materials", action="store_true",
                       help="List the materials instead, with a color that suits each; -o shows them on round, faceted and prism solids.")
    items.add_argument("--ideas", nargs="?", const="all", metavar="KIND",
                       help="List what games ask for and the library does not have yet, by kind. With a kind (food, tools, weapons...): what a player has to see in each one.")
    items.add_argument("--size", type=int, choices=SPRITE_SIZES, default=DEFAULT_SIZE)
    add_look(items, "ink")
    items.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")
    items.set_defaults(func=_list_items)

    save = items.add_subparsers(dest="items_command", metavar="[save]").add_parser(
        "save", help="Keep a finished item as a recipe, so that `pixelai new` draws it from now on.",
        description="Keep a finished item as a recipe of the library, so that `pixelai new` draws it from now on. It needs the item drawn at 16 "
                    "and at 32. Nothing is saved while its words lead elsewhere, a color has no name, the critique complains or it looks like another item: "
                    "the error lists every repair.",
        epilog="example: pixelai items save brazier brazier16/ brazier32/ --words brasero --color flame --material metal --charge flame")
    save.add_argument("name", help="Its plain English name, such as brazier or dragon_egg.")
    save.add_argument("drawing", nargs="*", help="spec.json files of the finished item, or their folders: one at 16 and one at 32. With --replace, only those that change.")
    save.add_argument("--words", nargs="+", default=(), metavar="WORD", help="Other names that ask for it, in Spanish and in English. Quote a name of several words: \"huevo de dragon\".")
    save.add_argument("--color", metavar="KEY", help="The color that \"blue NAME\" changes, by its key in ops[0].colors (default: the one with most pixels at 16).")
    save.add_argument("--material", metavar="KEY", help="The color that \"iron NAME\" changes (default: the same one).")
    save.add_argument("--charge", nargs="+", metavar="KEY", help="The part that an element fills, such as the blade of a fire sword. Leave it out if no element makes sense.")
    save.add_argument("--vessel", choices=("open", "closed"),
                      help="It holds powers such as health or mana. An element stays inside a closed one (a bottle, a lantern) and comes out of an open one (a gem, an orb).")
    save.add_argument("--keep", type=_reason, action="append", metavar="MEASURE=REASON", help="A critique entry that is right for this item, and why: pillow=\"it glows from the inside\".")
    save.add_argument("--replace", action="store_true", help="Change a recipe that the library has. What you do not give stays as it was.")
    save.add_argument("-o", "--output", default=None, help="PNG that shows the new recipe in use (default: recipe.png beside the first drawing).")
    save.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")
    save.set_defaults(func=_save_item)
