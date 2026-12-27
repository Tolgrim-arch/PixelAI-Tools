"""``pixelai fx``: light, flashes and idle motion for sprites that are already finished, one by one or a whole set."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pixelai import filters, fx
from pixelai.enchant import missing_air
from pixelai.finished import gather, names_of


def _effect(text: str) -> dict:
    """``aura_glow:color=#66aaff,radius=2`` as the object a spec would hold."""
    name, _, rest = text.partition(":")
    given = {"type": name.strip()}
    for pair in filter(None, (part.strip() for part in rest.split(","))):
        key, equals, value = pair.partition("=")
        if not equals:
            raise ValueError(f"-e {text}: write fields as name=value, separated by commas, such as aura_glow:color=#66aaff,radius=2")
        try:
            given[key] = json.loads(value)
        except ValueError:
            given[key] = value
    notes = fx.lint_fx([given])  # also refuses an unknown name
    if notes:
        raise ValueError(f"-e {text}: {notes[0]}. It reads {', '.join(fx.fields_of(given))}")
    return given


def _frames_of(path: Path) -> list:
    if path.suffix.lower() == ".json":
        from pixelai.cli import _read_spec
        from pixelai.runner import run_frames

        spec = _read_spec(str(path))
        spec.setdefault("style", "ext_outline")
        return run_frames(spec)[0]
    from pixelai.inspect_tool import load_png_as_canvas

    return [load_png_as_canvas(path)]


def _play(frames, effects, total, margin) -> list:
    ready = [filters.pad(frame, margin) if margin else frame.copy() for frame in frames]
    for frame in ready:
        frame.clipped_pixels = 0
    return fx.apply_fx_pipeline(ready, effects, total_frames=total)


def _room(frames, effects, total) -> int:
    """Air needed around a sprite so nothing is cut: an icon that fills its tile has no room to float, glow or burn."""
    least = max(missing_air(frame) for frame in frames) if any(one["type"] == "enchant" and not one.get("closed") for one in effects) else 0
    return next((margin for margin in range(least, 16) if not any(frame.clipped_pixels for frame in _play(frames, effects, total, margin))), 16)


def _game_files(folder: Path, name: str, frames, times) -> None:
    from pixelai.exporter import export_gif, export_godot_tres, export_spritesheet

    names = [f"frame_{index}" for index in range(len(frames))]
    strip = export_spritesheet(frames, folder / f"{name}.png", frame_names=names, meta_path=folder / f"{name}.json", durations_ms=times)
    export_godot_tres(strip, folder / f"{name}.tres", frames, frame_names=names, durations_ms=times)
    export_gif(frames, folder / f"{name}.gif", durations_ms=times)


def run(args: argparse.Namespace) -> int:
    from pixelai.effect_review import film
    from pixelai.exporter import export_gif, export_png, export_spritesheet

    effects, material = [], args.material
    if args.preset:
        from pixelai.runner import _resolve_import_path

        preset = json.loads(_resolve_import_path(args.preset).read_text(encoding="utf-8-sig"))
        material = material or preset.get("material")
        effects += preset.get("fx", [])
    effects += [_effect(text) for text in args.effect or []]
    for one in effects:
        if one["type"] == "sheen_sweep":
            one.update({key: value for key, value in (("color", args.sheen_color), ("blend", args.sheen_blend)) if value})
    if not effects and not material:
        raise ValueError("nothing to apply: add -e sheen_sweep, --preset or --material")

    sources = gather(args.source)
    sprites = [_frames_of(source) for source in sources]
    if material:
        sprites = [[filters.recolor_material(frame, material) for frame in frames] for frames in sprites]
    margin = max(_room(frames, effects, args.frames) for frames in sprites) if effects else 0  # one frame size for the whole set
    played = [_play(frames, effects, args.frames, margin) if effects else frames for frames in sprites]
    stills = [frames for frames, source in zip(played, sprites) if len(source) == 1]
    shared = fx.timing(effects, *stills) if effects and stills else []  # the set stays together in a loop
    takes = []
    for name, frames, source in zip(names_of(sources), played, sprites):
        if args.fps:
            times = [round(1000 / args.fps)] * len(frames)
        else:
            times = shared if effects and len(source) == 1 else [fx.STEADY_MS] * len(frames)
        if args.scale > 1:
            frames = [filters.scale(frame, args.scale) for frame in frames]
        takes.append((name, frames, times))

    output, result = Path(args.output), {"ok": True, "schema_version": 1, "command": "fx"}
    kind = output.suffix.lower()
    if kind and len(takes) > 1:
        raise ValueError(f"{len(takes)} sprites need a folder: -o pack/")
    if not kind:
        output.mkdir(parents=True, exist_ok=True)
        for name, frames, times in takes:
            _game_files(output, name, frames, times)
        result.update(folder=str(output.resolve()), files=[f"{name}.png" for name, _, _ in takes])
        reel = output / "film.png"
    else:
        _, frames, times = takes[0]
        reel = output.with_name(f"{output.stem}-film.png")
        if kind == ".gif":
            export_gif(frames, output, durations_ms=times)
        elif len(frames) > 1 or args.sheet or args.meta:
            export_spritesheet(frames, output, frame_names=[f"frame_{index}" for index in range(len(frames))], meta_path=args.meta, durations_ms=times)
        else:
            export_png(frames[0], output)
        result["image"] = str(output.resolve())
    first = takes[0][1]
    result.update(width=first[0].width, height=first[0].height, frame_count=len(first), durations_ms=takes[0][2])
    if len(first) > 1:
        result["film"] = str(film(takes, reel, grounds=("#22242e",)).resolve())
        result["next"] = "Open the film: it shows every frame with its millisecond. A GIF only shows you its first picture."
    print(json.dumps(result, ensure_ascii=True))
    return 0


def register(sub) -> None:
    parser = sub.add_parser(
        "fx", help="Shine, glints, flash, aura and idle motion for finished sprites (PNG or spec), one or a whole set.",
        description="Animate finished sprites without redrawing them. Light uses the tones the sprite already has and skips wood and leather. "
                    "An icon in an inventory only shines: -e sheen_sweep. A pickup on the ground also floats: "
                    "-e sheen_sweep -e float_bob:amplitude=1 --frames 24. A weapon turns into fire, ice, poison or any other element: "
                    "-e enchant:element=fire. Give the same line to a whole set: "
                    "pixelai fx pack/ -e sheen_sweep -o animated/")
    parser.add_argument("source", nargs="+", help="Finished .png files or .json specs, or the folder of a set.")
    parser.add_argument("-o", "--output", required=True, help="A .gif or .png for one sprite; a folder for several: strips, times, Godot files and GIFs.")
    parser.add_argument("-e", "--effect", action="append", metavar="NAME[:FIELD=VALUE,...]",
                        help=f"Repeatable. {', '.join(fx.KINDS)}. Fields go after a colon: aura_glow:color=#66aaff,radius=2")
    parser.add_argument("--preset", default=None, help="Library FX/material preset, such as '@fx/gold_enchant' or '@fx/enchanted_aura'.")
    parser.add_argument("--material", default=None, help="Recolor as a material first: gold_specular, silver_chrome, emerald_crystal, ruby_enchanted...")
    parser.add_argument("--frames", type=int, default=None, help="Number of frames (default: what the effects need). Loops repeat inside a longer file.")
    parser.add_argument("--fps", type=int, default=None, help="Same time for every frame. By default the light passes fast and then the sprite rests.")
    parser.add_argument("--scale", type=int, default=1, help="Integer upscale, for a preview (default: 1).")
    parser.add_argument("--sheen-color", default=None, help="Color of sheen_sweep (default: the lightest tone of the sprite).")
    parser.add_argument("--sheen-blend", default=None, choices=["add", "screen", "tint"], help="How sheen_sweep picks the lit tones (default: tint).")
    parser.add_argument("--sheet", action="store_true", help="Write a sheet even for one frame.")
    parser.add_argument("--meta", default=None, help="Path of the JSON with the frames and times of the sheet.")
    parser.set_defaults(func=run)
