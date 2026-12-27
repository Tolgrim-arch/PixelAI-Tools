"""``pixelai effects``: the recipes of explosions, fire, magic and hits, to read, to look at or to export."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pixelai import effect_library
from pixelai.effect_review import film
from pixelai.sizing import MAX_SIZE, SPRITE_SIZES

OWN = "own"
_STEP = 40  # ms between two pictures of the board
_REST = 450  # ms of silence before a one-shot plays again


def _chosen(names: str | None, themes: str | None) -> list[effect_library.Request]:
    """One request per recipe and element. "own" is the element each recipe was drawn for."""
    library = effect_library.recipes()
    wanted = [name.strip() for name in names.split(",")] if names else list(library)
    colors = list(effect_library.themes()) if themes == "all" else [theme.strip() for theme in (themes or OWN).split(",")]
    found = []
    for name in wanted:
        own = effect_library.recipe(name)["theme"]
        for theme in dict.fromkeys(own if theme == OWN else theme for theme in colors):
            effect_library.ramps_of(theme)  # fail before drawing anything
            found.append(effect_library.Request(name, theme))
    return found


def _take(request, size):
    from pixelai.runner import run_frames

    spec = effect_library.effect_spec(request, size)
    return request.name, run_frames(spec)[0], spec["durations_ms"]


def board(takes, path, columns: int = 8, zoom: int = 3, ground: str = "#2b2a3a") -> Path:
    """Every effect playing at its own pace on one GIF: the picture that sells a pack."""
    from pixelai.canvas import Canvas
    from pixelai.color import parse_color
    from pixelai.exporter import export_gif

    side = takes[0][1][0].width + 4
    columns = min(columns, len(takes))
    rows = -(-len(takes) // columns)
    lengths = [sum(durations) + (0 if loop else _REST) for _, _, durations, loop in takes]
    pictures = []
    for now in range(0, max(2400, 2 * max(lengths)), _STEP):
        picture = Canvas(side * columns, side * rows, fill=parse_color(ground))
        for k, (_, frames, durations, _) in enumerate(takes):
            spot = (now + k * 170) % lengths[k]  # they do not all start together
            for frame, duration in zip(frames, durations):
                if spot < duration:
                    picture.blit(frame, k % columns * side + 2, k // columns * side + 2)
                    break
                spot -= duration
        pictures.append(picture)
    return export_gif(pictures, path, durations_ms=[_STEP] * len(pictures), scale=zoom)


def export(requests, folder, size: int) -> list[str]:
    """Game files: one strip per effect with its times, the Godot resource and the spec to edit it later."""
    from pixelai.sprite_cli import _run

    folder, files = Path(folder), []
    (folder / "specs").mkdir(parents=True, exist_ok=True)
    for request in requests:
        name = f"{request.name}_{request.theme}_{size}"
        spec = folder / "specs" / f"{name}.json"
        spec.write_text(effect_library.format_effect(effect_library.effect_spec(request, size)), encoding="utf-8")
        _run(["render", str(spec), "-o", str(folder / f"{name}.png"), "--sheet", "--meta", str(folder / f"{name}.json"),
              "--godot", str(folder / f"{name}.tres"), "--json"])
        files.append(f"{name}.png")
    return files


def register(sub) -> None:
    parser = sub.add_parser("effects", help="Animated effects ready to use: explosions, fire, magic, hits, smoke. List, preview or export them.",
                            description="Without -o it lists the recipes and the elements that color them. -o sheet.png shows every drawing with its time, "
                                        "-o board.gif plays them together, and -o folder/ writes game files: strips, times and Godot resources. "
                                        "To make one of your own start with: pixelai new \"purple explosion\" -o x/")
    parser.add_argument("-o", "--output", default=None, help="sheet.png, board.gif, or a folder for the game files.")
    parser.add_argument("--only", default=None, metavar="NAMES", help="Recipes separated by commas, e.g. fire,explosion (default: all).")
    parser.add_argument("--theme", default=OWN, metavar="THEMES", help="Elements separated by commas, or all (default: own, the element each recipe was drawn for).")
    parser.add_argument("--size", type=int, choices=SPRITE_SIZES, default=MAX_SIZE, help="Canvas side in pixels (default: 32, two tiles of a 16px game).")
    parser.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run(args: argparse.Namespace) -> int:
        requests = _chosen(args.only, args.theme)
        result = {"ok": True, "schema_version": 1, "command": "effects"}
        if not args.output:
            result["effects"] = [{"name": name, "words": " ".join(one["words"].values()), "theme": one["theme"], "loop": one["loop"],
                                  "frames": len(one["durations_ms"]), "ms": sum(one["durations_ms"]), "about": one["about"]}
                                 for name, one in effect_library.recipes().items() if any(request.name == name for request in requests)]
            result["themes"] = list(effect_library.themes())
            result["next"] = "pixelai new \"ice explosion\" -o x/ writes an editable one; -o sheet.png, -o board.gif or -o folder/ here draws them all."
        else:
            output, kind = Path(args.output), Path(args.output).suffix.lower()
            if kind == ".png":
                result["sheet"] = str(film([_take(request, args.size) for request in requests], output, zoom=3 if args.size == 32 else 5,
                                           grounds=("#22242e",)).resolve())
            elif kind == ".gif":
                loops = effect_library.recipes()
                result["board"] = str(board([(*_take(request, args.size), loops[request.name]["loop"]) for request in requests], output).resolve())
            elif kind:
                raise ValueError(f"-o {args.output}: use a .png for the sheet, a .gif for the board, or a folder for the game files")
            else:
                result.update(folder=str(output.resolve()), files=export(requests, output, args.size),
                              next="Each strip has its times in the .json of the same name and a .tres for Godot 4. Edit specs/NAME.json and run pixelai check on it to change one.")
        print(json.dumps(result, ensure_ascii=True))
        return 0

    parser.set_defaults(func=run)
