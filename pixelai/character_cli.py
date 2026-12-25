"""``pixelai expressions`` and ``pixelai figures``: sets made from one character or from every recipe."""

from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

from PIL import Image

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
    zoom = max(1, 288 // cell)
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


def figures_sheet(path, size=32, style="cel", columns=5, background="#8fa58c"):
    catalog = sorted(figures())
    cell = size + 4
    sheet = Image.new("RGBA", (cell * columns, cell * -(-len(catalog) // columns)))
    for index, name in enumerate(catalog):
        sheet.alpha_composite(_image(figure_spec(name, [], size, style=style)[0]), (index % columns * cell + 2, index // columns * cell + 2))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _zoomed(sheet, path, size, background)
    return path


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
    cast.add_argument("-o", "--output", default=None, help="Optional PNG sheet with every figure.")
    cast.add_argument("--size", type=int, choices=FIGURE_SIZES, default=FIGURE_SIZES[-1])
    cast.add_argument("--style", choices=("cel", "ink"), default="cel", help="cel: colors. ink: black silhouettes with glowing eyes.")
    cast.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run_figures(args: argparse.Namespace) -> int:
        result = {"ok": True, "schema_version": 1, "command": "figures",
                  "figures": [{"name": name, "words": recipe["aliases"], "colors": recipe["colors"]} for name, recipe in figures().items()]}
        if args.output:
            result["sheet"] = str(figures_sheet(args.output, args.size, args.style).resolve())
        print(json.dumps(result, ensure_ascii=True))
        return 0

    cast.set_defaults(func=run_figures)
