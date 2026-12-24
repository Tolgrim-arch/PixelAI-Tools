"""Native side-view tiles with a heightfield shared by the GIF and browser."""

import math
import json
import random
from PIL import Image, ImageDraw
from pixelai import tile_trials
from pixelai import valley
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


def render(track, tiles, bg, grid, painted=False):
    n = track.n
    im = bg.copy()
    d = ImageDraw.Draw(im)
    for x, (k, row) in enumerate(track.columns):
        for j in range(10 if k == 3 else row, 12):
            index = (4 if j == 10 else 5) if k == 3 else k if j == row else 3
            if index == 3 and len(tiles) >= 8:
                index = random.Random(x + 47 * j).choice([3, 6, 7])
            tile = tiles[index]
            if not painted:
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


def jump_frames(events, ticks):
    """Select a rig pose against simulation ticks, independent of GIF sampling."""
    frames = {}
    for start, end in zip(events[::2], events[1::2]):
        a, b = start["tick"], end["tick"]
        for i, t in enumerate(ticks):
            if a - 1.6 <= t < a:
                frames[i] = 0
            elif a <= t < b:
                frames[i] = 1 + int(5 * (t - a) / (b - a))
            elif b <= t < b + 2.5:
                frames[i] = 6 + int(t >= b + 1.2)
    return frames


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
    from pixelai import course_light

    bg = valley.landscape(track)
    if not args.source:
        ground = valley.terrain(Image.new("RGBA", track.size), track)
        from pixelai.art_review import consolidate

        bg = course_light.grade(consolidate(bg), args.light)
        ground = consolidate(ground)
        bg.save(out / "sky.png")
        layers = []
        fronts = []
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
        if not args.source:
            frame = ground.copy()
            valley.water(frame, track, t)
            layer, _ = render(track, tiles, frame, args.grid, painted=True)
            layer = course_light.grade(layer, args.light)
            packed, rows = valley.pack(layer, n)
            packed.save(out / f"terrain-{t}.png")
            layers.append(rows)
            frame = bg.copy()
            layer = valley.unpack(packed, rows, n)
            fronts.append(layer)
            frame.paste(layer, (0, 0), layer)
            scenes.append((frame, Image.new("L", track.size)))

        else:
            im, depth = render(track, tiles, bg, args.grid)
            scenes.append((course_light.grade(im, args.light), depth))
        for k in range(3):
            errors = sum(
                (tiles[k].getpixel((i, y))[3] > 127) != (y >= offset(k, i, n))
                for i in range(n)
                for y in range(n)
            )
            if errors:
                checks.append(dict(frame=t, tile=k, shape_mismatch=errors))
    if not args.source:
        (out / "terrain.json").write_text(
            json.dumps(dict(tile_size=n, columns=16, frames=layers)), encoding="utf8"
        )
    scenes[0][0].save(out / "map.png")
    args.slot = args.slot or max(16, n + 8)
    from copy import copy

    actor_options = copy(args)
    if args.actor in ("@compact", "@mannequin") and args.clip == "walk":
        actor_options.clip = "run"
    actor = load(args.actor, actor_options, None)
    poses = [path[i * len(path) // args.frames] for i in range(args.frames)]
    jump = None
    ramps_by_grade = {}
    frames = {}
    if args.actor in ("@compact", "@mannequin") and args.clip == "walk":

        settings = copy(args)
        if ramps:
            for grade, name in [(1, "ascent"), (-1, "descent")]:
                settings.clip = name
                ramps_by_grade[grade] = load(args.actor, settings, None)
        settings.clip = "jump"
        jump = load(args.actor, settings, None)
        frames = jump_frames(
            events, [i * len(path) // args.frames / TICKS for i in range(args.frames)]
        )
    course_light.actors(out, args.light, actor, jump, *ramps_by_grade.values())
    tile_trials.movie(
        out,
        args,
        scenes,
        actor,
        poses,
        args.hold,
        side_view=True,
        parallax=(bg, fronts) if not args.source and not args.overview else None,
        jump=jump,
        keys=frames,
        ramps=ramps_by_grade,
        floor=track.floor,
    )
    viewer(
        out,
        track,
        scenes,
        actor,
        args.hold,
        track.settings(),
        jump=jump,
        ramps=ramps_by_grade,
    )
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
                jump_frames=frames,
                poses=poses,
            ),
            indent=2,
        )
    )
    return report
