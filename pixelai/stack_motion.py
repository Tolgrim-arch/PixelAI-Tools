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


def project(data, base, angles, view, squash, spacing, size):
    paths = chains(data, angles)
    w, h = size
    frame = Image.new("RGBA", size)
    depth = [-math.inf] * (w * h)
    c, s = math.cos(math.radians(view)), math.sin(math.radians(view))
    for p in data["parts"]:
        path = paths[p["name"]]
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
                for u, v, penalty in footprint(
                    px, py, data.get("rounded_voxels", False)
                ):
                    if not (1 <= u < w - 1 and 1 <= v < h - 1):
                        raise ValueError(
                            "Pose exceeds frame. Increase frame_size or ground_margin in rig.json"
                        )
                    k = v * w + u
                    if distance - penalty >= depth[k]:
                        depth[k] = distance - penalty
                        frame.putpixel((u, v), color)
    return frame


def animate(args):
    import json
    from pathlib import Path
    from pixelai.stack_humanoid import courier
    from pixelai.stack_mannequin import mannequin
    from pixelai.stack_rig import (
        export_articulated_rig,
        load_rig_manifest,
        render_rig_angle_from_manifest,
    )

    out = Path(args.out_dir)
    if args.directions < 1 or args.scale < 1 or not math.isfinite(args.angle):
        raise SystemExit("Use positive directions and scale and a finite angle")
    path = args.from_manifest
    if args.preset:
        if (out / "rig.json").exists():
            raise SystemExit(
                "Existing rig.json: use --from-manifest or a fresh output directory"
            )
        parts, motion = mannequin() if args.preset == "mannequin" else courier()
        if args.clip not in motion["clips"]:
            raise SystemExit("Choose walk or idle for humanoid")
        path = export_articulated_rig(args.preset, parts, str(out), motion=motion)[
            "rig_json"
        ]
    try:
        data, _ = load_rig_manifest(path)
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
        sheet = Image.new("RGBA", (w * args.frames, h * args.directions))
        preview = []
        for row, view in enumerate(views):
            for col, angles in enumerate(poses):
                frame = render_rig_angle_from_manifest(path, view, angles)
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
        anchor=[w // 2, int(h - 1 - data["ground_margin"] * 0.5)],
        duration_ms=duration,
        sheet="sheet.png",
        gif="preview.gif",
    )
    (out / "animation.json").write_text(json.dumps(info, indent=2), encoding="utf8")
    print(
        json.dumps(dict(info, out_dir=str(out)))
        if args.json
        else f"Rendered {args.clip} into {out} (sheet.png, preview.gif, animation.json)"
    )
    return 0
