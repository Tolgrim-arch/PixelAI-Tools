"""Expand the sample's shared rig and named takes into PixelBot's native DSL."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def _radians(pose):
    return {
        name: (
            {axis: math.radians(value) if axis == "a" else value for axis, value in transform.items()}
            if isinstance(transform, dict)
            else math.radians(transform)
        )
        for name, transform in pose.items()
    }


def build_recipe(source, clip=None):
    spec = {key: value for key, value in source.items() if key not in {"bones", "parts", "clips"}}
    w, h = spec["width"], spec["height"]
    spec["defs"] = {
        name: {"width": w, "height": h, "ops": [op]}
        for name, op in source["parts"].items()
    }
    # Every rigid plate uses the same skeleton, but its explicit owner avoids
    # accidentally binding the sword to the shield or a boot to the other leg.
    layers = [
        {
            "op": "bone_rig", "def": name, "bones": source["bones"], "joint": 0,
            "paint": {name: [[0, 0], [w, 0], [w, h], [0, h]]},
        }
        for name in spec["defs"]
    ]
    front = {"espada", "hombro", "codo", "mano"}
    near_arm_up = sorted(layers, key=lambda layer: layer["def"] in front)
    frames, durations, poses, clips = [], [], [], {}
    for name, take in source["clips"].items():
        if clip is not None and name != clip:
            continue
        start = len(frames)
        for frame_name, time_ms, pose, *flags in take["frames"]:
            options = flags[0] if flags else {}
            posed = _radians(pose)
            frame = {"name": f"{name}_{frame_name}", "ops": []}
            if options.get("sword_in_front"):
                frame["inherit_base"] = False
                frame["ops"] = [dict(layer, pose=posed) for layer in near_arm_up]
            frame["ops"].extend(options.get("effects", []))
            frames.append(frame)
            durations.append(time_ms)
            poses.append(posed)
        clips[name] = {"frames": list(range(start, len(frames))), "loop": take["loop"]}
    if not clips:
        raise ValueError(f"Unknown clip: {clip}")
    return dict(
        spec,
        ops=[dict(layer, poses=poses) for layer in layers],
        frames=frames, durations_ms=durations, clips=clips, columns=8,
        runtime={"pivot": [17, 30], "ground_anchor": [17, 30], "sort_origin": [17, 30], "view": "side_right"},
    )


def main():
    source = json.loads(Path(__file__).with_name("caballero.json").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clip", choices=source["clips"])
    parser.add_argument("-o", "--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(build_recipe(source, args.clip), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
