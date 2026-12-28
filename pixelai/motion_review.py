"""What ``check``, ``act`` and ``judge`` show and say about a sprite that moves its body."""

from __future__ import annotations

from pathlib import Path

from pixelai import picture_critique
from pixelai.acting import ACTORS
from pixelai.animation_contract import clips_by_index, durations_ms
from pixelai.critique import critique
from pixelai.film import clips_of, picture, show
from pixelai.motion_critique import critique_motion, kind_of
from pixelai.rig_acts import RIGS, split_view

LIVING = (*ACTORS, *RIGS, "bone_rig", "spine_rig")
FLAT = ("cel_parts", "pixel_figure", "scenery", *RIGS)  # few colors and large planes on purpose
FLAT_MEASURES = ("lone_pixels", "light_offset", "dark_mass")
NOT_APPROVED = "A passing check is not visual approval: pixelai judge compares versions blind and rejects by default."
HOW_TO_LOOK = ("Open the film: one row per clip, with its times. Look at the 1x column first and name what the character does. Then the black shapes: "
               f"resting, wind-up and blow must be three different ones. In the last cell what never moves is dark: the feet of an idle, not its whole body. {NOT_APPROVED}")
HOW_TO_LOOK_AROUND = ("Open the film: one row per act and one column per direction, all at the same moment. It must be the same character doing the same thing from every side: as tall, "
                      "with its weapon in the same hand, and you must know where it looks at 1x. Then open one film per direction (films.down, films.right, films.up): one row per act, with its times.")


def title_of(path):
    """What a file is about when its clips have no name: goblin-walk.json, or the directory of a spec.json."""
    path = Path(path).resolve()
    return path.parent.name if path.stem == "spec" else path.stem


def _ops(spec):
    for holder in (spec, *(frame for frame in spec.get("frames") or [] if isinstance(frame, dict))):
        yield from (op for op in holder.get("ops") or [] if isinstance(op, dict))


def moves_a_body(spec, name=""):
    """Whether the acting criterion applies: a coin may slide as one piece, a knight may not."""
    clips = spec.get("clips") if isinstance(spec.get("clips"), dict) else {}
    return any(op.get("op") in LIVING for op in _ops(spec)) or any(kind_of(one) for one in (*clips, name))


def critique_still(canvas):
    """Measured critique of a sprite on transparency or of a whole picture. None for tiles and very small drawings."""
    return critique(canvas) or picture_critique.critique(canvas)


def still_issues(canvas, spec):
    """Issues of one still, without the limits that do not apply to its style. None for tiles and very small drawings."""
    found = critique_still(canvas)
    if found is None:
        return None
    flat = any(op.get("op") in FLAT for op in _ops(spec))
    black = any(op.get("style") == "ink" for op in _ops(spec))  # a silhouette is dark on purpose
    return [one for one in found["issues"] if not (black and one["measure"] == "dark_mass") and (not flat or one["measure"] in FLAT_MEASURES)]


def clip_records(effective, count, name="animation"):
    """Name, frames, times, loop and blow of every clip of a rendered spec. Without named clips it is one loop."""
    times = durations_ms(count, effective.get("fps") or 8, effective.get("durations_ms"))
    clips = clips_by_index(count, effective["clips"]) if effective.get("clips") else {name: {"frames": list(range(count)), "loop": True}}
    return [{"name": title, "frames": list(clip["frames"]), "times": [times[i] for i in clip["frames"]], "ms": sum(times[i] for i in clip["frames"]),
             "loop": clip["loop"], **({"hit_frame": clip["hit_frame"]} if "hit_frame" in clip else {})} for title, clip in clips.items()]


def _drawings(records, spec):
    """(clip, frames of it) worth a look as a still: the start and the blow. A figure that acts is one drawing per direction, so its poses say nothing new."""
    if not any(op.get("act") for op in _ops(spec)):
        return [(clip, sorted({0, clip.get("hit_frame", 0)})) for clip in records]
    sides = {}
    for clip in records:
        sides.setdefault(split_view(clip["name"])[1], (clip, [0]))
    return list(sides.values())


def review_motion(spec, frames, effective, path, name="animation"):
    """Write the film of a rendered spec. Returns its clips, what to repair first and, for a set in several directions, the film of each one."""
    records = clip_records(effective, len(frames), name)
    clips = clips_of([picture(frame) for frame in frames], records)
    _, films = show(clips, path)
    issues, seen = critique_motion(clips, spec), set()
    for clip, looks in _drawings(records, spec):
        for index in looks:
            for issue in still_issues(frames[clip["frames"][index]], spec) or []:
                if issue["measure"] not in seen:
                    seen.add(issue["measure"])
                    issues.append({**issue, "clip": clip["name"], "frame": index})
    return records, issues, films
