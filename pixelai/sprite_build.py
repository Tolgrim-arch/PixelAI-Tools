"""Move whole layers and registered clips between editable sprite documents."""

from __future__ import annotations

from copy import deepcopy
from math import isclose

from PIL import Image

from pixelai.atlas_reader import MAX_PIXELS, check_size
from pixelai.manifest import _integer
from pixelai.sprite_document import Sprite
from pixelai.sprite_retouch import render


def empty(name, size, clips=None, transitions=None):
    return Sprite({"format": "pixelai.sprite", "schema_version": 1, "name": name,
                   "size": list(size), "frames": [], "clips": deepcopy(clips or {}),
                   "transitions": deepcopy(transitions or [])})


def one_clip(sprite, clip=None):
    if clip is None and len(sprite.clips) == 1:
        return next(iter(sprite.clips))
    if clip not in sprite.clips:
        raise ValueError(f"Choose one clip from {', '.join(sprite.clips)}")
    return clip


def whole(value):
    """Inputs may share a fractional pivot, but no layer can land on half a pixel."""
    if not isclose(value, round(value), abs_tol=1e-8, rel_tol=0):
        raise ValueError("Alignment requires fractional travel. Set compatible pivots on the native grid.")
    return round(value)


def add(point, delta):
    return [point[0] + delta[0], point[1] + delta[1]]


def move(frame, delta):
    """Move all cell-local coordinates together, including hidden layers."""
    for key in ("pivot", "ground_anchor", "sort_origin"):
        if key in frame:
            frame[key] = add(frame[key], delta)
    for key, point in frame.get("sockets", {}).items():
        frame["sockets"][key] = add(point, delta)
    for region in frame.get("regions", []):
        region["polygon"] = [add(point, delta) for point in region["polygon"]]
    for layer in frame["layers"]:
        layer["at"] = add(layer["at"], delta)


def _resolve(sprite, index):
    """Bake approved changes into a derivative. Preserve occluded paint when possible."""
    cell, images = render(sprite, index)
    layers = sprite.frames[index]["layers"]
    edits = {tuple(c["at"]) for batch in sprite.data.get("retouches", [])
             if batch["active"] and batch["scope"] != "ink"
             for c in batch["targets"].get(str(index), [])}
    copied = set()
    extra = None
    for x, y in sorted(edits):
        color = cell.getpixel((x, y))
        target = None
        for layer in reversed(layers):
            name = layer["name"]
            if name not in images:
                continue
            u, v = x-layer["at"][0], y-layer["at"][1]
            image = images[name]
            if not (0 <= u < image.width and 0 <= v < image.height and image.getpixel((u, v))[3]):
                continue
            if name not in copied:
                images[name] = image.copy()
                copied.add(name)
            images[name].putpixel((u, v), color if target is None else (0, 0, 0, 0))
            target = name
            if color[3] == 255:
                break
        if target is None and color[3]:
            if extra is None:
                extra = Image.new("RGBA", sprite.size)
            extra.putpixel((x, y), color)
    return images, extra


def copy_frame(source, index, target):
    """Resolve a ledger on its original grid before deriving new frame indices."""
    frame = deepcopy(source.frames[index])
    if source.data.get("retouches"):
        images, extra = _resolve(source, index)
    else:
        images, extra = {}, None
    names = set()
    for layer in frame["layers"]:
        name = layer["name"]
        names.add(name)
        image = images.get(name, source.images[layer["image"]])
        layer.update(target.layer(name, image, layer["at"]))
    if extra is not None:
        name = "additions"
        while name in names:
            name += "_"
        frame["layers"].append(target.layer(name, extra))
    return frame


def snapshot(source):
    result = empty(source.data["name"], source.size, source.clips, source.data.get("transitions"))
    for index in range(len(source.frames)):
        result.frames.append(copy_frame(source, index, result))
    result.validate()
    return result


def grow(sprite, *, border=0, fixed=False):
    """Pad all poses equally for moving paint. Report left/top/right/bottom."""
    _integer(border, "border")
    w, h = sprite.size
    left = top = right = bottom = 0
    for frame in sprite.frames:
        for layer in frame["layers"]:
            image = sprite.images[layer["image"]]
            x, y = layer["at"]
            left, top = max(left, -x), max(top, -y)
            right, bottom = max(right, x+image.width-w), max(bottom, y+image.height-h)
    padding = [value + border for value in (left, top, right, bottom)]
    if fixed and any(padding):
        raise ValueError(f"Paint would be clipped. Required padding [left, top, right, bottom] is {padding}.")
    sprite.size = w + padding[0] + padding[2], h + padding[1] + padding[3]
    check_size(sprite.size, len(sprite.frames))
    sprite.data["size"] = list(sprite.size)
    for frame in sprite.frames:
        move(frame, padding[:2])
    sprite.validate()
    return padding


def assemble(inputs, *, name, border=0):
    """Combine whole documents or selected clips. Keep reused indices and per-clip data."""
    _integer(border, "border")
    selections = {}
    mapping = {}
    count = pixels = 0
    used = set()
    pivot = [0, 0]
    for sprite, selected, alias in inputs:
        clips = {one_clip(sprite, selected): alias} if selected is not None else {k: k for k in sprite.clips}
        for key in clips.values():
            if key in used:
                raise ValueError(f"Duplicate clip {key!r}. Choose a distinct name with --take DIR CLIP NEW_NAME.")
            used.add(key)
        if sprite not in selections:
            selections[sprite] = ({}, {})
            pixels += sum(image.width * image.height for image in sprite.images.values())
        destinations, indices = selections[sprite]
        if destinations.keys() & clips.keys():
            raise ValueError("Select each action only once per source")
        destinations.update(clips)
        mapping.update({alias: (sprite, key) for key, alias in clips.items()})
        previous = len(indices)
        if selected is None:
            indices.update(dict.fromkeys(range(len(sprite.frames))))  # include unreferenced holds
        else:
            indices.update(dict.fromkeys(sprite.clips[selected]["frames"]))
        count += len(indices) - previous
        check_size((1, 1), count)
        if pixels > MAX_PIXELS * 4:
            raise ValueError("Combined paint exceeds the sprite pixel budget")
        for i in indices:
            pivot = [max(a, b) for a, b in zip(pivot, sprite.frames[i]["pivot"])]
    if not count:
        raise ValueError("Provide editable sprites or --take DIR CLIP NEW_NAME")
    pivot = add(pivot, [border, border])
    size = [0, 0]
    output = empty(name, size)
    lookups = {}
    for sprite, (clips, indices) in selections.items():
        lookup = lookups[sprite] = {}
        for i in indices:
            lookup[i] = len(output.frames)
            frame = copy_frame(sprite, i, output)
            delta = [whole(a-b) for a, b in zip(pivot, frame["pivot"])]
            size = [max(d, length + v + border) for d, length, v in zip(size, sprite.size, delta)]
            check_size(size, count)
            move(frame, delta)
            frame["pivot"] = pivot.copy()
            output.frames.append(frame)
        for edge in sprite.data.get("transitions", []):
            if edge["from"] in clips and edge["to"] in clips:
                output.data["transitions"].append({**deepcopy(edge), "from": clips[edge["from"]], "to": clips[edge["to"]]})
    for alias, (sprite, key) in mapping.items():
        clip = deepcopy(sprite.clips[key])
        clip["frames"] = [lookups[sprite][i] for i in clip["frames"]]
        output.clips[alias] = clip
    output.size = tuple(size)
    output.data["size"] = size
    output.validate()
    return output
