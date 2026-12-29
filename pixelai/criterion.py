"""The plan that comes before a sprite: three silhouettes, one feature, separated values.

Most bad sprites are lost before the first pixel of color: the shape could be
several things, nothing is exaggerated, or all materials share one value. This
module turns those decisions into a file and refuses to call it ready while one
is missing. docs/criterion.md holds the research behind each rule.
"""

from __future__ import annotations

from collections import Counter
from functools import lru_cache
from itertools import combinations
import re
from typing import NamedTuple
import unicodedata

from pixelai.color import parse_color
from pixelai.sizing import MAX_SIZE, SPRITE_SIZES
from pixelai.tone_ramp import to_oklch

MIN_SHARE = 0.3  # of the longest side, for the feature that names the subject
APART = 0.12  # OKLab lightness between two materials before shading
TWINS = 0.85  # overlap from which two thumbnails are the same idea
LOOKALIKE = 0.88  # overlap from which a thumbnail could be another known object
SOLIDS = ("box", "cylinder", "ball", "cone", "wedge", "ring", "slab", "sheet")
GRAY, ONE_HUE = 0.05, 60  # chroma under which a color has no hue, and degrees within which two hues are one family
SPOT = 0.10  # an accent smaller than this may share a value with something else
_VAGUE = set("nice good great beautiful cool detailed realistic professional quality pretty perfect amazing awesome epic high clean standard normal typical "
             "bonito bueno buena genial detallado realista profesional calidad perfecto increible limpio normal tipico".split())

TEMPLATE = {
    "seen_as": "icon | map prop | character | creature | portrait",
    "names_it": {"feature": "", "share": 0.0},
    "mistaken_for": [{"thing": "", "told_apart_by": ""}, {"thing": "", "told_apart_by": ""}],
    "gesture": "",
    "ideas": [{"note": "", "rows": []}, {"note": "", "rows": []}, {"note": "", "rows": []}],
    "chosen": None,
    "why": "",
    "materials": [{"name": "", "color": "#", "share": 0.0}, {"name": "", "color": "#", "share": 0.0}],
    "volumes": [{"part": "", "solid": ""}, {"part": "", "solid": ""}],
    "focal": "",
    "rest": "",
    "left_out": ["", ""],
}

HELP = {
    "seen_as": "Where the player sees it. It fixes the view: icons on the diagonal or 3/4, map props from above in 3/4.",
    "names_it": "The one feature that names the subject, and the share of the longest side you give it (at least 0.3). Make it bigger than in real life.",
    "mistaken_for": "Two real things its black shape could be, and what in the drawing rules each one out. A shape, not a color or a label.",
    "gesture": "What leans, bends, breaks or sticks out. A character: the line from head to feet, the leg that carries the weight and the hand that leaves the body. "
               "A subject that is symmetrical on purpose: say what carries the interest instead.",
    "ideas": "Three black thumbnails, rows of '#' and '.', at most 14 wide and tall. Change the view, the pose or the proportions, not the details.",
    "chosen": "Number of the idea, 1 to 3, picked by looking at plan.png at 1x. The first idea is usually the cliche.",
    "why": "Why that shape names the subject faster than the other two.",
    "materials": "Two or three, with their mid color and share of the sprite. Their values must differ before any shading.",
    "volumes": "The simple solid under each main part: box, cylinder, ball, cone, wedge, ring, slab or sheet. Flat faces take one tone each; round ones change tone across the curve.",
    "focal": "Where the strongest contrast goes. One place.",
    "rest": "The area that stays quiet so the focal point can speak.",
    "left_out": "Two real details you leave out because they do not help to name it at this size.",
}


def plain_words(text) -> set[str]:
    plain = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return set(re.findall(r"[a-z]{3,}", plain))


def blank_plan(subject: str, size: int) -> dict:
    from copy import deepcopy

    from pixelai.item_ideas import idea_in

    idea = idea_in(subject)
    told = {"names_it": f"{HELP['names_it']} What names this one: {idea[1]['tell']}"} if idea else {}
    return {"subject": subject, "size": size, **deepcopy(TEMPLATE), "help": {**HELP, **told}}


def mask_of(rows) -> frozenset:
    """Filled cells, moved to the origin."""
    cells = [(x, y) for y, row in enumerate(rows) for x, key in enumerate(row) if key not in ". "]
    if not cells:
        return frozenset()
    left, top = min(x for x, _ in cells), min(y for _, y in cells)
    return frozenset((x - left, y - top) for x, y in cells)


def _fit(mask, side=14) -> frozenset:
    """The same shape with its longest side at ``side`` and centered, so only proportions are compared."""
    if not mask:
        return mask
    wide, tall = max(x for x, _ in mask) + 1, max(y for _, y in mask) + 1
    scale = side / max(wide, tall)
    w, h = max(1, round(wide * scale)), max(1, round(tall * scale))
    dx, dy = (side - w) // 2, (side - h) // 2
    return frozenset((x + dx, y + dy) for x in range(w) for y in range(h) if (int((x + 0.5) * wide / w), int((y + 0.5) * tall / h)) in mask)


def overlap(one, other) -> float:
    one, other = _fit(one), _fit(other)
    return len(one & other) / len(one | other) if one | other else 0.0


@lru_cache(maxsize=1)
def _known_shapes():
    from pixelai.item_library import recipes

    return tuple((name, frozenset(plain_words(" ".join(recipe["aliases"]))), mask_of(recipe["small"]["rows"]))
                 for name, recipe in recipes().items() if "small" in recipe)


def lookalikes(mask, subject: str) -> list[tuple[str, float]]:
    """Known objects with nearly the same black shape, closest first. The subject itself does not count."""
    words = plain_words(subject)
    found = [(name, round(overlap(mask, shape), 2)) for name, aliases, shape in _known_shapes() if not aliases & words]
    return sorted((one for one in found if one[1] >= LOOKALIKE), key=lambda one: -one[1])[:3]


def said(value) -> bool:
    """A concrete answer: more than one word, and not only praise."""
    words = plain_words(value)
    return len(words) >= 2 and len(words - _VAGUE) >= 2


class Share(NamedTuple):
    """A planned color, how light it looks and how much of the drawing it covers."""

    name: str
    light: float
    chroma: float
    hue: float
    share: float


def read_shares(plan: dict, field: str, stop) -> list[Share]:
    """The colors of a plan that can be read. The others stop it."""
    found = []
    for one in plan.get(field) or []:
        try:
            found.append(Share(str(one["name"]), *to_oklch(parse_color(one["color"])), float(one.get("share", 0))))
        except (KeyError, TypeError, ValueError):
            stop(field, f"Unreadable color: {one!r}. Use name, color as #rrggbb and share.")
    return found


def same_values(colors: list[Share]) -> list[tuple[Share, Share]]:
    """Pairs that melt into one in gray. A spot may share its value with something else."""
    return [(one, other) for one, other in combinations(colors, 2) if abs(one.light - other.light) < APART and min(one.share, other.share) >= SPOT]


def one_hue(colors: list[Share]) -> bool:
    vivid = [one.hue for one in colors if one.chroma > GRAY]
    return all(abs((a - b + 180) % 360 - 180) < ONE_HUE for a, b in combinations(vivid, 2))


def check_plan(plan: dict) -> dict:
    """What still blocks the plan, and what deserves a second look."""
    stops, doubts = [], []

    def stop(field, problem):
        stops.append({"field": field, "problem": problem, "help": HELP.get(field, "")})

    subject = plan.get("subject", "")
    if not plain_words(subject):
        stop("subject", "Say what the sprite is.")
    if plan.get("size") not in SPRITE_SIZES:
        stop("size", f"Sizes are {' and '.join(map(str, SPRITE_SIZES))}; {MAX_SIZE} only when 16 cannot hold the feature.")
    if "|" in str(plan.get("seen_as", "|")) or not plain_words(plan.get("seen_as", "")):
        stop("seen_as", "Pick one use.")
    names = plan.get("names_it") if isinstance(plan.get("names_it"), dict) else {}
    if not plain_words(names.get("feature", "")):
        stop("names_it", "No feature named.")
    elif not isinstance(names.get("share"), (int, float)) or not MIN_SHARE <= names["share"] <= 1:
        stop("names_it", f"The feature gets {names.get('share')} of the longest side. Give it {MIN_SHARE} to 1: a small feature is lost at 1x.")
    others = [one for one in plan.get("mistaken_for") or [] if isinstance(one, dict) and plain_words(one.get("thing", "")) and said(one.get("told_apart_by", ""))]
    if len(others) < 2:
        stop("mistaken_for", "Name two things it could be mistaken for, each with the shape that rules it out.")
    for field in ("gesture", "why", "focal", "rest"):
        if not said(plan.get(field, "")):
            stop(field, "Empty or vague. Name a concrete part, place or movement.")
    if len([one for one in plan.get("left_out") or [] if plain_words(one)]) < 2:
        stop("left_out", "Name two details you leave out.")

    volumes = [one for one in plan.get("volumes") or [] if isinstance(one, dict) and plain_words(one.get("part", "")) and one.get("solid") in SOLIDS]
    if len(volumes) < 2:
        stop("volumes", f"Name two parts and the solid under each, one of {', '.join(SOLIDS)}. Light falls on solids, not on outlines.")

    ideas = [one if isinstance(one, dict) else {} for one in plan.get("ideas") or []]
    shapes = [mask_of(one.get("rows") or []) for one in ideas]
    good = [k for k, shape in enumerate(shapes) if len(shape) >= 20]
    if len(good) < 3:
        stop("ideas", f"{len(good)} of 3 thumbnails drawn (at least 20 filled cells each).")
    for k, shape in enumerate(shapes):
        if shape and max(max(x for x, _ in shape), max(y for _, y in shape)) > 13:
            stop("ideas", f"Idea {k + 1} is larger than 14x14.")
    for a in good:
        for b in good:
            if a < b and overlap(shapes[a], shapes[b]) >= TWINS:
                stop("ideas", f"Ideas {a + 1} and {b + 1} are the same shape ({overlap(shapes[a], shapes[b]):.0%} overlap). Change view, pose or proportions.")
    chosen = plan.get("chosen")
    if chosen not in (1, 2, 3) or chosen - 1 not in good:
        stop("chosen", "Look at plan.png at 1x and pick 1, 2 or 3.")
    else:
        for name, share in lookalikes(shapes[chosen - 1], subject):
            doubts.append({"field": "ideas", "problem": f"The black shape of idea {chosen} is {share:.0%} the {name} of the library. "
                           "Unless the inside tells them apart at 1x, change the shape."})

    materials = read_shares(plan, "materials", stop)
    if not 2 <= len(materials) <= 4:
        stop("materials", "Use two or three materials (four with an accent). One reads as plastic, five as noise.")
    elif not 0.85 <= sum(one.share for one in materials) <= 1.15:
        stop("materials", "The shares must add up to 1.")
    elif max(one.share for one in materials) < 1.4 / len(materials):
        stop("materials", "All materials cover the same area. One must lead, the others support it.")
    for one, other in same_values(materials):
        stop("materials", f"{one.name} and {other.name} have the same value ({one.light:.2f} and {other.light:.2f}). In gray they are one blob: "
             f"move one until they are {APART} apart.")
    if len(materials) >= 2 and len(materials) == len(plan["materials"]) and one_hue(materials):
        doubts.append({"field": "materials", "problem": "Everything is one hue family. Consider a small accent (under 0.1) from the other side of the "
                       "wheel near the focal point, such as a teal grip on brown wood. Leave it out if the subject is one material."})
    return {"ready": not stops, "stops": stops, "doubts": doubts}


# cause: (blocks a sprite, what it looks like, what repairs it)
CAUSES = {
    "unreadable": (True, "The black shape or the 1x view could be something else.", "Redraw the silhouette around the feature that names it. Shading cannot fix it."),
    "proportion": (True, "A part has the wrong size for the subject or for its neighbors.", "Measure against the part next to it and move the outline, not the shading."),
    "view": (True, "Parts are seen from different angles, or the angle is not the one of the set.", "Pick one projection and redraw the parts that disagree."),
    "plastic": (True, "Soft tones over an empty surface, the same highlight on every material.", "Give each material its own order of tones and planes with hard edges."),
    "pillow": (True, "Tones follow the outline like rings and ignore the light.", "Light the upper left planes and leave the lower right dark."),
    "values": (True, "In gray, two parts melt into one or the sprite sinks into the background.", "Move one material lighter or darker before adding tones."),
    "soft": (True, "Neighboring tones are nearly the same, so planes blur into each other.", "Use fewer tones, farther apart, and end a plane with a hard edge."),
    "lights": (True, "Parts are lit from different sides, or a flat face carries a gradient.", "One light, upper left. One tone for each flat face."),
    "noise": (True, "Dots, crumbs or texture that name no part.", "Join them into clusters of three pixels or more, or delete them."),
    "mixed": (True, "Another pixel size, border, light or palette than the rest of the set.", "Redraw it with the options of the set. Never resize."),
    "grid": (True, "The repetition of a tile is visible, or neighbors do not join.", "Break the lines that align across cells and calm the marks that call the eye."),
    "stiff": (False, "Frontal, centered and symmetrical, like clip art.", "Turn, tilt or break one side."),
    "even": (False, "Detail spread evenly, with no focal point and nowhere to rest.", "Remove detail far from the focal point."),
    "cardboard": (False, "Limbs, handles or branches one pixel thick or without volume, like cut paper.", "Make the part thicker than in real life and give it a lit and a shaded side."),
    "jagged": (False, "A step of the outline is longer or shorter than its neighbors.", "Order the step lengths: 1, 1, 2, 3."),
    "banding": (False, "Lines of tone run side by side and end at the same place.", "Offset the ends or drop one tone."),
    "border": (False, "Two pixels thick, broken where it should close, or a line inside that only repeats a change of color.", "Keep one pixel outside and let value separate the inside."),
    "palette": (False, "Near-identical colors, gray shadows, or saturated color everywhere.", "Share tones between materials, shift the hue of shadows and keep one saturated accent."),
    "material": (False, "It is not clear what it is made of.", "Change the order of tones: metal jumps, wood runs along the grain, cloth folds."),
    "grounding": (False, "It floats, or its shadow disagrees with the light.", "Give it a flat base and a short contact shadow."),
    "generic": (False, "Correct and forgettable: any pack has it.", "Add one sign of use or one exaggeration near the focal point."),
}
# The same for what moves.
MOTION_CAUSES = {
    "weak_pose": (True, "As a black shape, the strongest frame of the act could be the resting one.", "Push hips, lean and the acting hand further than feels right, then hold that frame."),
    "weightless": (True, "The body ignores its own weight: no dip when a foot lands, no crouch before a jump or a blow.", "Hips down on contact and up on the passing step. One crouched frame before the effort."),
    "slides": (True, "Feet skate, or the whole drawing moves as one piece.", "Plant one foot in every step and move parts, never the picture."),
    "off_model": (True, "Proportions, colors or parts change between frames.", "Move the same parts. Never redraw the figure for one frame."),
    "flickers": (True, "Tones or pixels of a part that rests change from frame to frame.", "Keep its clusters and move them whole."),
    "timing": (False, "The poses last the same, the blow is gone before it is seen, or the wind-up delays the button.", "Hold the strong poses and rush the rest: 120, 40, 130, 80, 70 ms."),
    "unison": (False, "Everything starts and stops in the same frame.", "Hips lead, head and hands follow, cloth and tail arrive one frame later."),
}

# The same for a whole place: a map, a landscape or a battle ground. These come first, and the ones it shares with a sprite after them.
PLACE_CAUSES = {
    "no_heart": (True, "Nothing calls the eye first, or two things fight for it.", "Give one thing the strongest contrast of the picture and calm its rivals."),
    "scattered": (True, "Things stand alone at even distances, like stickers on a table.", "Make groups: a big thing, a middle one and a small one that overlap. Leave the ground between groups empty."),
    "flat_space": (True, "Everything seems to be at one distance or one height.", "Let tall things hide what is behind them, cast shadows, raise the ground, and take contrast away from what is far."),
    "lost_way": (True, "It is not clear where one walks, or nothing leads to the heart.", "Open a path, a row of lamps or a band of light toward it, and close the rest with trees, water or walls."),
    **{name: CAUSES[name] for name in ("proportion", "view", "values", "lights", "noise", "mixed", "grid")},
    "touching": (False, "Two outlines touch without overlapping, or the border cuts a thing by a few pixels.", "Overlap them clearly or move them apart."),
    "lifeless": (False, "Nobody uses this place: all is new, clean and closed.", "Leave one trace of its story near the heart: an open door, a tool, smoke, footprints."),
    **{name: CAUSES[name] for name in ("even", "palette", "grounding", "generic")},
}


def tally(causes) -> list[str]:
    return [name for name, _ in Counter(causes).most_common()]
