"""Agent entry points for sprite sources and editable animation."""

from __future__ import annotations

import json
from pathlib import Path

from pixelai.asset_pack import catalog
from pixelai.sprite_document import DOCUMENT, Sprite
from pixelai.sprite_output import export_sprite, proof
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
    if args.task in ("catalog", "info") and args.output:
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
    source = Path(args.source)
    if (source / DOCUMENT).is_file() or (source.name == DOCUMENT and source.is_file()):
        if any(getattr(args, key) is not None for key in ("member", "cell", "count", "timing", "ms", "loop", "pivot", "clip")):
            raise ValueError("An editable sprite has its own metadata. Inspect it without input overrides.")
        return _print(args, Sprite.load(source).summary())
    _, report = _load(args)
    return _print(args, report)


def _import(args):
    atlas, report = _load(args)
    sprite = Sprite.from_atlas(atlas, args.name or Path(args.output).name, args.base_layer)
    for spec in args.layer:
        name, eq, source = spec.partition("=")
        if not eq or not source:
            raise ValueError("Use --layer NAME=PATH for each extra paint layer, back to front")
        other, _ = load_source(source)
        if other.images[0].size != sprite.size or len(other.images) not in (1, len(sprite.frames)):
            raise ValueError(f"Layer {name} needs the same cell and either one image or one per frame")
        if len(other.images) > 1 and [r["duration_ms"] for r in other.records] != report["durations_ms"]:
            raise ValueError(f"Layer {name} has different frame durations. Align the clocks first.")
        for i, frame in enumerate(sprite.frames):
            frame["layers"].append(sprite.layer(name, other.images[i % len(other.images)]))
    path = sprite.save(args.output)
    return _print(args, {**report, **sprite.summary(), "document": str(path),
                         "next": "Inspect sprite proof at native size and check the pivot before exporting."})


def _proof(args):
    return _print(args, proof(Sprite.load(args.source), args.output, clip=args.clip, frame=args.frame,
                              at_ms=args.at_ms, scale=args.scale))


def _export(args):
    columns = args.columns
    if columns not in (None, "clips"):
        columns = int(columns)
    return _print(args, export_sprite(Sprite.load(args.source), args.output, columns, godot=not args.no_godot))


def _output(parser, help_text):
    parser.add_argument("-o", "--output", required=True, help=help_text)
    parser.add_argument("--json", action="store_true", help="Emit compact JSON with file paths and warnings.")


def register(sub):
    group = sub.add_parser("sprite", help="Find, import, review and export editable game sprites with their animation timing.")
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

    convert = commands.add_parser("import", help="Restore an image or sheet as editable PNG layers and registered poses.")
    _input_options(convert)
    convert.add_argument("--name", help="Logical sprite name. Defaults to the new folder name.")
    convert.add_argument("--base-layer", default="paint", help="Name of the bottom layer.")
    convert.add_argument("--layer", action="append", default=[], metavar="NAME=PATH",
                         help="Add a still or matched animated layer. Repeat in paint order.")
    _output(convert, "New editable sprite directory.")
    convert.set_defaults(func=_import)
    review = commands.add_parser("proof", help="Inspect a film strip, still, or transparent playback of a clip.")
    review.add_argument("source", help="Editable sprite directory or sprite.json.")
    review.add_argument("--clip", help="Choose a clip for playback. All appear on a PNG strip by default.")
    instant = review.add_mutually_exclusive_group()
    instant.add_argument("--frame", type=int, help="Save an absolute frame index as a PNG, starting at zero.")
    instant.add_argument("--at-ms", type=int, help="Save the held pose at this clip time, in milliseconds.")
    review.add_argument("--scale", type=int, help="Whole-pixel zoom 1 to 8. Playback and single poses default to 1.")
    _output(review, "New .png strip or still, .apng, .webp or .gif animation.")
    review.set_defaults(func=_proof)
    export = commands.add_parser("export", help="Write and verify a portable PNG atlas, JSON and Godot SpriteFrames.")
    export.add_argument("source", help="Editable sprite directory or sprite.json.")
    export.add_argument("--columns", help="Positive integer or clips for a row per action. Default: fit automatically.")
    export.add_argument("--no-godot", action="store_true", help="Omit the Godot .tres file.")
    _output(export, "New game output directory. Editable layers stay separate.")
    export.set_defaults(func=_export)
