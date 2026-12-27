"""One size rule for every sprite, and the checks that keep a set of sprites at one scale.

Small canvases force clear shapes. The same design at 64px needs far more
drawing than an agent supplies, and the empty surface reads as plastic. So a
sprite is 16x16, or 32x32 when 16 cannot hold what names it. Bigger things
(a boss, a house, a map) are built from pieces on the same pixel grid.
"""

from __future__ import annotations

from statistics import median

from pixelai.canvas import Canvas
from pixelai.color_economy import PACK_COLORS
from pixelai.greenery import ALIASES, SEAMLESS
from pixelai.tone_ramp import to_oklch

SPRITE_SIZES = (16, 32)
DEFAULT_SIZE = 16
MAX_SIZE = 32
RULE = ("Sprites are 16x16, or 32x32 at most. Simplify the design instead of enlarging the canvas, and build bigger "
        "things from pieces of 16 or 32 on one grid.")
# Ops that draw one subject.
SUBJECT_OPS = {"shaded_parts", "cel_parts", "item_rig", "animal_rig", "char_rig", "nature_rig", "tone_rows"}

# name: (words in file names, least and greatest height, where a standing adult is 1)
WORLD = {
    "person": ("person hero heroe player jugador character personaje knight caballero mage mago witch bruja farmer npc", 1.0, 1.0),
    "tree": ("tree arbol oak roble birch abedul palm palmera willow sauce", 1.8, 5), "pine": ("pine pino fir abeto conifer", 1.8, 6),
    "bush": ("bush arbusto shrub", 0.4, 1.0), "rock": ("rock roca stone piedra boulder", 0.2, 1.0),
    "pot": ("pot maceta flowerpot", 0.3, 0.8), "fern": ("fern helecho", 0.3, 0.7), "flowers": ("flowers flores flower flor", 0.15, 0.5),
    "stump": ("stump tocon", 0.2, 0.6), "log": ("log tronco", 0.2, 0.6), "fence": ("fence valla cerca cerco", 0.5, 0.9),
    "barrel": ("barrel barril", 0.5, 0.9), "crate": ("crate caja", 0.4, 0.9), "chest": ("chest cofre", 0.4, 0.8),
    "well": ("well pozo", 1.0, 1.8), "tent": ("tent carpa", 1.0, 2.0), "house": ("house casa cottage cabin", 2.0, 6), "tower": ("tower torre", 3.0, 9),
}
_NAMES = {word: name for name, (words, _, _) in WORLD.items() for word in words.split()}
SLACK = 1.6  # games exaggerate small props so they read; beyond this they look wrong
PAIRS = 12  # look-alikes to report; more than these and the set needs another plan, not a longer list
SMALL_SHARE = 0.65  # length of an icon in its tile, against the middle of the set


def subject_size(spec) -> int:
    """Longest side of the biggest single subject a spec draws, or 0 for tiles, scenes and interfaces."""
    canvas = max(int(spec.get("width", 0)), int(spec.get("height", 0)))
    ops = [op for op in spec.get("ops", []) if isinstance(op, dict)]
    ops += [op for frame in spec.get("frames", []) if isinstance(frame, dict) for op in frame.get("ops", []) if isinstance(op, dict)]
    sides = [0]
    for op in ops:
        kind = op.get("op")
        if kind in SUBJECT_OPS:
            size = op.get("size")
            sides.append(size if isinstance(size, int) else canvas)
        elif kind == "pixel_figure":
            rows = op.get("rows") or [""]
            sides.append(max(len(rows), len(rows[0])) + 2)  # the outline adds a pixel on each side
        elif kind == "face":
            sides.append(max(int(op.get("width", canvas)), int(op.get("height", canvas))))
        elif kind == "greenery" and ALIASES.get(op.get("kind", "tile"), op.get("kind", "tile")) not in SEAMLESS:
            sides.append(max(int(op.get("w", canvas)), int(op.get("h", canvas))))
    return max(sides)


def oversized(spec) -> str | None:
    side = subject_size(spec)
    return f"This spec draws a subject {side}px long. {RULE}" if side > MAX_SIZE else None


def world_name(text: str) -> str | None:
    """The kind of thing a file name or an op kind stands for. The last known word wins: "tree_stump" is a stump."""
    words = "".join(c if c.isalpha() else " " for c in text.lower()).split()
    return next((_NAMES[word] for word in reversed(words) if word in _NAMES), None)


def _rows(canvas: Canvas):
    """Width of the opaque pixels of each occupied row, from top to bottom. Soft ground shadows do not count."""
    rows = []
    for y in range(canvas.height):
        xs = [x for x in range(canvas.width) if canvas.get_pixel(x, y)[3] == 255]
        if xs:
            rows.append(max(xs) - min(xs) + 1)
    return rows


def _pixel_scale(canvas: Canvas) -> int:
    """How many canvas pixels make one drawn pixel. More than 1 means somebody enlarged the sprite."""
    best = 1
    for step in (2, 3, 4, 5, 6, 8):
        if canvas.width % step or canvas.height % step:
            continue
        if all(canvas.get_pixel(x, y) == canvas.get_pixel(x - x % step, y - y % step)
               for y in range(canvas.height) for x in range(canvas.width)):
            best = step
    return best


def _border(canvas: Canvas) -> float:
    """Mean lightness of the border. The lit side is lighter, so the middle value of a thin diagonal item depends on a single pixel."""
    solid = {(k % canvas.width, k // canvas.width): color for k, color in enumerate(canvas.pixels) if color[3] == 255}
    edge = [to_oklch(color)[0] for (x, y), color in solid.items() if not {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)} <= solid.keys()]
    return sum(edge) / len(edge)


def _issue(measure, sprites, problem, fix):
    return {"measure": measure, "sprites": sprites, "problem": problem, "fix": fix}


def _world_issues(things):
    """Things that are out of proportion with each other. ``things`` is a list of (label, name, rows)."""
    issues, known = [], [one for one in things if one[1] and one[2]]
    for label, name, rows in known:
        for other, bigger, tall in known:
            most, least = WORLD[name][2], WORLD[bigger][1]
            if most < least and len(rows) / len(tall) > SLACK * most / least:
                issues.append(_issue("relative_height", [label, other],
                                     f"{label} is {len(rows)}px tall next to {other} at {len(tall)}px: a {name} is much smaller than a {bigger}.",
                                     f"Draw the {name} at most {max(4, int(SLACK * most / least * len(tall)))}px tall, on its own small area of the canvas."))
    trunks = [(min(rows[int(0.75 * len(rows)):-1] or rows), label) for label, name, rows in known if name in ("tree", "pine")]
    if trunks:
        wide, tree = max(trunks)
        for label, name, rows in known:
            cut = median(rows[:max(1, len(rows) // 2)])  # one loose splinter does not make it wide
            if name == "stump" and cut > max(1.35 * wide, wide + 2):
                issues.append(_issue("stump_and_trunk", [label, tree],
                                     f"{label} is {cut:g}px wide and the thickest trunk, in {tree}, is {wide}px: no tree of this set left that stump.",
                                     "Thicken the trunks, narrow the stump, or both, until they match."))
    return issues


def _icon_issues(sprites):
    """What makes an inventory hard to scan: two items that look the same, one that reads as far away, or a palette for each."""
    from pixelai.likeness import confusable

    issues = [_issue("same_look", [one, other], f"{one} and {other} are nearly the same at a glance: the same silhouette with the same colors.",
                     "Give one of them another silhouette first: turn it, change its proportions or enlarge the part that names it. "
                     "Then move its main color away. A new detail inside does not help.")
              for _, one, other in confusable(sprites)[:PAIRS]]
    sides = {label: max(len(rows), max(rows)) / max(canvas.width, canvas.height) for label, canvas in sprites if (rows := _rows(canvas))}
    if len(sides) >= 3:
        middle = median(sides.values())
        small = [label for label, side in sides.items() if side < SMALL_SHARE * middle]
        if small:
            issues.append(_issue("mixed_scale", small, "These fill much less of their tile than the rest, so they read as farther away.",
                                 "Draw them bigger: in an inventory a ring and a sword have the same length."))
    colors = {color for _, canvas in sprites for color in canvas.pixels if color[3] == 255}
    if len(colors) > PACK_COLORS:
        issues.append(_issue("many_colors", [label for label, _ in sprites], f"The set uses {len(colors)} colors, a palette for each sprite.",
                             f"Let the materials share tones: pixelai palette share items/ -o pack/ --colors {PACK_COLORS}"))
    return issues


def set_issues(sprites, world=False):
    """Compare sprites that will be seen together. ``sprites`` is a list of (label, canvas)."""
    from pixelai.critique import measure

    issues = []
    big = [label for label, canvas in sprites if max(canvas.width, canvas.height) > MAX_SIZE]
    if big:
        issues.append(_issue("sprite_size", big, f"Larger than {MAX_SIZE}px.", RULE))
    grown = [label for label, canvas in sprites if _pixel_scale(canvas) > 1]
    if grown:
        issues.append(_issue("mixed_pixels", grown, "These sprites were enlarged, so their pixels are bigger than the rest.",
                             "Use the native file, and let the game scale everything by the same whole number."))
    sizes = sorted({(canvas.width, canvas.height) for _, canvas in sprites})
    if not world and len(sizes) > 1:
        usual = max(sizes, key=lambda size: sum((c.width, c.height) == size for _, c in sprites))
        issues.append(_issue("mixed_canvas", [label for label, c in sprites if (c.width, c.height) != usual],
                             f"Most sprites are {usual[0]}x{usual[1]} and these are not.", "Redraw them at the size of the set. Do not resize the image."))
    found = [(label, {**one, "outline": _border(canvas)}) for label, canvas, one in ((label, canvas, measure(canvas)) for label, canvas in sprites) if one]
    if len(found) >= 3:
        for name, gap, problem, fix in (
                ("outline", lambda value, middle: abs(value - middle) > 0.12, "The border does not match the rest of the set.",
                 "Render every sprite with the same outline option."),
                ("tones", lambda value, middle: value > 2 * middle + 2, "Much more color detail than the rest of the set.",
                 "Use the same number of tones per material in every sprite. A coin needs fewer than a house, and that is fine.")):
            middle = median(one[name] for _, one in found)
            odd = [label for label, one in found if gap(one[name], middle)]
            if odd:
                issues.append(_issue(f"mixed_{name}", odd, problem, fix))
    return issues + (_world_issues([(label, world_name(label), _rows(canvas)) for label, canvas in sprites]) if world else _icon_issues(sprites))


def scene_issues(spec):
    """Proportions between the props that one scene spec places, each measured as it is drawn."""
    from pixelai.runner import run_frames
    from pixelai.scenery import KINDS

    seen, things = set(), []
    for op in spec.get("ops", []):
        if not isinstance(op, dict) or op.get("op") not in ("scenery", "greenery"):
            continue
        kind = str(op.get("kind", "tree"))
        native = KINDS[kind][0] if op["op"] == "scenery" and kind in KINDS else (0, 0)
        w, h = int(op.get("w", native[0])), int(op.get("h", native[1]))
        if not w or not h or (kind, w, h) in seen or not world_name(kind):
            continue
        seen.add((kind, w, h))
        alone = {**{key: spec[key] for key in ("palette", "colors") if key in spec}, "width": w, "height": h, "style": "lineless", "auto_pad": False,
                 "ops": [{**op, "x": 0, "y": 0}]}
        things.append((f"{kind} {w}x{h}", world_name(kind), _rows(run_frames(alone)[0][0])))
    return _world_issues(things)
