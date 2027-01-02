"""Create, isolate and arrange named parts on the sprite's native pixel grid."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

from PIL import Image

from pixelai.asset_pack import open_image, valid_member
from pixelai.atlas_reader import MAX_PIXELS, check_size
from pixelai.color import parse_color
from pixelai.manifest import _integer, _point
from pixelai.sprite_build import add, empty, grow, snapshot, whole
from pixelai.sprite_document import REGISTRATION, registration


def _integers(values, label):
    if any(type(v) is not int for v in _point(values, label)):
        raise ValueError(f"{label} requires integer coordinates")
    return values


def _grid(rows, legend, name):
    if not isinstance(rows, list) or not rows or not isinstance(rows[0], str):
        raise ValueError(f"Layer {name!r} needs a list of text rows")
    size = len(rows[0]), len(rows)
    check_size(size)
    lookup = {}
    for mark, value in legend.items():
        if len(mark) != 1:
            raise ValueError(f"Expected one character per legend entry at {mark!r}")
        if mark not in (".", " "):
            lookup[mark] = parse_color(value)
    image = Image.new("RGBA", size)
    for y, row in enumerate(rows):
        if not isinstance(row, str) or len(row) != size[0]:
            raise ValueError(f"Layer {name!r} row {y} needs {size[0]} characters")
        for x, mark in enumerate(row):
            if mark in (".", " "):
                continue
            if mark not in lookup:
                raise ValueError(f"Layer {name!r} needs legend entry {mark!r} at [{x}, {y}]")
            image.putpixel((x, y), lookup[mark])
    return image


def _png(root, name):
    if not isinstance(name, str) or not valid_member(name):
        raise ValueError("Use a relative PNG inside the drawing directory")
    path = root / name
    if not path.resolve().is_relative_to(root) or path.stat().st_size > 32*1024*1024:
        raise ValueError("Use a local PNG up to 32 MiB inside the drawing directory")
    with open_image(path.read_bytes()) as image:
        if image.format != "PNG" or getattr(image, "is_animated", False):
            raise ValueError("Use a still PNG for each layer")
        return image.convert("RGBA")


def draw(source):
    path = Path(source).resolve()
    spec = json.loads(path.read_text(encoding="utf-8-sig"))
    fields = {"size", "name", "layers", "clip", "loop", "duration_ms", "legend", *REGISTRATION}
    if not isinstance(spec, dict) or set(spec) - fields:
        raise ValueError(f"Use a single drawing with fields {sorted(fields)}")
    size = _integers(spec.get("size"), "size")
    check_size(size)
    layers = spec.get("layers")
    if not isinstance(layers, list) or not 1 <= len(layers) <= 128:
        raise ValueError("Supply 1 to 128 paint layers in back-to-front order")
    clip = spec.get("clip", "default")
    result = empty(spec.get("name", path.stem), size, {clip: {"frames": [0], "loop": spec.get("loop", False)}})
    spec.setdefault("pivot", [size[0]//2, size[1]])
    frame = {**registration(spec), "duration_ms": spec.get("duration_ms", 125), "layers": []}
    result.frames.append(frame)
    total = 0
    for entry in layers:
        if not isinstance(entry, dict) or set(entry) - {"name", "at", "rows", "legend", "png", "visible"}:
            raise ValueError("Each layer accepts name, at, visible and either png or rows with a legend")
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip() or ("png" in entry) == ("rows" in entry):
            raise ValueError("Give each layer a name and exactly one of rows or png")
        if "png" in entry:
            image = _png(path.parent, entry["png"])
        else:
            image = _grid(entry["rows"], {**spec.get("legend", {}), **entry.get("legend", {})}, name)
        total += image.width * image.height
        if total > MAX_PIXELS * 4:
            raise ValueError("Drawing exceeds the layer pixel budget")
        layer = result.layer(name, image, _integers(entry.get("at", [0, 0]), "at"))
        if "visible" in entry:
            layer["visible"] = entry["visible"]
        frame["layers"].append(layer)
    result.validate()
    return result


def _index(frame, name):
    for i, layer in enumerate(frame["layers"]):
        if layer["name"] == name:
            return i
    raise ValueError(f"Unknown layer {name!r}. Available: {', '.join(l['name'] for l in frame['layers'])}")


def _frames(sprite, index):
    if index is None:
        return range(len(sprite.frames))
    if _integer(index, "frame") >= len(sprite.frames):
        raise ValueError(f"Choose a frame from 0 to {len(sprite.frames)-1}")
    return [index]


def inventory(sprite, frame=None):
    """List only the requested poses and count shared uses across the full sprite."""
    from collections import Counter

    uses = Counter(layer["image"] for f in sprite.frames for layer in f["layers"])
    frames = []
    for i in _frames(sprite, frame):
        layers = [{**layer, "size": list(sprite.images[layer["image"]].size), "uses": uses[layer["image"]]}
                  for layer in sprite.frames[i]["layers"]]
        frames.append({"frame": i, "layers": layers, "sockets": sprite.frames[i].get("sockets", {})})
    return {"size": list(sprite.size), "poses": frames, "retouches": len(sprite.data.get("retouches", []))}


def _mask(sprite, layer, boxes, colors, islands, stencil):
    """Union within each selector, intersection across selectors."""
    image = sprite.images[layer["image"]]
    left, top = layer["at"]
    chosen = Image.new("L", image.size)
    for y in range(image.height):
        for x in range(image.width):
            u, v = left+x, top+y
            value = image.getpixel((x, y))
            if not value[3] or (colors and value not in colors):
                continue
            if boxes and not any(a <= u < a+w and b <= v < b+h for a, b, w, h in boxes):
                continue
            if stencil is not None and not stencil.getpixel((u, v)):
                continue
            chosen.putpixel((x, y), 255)
    if not islands:
        return chosen
    seeds = [(u-left, v-top) for u, v in islands]
    connected = Image.new("L", image.size)
    while seeds:
        x, y = seeds.pop()
        if 0 <= x < image.width and 0 <= y < image.height and chosen.getpixel((x, y)):
            chosen.putpixel((x, y), 0)
            connected.putpixel((x, y), 255)
            seeds.extend([(x-1, y), (x+1, y), (x, y-1), (x, y+1)])
    return connected


def split(source, parent, name, *, frame=None, boxes=(), colors=(), islands=(), mask=None, relative=None):
    """Move exact RGBA pixels into a new layer at the same position in the stack."""
    if not (boxes or colors or islands or mask):
        raise ValueError("Choose paint with --rect, --color, --island or --mask")
    if relative and not (boxes or islands):
        raise ValueError("--relative-to requires a rectangle or an island seed")
    if any(w < 1 or h < 1 for a, b, w, h in boxes):
        raise ValueError("Use positive rectangle dimensions")
    colors = {parse_color(value) for value in colors}
    stencil = None
    if mask:
        path = Path(mask).resolve()
        stencil = _png(path.parent, path.name).getchannel("A")
        if stencil.size != source.size:
            raise ValueError("Use a transparent selection PNG of exactly the cell size")
    result = snapshot(source)
    counts = {}
    for i in _frames(result, frame):
        record = result.frames[i]
        pos = _index(record, parent)
        layer = record["layers"][pos]
        image = result.images[layer["image"]]
        if relative and relative not in record.get("sockets", {}):
            raise ValueError(f"Missing socket {relative!r} in frame {i}")
        dx, dy = map(whole, record.get("sockets", {}).get(relative, [0, 0]))
        rects = [(x+dx, y+dy, w, h) for x, y, w, h in boxes]
        seeds = [(x+dx, y+dy) for x, y in islands]
        if not relative and any(a < 0 or b < 0 or a+w > source.size[0] or b+h > source.size[1]
                                for a, b, w, h in rects):
            raise ValueError("Every selection rectangle must fit inside the native cell")
        chosen = _mask(result, layer, rects, colors, seeds, stencil)
        counts[i] = chosen.histogram()[255]
        blank = Image.new("RGBA", image.size)
        back = Image.composite(blank, image, chosen)
        front = Image.composite(image, blank, chosen)
        upper = {**deepcopy(layer), **result.layer(name, front, layer["at"])}
        layer.update(result.layer(parent, back, layer["at"]))
        record["layers"].insert(pos + 1, upper)
        if result.flatten(i).tobytes() != source.flatten(i).tobytes():
            raise ValueError(f"Split would change the visible paint in frame {i}")
    if not any(counts.values()):
        raise ValueError("Selection hit no painted pixels. Check sprite trace and layer list.")
    result.validate()
    return snapshot(result), counts


def arrange(source, name, *, frame=None, offset=None, visible=None, above=None, below=None,
            rename=None, sockets=(), fixed=False, solo=False):
    if not solo and all(v is None for v in (offset, visible, above, below, rename)):
        raise ValueError("Choose a change to visibility, offset, name or order")
    if offset is None and sockets:
        raise ValueError("Use --socket with --offset to move a registered point")
    result = snapshot(source)
    for i in _frames(result, frame):
        record = result.frames[i]
        pos = _index(record, name)
        layer = record["layers"][pos]
        if solo:
            for item in record["layers"]:
                item["visible"] = item is layer
        if visible is not None:
            layer["visible"] = visible
        if offset is not None:
            layer["at"] = add(layer["at"], _integers(offset, "offset"))
            for key in dict.fromkeys(sockets):
                if key not in record.get("sockets", {}):
                    raise ValueError(f"Missing socket {key!r} in frame {i}")
                record["sockets"][key] = add(record["sockets"][key], offset)
        if above is not None or below is not None:
            record["layers"].pop(pos)
            target = _index(record, above if above is not None else below)
            record["layers"].insert(target + int(above is not None), layer)
        if rename is not None:
            layer["name"] = rename
    padding = grow(result, fixed=fixed)
    return snapshot(result), padding
