"""The plan that comes before a place: three sketches of masses, one heart, a way to it and a light.

A map or a landscape is lost earlier than a sprite. When every prop is good and the picture still says nothing, nobody
decided what the eye must see first. Artists decide it with thumbnails in two or three values, long before any detail.
This module turns that into a file and refuses to call it ready while a decision is missing. docs/composition.md holds
the sources. The limits come from our finished places seen as such a sketch: one value covers 40 to 77% of each, and at
most 7% of the cells stand alone.
"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from itertools import combinations
from typing import Any

from PIL import Image, ImageDraw

from pixelai.criterion import APART, one_hue, plain_words, read_shares, said, same_values
from pixelai.mood import MOODS

MASSES = {"#": 46, "+": 128, ".": 222}  # letter of a sketch and its gray: dark, middle, light
WIDE, TALL = (12, 24), (8, 16)  # cells of a sketch
RULING = 0.40  # share of the picture that one value must cover
PRESENT = 0.02  # a value under this share is not there
CRUMBS = 0.10  # cells that touch none of their value
ALIKE = 0.80  # equal cells from which two sketches are one idea
MARGIN = 2  # cells beside the border where the heart gets lost
ACCENT = 0.20  # the color that calls the eye covers this much at most

TEMPLATE = {
    "view": "map | side",
    "story": "",
    "heart": {"what": "", "cell": [0, 0]},
    "way_in": "",
    "ideas": [{"note": "", "rows": []}, {"note": "", "rows": []}, {"note": "", "rows": []}],
    "chosen": None,
    "why": "",
    "light": {"hour": "", "because": ""},
    "colors": [{"name": "", "color": "#", "share": 0.0}, {"name": "", "color": "#", "share": 0.0}, {"name": "", "color": "#", "share": 0.0}],
    "quiet": "",
    "only_here": "",
    "left_out": ["", ""],
}

HELP = {
    "view": "map (seen from above) or side (a landscape or a battle ground).",
    "story": "Who uses this place, and the trace they left in it. The player reads it in things: nets drying beside a boat, a cart with a broken wheel.",
    "heart": "The one thing that the eye must see first, and its [column, row] in the chosen sketch, counted from 0.",
    "way_in": "From which side one arrives, and what leads to the heart: a path, a row of lamps, a band of light, a gap between the trees.",
    "ideas": "Three sketches of masses, seen with the eyes half closed: rows of '#' (dark), '+' (middle) and '.' (light), 12 to 24 wide and 8 to 16 tall. "
             "A map of 20x12 cells takes one letter for each cell. Move the big masses, not the props.",
    "chosen": "Number of the sketch, 1 to 3, picked by looking at the small views of plan.png.",
    "why": "Why the eye goes to the heart faster in that one.",
    "light": f"The hour or the weather ({', '.join(MOODS)}), and why it belongs to this story.",
    "colors": "The color that rules, the second one and the accent, with their shares. Their values must differ. The accent goes where the player must look.",
    "quiet": "The part where nothing happens, at least a third. Say where it is.",
    "only_here": "What a player would remember of this place and of no other.",
    "left_out": "Two things that everybody would put here and you leave out.",
}


def blank_place_plan(subject: str) -> dict[str, Any]:
    return {"kind": "place", "subject": subject, **deepcopy(TEMPLATE), "help": HELP}


def is_place(plan: dict[str, Any]) -> bool:
    return plan.get("kind") == "place"


def _lone(rows: list[str]) -> float:
    """Share of the cells that touch none of their value: crumbs, not masses."""
    cells = {(x, y): mark for y, row in enumerate(rows) for x, mark in enumerate(row)}
    alone = [spot for spot, mark in cells.items() if mark not in {cells.get((spot[0] + dx, spot[1] + dy)) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))}]
    return len(alone) / len(cells)


def _ruling(rows: list[str]) -> tuple[str, float]:
    mark, count = Counter("".join(rows)).most_common(1)[0]
    return mark, count / len("".join(rows))


def weakness(rows: Any) -> str | None:
    """What keeps some rows from being a sketch of masses."""
    if not isinstance(rows, list) or not rows or not all(isinstance(row, str) for row in rows):
        return "is empty"
    if len({len(row) for row in rows}) > 1 or not WIDE[0] <= len(rows[0]) <= WIDE[1] or not TALL[0] <= len(rows) <= TALL[1]:
        return f"needs {TALL[0]} to {TALL[1]} rows of the same length, {WIDE[0]} to {WIDE[1]} cells"
    text = "".join(rows)
    if set(text) - set(MASSES):
        return f"uses other letters than {' '.join(MASSES)}"
    missing = [mark for mark in MASSES if text.count(mark) < PRESENT * len(text)]
    if missing:
        return f"has almost no '{missing[0]}'. It takes three values: a dark, a middle and a light"
    mark, share = _ruling(rows)
    if share < RULING:
        return f"has no value in charge: '{mark}' covers the most, {share:.0%}. Give one at least {RULING:.0%}"
    if _lone(rows) > CRUMBS:
        return f"is made of crumbs: {_lone(rows):.0%} of its cells touch none of their value. Join them in masses"
    return None


def likeness(one: list[str], other: list[str], side: tuple[int, int] = (16, 9)) -> float:
    """Share of equal cells, with both sketches at one size."""
    def at(rows, x, y):
        return rows[int((y + 0.5) * len(rows) / side[1])][int((x + 0.5) * len(rows[0]) / side[0])]
    return sum(at(one, x, y) == at(other, x, y) for y in range(side[1]) for x in range(side[0])) / (side[0] * side[1])


def _heart_problem(heart: Any, rows: list[str] | None) -> str | None:
    """What is wrong with the heart, in the chosen sketch if there is one."""
    cell = heart.get("cell") if isinstance(heart, dict) else None
    if not isinstance(heart, dict) or not plain_words(heart.get("what", "")):
        return "Nothing is the heart yet. A place where everything matters has no center."
    if not (isinstance(cell, list) and len(cell) == 2 and all(type(value) is int for value in cell)):
        return "Give its cell as [column, row]."
    if not rows:
        return None
    x, y = cell
    if not (MARGIN <= x < len(rows[0]) - MARGIN and MARGIN - 1 <= y < len(rows) - MARGIN + 1):
        return f"[{x}, {y}] is at the border of the sketch, where the eye leaves the picture. Bring it inside."
    mark, _ = _ruling(rows)
    if rows[y][x] == mark:
        return f"The heart has the value that rules the picture ('{mark}'), so it melts into it. Put it on another value, or move it."
    return None


def check_place_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """What still blocks the plan of a place, and what deserves a second look."""
    stops: list[dict[str, str]] = []
    doubts: list[dict[str, str]] = []

    def stop(field, problem):
        stops.append({"field": field, "problem": problem, "help": HELP.get(field, "")})

    if not plain_words(plan.get("subject", "")):
        stop("subject", "Say what the place is.")
    if plan.get("view") not in ("map", "side"):
        stop("view", "Pick one: map or side.")
    for field in ("story", "way_in", "why", "quiet", "only_here"):
        if not said(plan.get(field, "")):
            stop(field, "Empty or vague. Name a concrete thing and where it is.")
    if len([one for one in plan.get("left_out") or [] if plain_words(one)]) < 2:
        stop("left_out", "Name two things you leave out.")

    sketches = [one.get("rows") if isinstance(one, dict) else None for one in plan.get("ideas") or []]
    weak = [weakness(rows) for rows in sketches]
    for number, problem in enumerate(weak, 1):
        if problem:
            stop("ideas", f"Sketch {number} {problem}.")
    good = [k for k, problem in enumerate(weak) if problem is None]
    if len(sketches) < 3:
        stop("ideas", f"{len(sketches)} of 3 sketches.")
    for a, b in combinations(good, 2):
        if likeness(sketches[a], sketches[b]) >= ALIKE:
            stop("ideas", f"Sketches {a + 1} and {b + 1} are the same idea ({likeness(sketches[a], sketches[b]):.0%} equal). Move the masses, the horizon or the point of view.")
    chosen, heart = plan.get("chosen"), plan.get("heart")
    rows = sketches[chosen - 1] if type(chosen) is int and chosen - 1 in good else None
    if not rows:
        stop("chosen", "Look at the small views of plan.png and pick 1, 2 or 3.")
    problem = _heart_problem(heart, rows)
    if problem:
        stop("heart", problem)
    elif rows and abs(heart["cell"][0] + 0.5 - len(rows[0]) / 2) <= 1 and abs(heart["cell"][1] + 0.5 - len(rows) / 2) <= 1:
        doubts.append({"field": "heart", "problem": "The heart is in the exact middle, like a target. Move it toward a third, unless the place is symmetrical on purpose."})

    light = plan.get("light") if isinstance(plan.get("light"), dict) else {}
    if light.get("hour") not in MOODS:
        stop("light", f"The hour is one of {', '.join(MOODS)}.")
    elif not said(light.get("because", "")):
        stop("light", "Say why this hour belongs to the story.")

    colors = read_shares(plan, "colors", stop)
    if not 3 <= len(colors) <= 5:
        stop("colors", "Name three colors: the one that rules, the second one and the accent (five at most).")
    elif not 0.85 <= sum(one.share for one in colors) <= 1.15:
        stop("colors", "The shares must add up to 1.")
    elif max(one.share for one in colors) < RULING:
        stop("colors", f"No color rules. Give one at least {RULING:.0%} of the picture.")
    elif min(one.share for one in colors) > ACCENT:
        stop("colors", f"No accent: the smallest color covers {min(one.share for one in colors):.0%}. Keep one under {ACCENT:.0%} for what the player must see.")
    for one, other in same_values(colors):
        stop("colors", f"{one.name} and {other.name} have the same value ({one.light:.2f} and {other.light:.2f}). In gray they are one ground: move one until they are {APART} apart.")
    if len(colors) >= 3 and one_hue(colors):
        doubts.append({"field": "colors", "problem": "Everything is one hue family. An accent from the other side of the wheel makes the heart visible from afar."})
    return {"ready": not stops, "stops": stops, "doubts": doubts}


def sketch(rows: list[str], cell: int, heart: list[int] | None = None) -> Image.Image:
    """A sketch in gray, with a ring around the heart."""
    small = Image.new("L", (len(rows[0]), len(rows)))
    small.putdata([MASSES[mark] for row in rows for mark in row])
    view = small.resize((small.width * cell, small.height * cell), Image.Resampling.NEAREST).convert("RGBA")
    if heart:
        x, y = heart[0] * cell, heart[1] * cell
        ImageDraw.Draw(view).ellipse((x - 3, y - 3, x + cell + 2, y + cell + 2), outline="#ff5d73", width=2)
    return view


def plan_rows(plan: dict[str, Any]) -> list[tuple[str, Image.Image]]:
    """The sketches as they read from afar and enlarged, one row for each."""
    rows = []
    for number, idea in enumerate(plan.get("ideas") or [], 1):
        cells = idea.get("rows") if isinstance(idea, dict) else None
        if weakness(cells) and (not isinstance(cells, list) or not cells or not all(isinstance(row, str) and row and not set(row) - set(MASSES) for row in cells)
                                or len({len(row) for row in cells}) > 1):
            continue
        mine = number == plan.get("chosen") and not _heart_problem(plan.get("heart"), cells)
        far, near = sketch(cells, 3), sketch(cells, 14, plan["heart"]["cell"] if mine else None)
        row = Image.new("RGBA", (far.width + 12 + near.width, near.height), "#3a3b42")
        row.alpha_composite(far, (0, 0))
        row.alpha_composite(near, (far.width + 12, 0))
        rows.append((str(number), row))
    return rows
