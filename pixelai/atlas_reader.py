"""Restore native cells and clip order from sprite sheets, without resampling."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageSequence

from pixelai.animation_contract import clips_by_index
from pixelai.manifest import _integer, _point

MAX_CELS = 4096
MAX_PIXELS = 16 * 1024 * 1024


@dataclass
class Atlas:
    """One record per source image. Clip indices may skip or reuse records."""

    images: list[Image.Image]
    records: list[dict]
    clips: dict
    transitions: list[dict] = field(default_factory=list)


def is_sheet(data):
    return isinstance(data, dict) and "frames" in data and (
        "tile_width" in data or "meta" in data or
        isinstance(data["frames"], dict) or
        (isinstance(data["frames"], list) and bool(data["frames"])
         and isinstance(data["frames"][0], dict) and "frame" in data["frames"][0])
    )


def sheet_path(path: Path, data: dict) -> Path:
    """Resolve only a sibling PNG named by the sidecar, or one with the same stem."""
    name = data.get("meta", {}).get("image") or data.get("image") or path.with_suffix(".png").name
    if (not isinstance(name, str) or not name.lower().endswith(".png") or
            any(c in name for c in "/\\:") or (path.parent / name).resolve().parent != path.parent):
        raise ValueError("Sheet metadata must reference a PNG beside the JSON")
    return path.parent / name


def check_size(size, count=1):
    if len(size) != 2 or any(type(i) is not int or i < 1 for i in size):
        raise ValueError("Expected positive integer cell width and height")
    if not 1 <= count <= MAX_CELS or size[0] * size[1] * count > MAX_PIXELS:
        raise ValueError(f"Limit the sheet to {MAX_CELS} frames and {MAX_PIXELS} decoded pixels")


def read_playback(image: Image.Image, name: str) -> Atlas:
    """Read complete, composited exposures. Leave missing times visible to QA."""
    # GIF counts extra plays. APNG and WebP count total plays.
    repeat = "loop" in image.info if image.format == "GIF" else image.info.get("loop", 1) != 1
    poster = bool(image.info.get("default_image", False))
    images, records = [], []
    for i, frame in enumerate(ImageSequence.Iterator(image)):
        if poster and i == 0:
            continue
        check_size(frame.size, len(records) + 1)
        images.append(frame.convert("RGBA"))  # WebP exposes the hold only after loading.
        records.append({"id": str(len(records)), "duration_ms": round(frame.info.get("duration", 0))})
    return Atlas(images, records, {name: {"frames": list(range(len(images))), "loop": repeat}})


def _rect(fields, label):
    if not isinstance(fields, dict):
        raise ValueError(f"{label} must contain x, y, w, h")
    return tuple(_integer(fields.get(k), f"{label}.{k}", int(k in ("w", "h"))) for k in "xywh")


def _clips(data, meta, count):
    explicit = data.get("clips", meta.get("clips"))
    if explicit is not None:
        return clips_by_index(count, explicit)
    tags = meta.get("frameTags", [])
    if not isinstance(tags, list) or len(tags) > MAX_CELS:
        raise ValueError("Expected an array of frame tags")
    named = {}
    total = 0
    for tag in tags:
        name = tag.get("name")
        if not isinstance(name, str) or not name.strip() or name in named:
            raise ValueError("Frame tags need unique, nonempty names")
        first, last = (_integer(tag.get(k), f"{name}.{k}") for k in ("from", "to"))
        direction = tag.get("direction", "forward").replace("_", "").lower()
        if first > last or last >= count or direction not in ("forward", "reverse", "pingpong", "pingpongreverse"):
            raise ValueError(f"Invalid range or direction for tag {name!r}")
        sequence = list(range(first, last + 1))
        if direction.endswith("reverse"):
            sequence.reverse()
        if direction.startswith("pingpong"):
            sequence += sequence[-2:0:-1]
        total += len(sequence)
        if total > 65536:
            raise ValueError("Too many frame references in tags")
        repeat = _integer(int(tag.get("repeat") or 0), f"{name}.repeat")
        named[name] = {"frames": sequence, "loop": repeat != 1}
        if repeat > 1:
            named[name]["repeat"] = repeat
    return clips_by_index(count, named or None)


def _pivot(row, data, meta, size):
    feet = data.get("feet", meta.get("feet"))
    if isinstance(feet, dict):
        feet = [feet.get("x"), feet.get("y")]
    if feet is not None:
        return _point(feet, "feet")
    if "pivot" in row:
        pivot = row["pivot"]
        if isinstance(pivot, dict):
            unit = _point([pivot.get("x"), pivot.get("y")], "pivot")
            return [round(value * length, 6) for value, length in zip(unit, size)]
        return _point(pivot, "pivot")
    return None


def read_atlas(image: Image.Image, data: dict, *, ms=None) -> Atlas:
    """Decode PixelAI and Aseprite array/hash layouts. An explicit ms overrides holds."""
    if not is_sheet(data):
        raise ValueError("Expected a PixelAI sheet or Aseprite JSON atlas")
    meta, rows = data.get("meta", {}), data["frames"]
    if not isinstance(meta, dict) or not isinstance(rows, (list, dict)) or not 1 <= len(rows) <= MAX_CELS:
        raise ValueError("Expected a nonempty sheet with at most 4096 frames")
    check_size(image.size)
    if "size" in meta and (meta["size"]["w"], meta["size"]["h"]) != image.size:
        raise ValueError("The atlas size in the metadata does not match the PNG")
    if getattr(image, "is_animated", False):
        raise ValueError("An animated PNG cannot serve as a still sheet")
    image = image.convert("RGBA")
    pairs = rows.items() if isinstance(rows, dict) else enumerate(rows)
    images, records = [], []
    decoded = 0
    for label, row in pairs:
        if not isinstance(row, dict) or row.get("rotated", False):
            raise ValueError(f"Frame {label}: use unrotated rectangles")
        x, y, w, h = _rect(row.get("frame", row), f"frame {label}")
        if x + w > image.width or y + h > image.height:
            raise ValueError(f"Frame {label} lies outside the sheet")
        if "tile_width" in data and (w, h) != (data["tile_width"], data.get("tile_height")):
            raise ValueError(f"Frame {label} does not match the sheet cell")
        if row.get("trimmed") and not {"sourceSize", "spriteSourceSize"} <= row.keys():
            raise ValueError(f"Frame {label} lacks its trim placement or original size")
        source = row.get("sourceSize", {"w": w, "h": h})
        size = (source["w"], source["h"])
        check_size(size)
        decoded += size[0] * size[1]
        if decoded > MAX_PIXELS:
            raise ValueError("Restored cells exceed the decoded pixel budget")
        dx, dy, tw, th = _rect(row["spriteSourceSize"], "spriteSourceSize") if "spriteSourceSize" in row else (0, 0, w, h)
        if (tw, th) != (w, h) or dx + w > size[0] or dy + h > size[1]:
            raise ValueError(f"Frame {label} does not fit its untrimmed cell")
        cell = Image.new("RGBA", size)
        cell.paste(image.crop((x, y, x + w, y + h)), (dx, dy))
        duration = ms if ms is not None else row.get("duration_ms", row.get("duration"))
        duration = _integer(duration, f"frame {label} duration in milliseconds", 1)
        attachments = row.get("attachments", [])
        poses = [a for a in attachments if a.get("type") == "pose"]
        implicit = poses[0] if len(poses) == 1 else {}
        runtime = next((a for a in attachments if a.get("type") == "runtime"), row.get("pixelai", implicit))
        record = {key: value for key, value in runtime.items() if key != "type"}
        pivot = record.get("pivot") or _pivot(row, data, meta, size)
        if pivot is not None:
            if any(not 0 <= v <= limit for v, limit in zip(_point(pivot, "pivot"), size)):
                raise ValueError(f"Frame {label} pivot falls outside its untrimmed cell")
            record["pivot"] = pivot
        record.update(id=str(len(records)), name=str(row.get("name", row.get("filename", label))),
                      duration_ms=duration, rect=[x, y, w, h], offset=[dx, dy])
        records.append(record)
        images.append(cell)
    clips = _clips(data, meta, len(images))
    if sum(len(c["frames"]) for c in clips.values()) > 65536:
        raise ValueError("Too many frame references in clips")
    return Atlas(images, records, clips, meta.get("transitions", []))
