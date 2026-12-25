"""Shared atlas, depth, playback and diagnostic pipeline for projected test courses."""

import json
import math
from functools import lru_cache
from PIL import Image, ImageDraw, ImageSequence, ImageChops
from pixelai import tile_paint
from pixelai.tile_courses import Course, MASKS, KEY, blob, RING
from pixelai.tileqa import _edge_deltas
from pixelai.stack_map import load


def sources(args, course):
    from pixelai.tileplay import source_image

    if not args.source:
        return [tile_paint.atlas(course, t) for t in range(4)]
    if args.source.suffix.lower() in (".gif", ".webp", ".png"):
        with Image.open(args.source) as im:
            if getattr(im, "n_frames", 1) > 32:
                raise ValueError("Use at most 32 atlas frames")
            return [f.convert("RGBA") for f in ImageSequence.Iterator(im)]
    if args.source.suffix.lower() == ".json":
        from pixelai.cli import _read_spec, _enforce_fresh_catalog_gate
        from pixelai.runner import run_frames_with_spec
        from pixelai.exporter import _canvas_to_image

        spec = _read_spec(args.source)
        frames, _, _ = run_frames_with_spec(spec)
        _enforce_fresh_catalog_gate(frames, spec)
        return [_canvas_to_image(f).convert("RGBA") for f in frames]
    return [source_image(args.source, course.n)]


def split(image, c):
    w, h = c.tw, c.th
    if image.width % w or image.height % h:
        raise ValueError(f"Use a grid of {w}×{h} cells")
    tiles = [
        image.crop((x, y, x + w, y + h))
        for y in range(0, image.height, h)
        for x in range(0, image.width, w)
    ]
    if len(tiles) == 47 and c.mode == "blob47":
        tiles.append(Image.new("RGBA", (w, h)))
    return tiles


@lru_cache
def legal_blob_pairs():
    pairs = set()
    for b in range(4096):
        if b & 96 != 96:
            continue
        grid = [
            "".join("." if b & 1 << (x + y * 4) else "~" for x in range(4))
            for y in range(3)
        ]
        pairs.add(("horizontal", blob(grid, 1, 1), blob(grid, 2, 1)))
        trans = list(zip(*grid))
        pairs.add(("vertical", blob(trans, 1, 1), blob(trans, 1, 2)))
    return sorted(pairs)


def stress(c, tiles, out):
    n = c.n
    im = Image.new("RGBA", (8 * 3 * n, 6 * 3 * n), "#223547")
    for k, m in enumerate(MASKS):

        grid = [list("~~~") for _ in range(3)]
        grid[1][1] = "."
        for i, (dx, dy) in enumerate(RING):
            if m & 1 << i:
                grid[1 + dy][1 + dx] = "."
        for y, row in enumerate(grid):
            for x, s in enumerate(row):
                tile = tiles[blob(grid, x, y) if s == "." else 47]
                im.alpha_composite(tile, ((k % 8 * 3 + x) * n, (k // 8 * 3 + y) * n))
    im.save(out / "neighborhoods.png")


def projected_seams(c, footprint):
    """Pair exact boundary pixels in the flat lattice, before raising terrain."""
    samples = {}
    for p in c.cells:
        x, y = c.center(p)
        for dx, dy in ((1, 0), (0, 1), (1, 1), (-1, 1)):
            q = p[0] + dx, p[1] + dy
            if q not in c.ids:
                continue
            a, b = c.center(q)
            key = (a - x, b - y)
            if key in samples:
                continue
            pairs = []
            for j in range(c.th):
                for i in range(c.tw):
                    if not footprint.getpixel((i, j)):
                        continue
                    for u, v in RING[::2]:
                        xx, yy = i + u - key[0], j + v - key[1]
                        if (
                            0 <= xx < c.tw
                            and 0 <= yy < c.th
                            and footprint.getpixel((xx, yy))
                        ):
                            pairs.append(((i, j), (xx, yy)))
            samples[key] = pairs
    return samples


def diagnostics(c, frames, out):
    blob_mode = c.mode == "blob47"
    if blob_mode:
        stress(c, frames[0], out)
    pairs = legal_blob_pairs() if blob_mode else set()
    runs = []
    if not blob_mode and c.mode not in ("iso", "hex"):
        for p, k in c.ids.items():
            for axis, (u, v) in [("horizontal", (1, 0)), ("vertical", (0, 1))]:
                q = p[0] + u, p[1] + v
                if q in c.ids:
                    pairs.add((axis, k, c.ids[q]))
    for y, row in enumerate(c.grid):
        for x in range(c.w - 3):
            if len(set(c.ids[x + i, y] for i in range(4))) == 1:
                runs.append([x, y])
    footprint = tile_paint.shape(c.tw, c.th, c.mode)
    projected = {}
    if c.mode in ("iso", "hex"):
        projected = projected_seams(c, footprint)
        for p, k in c.ids.items():
            for dx, dy in ((1, 0), (0, 1), (1, 1), (-1, 1)):
                q = p[0] + dx, p[1] + dy
                if q in c.ids:
                    offset = tuple(a - b for a, b in zip(c.center(q), c.center(p)))
                    if projected.get(offset):
                        pairs.add((offset, k, c.ids[q]))
    issues = []
    for t, tiles in enumerate(frames):
        for k in (range(47) if blob_mode else sorted(set(c.ids.values()))):
            alpha = tiles[k].getchannel("A")
            holes = ImageChops.subtract(footprint, alpha).getbbox()
            spill = ImageChops.subtract(alpha, footprint).getbbox()
            if holes or spill:
                issues.append(dict(frame=t, tile=k, missing=holes, spill=spill))
    jumps = []
    for t, tiles in enumerate(frames):
        for axis, i, j in sorted(pairs):
            if projected:
                from pixelai.tile_seam_profile import edge_delta

                values = [
                    edge_delta(tiles[i].getpixel(a), tiles[j].getpixel(b))
                    for a, b in projected[axis]
                ]
            else:
                values = _edge_deltas(tiles[i], tiles[j], axis)
            if max(values) > 0:
                jumps.append(
                    dict(
                        frame=t,
                        axis=axis,
                        first=i,
                        second=j,
                        peak=round(max(values), 2),
                        offset=values.index(max(values)),
                    )
                )
    temporal = []
    for t, tiles in enumerate(frames):
        temporal.append(
            sum(a.tobytes() != b.tobytes() for a, b in zip(tiles, frames[t - 1]))
        )
    (out / "inspection.json").write_text(
        json.dumps(
            dict(
                edges=jumps,
                footprints=issues,
                repeated_runs=runs,
                changed_tiles=temporal,
            ),
            indent=2,
        )
    )
    return dict(
        pairs=len(pairs),
        edge_alerts=len(jumps),
        footprint_alerts=len(issues),
        repeated_runs=len(runs),
        changed_tiles=temporal,
    )


def render_field(c, tiles, t, decor, grid):
    scene = Image.new("RGB", c.size, "#202039")
    depth = Image.new("L", c.size)
    w, h = c.tw, c.th
    mask = tile_paint.shape(w, h, c.mode)
    rim = ImageChops.subtract(
        mask, mask.transform(mask.size, Image.Transform.AFFINE, (1, 0, -1, 0, 1, -1))
    )
    for p in sorted(c.cells, key=lambda q: c.center(q)[1]):
        x, y = c.point(p)
        sort = c.center(p)[1]
        key = c.token(p)
        high = (
            {"#": c.n * 3 // 4, "O": c.n, "B": c.n // 3}.get(key, 0)
            if c.mode != "blob47"
            else 0
        )
        lift = c.lift(p)
        top = y - high
        corner = (x - w // 2, top - h // 2)
        tile = tiles[c.ids[p]].copy()
        tile.putalpha(ImageChops.multiply(tile.getchannel("A"), mask))
        if grid:
            tile.paste("#fff5c2", (0, 0, w, h), rim)
        # Vertical faces follow the bottom edge of each projected footprint.
        region = Image.new("RGBA", (w, h + lift + high + 32))
        for dz in range(lift + high + (c.n // 3 if c.mode == "iso" else 0), 0, -1):
            ink = (
                ("#322b4c" if dz > high + lift - 2 else "#61516b")
                if high
                else ("#815040" if dz > lift - 2 else "#ba7849")
            )
            region.paste(ink, (0, 32 + dz, w, 32 + dz + h), mask)
        if high:
            d = ImageDraw.Draw(region)
            for j in range(1, high):
                yy = 32 + h - 1 + j
                if c.mode == "iso":
                    d.line((w // 2, yy, w - 1, yy - w // 4), "#433756")
                else:
                    d.point((0, yy), "#43344c")
                    if j == high // 2:
                        d.line((0, yy, w, yy), "#44364c")
        region.alpha_composite(tile, (0, 32))
        if decor and c.mode != "blob47":
            tile_paint.prop(region, c, p, w // 2, 32 + h // 2, t)
        pos = (corner[0], corner[1] - 32)
        scene.paste(region, pos, region)
        depth.paste(
            sort * 254 // c.size[1] if high or key in "+*" else 0,
            (*pos, pos[0] + region.width, pos[1] + region.height),
            region.getchannel("A"),
        )
    if decor:
        tile_paint.finishing(scene, c, t)
    return scene, depth


def contact(sprite, floor, x, origin):
    # Highest permissible sprite top across all opaque columns over solid ground.
    alpha = sprite.getchannel("A")
    limit = []
    for i in range(sprite.width):
        u = origin + i
        if 0 <= u < len(floor) and abs(floor[u] - floor[x]) <= abs(u - x) + 1:
            box = alpha.crop((i, 0, i + 1, sprite.height)).getbbox()
            if box:
                limit.append(floor[u] - box[3])
    return min(limit, default=floor[x] - sprite.height)


def composite(scene, depth, actor, pose, phase, duration, side_view=False, floor=None):
    x, y, heading, sort = pose
    sprite = actor.sample(heading, phase, duration)
    u, v = x - actor.pivot[0], y - actor.pivot[1]
    if side_view and abs(y - sort) <= 1:
        # Anchor the lowest opaque pixel, including compressed landing poses.
        box = sprite.getbbox()
        if box:
            v = contact(sprite, floor, x, u) if floor else y - box[3]
    frame = scene.copy()
    r = actor.shadow
    sy = sort if side_view else y
    ImageDraw.Draw(frame, "RGBA").ellipse(
        (x - r, sy - r // 3, x + r, sy + r // 3), (27, 21, 47, 100)
    )
    frame.paste(sprite, (u, v), sprite)
    # Restore nearer geometry in front of the sprite.
    frame.paste(
        scene,
        (0, 0),
        depth.point(lambda d: 255 if d > sort * 254 // scene.height else 0),
    )
    return frame


def course_palette(bank):
    """Reserve indices for small details lost to the dominant room colors."""
    if bank.getcolors(256) is not None:
        return bank.quantize(256)
    base = bank.quantize(208)
    palette = base.getpalette()[: 208 * 3]
    # Bound candidate count on photographic imports. Keep the original swatch
    # nearest the worst error in each coarse RGB bin.
    sample = (
        bank
        if bank.width * bank.height <= 1_000_000
        else bank.resize((512, 1536), Image.Resampling.NEAREST)
    )
    mapped = sample.quantize(palette=base, dither=Image.Dither.NONE).convert("RGB")
    candidates = {}

    def pixels(im):
        return (
            im.get_flattened_data()
            if hasattr(im, "get_flattened_data")
            else im.getdata()
        )

    for rgb, approx in zip(pixels(sample), pixels(mapped)):
        r, g, b = rgb
        error = (r - approx[0]) ** 2 + (g - approx[1]) ** 2 + (b - approx[2]) ** 2
        if error <= 64:
            continue
        key = (r >> 4, g >> 4, b >> 4)
        if key not in candidates or candidates[key][0] < error:
            candidates[key] = (error, rgb)
    while candidates and len(palette) < 768:
        key = max(candidates, key=candidates.get)
        score, color = candidates.pop(key)
        if score <= 64:
            break
        palette.extend(color)
        r, g, b = color
        for k, (old, (x, y, z)) in candidates.items():
            candidates[k] = (
                min(old, (x - r) ** 2 + (y - g) ** 2 + (z - b) ** 2),
                (x, y, z),
            )
    result = Image.new("P", (1, 1))
    result.putpalette(palette)
    return result


def movie(
    out,
    args,
    scenes,
    actor,
    poses,
    period,
    *,
    side_view=False,
    parallax=None,
    jump=None,
    keys=None,
    ramps=None,
    floor=None,
):
    from pixelai.art_review import review

    review(out, scenes, args.tile_size or (24 if args.mode == "hex" else 16), actor)
    w, h = scenes[0][0].size
    if not args.overview:
        w, h = min(208, w), min(168 if side_view else 144, h)
    if w * h * args.scale**2 * args.frames > 240_000_000:
        raise ValueError("Reduce overview scale or frame count")

    def frame(i):
        scene, depth = scenes[(i // period) % len(scenes)]
        x, y, _, _ = poses[i]
        left = max(0, min(x - w // 2, scene.width - w))
        top = max(0, min(y - h // 2, scene.height - h))
        if side_view:
            # Keep both the takeoff and landing visible through the apex.
            top = max(0, min(scene.height - h, max(v[1] for v in poses) + h // 3 - h))
            top = min(top, max(0, y - actor.pivot[1] - 4))
            top = max(top, y - h + 5)
        if parallax:
            background, fronts = parallax
            # Move the distant ridge more slowly around the middle of the course.
            origin = round(left * 0.42 + (scene.width - w) * 0.29)
            scene = Image.new("RGB", scene.size)
            scene.paste(background, (left - origin, 0))
            layer = fronts[(i // period) % len(fronts)]
            scene.paste(layer, (0, 0), layer)
        if jump and i in keys:
            active = jump
            phase = (keys[i] + 0.5) / 8
            duration = sum(jump.timing)
        else:
            active = actor
            phase = i / args.frames
            duration = args.frames * 60
        if jump and i not in keys:
            phase = (x if poses[i][2] == 0 else -x) / (actor.rows[0][0].width * 0.8)
            duration = sum(actor.timing)
        if ramps and i not in keys and 0 < x < len(floor) - 1:
            grade = (floor[x - 1] - floor[x + 1]) * (1 if poses[i][2] == 0 else -1)
            if abs(grade) in (1, 2):
                active = ramps[1 if grade > 0 else -1]
                phase = (x if poses[i][2] == 0 else -x) / (
                    actor.rows[0][0].width * 0.31
                )
                duration = sum(active.timing)
        result = composite(
            scene, depth, active, poses[i], phase, duration, side_view, floor
        )
        if jump and keys.get(i) in (6, 7):
            draw = ImageDraw.Draw(result)
            for sign in (-1, 1):
                for j in range(3):
                    u = x + sign * (3 + 2 * j + (keys[i] - 6) * 3)
                    v = y - 1 - j - (keys[i] - 6) * 2
                    draw.line((u, v, u + sign * (2 - j), v), "#ffdb8d")
        return result.crop((left, top, left + w, top + h))

    bank = Image.new("RGB", (w, h * 16))
    for i in range(16):
        bank.paste(frame(i * args.frames // 16), (0, h * i))
    pal = course_palette(bank)

    def indexed(i):
        return (
            frame(i)
            .quantize(palette=pal, dither=Image.Dither.NONE)
            .resize((w * args.scale, h * args.scale), 0)
        )

    indexed(0).save(
        out / "walk.gif",
        save_all=True,
        append_images=map(indexed, range(1, args.frames)),
        loop=0,
        duration=60,
        disposal=1,
        optimize=False,
    )


def create(args, out):
    from pixelai.tile_trial_view import viewer

    n = (
        args.tile_size
        if args.tile_size is not None
        else (24 if args.mode == "hex" else 16)
    )
    if n < 8 or n > 48 or n % 4:
        raise ValueError("Use a tile size from 8 to 48 in steps of four")
    layout = json.loads(args.layout.read_text(encoding="utf8")) if args.layout else None
    c = Course(args.mode, n, layout)
    sheets = sources(args, c)
    if args.replace is not None:
        k = args.replace
        if (
            not args.source
            or not 0 <= k < (48 if c.mode == "blob47" else 10)
            or any(im.size != (c.tw, c.th) for im in sheets)
        ):
            raise ValueError(
                f"Use --replace with a single {c.tw}×{c.th} tile and a valid ID"
            )
        expanded = []
        for t, im in enumerate(sheets):
            base = tile_paint.atlas(c, 0)
            cols = base.width // c.tw
            base.paste(im, (k % cols * c.tw, k // cols * c.th))
            expanded.append(base)
        sheets = expanded
    if not 1 <= len(sheets) <= 32 or len(sheets) * math.prod(c.size) > 12_000_000:
        raise ValueError("Reduce map dimensions or atlas frames")
    frames = [split(sheet, c) for sheet in sheets]
    if any(
        len(tiles) <= max(c.ids.values()) or (c.mode == "blob47" and len(tiles) < 48)
        for tiles in frames
    ):
        raise ValueError("Missing tile IDs for this course")
    for i, image in enumerate(sheets):
        image.save(out / ("atlas.png" if not i else f"atlas-{i}.png"))
    scenes = [
        render_field(c, f, i, not args.source, args.grid) for i, f in enumerate(frames)
    ]
    from pixelai import course_light

    scenes = [(course_light.grade(im, args.light), depth) for im, depth in scenes]
    scenes[0][0].save(out / "map.png")
    args.slot = args.slot or max(16, min(40, n + 6))
    actor = load(args.actor, args, None)
    course_light.actors(out, args.light, actor)
    poses = [c.pose(i / args.frames) for i in range(args.frames)]
    period = args.hold
    movie(out, args, scenes, actor, poses, period)
    viewer(out, c, scenes, actor, period)
    report = dict(
        mode=c.mode,
        tile_size=n,
        tiles_used=sorted(set(c.ids.values())),
        atlas_frames=len(frames),
        route_steps=len(c.path),
        levels=sorted(set(c.z[p] for p in c.path)),
        qa=diagnostics(c, frames, out),
    )
    (out / "map.json").write_text(
        json.dumps(
            dict(
                **report,
                rows=c.grid,
                stops=c.stops,
                path=c.path,
                heights=[[c.z[x, y] for x in range(c.w)] for y in range(c.h)],
                ids=[[c.ids[x, y] for x in range(c.w)] for y in range(c.h)],
                order=MASKS if c.mode == "blob47" else KEY,
            ),
            indent=2,
        )
    )
    return report
