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
    command = f"sprite {args.task}"
    if args.task in ("retouch", "layer"):
        command += " " + args.operation
    data = {"ok": True, "schema_version": 1, "command": command, **report}
    text = json.dumps(data, indent=2, ensure_ascii=True, allow_nan=False)
    if args.task in ("catalog", "info") and args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text + "\n")
        data["output"] = str(path)
    print(json.dumps(data, ensure_ascii=True, allow_nan=False) if args.json else text)
    return int(not data["ok"])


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


def _trace(args):
    from pixelai.sprite_retouch import trace
    return _print(args, trace(Sprite.load(args.source), args.frame, [args.x, args.y]))


def _retouch(args):
    from pixelai import sprite_retouch as edit

    sprite = Sprite.load(args.source)
    if args.operation == "propose":
        report = edit.propose(sprite, args.output, index=args.frame, points=args.points, edited=args.edited,
                              scope=args.scope, against=args.against, note=args.note)
    elif args.operation == "apply":
        report = edit.apply(sprite, args.proposal, args.output)
    elif args.operation == "list":
        report = edit.history(sprite)
        report["ok"] = not report["conflicts"]
    elif args.operation == "undo":
        report = edit.undo(sprite, args.id, args.output)
    else:
        report = edit.reapply(sprite, args.revision, args.output)
    return _print(args, report)


def _editing(commands):
    trace = commands.add_parser("trace", help="Trace one pixel through its visible layers and shared uses.")
    trace.add_argument("source", help="Editable sprite folder.")
    trace.add_argument("x", type=int, help="Native x coordinate.")
    trace.add_argument("y", type=int, help="Native y coordinate.")
    trace.add_argument("--frame", type=int, default=0, help="Storage index, starting at zero.")
    trace.add_argument("--json", action="store_true", help="Print compact JSON.")
    trace.set_defaults(func=_trace)
    edit = commands.add_parser("retouch", help="Preview, apply, review, undo or replay registered pixel corrections.")
    actions = edit.add_subparsers(dest="operation", required=True)
    propose = actions.add_parser("propose", help="Preview a pixel change across the affected frames.")
    apply = actions.add_parser("apply", help="Apply a reviewed proposal to the exact source it was made from.")
    history = actions.add_parser("list", help="Check the source and list active and reverted corrections.")
    undo = actions.add_parser("undo", help="Deactivate an edit by ID while keeping its history.")
    redo = actions.add_parser("reapply", help="Carry guarded corrections to a clean revision with the same layout.")
    for parser in (propose, apply, undo, redo, history):
        parser.add_argument("source", help="Editable sprite folder.")
        parser.set_defaults(func=_retouch)
        if parser is not history:
            _output(parser, "New folder for the review or revised sprite.")
    history.add_argument("--json", action="store_true", help="Print compact JSON.")
    propose.add_argument("--frame", type=int, default=0, help="Source storage index, starting at zero.")
    change = propose.add_mutually_exclusive_group(required=True)
    change.add_argument("--set", dest="points", action="append", nargs=3, metavar=("X", "Y", "COLOR"),
                        help="Place a pixel in native cell coordinates. Use transparent to erase. Repeat for a patch.")
    change.add_argument("--edited", help="A modified native PNG from sprite proof --frame N.")
    propose.add_argument("--scope", choices=("frame", "ink", "layout", "overlap"), default="frame",
                         help="One frame, shared layer paint, identical layer placement or a relative overlap.")
    propose.add_argument("--against", help="Covered layer for overlap scope. Find it with sprite trace.")
    propose.add_argument("--note", default="", help="Reason to keep in the local edit history.")
    apply.add_argument("proposal", help="Folder containing the reviewed proposal.json.")
    undo.add_argument("id", type=int, help="Edit number from retouch list.")
    redo.add_argument("revision", help="New unedited sprite directory.")


def _assemble(args):
    from pixelai.sprite_build import assemble

    history = set()
    cache = {}

    def documents():
        for path, key, alias in [*((p, None, None) for p in args.sources), *args.take]:
            root = Path(path).resolve()
            if root not in cache:
                cache[root] = Sprite.load(root)
            sprite = cache[root]
            if sprite.data.get("retouches"):
                history.add(sprite.data["name"])
            yield sprite, key, alias

    result = assemble(documents(), name=args.name or Path(args.output).name, border=args.border)
    output = result.save(args.output)
    warnings = ["Applied edits are in the new paint. Undo history remains in the inputs."] if history else []
    report = result.summary()
    for action, coverage in report["socket_coverage"].items():
        absent = [key for key, count in coverage["present"].items() if count == 0]
        if absent:
            warnings.append(f"Clip {action!r} lacks these sockets on every pose: {', '.join(absent)}.")
    return _print(args, {**report, "document": str(output), "warnings": warnings,
                         "next": "Inspect sprite proof across actions and run sprite paths on each walk."})


def _paths(args):
    from pixelai.sprite_paths import measure, write_paths

    sprite = Sprite.load(args.source)
    report = measure(sprite, args.clip, velocity=args.velocity, sockets=args.socket, tolerance=args.max_slip)
    if args.output:
        report["review"] = write_paths(sprite, report, args.output)
    return _print(args, {**report, "ok": not args.strict or report["passed"]})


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
    from pixelai import sprite_layers_cli, sprite_motion_cli
    sprite_motion_cli.register(commands, _print, _output)
    sprite_layers_cli.register(commands, _print, _output)
    _editing(commands)
    combine = commands.add_parser("assemble", help="Align clips from different cell sizes on one pivot without resampling.")
    combine.add_argument("sources", nargs="*", help="Editable sprite folders. Keep all their actions and transitions.")
    combine.add_argument("--take", nargs=3, action="append", default=[], metavar=("DIR", "CLIP", "NEW_NAME"),
                         help="Include one clip under a chosen name. Repeat for other actions.")
    combine.add_argument("--border", type=int, default=0, help="Additional transparent pixels on all sides.")
    combine.add_argument("--name", help="Logical name of the assembled sprite.")
    _output(combine, "New editable sprite directory.")
    combine.set_defaults(func=_assemble)
    paths = commands.add_parser("paths", help="Measure socket motion, contacts and foot slip at game speed.")
    paths.add_argument("source", help="Editable sprite directory.")
    paths.add_argument("--clip", help="Action to inspect. Required if the sprite has several.")
    paths.add_argument("--socket", action="append", help="Require a specific socket on every pose. Repeat to compare.")
    paths.add_argument("--velocity", nargs=2, type=float, metavar=("VX", "VY"),
                       help="Root velocity in pixels per second, default fitted from consecutive foot contacts.")
    paths.add_argument("--max-slip", type=float, default=1, help="Allowed drift per plant interval in pixels (default 1).")
    paths.add_argument("--strict", action="store_true", help="Fail on missing sockets, off-paint points or foot slip.")
    paths.add_argument("-o", "--output", help="New PNG with native poses and magnified contact markers.")
    paths.add_argument("--json", action="store_true", help="Print a compact timing trace and findings.")
    paths.set_defaults(func=_paths)
