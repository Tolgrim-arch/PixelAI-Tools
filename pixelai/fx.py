"""Reusable, composable post-processing animation FX for finished pixel art canvases.

Flat tones only: light on a sprite is another color of the sprite, never a transparent layer over it.
"""

from __future__ import annotations

import difflib
import math
from random import Random
from typing import Any

from pixelai.canvas import Canvas
from pixelai.color import (
    RGBA,
    TRANSPARENT,
    blend_add,
    blend_screen,
    lerp_rgba,
    luminance,
    parse_color,
)
from pixelai.enchant import apply_enchant
from pixelai.tone_ramp import to_oklch
from pixelai.tone_rows import small_ramp

FX_DEFAULTS: dict[str, int] = {
    "sheen_sweep": 12,
    "sparkle_glint": 12,
    "bounce": 8,
    "float_bob": 8,
    "aura_glow": 8,
    "hit_flash": 6,
    "wind_sway": 8,
    "enchant": 8,
}
LOOPS = ("bounce", "float_bob", "aura_glow", "wind_sway", "enchant")  # they repeat inside a longer file
PASS_MS, REST_MS, STEADY_MS = 60, 360, 100
STEP = 3.2  # pixels that the band of light moves in one frame
WHITE: RGBA = (255, 255, 255, 255)
_BLENDS = {"add": blend_add, "screen": blend_screen, "tint": lambda px, light, amount: lerp_rgba(px, (*light[:3], px[3]), amount)}


def sprite_bounds(canvas: Canvas) -> tuple[int, int, int, int] | None:
    """Return (min_x, min_y, max_x, max_y) of non-shadow opaque pixels."""
    min_x, min_y = canvas.width, canvas.height
    max_x, max_y = -1, -1
    for y in range(canvas.height):
        for x in range(canvas.width):
            idx = y * canvas.width + x
            if canvas.pixels[idx][3] > 0 and idx not in canvas.shadow_pixels:
                min_x = min(min_x, x)
                min_y = min(min_y, y)
                max_x = max(max_x, x)
                max_y = max(max_y, y)
    if max_x < min_x:
        return None
    return (min_x, min_y, max_x, max_y)


def _is_outline_pixel(canvas: Canvas, x: int, y: int) -> bool:
    idx = y * canvas.width + x
    px = canvas.pixels[idx]
    if px[3] == 0 or idx in canvas.shadow_pixels or idx in canvas.no_outline:
        return False
    if luminance(px) >= 75:
        return False
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, ny = x + dx, y + dy
        if not canvas.in_bounds(nx, ny):
            return True
        nidx = ny * canvas.width + nx
        if canvas.pixels[nidx][3] == 0 or nidx in canvas.shadow_pixels or nidx in canvas.no_outline:
            return True
    return False


def is_dull(color: RGBA) -> bool:
    """Wood, leather and cork: browns with less color than gold. Light does not run over them."""
    light, chroma, hue = to_oklch(color)
    return 20 <= hue <= 82 and 0.03 <= chroma <= 0.125 and light <= 0.8


def surface(canvas: Canvas, on: str, include_outline: bool = False) -> list[tuple[int, int]]:
    """Pixels that take light: the sprite inside its border, without the wood and leather unless there is little else."""
    if on not in ("shiny", "all"):
        raise ValueError(f"on must be 'shiny' (skips wood and leather) or 'all', not {on!r}")
    inside = [(x, y) for y in range(canvas.height) for x in range(canvas.width)
              if canvas.pixels[(k := y * canvas.width + x)][3] and k not in canvas.shadow_pixels and k not in canvas.no_outline
              and (include_outline or not _is_outline_pixel(canvas, x, y))]
    shiny = [(x, y) for x, y in inside if not is_dull(canvas.pixels[y * canvas.width + x])]
    return shiny if on == "shiny" and len(shiny) >= 0.12 * len(inside) else inside


def _heading(spots: list[tuple[int, int]]) -> float:
    """Degrees in which the light travels: from the upper left, or from the hilt to the tip of a subject that leans the other way."""
    mx, my = (sum(axis) / len(spots) for axis in zip(*spots))
    xx, yy, xy = (sum(f(x - mx, y - my) for x, y in spots) for f in (lambda a, b: a * a, lambda a, b: b * b, lambda a, b: a * b))
    return -45.0 if xy < -0.5 * math.sqrt(xx * yy or 1) else 45.0


def _lab(color: RGBA) -> tuple[float, float, float]:
    light, chroma, hue = to_oklch(color)
    return light, chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))


def _brightest(colors: set[RGBA]) -> RGBA:
    """The light of a sprite is its own lightest tone, or nearly white when it has none."""
    top = max(colors, key=lambda color: (to_oklch(color)[0], color))
    return top if to_oklch(top)[0] >= 0.88 else lerp_rgba(top, WHITE, 0.7)


def _lifted(colors: set[RGBA], light: RGBA, amount: float, blend: str) -> dict[RGBA, RGBA]:
    """What each color becomes in the light: the lighter tone of the sprite that is nearest to the ideal one."""
    if blend not in _BLENDS:
        raise ValueError(f"blend must be one of {', '.join(_BLENDS)}, not {blend!r}")
    known = {color: _lab(color) for color in sorted({*colors, light})}
    out = {}
    for color in colors:
        ideal = _lab(_BLENDS[blend](color, light, amount))
        lighter = [other for other, spot in known.items() if spot[0] > known[color][0] + 0.03]
        out[color] = min(lighter, key=lambda other: math.dist(known[other], ideal), default=color)
    return out


def apply_sheen_sweep(
    canvas: Canvas,
    frame_idx: int,
    total_frames: int,
    color: RGBA | None = None,
    width: float | None = None,
    angle: float | None = None,
    blend: str = "tint",
    intensity: float = 0.9,
    pause_frames: int | None = None,
    include_outline: bool = False,
    on: str = "shiny",
) -> Canvas:
    """A hard band of light crosses the sprite, thin, wide and thin again, and then the sprite rests."""
    out = canvas.copy()
    spots = surface(canvas, on, include_outline)
    if not spots:
        return out
    turn = math.radians(_heading(spots) if angle is None else angle)
    nx, ny = math.cos(turn), math.sin(turn)
    unit = max(abs(nx), abs(ny))
    way = {(x, y): round((x * nx + y * ny) / unit, 6) for x, y in spots}  # whole steps on a diagonal, so the edge is a clean stair
    first, last = min(way.values()), max(way.values())
    span = last - first + 1
    if pause_frames is None:
        active = min(max(1, total_frames - 2), max(5, round(span / STEP)))
    else:
        active = max(1, total_frames - max(0, pause_frames))
    if frame_idx >= active:
        return out

    t = (frame_idx + 0.5) / active
    peak = width if width else max(3, span / 7)
    band = max(1, round(1 + (peak - 1) * math.sin(math.pi * t)))
    low = round(first + span * t - band / 2)
    colors = {canvas.pixels[y * canvas.width + x] for x, y in spots}
    lift = _lifted(colors, color or _brightest(colors), intensity, blend)
    for (x, y), at in way.items():
        if low <= at < low + band or (band >= 5 and low - 3 <= at < low - 2):  # a wide band drags a thin one
            idx = y * canvas.width + x
            out.pixels[idx] = lift[canvas.pixels[idx]]
    return out


def _anchors(candidates: list[tuple[int, int]], count: int, apart: float, rng: Random) -> list[tuple[int, int]]:
    """Places for the glints, far from each other while there is room."""
    chosen: list[tuple[int, int]] = []
    for spot in rng.sample(candidates, len(candidates)):
        if len(chosen) < count and all(math.dist(spot, other) >= apart for other in chosen):
            chosen.append(spot)
    return chosen + [rng.choice(candidates) for _ in range(count - len(chosen))]


def apply_sparkle_glint(
    canvas: Canvas,
    frame_idx: int,
    total_frames: int,
    count: int = 3,
    color: RGBA = WHITE,
    seed: int = 42,
    on_surface: bool = True,
) -> Canvas:
    """Four-pointed glints that take turns, over the brightest places or around the sprite."""
    out = canvas.copy()
    bounds = sprite_bounds(canvas)
    if bounds is None or count <= 0:
        return out
    if on_surface:
        spots = sorted(surface(canvas, "shiny"), key=lambda at: -luminance(canvas.pixels[at[1] * canvas.width + at[0]]))
        spots = spots[: max(count * 4, len(spots) // 3)]
    else:
        near = [(dx, dy) for dx in range(-2, 3) for dy in range(-2, 3)]
        spots = [(x, y) for y in range(canvas.height) for x in range(canvas.width)
                 if not canvas.pixels[y * canvas.width + x][3] and any(
                     canvas.in_bounds(x + dx, y + dy) and canvas.pixels[(y + dy) * canvas.width + x + dx][3] for dx, dy in near)]
    if not spots:
        return out

    size = max(bounds[2] - bounds[0], bounds[3] - bounds[1])
    stages = (0, 1, 2, 0) if size > 20 else (0, 1, 0)  # a dot, a cross, a big cross and a dot
    arms = lerp_rgba(color, (255, 240, 170, 255), 0.35)
    out.mark_no_outline = True
    for turn, (ax, ay) in enumerate(_anchors(spots, count, max(4, size / 4), Random(seed))):
        age = (frame_idx - round(turn * total_frames / count)) % max(1, total_frames)
        if age >= len(stages):
            continue
        for far in range(stages[age], 0, -1):
            for dx, dy in ((far, 0), (-far, 0), (0, far), (0, -far)):
                out.set_pixel(ax + dx, ay + dy, arms if far == stages[age] else color)
        out.set_pixel(ax, ay, color)
    return out


def _shift_non_shadow(canvas: Canvas, dx: int = 0, dy: int = 0, squash_y: int = 0) -> Canvas:
    """Shift non-shadow pixels vertically/horizontally while keeping ground shadows anchored."""
    out = Canvas(canvas.width, canvas.height, fill=TRANSPARENT)
    out.clipped_pixels = canvas.clipped_pixels
    out.warnings = canvas.warnings.copy()

    # Keep ground shadows in place
    for idx in canvas.shadow_pixels:
        x, y = idx % canvas.width, idx // canvas.width
        out.shadow_pixels.add(idx)
        out.no_outline.add(idx)
        out.pixels[idx] = canvas.pixels[idx]

    bounds = sprite_bounds(canvas)
    bottom_y = bounds[3] if bounds else canvas.height - 1

    for y in range(canvas.height):
        for x in range(canvas.width):
            idx = y * canvas.width + x
            if idx in canvas.shadow_pixels:
                continue
            px = canvas.pixels[idx]
            if px[3] == 0:
                continue
            ny = y + dy
            if squash_y > 0 and y < bottom_y:
                # Compress upper half down by 1px toward bottom_y
                if y <= (bounds[1] + bottom_y) // 2 if bounds else False:
                    ny += 1
            elif squash_y < 0 and y < bottom_y:
                if y <= (bounds[1] + bottom_y) // 2 if bounds else False:
                    ny -= 1
            nx = x + dx
            if out.in_bounds(nx, ny):
                nidx = ny * out.width + nx
                out.pixels[nidx] = px
                if idx in canvas.no_outline:
                    out.no_outline.add(nidx)
            else:
                out.clipped_pixels += 1
    return out


def apply_bounce(
    canvas: Canvas,
    frame_idx: int,
    total_frames: int,
    height: int = 3,
    squash: bool = True,
) -> Canvas:
    """Apply a grounded jump/bounce cycle with optional 1px squash & stretch."""
    t = frame_idx / max(1, total_frames)
    # Parabolic arc for first 75% of cycle, grounded squash at end
    if t < 0.75:
        u = t / 0.75
        arc = 4.0 * u * (1.0 - u)
        dy = -int(round(arc * height))
        sq = -1 if (squash and arc > 0.85 and height >= 2) else 0
    else:
        dy = 0
        sq = 1 if squash else 0
    return _shift_non_shadow(canvas, dx=0, dy=dy, squash_y=sq)


def apply_float_bob(
    canvas: Canvas,
    frame_idx: int,
    total_frames: int,
    amplitude: int = 2,
) -> Canvas:
    """Apply smooth sinusoidal vertical levitation."""
    angle = (frame_idx / max(1, total_frames)) * 2.0 * math.pi
    dy = -int(round((math.sin(angle) * 0.5 + 0.5) * amplitude))
    return _shift_non_shadow(canvas, dx=0, dy=dy, squash_y=0)


def apply_aura_glow(
    canvas: Canvas,
    frame_idx: int,
    total_frames: int,
    color: RGBA = (255, 230, 128, 255),
    radius: int = 1,
    pulse: bool = True,
) -> Canvas:
    """Flat rings around the border, each one darker than the one inside it. They darken and shrink when the pulse is low."""
    out = canvas.copy()
    out.mark_no_outline = True
    wave = math.sin((frame_idx / max(1, total_frames)) * 2.0 * math.pi) if pulse else 1.0
    faded = 0 if wave > 0.5 else 1 if wave >= -0.5 else 2
    tones = small_ramp((*color[:3], 255), "neutral")[2::-1]
    reach = max(1, int(radius))
    solid = [canvas.pixels[idx][3] > 0 and idx not in canvas.shadow_pixels for idx in range(len(canvas.pixels))]
    near = sorted((abs(dx) + abs(dy), dx, dy) for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1))
    out.clipped_pixels += sum(1 for idx, full in enumerate(solid) if full and not (
        reach <= idx % canvas.width < canvas.width - reach and reach <= idx // canvas.width < canvas.height - reach))
    for y in range(canvas.height):
        for x in range(canvas.width):
            idx = y * canvas.width + x
            if solid[idx]:
                continue
            ring = next((far for far, dx, dy in near if far <= reach and canvas.in_bounds(x + dx, y + dy)
                         and solid[(y + dy) * canvas.width + x + dx]), None)
            if ring is not None and ring - 1 + faded < len(tones):
                out.pixels[idx] = tones[ring - 1 + faded]
                out.no_outline.add(idx)
                out.shadow_pixels.discard(idx)
    return out


def apply_hit_flash(
    canvas: Canvas,
    frame_idx: int,
    total_frames: int,
    color: RGBA = WHITE,
    intensity: float = 1.0,
    flash_frames: list[int] | None = None,
    include_outline: bool = False,
) -> Canvas:
    """One flat color inside the border for a moment. A mix with the sprite would only look washed out."""
    out = canvas.copy()
    if frame_idx in (set(flash_frames) if flash_frames is not None else {0, 1}):
        for x, y in surface(canvas, "all", include_outline):
            idx = y * canvas.width + x
            out.pixels[idx] = lerp_rgba(canvas.pixels[idx], (*color[:3], canvas.pixels[idx][3]), intensity)
    return out


def apply_wind_sway(
    canvas: Canvas,
    frame_idx: int,
    total_frames: int,
    amplitude: int = 1,
    anchor: str = "bottom",
) -> Canvas:
    """Apply height-graduated horizontal wind shear across non-shadow pixels."""
    bounds = sprite_bounds(canvas)
    if bounds is None or amplitude == 0:
        return canvas.copy()
    _, min_y, _, max_y = bounds
    span = max(1, max_y - min_y)
    wave = math.sin((frame_idx / max(1, total_frames)) * 2.0 * math.pi)

    out = Canvas(canvas.width, canvas.height, fill=TRANSPARENT)
    out.clipped_pixels = canvas.clipped_pixels
    out.warnings = canvas.warnings.copy()
    for idx in canvas.shadow_pixels:
        out.shadow_pixels.add(idx)
        out.no_outline.add(idx)
        out.pixels[idx] = canvas.pixels[idx]

    for y in range(canvas.height):
        t = (max_y - y) / span if anchor == "bottom" else (y - min_y) / span
        t = max(0.0, min(1.0, t))
        dx = int(round(wave * amplitude * t))
        for x in range(canvas.width):
            idx = y * canvas.width + x
            if idx in canvas.shadow_pixels:
                continue
            px = canvas.pixels[idx]
            if px[3] == 0:
                continue
            nx = x + dx
            if out.in_bounds(nx, y):
                nidx = y * out.width + nx
                out.pixels[nidx] = px
                if idx in canvas.no_outline:
                    out.no_outline.add(nidx)
            else:
                out.clipped_pixels += 1
    return out


_FX: dict[str, tuple[Any, dict[str, Any]]] = {
    "sheen_sweep": (apply_sheen_sweep, {
        "color": RGBA, "width": float, "angle": float, "blend": str, "intensity": float, "pause_frames": int, "include_outline": bool, "on": str}),
    "sparkle_glint": (apply_sparkle_glint, {"count": int, "color": RGBA, "seed": int, "on_surface": bool}),
    "bounce": (apply_bounce, {"height": int, "squash": bool}),
    "float_bob": (apply_float_bob, {"amplitude": int}),
    "aura_glow": (apply_aura_glow, {"color": RGBA, "radius": int, "pulse": bool}),
    "hit_flash": (apply_hit_flash, {"color": RGBA, "intensity": float, "frames": list, "include_outline": bool}),
    "wind_sway": (apply_wind_sway, {"amplitude": int, "anchor": str}),
    "enchant": (apply_enchant, {"element": str, "color": RGBA, "matter": RGBA, "closed": bool, "seed": int}),
}
KINDS = tuple(_FX)
_SHARED = ("type", "op", "period", "cycles", "note")


def _kind(one: dict[str, Any]) -> str:
    kind = str(one.get("type", one.get("op", ""))).lower()
    if kind not in _FX:
        raise ValueError(f"Unknown FX type: {kind!r}. Choose from {', '.join(_FX)}")
    return kind


def fields_of(one: dict[str, Any]) -> list[str]:
    kind = _kind(one)
    return [*_FX[kind][1], *(("cycles",) if kind in LOOPS else ())]


def lint_fx(fx_list: list[dict[str, Any]]) -> list[str]:
    """Fields that no effect reads, with the nearest one that exists."""
    notes = []
    for one in fx_list:
        known = sorted({*fields_of(one), *_SHARED})
        for key in one:
            if key not in known:
                near = difflib.get_close_matches(key, known, n=1, cutoff=0.55)
                notes.append(f"Unknown field {key!r} in fx {_kind(one)!r}" + (f"; did you mean {near[0]!r}?" if near else ""))
    return notes


def infer_fx_frame_count(fx_list: list[dict[str, Any]]) -> int:
    """Infer a sensible default frame count from a list of FX specs."""
    return max((int(one.get("period", FX_DEFAULTS[_kind(one)])) for one in fx_list), default=1)


def sets_the_time(spec: dict[str, Any]) -> bool:
    """A still sprite with fx and no time of its own takes the time of the light."""
    return bool(spec.get("fx")) and not spec.get("frames") and not {"fps", "durations_ms", "frame_count"} & spec.keys()


def timing(fx_list: list[dict[str, Any]], *sprites: list[Canvas]) -> list[int]:
    """Milliseconds of each frame of a still sprite: light passes fast and then rests, and what moves keeps an even pace.

    Several sprites of a set get one timing, so they stay together in a loop: a frame rests when all of them rest.
    """
    if any(_kind(one) not in ("sheen_sweep", "hit_flash") for one in fx_list):
        return [STEADY_MS] * len(sprites[0])
    rests = [all(frames[k].pixels == frames[-1].pixels for frames in sprites) for k in range(len(sprites[0]))]
    return [REST_MS if rest else PASS_MS for rest in rests]


def apply_fx_to_frame(
    canvas: Canvas,
    fx_list: list[dict[str, Any]],
    frame_idx: int,
    total_frames: int,
    palette: dict[str, RGBA] | None = None,
) -> Canvas:
    """Apply a sequence of reusable FX dicts to a single Canvas frame."""
    for one in fx_list:
        kind = _kind(one)
        draw, fields = _FX[kind]
        given = {}
        for name, read in fields.items():
            if one.get(name) is not None:
                given["flash_frames" if name == "frames" else name] = parse_color(one[name], palette) if read is RGBA else read(one[name])
        turns = int(one.get("cycles", max(1, total_frames // FX_DEFAULTS[kind]))) if kind in LOOPS else 1
        canvas = draw(canvas, frame_idx * turns % max(1, total_frames), total_frames, **given)
    return canvas


def apply_fx_pipeline(
    frames: list[Canvas],
    fx_list: list[dict[str, Any]],
    palette: dict[str, RGBA] | None = None,
    total_frames: int | None = None,
) -> list[Canvas]:
    """Apply composable FX to a list of frames, expanding a single static frame if needed."""
    if not fx_list:
        return frames
    target_count = total_frames if total_frames and total_frames > 0 else (
        infer_fx_frame_count(fx_list) if len(frames) == 1 else len(frames)
    )
    out = [apply_fx_to_frame(frames[idx % len(frames)], fx_list, idx, target_count, palette=palette) for idx in range(target_count)]
    out[0].warnings = [*out[0].warnings, *lint_fx(fx_list)]
    return out
