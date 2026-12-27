"""Measure sprites drawn by other artists and compare them with our limits and our recipes.

Only numbers leave this module: the pictures stay where they are, so a pack can
teach a limit without being copied into the repository or into a sprite.
"""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
import zipfile

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.critique import critique, limits

SAME_SHAPE = 0.85  # overlap from which two sprites are one drawing in other colors
ENOUGH = 30  # fewer different shapes than this say more about the subjects than about the craft
BY_PIXEL = ("tones", "lone_pixels", "idle_pixels", "near_tones")  # measures that image compression changes
HOLDS = 0.10  # a limit describes the references when at most this share fails it
_MOST_FILES, _MOST_BYTES, _MOST_PIXELS = 20000, 32 * 2 ** 20, 4096 * 4096


def _pictures(sources):
    """(label, image) for every PNG in the files, folders and zip files given."""
    def opened(label, data):
        try:
            with Image.open(data) as image:
                if image.width * image.height <= _MOST_PIXELS:
                    return label, image.convert("RGBA")
        except (OSError, ValueError, SyntaxError):
            pass
        return label, None

    for source in map(Path, sources):
        if not source.exists():
            raise ValueError(f"{source} does not exist")
        if source.is_dir():
            for path in sorted(source.rglob("*.png"))[:_MOST_FILES]:
                yield opened(path.relative_to(source).as_posix(), path)
        elif zipfile.is_zipfile(source):
            with zipfile.ZipFile(source) as pack:
                for entry in sorted(pack.infolist(), key=lambda one: one.filename)[:_MOST_FILES]:
                    if entry.filename.lower().endswith(".png") and "__MACOSX" not in entry.filename and entry.file_size <= _MOST_BYTES:
                        yield opened(entry.filename, io.BytesIO(pack.read(entry)))
        else:
            yield opened(source.name, source)


def _cells(label, image, size, tile, gap):
    """The image itself when it already has the size, or the cells of a sheet."""
    if image.size == (size, size):
        yield label, image
    elif tile:
        for y in range(0, image.height - size + 1, size + gap):
            for x in range(0, image.width - size + 1, size + gap):
                yield f"{label}@{x},{y}", image.crop((x, y, x + size, y + size))


def _canvas(image):
    canvas, data = Canvas(*image.size), image.tobytes()
    canvas.pixels = [tuple(data[k:k + 4]) for k in range(0, len(data), 4)]
    return canvas


def _shape(canvas):
    return frozenset(k for k, pixel in enumerate(canvas.pixels) if pixel[3] == 255)


def _compressed(canvases):
    """Whether the pictures were compressed or resized: then almost no two neighbors keep exactly one color."""
    same = pairs = 0
    for canvas in canvases:
        for k, pixel in enumerate(canvas.pixels):
            if (k + 1) % canvas.width and pixel[3] == 255 == canvas.pixels[k + 1][3]:
                pairs += 1
                same += pixel == canvas.pixels[k + 1]
    return same < 0.15 * pairs


def _ours(size):
    from pixelai.item_library import item_spec, recipes
    from pixelai.runner import run_frames

    return [critique(run_frames(item_spec(name, [], size, outline="ink")[0])[0][0]) for name in sorted(recipes())]


def _spread(found, name):
    values = sorted(one["measures"][name] for one in found)
    return [values[min(len(values) - 1, int(share * len(values)))] for share in (0.1, 0.5, 0.9)]


def calibrate(sources, size=16, sheet=False, gap=0):
    """Share of the references beyond each limit, next to the same measure of our recipes."""
    found, shapes, kept = [], [], []
    seen = {"images": 0, "other_size": 0, "unreadable": 0, "tiles_or_empty": 0, "same_shape": 0}
    for label, image in _pictures(sources):
        seen["images"] += 1
        if image is None:
            seen["unreadable"] += 1
            continue
        cells = list(_cells(label, image, size, sheet, gap))
        seen["other_size"] += not cells
        for name, cell in cells:
            canvas = _canvas(cell)
            measured, shape = critique(canvas), _shape(canvas)
            if measured is None:
                seen["tiles_or_empty"] += 1
            elif any(len(shape & other) >= SAME_SHAPE * len(shape | other) for other in shapes):
                seen["same_shape"] += 1
            else:
                shapes.append(shape)
                kept.append(canvas)
                found.append({"name": name, **measured})
    if not found:
        raise ValueError(f"No {size}x{size} sprite on transparency among {seen['images']} images ({seen['other_size']} have another size). "
                         "For a sheet add --sheet, and --gap 1 if its cells are separated by one pixel.")
    ours, rows = [one for one in _ours(size) if one], {}
    dirty = _compressed(kept)
    for name, (kind, limit) in limits(size).items():
        failed = [one["name"] for one in found if any(issue["measure"] == name for issue in one["issues"])]
        share = len(failed) / len(found)
        rows[name] = {"limit": f"{kind} {limit:g}", "references_10_50_90": _spread(found, name), "ours_10_50_90": _spread(ours, name),
                      "references_beyond": round(share, 2), "reading": "not comparable: compressed" if dirty and name in BY_PIXEL else "holds" if share <= HOLDS else "stricter than these references",
                      "examples_beyond": failed[:5]}
    mirrored = {who: round(sum(one["measures"]["mirror"] > 0.95 for one in group) / len(group), 2) for who, group in (("references", found), ("ours", ours))}
    strict = [name for name, row in rows.items() if row["reading"].startswith("stricter")]
    advice = (f"Open the examples beyond {', '.join(strict)} at 1x. A stricter limit is right when they look worse than ours: loosen one only if they look better."
              if strict else "Every limit describes these references. Leave them as they are.")
    if len(found) < ENOUGH:
        advice = f"Only {len(found)} different shapes: do not move a limit with fewer than {ENOUGH}. " + advice
    if dirty:
        advice = "These pictures were compressed or resized (JPEG, screenshots): their single pixels and tones are not the ones the artist placed. " + advice
    advice += " Only sprites the user has approved as the goal may move a limit; other packs only show what is common."
    return {"ok": True, "schema_version": 1, "command": "calibrate", "size": size, "compressed": dirty, "different_shapes": len(found), "skipped": seen,
            "measures": rows, "nearly_symmetrical": mirrored, "next": advice}


def register(sub):
    parser = sub.add_parser("calibrate", help="Measure a pack by another artist and see which critique limits it supports.",
                            description="Reads PNG files, folders or a zip, counts each shape once and compares it with the limits of critique and our recipes. "
                                        "Writes no picture: check the license, and never trace or recolor a reference.")
    parser.add_argument("source", nargs="+", help="PNG files, folders or .zip packs.")
    parser.add_argument("--size", type=int, choices=(16, 32), default=16, help="Native size of the references (default: 16).")
    parser.add_argument("--sheet", action="store_true", help="Cut bigger images into cells of that size.")
    parser.add_argument("--gap", type=int, default=0, help="Pixels between the cells of a sheet (default: 0; Kenney sheets that are not 'packed' use 1).")
    parser.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run(args: argparse.Namespace) -> int:
        if args.gap < 0:
            raise ValueError("--gap cannot be negative")
        print(json.dumps(calibrate(args.source, args.size, args.sheet, args.gap), ensure_ascii=False))
        return 0

    parser.set_defaults(func=run)
