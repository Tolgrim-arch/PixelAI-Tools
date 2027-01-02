"""Agent entry points for sprite sources and editable animation."""

from __future__ import annotations

import json
from pathlib import Path

from pixelai.asset_pack import catalog
from pixelai.sprite_source import load_source


def _input_options(parser):
    parser.add_argument("source", help="Image, sheet JSON, ZIP or directory. Pack contents are read as data.")
    parser.add_argument("--member", help="Exact image or JSON ID from sprite catalog.")
    parser.add_argument("--timing", help="Metadata ID (.json, .ase, .aseprite). Default: match the stem. 'none' skips matching.")
    parser.add_argument("--cell", type=int, nargs=2, metavar=("W", "H"), help="Manually slice a row-major grid in pixels.")
    parser.add_argument("--count", type=int, help="Used cells in the grid, including blank holds.")
    parser.add_argument("--ms", type=int, help="Override every hold in milliseconds. A bare grid defaults to 125.")
    parser.add_argument("--clip", help="Select a named clip or name the default sequence.")
    parser.add_argument("--pivot", nargs=2, type=int, metavar=("X", "Y"), help="One native pivot across all cells.")
    play = parser.add_mutually_exclusive_group()
    play.add_argument("--loop", action="store_true", default=None, help="Force looping.")
    play.add_argument("--once", action="store_false", dest="loop", help="Play once.")


def _load(args):
    return load_source(args.source, member=args.member, timing=args.timing, cell=args.cell, count=args.count,
                       ms=args.ms, clip=args.clip, loop=args.loop, pivot=args.pivot)


def _print(args, report):
    data = {"ok": True, "schema_version": 1, "command": f"sprite {args.task}", **report}
    text = json.dumps(data, indent=2, ensure_ascii=True, allow_nan=False)
    if getattr(args, "output", None):
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text + "\n")
        data["output"] = str(path)
    print(json.dumps(data, ensure_ascii=True, allow_nan=False) if args.json else text)
    return 0


def _catalog(args):
    return _print(args, catalog(args.source, args.match))


def _info(args):
    _, report = _load(args)
    return _print(args, report)


def register(sub):
    group = sub.add_parser("sprite", help="Inspect local sprite packs, native sheets and animation timing.")
    commands = group.add_subparsers(dest="task", required=True)
    inventory = commands.add_parser("catalog", help="List image IDs, possible terms, duplicates and matching metadata without extracting a ZIP.")
    inventory.add_argument("source", help="Image, folder of packs or ZIP.")
    inventory.add_argument("--match", help="Filter image IDs by case-insensitive text.")
    inventory.set_defaults(func=_catalog)
    info = commands.add_parser("info", help="Read cell size, holds, pivots and clips. Report all assumptions.")
    _input_options(info)
    info.set_defaults(func=_info)
    for parser in (inventory, info):
        parser.add_argument("-o", "--output", help="Optionally save the report to a new JSON file.")
        parser.add_argument("--json", action="store_true", help="Emit compact JSON on stdout and structured errors on stderr.")
