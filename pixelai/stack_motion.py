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
            raise ValueError(f"{clip}.{name} needs a nonempty array of finite degrees")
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
            if axis not in ("pitch", "yaw", "roll"):
                raise ValueError(f"Unknown hinge axis {axis}")
            chain.append((axis, math.cos(r), math.sin(r), data["joints"][current]))
            current = p.get("parent")
        result[name] = chain
    return result


def transform(chain, x, y, z):
    for axis, c, s, (a, b, h) in chain:
        if axis == "pitch":
            y, z = b + c * (y - b) - s * (z - h), h + s * (y - b) + c * (z - h)
        elif axis == "roll":
            x, z = a + c * (x - a) - s * (z - h), h + s * (x - a) + c * (z - h)
        else:
            x, y = a + c * (x - a) + s * (y - b), b - s * (x - a) + c * (y - b)
    return x, y, z


def project(data, base, angles, view, squash, spacing, size):
    paths = chains(data, angles)
    w, h = size
    frame = Image.new("RGBA", size)
    depth = [-math.inf] * (w * h)
    c, s = math.cos(math.radians(view)), math.sin(math.radians(view))
    for p in data["parts"]:
        path = paths[p["name"]]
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
                forward = c * y - s * x
                u = math.floor(w / 2 + c * x + s * y)
                v = math.floor(
                    h
                    - 1
                    - data["ground_margin"] * squash
                    + forward * squash
                    - z * spacing
                )
                if not (1 <= u < w - 1 and 1 <= v < h - 1):
                    raise ValueError(
                        "Pose exceeds frame. Increase frame_size or ground_margin in rig.json"
                    )
                d = forward * spacing + z * squash
                k = v * w + u
                if d >= depth[k]:
                    depth[k] = d
                    frame.putpixel((u, v), color)
    return frame


def animate(args):
    import json
    from pathlib import Path
    from pixelai.stack_humanoid import courier
    from pixelai.stack_rig import (
        export_articulated_rig,
        load_rig_manifest,
        render_rig_angle_from_manifest,
    )

    out = Path(args.out_dir)
    if (
        min(args.frames, args.directions, args.scale, args.fps) < 1
        or args.fps > 50
        or not math.isfinite(args.angle)
    ):
        raise SystemExit("Use positive counts, finite angle and 1–50 fps")
    path = args.from_manifest
    if args.preset:
        if (out / "rig.json").exists():
            raise SystemExit(
                "Existing rig.json: use --from-manifest or a fresh output directory"
            )
        parts, motion = courier()
        if args.clip not in motion["clips"]:
            raise SystemExit("Choose walk or idle for humanoid")
        path = export_articulated_rig("humanoid", parts, str(out), motion=motion)[
            "rig_json"
        ]
    try:
        data, _ = load_rig_manifest(path)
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
