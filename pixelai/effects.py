"""The ``effect`` op: a timeline of marks painted with the flat color ramps of one element."""

from __future__ import annotations

import difflib
from typing import Any

from pixelai.canvas import Canvas
from pixelai.color import RGBA, parse_color
from pixelai.effect_library import recipe
from pixelai.elements import ramps_of
from pixelai.effect_marks import MARKS, Moment, Stage, mirrored

SIZES = (16, 32)
COMMON = ("mark", "born", "life", "at", "go", "pace", "orbit", "ramp", "heat", "only", "mirror", "note")
FIELDS = {name: tuple(fields.split()) for name, fields in {
    "disc": "r squash core lean", "star": "r points inner uneven turn squash hole seed",
    "cloud": "count r spread rise stagger turn fan hollow eat squash lit merge seed", "ring": "r width squash gaps turn",
    "sparks": "count r start reach length fan turn gravity squash seed", "arc": "r width from to head squash tilt",
    "bolt": "to bends sway width branches hold broken seed", "glint": "r", "spikes": "count length width base fan turn grow lit seed",
    "beam": "width length turn taper", "flame": "height width tongues sway turn span beat seed", "trail": "path long width", "rows": "rows",
}.items()}


def _whole(value, field, low, high) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"effect {field} must be a whole number from {low} to {high}, not {value!r}")
    return value


def _check_mark(index: int, mark: Any, ramps: dict[str, list]) -> dict[str, Any]:
    """Defaults filled in, or a message that names the mark and the fix."""
    kind = mark.get("mark") if isinstance(mark, dict) else None
    name = f"effect marks[{index}] ({kind})"
    if kind not in MARKS:
        raise ValueError(f"{name}: mark must be one of {', '.join(MARKS)}")
    allowed = (*COMMON, *FIELDS[kind])
    for field in mark:
        if field not in allowed:
            close = difflib.get_close_matches(field, allowed, 1)
            raise ValueError(f"{name}: unknown field {field!r}{f'; did you mean {close[0]!r}?' if close else ''} It takes {', '.join(allowed[1:])}")
    out = {"ramp": "glow", "heat": 3, "at": (16, 16), **mark}
    if out["ramp"] not in ramps:
        raise ValueError(f"{name}: ramp {out['ramp']!r} is not in colors, which has {', '.join(ramps)}")
    if not isinstance(out["at"], (list, tuple)) or len(out["at"]) != 2:
        raise ValueError(f"{name}: at is [x, y] on a 32 grid, such as [16, 16]")
    if "orbit" in out and (not isinstance(out["orbit"], (list, tuple)) or len(out["orbit"]) not in (3, 4)):
        raise ValueError(f"{name}: orbit is [width, height, turns, start in degrees], such as [11, 4, 1, 120]")
    for field, low in (("born", 0), ("life", 1), ("count", 1), ("points", 3), ("tongues", 1)):
        if field in out:
            _whole(out[field], f"marks[{index}].{field}", low, 240)
    if out.get("only", 16) not in SIZES:
        raise ValueError(f"{name}: only is the canvas size that shows the mark, 16 or 32")
    if kind == "bolt" and not isinstance(out.get("to"), (list, tuple)):
        raise ValueError(f"{name}: a bolt goes from at to to, both [x, y]")
    if kind == "trail" and (not isinstance(out.get("path"), list) or len(out["path"]) < 2):
        raise ValueError(f"{name}: a trail needs its path, such as [[0, 12], [18, 11], [26, 6]]")
    if kind == "rows":
        drawings = out.get("rows") or [""]
        steps = len(ramps[out["ramp"]])
        for rows in drawings if isinstance(drawings[0], list) else [drawings]:
            if not rows or len(set(map(len, rows))) != 1 or not rows[0]:
                raise ValueError(f"{name}: rows must be strings of the same length, one character per pixel")
            wrong = sorted({letter for row in rows for letter in row if letter not in ". " and not (letter.isdigit() and 1 <= int(letter) <= steps)})
            if wrong:
                raise ValueError(f"{name}: rows use {wrong[0]!r}; type '.' for empty, or 1 (darkest) to {steps} (lightest) of the ramp {out['ramp']!r}")
    return out


def resolve(op: dict[str, Any], palette: dict[str, RGBA] | None = None) -> dict[str, Any]:
    """Read an effect op: its recipe or its own marks, its colors and its length."""
    if "name" not in op and not isinstance(op.get("marks"), list):
        raise ValueError('effect needs marks, or the name of a recipe such as "name": "explosion" (pixelai effects lists them)')
    base = recipe(op["name"]) if "name" in op else {}
    colors = {**ramps_of(op.get("theme", base.get("theme", "fire"))), **op.get("colors", {})}
    for name, ramp in colors.items():
        if not isinstance(ramp, list) or not ramp:
            raise ValueError(f"effect colors.{name} must be a list of colors, dark to light")
    ramps = {name: [parse_color(color, palette or {}) for color in ramp] for name, ramp in colors.items()}
    size = op.get("size", 32)
    if size not in SIZES:
        raise ValueError(f"effect size must be 16 or 32, not {size!r}. For a bigger blast, place several effects with start and x, y")
    frames = _whole(op.get("frames", len(base.get("durations_ms", ())) or 8), "frames", 1, 120)
    marks = [_check_mark(index, mark, ramps) for index, mark in enumerate(op.get("marks", base.get("marks", [])))]
    return {"marks": marks, "ramps": ramps, "loop": bool(op.get("loop", base.get("loop", False))), "frames": frames, "size": size}


def length_of(ops: list[dict[str, Any]]) -> int:
    """Frames that a list of ops needs to show its effects to the end; 0 without effects that move."""
    return max((int(op.get("start", 0)) + resolve(op)["frames"] for op in ops if op.get("op") == "effect" and "frame" not in op), default=0)


def moments(mark: dict[str, Any], frame: int, frames: int, loop: bool) -> list[Moment]:
    """Every life of a mark on one frame, oldest first. In a loop a mark may outlive the cycle: its copies overlap."""
    born = mark.get("born", 0)
    life = mark.get("life", frames if loop else max(1, frames - born))
    if not loop:
        age = frame - born
        return [Moment(age, life, age / max(1, life - 1), frame, 0)] if 0 <= age < life else []
    last = life if life == frames else max(1, life - 1)  # one that never dies must meet its own first frame again
    return [Moment(age, life, age / last, frame, frames) for age in reversed(range((frame - born) % frames, life, frames))]


def stage_of(effect: dict[str, Any], age: int) -> Stage:
    stage = Stage(effect["size"], effect["ramps"])
    for mark in effect["marks"]:
        if mark.get("only", effect["size"]) != effect["size"]:
            continue
        for one in (mark, mirrored(mark)) if mark.get("mirror") else (mark,):
            for moment in moments(one, age, effect["frames"], effect["loop"]):
                MARKS[one["mark"]](stage, one, moment)
    return stage


def draw_effect(canvas: Canvas, palette: dict[str, RGBA], op: dict[str, Any], frame: int = 0) -> None:
    effect = resolve(op, palette)
    age = frame - _whole(op.get("start", 0), "start", 0, 10_000)
    if age < 0 or (age >= effect["frames"] and not effect["loop"]):
        return
    size = effect["size"]
    left = int(op.get("x", canvas.width // 2)) - size // 2
    top = int(op.get("y", canvas.height // 2)) - size // 2
    for (x, y), (ramp, step) in stage_of(effect, age % effect["frames"]).pixels.items():
        canvas.set_pixel(left + x, top + y, effect["ramps"][ramp][step - 1])
