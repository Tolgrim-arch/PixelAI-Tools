"""The ``backdrop`` op: battle backgrounds that move and stay behind the characters.

All tones come from one color and sit in a narrow band of lightness, so a
sprite with an ink border or a white number always wins. The strongest tone is
kept away from the stage, where the fighters stand.
"""

from __future__ import annotations

from functools import lru_cache
import math
from typing import Any

from pixelai.canvas import Canvas
from pixelai.color import RGBA, parse_color
from pixelai.terrain import Domain, tidy
from pixelai.tone_ramp import _from_oklch, to_oklch

KINDS = {"flow": "#a02a56", "swirl": "#6f4a66", "rays": "#7a4d47", "ridges": "#5b7fa6"}
FRAMES = 8
SPAN = 0.20  # widest lightness range of the four working tones at contrast 1


def backdrop_ramp(color: RGBA, contrast: float = 0.6) -> tuple[RGBA, ...]:
    """Four close tones, dark to light, and an accent for thin streaks. Hue drifts more than lightness does."""
    level, chroma, hue = to_oklch(color)
    level = min(0.86, max(0.24, level))
    step = SPAN * contrast / 3
    tones = [_from_oklch(level + (k - 1) * step, chroma * (0.90 + 0.06 * k), hue + (k - 1) * 9 * contrast) for k in range(4)]
    return (*tones, _from_oklch(level + 3.2 * step, chroma * 1.12, hue + 26 * contrast))


def _stage(u: float, v: float) -> float:
    """1 where fighters stand, 0 near the frame."""
    return max(0.0, 1 - math.hypot((u - 0.5) / 0.46, (v - 0.56) / 0.40)) ** 0.6


def _warp(dom: Domain, x: float, y: float, gap: float, salt: int, turn: float) -> float:
    """Slow noise around zero that returns to its start after one loop."""
    dx, dy = 0.30 * gap * math.cos(turn), 0.30 * gap * math.sin(turn)
    return dom.noise(x + dx, y + dy, gap, salt) + 0.5 * dom.noise(x - dy, y + dx, gap / 2, salt + 1) - 0.75


def _flow(dom, u, v, x, y, turn):
    """Wide ribbons, folded over themselves like marbled paper."""
    unit = dom.h
    fold = _warp(dom, x, y * 1.3, 0.52 * unit, 3, turn)
    value = 4.6 * v + 3.4 * fold + 0.9 * _warp(dom, x + 60 * fold, y * 2.4, 0.26 * unit, 7, turn)
    return value


def _swirl(dom, u, v, x, y, turn):
    dx, dy = (u - 0.5) * dom.w / dom.h, (v - 0.52) * 1.15
    away = math.hypot(dx, dy)
    bend = _warp(dom, x, y, 0.5 * dom.h, 3, 0)
    return (math.atan2(dy, dx) + turn) / math.tau * 2 + 2.6 * math.log(away + 0.16) + 0.9 * bend


def _ridge(dom, x, k, turn):
    """Height of the k-th range. Far ranges have sharp peaks, near ones are woods with pointed tops."""
    def peak(gap, salt):
        return 1 - abs(2 * dom.noise(x + 90 * k, 3.0, gap * dom.h, salt + k) - 1)
    if k == 2:
        spike = abs((x / (0.05 * dom.h) + 3 * dom.noise(x, 7.0, 0.2 * dom.h, 61)) % 1 - 0.5)
        return 0.64 - 0.10 * dom.noise(x, 3.0, 0.5 * dom.h, 22) + 0.075 * spike
    return 0.56 + 0.05 * k - 0.30 * (1 - 0.35 * k) * peak(0.44 - 0.08 * k, 20) ** 1.6 - 0.05 * peak(0.12, 30)


@lru_cache(maxsize=2 * FRAMES)
def _paint(kind: str, ramp: tuple[RGBA, ...], w: int, h: int, seed: int, turn: float) -> tuple[RGBA, ...]:
    """The pixels of one frame. Checking a spec renders it several times, so finished frames are kept."""
    dom = Domain(w, h, seed)
    out: list[RGBA] = []
    # A range is one height per column, so it is worked out once and not per pixel.
    ranges = [[_ridge(dom, px, k, turn) for px in range(w)] for k in range(3)] if kind == "ridges" else []
    for py in range(h):
        for px in range(w):
            u, v = (px + 0.5) / w, (py + 0.5) / h
            calm = _stage(u, v)
            if kind == "ridges":
                tone = 3
                for k in range(3):
                    if v > ranges[k][px]:
                        tone = 2 - k
                floor = 0.76 + 0.012 * dom.noise(px, 5, 0.07 * h, 41)  # the calm floor the fighters stand on
                if v > floor:
                    tone = 1
                    if dom.noise(px / 3.5, py * 1.4, 0.05 * h, 43) > 0.74 + 0.25 * calm:
                        tone = 0
                cloud = dom.noise(px + 0.05 * w * math.cos(turn), py * 3.0, 0.36 * h, 53)
                if tone == 3 and cloud > 0.62 and v < 0.40:
                    tone = 4
                out.append(ramp[tone])
                continue
            if kind == "rays":
                dx, dy = (u - 0.5) * w / h, v - 0.54
                away = math.hypot(dx, dy)
                count = 11
                slot = (math.atan2(dy, dx) + turn / count) / math.tau * count
                beam = slot - math.floor(slot)
                tone = 2 if beam < 0.46 else 0 if beam < 0.94 else 1
                for radius in (0.24, 0.62):
                    gap = abs(away - radius - 0.018 * (dom.noise(px, py, 0.10 * h, 3) - 0.5))
                    if gap < 0.030:
                        tone = 4 if radius > 0.3 else 3
                    elif gap < 0.046:
                        tone = 1
                out.append(ramp[tone])
                continue
            value = (_flow if kind == "flow" else _swirl)(dom, u, v, px, py, turn)
            place = value - math.floor(value)
            tone = 1 if place < 0.40 else 0 if place < 0.62 else 1 if place < 0.70 else 2 if place < 0.90 else 3
            if 0.955 < place and calm < 0.30:  # a thin bright vein, never behind a fighter
                tone = 4
            elif calm > 0.45 and tone == 3:
                tone = 2
            out.append(ramp[tone])
    tidy(out, w, h)
    return tuple(out)


def draw_backdrop(canvas: Canvas, x: int, y: int, palette: dict[str, RGBA], op: dict[str, Any], frame: int = 0, frames: int = FRAMES) -> None:
    kind = op.get("kind", "flow")
    if kind not in KINDS:
        raise ValueError(f"backdrop kind must be one of {', '.join(KINDS)}, not {kind!r}")
    w, h = int(op.get("w", canvas.width - x)), int(op.get("h", canvas.height - y))
    if not (32 <= w <= 640 and 32 <= h <= 480):
        raise ValueError("backdrop needs w from 32 to 640 and h from 32 to 480 pixels")
    contrast = op.get("contrast", 0.6)
    if isinstance(contrast, bool) or not isinstance(contrast, (int, float)) or not 0.2 <= contrast <= 1:
        raise ValueError(f"backdrop contrast must be a number from 0.2 to 1, not {contrast!r}")
    ramp = backdrop_ramp(parse_color(op.get("color", KINDS[kind]), palette), contrast)
    turn = math.tau * (frame % frames) / frames if op.get("animate") else 0.0
    out = _paint(kind, tuple(ramp), w, h, int(op.get("seed", 0)), turn)
    before = canvas.mark_no_outline
    canvas.mark_no_outline = True
    for i, color in enumerate(out):
        if canvas.in_bounds(x + i % w, y + i // w):
            canvas.set_pixel(x + i % w, y + i // w, color)
    canvas.mark_no_outline = before
