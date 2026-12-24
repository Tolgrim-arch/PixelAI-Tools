"""Playtest a tileset on a fixed course and export reproducible review artifacts."""

import json
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw
from pixelai import tile_field as field
from pixelai.stack_map import load
from pixelai.tileqa import diagnose_tiles, _edge_deltas


def variant_spec(spec, token, n):
    """Isolate the base and alternatives of one ortho tilemap token."""
    for op in spec.get("ops", []):
        if op.get("op") != "tilemap" or token not in op.get("variants", {}):
            continue
        names = [op["map"][token], *op["variants"][token]]
        if (
            op.get("mode", "ortho") != "ortho"
            or op["tile_w"] != n
            or op["tile_h"] != n
            or len(names) > 64
        ):
            raise ValueError(
                "Use orthogonal square variants matching --tile-size (up to 64)"
            )
        return dict(
            spec,
            width=n * len(names),
            height=n,
            style="lineless",
            auto_pad=False,
            ops=[
                dict(op="stamp", x=i * n, y=0, **{"def": name})
                for i, name in enumerate(names)
            ],
        )
    raise ValueError("No matching tilemap variants for --token")


def source_image(source, n, token=None):
    if source is None:
        return field.make_atlas(n)
    if source.suffix.lower() == ".json":
        from pixelai.cli import _read_spec, _enforce_fresh_catalog_gate
        from pixelai.runner import run_frames_with_spec
        from pixelai.exporter import _canvas_to_image

        spec = _read_spec(source)
        if token:
            spec = variant_spec(spec, token, n)
        frames, _, _ = run_frames_with_spec(spec)
        _enforce_fresh_catalog_gate(frames, spec)
        if len(frames) != 1:
            raise ValueError("Use a single-frame tileset recipe")
        return _canvas_to_image(frames[0]).convert("RGBA")
    with Image.open(source) as image:
        return image.convert("RGBA")


def dimensions(texture, mode, n):
    w, h = texture.size
    if not n:
        n = w // 4 if mode == "wang16" else w
    if not 8 <= n <= 64 or w % n or h % n:
        raise ValueError("Use square tiles of 8–64 px that divide the atlas")
    if mode == "wang16" and (w, h) != (4 * n, 4 * n):
        raise ValueError(
            "Expected a 4×4 Wang16 atlas. Use --mode repeat or --mode variants for other tiles."
        )
    if mode == "repeat" and (w, h) != (n, n):
        raise ValueError("Repeat needs one square tile")
    if w * h // (n * n) > 64:
        raise ValueError("Use at most 64 interchangeable variants")
    return n


def course(n, phase):
    w, h = field.EAST - field.WEST, field.SOUTH - field.NORTH
    d = phase % 1 * 2 * (w + h)
    x, y = field.WEST, field.NORTH
    for length, dx, dy, heading in [
        (w, 1, 0, 0),
        (h, 0, 1, 270),
        (w, -1, 0, 180),
        (h, 0, -1, 90),
    ]:
        if d < length:
            return round((x + dx * d) * n), round((y + dy * d) * n), heading
        x += dx * length
        y += dy * length
        d -= length
    return field.WEST * n, field.NORTH * n, 0


def check(texture, n, mode, out, seed, *, road=False):
    if mode == "variants":
        tiles = [
            texture.crop((x, y, x + n, y + n))
            for y in range(0, texture.height, n)
            for x in range(0, texture.width, n)
        ]
        pairs = [
            dict(
                axis=axis,
                first=i,
                second=j,
                mean_edge_delta=sum(_edge_deltas(a, b, axis)) / n,
            )
            for axis in ("horizontal", "vertical")
            for i, a in enumerate(tiles)
            for j, b in enumerate(tiles)
        ]
        (out / "pairs.json").write_text(json.dumps(pairs))
        corners = {}
    else:
        qa = diagnose_tiles(
            out / ("road.png" if road else "atlas.png"),
            out / ("road-qa" if road else "qa"),
            mode,
            n,
            seed,
            corner_focus=6 if mode == "wang16" else None,
            corner_color=mode == "wang16",
            seam_profile=mode == "repeat",
        )
        pairs = qa["legal_seams"]
        corners = qa.get("corner_focus", {})
    return dict(
        pairs=len(pairs),
        different_edges=sum(p["mean_edge_delta"] > 0 for p in pairs),
        crossings=corners.get("legal_arrangements"),
        flagged=corners.get("flagged_arrangements"),
    )


def movie(out, scene, actor, n, args):
    w, h = (
        scene.size if args.overview else (min(192, scene.width), min(128, scene.height))
    )
    bg = Image.new("RGB", scene.size, "#342b49")
    bg.paste(scene, mask=scene.getchannel("A"))
    if args.grid:
        draw = ImageDraw.Draw(bg, "RGBA")
        for x in range(0, scene.width, n):
            draw.line((x, 0, x, scene.height), (255, 255, 255, 100))
        for y in range(0, scene.height, n):
            draw.line((0, y, scene.width, y), (255, 255, 255, 100))
    frames = []
    for i in range(args.frames):
        phase = i / args.frames
        x, y, a = course(n, phase)
        left = max(0, min(x - w // 2, scene.width - w))
        top = max(0, min(y - h // 2, scene.height - h))
        im = bg.crop((left, top, left + w, top + h))
        f = actor.sample(a, phase, args.frames * 60)
        x -= left
        y -= top
        r = actor.shadow
        ImageDraw.Draw(im, "RGBA").ellipse(
            (x - r, y - r // 3, x + r, y + r // 3), (36, 35, 56, 100)
        )
        im.paste(f, (x - actor.pivot[0], y - actor.pivot[1]), f)
        frames.append(im)
    bank = Image.new("RGB", (w, h * 16))
    for i in range(16):
        bank.paste(frames[i * args.frames // 16], (0, i * h))
    palette = bank.quantize(256)

    def indexed(frame):
        return frame.quantize(palette=palette, dither=Image.Dither.NONE).resize(
            (w * args.scale, h * args.scale), 0
        )

    indexed(frames[0]).save(
        out / "walk.gif",
        save_all=True,
        append_images=map(indexed, frames[1:]),
        loop=0,
        duration=60,
        disposal=1,
        optimize=False,
    )


def create(args, out):
    from pixelai.tile_courses import MODES

    if args.tavern:
        from pixelai import tavern

        return tavern.create(args, out)
    if args.light != "native" and args.mode not in (*MODES, "platform"):
        raise ValueError("--light requires a themed course or platform")
    if args.mode == "platform":
        from pixelai.tile_platform import create as platform_course

        return platform_course(args, out)
    if args.mode not in MODES and (args.layout or args.replace is not None):
        raise ValueError("Use a projected or themed course with --layout or --replace")
    if args.mode in MODES:
        from pixelai.tile_trials import create as create_course

        return create_course(args, out)
    from pixelai.tileplay_html import write_viewer

    if not args.source and args.mode != "wang16":
        raise ValueError("Supply a PNG or recipe for repeat and variants")
    if args.mode == "variants" and not args.tile_size:
        raise ValueError("Specify --tile-size for variants")
    if args.tile_size is not None and not 8 <= args.tile_size <= 64:
        raise ValueError("Use --tile-size 8–64")
    if args.token and (
        args.mode != "variants" or args.source.suffix.lower() != ".json"
    ):
        raise ValueError("--token requires a variants JSON recipe")
    texture = source_image(args.source, args.tile_size or 16, args.token)
    n = dimensions(texture, args.mode, args.tile_size)
    if (
        args.overview
        and args.frames * (field.COLS * field.ROWS * n * n) * args.scale**2
        > 160_000_000
    ):
        raise ValueError("Reduce --scale or --frames for this overview")
    texture.save(out / "atlas.png")
    base, solid, ids = field.build(texture, n, args.mode, args.seed)
    base.save(out / "terrain.png")
    scene = base.copy()
    road_ids = None
    if not args.source:
        road, road_ids = field.meadow(scene, solid, n, args.seed)
        road.save(out / "road.png")
    if args.mode == "wang16":
        field.bridges(scene, solid, n)
    scene.save(out / "map.png")
    from pixelai.tile_tiled import export

    export(out, scene, texture, ids, n, road_ids)
    solid.save(out / "blocked.png")
    steps = 2 * (field.EAST - field.WEST + field.SOUTH - field.NORTH) * n
    for i in range(steps):
        x, y, _ = course(n, i / steps)
        if solid.getpixel((x, y)):
            raise ValueError(f"Blocked walk at {x},{y}")
    args.slot = args.slot or max(16, min(48, round(n * 1.75)))
    actor = load(args.actor, args, None)
    movie(out, scene, actor, n, args)
    write_viewer(out, scene, base, solid, actor, n, course(n, 0)[:2])
    report = dict(
        mode=args.mode,
        tile_size=n,
        seed=args.seed,
        tiles_used=sorted(set(sum(ids, []))),
        route_pixels=steps,
        qa=check(texture, n, args.mode, out, args.seed),
    )
    if road_ids:
        report["road_qa"] = check(road, n, "wang16", out, args.seed, road=True)
    (out / "map.json").write_text(
        json.dumps(dict(**report, terrain=ids, road=road_ids), indent=2)
    )
    return report


def run(args):
    if args.hold < 1:
        raise ValueError("Use a positive atlas hold")
    if not 16 <= args.frames <= 420 or not 1 <= args.scale <= 4:
        raise ValueError("Use 16–420 frames and scale 1–4")
    dest = args.output.resolve()
    if dest.exists():
        raise ValueError("Choose a new output directory")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        out = Path(tmp) / "test"
        out.mkdir()
        report = create(args, out)
        out.rename(dest)
    print(
        json.dumps(dict(output=str(dest), **report))
        if args.json
        else f"Open {dest/'play.html'} or {dest/'walk.gif'} · {report['qa']}"
    )
    return 0


def register(sub, stack):
    from pixelai.tile_courses import MODES

    p = sub.add_parser(
        "tileplay",
        help="Walk a tileset, review seams and export a GIF and offline map.",
    )
    p.add_argument(
        "source",
        type=Path,
        nargs="?",
        help="PNG or PixelAI recipe. Omit for the river meadow.",
    )
    p.add_argument("-o", "--output", type=Path, required=True)
    p.add_argument(
        "--mode",
        choices=("wang16", "repeat", "variants", "platform", *MODES),
        default="wang16",
    )
    p.add_argument(
        "--replace",
        type=int,
        help="Insert one tile or tile animation into a course by ID",
    )
    p.add_argument("--tile-size", type=int)
    p.add_argument(
        "--layout", type=Path, help="Course JSON with rows, stops and optional heights"
    )
    p.add_argument(
        "--hold", type=int, default=4, help="Ticks per animated course atlas frame"
    )
    p.add_argument(
        "--token",
        help="Extract all alternatives of an orthogonal tilemap token in variants mode.",
    )
    p.add_argument("--seed", type=int, default=21)
    p.add_argument(
        "--actor", default="@compact", help="Stack character preset or animation.json"
    )
    p.add_argument("--slot", type=int)
    p.add_argument("--frames", type=int, default=224)
    p.add_argument("--scale", type=int, default=3)
    from pixelai.course_light import RAMPS

    p.add_argument(
        "--light",
        choices=("native", *RAMPS),
        default="native",
        help="Shared palette ramp for themed courses and platforms",
    )
    p.add_argument(
        "--tavern",
        action="store_true",
        help="Medieval tavern with movable furniture for --mode interior",
    )
    p.add_argument("--grid", action="store_true")
    p.add_argument("--overview", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(
        func=run,
        stack_parser=stack,
        cell=None,
        views=8,
        clip="walk",
        pixel_perfect="auto",
        slices=None,
    )
