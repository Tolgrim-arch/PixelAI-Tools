"""``pixelai mood``: a finished picture at other hours of the day, with lamps if it is dark."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.exporter import _canvas_to_image, export_gif, export_png
from pixelai.filter_cli import load_image_frames
from pixelai.mood import FLAT, HOURS, MOODS, apply_mood, mix, mood_name

DAY = {"dawn": 360, "noon": 1080, "sunset": 540, "dusk": 360, "night": 1080}  # how long each hour rests, in milliseconds
BETWEEN = 3  # steps from one hour to the next
STEP_MS = 180


def _lamp(text: str) -> dict:
    parts = text.split(",")
    try:
        x, y, r = (float(part) for part in parts)
    except ValueError:
        raise ValueError(f"--lamp expects x,y,radius in pixels, such as 120,84,40, not {text!r}") from None
    return {"x": x, "y": y, "r": r}


def _copy(frames: list[Canvas]) -> list[Canvas]:
    return [frame.copy() for frame in frames]


def _save(frames, durations, loop, path: Path) -> None:
    if len(frames) > 1:
        export_gif(frames, path, durations_ms=durations, loop=loop)
    else:
        export_png(frames[0], path)


def _sheet(shown: list[Canvas], path: Path) -> None:
    """Every hour next to the others at the same zoom, so the eye compares instead of remembering."""
    images = [_canvas_to_image(frame) for frame in shown]
    w, h = images[0].size
    columns = 1 if w > 3 * h else min(3, len(images)) if len(images) != 4 else 2
    rows = -(-len(images) // columns)
    sheet = Image.new("RGBA", (columns * (w + 4) + 4, rows * (h + 4) + 4), "#16161d")
    for k, image in enumerate(images):
        sheet.alpha_composite(image, (4 + k % columns * (w + 4), 4 + k // columns * (h + 4)))
    zoom = max(1, min(4, 1600 // sheet.width))
    sheet.resize((sheet.width * zoom, sheet.height * zoom), Image.Resampling.NEAREST).save(path)


def day_cycle(frame: Canvas, strength: float, options: dict) -> tuple[list[Canvas], list[int]]:
    """One picture through a whole day, and how long each frame lasts. Colors walk together between two hours, as in palette cycling."""
    hours = {}
    for name in DAY:
        hours[name] = frame.copy()
        apply_mood([hours[name]], {"hour": name, "strength": strength, **options})
    names, out, durations = list(DAY), [], []
    for name, after in zip(names, names[1:] + names[:1]):
        here, there = hours[name], hours[after]
        for step in range(BETWEEN + 1):
            share = step / (BETWEEN + 1)
            table = {pair: mix(*pair, share) if pair[0][3] else pair[0] for pair in set(zip(here.pixels, there.pixels))}
            shot = frame.copy()
            shot.pixels = [table[pair] for pair in zip(here.pixels, there.pixels)]
            out.append(shot)
            durations.append(STEP_MS if step else DAY[name])
    return out, durations


def _next_step(name: str, lamps: list) -> str:
    if MOODS[name].lamps >= 0.5 and not lamps:
        return ("Open it. A dark hour needs one warm place where the eye goes: add --lamp x,y,radius on each lantern, window or fire, "
                "and --keep COLOR for the colors that give light.")
    return "Open it next to the original at native size. If a material stopped reading, lower --strength."


def _run(args) -> int:
    source = Path(args.input)
    frames, durations, loop = load_image_frames(source)
    options = {"keep": args.keep or [], "lamps": [_lamp(text) for text in args.lamp or []], "flat": args.flat}
    names = [mood_name(name) for name in args.hour or []]
    out = Path(args.output)
    result = {"ok": True, "schema_version": 1, "command": "mood", "width": frames[0].width, "height": frames[0].height}
    if args.cycle:
        if names:
            raise ValueError("--cycle already goes through every hour: leave --hour out")
        if out.suffix.lower() != ".gif":
            raise ValueError("--cycle writes an animation: use an output name that ends in .gif")
        shots, times = day_cycle(frames[0], args.strength, options)
        out.parent.mkdir(parents=True, exist_ok=True)
        export_gif(shots, out, durations_ms=times)
        result.update(output=str(out.resolve()), frame_count=len(shots), next="Play it at native size. Nothing may jump: every color moves in small steps.")
    elif len(names) == 1 and out.suffix:
        done = _copy(frames)
        apply_mood(done, {"hour": names[0], "strength": args.strength, **options})
        out.parent.mkdir(parents=True, exist_ok=True)
        _save(done, durations, loop, out)
        result.update(output=str(out.resolve()), hour=names[0], colors=len({p for frame in done for p in frame.pixels if p[3]}),
                      next=_next_step(names[0], options["lamps"]))
    else:
        if out.suffix:
            raise ValueError("Several hours go to a folder: give -o a folder name, or one --hour for a single file")
        if out.resolve() == source.resolve().parent:
            raise ValueError("Choose another folder with -o, so the original stays apart from its versions")
        out.mkdir(parents=True, exist_ok=True)
        shown, files = [], {}
        for name in names or HOURS:
            done = _copy(frames)
            apply_mood(done, {"hour": name, "strength": args.strength, **options})
            path = out / f"{source.stem}-{name}{'.gif' if len(frames) > 1 else '.png'}"
            _save(done, durations, loop, path)
            shown.append(done[0])
            files[name] = str(path.resolve())
        _sheet(shown, out / "hours.png")
        result.update(output=str(out.resolve()), files=files, sheet=str((out / "hours.png").resolve()),
                      next="Open hours.png and pick the hours that keep the actor, the ground and the backdrop apart. Tiles of one map must share one hour.")
    print(json.dumps(result, ensure_ascii=False))
    return 0


def _list(args) -> int:
    print(json.dumps({"ok": True, "schema_version": 1, "command": "mood", "moods": {
        name: {"words": mood.words.split(), "light": mood.key, "shade": mood.shade, "lamps": mood.lamps} for name, mood in MOODS.items()}}, ensure_ascii=False))
    return 0


def register(subparsers) -> None:
    parser = subparsers.add_parser(
        "mood", help="Show a finished picture at another hour or weather: dawn, sunset, night, fog, cave...",
        description="Recolor a finished PNG or GIF (a scene, a tileset, a sprite, a backdrop) for another hour or weather. Every color moves together, "
                    "so nothing is drawn again and the parts of a set still match. Without --hour it writes the five hours and a sheet to compare them.",
        epilog="Example: pixelai mood village.png --hour night --lamp 120,84,40 -o village-night.png. In a spec the same thing is \"mood\": \"night\".",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", nargs="?", help="PNG or GIF. Omit it with --list.")
    parser.add_argument("-o", "--output", help="A file for one --hour or for --cycle; a folder otherwise.")
    parser.add_argument("--hour", action="append", metavar="NAME", help=f"One of {', '.join(MOODS)}, or a word such as atardecer. Repeat it for several.")
    parser.add_argument("--strength", type=float, default=1.0, help="0 leaves the picture as it is, 1 is the full hour (default).")
    parser.add_argument("--lamp", action="append", metavar="X,Y,R", help="A pool of warm light around a lantern, window or fire. Repeatable.")
    parser.add_argument("--keep", action="append", metavar="COLOR", help="A color that gives light and must not get dark. Repeatable.")
    parser.add_argument("--flat", type=float, default=FLAT, help=f"Height of a pool divided by its width: 1 for a side view (default {FLAT}, seen from above).")
    parser.add_argument("--cycle", action="store_true", help="Write a GIF of a whole day instead of single pictures.")
    parser.add_argument("--list", action="store_true", help="List the hours with their light, their shade and the words that call them.")
    parser.add_argument("--json", action="store_true", help="Accepted for consistency; the output is always JSON.")

    def run(args):
        if args.list:
            return _list(args)
        if not args.input or not args.output:
            raise ValueError("Give a picture and an output: pixelai mood scene.png -o hours/")
        return _run(args)

    parser.set_defaults(func=run)
