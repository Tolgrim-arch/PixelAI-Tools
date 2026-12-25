"""The grounds ``terrain`` can paint. Each one is a few flat tones and a rule for its marks.

A ground keeps one tone on most of its area and spends detail on borders and
on a few clusters, so characters stay readable on top of it.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Callable

from pixelai.color import RGBA, parse_color
from pixelai.terrain import CRUMBLED, DUNE, FAR, LEAFY, PAVED, Domain, Edge, _hash2d, region, splat, squared
from pixelai.tone_ramp import shift_family


@dataclass
class Scene:
    """What a painter may read: distances to the borders of its ground, and who is on the other side."""

    dom: Domain
    inside: list[float]  # to the lower neighbor
    outside: list[float]  # to the upper neighbor
    below: str = ""
    phase: float = 0.0
    plain: bool = False
    seen: list[bool] | None = None  # pixels this ground will show; the rest need no work
    cover: Callable[[float, float], float] | None = None

    @property
    def rich(self) -> bool:
        """Accents belong in maps and in alternative tiles: in the base tile they would repeat like wallpaper."""
        return not self.dom.period or (self.dom.variant > 0 and not self.plain)

    def hidden(self, i: int) -> bool:
        return self.seen is not None and not self.seen[i]

    def under(self, grid: list[float], x: int, y: int, step: int) -> float:
        return grid[min(self.dom.h - 1, max(0, y + step)) * self.dom.w + x]


@dataclass(frozen=True)
class Ground:
    rank: int  # higher grounds lie on top of lower ones
    tones: dict[str, str]
    paint: Callable[[Scene, dict[str, RGBA]], list[RGBA]]
    edge: Edge = LEAFY
    words: str = ""
    shape: Callable | None = None
    animated: bool = False


# --- marks -------------------------------------------------------------------------------------------------------------

def _stamp(scene: Scene, out: list[RGBA], x: float, y: float, rows: tuple[str, ...], tones: dict[str, RGBA], margin=2) -> bool:
    """Draw a small cluster only where all of it lies on calm ground, away from borders and tile sides."""
    dom = scene.dom
    x, y = round(x), round(y)
    edge = 1 if dom.period else 0
    spots = []
    for dy, row in enumerate(rows):
        for dx, mark in enumerate(row):
            if mark == ".":
                continue
            px, py = x + dx, y + dy
            if not (edge <= px < dom.w - edge and edge <= py < dom.h - edge):
                return False
            i = py * dom.w + px
            if scene.inside[i] < margin or scene.outside[i] < margin:
                return False
            spots.append((i, tones[mark]))
    for i, color in spots:
        out[i] = color
    return True


def _patches(scene: Scene, gap: float, salt: int, share: float, radius: tuple[float, float]) -> list[float]:
    """Large uneven patches made of joined lobes. Empty in a base tile."""
    dom = scene.dom
    grid = [-FAR] * (dom.w * dom.h)
    if not scene.rich:
        return grid
    if dom.period:  # one cluster of lobes near the middle, clear of the sides
        n = dom.period
        luck = _luck(salt, dom.variant, dom.seed * 131)
        splat(grid, dom, n / 2, n / 2, 0.17 * n, 0.8)
        for k in range(8):
            turn = math.tau * (k + 0.6 * luck(10 + k)) / 8
            r = n * (0.10 + 0.045 * luck(20 + k))
            away = n * (0.15 + 0.12 * luck(30 + k)) * (0.4 + 0.6 * min(1, share / 0.36))
            splat(grid, dom, n / 2 + 1.1 * away * math.cos(turn), n / 2 + 0.85 * away * math.sin(turn), r)
        return grid
    for x, y, luck, _ in dom.sites(gap, salt, radius[1] + 1):
        if dom.noise(x, y, gap * 5, salt + 3) > 1 - share + 0.10 * (luck(5) - 0.5):
            splat(grid, dom, x, y, radius[0] + (radius[1] - radius[0]) * luck(3))
    return grid


def _scatter(scene: Scene, out, gap, salt, chance, motifs, tones):
    """Drop small motifs, choosing one of ``motifs`` for each lucky point."""
    if not scene.rich:
        chance *= 0.35
    for x, y, luck, inner in scene.dom.sites(gap, salt, 3):
        if luck(4) < chance and (inner or not scene.dom.period):
            _stamp(scene, out, x, y, motifs[int(luck(6) * len(motifs)) % len(motifs)], tones)


# --- soft grounds ------------------------------------------------------------------------------------------------------

_BLADES = (("d.d", "ddd"), ("d..", "dd."), (".d", "dd"), ("d.d.", ".dd."))
_SPROUTS = (("l.l", ".l."), (".l.", "l.l", "lll"), ("ll",), ("l..l", ".ll."))
_FLOWERS = ((".f.", "fcf", ".f."), ("f.", "ff"), ("ff",))


def paint_turf(scene: Scene, c: dict[str, RGBA]) -> list[RGBA]:
    dom = scene.dom
    none = [-FAR] * (dom.w * dom.h)
    # Alternative tiles take turns: a sunny patch, a shaded one, flowers alone.
    lit = _patches(scene, 6.4, 11, 0.36, (3.2, 5.6)) if not dom.period or dom.variant % 3 == 1 else none
    deep = _patches(scene, 6.4, 23, 0.24, (3.0, 5.4)) if not dom.period or dom.variant % 3 == 2 else none
    out = [c["base"]] * len(lit)
    for i in range(len(out)):
        if deep[i] > 0 and scene.inside[i] > 2:
            out[i] = c["dark"]
        if lit[i] > 0 and scene.inside[i] > 2:
            out[i] = c["lit"]
    tones = {"d": c["dark"], "l": c["lit"], "f": c["flower"], "c": c["heart"]}
    _scatter(scene, out, 12, 31, 0.36, _BLADES, tones)
    _scatter(scene, out, 13, 37, 0.40, _SPROUTS, tones)
    if scene.rich:
        _scatter(scene, out, 17, 41, 0.24, _FLOWERS, tones)
    for y in range(dom.h):  # the turf has thickness: its front edge turns away from the light
        run: list[int] = []
        for x in range(dom.w + 1):
            i = y * dom.w + x
            if x < dom.w and scene.inside[i] > 0 >= scene.under(scene.inside, x, y, 2):
                run.append(i)
                continue
            whole = len(run) > 2 or (run and dom.period and (run[0] % dom.w == 0 or x == dom.w))
            for spot in run if whole else ():  # shorter runs are the sides of lobes, not a front
                wet = scene.below in WET and scene.under(scene.inside, spot % dom.w, y, 1) <= 0
                out[spot] = c["deep"] if wet else c["dark"]
            run = []
    return out


def _ripples(scene: Scene, out: list[RGBA], c: dict[str, RGBA]) -> None:
    """Wind marks: two or three short waves, one under the other, dark above and sunlit below."""
    dom = scene.dom
    sites = [site for site in dom.sites(17, 47, 9) if site[2](4) < 0.62]
    if dom.period:  # one or two groups, clear of the sides, in the alternative tiles only
        luck, n = _luck(47, dom.variant, dom.seed * 131), dom.period
        sites = [(n * (0.40 + 0.2 * luck(1)), n * (0.35 + 0.2 * luck(2)), luck, True)] if scene.rich else []
    for x, y, luck, _ in sites:
        for k in range(2 + (luck(5) > 0.5)):
            long, start = 5 + int(6 * luck(6 + k)), round(x) - 5 + int(5 * luck(9 + k))
            for step in range(long):
                px, py = start + step, round(y) + 3 * k - (1 if 1 < (step + k) % 7 < 5 else 0)
                for dy, tone in ((0, c["ripple"]), (1, c["glow"])):
                    i = (py + dy) * dom.w + px
                    if 1 <= px < dom.w - 1 and 1 <= py + dy < dom.h - 1 and min(scene.inside[i], scene.outside[i]) > 9 and (dy == 0 or 0 < step < long - 1):
                        out[i] = tone


def paint_sand(scene: Scene, c: dict[str, RGBA]) -> list[RGBA]:
    dom = scene.dom
    out = [c["base"]] * (dom.w * dom.h)
    if not dom.period:  # pale drifts; in a loose tile they would repeat as spots
        out = [c["lit"] if v > 0 else c["base"] for v in _patches(scene, 8, 13, 0.26, (3.0, 5.5))]
    size = min(1.0, dom.period / 32) if dom.period else 1.0
    _ripples(scene, out, c)
    tones = {"d": c["ripple"], "l": c["glow"], "e": c["deep"], "s": c["shell"], "o": c["pearl"]}
    _scatter(scene, out, 9, 31, 0.30, (("dd",), ("d",), ("d.d",)), tones)
    _scatter(scene, out, 11, 37, 0.30, (("ll",), ("l",)), tones)
    if scene.rich:  # a pebble or a shell, seldom enough to be a find
        _scatter(scene, out, 24, 43, 0.30, ((".oo.", "osso", ".ee."), ("ll.", "lse", ".e."), ("ol", "ee")), tones)
    if scene.below in WET:  # the sea leaves a wet band, wider here and narrower there
        for y in range(dom.h):
            for x in range(dom.w):
                i = y * dom.w + x
                band = (3.2 + 4.6 * dom.noise(x, y, 13, 53)) * size
                if scene.inside[i] < band:
                    out[i] = c["dark"]
    return out


def paint_dirt(scene: Scene, c: dict[str, RGBA]) -> list[RGBA]:
    dom = scene.dom
    dark = _patches(scene, 5.0, 17, 0.30, (1.8, 3.6))
    out = [c["dark"] if v > 0 else c["base"] for v in dark]
    for x, y, luck, inner in dom.sites(5.0, 19, 4):  # crumbs along the border, where feet and roots break the soil
        i = min(dom.h - 1, max(0, int(y))) * dom.w + min(dom.w - 1, max(0, int(x)))
        if (inner or not dom.period) and 1.5 < scene.inside[i] < 7 and luck(4) < 0.55:
            _stamp(scene, out, x, y, (("dd.", ".dd"), (".dd.", "dddd"), ("dd",))[int(luck(6) * 3)], {"d": c["dark"]}, margin=1)
    tones = {"d": c["dark"], "l": c["lit"], "s": c["stone"]}
    _scatter(scene, out, 9, 31, 0.40, (("ll", "ll"), ("ll",), ("l.l",)), tones)
    _scatter(scene, out, 12, 37, 0.45, (("dd", ".d"), ("ddd",), ("d.dd",)), tones)
    if scene.rich:
        _scatter(scene, out, 14, 43, 0.40, (("ss.", "sss", ".dd"), ("ss", "dd")), tones)
    return out


# --- water -------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Cells:
    """Nearest point of every pixel, with a rounded distance to the border of its cell."""

    owner: list[int]
    depth: list[float]
    near: list[float]
    points: list[tuple]


def cellular(dom: Domain, gap: float, salt: int, *, squash=1.0, jitter=0.8, phase=None, soft=0.9, drift=0.16, bend=0.0, seen=None) -> Cells:
    points = []
    source = dom.ring_sites(gap, salt, jitter, squash) if dom.period else dom.sites(gap, salt, gap * 1.6, squash, jitter, stagger=True)
    for x, y, luck, inner in source:
        if phase is not None:  # every point walks its own small circle, so the last frame meets the first
            turn = math.tau * (phase + luck(8))
            x, y = x + drift * gap * math.cos(turn), y + drift * gap * squash * math.sin(turn)
        points.append((x, y, luck, inner))
    buckets: dict[tuple[int, int], list[int]] = {}
    for k, (x, y, *_) in enumerate(points):
        buckets.setdefault((math.floor(x / gap), math.floor(y / gap)), []).append(k)
    near_by: dict[tuple[int, int], list[int]] = {}
    owner, depth, near = [], [], []
    for py in range(dom.h):
        for px in range(dom.w):
            if seen is not None and not seen[py * dom.w + px]:
                owner.append(0), near.append(FAR), depth.append(FAR)
                continue
            x, y = px + 0.5, py + 0.5
            if bend:  # curved cells: nothing in water is a straight line
                x, y = (x + bend * gap * (dom.noise(x, y, 0.8 * gap, salt + 5) - 0.5),
                        y + bend * gap * (dom.noise(x, y, 0.8 * gap, salt + 6) - 0.5))
            spot = math.floor(x / gap), math.floor(y / gap)
            if spot not in near_by:
                near_by[spot] = [k for j in range(-2, 3) for i in range(-2, 3) for k in buckets.get((spot[0] + i, spot[1] + j), ())]
            close = near_by[spot]
            if dom.period and (px in (0, dom.w - 1) or py in (0, dom.h - 1)):
                close = [k for k in close if not points[k][3]]  # border pixels only listen to the fixed rows
            found = sorted((math.hypot(points[k][0] - x, (points[k][1] - y) / squash), k) for k in close)[:7]
            first, k = found[0]
            total = 0.0
            for other, j in found[1:]:
                span = math.hypot(points[k][0] - points[j][0], (points[k][1] - points[j][1]) / squash) or 1
                total += math.exp(-min(60, (other * other - first * first) / (2 * span) / soft))
            owner.append(k)
            near.append(first)
            depth.append(-soft * math.log(total) if total else FAR)
    return Cells(owner, depth, near, points)


def _drift_gap(dom: Domain, gap: float) -> float:
    return gap if not dom.period else dom.period / max(2, round(dom.period / gap))


def paint_pond(scene: Scene, c: dict[str, RGBA]) -> list[RGBA]:
    """Quiet water: one tone, a thin broken net of light, a bright uneven rim."""
    dom = scene.dom
    size = min(1.0, dom.period / 32) if dom.period else 1.0
    net = cellular(dom, _drift_gap(dom, 15), 61, squash=0.8, jitter=0.95, phase=scene.phase, soft=0.5, bend=0.55, seen=scene.seen)
    out, breath = [], 0.5 * math.sin(math.tau * scene.phase)
    for y in range(dom.h):
        for x in range(dom.w):
            i = y * dom.w + x
            if scene.hidden(i):
                out.append(c["base"])
                continue
            color = c["base"]
            *_, luck, inner = net.points[net.owner[i]]
            if scene.rich and net.depth[i] > 1.4 and luck(11) < (0.5 * inner if dom.period else 0.16):
                color = c["dark"]
            if net.depth[i] < 0.52 and dom.noise(x, y, 9, 67) > 0.34:
                color = c["net"]
            if scene.under(scene.outside, x, y, -2) <= 0 < scene.outside[i]:
                color = c["dark"]  # the bank shades the water under it
            elif scene.outside[i] < 6 and scene.outside[i] < (1.4 + 2.8 * dom.noise(x, y, 7, 73) + breath) * size + 0.4:
                color = c["lit"]
            out.append(color)
    return out


def paint_sea(scene: Scene, c: dict[str, RGBA]) -> list[RGBA]:
    """Open water near a beach: a net of foam with thick knots, and light that slides to one side of each cell."""
    dom = scene.dom
    size = min(1.0, dom.period / 32) if dom.period else 1.0
    gap = _drift_gap(dom, 21)
    net = cellular(dom, gap, 61, squash=0.74, jitter=1.0, phase=scene.phase, soft=0.95, drift=0.12, bend=0.8, seen=scene.seen)
    out, breath = [], 0.9 * math.sin(math.tau * scene.phase)
    for y in range(dom.h):
        for x in range(dom.w):
            i = y * dom.w + x
            if scene.hidden(i):
                out.append(c["base"])
                continue
            px, py, luck, inner = net.points[net.owner[i]]
            shore = scene.outside[i] / size
            # Foam gathers near the beach and thins out to loose threads at sea.
            width = 0.16 * size + 1.7 * size * dom.noise(x, y, 11, 67) ** 3 + size * max(0.0, 1.4 - shore / 9)
            # Each cell is lit from its own side; a third of them stay calm. Never center the light.
            turn = 3.6 + 1.6 * (luck(9) - 0.5)
            ripple = 0.22 * (dom.noise(x, y, 7, 71) - 0.5)
            reach = math.hypot(x + 0.5 - px - 0.34 * gap * math.cos(turn), (y + 0.5 - py - 0.24 * gap * math.sin(turn)) / 0.62) / gap + ripple
            kind = luck(11)
            tone = "lit" if reach < 0.46 * (kind < 0.70) else "base" if reach < 0.86 or kind > 0.88 else "dark"
            if dom.period and not inner:  # cells on the sides repeat in every tile, so they stay quiet
                tone = "base" if tone == "dark" or kind > 0.60 else tone
            if net.depth[i] < width or (shore < 9 and shore < 3.2 + 3.2 * dom.noise(x, y, 9, 73) + breath):
                lace = 1.3 < shore < 2.6 and dom.noise(x, y, 6, 79) > 0.60
                tone = "wash" if lace else "foam"
            out.append(c[tone])
    if scene.rich:
        for x, y, luck, inner in dom.sites(19, 83, 4):
            if luck(4) < 0.30 and (inner or not dom.period):
                _stamp(scene, out, x, y, ((".f.", "fff", ".f."), ("ff", "ff"))[int(luck(6) * 2)], {"f": c["foam"]}, margin=9)
    return out


# --- paving ------------------------------------------------------------------------------------------------------------

def _stones(dom: Domain, gap: float, seen=None) -> tuple[Cells, float]:
    gap = _drift_gap(dom, gap)
    return cellular(dom, gap, 91, squash=0.80, jitter=0.62, soft=0.108 * gap, seen=seen), gap


def _kept(dom: Domain, cover, cells: Cells, gap: float) -> list[bool]:
    """A stone is laid whole or not at all. Stones that cross a side are judged on that side."""
    if cover is None:
        return [True] * len(cells.points)
    return [cover(*dom.lock(x, y, 0.5 * gap)) > -0.10 * gap + 0.16 * gap * (luck(12) - 0.5) for x, y, luck, _ in cells.points]


def shape_cobble(dom: Domain, cover, edge: Edge, salt: int, gap: float) -> list[float]:
    bed = region(dom, lambda x, y: cover(x, y) - 0.10 * gap, edge, salt)
    cells, gap = _stones(dom, gap)
    kept = _kept(dom, cover, cells, gap)
    return [max(b, d + 1.0) if kept[k] else b for b, d, k in zip(bed, cells.depth, cells.owner)]


def paint_cobble(scene: Scene, c: dict[str, RGBA], gap: float) -> list[RGBA]:
    dom = scene.dom
    cells, gap = _stones(dom, gap, scene.seen)
    kept = _kept(dom, scene.cover, cells, gap)
    joint = 0.95 if gap > 6 else 0.42

    def stone(x, y):
        i = min(dom.h - 1, max(0, y)) * dom.w + min(dom.w - 1, max(0, x))
        return kept[cells.owner[i]] and cells.depth[i] > joint
    out = []
    for y in range(dom.h):
        for x in range(dom.w):
            i = y * dom.w + x
            if scene.hidden(i):
                out.append(c["base"])
                continue
            px, py, luck, inner = cells.points[cells.owner[i]]
            if stone(x, y):
                mark = luck(13) if inner or not dom.period else 0.4 + 0.45 * luck(13)  # stones that repeat stay plain
                color = c["base"] if mark < 0.80 else c["warm"]
                worn = math.hypot(x + 0.5 - px + 0.12 * gap, (y + 0.5 - py + 0.12 * gap) / 0.8) / gap
                if gap > 7 and mark < 0.34 and worn < 0.20 + 0.10 * luck(14):
                    color = c["lit"]
                elif gap > 7 and mark > 0.86 and worn < 0.24:
                    color = c["moss"]
            else:  # stones are thick: the joint under each one is in its shadow
                deep = stone(x, y - 1) or (gap > 7 and stone(x, y - 2))
                color = c["deep"] if deep and dom.noise(x, y, 9, 95) > 0.34 else c["dark"]
            out.append(color)
    if gap > 7:
        for x, y, luck, inner in dom.sites(gap, 97, 3):
            i = min(dom.h - 1, max(0, int(y))) * dom.w + min(dom.w - 1, max(0, int(x)))
            if luck(4) < 0.5 and (inner or not dom.period) and cells.depth[i] < 1.2:
                _stamp(scene, out, x, y, (("m.", "mm"), ("mm", ".m"))[int(luck(6) * 2)], {"m": c["plant"]})
    return out


def _blocks(dom: Domain, wide: int, tall: int, salt: int):
    """Running bond: which block each pixel belongs to, and its place in it. Closes on a tile."""
    if dom.period:
        rows = max(2, 2 * round(dom.period / tall / 2))
        cols = max(1, round(dom.period / wide))
        tall_f, wide_f = dom.period / rows, dom.period / cols
    else:
        rows = cols = 0
        tall_f, wide_f = tall, wide
    out = []
    for y in range(dom.h):
        r = int((y + 0.5) / tall_f)
        top, end = round(r * tall_f), round((r + 1) * tall_f)
        shift = round(wide_f / 2) * (r % 2)
        for x in range(dom.w):
            q = math.floor((x + 0.5 - shift) / wide_f)
            left, right = round(q * wide_f) + shift, round((q + 1) * wide_f) + shift
            out.append(((q % cols if cols else q, r % rows if rows else r), x - left, y - top, right - left, end - top))
    return out


def shape_blocks(dom: Domain, cover, edge: Edge, salt: int, wide: int, tall: int) -> list[float]:
    """Slabs and bricks are whole or absent, so a path ends in steps of the bond."""
    bed = region(dom, cover, edge, salt, stray=False)
    out = []
    for i, ((q, r), u, v, w, h) in enumerate(_blocks(dom, wide, tall, 0)):
        left, top = i % dom.w - u, i // dom.w - v
        x, y = left + w / 2, top + h / 2
        if dom.period:  # a block cut by a side is judged on that side, where both tiles read the same border
            x = 0 if left <= 0 else dom.w if left + w >= dom.w else x
            y = 0 if top <= 0 else dom.h if top + h >= dom.h else y
        kept = cover(x, y) > 0.22 * wide * (_hash2d(q, r, dom.seed * 131 + salt) - 0.5)
        depth = min(u, v, w - 1 - u, h - 1 - v) + 0.5
        out.append(max(bed[i], depth) if kept else min(bed[i], -depth))
    return out


def paint_slabs(scene: Scene, c: dict[str, RGBA], wide: int, tall: int, worn=True) -> list[RGBA]:
    dom, out = scene.dom, []
    for i, ((q, r), u, v, w, h) in enumerate(_blocks(dom, wide, tall, 0)):
        left, top = i % dom.w - u, i // dom.w - v
        inner = left > 0 and top > 0 and left + w < dom.w and top + h < dom.h
        code = dom.seed * 131 + 101 + (7919 * dom.variant if inner else 0)
        luck = _luck(q, r, code)
        if u == w - 1 or v == h - 1:
            out.append(c["deep"] if (v != h - 1) or luck(3) > 0.45 else c["dark"])
            continue
        mark = luck(1)
        color = c["base"] if mark < 0.60 else c["warm"] if mark < 0.88 else c["lit"]
        if worn and w > 7:
            corner = math.hypot((u if luck(4) < 0.5 else w - 2 - u) / w, (v if luck(5) < 0.5 else h - 2 - v) / h)
            if luck(6) < 0.40 and corner < 0.30 + 0.25 * luck(7):
                color = c["lit"] if color != c["lit"] else c["base"]
            if mark > 0.93 and corner < 0.42:
                color = c["moss"]
        out.append(color)
    return out


def _luck(q, r, code):
    return lambda n: _hash2d(q + 57 * n, r + 13 * n, code)


def shape_planks(dom: Domain, cover, edge: Edge, salt: int) -> list[float]:
    """Boards end square, some of them one pixel longer than the next."""
    built, (count, tall) = squared(cover), dom._grid(6)
    longer = [_hash2d(row % count if count else row, 5, dom.seed * 131 + salt) > 0.5 for row in range(math.ceil(dom.h / tall) + 1)]
    return [built(x + 0.5, y + 0.5) + longer[int((y + 0.5) // tall)] for y in range(dom.h) for x in range(dom.w)]


def paint_planks(scene: Scene, c: dict[str, RGBA]) -> list[RGBA]:
    """Long boards. Joints are few, because joints in every row turn a deck into brickwork."""
    dom, out = scene.dom, []
    for i, ((q, r), u, v, w, h) in enumerate(_blocks(dom, dom.period or 56, 6, 0)):
        x = i % dom.w
        luck = _luck(0 if dom.period else q, r, dom.seed * 131 + 103)
        color = c["base"] if luck(1) < 0.60 else c["warm"]
        joint = u == w - 1
        if dom.period:  # the board runs through the tile; the alternatives cut one or two of them
            own = _luck(dom.variant, r, dom.seed * 131 + 107)
            top = i // dom.w - v
            joint = scene.rich and 0 < top < dom.h - h and own(1) < 0.45 and x == 4 + int(own(2) * (dom.w - 8))
        if v == h - 1 or joint:
            color = c["deep"]
        elif v == 0:
            color = c["lit"]
        elif v == 2 and 0.2 < (x / 32 + luck(5)) % 1 < 0.36 and 0 < x < dom.w - 1:
            color = c["dark"]
        out.append(color)
    return out


WET = {"water", "sea", "swamp", "lava", "ice"}


def _paved(gap):
    return dict(paint=lambda s, c: paint_cobble(s, c, gap), edge=PAVED,
                shape=lambda dom, cover, edge, salt: shape_cobble(dom, cover, edge, salt, gap))


GROUNDS: dict[str, Ground] = {
    "sea": Ground(0, {"base": "#58a6f0", "lit": "#7cc9f7", "dark": "#3f83dd", "foam": "#f3fbf7", "wash": "#c4e6f5"}, paint_sea,
                  words="sea ocean mar oceano oleaje", animated=True),
    "water": Ground(0, {"base": "#3fa3d0", "lit": "#7fdfe4", "net": "#5fc3dc", "dark": "#3286bd"}, paint_pond,
                    words="water river lake pond agua rio lago estanque", animated=True),
    "swamp": Ground(0, {"base": "#56805f", "lit": "#93b56a", "net": "#6b9464", "dark": "#416a5a"}, paint_pond, words="swamp pantano cienaga", animated=True),
    "lava": Ground(0, {"base": "#e2582f", "lit": "#ffc65a", "net": "#f58b41", "dark": "#b8343a"}, paint_pond, words="lava magma", animated=True),
    "ice": Ground(0, {"base": "#a9d8ec", "lit": "#e6f8fb", "net": "#c8eaf5", "dark": "#84bfe0"}, paint_pond, words="ice hielo"),
    "sand": Ground(2, {"base": "#edcf93", "lit": "#f3dba4", "glow": "#f9e9bf", "ripple": "#dfb980", "dark": "#dba873", "deep": "#b98560",
                        "shell": "#eda58f", "pearl": "#fdf3e0"}, paint_sand, DUNE,
                   words="sand beach desert arena playa desierto"),
    "dirt": Ground(3, {"base": "#bd8a60", "lit": "#d8ad7c", "dark": "#9c6b52", "stone": "#cfc6b4"}, paint_dirt, CRUMBLED,
                   words="dirt path soil earth tierra camino sendero barro"),
    "autumn": Ground(6, {"base": "#cf7f3b", "lit": "#e6ab55", "dark": "#a35a3c", "deep": "#74404a", "flower": "#c74a3a", "heart": "#f0c86a"},
                     paint_turf, words="autumn otono"),
    "grass": Ground(6, {"base": "#6fae4b", "lit": "#9dc653", "dark": "#458c50", "deep": "#2f6658", "flower": "#f7efd2", "heart": "#eeb94d"},
                    paint_turf, words="grass meadow lawn hierba pasto cesped pradera prado"),
    "forest": Ground(5, {"base": "#3d7a5a", "lit": "#5f9c55", "dark": "#2f6257", "deep": "#25494f", "flower": "#e6dfa8", "heart": "#d99a4e"},
                     paint_turf, words="forest woodland bosque"),
    "snow": Ground(7, {"base": "#e6f0f5", "lit": "#ffffff", "dark": "#bfd4e8", "deep": "#8ea9cc", "flower": "#d3e3f0", "heart": "#ffffff"},
                   paint_turf, DUNE, words="snow nieve"),
    "cobble": Ground(4, {"base": "#c9c4b4", "lit": "#e4e2d6", "warm": "#bdb39f", "dark": "#8f93a6", "deep": "#6a6079",
                         "moss": "#a3ab7e", "plant": "#4a7a58"}, words="cobble cobblestone stone rock piedra piedras empedrado roca", **_paved(10.7)),
    "pebbles": Ground(4, {"base": "#cbc6b8", "lit": "#e4e2d6", "warm": "#e0b26f", "dark": "#8f93a6", "deep": "#6a6079",
                          "moss": "#a3ab7e", "plant": "#4a7a58"}, words="pebble pebbles gravel grava guijarros", **_paved(5.4)),
    "slabs": Ground(4, {"base": "#cbc5b3", "lit": "#e2e2da", "warm": "#bfb6a2", "dark": "#9296a8", "deep": "#776a80", "moss": "#a3ab7e"},
                    lambda s, c: paint_slabs(s, c, 11, 8), PAVED, words="slab slabs tiles flagstone losa losas baldosa baldosas adoquin",
                    shape=lambda *a: shape_blocks(*a, 11, 8)),
    "brick": Ground(4, {"base": "#c98f62", "lit": "#e5b87c", "warm": "#b1735c", "dark": "#a9705a", "deep": "#8d5a55", "moss": "#e5b87c"},
                    lambda s, c: paint_slabs(s, c, 8, 5, False), PAVED, words="brick bricks ladrillo ladrillos",
                    shape=lambda *a: shape_blocks(*a, 8, 5)),
    "planks": Ground(4, {"base": "#a06d57", "lit": "#b98465", "warm": "#94614f", "dark": "#835248", "deep": "#583540"}, paint_planks, PAVED,
                     words="planks wood boards madera tablas tablones", shape=shape_planks),
}


def tones_of(name: str, color: str | None = None, palette=None) -> dict[str, RGBA]:
    """The colors of a ground, moved as a family when ``color`` replaces its main tone."""
    tones = {key: parse_color(value) for key, value in GROUNDS[name].tones.items()}
    if not color:
        return tones
    kept = {key: tone for key, tone in tones.items() if key in ("flower", "heart", "foam", "plant", "shell", "pearl")}
    moved = dict(zip(tones, shift_family(list(tones.values()), tones["base"], parse_color(color, palette)))) | kept
    moved["base"] = parse_color(color, palette)
    return moved
