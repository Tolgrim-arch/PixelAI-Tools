"""Find enclosed holes exposed by moving parts. Never repair the drawing silently."""

from __future__ import annotations

from collections import defaultdict
from math import ceil
import hashlib
from pathlib import Path

from PIL import Image, ImageDraw

from pixelai.animation_review_sheet import _font
from pixelai.manifest import _integer
from pixelai.sprite_build import whole
from pixelai.sprite_retouch import render
from pixelai.sprite_document import fresh_path


def _neighbors(x, y):
    return ((x-1, y), (x+1, y), (x, y-1), (x, y+1))


def _holes(image, alpha):
    """Edge-connected empty space is exterior. Diagonal contact alone is enclosed."""
    w, h = image.size
    values = bytearray(image.getchannel("A").point([int(a >= alpha) for a in range(256)]).tobytes())
    regions = []
    for start in range(w*h):
        if values[start]:
            continue
        values[start] = 1
        work = [start]
        region = []
        outside = False
        while work:
            i = work.pop()
            x, y = i % w, i // w
            if not x or x == w-1 or not y or y == h-1:
                outside = True
            if not outside:
                region.append((x, y))
            for u, v in _neighbors(x, y):
                j = v*w + u
                if 0 <= u < w and 0 <= v < h and not values[j]:
                    work.append(j)
                    values[j] = 1
        if not outside:
            regions.append(region)
    return regions


def _adjacent(images, frame, x, y, alpha):
    for layer in frame["layers"]:
        if not layer.get("visible", True):
            continue
        image = images[layer["name"]]
        u, v = x-layer["at"][0], y-layer["at"][1]
        touches = sum(1 for a, b in _neighbors(u, v) if 0 <= a < image.width and 0 <= b < image.height
                      and image.getpixel((a, b))[3] >= alpha)
        if touches:
            yield (layer["name"], layer["image"], u, v), touches


def _recommendations(sprite, proposals):
    suggestions = []
    for (layer, path, x, y), values in proposals.items():
        image = sprite.images[path]
        suggestions.append({"layer": layer, "image": path, "source_xy": [x, y],
                            "needs_expansion": not (0 <= x < image.width and 0 <= y < image.height),
                            "frames": sorted(values["frames"]), "neighbor_edges": values["touches"]})
    suggestions.sort(key=lambda r: (-len(r["frames"]), r["needs_expansion"], -r["neighbor_edges"],
                                    r["layer"], r["image"], r["source_xy"]))
    return suggestions[:128]


def audit(source, *, rest=None, clip=None, size=2, budget=None, alpha=1):
    """Compare layouts against one reference, aligning the cells by their pivots."""
    if _integer(size, "gap size", 1) > 128 or _integer(alpha, "alpha", 1) > 255:
        raise ValueError("Use --size 1 to 128 and --alpha 1 to 255")
    if budget is not None:
        _integer(budget, "gap budget")
    if source.size[0]*source.size[1] > 262144:
        raise ValueError("Use cells up to 262144 pixels for a gap audit")
    if clip is not None and clip not in source.clips:
        raise ValueError(f"Choose a clip from {', '.join(source.clips)}")
    indices = source.clips[clip]["frames"] if clip is not None else range(len(source.frames))
    if rest is None:
        rest = source.clips.get("calm", {"frames": indices})["frames"][0]
    if _integer(rest, "rest") >= len(source.frames):
        raise ValueError("Choose a resting frame inside the document")
    sprite = source
    base = _holes(sprite.flatten(rest), alpha)
    ignored = {q for region in base for p in region for q in (p, *_neighbors(*p))}
    small = sum(len(g) <= size for g in base)
    layouts = defaultdict(list)
    for index in dict.fromkeys(indices):
        frame = sprite.frames[index]
        key = tuple((item["name"], item["image"], *item["at"]) for item in frame["layers"]
                    if item.get("visible", True))
        # Edited poses can share a layout and still have different holes.
        change = hashlib.sha256(sprite.flatten(index).tobytes()).digest() if sprite.data.get("retouches") else None
        layouts[(tuple(frame["pivot"]), key, change)].append(index)
    records = []
    proposals = defaultdict(lambda: {"frames": set(), "touches": 0})
    found = marked = 0
    for frames in layouts.values():
        index = frames[0]
        pose = sprite.frames[index]
        dx, dy = [whole(a-b) for a, b in zip(pose["pivot"], sprite.frames[rest]["pivot"])]
        cell, images = render(sprite, index)
        current = [hole for hole in _holes(cell, alpha) if len(hole) <= size]
        candidates = []
        for region in current:
            if any((x-dx, y-dy) in ignored for x, y in region):
                continue
            marked += len(region)
            if marked > 16384:
                raise ValueError("Too many candidates. Narrow the audit with --clip or --size.")
            names = set()
            for x, y in region:
                for key, edges in _adjacent(images, pose, x, y, alpha):
                    names.add(key[0])
                    proposals[key]["frames"].update(frames)
                    proposals[key]["touches"] += edges
            candidates.append({"pixels": [list(p) for p in sorted(region)], "neighbors": sorted(names)})
        found += len(candidates)
        records.append({"frames": frames, "small_holes": len(current), "change_from_rest": len(current)-small,
                        "candidates": candidates})
    return {"rest": rest, "rest_small_holes": small, "size": size, "alpha": alpha, "budget": budget,
            "arrangements": len(records), "with_net_increase": sum(r["change_from_rest"] > 0 for r in records),
            "with_candidates": sum(bool(r["candidates"]) for r in records), "candidate_count": found,
            "passed": budget is None or found <= budget, "layouts": records,
            "suggestions": _recommendations(sprite, proposals), "suggestion_count": len(proposals),
            "next": "Inspect marked gaps at 1×. Check suggested layer coordinates in every affected pose before changing paint."}


def review(sprite, report, output):
    """Unmarked native poses, enlarged gap markers and the reference on each page."""
    target = Path(output)
    if target.suffix.lower() != ".png" or max(sprite.size) > 256:
        raise ValueError("Choose a PNG and cells up to 256 pixels for a gap proof")
    w, h = sprite.size
    boxes = [sprite.flatten(index).getbbox() for index in [report["rest"], *[r["frames"][0] for r in report["layouts"]]]]
    boxes = [box for box in boxes if box] or [(0, 0, w, h)]
    x_min, y_min = min(b[0] for b in boxes)-1, min(b[1] for b in boxes)-1
    sw, sh = max(b[2] for b in boxes)-x_min+1, max(b[3] for b in boxes)-y_min+1
    zoom = max(1, min(10, 200 // max(sw, sh)))
    cw, ch = max(140, sw*zoom, w)+10, h + sh*zoom + 37
    across = max(2, min(7, 1450 // cw))
    capacity = across * max(1, 1550 // ch) - 1
    compare = [r for r in report["layouts"] if r["candidates"]]
    if not compare:
        compare = [r for r in report["layouts"] if report["rest"] not in r["frames"]]
    pages = max(1, ceil(len(compare)/capacity))
    if pages > 24:
        raise ValueError("Narrow the proof with --clip. More than 24 pages would be needed.")
    paths = [fresh_path(target if i == 0 else target.with_name(f"{target.stem}-{i+1}.png")) for i in range(pages)]
    for page, path in enumerate(paths):
        cells = [{"frames": [report["rest"]], "candidates": []}, *compare[page*capacity:(page+1)*capacity]]
        width = max(480, cw*min(across, len(cells))+10)
        board = Image.new("RGB", (width, ceil(len(cells)/across)*ch+43), "#191b29")
        pen = ImageDraw.Draw(board)
        font = _font("DejaVuSans.ttf", 12)
        label = f"New gaps    {report['candidate_count']} regions    {report['with_candidates']} layouts    {page+1}/{pages}"
        pen.text((8, 8), label, fill="#f3eee6", font=font)
        for j, item in enumerate(cells):
            index = item["frames"][0]
            left, top = 8 + j % across*cw, 35 + j // across*ch
            count = len(item["candidates"])
            label = 'gap' if count == 1 else 'gaps'
            title = f"rest   {index}" if j == 0 else f"{index}    {count} {label}"
            pen.text((left, top), title, font=font, fill="#f6a57d" if count else "#e8e7e4")
            cell = Image.new("RGBA", (w, h), "#666d81")
            cell.alpha_composite(sprite.flatten(index))
            board.paste(cell, (left, top+18))
            crop = Image.new("RGBA", (sw, sh), "#666d81")
            crop.alpha_composite(cell, dest=(-x_min, -y_min))
            view = crop.resize((sw*zoom, sh*zoom), Image.Resampling.NEAREST)
            draw = ImageDraw.Draw(view)
            for region in item["candidates"]:
                for x, y in region["pixels"]:
                    x0, y0 = (x-x_min)*zoom, (y-y_min)*zoom
                    draw.rectangle((x0, y0, x0+zoom-1, y0+zoom-1), fill="#ff416a",
                                   outline="#ffe78c" if zoom > 2 else None)
            board.paste(view, (left, top+h+22))
        board.save(path)
    return list(map(str, paths))
