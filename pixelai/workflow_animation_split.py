"""Extract fixed GIF regions and verify each exported playback timeline."""

import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageSequence


def _box(rect, size, label):
    if not isinstance(rect, list) or len(rect) != 4 or any(type(v) is not int for v in rect):
        raise ValueError(f"{label} needs [X, Y, W, H]")
    x, y, w, h = rect
    if min(x, y) < 0 or min(w, h) < 1 or x + w > size[0] or y + h > size[1]:
        raise ValueError(f"{label} does not fit the canvas")
    return x, y, x + w, y + h


def _regions(path, size):
    regions = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(regions, dict) or not 1 <= len(regions) <= 64:
        raise ValueError("--regions needs an object with 1 to 64 named rectangles")
    specs = {}
    for name, value in regions.items():
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", name) or name == "report":
            raise ValueError("region name must use lowercase letters, digits, underscores or hyphens")
        patch = None
        if isinstance(value, dict):
            rect, matte = value.get("crop"), value.get("matte_patch")
            if set(value) != {"crop", "matte_patch"} or not isinstance(matte, dict) or set(matte) != {"rect", "color"}:
                raise ValueError(f"region {name} needs crop and an explicit matte_patch rect and color")
            box = _box(rect, size, f"region {name}")
            patch_box = _box(matte["rect"], tuple(rect[2:]), f"matte_patch for {name}")
            color = matte["color"]
            if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
                raise ValueError(f"matte_patch for {name} needs a #RRGGBB color")
            patch = patch_box, color
        else:
            box = _box(value, size, f"region {name}")
        specs[name] = box, patch
    return regions, specs


def _display_digest(image):
    # Hidden RGB is not visible and is not guaranteed to round-trip across formats.
    rgba = image.convert("RGBA")
    if rgba.getchannel("A").getextrema()[0] == 0:
        hidden = rgba.getchannel("A").point([255] + [0] * 255)
        rgba.paste((0, 0, 0, 0), (0, 0, *rgba.size), hidden)
    return hashlib.sha256(rgba.tobytes()).digest()


def _timeline(frames, durations):
    runs = []
    for frame, ms in zip(frames, durations, strict=True):
        digest = _display_digest(frame)
        if runs and runs[-1][0] == digest:
            runs[-1] = (digest, runs[-1][1] + ms)
        else:
            runs.append((digest, ms))
    return runs


def _verified_output(path, expected, size, loop):
    with Image.open(path) as result:
        if result.size != size or result.info.get("loop") != loop:
            return None
        n = result.n_frames
        frames, durations = [], []
        for frame in ImageSequence.Iterator(result):
            frames.append(frame.convert("RGBA"))
            durations.append(frame.info.get("duration", 0))
        return n if _timeline(frames, durations) == expected else None


def _encode(frames, duration, loop, path):
    size = frames[0].size
    timeline = _timeline(frames, duration)
    if len(timeline) == 1:
        # A region with no motion is a static sprite, not a flattened animation.
        filename = path.with_suffix(".png")
        frames[0].save(filename, "PNG")
        with Image.open(filename) as still:
            if still.size != size or _display_digest(still) != timeline[0][0]:
                raise ValueError(f"{path.name}: static sprite failed pixel verification")
        return filename, "PNG", 1
    options = {"save_all": True, "append_images": frames[1:], "duration": duration}
    gif = path.with_suffix(".gif")
    loop_option = {} if loop is None else {"loop": loop}
    frames[0].save(gif, "GIF", **options, **loop_option, optimize=False, disposal=2)
    if (n := _verified_output(gif, timeline, size, loop)) is not None:
        return gif, "GIF", n
    gif.unlink()

    # Infinite looping is unambiguous across GIF and APNG.
    if loop == 0:
        png = path.with_suffix(".png")
        frames[0].save(png, "PNG", **options, default_image=False, loop=0, disposal=0, blend=0)
        if (n := _verified_output(png, timeline, size, 0)) is not None:
            return png, "APNG", n
    raise ValueError(f"{path.name}: no export preserved pixels and playback; no bundle saved")


def run(args):
    source, dest = Path(args.image), Path(args.output)
    if dest.exists() or dest.is_symlink():
        raise ValueError("split-animation needs a new output directory")
    with Image.open(source, formats=("GIF",)) as gif:
        size = gif.size
        regions, boxes = _regions(args.regions, size)
        n, loop = gif.n_frames, gif.info.get("loop")
        if not 2 <= n <= 512 or n * size[0] * size[1] > 80_000_000:
            raise ValueError("split-animation requires 2-512 frames and at most 80 million decoded source pixels")
        if n * sum((r - x) * (b - y) for (x, y, r, b), _ in boxes.values()) > 24_000_000:
            raise ValueError("split-animation crop batch exceeds 24 million pixels; split into smaller batches")
        pieces = {name: [] for name in regions}
        durations = []
        for frame in ImageSequence.Iterator(gif):
            ms = frame.info.get("duration")
            if not isinstance(ms, int) or ms <= 0:
                raise ValueError("positive frame durations are required for exact timeline verification")
            durations.append(ms)
            composite = frame.convert("RGBA")
            for name, (box, patch) in boxes.items():
                crop = composite.crop(box)
                if patch is not None:
                    patch_box, color = patch
                    crop.paste(color, patch_box)
                pieces[name].append(crop)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".pixelai-split-", dir=dest.parent) as temp:
        bundle = Path(temp) / "bundle"
        bundle.mkdir()
        outputs = {}
        for name, frames in pieces.items():
            path, fmt, count = _encode(frames, durations, loop, bundle / name)
            selection = regions[name]
            outputs[name] = {"file": path.name, "format": fmt,
                             "crop": selection["crop"] if isinstance(selection, dict) else selection,
                             "frames": count, "verification": "static_pixels" if fmt == "PNG" else "exact_playback"}
            if isinstance(selection, dict):
                outputs[name]["matte_patch"] = selection["matte_patch"]
        report = {"source": source.name, "source_size": list(size), "source_frames": n,
                  "source_loop": loop, "duration_ms": sum(durations), "outputs": outputs}
        (bundle / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if dest.exists() or dest.is_symlink():
            raise ValueError("split-animation needs a new output directory")
        bundle.rename(dest)
    if args.json:
        print(json.dumps(report))
    else:
        print(f"Extracted {len(outputs)} verified regions to {dest}")
    return 0


def register(sub):
    command = sub.add_parser("split-animation", help="Extract and verify fixed regions from an animated GIF.")
    command.add_argument("image", help="Local animated GIF.")
    command.add_argument("--regions", required=True, help="JSON object mapping names to [X,Y,W,H] source rectangles.")
    command.add_argument("-o", "--output", required=True, help="New output directory.")
    command.add_argument("--json", action="store_true", help="Print the extraction report.")
    command.set_defaults(func=run)
