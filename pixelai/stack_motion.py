"""Forward kinematics for slice strips with explicit world-space rest pivots."""

import math
import os
from PIL import Image


def pose(data, clip, t):
    tracks = data.get("clips", {}).get(clip)
    if not tracks:
        raise ValueError(
            f"Unknown or empty clip {clip!r}. Available: {list(data.get('clips', {}))}"
        )
    result = {}
    for name, keys in tracks.items():
        if (
            not isinstance(keys, list)
            or not keys
            or not all(isinstance(v, (float, int)) and math.isfinite(v) for v in keys)
        ):
            raise ValueError(f"{clip}.{name} needs a nonempty array of finite values")
        u = (t % 1) * len(keys)
        i = int(u)
        result[name] = keys[i] + (keys[(i + 1) % len(keys)] - keys[i]) * (u - i)
    return result


def chains(data, angles):
    parts = {p["name"]: p for p in data["parts"]}
    if len(parts) != len(data["parts"]) or set(parts) != set(data["joints"]):
        raise ValueError("Each unique part needs one joint")
    if angles.keys() - parts.keys():
        raise ValueError(f"Unknown joints: {sorted(angles.keys()-parts.keys())}")
    result = {}
    for name in parts:
        chain = []
        seen = set()
        current = name
        while current is not None:
            if current in seen or current not in parts:
                raise ValueError(f"Cycle or missing parent at {current}")
            seen.add(current)
            p = parts[current]
            value = angles.get(current, p["default_deg"])
            if not p["min_deg"] <= value <= p["max_deg"]:
                raise ValueError(f"{current}: {value} outside joint limits")
            r = math.radians(value)
            axis = p["hinge_axis"]
            if axis == "lift":
                chain.append((axis, 1, value, data["joints"][current]))
                current = p.get("parent")
                continue
            if axis not in ("pitch", "yaw", "roll"):
                raise ValueError(f"Unknown hinge axis {axis}")
            chain.append((axis, math.cos(r), math.sin(r), data["joints"][current]))
            current = p.get("parent")
        result[name] = chain
    return result


def transform(chain, x, y, z):
    for axis, c, s, (a, b, h) in chain:
        if axis == "lift":
            z += s
        elif axis == "pitch":
            y, z = b + c * (y - b) - s * (z - h), h + s * (y - b) + c * (z - h)
        elif axis == "roll":
            x, z = a + c * (x - a) - s * (z - h), h + s * (x - a) + c * (z - h)
        else:
            x, y = a + c * (x - a) + s * (y - b), b - s * (x - a) + c * (y - b)
    return x, y, z


def footprint(x, y, rounded):
    """Cover adjacent pixel centers on curved limbs without alpha blending."""
    if not rounded:
        yield math.floor(x), math.floor(y), 0
        return
    i, j = math.floor(x - 0.5), math.floor(y - 0.5)
    for u in (i, i + 1):
        for v in (j, j + 1):
            r2 = (u + 0.5 - x) ** 2 + (v + 0.5 - y) ** 2
            if r2 <= 0.68:
                yield u, v, r2


def project(
    data,
    base,
    angles,
    view,
    squash,
    spacing,
    size,
    *,
    face=None,
    deferred=None,
    layers=None,
    projection=None,
):
    paths = chains(data, angles)
    w, h = size
    frame = Image.new("RGBA", size)
    mark = data.get("face_mark")
    visible = bytearray(w * h) if mark else None
    samples = {}
    depth = [-math.inf] * (w * h)
    c, s = math.cos(math.radians(view)), math.sin(math.radians(view))
    for p in data["parts"]:
        path = paths[p["name"]]
        if layers is not None:
            surface = {}
            layers[p["name"]] = surface
        # Quantize ankle translation as a unit so tiny knee bends cannot
        # make individual sole pixels flicker during a planted stance.
        dx = dy = dz = 0
        if p["name"] in data.get("snap_pivots", []):
            pivot = data["joints"][p["name"]]
            dx, dy, dz = (
                round(a - b) - (a - b) for a, b in zip(transform(path, *pivot), pivot)
            )
        with Image.open(os.path.join(base, p["slices_path"])) as src:
            strip = src.convert("RGBA")
        width = p["width"]
        if strip.size != (width * p["slices"], p["depth"]):
            raise ValueError(f"Strip dimensions disagree with {p['name']}")
        ox, oy = p["offset"]
        # Side views need separation where the far leg overlaps the near leg.
        if data.get("name")=="compact" and abs(s)>.65:
            if ox*s>1:
                strip=strip.point([max(0,i-delta) for delta in (67,61,43,0) for i in range(256)])
            elif p["name"] in ("pelvis","torso","breath","spine"):
                strip=strip.point([max(0,i-delta) for delta in (31,28,19,0) for i in range(256)])
        for j in range(strip.height):
            for i in range(strip.width):
                color = strip.getpixel((i, j))
                if color[3] < 128:
                    continue
                x, y, z = transform(
                    path,
                    ox + i % width - (width - 1) / 2,
                    oy + j - (strip.height - 1) / 2,
                    p["z_base"] + i // width,
                )
                x, y, z = x + dx, y + dy, z + dz
                forward = c * y - s * x
                px = w / 2 + c * x + s * y
                py = (
                    h
                    - 1
                    - data["ground_margin"] * squash
                    + forward * squash
                    - z * spacing
                )
                distance = forward * spacing + z * squash
                if projection and not data.get("rounded_voxels"):
                    for u, v, penalty in footprint(px, py, True):
                        if 1 <= u < w - 1 and 1 <= v < h - 1:
                            score = distance - penalty
                            if (u, v) not in samples or samples[u, v][0] <= score:
                                samples[u, v] = (
                                    score,
                                    color,
                                    bool(mark and p["name"] == mark["part"]),
                                )
                for u, v, penalty in footprint(
                    px, py, data.get("rounded_voxels", False)
                ):
                    if not (1 <= u < w - 1 and 1 <= v < h - 1):
                        raise ValueError(
                            "Pose exceeds frame. Increase frame_size or ground_margin in rig.json"
                        )
                    k = v * w + u
                    if layers is not None and (
                        k not in surface or distance - penalty >= surface[k][0]
                    ):
                        surface[k] = (distance - penalty, color)
                    if distance - penalty >= depth[k]:
                        depth[k] = distance - penalty
                        frame.putpixel((u, v), color)
                        if mark:
                            visible[k] = p["name"] == mark["part"]
    if samples:
        projection.close_seams(frame, samples, visible)
    if mark and face is not None:
        from pixelai.stack_face import draw

        path = paths[mark["part"]]
        x, y, z = mark["center"]
        cx, cy, _ = transform(path, x, y, z)
        fx, fy, _ = transform(path, x, y + 1, z)
        lateral = c * (fx - cx) + s * (fy - cy)
        front = c * (fy - cy) - s * (fx - cx)
        layer = (Image.frombytes("L", size, bytes(visible)), front, lateral, face)
        if deferred is None:
            draw(frame, *layer)
        else:
            deferred.append(layer)
    elif mark:
        _smile(
            mark,
            paths,
            frame,
            visible,
            c,
            s,
            h - 1 - data["ground_margin"] * squash,
            squash,
            spacing,
        )
    return frame


def _smile(mark, paths, frame, visible, c, s, ground, squash, spacing):
    """Place a pixel-snapped smile only on visible pixels of the moving head."""
    w, h = frame.size
    face_path = paths[mark["part"]]
    x, y, z = mark["center"]
    cx, cy, cz = transform(face_path, x, y, z)
    fx, fy, fz = transform(face_path, x, y + 1, z)
    lateral = c * (fx - cx) + s * (fy - cy)
    front = c * (fy - cy) - s * (fx - cx)
    base_x = w / 2 + c * cx + s * cy
    base_y = ground + (c * cy - s * cx) * squash - cz * spacing
    radius = mark["radius"]
    color = tuple(mark["color"])

    def dot(x, y):
        if 0 <= x < w and 0 <= y < h and visible[y * w + x]:
            frame.putpixel((x, y), color)

    # Snap feature clusters together to prevent splitting during pitch.
    mid = round(base_x + (radius - 1) * lateral - 0.5)
    row = round(base_y + radius * (front * squash - 0.4 * (fz - cz) * spacing) - 4)
    for side in (-1, 1):
        if front - side * lateral * 0.43 < 0.03:
            continue
        eye = (
            mid + side * 3
            if front > 0.86
            else round(base_x + (radius - 0.65) * lateral + side * 3 * front - 0.5)
        )
        for j in (0, 1):
            dot(eye, row + j)
            if front > 0.58:
                dot(eye - side, row + j)
    if front > 0.23:
        half = max(1, round(front * 2))
        for i in range(-half, half + 1):
            dot(mid + i, row + 5 - int(abs(i) == half))


def animate(args):
    import json
    from pathlib import Path
    from pixelai.stack_humanoid import courier
    from pixelai.stack_mannequin import mannequin
    from pixelai.stack_compact import compact
    from pixelai.stack_rig import (
        export_articulated_rig,
        load_rig_manifest,
        render_rig_angle_from_manifest,
    )

    from pixelai.stack_face import configure
    from pixelai.stack_reduce import supports_idle

    from pixelai.stack_perfect import start
    from pixelai.stack_render import _apply_external_outline

    perfect = start(args)
    out = Path(args.out_dir)
    if args.directions < 1 or args.scale < 1 or not math.isfinite(args.angle):
        raise SystemExit("Use positive directions and scale and a finite angle")
    path = args.from_manifest
    if args.preset:
        if (out / "rig.json").exists():
            raise SystemExit(
                "Existing rig.json: use --from-manifest or a fresh output directory"
            )
        parts, motion = {
            "compact": compact,
            "mannequin": mannequin,
            "humanoid": courier,
        }[args.preset]()
        if args.clip not in motion["clips"]:
            raise SystemExit("Available clips: "+", ".join(motion["clips"]))
        try:
            face = configure(motion, args)
        except ValueError as exc:
            raise SystemExit(str(exc)) from exc
        if face:
            motion["face_mark"]["anime"] = face
        path = export_articulated_rig(args.preset, parts, str(out), motion=motion)[
            "rig_json"
        ]
    try:
        data, _ = load_rig_manifest(path)
        face = configure(data, args)
        deferred = [] if args.slot and face else None
        tone = args.outline or data.get("outline", "classic")
        timing = data.get("timing", {}).get(args.clip, {})
        if args.frames is None:
            args.frames = timing.get("frames", 8)
        if args.fps is None:
            args.fps = timing.get("fps", 10)
        if (
            not isinstance(args.frames, int)
            or not isinstance(args.fps, int)
            or args.frames < 1
            or not 1 <= args.fps <= 50
        ):
            raise ValueError("Use positive frames and 1–50 fps")
        poses = [pose(data, args.clip, i / args.frames) for i in range(args.frames)]
        for name, keys in data["clips"][args.clip].items():
            for value in keys:
                chains(data, {name: value})
        w, h = data["frame_size"]
        views = [args.angle + 360 * i / args.directions for i in range(args.directions)]
        anchor = [w // 2, int(h - 1 - data["ground_margin"] * 0.5)]
        if args.compact_detail and (
            args.slot not in (16, 32, 64)
            or views != [0]
            or args.clip != "idle"
            or data["name"] != "compact"
        ):
            raise ValueError(
                "--compact-detail needs compact --clip idle --angle 0 --directions 1 --slot 16, 32 or 64"
            )
        if args.slot is not None and args.slot < 16:
            raise ValueError("Use --slot 16 or larger")
        stable = face and supports_idle(data, args.slot, args.clip, poses)
        layers = [{} for _ in range(len(views) * len(poses))] if stable else None
        frames = (
            render_rig_angle_from_manifest(
                path,
                view,
                angles,
                perfect=perfect,
                defer_cleanup=True,
                layers=layers[row * len(poses) + col] if stable else None,
                face=(
                    dict(
                        face,
                        closed=face["blink"]
                        and col == int(0.72 * args.frames)
                        and args.frames > 1,
                    )
                    if face
                    else False
                ),
                deferred=deferred,
                style="lineless",
            )
            for row, view in enumerate(views)
            for col, angles in enumerate(poses)
        )
        if args.slot:
            from pixelai.stack_slot import fit

            frames, anchor = fit(
                list(frames),
                anchor,
                args.slot,
                poses if args.compact_detail else None,
                deferred,
                layers=layers,
                perfect=perfect,
                period=len(poses),
                head=data.get("face_mark", {}).get("part"),
            )
            w = h = args.slot
        if perfect:
            raw = list(frames)
            frames = (
                frame
                for offset in range(0, len(raw), args.frames)
                for frame in perfect.cycle(raw[offset : offset + args.frames])
            )
        sheet = Image.new("RGBA", (w * args.frames, h * args.directions))
        preview = []
        for index, frame in enumerate(frames):
            frame = _apply_external_outline(frame, tone=tone)
            row, col = divmod(index, args.frames)
            sheet.paste(frame, (col * w, row * h))
            if row == 0:
                preview.append(
                    frame.resize(
                        (w * args.scale, h * args.scale), Image.Resampling.NEAREST
                    )
                )
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        AttributeError,
        OverflowError,
    ) as exc:
        raise SystemExit(f"Cannot animate {path}: {exc}") from exc
    out.mkdir(parents=True, exist_ok=True)
    sheet.save(out / "sheet.png")
    duration = round(100 / args.fps) * 10
    if args.slot or face:
        from pixelai.stack_slot import indexed_preview

        preview = indexed_preview(preview)
    preview[0].save(
        out / "preview.gif",
        save_all=True,
        append_images=preview[1:],
        duration=duration,
        loop=0,
        disposal=2,
    )
    info = dict(
        ok=True,
        rig_json=os.path.relpath(path, out),
        clip=args.clip,
        frames=args.frames,
        angles=views,
        frame_size=[w, h],
        anchor=anchor,
        duration_ms=duration,
        sheet="sheet.png",
        gif="preview.gif",
    )
    if perfect:
        perfect.finish(info, args)
    if face:
        info["anime"] = face
    if args.outline or "outline" in data:
        info["outline"] = tone
    (out / "animation.json").write_text(json.dumps(info, indent=2), encoding="utf8")
    print(
        json.dumps(dict(info, out_dir=str(out)))
        if args.json
        else f"Rendered {args.clip} into {out} (sheet.png, preview.gif, animation.json)"
    )
    return 0
