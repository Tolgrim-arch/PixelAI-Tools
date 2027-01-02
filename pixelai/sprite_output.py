"""Native sprite review and portable export. Reopen the output before publishing it."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, features

from pixelai.animation_contract import grid_places
from pixelai.atlas_reader import check_size, read_atlas
from pixelai.exporter import export_gif, export_godot_tres
from pixelai.film import film
from pixelai.manifest import load_manifest
from pixelai.release_files import canvas_of, write_sheet
from pixelai.sprite_document import Sprite, fresh_path, new_directory, registration, write_json
from pixelai.workflow_animation_split import _display_digest, _timeline, _verified_output


def _runtime(sprite, sheet, places):
    w, h = sprite.size
    frames = []
    for i, (record, (x, y)) in enumerate(zip(sprite.frames, places, strict=True)):
        frames.append({"id": str(i), "rect": [x*w, y*h, w, h], "duration_ms": record["duration_ms"],
                       **registration(record)})
    return {"schema_version": 1, "asset_id": sprite.data["name"], "texture": sheet.name,
            "texture_sha256": hashlib.sha256(sheet.read_bytes()).hexdigest(), "frames": frames,
            "clips": {key: {**clip, "frames": list(map(str, clip["frames"]))} for key, clip in sprite.clips.items()},
            "transitions": sprite.data.get("transitions", [])}


def export_sprite(sprite: Sprite, destination, columns=None, *, godot=True):
    sprite.validate()
    count = len(sprite.frames)
    if columns is None:
        used = [i for clip in sprite.clips.values() for i in clip["frames"]]
        widest = max(len(clip["frames"]) for clip in sprite.clips.values())
        columns = ("clips" if sorted(used) == list(range(count)) and widest * sprite.size[0] <= 2048
                   else min(count, max(1, 2048 // sprite.size[0])))
    places, across, down = grid_places(count, columns, sprite.clips)
    check_size([across * sprite.size[0], down * sprite.size[1]])
    images = [sprite.flatten(i) for i in range(count)]
    times = [f["duration_ms"] for f in sprite.frames]
    anchors = [registration(frame) for frame in sprite.frames]
    warnings = []
    with new_directory(destination) as folder:
        sheet = folder / "sheet.png"
        write_sheet(sheet, images, [f"frame-{i}" for i in range(count)], columns, times, sprite.clips,
                    anchors=anchors, transitions=sprite.data.get("transitions"))
        with Image.open(sheet) as png:
            restored = read_atlas(png, json.loads(sheet.with_suffix(".json").read_text("utf-8")))
        if ([r["duration_ms"] for r in restored.records] != times or restored.clips != sprite.clips
                or [registration(r) for r in restored.records] != anchors
                or any(_display_digest(a) != _display_digest(b) for a, b in zip(images, restored.images, strict=True))):
            raise ValueError("Saved atlas failed the round-trip check")
        if any(image.getchannel("A").getbbox() is None for image in images):
            warnings.append("Blank frames preserved in sheet.json. Universal manifests require visible frames.")
        else:
            runtime = folder / "runtime.json"
            write_json(runtime, _runtime(sprite, sheet, places))
            load_manifest(runtime)
        if godot:
            canvases = [canvas_of(image) for image in images]
            for canvas, record in zip(canvases, anchors, strict=True):
                canvas.attachments.append({"type": "runtime", **record})
            export_godot_tres(sheet, folder / "sheet.tres", canvases, columns=columns,
                              durations_ms=times, clips=sprite.clips, portable=True)
            if any(c.get("repeat", 0) > 1 for c in sprite.clips.values()):
                warnings.append("SpriteFrames supports loop or once. Observe finite repeat counts from sheet.json in game code.")
        files = [str(Path(destination) / path.name) for path in sorted(folder.iterdir())]
    return {"files": files, "frames": count, "size": list(sprite.size), "verified": True, "warnings": warnings,
            "next": "Inspect the proof and run pixelai animation-check on sheet.json. Verification covers pixels and metadata."}


def save_playback(images, times, loop, output, scale=1, repeat=None):
    """Write a movie at authored time. Verify lossless formats by visible runs."""
    suffix = output.suffix.lower()
    if suffix not in (".gif", ".webp", ".apng"):
        raise ValueError("For motion choose .apng, .webp or .gif")
    if not 1 <= scale <= 8:
        raise ValueError("Choose an integer scale from 1 to 8")
    w, h = images[0].size
    check_size((w * scale, h * scale), len(images))
    plays = repeat if loop and repeat else 0 if loop else 1
    warnings = []
    if suffix == ".gif":
        export_gif([canvas_of(frame) for frame in images], output, durations_ms=times,
                   loop=None if plays == 1 else max(0, plays-1), scale=scale)
        warnings.append("GIF uses indexed colors, a transparency threshold and 10 ms ticks. Use APNG for exact review.")
        return warnings
    if suffix == ".webp" and not features.check("webp"):
        raise ValueError("This Pillow installation lacks WebP. Use .apng.")
    if max(times) > 65535 and suffix == ".apng":
        raise ValueError("Use APNG holds of 65535 ms or less")
    if scale > 1:
        images = [frame.resize((w * scale, h * scale), Image.Resampling.NEAREST) for frame in images]
    if len(images) == 1:
        raise ValueError("This clip is a still. Use .png with --frame 0 for an exact frame.")
    options = {"save_all": True, "append_images": images[1:], "duration": times, "loop": plays}
    if suffix == ".apng":
        images[0].save(output, "PNG", **options, blend=0, disposal=0)
    else:
        images[0].save(output, "WEBP", **options, lossless=True, exact=True, allow_mixed=False)
    if not _verified_output(output, _timeline(images, times), images[0].size, plays):
        raise ValueError("The movie changed visible pixels or timing. Use the PNG sheet and JSON instead.")
    return warnings


def proof(sprite, output, *, clip=None, frame=None, at_ms=None, scale=None):
    """A film strip, one native pose, or the actual playback of one clip."""
    path = fresh_path(output)
    if scale is not None and not 1 <= scale <= 8:
        raise ValueError("Scale must be 1 to 8")
    if clip is not None and clip not in sprite.clips:
        raise ValueError(f"Choose a clip from {', '.join(sprite.clips)}")
    if frame is not None and clip is not None:
        raise ValueError("--frame uses an absolute index. Omit --clip or use --at-ms.")
    names = [clip] if clip else list(sprite.clips)
    animated = path.suffix.lower() != ".png"
    if (animated or at_ms is not None) and len(names) != 1:
        raise ValueError(f"Choose one --clip from {', '.join(names)}")
    if at_ms is not None:
        frame = sprite.sample(names[0], at_ms)[0]
    if frame is not None and animated:
        raise ValueError("Save a single frame to .png")
    warnings = []
    with TemporaryDirectory(dir=path.parent) as temp:
        draft = Path(temp) / path.name
        if frame is not None:
            image = sprite.flatten(frame)
            if scale:
                size = tuple(v * scale for v in image.size)
                check_size(size)
                image = image.resize(size, Image.Resampling.NEAREST)
            image.save(draft)
        else:
            strips = []
            zoom = scale or (1 if animated else 5)
            slots = sum(len(sprite.clips[name]["frames"]) for name in names)
            if slots * sprite.size[0] * sprite.size[1] * zoom ** 2 > 16_777_216 or slots > 1024:
                raise ValueError("Choose a shorter --clip, a smaller --scale or one --frame for review")
            cache = {}
            for name in names:
                action = sprite.clips[name]
                sequence = action["frames"]
                for i in sequence:
                    if i not in cache:
                        cache[i] = sprite.flatten(i)
                images = [cache[i] for i in sequence]
                times = [sprite.frames[i]["duration_ms"] for i in sequence]
                strips.append({"name": name, "images": images, "times": times,
                               "loop": action["loop"], "hit": action.get("hit_frame")})
            if animated:
                warnings = save_playback(images, times, action["loop"], draft, zoom, action.get("repeat"))
            else:
                film(strips, draft, zoom=scale)
        draft.rename(fresh_path(path))
    return {"output": str(path), "frame": frame, "warnings": warnings, "approved": False}
