"""Trace pixels and replay guarded edits over the original, unmodified paint."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw

from pixelai.animation_review_sheet import _font
from pixelai.color import parse_color
from pixelai.grid_cli import _rgba_to_hex
from pixelai.sprite_document import Sprite, new_directory, write_json


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def fingerprint(sprite):
    """Digest paths within the document, never the directory containing it."""
    return _hash([sprite.data, {name: [list(image.size), hashlib.sha256(image.tobytes()).hexdigest()]
                               for name, image in sprite.images.items()}])


def _inside(image, xy):
    x, y = xy
    return type(x) is int and type(y) is int and 0 <= x < image.width and 0 <= y < image.height


def _guard(image, xy):
    x, y = xy
    return image.crop((x - 1, y - 1, x + 2, y + 2)).tobytes().hex()


def _verify(image, change, batch, index):
    at = change["at"]
    if _inside(image, at) and _guard(image, at) == change["guard"]:
        return
    x, y = at
    nearby = [[u, v] for v in range(max(0, y-4), min(image.height, y+5))
              for u in range(max(0, x-4), min(image.width, x+5)) if _guard(image, [u, v]) == change["guard"]]
    hint = f" Possible move to {nearby[0]}." if len(nearby) == 1 else ""
    raise ValueError(f"Stale edit {batch['id']} at frame {index}, {at}.{hint} Review or undo before export.")


def _write_changes(images, changes, batch, index):
    """Check the complete patch against its input before any neighbor changes."""
    for change in changes:
        _verify(images[change["layer"]], change, batch, index)
    for change in changes:
        images[change["layer"]].putpixel(tuple(change["at"]), parse_color(change["to"]))


def _layout(layers):
    return _hash([[layer["name"], layer["image"], layer["at"], layer.get("visible", True)] for layer in layers])


def _overlap(upper, lower):
    return [upper["image"], lower["image"], upper["at"][0] - lower["at"][0],
            upper["at"][1] - lower["at"][1]]


def render(sprite, index):
    """Shared edits affect layer paint. Conditional edits act on the composed cell."""
    layers = sprite.frames[index]["layers"]
    visible = {layer["name"]: layer for layer in layers if layer.get("visible", True)}
    images = {name: sprite.images[layer["image"]] for name, layer in visible.items()}
    history = [(batch, batch["targets"][str(index)]) for batch in sprite.data.get("retouches", [])
               if batch["active"] and str(index) in batch["targets"]]
    for batch, changes in history:
        if batch["scope"] != "ink":
            continue
        for name in {edit["layer"] for edit in changes}:
            if name not in visible or any(c["image"] != visible[name]["image"] for c in changes if c["layer"] == name):
                raise ValueError(f"Stale edit {batch['id']}: layer {name!r} changed in frame {index}")
            images[name] = images[name].copy()
        _write_changes(images, changes, batch, index)
    cell = Image.new("RGBA", sprite.size)
    for name, layer in visible.items():
        cell.alpha_composite(images[name], dest=tuple(layer["at"]))
    for batch, changes in history:
        if batch["scope"] == "ink":
            continue
        if batch["scope"] == "layout" and _layout(layers) != batch["layout"]:
            raise ValueError(f"Stale layout for edit {batch['id']} at frame {index}")
        if batch["scope"] == "overlap":
            for change in changes:
                a, b = change["pair"]
                if a not in visible or b not in visible or _overlap(visible[a], visible[b]) != change["relation"]:
                    raise ValueError(f"Stale overlap for edit {batch['id']} at frame {index}")
        _write_changes({"": cell}, changes, batch, index)
    return cell, images


def _stack(layers, images, at):
    result = []
    for layer in reversed(layers):
        if layer["name"] not in images:
            continue
        image = images[layer["name"]]
        uv = tuple(v - base for v, base in zip(at, layer["at"]))
        if _inside(image, uv) and image.getpixel(uv)[3]:
            result.append({**layer, "source_xy": list(uv), "color": _rgba_to_hex(image.getpixel(uv))})
    return result


def trace(sprite, index, at):
    if type(index) is not int or not 0 <= index < len(sprite.frames):
        raise ValueError(f"Choose --frame 0 to {len(sprite.frames)-1}")
    cell, images = render(sprite, index)
    if not _inside(cell, at):
        raise ValueError("Trace coordinates must be inside the native cell")
    layers = _stack(sprite.frames[index]["layers"], images, at)
    for entry in layers:
        entry["uses"] = [{"frame": i, "at": [x+y for x, y in zip(layer["at"], entry["source_xy"])]}
                         for i, frame in enumerate(sprite.frames) for layer in frame["layers"]
                         if layer["image"] == entry["image"] and layer.get("visible", True)]
    edits = []
    for batch in sprite.data.get("retouches", []):
        for change in batch["targets"].get(str(index), []):
            xy = change["at"]
            if batch["scope"] == "ink":
                layer = next((l for l in sprite.frames[index]["layers"] if l["name"] == change["layer"]), None)
                if layer:
                    xy = [x + y for x, y in zip(xy, layer["at"])]
            if xy == list(at) and batch["active"]:
                edits.append(batch["id"])
    return {"frame": index, "at": list(at), "color": _rgba_to_hex(cell.getpixel(tuple(at))),
            "layers_front_first": layers, "edits": edits}


def _requested(sprite, index, points, edited):
    cell = sprite.flatten(index)
    if edited:
        with Image.open(edited) as source:
            if source.format != "PNG" or source.size != cell.size or getattr(source, "is_animated", False):
                raise ValueError("Give one edited PNG of the native cell size")
            other = source.convert("RGBA")
        points = [(x, y, other.getpixel((x, y))) for y in range(cell.height) for x in range(cell.width)
                  if cell.getpixel((x, y)) != other.getpixel((x, y))]
    result = {}
    for x, y, color in points:
        xy = (int(x), int(y))
        if not _inside(cell, xy) or xy in result:
            raise ValueError(f"Use each in-bounds pixel once: {xy}")
        rgba = parse_color(color)
        old = cell.getpixel(xy)
        if old != rgba and (old[3] or rgba[3]):
            result[xy] = _rgba_to_hex(rgba)
    if not 1 <= len(result) <= 4096:
        raise ValueError("A retouch needs 1 to 4096 changed pixels")
    return result


def _targets(sprite, index, edits, scope, against):
    reference = sprite.frames[index]["layers"]
    _, images = render(sprite, index)
    marks = {}
    for xy in edits:
        stack = _stack(reference, images, xy)
        if scope in ("ink", "overlap") and not stack:
            raise ValueError(f"No source pixel at {xy}. Use frame scope to add paint.")
        if scope == "overlap" and not any(layer["name"] == against for layer in stack[1:]):
            raise ValueError(f"Name a covered layer with --against at {xy}. Check sprite trace.")
        marks[xy] = stack
    targets = {}
    for i, frame in enumerate(sprite.frames):
        if scope == "frame" and i != index:
            continue
        if scope == "layout" and _layout(reference) != _layout(frame["layers"]):
            continue
        cell, paints = render(sprite, i)
        layers = {layer["name"]: layer for layer in frame["layers"] if layer.get("visible", True)}
        changes = []
        for xy, color in edits.items():
            entry = {"layer": "", "at": list(xy), "to": color}
            image = cell
            if scope in ("ink", "overlap"):
                top = marks[xy][0]
                name, uv = top["name"], top["source_xy"]
                if name not in layers or layers[name]["image"] != top["image"]:
                    continue
                if scope == "ink":
                    image = paints[name]
                    entry.update(layer=name, image=top["image"], at=uv)
                else:
                    other = next(layer for layer in marks[xy] if layer["name"] == against)
                    relation = _overlap(top, other)
                    if against not in layers or _overlap(layers[name], layers[against]) != relation:
                        continue
                    point = [a+b for a, b in zip(layers[name]["at"], uv)]
                    stack = _stack(frame["layers"], paints, point)
                    if not stack or stack[0]["name"] != name or not any(l["name"] == against for l in stack[1:]):
                        continue
                    entry.update(at=point, pair=[name, against], relation=relation)
            entry["guard"] = _guard(image, entry["at"])
            changes.append(entry)
        if changes:
            targets[str(i)] = changes
    return targets


def _preview(folder, before, after, indices):
    w, h = before.size
    if max(w, h) > 1024:
        raise ValueError("Retouch review supports cells up to 1024 pixels per side")
    zoom = max(1, min(8, 260 // max(w, h)))
    native = max(w, h) <= 64
    width, height = max(100 + 2*w if native else 96, w*zoom), h*zoom
    head = max(20, h + 6) if native else 20
    row = height + head + 8
    page = max(1, 1750 // row)
    pages = []
    for start in range(0, len(indices), page):
        group = indices[start:start+page]
        board = Image.new("RGB", (3 * (width+8)+8, row*len(group)+8), "#1c1c2b")
        draw = ImageDraw.Draw(board)
        font = _font("DejaVuSans.ttf", 12)
        for line, index in enumerate(group):
            a, b = before.flatten(index), after.flatten(index)
            diff = Image.new("RGBA", a.size)
            for y in range(h):
                for x in range(w):
                    if a.getpixel((x, y)) != b.getpixel((x, y)):
                        diff.putpixel((x, y), (244,189,97,255) if b.getpixel((x, y))[3] else (253,102,148,255))
            for column, (label, image) in enumerate((("Before", a), ("After", b), ("Changed", diff))):
                left, top = 8+column*(width+8), 4+line*row
                draw.text((left, top), f"{index}  {label}", fill="#f8f6ef", font=font)
                if native:
                    for number, ground in enumerate(("#303148", "#e6decb")):
                        tile = Image.new("RGBA", (w, h), ground)
                        tile.alpha_composite(image)
                        board.paste(tile, (left + width - w - number * (w + 4), top))
                panel = Image.new("RGBA", (w, h), "#747686" if column < 2 else "#323349")
                panel.alpha_composite(image)
                board.paste(panel.resize((w*zoom, height), Image.Resampling.NEAREST), (left, top + head))
        filename = "affected.png" if not start else f"affected-{start//page+1}.png"
        board.save(folder / filename)
        pages.append(filename)
    return pages


def propose(sprite, output, *, index, points=None, edited=None, scope="frame", against=None, note=""):
    if scope not in ("frame", "ink", "layout", "overlap") or bool(against) != (scope == "overlap"):
        raise ValueError("Use --against LAYER only with --scope overlap")
    edits = _requested(sprite, index, points, edited)
    targets = _targets(sprite, index, edits, scope, against)
    if not targets or sum(len(group) for group in targets.values()) > 65536:
        raise ValueError("Choose a narrower retouch scope or fewer points")
    batch = {"id": len(sprite.data.get("retouches", [])) + 1, "active": True, "note": note, "scope": scope, "targets": targets}
    if scope == "layout":
        batch["layout"] = _layout(sprite.frames[index]["layers"])
    preview = Sprite(deepcopy(sprite.data), sprite.images)
    preview.data.setdefault("retouches", []).append(batch)
    affected = sorted(map(int, targets))
    changed = [i for i in affected if preview.flatten(i).tobytes() != sprite.flatten(i).tobytes()]
    if index not in changed:
        raise ValueError("A later composite edit hides this change. Choose frame scope or undo the covering edit.")
    proposal = {"source": fingerprint(sprite), "batch": batch}
    with new_directory(output) as folder:
        pages = _preview(folder, sprite, preview, affected)
        proposal["previews"] = [hashlib.sha256((folder / page).read_bytes()).hexdigest() for page in pages]
        write_json(folder / "proposal.json", {**proposal, "digest": _hash(proposal)})
    return {"id": batch["id"], "scope": scope, "affected": affected, "visible_changes": changed,
            "previews": [str(Path(output) / page) for page in pages],
            "next": "Open every preview. Apply the proposal to a fresh folder only if the reach is correct."}


def apply(sprite, proposal, output):
    data = json.loads((Path(proposal) / "proposal.json").read_text(encoding="utf-8-sig"))
    digest = data.pop("digest", None)
    if digest != _hash(data) or data["source"] != fingerprint(sprite):
        raise ValueError("The source or proposal changed after review. Make a new proposal.")
    for number, expected in enumerate(data["previews"], 1):
        page = Path(proposal) / ("affected.png" if number == 1 else f"affected-{number}.png")
        if hashlib.sha256(page.read_bytes()).hexdigest() != expected:
            raise ValueError("A review sheet changed. Make a new proposal.")
    updated = Sprite(deepcopy(sprite.data), sprite.images)
    updated.data.setdefault("retouches", []).append(data["batch"])
    return _publish(updated, output)


def history(sprite):
    edits = []
    issues = []
    for batch in sprite.data.get("retouches", []):
        edits.append({k: batch[k] for k in ("id", "note", "scope", "active")} |
                     {"frames": sorted(map(int, batch["targets"]))})
    for i in range(len(sprite.frames)):
        try:
            sprite.flatten(i)
        except ValueError as exc:
            issues.append({"frame": i, "error": str(exc)})
    return {"edits": edits, "conflicts": issues}


def _publish(sprite, output):
    for batch in sprite.data.get("retouches", []):
        if batch["active"] and any(not 0 <= int(i) < len(sprite.frames) for i in batch["targets"]):
            raise ValueError(f"Missing target frames for edit {batch['id']}")
    report = history(sprite)
    if report["conflicts"]:
        raise ValueError(report["conflicts"][0]["error"])
    return {**report, "document": str(sprite.save(output))}


def undo(sprite, number, output):
    updated = Sprite(deepcopy(sprite.data), sprite.images)
    for batch in updated.data.get("retouches", []):
        if batch["id"] == number and batch["active"]:
            batch["active"] = False
            return _publish(updated, output)
    raise ValueError(f"No active edit {number}")


def reapply(sprite, revision, output):
    new = Sprite.load(revision)
    if new.size != sprite.size or new.data.get("retouches") or new.clips != sprite.clips:
        raise ValueError("Use an unedited revision with matching cell and clip order")
    if not sprite.data.get("retouches"):
        raise ValueError("No edits to reapply")
    new.data["retouches"] = deepcopy(sprite.data["retouches"])
    return _publish(new, output)
