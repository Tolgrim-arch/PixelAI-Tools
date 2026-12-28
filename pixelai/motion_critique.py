"""Point at what animators repair first and can be counted in the frames.

``critique`` looks at one still; this looks at what happens between them. Each limit
comes from what the masters teach about small sprites, with its source in
docs/characters-and-motion.md: strong keys held unevenly, a wind-up before a blow, parts
that arrive at different moments, feet that stay, two steps that can be told apart.
It cannot tell whether a pose has character. Look at the film for that.
"""

from __future__ import annotations

from collections import Counter

from pixelai.acting import FACING, act_words
from pixelai.film import pixels_of
from pixelai.rig_acts import split_view

STILL = 0.05  # share of the figure that must change between the two most different frames
RIGID = 0.97  # pixels of a frame that are those of the one before, moved together
EVEN = 1.5  # longest over shortest frame of an act that happens once
HOLD = 100  # ms the blow stays on screen
WINDUP = 300  # ms before the blow; more reads as a late button
PULL = 0.1  # share of the outline that the wind-up moves away from the resting pose
TOWARD = 0.85  # how far from the blow a wind-up must be, against the resting pose: toward the viewer or away, part of it cannot be seen
REACH = 0.22  # share of the outline that a blow moves away from the resting pose
VOLUME = 0.3  # how much of the figure may appear or vanish in a loop; folding wings reach it
TURN = 0.1  # difference in height between two directions; a cow is 2 px taller from the front than from the side
JUMP = 0.3  # share of the figure that takes a tone nothing near it had; a strong squash reaches 0.25
MANY = 8  # frames of a loop at 16x16
SMALL = 22  # figure height, outline included, under which 16x16 advice applies
STRIKES, STEPS, LOOPS = ("attack",), ("walk", "run"), ("idle", "walk", "run")

LIMITS = {"barely_moves": ("min", STILL), "moves_as_a_block": ("max", RIGID), "even_timing": ("min", EVEN), "no_windup": ("min", PULL), "slow_windup": ("max", WINDUP),
          "timid_blow": ("min", REACH), "blow_not_held": ("min", HOLD), "twin_steps": ("min", .02), "volume": ("max", VOLUME), "tones_jump": ("max", JUMP),
          "loses_the_ground": ("max", 0), "too_many_frames": ("max", MANY), "grows_when_it_turns": ("max", TURN)}


def _pixels(image):
    width = image.width
    return {(i % width, i // width): color[:3] for i, color in enumerate(pixels_of(image.convert("RGBA"))) if color[3] > 127}


def _apart(one, other):
    """Share of the outline that two shapes do not have in common."""
    return len(one.keys() ^ other.keys()) / max(1, len(one.keys() | other.keys()))


def _changed(one, other):
    return sum(one.get(q) != other.get(q) for q in one.keys() | other.keys()) / max(1, (len(one) + len(other)) / 2)


def _low(shape):
    return max(y for _, y in shape)


def _block(one, other):
    """(share, dx, dy) of the one move that turns a frame into the next."""
    best = (sum(other.get(q) == color for q, color in one.items()) / max(len(one), len(other)), 0, 0)
    x0, y0, x1, y1 = min(x for x, _ in one), min(y for _, y in one), min(x for x, _ in other), min(y for _, y in other)
    for dx in {x1 - x0, 0}:
        for dy in {y1 - y0, _low(other) - _low(one), 0}:
            if dx or dy:
                same = sum(other.get((x + dx, y + dy)) == color for (x, y), color in one.items())
                best = max(best, (same / max(len(one), len(other)), dx, dy))
    return best


def _new_tones(one, other, dx, dy, near):
    """Share of the pixels that take a tone that was nowhere near: another palette or another light, not a cluster that moved."""
    before = {(x + dx, y + dy): color for (x, y), color in one.items()}
    around = [(a, b) for a in range(-near, near + 1) for b in range(-near, near + 1)]
    odd = 0
    for (x, y), color in other.items():
        if before.get((x, y), color) != color and not any(before.get((x + a, y + b)) == color for a, b in around):
            odd += 1
    return odd / max(1, len(other))


def _blow(rest, frames, times):
    """The frame of the hit when nobody said it: held the longest among the ones far from the resting pose, never the first."""
    away = [0.0] + [_apart(rest, frame) for frame in frames[1:]]
    return max((i for i in range(len(frames)) if away[i] >= .7 * max(away)), key=lambda i: (times[i] if i else 0, i))


def _windup(name, frames, times, hit):
    """Share of the outline that the figure pulls away before the blow, 0 when every earlier frame is already on its way to it."""
    rest, blow, keys = frames[-1], frames[hit], frames[:hit]
    if len(keys) > 1 and times[hit - 1] < max(times[:hit - 1]):
        keys = keys[:-1]  # the short one before the blow is the swing
    far = _apart(rest, blow) * (TOWARD if split_view(name)[1] in FACING else 1)
    return round(max((_apart(rest, key) for key in keys if _apart(key, blow) >= far), default=0.0), 3)


def kind_of(name):
    """The act that the name of a clip states: attack for "sword_slash", None when it says nothing."""
    words = str(name).lower().replace("-", " ").replace("_", " ").split()
    known = act_words()
    return next((known[word] for word in words if word in known), None)


def floats(spec):
    """True when a figure of the spec says that it has no ground to stand on."""
    if isinstance(spec, dict):
        return (spec.get("acting") or {}).get("body") in ("flyer", "floater") or any(map(floats, spec.values()))
    return isinstance(spec, list) and any(map(floats, spec))


def measure(clip):
    """Numbers of one clip: ``name``, ``images``, ``times``, ``loop`` and maybe ``hit``, ``floats`` or the row of its ``ground`` (else the last one)."""
    frames, times = [_pixels(image) for image in clip["images"]], clip["times"]
    if len(frames) < 2 or not all(frames):
        return None
    kind, loop, count = kind_of(clip["name"]), clip.get("loop", True), len(frames)
    pairs = list(zip(frames, frames[1:])) + ([(frames[-1], frames[0])] if loop and count > 2 else [])
    moved = [(one, other) for one, other in pairs if one != other]
    blocks = [_block(one, other) for one, other in moved]
    areas = [len(frame) for frame in frames]
    tall = max(_low(frame) - min(y for _, y in frame) + 1 for frame in frames)
    stands = not clip.get("floats") and max(map(_low, frames)) >= clip.get("ground", clip["images"][0].height) - 2
    found = {"act": kind, "frames": count, "ms": sum(times),
             "barely_moves": round(max(_changed(frames[0], frame) for frame in frames[1:]), 3),
             "moves_as_a_block": round(min(share if dx or dy else 0 for share, dx, dy in blocks), 3) if blocks else 0.0,
             "even_timing": round(max(times) / max(1, min(times)), 2),
             "height": tall, "stands": stands}
    if loop or kind in LOOPS:
        found["volume"] = round((max(areas) - min(areas)) / (sum(areas) / count), 3)
        found["too_many_frames"] = count if tall <= SMALL else 0
        near = 2 if tall <= SMALL else 3  # a limb of a 32x32 figure goes further between two frames
        found["tones_jump"] = round(max((_new_tones(one, other, dx, dy, near) for (one, other), (_, dx, dy) in zip(moved, blocks)), default=0.0), 3)
    if kind == "idle":
        lows = [_low(frame) for frame in frames]
        found["loses_the_ground"] = max(lows) - min(lows) if stands else 0
    if kind in STEPS and count >= 4 and count % 2 == 0:
        half = count // 2
        found["twin_steps"] = round(max(_changed(frames[i], frames[i + half]) for i in range(half)), 3)
    if kind in STRIKES:
        rest = frames[-1]
        hit = clip["hit"] if clip.get("hit") is not None else _blow(rest, frames, times)
        blow = frames[hit]
        smear = next((i for i in range(hit) if _apart(frames[i], blow) < _apart(rest, blow) and i), hit)
        same = [i for i in range(count) if abs(i - hit) <= 2 and _apart(frames[i], blow) < .15]
        found.update({"hit": hit, "timid_blow": round(_apart(rest, blow), 3), "blow_not_held": sum(times[i] for i in same),
                      "slow_windup": sum(times[:min(smear, hit)]), "no_windup": _windup(clip["name"], frames, times, hit)})
    return found


_ADVICE = {
    "barely_moves": ("Nothing visible happens at 1x.", "Move one big part a whole pixel (chest, hands, tail). A blink or a changing tone alone reads as a still."),
    "moves_as_a_block": ("The whole drawing slides as one piece, like a paper cutout.",
                         "Move parts, not the picture: feet stay, chest sinks 1 px, hands follow, plume or tail arrives a frame later. For figures: pixelai act."),
    "even_timing": ("Every frame lasts about the same, so no pose stands out.",
                    "Hold the strong poses and rush the ones between: wind-up 120, smear 40, blow 130, recovery 70-80 ms."),
    "no_windup": ("The blow comes from nowhere: no earlier frame moves away from it far enough to be seen.",
                  "Add one pose that goes the opposite way first, or push the one it has: weapon back, body crouched, weight on the rear foot. One frame is enough."),
    "slow_windup": ("The wind-up takes so long that a player feels the button late.",
                    "Cut it to one held pose under 300 ms. Keep it long only for an enemy that must warn the player."),
    "timid_blow": ("The pose of the blow looks almost like standing still.",
                   "Push the key pose: arm and weapon fully out, body leaning, front foot forward. Judge it as a black shape beside the resting one."),
    "blow_not_held": ("The blow is gone before it is seen.", "Hold the pose of the blow 100-150 ms and make the smear before it the shortest frame."),
    "twin_steps": ("Left and right step are the same picture, so the legs seem to jump instead of walking.",
                   "Make the far leg (and arm) one tone darker in every frame, and let the body turn 1 px with each step."),
    "volume": ("The figure gains and loses pixels while it moves.", "Give back in width what it loses in height, and do not let parts vanish behind each other in one frame."),
    "tones_jump": ("Tones change where nothing moved: the figure flickers.",
                   "Draw every frame with the same palette and the same light, and move clusters with their part. Fewer tones per part flicker less."),
    "loses_the_ground": ("The feet leave the ground while it breathes.", "Keep the last row of the feet still in every frame; only what is above the knees goes down and up."),
    "grows_when_it_turns": ("The figure is not as tall from every side, so it grows or shrinks when it turns.",
                            "Keep the top of the head and the feet on the same rows in every direction. A head from the side is as tall and as wide as from the front."),
    "too_many_frames": ("More frames than this size can tell apart: the loop turns soft and slow.", "Keep 4 to 6 strong poses at 16x16. Speed comes from shorter times, not from more frames."),
}


def critique_clip(clip):
    """Measures of a clip and one entry per failed limit, each with the edit that usually fixes it."""
    found = measure(clip)
    if found is None:
        return None
    once = not clip.get("loop", True)
    applies = {"even_timing": once and found["frames"] >= 3 or found["act"] == "idle" and found["stands"] and found["frames"] >= 4,
               "moves_as_a_block": found["act"] not in ("jump", "defeat", "hurt")}
    issues = []
    for name, (side, limit) in LIMITS.items():
        value = found.get(name)
        if value is None or not applies.get(name, True):
            continue
        if value < limit if side == "min" else value > limit:
            issues.append(_issue(name, clip["name"], value))
    return {"measures": found, "issues": issues}


def _issue(name, clip, value):
    problem, fix = _ADVICE[name]
    return {"measure": name, "clip": clip, "value": value, "limit": LIMITS[name][1], "problem": problem, "fix": fix}


def critique_turn(clips):
    """The first act of a set that is taller in one direction than in another, before anybody moves."""
    acts = {}
    for clip in clips:
        act, view = split_view(clip["name"])
        box = clip["images"][0].getbbox() if view and kind_of(act) in LOOPS else None
        if box:
            acts.setdefault(act, {})[clip["name"]] = box[3] - box[1]
    for sides in acts.values():
        tall, usual = max(sides.values()), sorted(sides.values())[len(sides) // 2]
        gap = round((tall - min(sides.values())) / tall, 3)
        if gap > TURN:
            return [_issue("grows_when_it_turns", max(sides, key=lambda name: abs(sides[name] - usual)), gap)]
    return []


def critique_motion(clips, spec=None):
    """Every issue of an animation, the most frequent kind first: the same fault in five clips is one habit to change."""
    place = {**({"floats": True} if floats(spec) else {}), **({"ground": spec["feet"][1]} if spec and spec.get("feet") else {})}
    results = [result for result in (critique_clip({**clip, **place}) for clip in clips) if result]
    issues = [issue for result in results for issue in result["issues"]] + ([] if place.get("floats") else critique_turn(clips))  # spread wings are low
    often = Counter(issue["measure"] for issue in issues)
    return sorted(issues, key=lambda issue: (-often[issue["measure"]], list(LIMITS).index(issue["measure"])))
