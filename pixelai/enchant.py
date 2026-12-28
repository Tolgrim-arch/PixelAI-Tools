"""An element on a finished sprite: its matter takes the tones of fire, ice or venom, and a few marks leave it the way that element moves.

A burning sword is not an orange sword. Fire climbs from the upper edge, venom drips from the lower one, lightning jumps
along the contour, frost grows, and magic lets go of small motes. The marks are few, flat and made of whole clusters, and
they stay outside of the item: its silhouette is still what the player reads first.

Every way of moving is a function of the frame alone, so a loop closes on itself. Which ways an element uses, and how
strong, is data: ``clings`` in library/effects/themes.json.
"""

from __future__ import annotations

from functools import lru_cache
import json
import math
from random import Random
from typing import Any

from pixelai.canvas import Canvas
from pixelai.color import RGBA, parse_color, rgba_to_hex
from pixelai.effect_marks import Mask, along, fast_then_slow, ribbon, tidy
from pixelai.elements import body_ramp, clings_of, ramps_from, ramps_of
from pixelai.enchant_body import AROUND, LARGE, NEAR, Body, body_of, clusters
from pixelai.lineart import line_points
from pixelai.tone_ramp import to_oklch

FRAMES = 8
GOLDEN = 0.382  # phases this far apart never beat together
Marks = dict[tuple[int, int], int]  # pixel -> step of the ramp, 1 dark to 5 white hot


def charged(canvas: Canvas, matter, ramp: list[RGBA]) -> Canvas:
    """The matter in the tones of the element. The shading stays: only the ramp changes."""
    out = canvas.copy()
    colors = {canvas.pixels[y * canvas.width + x] for x, y in matter}
    if colors <= set(ramp):
        return out
    levels = {color: to_oklch(color)[0] for color in colors}
    low, high = min(levels.values()), max(levels.values())
    span = max(high - low, 0.4)  # one flat tone, or two that are close, stay in the middle of the ramp
    step = {color: ramp[round((0.5 + (level - (low + high) / 2) / span) * (len(ramp) - 1))] for color, level in levels.items()}
    for x, y in matter:
        out.pixels[y * canvas.width + x] = step[canvas.pixels[y * canvas.width + x]]
    return out


# ---------------------------------------------------------------- shared by the ways to move


def _anchors(places: list[int], gap: float, rng: Random) -> list[int]:
    """Evenly spread, then moved a little: a row of equal tongues looks like a comb. Never two, which look like horns."""
    if not places:
        return []
    count = max(1, round(len(places) / gap))
    count = 3 if count == 2 and len(places) >= 2 * gap else 1 if count == 2 else count
    return [places[max(0, min(len(places) - 1, round((i + 0.5 + rng.uniform(-0.18, 0.18)) * len(places) / count)))] for i in range(count)]


def _crown(i: int, count: int) -> float:
    """The middle of a row stands taller than its ends."""
    return 1.0 if count == 1 else 0.7 + 0.3 * math.sin(math.pi * (i + 0.5) / count)


def _typed(marks: Marks, body: Body, rows: list[str], cx: float, cy: float, front: bool = False) -> None:
    """One typed mark around a point. A mark that the canvas would cut is only a dot."""
    left, first = round(cx - (len(rows[0]) - 1) / 2), round(cy - (len(rows) - 1) / 2)
    if not (body.holds((left, first)) and body.holds((left + len(rows[0]) - 1, first + len(rows) - 1))):
        left, first, rows = round(cx), round(cy), [str(max(map(int, "".join(rows).replace(".", "0"))))]
    for dy, row in enumerate(rows):
        for dx, letter in enumerate(row):
            spot = (left + dx, first + dy)
            if letter != "." and body.holds(spot) and (front or spot not in body.solid):
                marks[spot] = int(letter)


def _line(path: list[tuple[float, float]]) -> list[tuple[int, int]]:
    cells = [(math.floor(x), math.floor(y)) for x, y in path]
    out = [spot for a, b in zip(cells, cells[1:]) for spot in line_points(*a, *b)]
    return [spot for n, spot in enumerate(out) if n == 0 or spot != out[n - 1]]


def _shapes(body: Body, m: dict[str, Any]) -> list[list[str]]:
    return m["shapes"]["32" if body.k == 1 else "16"]


# ---------------------------------------------------------------- ways to move: (body, phase of the loop, random numbers, fields) -> marks


def climb(body: Body, now: float, rng: Random, m: dict[str, Any]) -> Marks:
    """Fire on an edge: tongues grow from the upper contour, wave, let go of it and end in a point."""
    k, edge = body.k, body.sides(-1)
    flames: Mask = set()
    clear = [x for x in edge if 2 <= x < body.width - 2]  # the side of the canvas would cut the others into a red block
    anchors = _anchors([x for x in clear if k < 1 or body.room(x, edge[x], -1) >= 2.5], m.get("gap", 6) * k + 1, rng)
    for i, x in enumerate(anchors):
        tall = min(m.get("tall", 9) * _crown(i, len(anchors)) * rng.uniform(0.9, 1.2) * k + 1.5, body.room(x, edge[x], -1) + 2.0)
        wide = m.get("wide", 2.8) * rng.uniform(0.85, 1.15) * k + 0.4
        start = i * GOLDEN + rng.random() * 0.15
        for half in (0.0, 0.5):  # while one tongue dies, the next one grows from the same place
            p = (now + start + half) % 1
            free = max(0.0, (p - 0.5) / 0.5)
            low, high = tall * 0.7 * free ** 1.4, tall * (0.34 + 0.66 * fast_then_slow(p, 1.6))
            girth = wide * along([0.75, 1.0, 0.95, 0.7, 0.45, 0.2], p)
            tongue = []
            for step in range(15):
                u = step / 14
                up = low + (high - low) * u
                wave = math.sin(math.tau * (0.55 * up / tall - p + start)) * m.get("sway", 1.3) * k * (0.2 + up / tall)
                belly = (1 - u) ** 0.65 * (min(1.0, 3 * u + 0.35) if free else 1.0)
                if girth * belly >= 0.4 or not tongue:
                    tongue.append((x + 0.5 + wave, edge[x] + 2.5 - up, max(0.05, girth * belly)))
            flames |= ribbon(tongue)
    air = clusters({spot for spot in tidy(flames) if body.holds(spot) and spot not in body.solid})
    burnt = ({(x + dx, y + dy) for x, y in air for dx, dy in NEAR} | flames) & body.border  # a black line would part a flame from what burns
    return _nested(air | burnt, air | burnt | body.matter, *m.get("heat", (2, 4)))


def _nested(mask: Mask, inside: Mask, rim: int, heart: int) -> Marks:
    """Steps of the ramp by distance to the air, in whole clusters: from the rim to the heart, which is the hot side of a fire and the dark one of a shadow."""
    out: Marks = {}
    rest, step = set(mask), rim
    ring = {spot for spot in rest if any((spot[0] + dx, spot[1] + dy) not in inside for dx, dy in NEAR)}
    while ring:
        out.update(dict.fromkeys(ring, step))
        rest -= ring
        step += (step < heart) - (step > heart)
        ring = {spot for spot in rest if any((spot[0] + dx, spot[1] + dy) in ring for dx, dy in NEAR)}
    out.update(dict.fromkeys(rest, heart))
    return out


def drip(body: Body, now: float, rng: Random, m: dict[str, Any]) -> Marks:
    """Thick liquid: it gathers under the edge, stretches, and a drop lets go and falls faster and faster."""
    k, edge, shapes = body.k, body.sides(1), _shapes(body, m)
    marks: Marks = {}
    for i, x in enumerate(_anchors([x for x in edge if body.room(x, edge[x], 1) >= 1 + 4 * k], m.get("gap", 7) * k + 1, rng)):
        p = (now + i * GOLDEN + rng.random() * 0.1) % 1
        foot, longest = edge[x] + ((x, edge[x] - 1) not in body.matter), m.get("tall", 5) * rng.uniform(0.8, 1.2) * k + 1  # it comes out through the border
        hang = max(1, round(longest * along([0.15, 0.4, 0.8, 1.0, 0.35, 0.2, 0.15], p)))
        wide = 2 if k == 1 and hang < longest * 0.7 else 1
        for dy in range(hang):
            for dx in range(wide if dy < hang - 1 else 1):
                if body.holds((x + dx, foot + dy)) and ((x + dx, foot + dy) not in body.solid or dy == 0):
                    marks[x + dx, foot + dy] = 3 if dx == 0 else 2
        if p >= 0.55:
            _typed(marks, body, shapes[-1], x, foot + longest + 7 * k * (p - 0.55) + 48 * k * (p - 0.55) ** 2)
        elif hang > 1:
            _typed(marks, body, shapes[0], x, foot + hang)
    return marks


def jump(body: Body, now: float, rng: Random, m: dict[str, Any]) -> Marks:
    """Lightning: a few long sawteeth beside the contour, all of them with one lean. Each arc holds two drawings, dies, and the next one jumps in another place."""
    k, shore, arcs = body.k, body.shore, int(m.get("arcs", 3))
    corners = 2 * max(1, round(m.get("teeth", 3) * (0.5 + 0.5 * k)))
    size = min(len(shore) - 1, round(corners * (m.get("step", 1.6) * k + 1.4)))  # closer corners melt into a blob
    first, marks = rng.random(), {}
    for i in range(arcs):
        p = (now * arcs - i) % arcs  # one after the other; the last one hands over to the first
        drawings = [[(rng.uniform(-0.25, 0.25), rng.uniform(0.75, 1.1)) for _ in range(corners + 1)] for _ in range(2)]
        if p >= 1.3:
            continue
        begin = round((len(shore) - 1 - size) * ((first + i * GOLDEN) % 1))
        stretch = shore[begin:begin + size + 1]
        (ax, ay), (bx, by) = stretch[0].out(0.9), stretch[-1].out(0.9)
        nx, ny = sum(one.nx for one in stretch), sum(one.ny for one in stretch)
        length = math.hypot(nx, ny) or 1.0
        nx, ny, path = nx / length, ny / length, []
        for n, (slip, swing) in enumerate(drawings[p >= 0.45]):
            f = max(0.0, min(1.0, (n + slip) / corners))
            x, y = ax + (bx - ax) * f, ay + (by - ay) * f
            there = stretch[round(f * (len(stretch) - 1))].out(0.9)
            bulge = max(0.0, (there[0] - x) * nx + (there[1] - y) * ny)  # a round item stands out of the straight line
            far = bulge + (m.get("tall", 4.6) * k * swing + 0.6 if n % 2 else 0.0)
            path.append((x + nx * far, y + ny * far))
        points = _line(path)
        for n, spot in enumerate(points):
            if body.holds(spot) and spot not in body.solid:
                marks[spot] = 3 if p >= 0.9 else 5 if 0.2 < n / len(points) < 0.8 else 4
    return marks


def rise(body: Body, now: float, rng: Random, m: dict[str, Any]) -> Marks:
    """Motes that the matter lets go: each one is born at the edge, floats up, gets smaller and is gone before it stops."""
    k, edge, shapes = body.k, body.sides(-1), _shapes(body, m)
    marks: Marks = {}
    for i, x in enumerate(_anchors([x for x in edge if body.room(x, edge[x], -1) >= 1], m.get("gap", 6) * k + 1, rng)):
        p = (now + i * GOLDEN + rng.random() * 0.1) % 1
        rows, room = shapes[min(len(shapes) - 1, int(p * len(shapes)))], body.room(x, edge[x], -1)
        lean = rng.choice((-1, 1)) * m.get("sway", 1.4) * k
        up = 1 + min(m.get("tall", 11) * k, max(0, room - 1 - len(rows) // 2)) * fast_then_slow(p, 1.5)
        _typed(marks, body, rows, x + lean * math.sin(math.tau * (0.8 * p + i * GOLDEN)), edge[x] - up)
    return marks


def twinkle(body: Body, now: float, rng: Random, m: dict[str, Any]) -> Marks:
    """Points of light that open and close on the matter itself, one after the other and far apart."""
    shapes, count = _shapes(body, m), int(m.get("count", 3))
    arm = max(len(rows) for rows in shapes) // 2
    lit = sorted(spot for spot in body.matter if any((spot[0] + dx, spot[1] + dy) not in body.matter for dx, dy in ((-1, 0), (0, -1))))
    whole = [(x, y) for x, y in lit if body.holds((x - arm, y - arm)) and body.holds((x + arm, y + arm))] or lit
    spots: list[tuple[int, int]] = []
    for _ in range(count):
        tries = [rng.choice(whole) for _ in range(12)]
        spots.append(max(tries, key=lambda one: min((math.dist(one, other) for other in spots), default=0.0)))
    marks: Marks = {}
    for i, (x, y) in enumerate(spots):
        open_ = ((now + i / count) % 1) / 0.6
        if open_ < 1:
            _typed(marks, body, shapes[round((1 - abs(2 * open_ - 1)) * (len(shapes) - 1))], x, y, front=True)
    return marks


def grow(body: Body, now: float, rng: Random, m: dict[str, Any]) -> Marks:
    """Frost: short crystals lean to the tip on the upper edge, and icicles hang from the lower one. They stand still, so they have a dark side and a border."""
    k = body.k
    crystals: Mask = set()
    lit: Mask = set()
    for way in (-1, 1):
        edge = body.sides(way)
        for n, x in enumerate(_anchors([x for x in edge if body.room(x, edge[x], way) >= 1 + 2 * k], m.get("gap", 6) * k + 1, rng)):
            tall = min((m.get("tall", 5) * (1.0 if n % 2 else 0.62) + 1) * k, body.room(x, edge[x], way))
            lean, base = 0.5 * body.heading[0] if way < 0 else 0.0, 3 if k == 1 else 1
            for step in range(round(tall) + 2):  # the first two rows are the matter and its border
                wide = max(1, round(base * (1 - (step - 1) / (tall + 0.5)))) if step > 1 else base
                left, y = math.floor(x + 1 + lean * step - wide / 2), edge[x] + way * (step - 1)
                crystals |= {(left + d, y) for d in range(wide)}
                lit.add((left, y))
    crystals = {spot for spot in crystals if body.holds(spot) and spot not in body.matter}
    if k < 1:  # one pixel wide: a border would make a tube of it
        return dict.fromkeys(crystals, 4)
    marks = {spot: 5 if spot in lit else 3 for spot in crystals}
    for x, y in crystals:
        for dx, dy in NEAR:
            spot = (x + dx, y + dy)
            if body.holds(spot) and spot not in crystals and spot not in body.solid:
                marks[spot] = 1
    return marks


def hover(body: Body, now: float, rng: Random, m: dict[str, Any]) -> Marks:
    """Chips of the matter that float around it, each at its own height of one slow breath."""
    k, shapes, count = body.k, _shapes(body, m), int(m.get("count", 4))
    marks: Marks = {}
    for i in range(count):
        way = 1 if i % 2 else -1
        edge = body.sides(way)
        places = [x for x in edge if body.room(x, edge[x], way) >= 1 + 3 * k]
        if places:
            x = places[int((i // 2 + 0.5 + rng.uniform(-0.2, 0.2)) * len(places) / max(1, count / 2)) % len(places)]
            bob = math.sin(math.tau * (now + i * GOLDEN)) * (0.6 + 0.6 * k)
            _typed(marks, body, shapes[i % len(shapes)], x, edge[x] + way * (1 + 2.5 * k) + bob)
    return marks


def stream(body: Body, now: float, rng: Random, m: dict[str, Any]) -> Marks:
    """Air that slides along the contour to the tip and leaves it: streaks that are long in the middle of their way and short at its ends."""
    k, shore, (ax, ay) = body.k, body.shore, body.heading
    tip = max(range(len(shore)), key=lambda n: shore[n].x * ax + shore[n].y * ay)
    ways = [way for way in (shore[:tip + 1], shore[tip:][::-1]) if len(way) >= 6 * k] or [shore]
    count, marks = int(m.get("count", 4)), {}
    for i in range(count):
        p, way = (now + i * GOLDEN) % 1, ways[i % len(ways)]
        far = (2.4 + 1.2 * (i // len(ways))) * k + 0.6
        track = [one.out(far) for one in way]
        track = [tuple(sum(axis) / len(axis) for axis in zip(*track[max(0, n - 2):n + 3])) for n in range(len(track))]  # smooth, or the stairs of the border show
        track += [(track[-1][0] + ax * step, track[-1][1] + ay * step) for step in range(1, round(6 * k) + 1)]
        head = round((0.12 + 0.95 * p) * len(track))
        tail = max(0, head - round(m.get("long", 11) * k * math.sin(math.pi * min(1.0, p + 0.08))))
        points = _line(track[tail:head][::-1][::2])
        for n, spot in enumerate(points):
            if body.holds(spot) and spot not in body.solid:
                marks[spot] = 5 if n < 0.4 * len(points) else 4 if n < 0.75 * len(points) else 3
    return marks


def bubble(body: Body, now: float, rng: Random, m: dict[str, Any]) -> Marks:
    """Matter behind glass cannot get out, so it boils: bubbles go up inside of it and are gone at its surface."""
    rows: dict[int, list[int]] = {}
    for x, y in sorted(body.matter):
        rows.setdefault(y, []).append(x)
    top, bottom, marks = min(rows), max(rows), {}
    for i in range(int(m.get("count", 3))):
        p = (now + i * GOLDEN) % 1
        y = round(bottom - 1 - (bottom - top - 1) * p)
        across = rows.get(y, [])
        if len(across) > 2:
            x = across[max(1, min(len(across) - 2, round(rng.uniform(0.15, 0.85) * (len(across) - 1) + math.sin(math.tau * (p + i * GOLDEN)) * body.k)))]
            marks[x, y] = 5
            if body.k == 1 and p > 0.4:  # they get bigger on their way up
                marks.update({spot: 4 for spot in ((x + 1, y), (x, y + 1)) if spot in body.matter})
        else:
            rng.random()
    return marks


WAYS = {"climb": climb, "drip": drip, "jump": jump, "rise": rise, "twinkle": twinkle, "grow": grow, "hover": hover, "stream": stream, "bubble": bubble}


# ---------------------------------------------------------------- an element on a sprite


def marks_of(body: Body, clings: list[dict[str, Any]], now: float, seed: int = 0) -> Marks:
    """Every mark of an element at one moment of the loop, 0 to 1."""
    marks: Marks = {}
    for index, one in enumerate(clings):
        marks.update(WAYS[one["way"]](body, now % 1, Random(1000 * seed + index), one))
    return marks


@lru_cache(maxsize=256)
def _richest(body: Body, clings: str, seed: int) -> tuple[float, int]:
    """The moment with most to see, and how many pixels that is. A loop starts there, because shops and engines show the first frame as the still."""
    seen = [len(marks_of(body, json.loads(clings), step / FRAMES, seed).keys() - body.border) for step in range(FRAMES)]
    return seen.index(max(seen)) / FRAMES, max(seen)


def flow(canvas: Canvas, body: Body, ramp: list[RGBA], now: float) -> None:
    """Light that runs through the matter to its tip, one step of the ramp brighter: how an item moves when it has no air around it."""
    ax, ay = body.heading
    long = 12 * body.k + 2  # from one band of light to the next
    for x, y in body.matter:
        spot = y * canvas.width + x
        step = ramp.index(canvas.pixels[spot]) if canvas.pixels[spot] in ramp else len(ramp)
        if step < len(ramp) - 1 and ((x * ax + y * ay) / long - now) % 1 < 0.3:
            canvas.pixels[spot] = ramp[step + 1]


def missing_air(canvas: Canvas) -> int:
    """Empty pixels that the marks need around a finished sprite, beyond the ones it has."""
    from pixelai.fx import sprite_bounds

    bounds = sprite_bounds(canvas)
    if bounds is None:
        return 0
    left, top, right, bottom = bounds
    want = 5 if max(right - left, bottom - top) >= LARGE else 3
    return max(0, want - min(left, top, canvas.width - 1 - right, canvas.height - 1 - bottom))


def apply_enchant(canvas: Canvas, frame_idx: int, total_frames: int, element: str = "fire", color: RGBA | None = None,
                  matter: RGBA | None = None, closed: bool = False, seed: int = 0) -> Canvas:
    """The matter of the sprite turns into an element, and marks leave it the way that element moves.

    ``color`` paints the element in another color, such as blue fire. ``matter`` is a color of the part that holds it, for a sprite
    where the largest part is not it. ``closed`` keeps it inside, as the liquid of a potion.
    """
    own = rgba_to_hex(color) if color else None
    glow = [parse_color(tone) for tone in (ramps_from(own) if own else ramps_of(element))["glow"]]
    ramp = [parse_color(tone) for tone in body_ramp(element, own)]
    body = body_of(canvas, set(ramp), matter)
    if body is None:
        return canvas.copy()
    out, clings = charged(canvas, body.matter, ramp), clings_of(element, closed) if closed or not body.shut else []
    lead, most = _richest(body, json.dumps(clings), seed)
    now = lead + frame_idx / max(1, total_frames)
    if most < 5 and total_frames > 1:
        flow(out, body, ramp, now)
    for (x, y), step in marks_of(body, clings, now, seed).items():
        spot = y * canvas.width + x
        if (x, y) not in body.solid:
            out.no_outline.add(spot)
        out.pixels[spot] = glow[step - 1]
        out.shadow_pixels.discard(spot)
    return out
