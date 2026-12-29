"""``pixelai act``: idle, walk, attack and the rest of a figure's acts as game-ready files."""

from __future__ import annotations

import argparse
from copy import deepcopy
import json
import math
from pathlib import Path

from PIL import Image

from pixelai import rig_acts
from pixelai.acting import ACTORS, BODIES, acts_in, can, library, read_key
from pixelai.exporter import export_gif
from pixelai.figure_guesses import begin, changes, is_a_set
from pixelai.figure_turn import turning
from pixelai.film import directions, picture
from pixelai.joint_guess import carried_over, guess_bones, guess_joints
from pixelai.motion_review import HOW_TO_LOOK_AROUND, review_motion
from pixelai.pixel_actor import JOINTS

GRID = 16  # cells are multiples of the tile, so characters of different reach line up on a map
ROOM = 160  # nothing a 32x32 figure does reaches further
UNDER = 24  # rows under the ground while a set is measured: on a map a blow toward the viewer passes in front of the feet
STEP = 8  # and those rows come in half tiles, so a cast shares few different cells
REST = 500  # a preview of an act that happens once rests before it repeats
# (drawing, whether it is typed) -> the column of the film that shows it and where it is corrected
GUESSES = {("back", True): ("up", "ops[0].back.rows, typed as they are seen: what it holds on the right of its front is on the left of its back"),
           ("back", False): ("up", "the side of each part: front, back, or none for both"),
           ("profile", True): ("right", "ops[0].profile.rows: one eye with skin on both sides, a nose or a snout that breaks the outline, and what hangs behind"),
           ("profile", False): ("right", "ops[0].profile, the parts seen from the side: one eye, a nose or a snout that breaks the outline, and what hangs behind")}


def figure_in(spec):
    """Position of the one op of a spec that can act."""
    able = (*ACTORS, *rig_acts.RIGS)
    found = [index for index, op in enumerate(spec.get("ops", [])) if isinstance(op, dict) and op.get("op") in able]
    if len(found) != 1:
        raise ValueError(f"pixelai act needs a spec with exactly one figure ({', '.join(able)}) and this one has {len(found)}. "
                         "Start with: pixelai new \"knight\" -o knight/")
    return found[0]


def acts_of(op):
    """Every act the body of a figure can do."""
    if op["op"] in rig_acts.RIGS:
        return list(rig_acts.RIGS[op["op"]])
    return [name for name in library() if can(name, op.get("acting"))]


def asked_of(op, words):
    """The acts that a request names, as this body does them: a slime runs and jumps by walking its own way."""
    able = acts_of(op)
    named = ("walk" if name in ("run", "jump") and name not in able else name for name in acts_in(words))
    return [name for name in dict.fromkeys(named) if name in able]


def basics_of(op):
    """The acts of a set when nobody chooses."""
    return [name for name in acts_of(op) if name in rig_acts.BASICS] if op["op"] in rig_acts.RIGS else acts_of(op)


def knows_its_body(op):
    if op["op"] in rig_acts.RIGS:
        return True
    return bool(op.get("joints")) if op["op"] == "pixel_figure" else all(part.get("bone") for part in op.get("parts", []))


def with_joints(op, body=None):
    """The op with a guess of what is an arm, a leg or a weapon, when it does not say so itself. Returns what was guessed, or None."""
    if body:
        op["acting"] = {**op.get("acting", {}), "body": body}
    said = op.get("acting", {}).get("body")
    if knows_its_body(op):
        return _joints_of_new_pixels(op, said) if op["op"] == "pixel_figure" else None
    if op["op"] == "pixel_figure":
        op["joints"], found = _guessed_joints(op, said)
        letters = set("".join(op["joints"]))
    else:
        bones, found = guess_bones(op["parts"], float(op.get("axis", 16)), op.get("colors"), said)
        for part, bone in zip(op["parts"], bones):
            part.setdefault("bone", bone)
        letters = {part["bone"] for part in op["parts"]}
    acting = {"body": found, **op.get("acting", {})}
    if found == "biped":
        acting.setdefault("attack", "slash" if "W" in letters else "claw")
    acting.setdefault("stance", {"look": 1})
    op["acting"] = acting
    return "The parts of the body were guessed"


def _filled(rows):
    return ["".join("." if letter == "." else "#" for letter in row) for row in rows]


def _guessed_joints(op, body):
    return guess_joints(op["rows"], op.get("map", {}), op.get("burn", ""), op.get("colors"), body)


def _joints_of_new_pixels(op, body):
    """Somebody who changes ``rows`` does not have to type ``joints`` again."""
    if not all(isinstance(row, str) for row in op["joints"]) or _filled(op["rows"]) == _filled(op["joints"]):
        return None
    found = carried_over(op["joints"], op["rows"], _guessed_joints(op, body)[0])
    if not found:
        return None
    op["joints"], new = found
    return f"The part of {new} new pixel{'s' if new > 1 else ''} of ops[0].rows was guessed" if new else None


TINTS = {"H": "#f2b84b", "E": "#1b1824", "M": "#b0405a", "F": "#f7dca0", "P": "#d9803a", "T": "#5a78c8", "L": "#3fae9a", "R": "#57c257", "S": "#8a5ad0", "W": "#e0564a",
         "l": "#2f6f8f", "r": "#7fb0d8", "K": "#8f9fd8", "C": "#a86a42", "A": "#c868b0", "B": "#e89ad0"}


def joints_picture(op, path):
    """The figure painted by parts, with a key, to correct a guess at a glance."""
    from pixelai.animation_review_sheet import _font
    from PIL import ImageDraw

    if op["op"] == "pixel_figure":
        grid = {(x, y): letter for y, row in enumerate(op["joints"]) for x, letter in enumerate(row) if letter != "."}
        wide, tall = len(op["joints"][0]), len(op["joints"])
    else:
        from pixelai.cel_parts import bone_map

        grid, wide, tall = bone_map(op), 32, 32
    image = Image.new("RGB", (wide, tall), "#eceae4")
    for (x, y), letter in grid.items():
        if 0 <= x < wide and 0 <= y < tall:
            image.putpixel((x, y), tuple(int(TINTS[letter][i:i + 2], 16) for i in (1, 3, 5)))
    zoom, used = max(1, 420 // tall), [letter for letter in JOINTS if letter in set(grid.values())]
    out = Image.new("RGB", (wide * zoom + 330, max(tall * zoom, 22 * len(used) + 8)), "#2a2833")
    out.paste(image.resize((wide * zoom, tall * zoom), Image.Resampling.NEAREST), (0, 0))
    draw, font = ImageDraw.Draw(out), _font("DejaVuSans.ttf", 12)
    for row, letter in enumerate(used):
        draw.rectangle((wide * zoom + 10, 6 + 22 * row, wide * zoom + 26, 22 + 22 * row), fill=TINTS[letter])
        draw.text((wide * zoom + 34, 7 + 22 * row), f"{letter}  {JOINTS[letter]}", fill="#f0eee8", font=font)
    out.save(path)
    return path


def _stand(op, width, height, drop=0):
    """Put a rig in the middle of a cell, ``drop`` pixels lower than its own square. Figures find that place by themselves."""
    if op["op"] in rig_acts.RIGS:
        side = rig_acts.native(op)
        op["x"], op["y"] = (width - side) // 2, height - side + drop
    return op


def _reach(spec):
    """What the acts need: columns from the middle of the body, rows above the ground, rows under it, and the empty rows that a rig leaves under its feet."""
    from pixelai.runner import run_frames

    op = deepcopy(spec["ops"][figure_in(spec)])
    rig = op["op"] in rig_acts.RIGS
    room = 3 * rig_acts.native(op) if rig else ROOM
    if not rig:
        op["below"] = UNDER
    alone = {**{key: value for key, value in spec.items() if key not in ("frames", "clips", "durations_ms", "columns")}, "width": room, "height": room, "ops": [_stand(op, room, room)]}
    boxes = [box for box in (picture(frame).getbbox() for frame in run_frames(alone)[0]) if box] or [(0, 0, 1, 1)]
    low = max(box[3] for box in boxes)
    ground = low if rig else room - UNDER
    return max(max(room // 2 - box[0], box[2] - room // 2) for box in boxes), ground - min(box[1] for box in boxes), max(0, low - ground), room - ground if rig else 0


def _directions(op, asked):
    """The directions of a set: the ones asked for, the ones its spec already has, or None for the drawing of one side that a game mirrors."""
    if not asked:
        return op.get("views") or (op["pose"]["view"] if "view" in op.get("pose", {}) else None)
    if list(asked) != ["all"]:
        return list(asked)
    return None if op["op"] in rig_acts.RIGS else list(rig_acts.MAP)  # a rig that is not told where to look already looks everywhere


def acting_spec(spec, acts=None, cell=None, views=None):
    """The same figure with its acts, in the smallest cell (in steps of a tile) that holds every frame.

    The figure keeps its size: only the air around it grows. The body stays in the middle and on
    the ground in all of them, so no act makes the character jump sideways in a game. ``feet`` is
    that place of the cell: the last row, or some rows higher when a blow comes toward the viewer.
    """
    spec = deepcopy(spec)
    op = spec["ops"][figure_in(spec)]
    allowed = acts_of(op)
    acts = basics_of(op) if acts and list(acts) == ["all"] else acts
    wanted = list(dict.fromkeys(acts or op.get("act") and ([op["act"]] if isinstance(op["act"], str) else op["act"]) or basics_of(op)))
    for name in wanted:
        if name not in allowed:
            body = op.get("acting", {}).get("body", "biped")
            who = f"{op['op']} has no act {name!r}" if op["op"] in rig_acts.RIGS else f"A {body} cannot do {name!r} ({BODIES.get(body, '')})"
            raise ValueError(f"{who}. It can: {', '.join(allowed)}")
    op["act"] = wanted if len(wanted) > 1 else wanted[0]
    op["views"] = _directions(op, views)
    if not op["views"]:
        del op["views"]
    if op["op"] in rig_acts.RIGS:
        op.setdefault("shadow", False)  # the map draws it; a painted one is translucent and floats over other sprites
        op.pop("dir", None)
    else:
        turning(op, op.get("views"))
    for key in ("idle", "frame", "pose", "below"):
        op.pop(key, None)
    for key in ("frames", "frame_count", "clips", "durations_ms", "columns"):
        spec.pop(key, None)
    half, tall, deep, under = _reach(spec)
    below, least = STEP * math.ceil(deep / STEP), 2 * GRID
    if below:
        op["below"] = below
    spec["width"], spec["height"] = cell or (max(least, GRID * math.ceil((2 * half + 2) / GRID)), max(least, GRID * math.ceil((tall + below + 1) / GRID)))
    spec["feet"] = [spec["width"] // 2, spec["height"] - below]
    _stand(op, spec["width"], spec["height"], under)
    return spec


def _preview(frames, times, loop, path):
    zoom = max(1, min(8, 192 // max(frames[0].width, frames[0].height)))
    times = list(times)
    if not loop:
        times[-1] += REST
    return export_gif(frames, path, durations_ms=times, scale=zoom)


def _keep_what_was_corrected(path, fresh, source):
    """Somebody may have corrected the set since it was written: its still does not know."""
    from pixelai.cli import _read_spec

    old = _read_spec(str(path))
    lost = changes(old["ops"][figure_in(old)], fresh)
    if lost:
        raise ValueError(f"{path} has corrections of its own that this would erase ({', '.join(lost)}). Go on there: its front is in ops[0] too, "
                         f"and what you did not correct follows it. Run this again on that file. To start again from {source}, delete it first")


def act_set(source, output_dir=None, acts=None, size=None, cell=None, body=None, views=None):
    """Every act of a figure: one sheet with a row per act, its data, Godot frames, a preview per act and the film to judge."""
    from pixelai.cli import _read_spec
    from pixelai.item_library import format_spec
    from pixelai.runner import run_frames_with_spec
    from pixelai.sprite_cli import _run

    warnings = []
    if str(source).lower().endswith(".json"):
        if size:
            raise ValueError("--size is for a new figure: a spec already has its size")
        source, spec = Path(source).resolve(), _read_spec(str(source))
        is_set = is_a_set(spec["ops"][figure_in(spec)])
        directory = Path(output_dir) if output_dir else source.parent if is_set else source.parent / "acts"
        path = directory / "spec.json"
        if path.resolve() == source and not is_set:
            raise ValueError(f"The set would replace the drawing it starts from. Leave -o out: it goes to {source.parent / 'acts'}")
    else:
        if not output_dir:
            raise ValueError("Say where to write: pixelai act \"knight\" -o knight/")
        spec, asked, warnings = figure_from(source, size)
        directory, acts, views = Path(output_dir), acts or asked, views or spec["ops"][0].get("views")
        path = directory / "spec.json"
        if path.exists():
            raise ValueError(f"{path} already exists. Animate that figure with: pixelai act {path}")
    spec = deepcopy(spec)
    figure = spec["ops"][figure_in(spec)]
    guessed = with_joints(figure, body)
    doubts = turning(figure, _directions(figure, views)) if figure["op"] in ACTORS else {}
    if len(spec["ops"]) > 1:
        warnings.append("Only the figure moves: the other ops of the spec stay where they are. Draw what it wears or holds as part of it.")
    spec = acting_spec(spec, acts, cell, views)
    figure = spec["ops"][figure_in(spec)]
    if path.resolve() != source:
        if path.exists():
            _keep_what_was_corrected(path, figure, source)
        begin(figure)
    directory.mkdir(parents=True, exist_ok=True)
    path.write_text(format_spec(spec), encoding="utf-8")
    sheet, data, godot = directory / "sheet.png", directory / "sheet.json", directory / "sheet.tres"
    rendered = _run(["render", str(path), "-o", str(sheet), "--sheet", "--columns", "clips", "--meta", str(data), "--godot", str(godot), "--json"])
    warnings += rendered["warnings"]
    frames, _, effective = run_frames_with_spec(spec)
    reel = directory / "film.png"
    records, issues, films = review_motion(spec, frames, effective, reel)
    for clip in records:
        clip["gif"] = str(_preview([frames[i] for i in clip["frames"]], clip["times"], clip["loop"], directory / f"{clip['name']}.gif").resolve())
    outside = [one for one in warnings if "clipped" in one or "out of canvas" in one]
    if outside and cell:
        least = acting_spec(spec)
        fits = f"{least['width']}x{least['height']}"
        warnings = [one for one in warnings if one not in outside] + [
            f"Some pixels fall outside {cell[0]}x{cell[1]}. The smallest cell that holds these acts is {fits}: use --cell {fits} for the whole cast, or leave it out."]
    result = {"ok": True, "schema_version": 1, "command": "act", "spec": str(path.resolve()), "cell": [spec["width"], spec["height"]], "feet": spec["feet"],
              "sheet": str(sheet.resolve()), "metadata": str(data.resolve()), "godot": str(godot.resolve()), "film": str(reel.resolve()),
              **({"films": films} if films else {}), "acts": records, "critique": issues, "warnings": warnings}
    small = figure["op"] == "pixel_figure"
    fix = f"fix critique[0] ({issues[0]['measure']} in {issues[0]['clip']})" if issues else "judge the black shapes: resting, wind-up and blow must be three different ones"
    look = f"{HOW_TO_LOOK_AROUND} " if films else "Open the film: each row is an act, its bars are times and red is the blow. "
    look += f"Then {fix}. "
    if figure["op"] in rig_acts.RIGS:
        result["next"] = (f"{look}Looks, acts and views are in ops[0] (pixelai guide --op {figure['op']}). For another rhythm write durations_ms in the spec. "
                          f"Then run: pixelai act {path}")
        return result
    result["next"] = (f"{look}The figure keeps its {'16x16' if small else '32x32'} size; the cell is only air for the weapon. "
                      f"To change a pose write it in ops[0].acting.poses (pixelai act --list shows every field) and run: pixelai act {path}")
    if not directions(clip["name"] for clip in records):
        result["next"] += f". On a map seen from above it also looks up and down: pixelai act {path} --views all"
    for drawing, why in doubts.items():
        column, where = GUESSES[drawing, small]
        result["warnings"].append(f"The {drawing} {why}: look at the column {column} of the film and correct {where}.")
    if guessed:
        where = "ops[0].joints" if small else "the bone of each part"
        result["joints"] = str(joints_picture(figure, directory / "joints.png").resolve())
        result["warnings"].append(f"{guessed}: open the joints image and correct {where} where the color is wrong. "
                                  f"Body {figure['acting']['body']!r}: change it with --body ({', '.join(BODIES)}).")
    return result


def figure_from(description, size=None):
    """(spec, acts named in the request, warnings) for a figure the library knows."""
    from pixelai.sprite_cli import living_request

    found = living_request(description, size)
    if not found:
        raise ValueError(f"No figure recipe names {description!r}. `pixelai figures` lists them. For another character draw it first with "
                         f"pixelai new \"{description}\" -o DIR, then run: pixelai act DIR/spec.json")
    spec, acts, ignored = found
    return spec, acts, [f"Not drawn from the request: {', '.join(ignored)}. Edit the spec to show it."] if ignored else []


def catalog():
    from pixelai.acting import POSE

    return {"ok": True, "schema_version": 1, "command": "act",
            "acts": [{"name": name, "words": act["aliases"], "loop": act["loop"], "why": act["why"], "bodies": sorted({read_key(key)[0] for key in act["scores"]}),
                      **({"kinds": sorted({kind for _, kind, _ in map(read_key, act["scores"]) if kind})} if name == "attack" else {})} for name, act in library().items()],
            "bodies": BODIES, "pose_fields": {**POSE, "ms": "how long the pose lasts"},
            "next": "pixelai act \"knight\" -o knight/ writes them all. Change one frame with ops[0].acting.poses, e.g. {\"attack\": {\"0\": {\"ms\": 200}}}."}


def _cell(text):
    parts = text.lower().split("x")
    if len(parts) != 2 or not all(part.isdigit() and int(part) >= 16 for part in parts):
        raise argparse.ArgumentTypeError("write it as WIDTHxHEIGHT, e.g. 48x32")
    return int(parts[0]), int(parts[1])


def register(sub):
    act = sub.add_parser("act", help="Animate a character or enemy: idle, walk, run, jump, attack, hurt and defeat as sheet, GIFs, JSON and Godot frames.",
                         description="Give it words (\"caballero\", \"red mage attacking\") or a spec with a figure. All acts share one cell, one ground "
                                     "and one row each, and carry their own times and the frame where the blow lands.")
    act.add_argument("source", nargs="?", help="A figure in English or Spanish, or the path of its spec.json.")
    act.add_argument("-o", "--output", default=None, help="Directory for the set (default: acts/ next to the spec).")
    act.add_argument("--acts", default=None, metavar="A,B", help=f"Only these: {', '.join(library())}; or all (default: the ones that the request or the spec names, else all).")
    act.add_argument("--size", type=int, choices=(16, 32), default=None, help="Side of the figure, not of the cell (default: 16).")
    act.add_argument("--views", default=None, metavar="A,B", help=f"Directions for a map seen from above: all, or some of {', '.join(rig_acts.MAP)} (down,right,up if the game mirrors the side). "
                     f"A figure looks to one side when you leave this out; animals and people look everywhere, and on isometric tiles to {', '.join(rig_acts.ISO.values())}.")
    act.add_argument("--cell", type=_cell, default=None, metavar="WxH", help="Force one cell for a whole cast, e.g. 48x32 (default: the smallest that fits).")
    act.add_argument("--body", choices=list(BODIES), default=None, help="How a figure of your own moves: " + "; ".join(f"{name}: {text}" for name, text in BODIES.items()) + ".")
    act.add_argument("--list", action="store_true", help="Show the acts, what each one teaches and every field of a pose.")
    act.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run(args: argparse.Namespace) -> int:
        if args.list:
            print(json.dumps(catalog(), ensure_ascii=True))
            return 0
        if not args.source:
            raise ValueError("Say who acts: pixelai act \"knight\" -o knight/ (or --list to see the acts)")
        acts = [name.strip() for name in args.acts.split(",") if name.strip()] if args.acts else None
        views = [name.strip() for name in args.views.split(",") if name.strip()] if args.views else None
        print(json.dumps(act_set(args.source, args.output, acts, args.size, args.cell, args.body, views)))
        return 0

    act.set_defaults(func=run)
