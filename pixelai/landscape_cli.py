"""``pixelai landscape``: a place and an hour in, planes ready for a parallax out."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from typing import Any

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.exporter import export_gif, export_png
from pixelai.landscape import COLORS, FRAMES, SIZE, camera_at, flatten, layers_of, read_landscape, repainted
from pixelai.landscape_biomes import BIOMES
from pixelai.landscape_sky import AIRS
from pixelai.landscape_view import FLOOR, SEASONS, Layer
from pixelai.palettes import get_palette, palette_for, palette_in
from pixelai.scene_review import review_picture

ZOOM = 2  # of the previews
_SIZE = re.compile(r"\b(\d{2,4})\s*[x\u00d7]\s*(\d{2,4})\b", re.IGNORECASE)


def picture_size(text: str) -> tuple[str, tuple[int, int] | None]:
    """Take "480x270" out of a request."""
    found = _SIZE.search(text)
    return (_SIZE.sub(" ", text), (int(found[1]), int(found[2]))) if found else (text, None)


def _canvas(pixels, w: int) -> Canvas:
    canvas = Canvas(w, len(pixels) // w)
    canvas.pixels = [color or (0, 0, 0, 0) for color in pixels]
    return canvas


def godot_scene(layers: list[tuple[str, Layer]], w: int) -> str:
    """Godot 4.3 or later: one Parallax2D per plane. It moves by itself when a Camera2D moves."""
    lines = [f"[gd_scene load_steps={len(layers) + 1} format=3]", ""]
    lines += [f'[ext_resource type="Texture2D" path="{file}" id="{k}"]' for k, (file, _) in enumerate(layers, 1)]
    lines += ["", '[node name="Landscape" type="Node2D"]', "texture_filter = 1", ""]
    for k, (_, layer) in enumerate(layers, 1):
        name = "".join(word.capitalize() for word in layer.name.split("_"))
        lines += [f'[node name="{name}" type="Parallax2D" parent="."]', *(["z_index = 10"] if layer.far < 0 else []),
                  f"scroll_scale = Vector2({layer.speed:g}, 0)", f"repeat_size = Vector2({w}, 0)", "repeat_times = 3", "",
                  f'[node name="Sprite" type="Sprite2D" parent="{name}"]', f'texture = ExtResource("{k}")', "centered = false", ""]
    return "\n".join(lines)


def make_landscape(fields: dict[str, Any], output, size: tuple[int, int] | None = None, palette: str | None = None) -> dict[str, Any]:
    """Export a landscape: the picture, one PNG per plane, a moving preview, an editable spec and a Godot scene."""
    out = Path(output)
    if (out / "landscape.png").exists():
        raise ValueError(f"{out / 'landscape.png'} already exists; choose a new directory")
    w, h = size or SIZE
    op = {"op": "landscape", **fields}
    place = read_landscape(op, w, h)
    layers = layers_of(*place)
    if palette:
        layers = repainted(layers, list(get_palette(palette).values()), place[1])
    (out / "layers").mkdir(parents=True, exist_ok=True)
    whole = _canvas(flatten(layers), w)
    export_png(whole, out / "landscape.png")
    files = []
    for k, layer in enumerate(layers, 1):
        files.append((f"layers/{k:02d}-{layer.name.replace('_', '-')}.png", layer))
        export_png(_canvas(layer.plane.pixels(), w), out / files[-1][0])
    trip = [_canvas(flatten(layers, camera_at(frame, FRAMES, w / 3)), w) for frame in range(FRAMES)]
    export_gif(trip, out / "preview.gif", fps=10)
    planes = [{"file": file, "speed": layer.speed} for file, layer in files]
    (out / "layers.json").write_text(json.dumps({"width": w, "height": h, "repeat_x": True, "layers": planes}, indent=2) + "\n", encoding="utf-8")
    (out / "landscape.tscn").write_text(godot_scene(files, w), encoding="utf-8")
    spec = {"width": w, "height": h, "fresh": True, "style": "lineless", "auto_pad": False,
            **({"repaint": palette_for(palette, out)} if palette else {}), "ops": [op]}
    (out / "spec.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with Image.open(out / "landscape.png") as image:
        colors = len(image.convert("RGBA").getcolors(w * h))
    faults = review_picture(spec, out / "landscape.png", out / "review.png")
    named = {"picture": "landscape.png", "review": "review.png", "preview": "preview.gif", "layers": "layers.json", "godot": "landscape.tscn", "spec": "spec.json"}
    return {"ok": True, "schema_version": 1, "command": "landscape", "biome": op.get("biome", "mountains"), "hour": op.get("hour", "noon"),
            "season": op.get("season", "summer"), "width": w, "height": h, "colors": colors, "planes": planes, "critique": faults,
            "files": {key: str((out / name).resolve()) for key, name in named.items()},
            "next": "Open review.png and preview.gif. In gray, both actors must stand out: if the background competes with them, change the hour (fog, overcast) or "
                    "skip the plane that is in the way. Another --seed is another place. Each plane closes from left to right: repeat it and move it "
                    "camera_x * speed. Fields to edit in spec.json: pixelai guide --op landscape."}


def _list() -> dict[str, Any]:
    return {"ok": True, "schema_version": 1, "command": "landscape", "hours": list(AIRS), "seasons": list(SEASONS),
            "biomes": {name: {"shows": biome.note, "words": biome.words.split(),
                              "planes": [{"name": layer.name, "speed": layer.speed} for layer in layers_of(name, "noon", 128, 72, 1)]}
                       for name, biome in BIOMES.items()}}


def register(sub) -> None:
    parser = sub.add_parser(
        "landscape", help="Make a side-view background in planes (parallax) from a short request, with a Godot scene.",
        description="A place in planes with air between them: mountains, forest, hills, desert or coast, in three seasons and seven hours or weathers. "
                    "Every plane is a PNG that closes from left to right.",
        epilog='Example: pixelai landscape "montañas nevadas al atardecer" -o sierra/')
    parser.add_argument("description", nargs="?", help='A place, and if you like a season, an hour and a size: "bosque de otoño al amanecer 480x270".')
    parser.add_argument("-o", "--output", help="New directory for the picture, the planes, the preview and the engine files.")
    parser.add_argument("--biome", choices=tuple(BIOMES), help="The place, when the description does not name it.")
    parser.add_argument("--hour", choices=tuple(AIRS), help="Hour or weather (default: noon, or the one in the description).")
    parser.add_argument("--season", choices=tuple(SEASONS), help="Season (default: summer, or the one in the description).")
    parser.add_argument("--size", metavar="WxH", help=f"Canvas from 128x72 to 640x360 (default {SIZE[0]}x{SIZE[1]}, which fills 1080p at 6x).")
    parser.add_argument("--seed", type=int, default=1, help="Another number gives another place of the same kind.")
    parser.add_argument("--floor", type=float, help=f"Share of the picture that the ground takes (default {FLOOR}; 0.36 for a battle, 0 for no ground).")
    parser.add_argument("--colors", type=int, default=COLORS, help=f"Most colors for the whole picture (default {COLORS}).")
    parser.add_argument("--palette", metavar="NAME|FILE", help="Repaint every plane with a palette: a name from pixelai palette list or a file.")
    parser.add_argument("--list", action="store_true", help="List places, their planes and speeds, hours and seasons.")
    parser.add_argument("--json", action="store_true", help="Accepted for consistency; the output is always JSON.")
    parser.set_defaults(func=_run)


def _run(args: argparse.Namespace) -> int:
    from pixelai.subject import words_of
    from pixelai.world_request import landscape_in

    if args.list:
        print(json.dumps(_list(), ensure_ascii=False))
        return 0
    if not args.output or not (args.description or args.biome):
        raise ValueError('Say what place and where to save it: pixelai landscape "bosque al amanecer" -o wood/')
    named, description = palette_in(args.description or "")
    text, size = picture_size(description)
    fields, ignored = landscape_in(words_of(text))
    chosen = {"biome": args.biome, "hour": args.hour, "season": args.season, "floor": args.floor}
    fields = {**fields, **{key: value for key, value in chosen.items() if value is not None}, "seed": args.seed}
    if "biome" not in fields:
        raise ValueError(f"No place named in {args.description!r}. Known places: {', '.join(BIOMES)}. pixelai landscape --list shows the words for each one")
    if args.colors != COLORS:
        fields["colors"] = args.colors
    if args.size:
        size = picture_size(args.size)[1]
        if not size:
            raise ValueError(f"--size expects WIDTHxHEIGHT, such as 480x270, not {args.size!r}")
    result = make_landscape(fields, args.output, size, args.palette or named)
    if ignored:
        result["warnings"] = [f"Not drawn from the request: {', '.join(ignored)}."]
    print(json.dumps(result, ensure_ascii=False))
    return 0
