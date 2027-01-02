"""Integer motion tracks. Each pose references the original cropped paint."""

from __future__ import annotations

from copy import deepcopy
import math

from pixelai.animation_contract import durations_ms
from pixelai.atlas_reader import check_size
from pixelai.manifest import _integer
from pixelai.sprite_build import add, empty, grow, snapshot
from pixelai.sprite_layers import _integers


def _pose(source, index):
    if index is None:
        if len(source.frames) != 1:
            raise ValueError("Choose the resting pose with --frame N")
        index = 0
    if _integer(index, "frame") >= len(source.frames):
        raise ValueError(f"Choose a frame from 0 to {len(source.frames)-1}")
    return index


def template(source, frame=None):
    pose = source.frames[_pose(source, frame)]
    return {"clip": "sway", "loop": True, "durations_ms": [130, 90, 130, 90],
            "tracks": {layer["name"]: [[0, 0] for _ in range(4)]
                       for layer in pose["layers"] if layer.get("visible", True)},
            "sockets": {}, "regions": {}}


def _links(plan, key, names, layers):
    mapping = plan.get(key, {})
    if not isinstance(mapping, dict) or any(k not in names or v not in layers for k, v in mapping.items()):
        raise ValueError(f"{key} must map existing names {sorted(names)} to source layers {sorted(layers)}")
    return mapping


def _tracks(tracks, layers, count):
    if not isinstance(tracks, dict) or not tracks:
        raise ValueError("Provide tracks mapping layer names to arrays of [dx,dy]")
    for name, values in tracks.items():
        if name not in layers:
            raise ValueError(f"Missing layer {name!r}. Choose from {sorted(layers)}")
        if not isinstance(values, list) or not values or len(values) != (count or len(values)):
            raise ValueError("All tracks need the same nonzero number of offsets")
        count = len(values)
        for point in values:
            _integers(point, name)
    return count


def _nearest(value):
    return int(math.copysign(math.floor(abs(value)+.5), value))


def wind_name(level):
    return "calm" if level == 0 else f"{'left' if level < 0 else 'right'}_{abs(level)}"


def action_for_wind(sprite, force):
    if not math.isfinite(force):
        raise ValueError("Wind must be finite")
    options = {clip["wind_level"]: name for name, clip in sprite.clips.items() if "wind_level" in clip}
    if not options or 0 not in options:
        raise ValueError("Choose a signed wind animation made with sprite motion --wind")
    return options[min(options, key=lambda v: (abs(v-max(-1, min(1, force))*max(options)), abs(v)))]


def arrangements(sprite):
    """Group frames with identical ink and placement, independent of exposure time."""
    groups = {}
    for i, frame in enumerate(sprite.frames):
        layout = tuple((layer["name"], layer["image"], *layer["at"]) for layer in frame["layers"]
                       if layer.get("visible", True))
        groups.setdefault(layout, []).append(i)
    return list(groups.values())


def _offsets(plan, slot, level, maximum):
    left = level < 0 and "left_tracks" in plan
    tracks = plan["left_tracks"] if left else plan["tracks"]
    result = {}
    for key, track in tracks.items():
        x, y = track[slot]
        result[key] = [_nearest(x*abs(level)/maximum) * (-1 if level < 0 and not left else 1),
                       _nearest(y*abs(level)/maximum)]
    return result


def animate(source, plan, *, frame=None, levels=None, fixed=False):
    fields = {"tracks", "left_tracks", "sockets", "regions", "ms", "durations_ms",
              "levels", "clip", "loop", "events"}
    if not isinstance(plan, dict) or set(plan) - fields:
        raise ValueError(f"Motion accepts {sorted(fields)}")
    index = _pose(source, frame)
    pose = source.frames[index]
    layers = {layer["name"] for layer in pose["layers"]}
    count = _tracks(plan.get("tracks"), layers, None)
    levels = levels if levels is not None else plan.get("levels", 0)
    if _integer(levels, "levels") > 12:
        raise ValueError("Use 0 for a single clip or 1 to 12 wind strengths per direction")
    check_size(source.size, count * (2*levels+1))
    if "left_tracks" in plan:
        if not levels:
            raise ValueError("left_tracks requires wind levels")
        _tracks(plan["left_tracks"], layers, count)
    if "ms" in plan and "durations_ms" in plan:
        raise ValueError("Choose ms or durations_ms for the holds")
    times = durations_ms(count, values=plan.get("durations_ms", [plan.get("ms", 100)]*count))
    anchors = _links(plan, "sockets", pose.get("sockets", {}), layers)
    shapes = _links(plan, "regions", {reg["id"] for reg in pose.get("regions", [])}, layers)
    events = plan.get("events", {})
    if not isinstance(events, dict) or set(events) - set(map(str, range(count))):
        raise ValueError("Map events by zero-based phase number")
    if levels and not plan.get("loop", True):
        raise ValueError("Signed wind clips must loop")
    # Resolve edits first and share the resulting ink across phases and wind levels.
    base = snapshot(source)
    result = empty(source.data["name"], source.size)
    pose = deepcopy(base.frames[index])
    result.images = {layer["image"]: base.images[layer["image"]] for layer in pose["layers"]}
    clip = plan.get("clip", "motion")
    if not isinstance(clip, str) or not clip.strip():
        raise ValueError("Name the motion clip")
    for level in range(-levels, levels+1) if levels else (1,):
        name = wind_name(level) if levels else clip
        action = {"frames": [], "loop": plan.get("loop", True)}
        if levels:
            action["wind_level"] = level
        result.clips[name] = action
        for slot, duration in enumerate(times):
            offsets = _offsets(plan, slot, level, levels or 1)
            current = deepcopy(pose)
            current["duration_ms"] = duration
            current["events"] = deepcopy(events.get(str(slot), pose.get("events", []) if slot == 0 else []))
            for layer in current["layers"]:
                layer["at"] = add(layer["at"], offsets.get(layer["name"], (0, 0)))
            for key, owner in anchors.items():
                current["sockets"][key] = add(current["sockets"][key], offsets.get(owner, (0, 0)))
            for shape in current.get("regions", []):
                if shape["id"] in shapes:
                    delta = offsets.get(shapes[shape["id"]], (0, 0))
                    shape["polygon"] = [add(p, delta) for p in shape["polygon"]]
            action["frames"].append(len(result.frames))
            result.frames.append(current)
    padding = grow(result, fixed=fixed)
    groups = arrangements(result)
    warnings = []
    if len(groups) == 1:
        warnings.append("Every pose has the same visible layer placement. Change offsets or inspect hidden layers.")
    if source.data.get("retouches"):
        warnings.append("Edits are in the new paint. Keep the source for undo.")
    return result, {"padding": padding, "arrangements": len(groups), "phases": count,
                    "wind_levels": levels, "warnings": warnings}
