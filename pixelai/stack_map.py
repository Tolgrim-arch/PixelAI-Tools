"""Loop a stack, directional atlas or flat sprite around a shared pixel map."""

import json
import math
from contextlib import redirect_stdout, redirect_stderr
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageSequence

from pixelai import stack_coast as coast
from pixelai.stack_tires import trail
from pixelai.stack_perfect import PixelPass, MODES
from pixelai.stack_render import render_stack_angle
from pixelai.stack_rig import render_rig_angle_from_manifest

FRONT = {"up": 270, "right": 0, "down": 90, "left": 180}


@dataclass
class Actor:
    rows: list
    angles: list
    pivot: tuple
    front: str
    timing: list
    shadow: int

    def sample(self, heading, phase, duration):
        target = heading + FRONT[self.front]
        row = min(
            range(len(self.angles)),
            key=lambda i: abs((self.angles[i] - target + 180) % 360 - 180),
        )
        period = sum(self.timing)
        tick = (phase * max(1, round(duration / period)) % 1) * period
        for frame, ms in zip(self.rows[row], self.timing):
            if tick < ms:
                return frame
            tick -= ms
        return self.rows[row][-1]


def actor(rows, angles, anchor=None, front="down", timing=None):
    if (
        not rows
        or not rows[0]
        or len(rows) != len(angles)
        or not all(map(math.isfinite, angles))
    ):
        raise ValueError("Missing frames or invalid angles")
    boxes = [im.getbbox() for row in rows for im in row if im.getbbox()]
    if not boxes:
        raise ValueError("Sprite is fully transparent")
    w, h = rows[0][0].size
    pivot = tuple(anchor) if anchor is not None else (w // 2, max(b[3] for b in boxes))
    if len(pivot) != 2 or not all(isinstance(i, int) for i in pivot):
        raise ValueError("Expected integer anchor X Y")
    timing = timing or [100] * len(rows[0])
    if min(timing) <= 0:
        raise ValueError("Frame duration must be positive")
    return Actor(
        rows,
        angles,
        pivot,
        front,
        timing,
        max(2, round(min(b[2] - b[0] for b in boxes) * 0.43)),
    )


def atlas(path, meta):
    motion = "angles" in meta
    if not motion and "angles_deg" not in meta:
        raise ValueError("Expected animation.json, direction metadata or rig.json")
    if motion:
        w, h = meta["frame_size"]
        angles = meta["angles"]
        cols = meta["frames"]
        source = path.parent / meta["sheet"]
    else:
        w, h = meta["frame_width"], meta["frame_height"]
        angles = meta["angles_deg"]
        cols = meta["cols"]
        source = path.with_suffix(".png")
    with Image.open(source) as src:
        im = src.convert("RGBA")
    n = len(angles) * (cols if motion else 1)
    if (
        min(w, h, cols, n) < 1
        or im.width < cols * w
        or im.height < math.ceil(n / cols) * h
    ):
        raise ValueError("Frame grid does not fit sheet")
    frames = []
    for i in range(n):
        x, y = i % cols * w, i // cols * h
        frames.append(im.crop((x, y, x + w, y + h)))
    if motion:
        return actor(
            [frames[i : i + cols] for i in range(0, n, cols)],
            angles,
            meta.get("anchor"),
            timing=[meta["duration_ms"]] * cols,
        )
    anchor = None
    if "slice_width" in meta:
        anchor = ground(
            w,
            h,
            meta["slice_width"],
            meta["slice_depth"],
            meta["squash"],
            meta.get("scale", 1),
        )
    return actor([[im] for im in frames], angles, anchor, "up")


def ground(w, h, sx, sy, squash, scale=1):
    return w // 2, round(h - scale * (math.hypot(sx, sy) * max(0.15, squash) / 2 + 3))


def jointed(source_args, args):
    """Share stack animate's motion, stabilization and native slot renderer."""
    with TemporaryDirectory() as tmp:
        cmd = [
            "animate",
            *source_args,
            "--clip",
            args.clip,
            "--angle",
            "0",
            "--directions",
            "8",
            "--scale",
            "1",
            "--slot",
            str(args.slot),
            "--pixel-perfect",
            args.pixel_perfect,
            "-o",
            tmp,
        ]
        export = args.stack_parser.parse_args(cmd)
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            export.func(export)
        path = Path(tmp) / "animation.json"
        return atlas(path, json.loads(path.read_text(encoding="utf8")))


def load(source, args, perfect, guest=False):
    if not guest and args.cell:
        path = Path(source)
        w, h = args.cell
        with Image.open(path) as src:
            if min(w, h) <= 0 or src.width % w or src.height % h:
                raise ValueError("Cell dimensions must divide the sheet")
            count = src.height // h
            angles = args.row_angles or [360 * i / count for i in range(count)]
            if len(angles) != count:
                raise ValueError("Specify one angle per sheet row")
            meta = dict(
                sheet=path.name,
                frame_size=[w, h],
                angles=angles,
                frames=src.width // w,
                duration_ms=args.frame_ms,
            )
        return atlas(path, meta)
    if source in ("@compact", "@mannequin", "@humanoid"):
        options = ["--preset", source[1:]]
        if source == "@compact":
            options += ["--face", "anime", "--outline", "cool"]
        return jointed(options, args)
    path = Path(source)
    if path.is_dir():
        names = ("animation.json", "slices.png", "directions.json", "rig.json")
        path = next((path / n for n in names if (path / n).is_file()), None)
        if not path:
            raise ValueError(f"No animation, slices, directions or rig in {source}")
    angles = [i * 360 / args.views for i in range(args.views)]
    if path.suffix.lower() == ".json":
        meta = json.loads(path.read_text(encoding="utf8"))
        if "parts" not in meta:
            return atlas(path, meta)
        if "joints" in meta:
            return jointed(["--from-manifest", str(path)], args)
        rows = [
            [render_rig_angle_from_manifest(str(path), a, perfect=perfect)]
            for a in angles
        ]
        w, h = rows[0][0].size
        dims = [max(part[key] for part in meta["parts"]) for key in ("width", "depth")]
        return actor(rows, angles, ground(w, h, *dims, 0.5), "up")
    slices = None if guest else args.slices
    meta = {}
    if path.name == "slices.png" and path.with_name("directions.json").is_file():
        meta = json.loads(path.with_name("directions.json").read_text(encoding="utf8"))
        slices = slices or meta.get("slices")
    if path.name == "slices.png" and not slices:
        raise ValueError("Use --slices N for a strip without directions.json")
    with Image.open(path) as src:
        if not slices:
            frames = []
            times = []
            for f in ImageSequence.Iterator(src):
                frames.append(f.convert("RGBA"))
                times.append(f.info.get("duration") or 100)
            return actor([frames], [0], timing=times)
        strip = src.convert("RGBA")
    if slices < 1 or strip.width % slices:
        raise ValueError("Slice count must divide the strip width")
    squash = meta.get("squash", 0.5)
    rows = [
        [
            render_stack_angle(
                strip,
                slices,
                a,
                squash=squash,
                spacing=meta.get("spacing", 1),
                outline_color=(20, 32, 57, 255),
                perfect=perfect,
            )
        ]
        for a in angles
    ]
    w, h = rows[0][0].size
    return actor(
        rows, angles, ground(w, h, strip.width // slices, strip.height, squash), "up"
    )


def render(args):
    perfect = PixelPass(args.pixel_perfect) if args.pixel_perfect != "off" else None
    main = load(args.source, args, perfect)
    if args.anchor:
        main.pivot = tuple(args.anchor)
    if args.front:
        main.front = args.front
    route = args.route or ("circuit" if main.front == "up" else "park")
    actors = [(main, route)]
    if args.guest:
        actors.append(
            (
                load(args.guest, args, perfect, True),
                "park" if route == "circuit" else "circuit",
            )
        )
    bg = coast.terrain()
    if args.grid:
        d = ImageDraw.Draw(bg, "RGBA")
        for x in range(0, bg.width, 16):
            d.line((x, 0, x, bg.height), (255, 255, 255, 60))
        for y in range(0, bg.height, 16):
            d.line((0, y, bg.width, y), (255, 255, 255, 60))
    frames = []
    ms = round(100 / args.fps) * 10
    clipped = 0
    for i in range(args.frames):
        phase = i / args.frames
        scene = bg.copy()
        d = ImageDraw.Draw(scene, "RGBA")
        placements = []
        for obj, lane in actors:
            x, y, a = coast.position(lane, phase)
            sprite = obj.sample(a, phase, args.frames * ms)
            placements.append((y, x, obj, sprite))
            r = obj.shadow
            d.ellipse((x - r, y - r // 3, x + r, y + r // 3), (19, 28, 53, 95))
        if args.tire_smoke:
            trail(d, route, phase, args.frames * ms / 1000, args.rear_axle)
        for y, x, obj, sprite in sorted(placements, key=lambda item: item[0]):
            u, v = x - obj.pivot[0], y - obj.pivot[1]
            box = sprite.getbbox()
            if box and (
                u + box[0] < 0
                or v + box[1] < 0
                or u + box[2] > bg.width
                or v + box[3] > bg.height
            ):
                clipped += 1
            scene.paste(sprite, (u, v), sprite)
            if args.tire_smoke and obj is main:
                trail(
                    d,
                    route,
                    phase,
                    args.frames * ms / 1000,
                    args.rear_axle,
                    foreground=True,
                )
            if args.grid:
                d.line((x - 3, y, x + 3, y), "#ff2088")
                d.line((x, y - 3, x, y + 3), "#ff2088")
        if args.follow:
            y, x = placements[0][:2]
            left = max(0, min(bg.width - 192, x - 96))
            # Use a fixed vertical offset across poses to avoid camera bob.
            top = max(0, min(bg.height - 116, y - 58 - max(0, main.pivot[1] - 44)))
            scene = scene.crop((left, top, left + 192, top + 116))
        frames.append(scene)
    # Use one fixed palette across the loop, quantize before integer enlargement.
    w, h = frames[0].size
    samples = frames[:: max(1, len(frames) // 24)]
    bank = Image.new("RGB", (w, h * len(samples)))
    for i, f in enumerate(samples):
        bank.paste(f, (0, i * h))
    palette = bank.quantize(256)
    size = w * args.scale, h * args.scale

    def indexed(f):
        return f.quantize(palette=palette, dither=Image.Dither.NONE).resize(
            size, Image.Resampling.NEAREST
        )

    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    indexed(frames[0]).save(
        path,
        format="GIF",
        save_all=True,
        append_images=map(indexed, frames[1:]),
        duration=ms,
        loop=0,
        optimize=False,
        disposal=1,
    )
    info = dict(
        output=str(path),
        route=route,
        size=size,
        frames=len(frames),
        duration_ms=ms * len(frames),
        clipped=clipped,
        actors=[
            dict(views=len(o.rows), frames=len(o.timing), anchor=o.pivot, front=o.front)
            for o, _ in actors
        ],
    )
    print(
        json.dumps(info)
        if args.json
        else f"Rendered {route} to {path} ({clipped} clipped placements)"
    )
    return 0


def register(sub, parser):
    p = sub.add_parser(
        "map",
        help="Preview a sprite, slice strip, rig or atlas on a coastal test circuit.",
    )
    p.add_argument(
        "source",
        help="PNG, GIF, rig.json, animation.json, directions.json, export directory or @compact / @mannequin / @humanoid",
    )
    p.add_argument("-o", "--output", required=True, help="Looping GIF")
    p.add_argument("--guest", help="Second asset on the other path")
    p.add_argument("--route", choices=("circuit", "park", "stand"))
    p.add_argument("--front", choices=FRONT, help="Facing direction at zero degrees")
    p.add_argument("--anchor", type=int, nargs=2, metavar=("X", "Y"))
    source_format = p.add_mutually_exclusive_group()
    source_format.add_argument(
        "--slices", type=int, help="Layer count for a horizontal strip"
    )
    source_format.add_argument(
        "--cell",
        type=int,
        nargs=2,
        metavar=("W", "H"),
        help="Flat PNG cell size. Columns are poses, rows are directions.",
    )
    p.add_argument(
        "--row-angles",
        type=float,
        nargs="+",
        help="One angle per row in degrees. Down 0, right 90, up 180, left 270.",
    )
    p.add_argument(
        "--frame-ms", type=int, default=100, help="Pose duration for --cell sheets"
    )
    p.add_argument(
        "--views", type=int, default=64, help="Headings for strips and rigid models"
    )
    p.add_argument("--clip", default="walk", help="Jointed rig clip")
    p.add_argument("--slot", type=int, default=32, help="Jointed rig cell size")
    p.add_argument(
        "--pixel-perfect",
        choices=MODES,
        default="auto",
        help="For newly projected models",
    )
    p.add_argument(
        "--grid", action="store_true", help="Show 16px grid and anchor marks"
    )
    p.add_argument(
        "--follow",
        action="store_true",
        help="Track the first actor in a 192x116 viewport",
    )
    p.add_argument(
        "--tire-smoke",
        action="store_true",
        help="Emit smoke and road grit from the primary vehicle's rear tires.",
    )
    p.add_argument(
        "--rear-axle",
        type=int,
        nargs=2,
        default=(13, 11),
        metavar=("SETBACK", "HALF_TRACK"),
        help="Rear axle offset behind the pivot and half its width in native pixels (13 11 for Cobalt GT).",
    )
    p.add_argument("--frames", type=int, default=160)
    p.add_argument("--fps", type=int, default=20)
    p.add_argument("--scale", type=int, default=2)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=run, stack_parser=parser)


def run(args):
    if not (
        1 <= args.scale <= 5
        and 1 <= args.fps <= 50
        and 1 <= args.frames <= 600
        and 1 <= args.views <= 360
    ):
        raise ValueError("Use scale 1–5, fps 1–50, frames 1–600 and views 1–360")
    if min(args.rear_axle) < 0:
        raise ValueError("Use non-negative rear axle distances")
    if args.row_angles and not args.cell:
        raise ValueError("Use --row-angles with --cell W H")
    if args.slices is not None and args.slices < 1:
        raise ValueError("Use a positive slice count")
    if Path(args.output).suffix.lower() != ".gif":
        raise ValueError("Use a .gif output path")
    if any(
        Path(src).resolve() == Path(args.output).resolve()
        for src in (args.source, args.guest)
        if src
    ):
        raise ValueError("Choose a different output from the input sprite")
    return render(args)
