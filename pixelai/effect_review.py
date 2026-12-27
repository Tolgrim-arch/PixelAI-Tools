"""Look at an effect as a strip of film and measure what only time can show.

An agent opens still pictures, so a GIF tells it nothing. The film puts every
drawing side by side with its time. The critique then checks the rhythm that
effect artists agree on: a fast peak, a slow end, nothing cut and no noise.
Sources are in docs/effects.md.
"""

from __future__ import annotations

from pathlib import Path
from statistics import median
from typing import Any

from PIL import Image, ImageDraw

from pixelai.canvas import Canvas
from pixelai.color_economy import SPRITE_COLORS
from pixelai.effect_marks import MARKS, Stage, mirrored
from pixelai.effects import draw_effect, length_of, moments, resolve
from pixelai.tone_ramp import to_oklch

GROUNDS = ("#22242e", "#7f9a55", "#f2ede0")  # night, grass and paper: an effect must read on all three
LATEST_PEAK = 0.5  # share of the time before the strongest drawing
LEFT_AT_END = 0.4  # share of the largest drawing that may still be there on the last one; a dark blob counts too
SLOWEST = 2000  # ms; the player waits for a one-shot
SPECKS = 7  # single pixels in one drawing, before the last two
CUT = 0.15  # share of a mark outside the canvas
LEAST_CHANGE = 0.12  # share of the pixels that change from one drawing of a loop to the next
JUMP = 2.4  # times the usual change
_MAY_LEAVE = ("beam", "bolt", "sparks")  # they come from outside or fly away
_AROUND = tuple((dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)


def film(takes: list[tuple[str, list[Canvas], list[int]]], path, grounds=GROUNDS, zoom: int | None = None) -> Path:
    """Every drawing of each take, left to right, with the millisecond at which it starts."""
    widest = max(sum(frame.width + 1 for frame in frames) for _, frames, _ in takes)
    zoom = zoom or max(2, min(6, 1500 // widest))
    named = any(title for title, _, _ in takes)
    margin, line = (76 if named else 4), 13
    height = sum((frames[0].height * zoom + 2) * len(grounds) + line for _, frames, _ in takes)
    sheet = Image.new("RGB", (margin + widest * zoom, height), "#14161d")
    draw, y = ImageDraw.Draw(sheet), 0
    for title, frames, durations in takes:
        start = 0
        for k, (frame, length) in enumerate(zip(frames, durations)):
            x = margin + k * (frame.width + 1) * zoom
            draw.text((x, y), str(start), fill="#8b93a7")
            start += length
            image = Image.new("RGBA", (frame.width, frame.height))
            image.putdata(frame.pixels)
            for row, ground in enumerate(grounds):
                tile = Image.new("RGBA", image.size, ground)
                tile.alpha_composite(image)
                sheet.paste(tile.convert("RGB").resize((image.width * zoom, image.height * zoom), Image.Resampling.NEAREST),
                            (x, y + line + row * (image.height * zoom + 2)))
        if title:
            draw.text((4, y + line), title, fill="#dfe4f0")
        y += (frames[0].height * zoom + 2) * len(grounds) + line
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)
    return path


def _alone(spec: dict[str, Any], effects: list[dict[str, Any]], count: int) -> list[dict[tuple[int, int], tuple]]:
    """The pixels of the effects on every frame, without the character or the scene around them."""
    drawings = []
    for frame in range(count):
        canvas = Canvas(int(spec["width"]), int(spec["height"]))
        for op in effects:
            draw_effect(canvas, {}, op, frame)
        drawings.append({(k % canvas.width, k // canvas.width): color for k, color in enumerate(canvas.pixels) if color[3]})
    return drawings


def _strength(pixels) -> float:
    """Size and light together: a white flash counts more than a dark cloud of the same size."""
    return sum(to_oklch(color)[0] ** 2 for color in pixels.values())


def _change(one, other) -> float:
    return sum(one.get(spot) != other.get(spot) for spot in one.keys() | other.keys()) / max(1.0, (len(one) + len(other)) / 2)


def _cut_marks(op) -> list[tuple[float, int, str]]:
    """Marks that lose much of their shape at the border of the canvas."""
    effect, found = resolve(op), []
    for index, mark in enumerate(effect["marks"]):
        if mark["mark"] in _MAY_LEAVE or mark.get("only", effect["size"]) != effect["size"]:
            continue
        inside = outside = 0
        for frame in range(effect["frames"]):
            stage = Stage(effect["size"], effect["ramps"])
            for one in (mark, mirrored(mark)) if mark.get("mirror") else (mark,):
                for moment in moments(one, frame, effect["frames"], effect["loop"]):
                    MARKS[one["mark"]](stage, one, moment)
            inside, outside = inside + len(stage.pixels), outside + stage.cut
        share = outside / max(1, inside + outside)
        if share > CUT:
            found.append((round(share, 2), index, mark["mark"]))
    return sorted(found, reverse=True)


def critique(spec: dict[str, Any], durations: list[int]) -> list[dict[str, Any]]:
    """What hurts the effect ops of a spec, the worst first. Empty is not approval: open the film."""
    effects = [op for op in spec.get("ops", []) if op.get("op") == "effect" and "frame" not in op]
    count = min(len(durations), length_of(effects))
    if count < 2:
        return []
    drawings, issues = _alone(spec, effects, count), []
    strength = [_strength(pixels) for pixels in drawings]
    loop = all(resolve(op)["loop"] for op in effects)
    top = max(range(count), key=strength.__getitem__)
    total = sum(durations[:count])

    def report(measure, value, limit, problem, fix):
        issues.append({"measure": measure, "value": round(value, 2), "limit": limit, "problem": problem, "fix": fix})

    if not strength[top]:
        return []  # check already warns about an empty sprite
    for share, index, kind in _cut_marks(effects[0])[:1]:
        report("cut", share, CUT, f"marks[{index}] ({kind}) loses part of its shape at the border of the canvas.",
               "Lower its r, spread, length or go, or move at toward [16, 16]. If the blast must be bigger, use 32, or several effects.")
    if loop:
        steps = [_change(drawings[k], drawings[(k + 1) % count]) for k in range(count)]
        if max(steps) < LEAST_CHANGE:
            report("still", max(steps), LEAST_CHANGE, "The loop hardly moves.", "Give the marks a shorter life, a go, or a list in r and heat.")
        elif steps[-1] > JUMP * median(steps[:-1]) and steps[-1] > 0.5:
            report("jump", steps[-1] / median(steps[:-1]), JUMP, "The last drawing does not lead to the first one: the loop jumps.",
                   "Set loop true in the op, so that births wrap around, and give frames the length of the file.")
    else:
        before = sum(durations[:top]) / total
        if before > LATEST_PEAK:
            report("late_peak", before, LATEST_PEAK, f"The strongest drawing is frame {top}, past the middle: it arrives without force.",
                   "Shorten what comes before it, or let the smoke be smaller and darker than the blast.")
        left = len(drawings[-1]) / max(map(len, drawings))
        if left > LEFT_AT_END and len(drawings[-1]) > int(spec["width"]) * int(spec["height"]) / 10:  # loose sparks are an end
            report("does_not_end", left, LEFT_AT_END, "The last drawing is still full, so the effect vanishes at once.",
                   "Let it break up: hollow 0.3 on clouds, gaps on rings, a hole that grows on stars, or two more frames of life.")
        if total > SLOWEST:
            report("slow", total, SLOWEST, "The effect lasts longer than the action it belongs to.", "A hit takes 200-500 ms, an explosion with smoke 700-1500.")
        if count > 3 and len(set(durations[:count])) == 1:
            report("even_time", durations[0], 0, "Every drawing lasts the same, so nothing hits.",
                   "Fast first, slow later: 40-60 ms for the flash, 60-80 for the body, 90-120 for the end (durations_ms).")
        marks = [mark for op in effects for mark in resolve(op)["marks"]]
        if len(marks) > 2 and len({(mark.get("born", 0), mark.get("life")) for mark in marks}) == 1:
            report("one_beat", 1, 2, "Every mark is born and dies on the same frame.", "Take turns: flash, then body and sparks, then smoke that outlives them.")
    specks = [sum(not any((x + dx, y + dy) in pixels for dx, dy in _AROUND) for x, y in pixels) for pixels in drawings]
    busy = max(range(max(1, count - 2)) if not loop else range(count), key=specks.__getitem__)
    if specks[busy] > SPECKS:
        report("specks", specks[busy], SPECKS, f"Frame {busy} has many single pixels: it reads as noise.", "Fewer sparks, longer and thicker (count, length, r); one pixel is for the last frames.")
    colors = {color for pixels in drawings for color in pixels.values()}
    if len(colors) > SPRITE_COLORS:
        report("tones", len(colors), SPRITE_COLORS, "Too many colors for an effect: it loses its element.", "One ramp for the energy, one for the smoke and a small accent.")
    return issues


def review(spec: dict[str, Any], frames: list[Canvas], durations: list[int], path) -> dict[str, Any]:
    """The film of a finished effect and its critique, for ``pixelai check``."""
    return {"film": str(film([("", frames, durations)], path).resolve()), "critique": critique(spec, durations)}
