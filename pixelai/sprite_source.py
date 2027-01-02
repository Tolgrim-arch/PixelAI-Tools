"""Choose an animation source, preserve its timing and register it on one grid."""

from __future__ import annotations

import json
from pathlib import PurePosixPath
import struct

from pixelai.animation_contract import clips_by_index
from pixelai.asset_pack import PICTURES, TIMING, open_image, open_pack, valid_member
from pixelai.atlas_reader import Atlas, MAX_CELS, MAX_PIXELS, check_size, is_sheet, read_atlas, read_playback
from pixelai.manifest import _integer, _point, manifest_from_bytes


def _unpack(fmt, raw, offset, stop):
    if offset + struct.calcsize(fmt) > stop:
        raise ValueError("Truncated Aseprite timing file")
    return struct.unpack_from(fmt, raw, offset)


def _tags(raw, offset, stop):
    count, = _unpack("<H8x", raw, offset, stop)
    offset += 10
    tags = []
    for _ in range(count):
        first, last, mode, repeat, length = _unpack("<HHBH10xH", raw, offset, stop)
        offset += 19
        if offset + length > stop or mode > 3:
            raise ValueError("Malformed Aseprite frame tag")
        name = raw[offset:offset + length].decode("utf-8")
        offset += length
        tags.append({"name": name, "from": first, "to": last, "repeat": repeat,
                     "direction": ("forward", "reverse", "pingpong", "pingpong_reverse")[mode]})
    return tags


def ase_timing(raw):
    """Only the header, exposure lengths and tags. The PNG supplies all paint."""
    length, magic, count, w, h, speed = _unpack("<IHHHH6xH", raw, 0, len(raw))
    if magic != 0xA5E0 or length != len(raw) or length < 128:
        raise ValueError("Invalid Aseprite header or file size")
    check_size((w, h), count)
    times, tags, offset = [], [], 128
    for index in range(count):
        size, kind, legacy, ms, chunks = _unpack("<IHHH2xI", raw, offset, length)
        end = offset + size
        if kind != 0xF1FA or size < 16 or end > length:
            raise ValueError(f"Invalid Aseprite frame {index}")
        times.append(_integer(ms or speed, f"duration of frame {index}", 1))
        offset += 16
        for _ in range(chunks or legacy):
            size, kind = _unpack("<IH", raw, offset, end)
            if size < 6 or offset + size > end:
                raise ValueError(f"Malformed chunk in Aseprite frame {index}")
            if kind == 0x2018:
                tags += _tags(raw, offset + 6, offset + size)
            offset += size
        offset = end
    return (w, h), times, tags


def _grid(image, cell, count, ms, times=None, tags=None):
    w, h = cell
    check_size(cell)
    across, right = divmod(image.width, w)
    down, bottom = divmod(image.height, h)
    count = across * down if count is None else _integer(count, "count", 1)
    if right or bottom or count > across * down:
        raise ValueError("The PNG must divide into whole cells and contain at least --count cells")
    check_size(cell, count)
    rows = [{"x": i % across * w, "y": i // across * h, "w": w, "h": h,
             "duration_ms": times[i] if times else 125} for i in range(count)]
    return read_atlas(image, {"tile_width": w, "tile_height": h, "frames": rows,
                             "meta": {"frameTags": tags or []}}, ms=ms)


def _manifest(data, image, raw):
    frames = data.get("frames")
    if not isinstance(frames, list) or not 1 <= len(frames) <= MAX_CELS:
        raise ValueError("Invalid manifest frame count")
    pixels = 0
    for row in frames:
        size = row["rect"][2:]
        check_size(size)
        pixels += size[0] * size[1]
    if pixels > MAX_PIXELS:
        raise ValueError("Manifest exceeds the restored pixel budget")
    manifest_from_bytes(data, raw, image=image)
    ids = {row["id"]: i for i, row in enumerate(frames)}
    cells = []
    for row in frames:
        x, y, w, h = row["rect"]
        cells.append(image.crop((x, y, x+w, y+h)))
    clips = {name: {**clip, "frames": [ids[key] for key in clip["frames"]]}
             for name, clip in data["clips"].items()}
    return Atlas(cells, frames, clips, data.get("transitions", []))


def _json(raw):
    value = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError("Sheet metadata must be an object")
    return value


def _matching(pack, name):
    if PurePosixPath(name).suffix.lower() != ".png":
        return None
    choices = []
    for candidate in pack.timing_for(name):
        if candidate.lower().endswith(".json"):
            data = _json(pack.read(candidate))
            if not is_sheet(data) and "texture" not in data:
                continue  # A render recipe can also sit next to its preview.
        choices.append(candidate)
    if len(choices) > 1:
        raise ValueError(f"Several timing files match. Choose --timing ID from {choices} or --timing none.")
    return choices[0] if choices else None


def _texture(name, data):
    image = data.get("texture") or data.get("meta", {}).get("image") or data.get("image")
    if not image:
        return str(PurePosixPath(name).with_suffix(".png"))
    if not isinstance(image, str) or not valid_member(image) or "!" in image:
        raise ValueError("Expected a relative texture inside the pack")
    archive, separator, path = name.rpartition("!")
    return archive + separator + str(PurePosixPath(path).parent / image)


def _decode(pack, name, timing, cell, count, ms, warnings):
    if timing is not None and cell is not None and timing != "none":
        raise ValueError("Choose either metadata or manual --cell and --count")
    if name.lower().endswith(".json"):
        if timing is not None or cell is not None or count is not None:
            raise ValueError("A sheet JSON already declares its layout and timing")
        timing, name = name, _texture(name, _json(pack.read(name)))
    elif timing is None and cell is None:
        timing = _matching(pack, name)
    elif timing == "none":
        timing = None
    if PurePosixPath(name).suffix.lower() not in PICTURES:
        raise ValueError("Select the PNG as --member and its .ase or .aseprite file as --timing")
    if count is not None and cell is None:
        raise ValueError("--count requires --cell W H")
    raw = pack.read(name)
    with open_image(raw) as image:
        if timing:
            suffix = PurePosixPath(timing).suffix.lower()
            if suffix not in TIMING or image.format != "PNG" or getattr(image, "is_animated", False):
                raise ValueError("Use a still PNG with a .json, .ase or .aseprite timing file")
            meta = pack.read(timing)
            if suffix == ".json":
                data = _json(meta)
                if "texture" in data:
                    atlas = _manifest(data, image.convert("RGBA"), raw)
                else:
                    atlas = read_atlas(image, data, ms=ms)
            else:
                cell, times, tags = ase_timing(meta)
                atlas = _grid(image, cell, len(times), ms, times, tags)
        elif getattr(image, "is_animated", False):
            if cell is not None:
                raise ValueError("An animated image already has frame boundaries")
            atlas = read_playback(image, "default")
        else:
            if cell is None:
                warnings.append("No layout selected. Treating the image as one cell. Use --cell W H for a grid.")
            atlas = _grid(image, cell or image.size, count, ms)
            if ms is None:
                warnings.append("No holds supplied. Using 125 ms per cell. Set --ms to choose a different time.")
    for record in atlas.records:
        if ms is not None:
            record["duration_ms"] = _integer(ms, "--ms", 1)
        if record["duration_ms"] < 1:
            raise ValueError("Missing frame duration. Supply --ms N.")
    return atlas, name, timing


def _select_clip(atlas, clip, loop):
    if clip is not None:
        if clip in atlas.clips:
            chosen = atlas.clips[clip]
            order = list(dict.fromkeys(chosen["frames"]))
            indices = {frame: k for k, frame in enumerate(order)}
            atlas.images = [atlas.images[i] for i in order]
            atlas.records = [atlas.records[i] for i in order]
            atlas.clips = {clip: {**chosen, "frames": [indices[i] for i in chosen["frames"]]}}
        elif list(atlas.clips) == ["default"]:
            atlas.clips = {clip: atlas.clips["default"]}
        else:
            raise ValueError(f"Unknown clip {clip!r}. Available: {', '.join(atlas.clips)}")
    if loop is not None:
        for entry in atlas.clips.values():
            entry["loop"] = loop
            entry.pop("repeat", None)
    clips_by_index(len(atlas.images), atlas.clips)


def load_source(source, *, member=None, timing=None, cell=None, count=None, ms=None,
                clip=None, loop=None, pivot=None):
    """Return the decoded cells and a portable report for the agent."""
    warnings = []
    with open_pack(source) as pack:
        atlas, name, timing = _decode(pack, pack.select(member), timing, cell, count, ms, warnings)
    _select_clip(atlas, clip, loop)
    atlas.transitions = [edge for edge in atlas.transitions
                         if edge["from"] in atlas.clips and edge["to"] in atlas.clips]
    if len({frame.size for frame in atlas.images}) != 1:
        raise ValueError("Use a common untrimmed size across the clip, or choose one --clip")
    size = atlas.images[0].size
    if pivot is None and any("pivot" not in r for r in atlas.records):
        boxes = [box for frame in atlas.images if (box := frame.getchannel("A").getbbox())]
        default = [size[0] // 2, max((b[3] for b in boxes), default=size[1])]
        warnings.append(f"Estimated one pivot at {default}. Check ground contact and use --pivot X Y if needed.")
    else:
        default = pivot
    for record in atlas.records:
        point = _point(pivot if pivot is not None else record.get("pivot", default), "pivot")
        if any(not 0 <= value <= limit for value, limit in zip(point, size)):
            raise ValueError("--pivot must be inside the native cell or on its edge")
        record["pivot"] = point
    summary = {"member": name, "timing": timing, "size": list(size), "frames": len(atlas.images),
               "durations_ms": [row["duration_ms"] for row in atlas.records], "clips": atlas.clips,
               "pivots": [row["pivot"] for row in atlas.records], "warnings": warnings,
               "sockets": sorted({key for row in atlas.records for key in row.get("sockets", {})}),
               "events": sorted({key for row in atlas.records for key in row.get("events", [])})}
    return atlas, summary
