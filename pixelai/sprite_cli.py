"""``pixelai new`` and ``pixelai check``: one way to start a sprite and one way to look at it."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import re

from PIL import Image

from pixelai import rig_acts
from pixelai.acting import act_words, acts_in, expand
from pixelai.acting_cli import acting_spec, asked_of
from pixelai.character_request import FACE_SIZES, FARM, FIGURE_WORDS, PEOPLE, PORTRAIT_WORDS, SPECIES, TURNING, animal_spec, face_spec, figure_spec, figures_by_word
from pixelai import effect_library, picture_critique
from pixelai.figure_turn import seen_from
from pixelai.film import fits
from pixelai.greenery import ALIASES, SEAMLESS
from pixelai.greenery_request import WORDS as GREENERY_WORDS, greenery_spec
from pixelai.item_library import MATERIAL_SAMPLES, SMALL, blank_spec, format_spec, item_spec, material_spec, names_by_word, recipe_at, recipes
from pixelai.item_elements import MOVING, charge_in, enchant_item
from pixelai.item_parts import paint_parts, read_parts
from pixelai.mood import split_mood
from pixelai.motion_review import HOW_TO_LOOK, HOW_TO_LOOK_AROUND, NOT_APPROVED, critique_still, moves_a_body, review_motion, still_issues, title_of
from pixelai.palette_files import FORMATS
from pixelai.palettes import palette_for, palette_in, resolve_palette
from pixelai.scene_review import with_picture
from pixelai.schema import OP_SPECS
from pixelai.world_request import SHARED_PROPS, is_map_prop, landscape_in, pair_in, route_of, world_spec
from pixelai.sizing import DEFAULT_SIZE, MAX_SIZE, RULE, SPRITE_SIZES, oversized, scene_issues, set_issues
from pixelai.subject import ARTICLES, JOINERS, ONE_OF, PRESENTING, read_subject, words_of
from pixelai.tone_ramp import LIGHTS, OUTLINE_MODES
from pixelai.view_request import views_in

ANIMALS = FARM  # word -> species of animal_rig, which draws and moves it
NAMES = "cozy24"  # the palette that gives names to colors in every recipe


def _original_spec(description, size, palette):
    return {"width": size, "height": size, "fresh": True, "style": "lineless", "auto_pad": False,
            "palette": palette,
            "creation": {"subject": description, "appearance": "solid",
                         "lighting": "directional", "grounded": False},
            "ops": []}


def _run(argv):
    """Run another pixelai command in-process and return its parsed JSON result."""
    from pixelai.cli import build_parser
    from pixelai.cli_discovery import run_command

    args = build_parser().parse_args(argv)
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        run_command(args)
    return json.loads(out.getvalue())


def _outline_sheet(spec_path, path, zoom=6):
    """Neutral, warm, cool and ink borders on light, middle and dark backgrounds."""
    from pixelai.cli import _read_spec
    from pixelai.runner import run_frames

    tones = [tone for tone in OUTLINE_MODES if tone != "classic"]
    images = []
    for tone in tones:
        frame = run_frames({**_read_spec(str(spec_path)), "style": "ext_outline", "outline": tone})[0][0]
        image = Image.new("RGBA", (frame.width, frame.height))
        image.putdata(frame.pixels)
        images.append(image)
    width, height = images[0].width + 4, images[0].height + 4
    sheet = Image.new("RGBA", (width * len(tones), height * 3))
    for row, background in enumerate(("#eceae4", "#7a7f78", "#2a2833")):
        for column, image in enumerate(images):
            tile = Image.new("RGBA", (width, height), background)
            tile.alpha_composite(image, (2, 2))
            sheet.paste(tile, (column * width, row * height))
    sheet.resize((sheet.width * zoom, sheet.height * zoom), Image.Resampling.NEAREST).save(path)
    return tones


def _tiled_sheet(spec_path, sprite, path):
    """Repeat a seamless tile 3 times each way it closes, so a seam cannot hide."""
    from pixelai.cli import _read_spec

    ops = _read_spec(str(spec_path)).get("ops", [])
    kinds = [op.get("kind", "") for op in ops if op.get("op") == "greenery" or (op.get("op") == "terrain" and len(ops) == 1)]
    path.unlink(missing_ok=True)
    if len(kinds) != 1 or ALIASES.get(kinds[0], kinds[0]) not in SEAMLESS:
        return False
    with Image.open(sprite) as image:
        tile = image.convert("RGBA")
    rows = 3 if ALIASES.get(kinds[0], kinds[0]) == "tile" else 1
    sheet = Image.new("RGBA", (tile.width * 3, tile.height * rows))
    for row in range(rows):
        for column in range(3):
            sheet.paste(tile, (column * tile.width, row * tile.height))
    zoom = max(1, 384 // sheet.width)
    sheet.resize((sheet.width * zoom, sheet.height * zoom), Image.Resampling.NEAREST).save(path)
    return True


def _critique_image(path):
    """Measured art critique of one PNG, a sprite on transparency or a whole picture; None for tiles and very small drawings."""
    from pixelai.inspect_tool import load_png_as_canvas

    return critique_still(load_png_as_canvas(path))


def _bare(spec, canvas, animated):
    """The one drawing to judge, or None for an animation. Under fx it is the item alone: flames, sparks and a shine are not planes or borders of it."""
    from pixelai.runner import run_frames

    if spec.get("fx") and not spec.get("frames"):
        frames = run_frames({key: value for key, value in spec.items() if key not in ("fx", "frame_count", "fps", "durations_ms", "clips")})[0]
        return frames[0] if len(frames) == 1 else None
    return None if animated else canvas


def _review_scale(validation, rendered):
    """Scenes are large already: zoom them less, and show three moments of a loop instead of every frame."""
    area, frames = rendered["width"] * rendered["height"], validation["frame_count"]
    if area <= 160 * 160:
        return []
    picked = sorted({0, frames // 3, 2 * frames // 3})
    return ["--zoom", "2", *(part for frame in picked for part in ("--frame", str(frame)))]


def _with_film(result, spec, path):
    """An effect is judged over time: add its strip of film and what the timing says."""
    from pixelai.animation_contract import durations_ms
    from pixelai.effect_review import review
    from pixelai.runner import run_frames

    frames, _ = run_frames(spec)
    seen = review(spec, frames, durations_ms(len(frames), int(spec.get("fps", 8)), spec.get("durations_ms")), path)
    issues = seen["critique"] + result.get("critique", [])
    todo = f"fix critique[0] ({issues[0]['measure']}) and run check again" if issues else (
        "name it from the third drawing alone, then ask of each drawing if it would stand as a still. Change one mark at a time")
    return {**result, "film": seen["film"], "critique": issues,
            "next": f"Open the film: every drawing in order with its millisecond, on night, grass and paper. Then {todo}."}


def check_sprite(spec_path, output_dir=None, compare_outlines=False, allow_large=False):
    """Validate, render and build the review sheet for one spec."""
    from pixelai.cli import _read_spec
    from pixelai.inspect_tool import load_png_as_canvas
    from pixelai.runner import run_frames_with_spec

    spec_path = Path(spec_path)
    spec = _read_spec(str(spec_path))
    placed = any(isinstance(op, dict) and op.get("op") in ("terrain", "backdrop", "landscape") for op in spec.get("ops", []))
    large = None if allow_large else oversized(spec)
    if large and not placed:
        raise ValueError(f"{large} Set width, height and size to {MAX_SIZE} or less (parts keep their coordinates). "
                         "Only if the user asked for a bigger sprite in so many words: --allow-large.")
    directory = Path(output_dir) if output_dir else spec_path.resolve().parent
    validation = _run(["validate", str(spec_path), "--json"])
    animated = validation["frame_count"] > 1
    sprite = directory / ("sprite.gif" if animated else "sprite.png")
    review, reel = directory / "review.png", directory / "film.png"
    directory.mkdir(parents=True, exist_ok=True)
    rendered = _run(["render", str(spec_path), "-o", str(sprite), "--json"])
    review.unlink(missing_ok=True)
    title, first = title_of(spec_path), load_png_as_canvas(sprite)
    place = placed and picture_critique.is_picture(first)  # a map or a landscape has its own sheet, whoever walks on it
    films, names = {}, expand(spec).get("clips") or ()
    moving = not place and moves_a_body(spec, title) and fits(rendered["width"], rendered["height"], rendered["frame_count"], names)
    if moving:
        frames, _, effective = run_frames_with_spec(spec)
        clips, issues, films = review_motion(spec, frames, effective, reel, title)
        review = reel
    else:
        _run(["workflow", "preview", str(spec_path), "-o", str(review), "--json", *_review_scale(validation, rendered)])
        bare = None if place else _bare(spec, first, animated)
        issues = still_issues(bare, spec) if bare else None
    warnings = list(rendered["warnings"])
    with Image.open(sprite) as image:
        if image.convert("RGBA").getbbox() is None:
            warnings.append("The sprite is empty: add drawing ops to the spec.")
    if any(op in (OP_SPECS["pixel_figure"]["example"], OP_SPECS["cel_parts"]["example"]) for op in spec.get("ops", [])):
        warnings.append("This is still the plain starting body: rewrite its rows or parts until the silhouette names the subject.")
    result = {
        "ok": True, "schema_version": 1, "command": "check",
        "sprite": str(sprite.resolve()), "review": str(review.resolve()),
        "width": rendered["width"], "height": rendered["height"],
        "frame_count": rendered["frame_count"], "warnings": warnings,
        "next": "Open the review image and judge it at native size: name the subject without its title, then find the "
                f"flattest and the emptiest area. {NOT_APPROVED}",
    }
    if moving:
        result.update(film=str(reel.resolve()), **({"films": films} if films else {}), clips=clips, next=f"{HOW_TO_LOOK_AROUND} {NOT_APPROVED}" if films else HOW_TO_LOOK)
    scale = ([{"measure": "sprite_size", "problem": large, "fix": "Shrink the big props and set the ground to 16px tiles."}] if large else []) + scene_issues(spec)
    if scale or issues is not None:
        result["critique"] = scale + (issues or [])
    if result.get("critique"):
        result["next"] = (f"Open the {'film' if moving else 'review image'}, then fix critique[0] ({result['critique'][0]['measure']}) in the spec and "
                          "run check again. Keep an issue only if the subject really is that plain or that noisy.")
    if any(isinstance(op, dict) and op.get("op") == "effect" for op in spec.get("ops", [])) and animated and not moving:
        result = _with_film(result, spec, reel)
    if place:
        result = with_picture(result, spec)
    grip = next((item["grip"] for item in (rendered.get("attachments") or [[]])[0]
                 if item.get("type") == "item" and "grip" in item), None)
    if grip:
        result["grip"] = grip
    if not animated and _tiled_sheet(spec_path, sprite, directory / "tiled.png"):
        result["tiled"] = str((directory / "tiled.png").resolve())
    if compare_outlines:
        path = directory / "outlines.png"
        result["outlines"] = {"image": str(path.resolve()), "columns": _outline_sheet(spec_path, path)}
    return result


def _about(description, known):
    """What a request is about, whatever it does and wherever it looks: the knight of "caballero atacando", the hen of "brown hen walking left"."""
    busy = (rig_acts.WORDS | set(act_words())) - set(known)
    return read_subject(" ".join(word for word in words_of(description) if word not in busy), known)


def _things():
    """word -> what draws it, for everything that is not a figure."""
    return {**ANIMALS, **names_by_word(), **{plant: plant for plant in GREENERY_WORDS}}


def _character(words, subject):
    """("face", None), ("figure", recipe) or None. "Portrait" anywhere wins; "enemy" picks the figure over an item of the same name."""
    if PORTRAIT_WORDS & set(words):
        return "face", None
    known = figures_by_word()
    head = subject if subject in known else None
    if head is None and (FIGURE_WORDS | set(act_words())) & set(words):  # "enemigo lobo oscuro", "slime enemy", "caballero golpe de espada"
        head = next((word for word in words if word in known), None)
    if head is None or any(word in SPECIES and known.get(word) != known[head] for word in words):
        return None
    return "figure", known[head]


def _telling(words):
    """The words of a request that say something about its subject."""
    return [word for word in words if word not in ARTICLES | JOINERS | PRESENTING]


def _looking(said, known):
    """(directions, rest of the words) of a request about a character. The words of any other request stay whole: an arrow that points left is another arrow."""
    views, rest = views_in(said)
    return (views, rest) if views and _character(rest, _about(" ".join(rest), known).name) else ([], said)


def living_request(description, size=None):
    """(spec, acts it names, words not drawn) when a figure recipe or a farm animal is the subject, else None."""
    description, asked = size_in(description)
    known = {**figures_by_word(), **_things()}
    views, said = _looking(words_of(description), known)
    subject = _about(" ".join(said), known)
    found, animal, words = _character(said, subject.name), subject.name if subject.name in ANIMALS else None, _telling(said)
    if found and found[0] == "figure":
        spec, ignored = figure_spec(found[1], words, size or asked or 16)
        if views:
            spec["ops"][0]["views"] = views
        return spec, asked_of(spec["ops"][0], words), ignored
    if animal and not found:
        if size or asked:
            raise ValueError(f"Farm animals have one size: {animal!r} is drawn in a cell of 24 or 32 pixels. Leave the size out")
        spec, acts, views, ignored = animal_spec(ANIMALS[animal], words)
        if views:
            spec["ops"][0]["views"] = views
        return spec, acts, ignored
    return None


BRIEF = {
    "guide": "pixelai knowledge get art-direction",
    "decide_first": [
        "The one feature that names the subject at 1x.",
        "The view: objects with corners in 3/4 from above, long objects at 45 degrees, creatures turned 3/4.",
        "Two or three materials with clearly different values.",
        "One sign of use or life near the focal point: a chip, a leaf, a drip, a loose strap.",
    ],
    "build_with": {
        "corners (book, crate, ingot, radio)": {"id": "box", "shape": "prism", "points": [[3, 12], [20, 14], [20, 29], [3, 26]],
                                                 "depth": [8, -7], "color": "main", "material": "wood"},
        "round and long (can, jar, barrel, tower)": {"id": "can", "shape": "drum", "foot": [15, 28], "top": [15, 10], "r": 9, "color": "main", "material": "metal"},
        "volume (fruit, body, sack, rock)": {"id": "body", "shape": "polygon", "points": [[6, 20], [9, 10], [18, 6], [26, 13], [27, 23], [19, 29], [9, 28]],
                                              "smooth": True, "color": "main", "form": "round", "material": "leather"},
        "long (blade, wand, handle)": {"shape": "stroke", "points": [[16, 4], [16, 28]], "width": 3, "color": "main", "form": "cylinder", "material": "wood"},
        "mark on a part (seam, fold, dent)": {"shape": "stroke", "points": [[8, 14], [10, 19], [9, 24]], "width": 1.2, "tone": -1, "on": "body"},
    },
    "passes": ["2 to 4 big parts, check, judge only the Shape view", "colors, form, material or texture",
               "seams, fittings and folds of the real object", "one accent and at most two glints", "fix the critique entries"],
}


SMALL_BRIEF = {
    "guide": "pixelai knowledge get small-items",
    "decide_first": [
        "The one feature that names the subject at 1x. Make it bigger than in real life and drop the rest.",
        "The outline as a black shape: long objects run from bottom left to top right, boxes and books face front.",
        "Two or three materials with clearly different values, one color of ops[0].colors each.",
    ],
    "letters": "Per color, dark to light: 1st 12345, 2nd abcde, 3rd vwxyz, 4th ABCDE. '.' is empty, '#' is ink. At most 14x14.",
    "example": {"colors": {"skin": "#cf2a34", "leaf": "#5c9e34", "stem": "#6e422c"}, "rows": [
        "......w.dd..", ".....w.ddcb.", ".....wdccb..", "..443w3333..", ".4554w33332.", "455443333332", "455443333332",
        "444433333332", "444333333322", ".4333333322.", ".3333333222.", "..33322222..", "...222.22..."]},
    "passes": ["fill the whole shape with the third letter of each color, check, judge only the outline",
               "light on the upper left, shadow on the lower right, in patches", "one to three glints and one accent"],
}


def size_in(description):
    """Take "16x16" or "32 px" out of a request. Returns the remaining words and the size, or None."""
    found = re.search(r"\b(\d+)\s*[x\u00d7]\s*(\d+)(?:\s*(?:px|pixels?|p[i\u00ed]xel(?:es)?))?\b|\b(\d+)\s*(?:px|pixels?|p[i\u00ed]xel(?:es)?)\b", description, re.IGNORECASE)
    if not found:
        return description, None
    size = max(int(side) for side in found.groups() if side)
    rest = " ".join((description[:found.start()] + " " + description[found.end():]).split())
    return re.sub(r"\s+(?:a|at|de|of|en|in)$", "", rest), size


def _new_effect(request, spec_path, size, palette=None):
    """An explosion, a flame, a spell: a timeline of marks instead of an object with light and outline."""
    if size not in SPRITE_SIZES:
        raise ValueError(f"--size {size} does not fit an effect; choose from {', '.join(map(str, SPRITE_SIZES))}. "
                         "For a bigger blast put several effect ops in one spec, with start, x and y.")
    spec = {**effect_library.effect_spec(request, size), **({"repaint": palette_for(palette, spec_path.parent)} if palette else {})}
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(effect_library.format_effect(spec), encoding="utf-8")
    result = {"ok": True, "schema_version": 1, "command": "new", "spec": str(spec_path.resolve()), "route": "effect",
              "recipe": request.name, "theme": request.color or request.theme or effect_library.recipe(request.name)["theme"],
              "reason": f"An effect, drawn by the recipe {request.name}: {effect_library.recipe(request.name)['about']}" if request.exact else
                        "No recipe names this effect, so the spec holds a plain burst of light as a start. pixelai effects lists the recipes.",
              "check": check_sprite(spec_path)}
    folder = spec_path.parent
    result["next"] = (f"Open check.film. ops[0].colors has the ramps, dark to light, and ops[0].marks the timeline: change born, life, r or heat of one mark at a "
                      f"time (pixelai guide --op effect; rules: pixelai knowledge get effects) and run: pixelai check {spec_path}. For the game: pixelai render {spec_path} "
                      f"-o {folder / 'strip.png'} --sheet --meta {folder / 'strip.json'}")
    if request.ignored:
        result["warnings"] = [f"Not drawn from the request: {', '.join(request.ignored)}. Edit the spec to show it."]
    return result


def _item(name, request, named, size, look):
    """An item with the parts, the element and the loop that the request names: "espada de fuego animada con mango negro"."""
    recipe, moving = recipe_at(name, size), bool(MOVING & set(words_of(request)))
    reading = read_parts(request, recipe, named)
    charge = charge_in(reading.words, recipe, moving)
    # the "stone" of a precious stone is no material
    skip = ARTICLES | JOINERS | PRESENTING | ONE_OF | MOVING | (set(named) if len(named) > 1 else set()) | (charge.said if charge else set())
    spec, ignored = item_spec(name, [word for word in reading.words if word not in skip], size, **look)
    paint_parts(spec, reading)
    if charge:
        enchant_item(spec, charge, recipe, moving)
    if moving and "fx" not in spec:
        spec["fx"] = [{"type": "sheen_sweep"}]
    return spec, [*ignored, *reading.undrawn]


def new_sprite(description, output_dir, size=None, palette=None, original=False, *,
               outline=None, light="warm", angle=None):
    """Write a starter spec; subjects with a recipe or generator are also rendered for review.

    ``palette`` repaints what a recipe draws, and names the colors of what the agent draws. The description may name it too.
    """
    named, description = palette_in(description)
    palette = palette or named
    if not description.strip():
        raise ValueError("Describe the sprite, e.g. pixelai new \"red potion\" -o potion/")
    request, (description, asked) = description, size_in(description)
    size = size or asked
    directory = Path(output_dir)
    spec_path = directory / "spec.json"
    if spec_path.exists():
        raise ValueError(f"{spec_path} already exists; choose a new directory or run: pixelai check {spec_path}")
    paint = palette_for(palette, directory) if palette else None
    if not original:
        from pixelai.ui_kit import is_interface, new_kit

        if is_interface(description):
            result = {**new_kit(description, output_dir), "command": "new", "route": "interface",
                      "reason": "An interface is a matching set, so pixelai ui drew it."}
            if size:
                result.setdefault("warnings", []).append("--size does not apply to an interface: set w and h per part in the kit file.")
            if palette:
                result.setdefault("warnings", []).append(f"--palette does not apply to an interface. Repaint its files: pixelai palette share {directory} --palette {palette} -o OTHER")
            return result
    said = words_of(description)
    world = None if original else route_of(said)
    if world == "tileset":
        from pixelai.tileset_cli import make_tileset

        result = make_tileset(*pair_in(said), directory, size, mood=split_mood(said)[1], palette=palette)
        return {**result, "command": "new", "route": "tileset"}
    if world == "landscape":
        from pixelai.landscape_cli import make_landscape, picture_size

        fields, ignored = landscape_in(words_of(picture_size(request)[0]))
        result = make_landscape({**fields, "seed": 1}, directory, picture_size(request)[1], palette)
        return {**result, "command": "new", "route": "landscape",
                **({"warnings": [f"Not drawn from the request: {', '.join(ignored)}."]} if ignored else {})}
    things = _things()
    known = {**{word: word for word in PEOPLE}, **figures_by_word(), **things}  # somebody without a recipe is still somebody: "pirata corriendo", but not "corona de rey"
    views, said = ([], said) if original else _looking(said, known)
    subject = _about(" ".join(said), known)
    character = None if original else _character(said, subject.name)
    word = subject.name if subject.name in things and not original else None
    acts = acts_in(said) if character and character[0] == "figure" and not effect_library.asked(said) else []
    items, longer = names_by_word(), len(subject.said) > 1
    on_map = world in ("scene", "backdrop") or world == "prop" and is_map_prop(said, size, exact=longer and word in items)
    effect = None if original or acts or on_map or word in ANIMALS and not character else effect_library.read(said)
    if effect:
        return _new_effect(effect, spec_path, size or MAX_SIZE, palette)
    scenery = outline or "neutral"  # plants blend into a scene; icons and drawn subjects must stand out
    outline = outline or "ink"
    look = {"palette": NAMES, "outline": outline, "light": light, "angle": angle}
    if character and character[0] == "figure" and word in items and not acts and not FIGURE_WORDS & set(said):
        character = None  # "mushroom" alone is the item
    if on_map:
        character = word = None
    elif character or word:
        world = None
    creature = not (original or character or word or world) and (  # a dragon egg is not one
        bool((FIGURE_WORDS | SPECIES) & set(subject.group)) or subject.name in PEOPLE)
    # Animals have a least size and portraits a single one; everything else starts at the small one.
    allowed = FACE_SIZES if character and character[0] == "face" else SPRITE_SIZES
    asked, size = size, size or (allowed[0] if character else MAX_SIZE if word in ANIMALS else DEFAULT_SIZE)
    if size not in allowed and allowed is FACE_SIZES:
        raise ValueError("Portraits are drawn at 32x32: 16 has no room for an expression and bigger faces look like plastic. Leave --size out")
    if size not in allowed:
        raise ValueError(f"--size {size} does not fit this subject; choose from {', '.join(map(str, allowed))}. {RULE}")
    skipped, ignored = None, []
    named = subject.said if longer and not world else ()  # the "stone" of a precious stone is no material
    words = [one for one in _telling(said) if one not in named]
    # Animal generators draw at one native size; other sizes clip or shrink them.
    if word in ANIMALS and size != 32:
        skipped, word, creature = word, None, size in SPRITE_SIZES
    if character:
        route = "portrait" if character[0] == "face" else "figure"
        spec, ignored = face_spec(words, size) if route == "portrait" else figure_spec(character[1], words, size)
        op = spec["ops"][0]
        if route == "portrait" and views:
            op["facing"] = {"down": "front"}.get(views[0], views[0]) if views != ["up"] else op["facing"]
            ignored += ["the back of a head"] if views == ["up"] else []
        elif acts or len(views) > 1:
            spec = acting_spec(spec, asked_of(op, words) or TURNING, views=views)
        elif views:
            seen_from(op, views[0])
    elif word in items:
        spec, ignored = _item(items[word], description, subject.said, size, look)
        route = "item"
    elif word in GREENERY_WORDS:
        spec, ignored = greenery_spec(word, words, size, palette=NAMES, outline=scenery, light=light)
        route = "greenery"
    elif word:
        spec, acts, views, ignored = animal_spec(ANIMALS[word], words, NAMES)
        route = "preset"
        if acts:
            spec = acting_spec(spec, acts, views=views)
    elif world:
        spec, ignored = world_spec(world, words, size, palette=NAMES, light=light)
        route = world
        native = max(spec["ops"][0].get("w", 0), spec["height"])
        if world == "prop" and asked not in (None, native):
            ignored = [*ignored, f"size {asked} (this map prop is always {native}px)"]
    elif original:
        spec, route = _original_spec(description, size, NAMES), "draw"
    elif creature:
        example = OP_SPECS["pixel_figure" if size == 16 else "cel_parts"]["example"]
        spec, route = {"width": size, "height": size, "fresh": True, "style": "lineless", "auto_pad": False, "ops": [deepcopy(example)]}, "draw"
    else:
        spec, route = blank_spec(size, **look), "draw"
    if paint:
        spec["palette" if route == "draw" else "repaint"] = paint
    directory.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(format_spec(spec), encoding="utf-8")
    colors = {name: "#%02x%02x%02x" % rgba[:3] for name, rgba in resolve_palette(palette if palette and route == "draw" else NAMES).items()}
    result = {"ok": True, "schema_version": 1, "command": "new", "spec": str(spec_path.resolve()),
              "route": route, "palette": colors, **({"repaint": spec["repaint"]} if "repaint" in spec else {})}
    if route == "item":
        result.update(recipe=items[word], reason=f"{word!r} has an editable recipe ({items[word]}).")
        result["check"] = check_sprite(spec_path)
        kind, field = spec["ops"][0]["op"], "rows" if size <= SMALL else "parts"
        result["next"] = (f"Open check.review. Change ops[0].colors to recolor; edit ops[0].{field} to change the design "
                          f"(pixelai guide --op {kind}), then run: pixelai check {spec_path}")
        enchanted = next((one for one in spec.get("fx", []) if one["type"] == "enchant"), None)
        if enchanted:
            result["element"] = enchanted["element"]
            result["next"] += ". fx draws what leaves the item" + (
                ": this is a still, delete frame_count for its loop of 8 frames" if spec.get("frame_count") == 1 else "") + ", or delete fx for a plain one"
        if angle is not None and size <= SMALL:
            ignored = [*ignored, "--angle (a 16px item is drawn at one angle: retype its rows)"]
        if word in SHARED_PROPS:
            result["next"] += f'. This is an icon. For the prop that stands on a map: pixelai new "{word} para mapa" -o DIR'
    elif route in ("portrait", "figure"):
        op = spec["ops"][0]
        result["check"] = check_sprite(spec_path)
        if route == "portrait":
            result["reason"] = "A portrait is drawn by the face op."
            result["next"] = (f"Open check.review. Change traits in ops[0] (pixelai guide --op face) and run: pixelai check {spec_path}. "
                              f"For the full set of expressions run: pixelai expressions {spec_path}")
        else:
            result["reason"] = f"An editable figure recipe matches ({character[1]})."
            more = " --acts all" if op.get("act") else ""
            result["next"] = (f"Open check.review. Change ops[0].colors or style (cel or ink); edit ops[0].{'rows and joints' if size == 16 else 'parts'} to change "
                              f"the design (pixelai guide --op {op['op']}). Then run: pixelai check {spec_path}. "
                              f"For its idle, walk, attack and the other acts with sheet and Godot frames run: pixelai act {spec_path}{more}"
                              + ("" if op.get("views") else " (and --views all for a map seen from above)"))
    elif route == "greenery":
        op = spec["ops"][0]
        result["reason"] = f"{word!r} is grown by the {op['op']} op."
        result["check"] = check_sprite(spec_path)
        result["next"] = (f"Open check.review{' and check.tiled' if 'tiled' in result['check'] else ''}. Change ops[0] "
                          f"(pixelai guide --op {op['op']}): color, and seed for another plant of the same kind. "
                          f"Then run: pixelai check {spec_path}")
    elif route in ("floor", "prop", "scene", "backdrop"):
        op = spec["ops"][0]
        result["reason"] = f"Drawn by the {op['op']} op."
        result["check"] = check_sprite(spec_path)
        hint = {"floor": "For a game, `pixelai tileset` joins it to a second ground with borders and engine files.",
                "prop": "Change seed for another one of the same kind. Its size is the right one for a 16x16 map: do not scale it.",
                "scene": "Redraw ops[0].rows for your own map and move the scenery ops, back to front.",
                "backdrop": "Set animate to true for a loop, and put a character on top before you judge it."}[route]
        result["next"] = f"Open check.review. {hint} Fields: pixelai guide --op {op['op']}. Then run: pixelai check {spec_path}"
    elif route == "preset":
        op = spec["ops"][0]
        result["reason"] = f"{word!r} has a built-in generator ({op['op']})."
        result["check"] = check_sprite(spec_path)
        result["next"] = (f"Open check.{'film' if acts else 'review'}. Adjust the fields of ops[0] (pixelai guide --op {op['op']}) and run: pixelai check {spec_path}. "
                          f"For its idle, walk, run, eat and sleep in every direction, with sheet and Godot frames, run: pixelai act {spec_path}. "
                          "If the generator does not fit the request, run new again with --original.")
    else:
        result["reason"] = (f"The {skipped!r} generator only fits a 32x32 canvas, so draw it." if skipped
                            else "No recipe or generator names this subject, so draw it.")
        if creature:
            op, turns = spec["ops"][0]["op"], views_in(words_of(description))[0]
            result["next"] = (f"The spec holds a plain body as a start. Rewrite ops[0].{'rows and map' if size == 16 else 'parts'} until the silhouette alone names the "
                              f"subject, then colors, eyes and one accent (pixelai guide --op {op}; pixelai knowledge get characters-and-motion). `pixelai figures` lists finished ones "
                              f"to copy from. Run: pixelai check {spec_path} after each pass; expect three to six rounds. When it reads, animate it: "
                              f"pixelai act {spec_path}{' --views ' + ','.join(turns) if turns else ''}")
        elif original:
            result["next"] = ("Add ops to the spec, silhouette first (pixel, line, rect, circle, ellipse, polygon, "
                              f"grid; pixelai guide --op NAME), then run: pixelai check {spec_path}")
        elif size <= SMALL:
            result["brief"] = SMALL_BRIEF
            result["next"] = ("Answer brief.decide_first, then type the subject in ops[0].rows, one letter per pixel (pixelai guide --op "
                              "tone_rows). For a character or enemy use pixel_figure instead (pixelai guide --op pixel_figure; pixelai "
                              f"figures lists recipes to start from). Run: pixelai check {spec_path} after each pass; expect two to four rounds.")
        else:
            result["brief"] = BRIEF
            result["next"] = ("Answer brief.decide_first, then describe the subject in ops[0].parts, back to front, starting from the "
                              "brief.build_with parts (all fields: pixelai guide --op shaded_parts). The engine lights, colors and "
                              "outlines them. Set material on every part (metal, wood, glass, gem, stone, leather, cloth, baked...; "
                              "pixelai items --materials shows them), or texture on walls, roofs, wicker, scales, fur and leaves: a bare "
                              "color looks like plastic. "
                              f"Run: pixelai check {spec_path} after each pass; expect three to six rounds.")
    ignored = [one for one in ignored if one not in subject.said]
    if ignored:
        result["warnings"] = [f"Not drawn from the request: {', '.join(ignored)}. Edit the spec to show it."]
    return result


def items_sheet(path, size=32, outline="ink", light="warm", columns=8):
    """Render every recipe on one sheet, at native size and enlarged by an integer."""
    specs = [item_spec(name, [], size, outline=outline, light=light)[0] for name in sorted(recipes())]
    return _sheet(path, specs, size, columns)


def materials_sheet(path, size=32, outline="ink", light="warm"):
    """Render every material on a round, a faceted and a prism solid."""
    specs = [material_spec(name, size, form, outline=outline, light=light)
             for name in MATERIAL_SAMPLES for form in ("round", "facets", "prism")]
    return _sheet(path, specs, size, 9)


def _sheet(path, catalog, size, columns):
    from pixelai.runner import run_frames

    zoom, cell = max(1, 128 // size), size + 4
    sheet = Image.new("RGBA", (cell * columns, cell * -(-len(catalog) // columns)), "#6f6a63")
    for index, spec in enumerate(catalog):
        frame = run_frames(spec)[0][0]
        image = Image.new("RGBA", (size, size))
        image.putdata(frame.pixels)
        sheet.alpha_composite(image, (index % columns * cell + 2, index // columns * cell + 2))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.resize((sheet.width * zoom, sheet.height * zoom), Image.Resampling.NEAREST).save(path)
    return path


def _add_look(parser, outline=None):
    parser.add_argument("--outline", choices=OUTLINE_MODES, default=outline,
                        help="Border: ink is near-black and opens on lit edges; neutral, warm or cool follow local "
                             "color; classic is one fixed dark (default: ink, neutral for plants).")
    parser.add_argument("--light", choices=LIGHTS, default="warm",
                        help="Light: warm light gives cool shadows, cool light gives warm shadows (default: warm).")


def register(sub):
    new = sub.add_parser("new", help="Start a sprite from a short description (starter spec, palette, preview).")
    new.add_argument("description", help="What to draw, in English or Spanish. Name a part to color it: \"espada azul con mango negro\", "
                                         "\"red potion with a golden cork\".")
    new.add_argument("-o", "--output", required=True, help="Directory for spec.json, sprite and review image.")
    new.add_argument("--size", type=int, choices=sorted({*SPRITE_SIZES, *FACE_SIZES}), default=None,
                     help="Native canvas side: 16, or 32 when 16 cannot hold what names the subject (default: 16; animals and portraits: 32).")
    new.add_argument("--palette", metavar="NAME|FILE", help="Repaint the drawing with this palette, keeping volume and edges: a name from pixelai palette list, or a "
                                                            f"{', '.join(FORMATS)} file. For a subject without a recipe it names the colors to draw with.")
    new.add_argument("--original", action="store_true", help="Hand-placed pixels under the creation contract, with no automatic shading.")
    new.add_argument("--angle", type=float, default=None, help="Rotation in degrees, e.g. 0 upright, 45 inventory diagonal.")
    _add_look(new)
    new.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run_new(args: argparse.Namespace) -> int:
        print(json.dumps(new_sprite(args.description, args.output, args.size, args.palette, args.original,
                                    outline=args.outline, light=args.light, angle=args.angle)))
        return 0

    new.set_defaults(func=run_new)

    check = sub.add_parser("check", help="Validate, render and build a review image for a spec in one call.")
    check.add_argument("spec", help="Path to the JSON spec.")
    check.add_argument("-o", "--output", default=None, help="Directory for sprite and review (default: the spec's).")
    check.add_argument("--compare-outlines", action="store_true",
                       help="Also write outlines.png: neutral, warm, cool and ink on three backgrounds.")
    check.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    check.add_argument("--allow-large", action="store_true",
                       help="Accept a subject over 32px. Only when the user asked for that size in so many words.")

    def run_check(args: argparse.Namespace) -> int:
        print(json.dumps(check_sprite(args.spec, args.output, args.compare_outlines, args.allow_large)))
        return 0

    check.set_defaults(func=run_check)

    review = sub.add_parser("critique", help="Say what makes a finished PNG sprite look flat, plastic or noisy, and how to fix it.",
                            description="Compare one transparent PNG at native size with the measures of professional icon packs. "
                                        "It cannot tell whether the subject is recognizable: look at the image for that.")
    review.add_argument("image", nargs="+", help="PNG sprite at native size, several of them, or a folder; all are reported together.")
    review.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    review.add_argument("--set", choices=("icons", "world"), default=None,
                        help="Also compare the files with each other: icons share one canvas size; world checks proportions "
                             "between things named in the file names (tree, stump, fence, hero...; Spanish works too).")

    def run_critique(args: argparse.Namespace) -> int:
        from pixelai.finished import gather, names_of
        from pixelai.inspect_tool import load_png_as_canvas

        paths = gather(args.image)
        sprites = [{"image": str(path), **(_critique_image(path) or {"measures": None, "issues": [], "note":
                    "Not measured: needs a sprite of at least 40 opaque pixels on a transparent background."})} for path in paths]
        print(json.dumps({"ok": True, "schema_version": 1, "command": "critique", "sprites": sprites,
                          **({"set": set_issues([(name, load_png_as_canvas(path)) for name, path in zip(names_of(paths), paths)], args.set == "world")}
                             if args.set else {})}))
        return 0

    review.set_defaults(func=run_critique)

    items = sub.add_parser("items", help="List the editable inventory-item recipes, or render them on one sheet.")
    items.add_argument("-o", "--output", default=None, help="Optional PNG sheet with every recipe.")
    items.add_argument("--materials", action="store_true",
                       help="List the materials instead, with a color that suits each; -o shows them on round, faceted and prism solids.")
    items.add_argument("--size", type=int, choices=SPRITE_SIZES, default=DEFAULT_SIZE)
    _add_look(items, "ink")
    items.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run_items(args: argparse.Namespace) -> int:
        if args.materials:
            result = {"ok": True, "schema_version": 1, "command": "items", "materials": MATERIAL_SAMPLES}
            if args.output:
                result["sheet"] = str(materials_sheet(args.output, args.size, args.outline, args.light).resolve())
            print(json.dumps(result))
            return 0
        catalog = recipes()
        result = {"ok": True, "schema_version": 1, "command": "items",
                  "items": [{"name": name, "words": recipe["aliases"], "colors": recipe["colors"]}
                            for name, recipe in catalog.items()]}
        if args.output:
            result["sheet"] = str(items_sheet(args.output, args.size, args.outline, args.light).resolve())
        print(json.dumps(result, ensure_ascii=True))
        return 0

    items.set_defaults(func=run_items)
