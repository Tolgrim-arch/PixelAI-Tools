"""Native side-view tiles with a heightfield shared by the GIF and browser."""

import math
import json
import random
from PIL import Image, ImageDraw
from pixelai import tile_trials
from pixelai.tile_field import tree
from pixelai.stack_map import load

DEFAULT = "....//...~~...\\\\..~~...."
CODES = "./\\~"
TICKS = 12


def offset(kind, i, n):
    if kind == 1:
        return n - 1 - i
    if kind == 2:
        return i
    return 0


class Track:
    mode = "platform"

    def __init__(self, n, layout):
        self.n = self.tw = self.th = n
        self.profile = layout.get("profile", DEFAULT)
        self.row = layout.get("row", 8)
        if (
            type(self.row) != int
            or not 4 <= self.row <= 9
            or not isinstance(self.profile, str)
            or not 6 <= len(self.profile) <= 48
            or set(self.profile) - set(CODES)
            or not self.profile.startswith("..")
            or not self.profile.endswith("..")
        ):
            raise ValueError(
                "Use 6–48 columns with two flat cells at each end and initial row 4–9"
            )
        self.size = len(self.profile) * n, 12 * n
        self.columns = []
        self.floor = []
        self.gaps = []
        row = self.row
        for x, symbol in enumerate(self.profile):
            if symbol == "/":
                row -= 1
            k = CODES.index(symbol)
            if k == 3:
                if self.profile[x - 1] != "~":
                    self.gaps.append([x * n, x * n])
                self.gaps[-1][1] += n
                self.floor.extend([15 * n] * n)
            else:
                self.floor.extend([row * n + offset(k, i, n) for i in range(n)])
            self.columns.append((k, row))
            if symbol == "\\":
                row += 1
            if not 4 <= row <= 9:
                raise ValueError("Slope outside playable rows 4–9")
        self.path = [(n, self.floor[n])]
        self.links = {self.path[0]: []}

    def center(self, p):
        return p

    def point(self, p):
        return p

    def settings(self):
        return dict(
            floor=self.floor,
            speed=self.n / 4,
            gravity=0.085 * self.n,
            jump=0.63 * self.n,
            step=1.25,
        )

    def simulate(self):
        """Fixed substeps prevent skipping a one-pixel slope or landing."""
        g = self.settings()
        x, y = self.path[0]
        v = 0
        grounded = True
        poses = []
        events = []
        ramps = 0
        for direction in (1, -1):
            pending = [a if direction > 0 else b for a, b in self.gaps]
            if direction < 0:
                pending.reverse()
            for _ in range((len(self.profile) - 2) * 4 * TICKS):
                if (
                    grounded
                    and pending
                    and 0 < direction * (pending[0] - x) <= self.n * 0.65
                ):
                    events.append(
                        dict(
                            event="jump",
                            x=round(x),
                            y=round(y),
                            tick=len(poses) / TICKS,
                        )
                    )
                    pending.pop(0)
                    grounded = False
                    v = -g["jump"]
                poses.append(
                    (
                        round(x),
                        round(y),
                        0 if direction > 0 else 180,
                        self.floor[round(x)],
                    )
                )
                x += direction * g["speed"] / TICKS
                floor = self.floor[round(x)]
                v += g["gravity"] / TICKS
                if floor < y - g["step"] and grounded:
                    raise ValueError("Course hits a vertical face")
                if (grounded and floor <= y + g["step"]) or (
                    v >= 0 and y <= floor + g["step"] and y + v / TICKS >= floor
                ):
                    if not grounded:
                        events.append(
                            dict(
                                event="land",
                                x=round(x),
                                y=floor,
                                tick=len(poses) / TICKS,
                            )
                        )
                    grounded = True
                    y = floor
                    v = 0
                    ramps += self.profile[round(x) // self.n] in "/\\"
                else:
                    grounded = False
                    y += v / TICKS
                if y > self.size[1] or y > floor + g["step"]:
                    raise ValueError(
                        "Unreachable landing. Shorten the gap or adjust the approach"
                    )
            if pending or not grounded:
                raise ValueError("Leave enough flat ground for a landing")
        if round(x) != self.path[0][0] or y != self.path[0][1]:
            raise ValueError("Course did not close")
        return poses, events, ramps


def atlas(n, t):
    im = Image.new("RGBA", (8 * n, n))
    d = ImageDraw.Draw(im)
    for k in range(8):
        for i in range(n):
            x = k * n + i
            y = offset(k, i, n)
            if k < 3:
                for j in range(y, n):
                    depth = j - y
                    ink = (
                        "#d4ed6a"
                        if depth == 0
                        else (
                            "#8ccb49"
                            if depth < 3
                            else (
                                "#489346"
                                if depth < 4 + (i // 3) % 2
                                else "#80533f" if depth < 6 else "#995a42"
                            )
                        )
                    )
                    d.point((x, j), ink)
            elif k in (3, 6, 7):
                d.line((x, 0, x, n - 1), "#995a42")
            else:
                d.line((x, 0, x, n - 1), "#247e9e")
                if k == 4:
                    v = round(1 + math.sin((i / n - t / 4) * math.tau))
                    d.line((x, 0, x, v), "#a2efe6")
                    d.line((x, v + 1, x, v + 3), "#42b7c7")
        if k in (3, 6, 7):
            pattern = {
                3: [(1, 2, 4), (7, 7, 5), (3, 12, 2)],
                6: [(3, 8, 2), (9, 2, 4)],
                7: [(5, 6, 4), (2, 10, 3), (11, 12, 2)],
            }
            for x, y, w in pattern[k]:
                if y + 2 >= n or x + w >= n:
                    continue
                d.rectangle((k * n + x, y, k * n + x + w, y + 2), "#7f4c43")
                d.line((k * n + x, y, k * n + x + w, y), "#b86d48")
        if k == 5:
            for i in range(4):
                d.point((k * n + (i + 2 * t) % n, n // 2), "#45a1b8")
    return im


def landscape(track):
    w, h = track.size
    n = track.n
    im = Image.new("RGB", (w, h), "#96dbe1")
    d = ImageDraw.Draw(im)
    rng = random.Random(89)
    for i, color in enumerate(
        ("#74bdd5", "#83cfde", "#96dbe1", "#a8e3e2", "#c0ecd8", "#e8f2cd")
    ):
        d.rectangle((0, i * n, w, (i + 1) * n), color)
    d.ellipse((w * 3 // 4 - 15, n, w * 3 // 4 + 15, n + 30), "#fff6bf")
    for _ in range(12):
        x, y = rng.randrange(w), rng.randrange(4 * n)
        for a, b in [(0, 4), (8, 8), (16, 5), (25, 2)]:
            d.ellipse((x + a - 8, y - b, x + a + 8, y + 2), "#fff9dd")
        d.line((x - 12, y + 3, x + 36, y + 3), "#d5efdd", 2)
    for layer in range(2):
        shade = ("#7fbfc2", "#569aa7")[layer]
        for i in range(-1, w // (4 * n) + 2):
            x = i * 4 * n + rng.randrange(n * 2)
            y = (3 + layer * 2) * n + rng.randrange(n * 2)
            d.polygon([(x - 5 * n, 10 * n), (x, y), (x + 5 * n, 10 * n)], shade)
            d.polygon(
                [(x, y), (x + n, y + n), (x, 10 * n)], ("#72b2bc", "#518fa3")[layer]
            )
    for x in range(-5, w + 5, 5):
        y = rng.randrange(5 * n, 8 * n)
        d.polygon([(x - 11, 10 * n), (x, y), (x + 11, 10 * n)], "#3f8081")
    d.rectangle((0, 9 * n, w, h), "#346576")
    for x in range(4, w - 5, 3):
        y = track.floor[x]
        if y > h or rng.random() < 0.38:
            continue
        d.line((x, y, x + 1, y - 3), "#6aa94d")
        d.line((x, y, x - 2, y - 2), "#9cd056")
        if rng.random() < 0.24:
            d.line(
                (x, y - 4, x + 2, y - 4), rng.choice(["#fff099", "#fffbe1", "#fd7952"])
            )
    for x in (0, 2, len(track.profile) - 3, len(track.profile) - 1):
        u = x * n + n // 2
        tree(d, u, track.floor[u], rng, Image.new("L", (1, 1)))
    return im


def render(track, tiles, bg, grid):
    n = track.n
    im = bg.copy()
    d = ImageDraw.Draw(im)
    for x, (k, row) in enumerate(track.columns):
        for j in range(10 if k == 3 else row, 12):
            index = (4 if j == 10 else 5) if k == 3 else k if j == row else 3
            if index == 3 and len(tiles) >= 8:
                index = random.Random(x + 47 * j).choice([3, 6, 7])
            tile = tiles[index]
            im.paste(tile, (x * n, j * n), tile)
        if k == 3 and track.profile[x - 1] != "~":
            u = x * n - 5
            v = track.floor[u]
            d.line((u, v - 1, u, v - 16), "#684345", 2)
            d.polygon([(u + 1, v - 16), (u + 10, v - 13), (u + 1, v - 10)], "#fa5e4e")
            d.point((u, v - 17), "#ffe485")
    if grid:
        for x, v in enumerate(track.floor):
            d.point((x, v), "#ff51ac")
    return im, Image.new("L", im.size)


def create(args, out):
    from pixelai.tile_trial_view import viewer

    n = 16 if args.tile_size is None else args.tile_size
    if not 8 <= n <= 32:
        raise ValueError("Use 8–32 px platform cells")
    track = Track(
        n, json.loads(args.layout.read_text(encoding="utf8")) if args.layout else {}
    )
    path, events, ramps = track.simulate()
    if args.replace is not None and not (args.source and 0 <= args.replace < 6):
        raise ValueError("Use --replace with a supplied tile and ID 0–5")
    sheets = (
        tile_trials.sources(args, track)
        if args.source
        else [atlas(n, t) for t in range(4)]
    )
    if not 1 <= len(sheets) <= 32:
        raise ValueError("Use 1–32 platform frames")
    scenes = []
    bg = landscape(track)
    checks = []
    for t, sheet in enumerate(sheets):
        if args.replace is not None:
            if sheet.size != (n, n):
                raise ValueError("Provide one square replacement tile")
            base = atlas(n, 0)
            base.paste(sheet, (args.replace * n, 0))
            sheet = base
        tiles = tile_trials.split(sheet, track)
        if len(tiles) < 6:
            raise ValueError("Platform atlas needs six cells")
        sheet.save(out / ("atlas.png" if not t else f"atlas-{t}.png"))
        scenes.append(render(track, tiles, bg, args.grid))
        for k in range(3):
            errors = sum(
                (tiles[k].getpixel((i, y))[3] > 127) != (y >= offset(k, i, n))
                for i in range(n)
                for y in range(n)
            )
            if errors:
                checks.append(dict(frame=t, tile=k, shape_mismatch=errors))
    scenes[0][0].save(out / "map.png")
    args.slot = args.slot or max(16, n + 8)
    actor = load(args.actor, args, None)
    poses = [path[i * len(path) // args.frames] for i in range(args.frames)]
    tile_trials.movie(out, args, scenes, actor, poses, args.hold, side_view=True)
    viewer(out, track, scenes, actor, args.hold, track.settings())
    report = dict(
        mode="platform",
        tile_size=n,
        atlas_frames=len(sheets),
        qa=dict(
            jumps=sum(e["event"] == "jump" for e in events),
            landings=sum(e["event"] == "land" for e in events),
            slope_substeps=ramps,
            shape_alerts=checks,
        ),
    )
    (out / "map.json").write_text(
        json.dumps(
            dict(
                **report,
                profile=track.profile,
                row=track.row,
                physics=track.settings(),
                events=events,
                poses=poses,
            ),
            indent=2,
        )
    )
    return report
