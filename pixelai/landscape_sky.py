"""The sky of a landscape and the air of each hour: bands of color, the sun or the moon, stars and clouds.

Six flat bands with frayed borders say sky better than a smooth gradient, and cost six colors. The haze is the
color that distance mixes into everything: it is taken from the low part of the sky, so far things melt into it.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

from pixelai.color import RGBA, parse_color
from pixelai.landscape_plane import Plane, Tones


@dataclass(frozen=True)
class Air:
    sky: tuple[str, ...]  # from the zenith to the horizon
    haze: str
    cloud: tuple[str, str, str]  # shade, body, light
    sun: str = ""  # the disc, when it is in view
    height: float = 0.40  # of the disc, as a share of the picture
    stars: float = 0.0
    thick: float = 1.0  # how much sooner than on a clear day distance hides things


# The names are those of ``mood``, which gives the same hour to everything that is not sky.
AIRS = {
    "dawn": Air(("#6a86c4", "#8f9fd0", "#b9b3d6", "#dcc3d0", "#f5d3c3", "#fde8cb"), "#d6bdd0", ("#b9aed2", "#f3d2cb", "#fff4e6"), "#fffbe8"),
    "noon": Air(("#3a78cc", "#4d90dc", "#69abe8", "#8cc4f0", "#b2dbf5", "#d8eff7"), "#a5cdec", ("#b2d3ec", "#e2f1f8", "#ffffff")),
    "sunset": Air(("#3d3f7f", "#694f93", "#a35e94", "#dc7a80", "#f5a56e", "#fdd28c"), "#d47f86", ("#a8659a", "#f3a37c", "#ffe6b0"), "#fff4cf"),
    "dusk": Air(("#20264f", "#343672", "#53498b", "#7c5a99", "#ac6f9c", "#d68e98"), "#725a94", ("#54497f", "#8f6399", "#d293a4"), stars=0.6),
    "night": Air(("#0f1433", "#151e47", "#1d2b5c", "#283d70", "#365587", "#4c709d"), "#35527f", ("#293f70", "#3f5d8c", "#6f8fb4"), "#f3f2d8", 0.17, 1.0),
    "overcast": Air(("#71879f", "#8196ac", "#93a6b9", "#a6b7c6", "#bac8d3", "#d0dbe1"), "#a3b4c3", ("#8597aa", "#a3b3c1", "#c3cfd7"), thick=1.5),
    "fog": Air(("#a9bcc7", "#b4c5ce", "#bfcdd4", "#cad6da", "#d5dee0", "#e0e6e5"), "#cbd7db", ("#b4c4cc", "#c6d2d8", "#dbe3e4"), thick=2.6),
}
HOURS = tuple(AIRS)
_STAR = "#f0f2e0"


def sun_of(air: Air, w: int, h: int, scale: float, clouds, wanted: float = 0.27) -> tuple[float, float, float] | None:
    """Center and radius of the disc. It stays on the left, where the light comes from, in the first place free of clouds."""
    if not air.sun:
        return None
    y, r = air.height * scale * h, 0.052 * h

    def free(x: float) -> bool:
        return all(abs(x - cx) * w > 0.5 * wide * w + 1.3 * r or not (floor - tall) * h - r < y < floor * h + r for cx, floor, wide, tall, _ in clouds)

    return next((x for x in (wanted, 0.27, 0.22, 0.32, 0.17, 0.38, 0.12, 0.07) if free(x)), wanted) * w, y, r


def paint_sky(plane: Plane, air: Air, horizon: float, sun: tuple[float, float, float] | None) -> None:
    """Bands from the zenith to the horizon, narrower as they go down, with the glow of the sun inside them."""
    colors = [parse_color(code) for code in air.sky]
    last = len(colors) - 1
    ends = [horizon * ((k + 1) / (last + 1)) ** 0.85 for k in range(last + 1)]
    for y in range(plane.h):
        band = next((k for k, end in enumerate(ends) if y < end), last)
        near = ends[band] - y
        for x in range(plane.w):
            tone = band
            if band < last and near <= 4 and plane.dom.noise(x, y * 9.0, 34, 3 + band) > 0.50 + 0.10 * near:
                tone += 1  # long threads of the next band: a border cut with a ruler shows
            if sun and not air.stars:  # the light spreads by moving to the next bands, so it needs no color of its own
                far = math.hypot((x - sun[0] + plane.w / 2) % plane.w - plane.w / 2, 1.3 * (y - sun[1])) / sun[2]
                far *= 0.92 + 0.16 * plane.dom.noise(x, y * 6.0, 30, 40)
                tone = min(last, tone + (far < 3.3) + (far < 2.1))
            plane.px[x, y] = colors[tone]
    _stars(plane, air, horizon, colors[-1])
    if sun:
        cx, cy, r = sun
        plane.disc(cx, cy, r, r, parse_color(air.sun))
        if air.stars:  # the moon is a sickle: the dark part has the color of its own band
            plane.disc(cx + 0.42 * r, cy - 0.2 * r, 0.86 * r, 0.86 * r, colors[next(k for k, end in enumerate(ends) if cy < end)])


def _stars(plane: Plane, air: Air, horizon: float, dim: RGBA) -> None:
    for k in range(int(air.stars * plane.w * plane.h / 620)):
        x, y = int(plane.luck(k, 90) * plane.w), int(plane.luck(k, 91) ** 1.3 * 0.8 * horizon)
        plane.put(x, y, dim if plane.luck(k, 92) < 0.75 else parse_color(_STAR))


_STREAKS = ((0.10, 0.55, 0.20), (0.42, 0.585, 0.26), (0.93, 0.52, 0.18))


def paint_clouds(plane: Plane, air: Air, places, scale: float = 1.0) -> None:
    """Heaped clouds high up and thin ones near the horizon. ``places``: x, floor, width, height and whether it is far.

    Far clouds are made with the last bands of the sky: they need no color of their own, and they sit in the air.
    """
    w, h = plane.w, plane.h
    cloud, far_cloud = tuple(parse_color(code) for code in air.cloud), tuple(parse_color(code) for code in air.sky[3:])
    for k, (x, y, wide) in enumerate(_STREAKS):
        streak(plane, x * w, int(y * scale * h), wide * w, far_cloud, k * 61)
    for k, (x, y, wide, tall, far) in enumerate(places):
        cumulus(plane, x * w, int(y * h), wide * w, tall * h, far_cloud if far else cloud, k * 61 + 7)
    plane.tidy()


def cumulus(plane: Plane, cx: float, floor: int, w: float, h: float, tones: Tones, code: int) -> None:
    """A heap of round lumps of three sizes over a flat belly. ``tones``: shade, body, light."""
    shade, body, light = tones
    luck = plane.luck
    top = cx + (luck(code, 1) - 0.5) * 0.5 * w  # the summit is never in the middle

    def roof(x: float) -> float:  # the arch that the lumps follow
        away = (x - top) / (0.56 * w + 0.5 * abs(top - cx) * (1 if (x - top) * (cx - top) > 0 else -1))
        return h * max(0.0, 1 - abs(away) ** 1.7) ** 0.8

    inside: dict[tuple[int, int], RGBA] = {}
    for x in range(math.floor(cx - 0.5 * w), math.ceil(cx + 0.5 * w) + 1):  # the mass behind the lumps, with round ends
        end = max(0.0, 1 - 2 * abs(x - cx) / w)
        tall = min(0.62 * roof(x), 2.6 * math.sqrt(end * w))
        for y in range(math.floor(floor - tall), floor + 1 - round(2.2 * max(0.0, 1 - end * w / 5))):
            inside[x, y] = body
    for x, y, r, reach in sorted(_lumps(plane, cx, floor, w, h, roof, code), key=lambda lump: lump[1]):
        for py in range(math.floor(y - r), min(floor - 1, math.ceil(y + r)) + 1):
            for px in range(math.floor(x - r), math.ceil(x + r) + 1):
                dx, dy = (px + 0.5 - x) / r, (py + 0.5 - y) / r
                if dx * dx + dy * dy < 1:
                    sunny = (dx + 0.22) ** 2 + (dy + 0.34) ** 2 < 0.84 and dy < reach
                    inside[px, py] = light if sunny else body
    for (x, y), tone in inside.items():
        rise = (floor - y + 0.5) / h
        low = (0.20 + 0.16 * plane.noise(x, 0.30 * h + 4, code % 83 + 7)) * (0.45 + 0.55 * roof(x) / h)
        if rise < 0.62 * low:
            tone = shade
        elif rise < low and tone == light:
            tone = body
        if y == floor and plane.noise(x, 7, code % 79 + 9) > 0.52:
            continue  # a belly cut with a ruler looks like a sticker
        plane.put(x, y, tone)


def _lumps(plane: Plane, cx, floor, w, h, roof, code) -> list[tuple[float, float, float, float]]:
    """x, y, radius and how far down the sun reaches on each lump."""
    luck, found = plane.luck, []
    count = max(5, round(2.3 * w / h))
    for k in range(count):
        x = cx + ((k + 0.5 + 0.7 * (luck(code + k, 2) - 0.5)) / count - 0.5) * 0.94 * w
        tall = roof(x)
        r = max(1.6, min(0.62 * tall + 1, h * (0.17 + 0.15 * luck(code + k, 3)) * (0.50 + 0.75 * tall / h)))  # no loose ball at the ends
        found.append((x, floor - max(0.6 * r, tall * (0.86 + 0.14 * luck(code + k, 4)) - r), r, 1.0))
        if tall > 0.45 * h:  # a second row inside, so the mass has a front and a back
            r *= 0.75 + 0.4 * luck(code + k, 5)
            found.append((x + (luck(code + k, 6) - 0.5) * 0.12 * w, floor - 0.40 * tall, r, 0.02))
    return found


def streak(plane: Plane, cx: float, y: int, w: float, tones: Tones, code: int) -> None:
    """A thin far cloud: a few flat strokes, the upper ones lit."""
    shade, body, light = tones
    for k in range(3):
        half = 0.5 * w * (1 - 0.26 * abs(k - 1)) * (0.8 + 0.3 * plane.luck(code + k, 1))
        x = cx + (plane.luck(code + k, 2) - 0.5) * 0.4 * w
        plane.span(x - half, x + half, y + k, (light, body, shade)[k])
        plane.span(x - 0.6 * half, x + 0.45 * half, y + k - 1, light if k < 2 else body)
