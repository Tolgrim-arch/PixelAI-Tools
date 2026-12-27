"""``pixelai expressions`` and ``pixelai figures``: sets made from one character or from every recipe."""

from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

from PIL import Image

from pixelai.acting import can, library
from pixelai.character_request import FIGURE_SIZES, figure_spec, figures
from pixelai.face_parts import EXPRESSIONS


def _image(spec):
    from pixelai.runner import run_frames

    frame = run_frames(spec)[0][0]
    image = Image.new("RGBA", (frame.width, frame.height))
    image.putdata(frame.pixels)
    return image


def _zoomed(image, path, cell, background="#7d8590"):
    """Enlarged copy on a neutral backdrop, only for looking."""
    zoom = max(1, 192 // cell)
    view = Image.new("RGBA", image.size, background)
    view.alpha_composite(image)
    view.resize((view.width * zoom, view.height * zoom), Image.Resampling.NEAREST).save(path)


def _variant(text):
    name, _, fields = text.partition(":")
    pairs = [item.partition("=") for item in fields.split(",") if item]
    if not re.fullmatch(r"[\w-]+", name) or not pairs or not all(key and value for key, _, value in pairs):
        raise ValueError(f"--variant {text!r}: write it as name:field=value,field=value, e.g. ice:hair=#8fc8e8,eye_color=#3f78d0")
    from pixelai.schema import OP_SPECS

    unknown = [key for key, _, _ in pairs if key not in OP_SPECS["face"]["optional"]]
    if unknown:
        raise ValueError(f"--variant {name}: unknown face field {unknown[0]!r}. See: pixelai guide --op face")
    return name, {key: value for key, _, value in pairs}


def expression_set(spec_path, output_dir=None, names=None, variants=(), columns=5):
    """Render one face with many expressions; returns the manifest that is also written to disk."""
    from pixelai.cli import _read_spec

    spec_path = Path(spec_path)
    spec = _read_spec(str(spec_path))
    faces = [i for i, op in enumerate(spec.get("ops", [])) if op.get("op") == "face"]
    if len(faces) != 1:
        raise ValueError(f"{spec_path} needs exactly one 'face' op. Start with: pixelai new \"witch portrait\" -o witch/")
    names = list(names or EXPRESSIONS)
    unknown = [name for name in names if name not in EXPRESSIONS]
    if unknown:
        raise ValueError(f"Unknown expression {unknown[0]!r}. Choose from {', '.join(EXPRESSIONS)}")
    looks = [("base", {}), *map(_variant, variants)]
    if len({name for name, _ in looks}) != len(looks):
        raise ValueError("Variant names must be unique, and 'base' is the original")
    directory = Path(output_dir) if output_dir else spec_path.resolve().parent / "expressions"
    directory.mkdir(parents=True, exist_ok=True)
    width, height = spec["width"], spec["height"]
    columns = min(columns, len(names))
    rows = -(-len(names) // columns)
    result = {"ok": True, "schema_version": 1, "command": "expressions", "cell": [width, height], "columns": columns, "sheets": []}
    for look, fields in looks:
        folder = directory if look == "base" else directory / look
        folder.mkdir(exist_ok=True)
        sheet = Image.new("RGBA", (width * columns, height * rows))
        cells = {}
        for index, name in enumerate(names):
            one = deepcopy(spec)
            one["ops"][faces[0]].update({**fields, "expression": name})
            image = _image(one)
            image.save(folder / f"{name}.png")
            x, y = index % columns * width, index // columns * height
            sheet.paste(image, (x, y))
            cells[name] = [x, y, width, height]
        stem = "sheet" if look == "base" else f"sheet-{look}"
        sheet.save(directory / f"{stem}.png")
        _zoomed(sheet, directory / f"{stem}-review.png", width)
        result["sheets"].append({"variant": look, "sheet": str((directory / f"{stem}.png").resolve()),
                                 "review": str((directory / f"{stem}-review.png").resolve()), "cells": cells})
    (directory / "expressions.json").write_text(json.dumps(
        {**result, "sheets": [{**s, "sheet": Path(s["sheet"]).name, "review": Path(s["review"]).name} for s in result["sheets"]]}, indent=2), encoding="utf-8")
    result["manifest"] = str((directory / "expressions.json").resolve())
    result["next"] = "Open each review image. To change the character edit the traits in the spec and run this again; every expression follows."
    return result


def figures_sheet(path, size=16, style="cel", columns=5, background="#8fa58c"):
    catalog = sorted(figures())
    cell = size + 4
    sheet = Image.new("RGBA", (cell * columns, cell * -(-len(catalog) // columns)))
    for index, name in enumerate(catalog):
        sheet.alpha_composite(_image(figure_spec(name, [], size, style=style)[0]), (index % columns * cell + 2, index // columns * cell + 2))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _zoomed(sheet, path, size, background)
    return path


BOARD = ("idle", "walk", "walk", "attack", "run", "run", "attack", "hurt", "defeat")  # what each figure performs
_STEP = 40  # ms between two pictures of the board, as short as a smear
_ROOM = 30_000_000  # pixels of all its pictures, enlarged


def figures_board(path, size=16, style="cel", columns=5, background="#6f8a6a"):
    """The whole cast acting at once on one GIF: the picture that sells a pack."""
    from pixelai.acting_cli import acting_spec
    from pixelai.canvas import Canvas
    from pixelai.color import parse_color
    from pixelai.exporter import export_gif
    from pixelai.runner import run_frames_with_spec

    cell, takes = (48, 32) if size == 16 else (96, 64), []
    for name in sorted(figures()):
        frames, _, spec = run_frames_with_spec(acting_spec(figure_spec(name, [], size, style=style)[0], None, cell))
        shots = [(frames[index], spec["durations_ms"][index]) for act in BOARD if act in spec["clips"] for index in spec["clips"][act]["frames"]]
        takes.append((shots, sum(time for _, time in shots)))
    rows = -(-len(takes) // columns)
    pictures = []
    for now in range(0, max(length for _, length in takes), _STEP):
        picture = Canvas(cell[0] * columns, cell[1] * rows, fill=parse_color(background))
        for index, (shots, length) in enumerate(takes):
            spot = now % length
            for frame, time in shots:
                if spot < time:
                    picture.blit(frame, index % columns * cell[0], index // columns * cell[1])
                    break
                spot -= time
        pictures.append(picture)
    zoom = next((zoom for zoom in (3, 2) if pictures[0].width * pictures[0].height * len(pictures) * zoom ** 2 <= _ROOM), 1)
    return export_gif(pictures, path, durations_ms=[_STEP] * len(pictures), scale=zoom)


def register(sub):
    faces = sub.add_parser("expressions", help="Render a portrait spec with every expression: PNGs, sheet, review image and JSON rects.")
    faces.add_argument("spec", help="Spec with one 'face' op, e.g. from: pixelai new \"witch portrait\" -o witch/")
    faces.add_argument("-o", "--output", default=None, help="Directory for the set (default: expressions/ next to the spec).")
    faces.add_argument("--only", default=None, metavar="A,B", help=f"Comma-separated subset of: {', '.join(EXPRESSIONS)}.")
    faces.add_argument("--variant", action="append", default=[], metavar="NAME:FIELD=VALUE,...",
                       help="Also render a recolored or re-equipped set, e.g. night:hair=#3d3752,eye_color=#d8344a. Repeatable.")
    faces.add_argument("--columns", type=int, default=5)
    faces.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run_faces(args: argparse.Namespace) -> int:
        if args.columns < 1:
            raise ValueError("--columns must be at least 1")
        names = [name.strip() for name in args.only.split(",") if name.strip()] if args.only else None
        print(json.dumps(expression_set(args.spec, args.output, names, args.variant, args.columns)))
        return 0

    faces.set_defaults(func=run_faces)

    cast = sub.add_parser("figures", help="List the editable character and enemy recipes, or render them on one sheet.")
    cast.add_argument("-o", "--output", default=None, help="sheet.png with every figure, or cast.gif where all of them act.")
    cast.add_argument("--size", type=int, choices=FIGURE_SIZES, default=16)
    cast.add_argument("--style", choices=("cel", "ink"), default="cel", help="cel: colors. ink: black silhouettes with glowing eyes.")
    cast.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run_figures(args: argparse.Namespace) -> int:
        result = {"ok": True, "schema_version": 1, "command": "figures",
                  "figures": [{"name": name, "words": recipe["aliases"], "colors": recipe["colors"], "acts": [act for act in library() if can(act, recipe["acting"])]}
                              for name, recipe in figures().items()],
                  "next": "pixelai new \"red knight\" -o x/ writes an editable one; pixelai act \"red knight\" -o x/ writes it with every act, sheet, times and Godot frames."}
        if args.output:
            board = Path(args.output).suffix.lower() == ".gif"
            result["board" if board else "sheet"] = str((figures_board if board else figures_sheet)(args.output, args.size, args.style).resolve())
        print(json.dumps(result, ensure_ascii=True))
        return 0

    cast.set_defaults(func=run_figures)
