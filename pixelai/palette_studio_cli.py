"""``pixelai palette design`` and ``pixelai palette critique``: a palette for a place, and what is wrong with any other."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from pixelai.color import RGBA
from pixelai.palette_critique import critique
from pixelai.palette_design import COLORS, FEW, MANY, design, own_colors, read_place, with_colors
from pixelai.palette_files import write_palette
from pixelai.palette_places import PLACES
from pixelai.palette_sheet import palette_sheet
from pixelai.palettes import get_palette, palette_in

REVIEW = "review.png"  # palette.png would be read as a palette
_LOOK = ("Open the review image. In gray, every ramp must climb in clear steps. In the pictures, materials must be told apart, the place must be "
         "recognized at a glance, and one color must rule. ")


def _marks(issues: list[dict[str, Any]]) -> dict[RGBA, str]:
    """The number of its issues on each color."""
    found: dict[RGBA, str] = {}
    for number, issue in enumerate(issues):
        for code in issue.get("colors", []):
            color = (*bytes.fromhex(code[1:7]), 255)
            found[color] = f"{found[color]} {number}" if color in found else str(number)
    return found


def _materials(pairs: list[str]) -> dict[str, str]:
    found = {}
    for pair in pairs:
        name, equals, code = pair.partition("=")
        if not equals:
            raise ValueError(f"--color gives a material its color, such as --color gold=#e8b040, not {pair!r}. The size of the palette is --colors {COLORS}")
        found[name.strip().lower()] = code.strip()
    return found


def make_palette(request: str, output: str | Path, colors: int = COLORS, materials: dict[str, str] | None = None) -> dict[str, Any]:
    """Design a palette, save it for specs and for painting programs, and draw its review sheet."""
    out = Path(output)
    if (out / "palette.json").exists():
        raise ValueError(f"{out / 'palette.json'} already exists; choose a new directory")
    name, hour, unknown = read_place(request)
    made = palette_in(request)[0]
    if made and not name and not materials:
        raise ValueError(f"{made} is a finished palette, so there is nothing to design: add --palette {made} to new, tileset, landscape or effects")
    place = with_colors(PLACES.get(name), materials or {})
    names = design(place, colors)
    own = own_colors(place, names)
    paints = list(dict.fromkeys(own.values()))
    judged = critique(paints)
    title = name or "your materials"
    sheet, melted = palette_sheet(title, own, place, hour, _marks(judged["issues"]))
    out.mkdir(parents=True, exist_ok=True)
    write_palette(paints, out, "palette", title, names)
    sheet.save(out / REVIEW)
    file, main = (out / "palette.json").as_posix(), list(place.colors)
    warnings = [*melted, *([f"Not used from the request: {', '.join(unknown)}."] if unknown else [])]
    at_hour = f"The palette is mixed by day and serves every hour: ask for it in each drawing, such as pixelai new \"pueblo de noche\" --palette {file}. " if hour else ""
    return {"ok": True, "schema_version": 1, "command": "palette design", "place": name, "hour": hour, "colors": len(paints),
            "main": main[0], "second": main[1], "accent": main[2], "palette": [str((out / f"palette.{kind}").resolve()) for kind in ("json", "hex", "gpl")],
            "review": str((out / REVIEW).resolve()), "critique": judged["issues"], **({"warnings": warnings} if warnings else {}),
            "next": f"{_LOOK}To move one, repeat with --color {main[2]}=#RRGGBB. {at_hour}Then draw the whole game with it: pixelai new \"espada\" --palette {file} -o sword, "
                    f"and the same option in tileset, landscape, effects and palette share."}


def review_palette(source: str, output: str | None = None, request: str = "") -> dict[str, Any]:
    """Measure a palette, and draw its sheet when there is a place to save it."""
    colors = get_palette(source)
    judged = critique(colors.values())
    issues = judged["issues"]
    result = {"ok": True, "schema_version": 1, "command": "palette critique", "palette": source, "colors": len(set(colors.values())),
              "measures": judged["measures"], "critique": issues}
    if output:
        name, hour, _ = read_place(request)
        sheet, melted = palette_sheet(Path(source).stem, colors, PLACES[name or "farm"], hour, _marks(issues))
        path = Path(output)
        path.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(path)
        result = {**result, "review": str(path.resolve()), **({"warnings": melted} if melted else {})}
    todo = f"Repair critique[0] ({issues[0]['measure']}) and run it again. " if issues else "No measure fails, which does not make it beautiful. "
    return {**result, "next": todo + (_LOOK if output else "Add -o sheet.png to see it on a pack, a map and a landscape.").strip()}


def _list_places() -> dict[str, Any]:
    return {"ok": True, "schema_version": 1, "command": "palette design",
            "places": {name: {"main": list(place.colors)[0], "accent": list(place.colors)[2], "materials": place.colors, "words": place.words.split()} for name, place in PLACES.items()}}


def register(palette_commands) -> None:
    maker = palette_commands.add_parser(
        "design", help="Mix a palette for a place or a whole game, and see it on a pack, a map and a landscape.",
        description="Mix a palette for a place: few materials, shadows and lights with a hue, and ramps that meet in shared darks and lights. Writes palette.json (names for "
                    "specs and for --palette), .hex (Lospec), .gpl (GIMP, Aseprite, Krita) and a review sheet.",
        epilog='examples: pixelai palette design "bosque de otoño" -o pal/   |   pixelai palette design "mazmorra" --colors 16 --color gold=#58d0c0 -o pal/   |   '
               "pixelai palette design --color metal=#7d8bab --color cloth=#3f5288 --color gold=#ff9440 -o pal/")
    maker.add_argument("request", nargs="*", help="A place in Spanish or English, such as \"castillo embrujado\". See --list.")
    maker.add_argument("-o", "--output", help="New folder for the palette.")
    maker.add_argument("--colors", type=int, default=COLORS, help=f"Size of the palette, from {FEW} to {MANY} (default {COLORS}). 8 to 16 look like a console; 24 to 32 hold a detailed game.")
    maker.add_argument("--color", action="append", default=[], metavar="NAME=#RRGGBB",
                       help="Middle tone of a material (leaf, stone, gold, any name), or of light and shade. Repeat it. Without a place, give 3 or more: main, second, accent.")
    maker.add_argument("--list", action="store_true", help="List the places, their materials and the words that call them.")
    maker.add_argument("--json", action="store_true", help="Accepted for consistency; the output is always JSON.")
    maker.set_defaults(func=_design)
    critic = palette_commands.add_parser(
        "critique", help="Find what is wrong with a palette: values, holes, twins, loud colors, tones that cannot be shaded.",
        description="Measure a palette against those of known artists and of careless ones, name the colors to change, and paint a pack, a map and a landscape with it.")
    critic.add_argument("palette", metavar="NAME|FILE", help="A built-in palette (pixelai palette list), a .json, .hex, .gpl or .pal file, or a PNG with few colors.")
    critic.add_argument("-o", "--output", help="PNG for the review sheet.")
    critic.add_argument("--place", default="", help="Place and hour of the pictures in the sheet, such as \"bosque nevado de noche\" (default: a village by day).")
    critic.add_argument("--json", action="store_true", help="Accepted for consistency; the output is always JSON.")
    critic.set_defaults(func=_critique)


def _design(args: argparse.Namespace) -> int:
    if args.list:
        print(json.dumps(_list_places(), ensure_ascii=False))
        return 0
    if not args.output:
        raise ValueError("Name a new folder for the palette with -o")
    print(json.dumps(make_palette(" ".join(args.request), args.output, args.colors, _materials(args.color)), ensure_ascii=False))
    return 0


def _critique(args: argparse.Namespace) -> int:
    print(json.dumps(review_palette(args.palette, args.output, args.place), ensure_ascii=False))
    return 0
