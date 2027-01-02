"""Measure socket trajectories and registered foot slip on the actual clip clock."""

from __future__ import annotations

import math

from PIL import Image, ImageDraw

from pixelai.animation_review_sheet import _font
from pixelai.sprite_document import fresh_path


def _delta(a, b):
    return [a[0]-b[0], a[1]-b[1]]


def _rounded(values):
    return [round(v, 4) or 0 for v in values]


def measure(sprite, clip=None, *, velocity=None, sockets=None, tolerance=1):
    if clip is None and len(sprite.clips) == 1:
        clip = next(iter(sprite.clips))
    if clip not in sprite.clips:
        raise ValueError(f"Choose one --clip from {', '.join(sprite.clips)}")
    if tolerance < 0 or not math.isfinite(tolerance) or (velocity and not all(map(math.isfinite, velocity))):
        raise ValueError("Velocity must be finite and the slip tolerance must be finite and nonnegative")
    action = sprite.clips[clip]
    sequence = action["frames"]
    names = sorted({key for i in sequence for key in sprite.frames[i].get("sockets", {})})
    if not names:
        raise ValueError("No registered sockets. Add sockets to sprite.json or import a fresh pixelai act sheet.")
    wanted = list(dict.fromkeys(sockets or names))
    elapsed, samples, issues = 0, [], []
    for slot, index in enumerate(sequence):
        frame = sprite.frames[index]
        points = frame.get("sockets", {})
        image = sprite.flatten(index)
        for name in wanted:
            if name not in points:
                if sockets:
                    issues.append({"code": "missing_socket", "socket": name, "slot": slot, "frame": index})
                continue
            x, y = map(math.floor, points[name])
            if not (0 <= x < image.width and 0 <= y < image.height and image.getpixel((x, y))[3]):
                issues.append({"code": "off_paint", "socket": name, "slot": slot, "frame": index})
        samples.append({"frame": index, "slot": slot, "at_ms": elapsed, "duration_ms": frame["duration_ms"],
                        "pivot": frame["pivot"], "points": {k: points[k] for k in wanted if k in points},
                        "contacts": frame.get("contacts", []), "events": frame.get("events", [])})
        elapsed += frame["duration_ms"]

    # The outgoing hold determines how far the root has moved at the next plant.
    # Fit one velocity to all plant intervals, with the same clock across a loop seam.
    pairs = []
    for slot, left in enumerate(samples):
        if slot+1 == len(samples) and not action["loop"]:
            continue
        right = samples[(slot+1) % len(samples)]
        for name in sorted(set(left["contacts"]) & set(right["contacts"])):
            start = sprite.frames[left["frame"]]["sockets"][name]
            end = sprite.frames[right["frame"]]["sockets"][name]
            travel = _delta(_delta(end, right["pivot"]), _delta(start, left["pivot"]))
            pairs.append((slot, name, left["duration_ms"]/1000, travel))
    weights = sum(dt ** 2 for _, _, dt, _ in pairs)
    fit = [-sum(dt * xy[axis] for _, _, dt, xy in pairs) / weights for axis in range(2)] if weights else None
    speed = velocity if velocity is not None else fit or [0, 0]
    intervals = []
    for slot, name, dt, travel in pairs:
        slip = math.hypot(*(travel[k] + dt*speed[k] for k in (0, 1)))
        record = {"socket": name, "slot": slot, "next_slot": (slot+1) % len(samples),
                  "slip_px": round(slip, 4)}
        intervals.append(record)
        if slip > tolerance + 1e-8:
            issues.append({**record, "code": "foot_slip"})
    return {"clip": clip, "duration_ms": elapsed, "sockets": wanted, "samples": samples,
            "suggested_velocity": _rounded(fit) if fit else None, "velocity": _rounded(speed),
            "plant_intervals": intervals, "issues": issues, "passed": not issues,
            "warnings": [] if intervals else ["No consecutive contacts. Foot slip is unmeasured."]}


def write_paths(sprite, report, output):
    """Native samples stay untouched. Crosshairs and planted rings live on the zoom."""
    path = fresh_path(output)
    if path.suffix.lower() != ".png":
        raise ValueError("Use .png for the path review")
    colors = ("#62edd3", "#ffbe57", "#f071b7", "#9bd6ff", "#dbf566", "#bc93ff", "#ff8260", "#f7f6eb")
    w, h = sprite.size
    names, samples = report["sockets"], report["samples"]
    if len(samples) > 96 or max(w,h) > 256 or len(names) > len(colors):
        raise ValueError("Choose a shorter clip (up to 96 poses), at most 8 --socket names, and cells up to 256 px")
    # One crop for all poses, so horizontal drift and jumps remain visible.
    boxes = [box for sample in samples if (box := sprite.flatten(sample["frame"]).getbbox())]
    if not boxes:
        boxes = [(0, 0, w, h)]
    x0, y0 = min(b[0] for b in boxes) - 2, min(b[1] for b in boxes) - 2
    x1, y1 = max(b[2] for b in boxes) + 2, max(b[3] for b in boxes) + 2
    width_px, height_px = x1-x0, y1-y0
    zoom = max(1, min(12, 240 // max(width_px, height_px)))
    cell_w, cell_h = max(width_px*zoom, w, 140) + 12, height_px*zoom + h + 33
    columns = min(len(samples), 6)
    width = max(420, cell_w * columns + 8, 135 * len(names))
    height = cell_h * math.ceil(len(samples) / columns) + 72
    if width * height > 16_777_216:
        raise ValueError("Shorten the clip to fit the review")
    board = Image.new("RGB", (width, height), "#1b1c2a")
    draw = ImageDraw.Draw(board)
    font = _font("DejaVuSans.ttf", 12)
    draw.text((8, 6), f"{report['clip']}    {report['duration_ms']} ms    {report['velocity']} px/s    rings = contact", fill="#ecebe7", font=font)
    for j, name in enumerate(names):
        draw.text((8 + j * 135, 29), name, fill=colors[j], font=font)
    bad = {issue["slot"] for issue in report["issues"]}
    for slot, sample in enumerate(samples):
        left, top = 8 + slot % columns * cell_w, 57 + slot // columns * cell_h
        ink = "#ff886b" if slot in bad else "#ebeced"
        draw.text((left, top), f"{sample['frame']}    {sample['at_ms']} ms", fill=ink, font=font)
        image = sprite.flatten(sample["frame"])
        cell = Image.new("RGBA", (w, h), "#686e81")
        cell.alpha_composite(image)
        board.paste(cell, (left, top+18))
        if sample["events"]:
            draw.text((left+w+6, top+18), ", ".join(sample["events"]), font=font, fill="#ffc750")
        crop = Image.new("RGBA", (width_px, height_px), "#686e81")
        crop.alpha_composite(image, dest=(-x0, -y0))
        view = crop.resize((width_px*zoom, height_px*zoom), Image.Resampling.NEAREST)
        pen = ImageDraw.Draw(view)
        for j, name in enumerate(names):
            if name not in sample["points"]:
                continue
            x, y = (int((math.floor(v) - origin + .5)*zoom)
                    for v, origin in zip(sample["points"][name], (x0, y0)))
            r = max(2, zoom//2)
            pen.line((x-r-1, y, x+r+1, y), fill="#101126", width=3)
            pen.line((x, y-r-1, x, y+r+1), fill="#101126", width=3)
            if name in sample["contacts"]:
                pen.ellipse((x-r-2, y-r-2, x+r+2, y+r+2), outline=colors[j])
            pen.line((x-r, y, x+r, y), fill=colors[j])
            pen.line((x, y-r, x, y+r), fill=colors[j])
        board.paste(view, (left, top+h+22))
    board.save(path)
    return str(path)
