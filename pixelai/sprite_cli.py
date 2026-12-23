"""``pixelai new`` and ``pixelai check``: one way to start a sprite and one way to look at it."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import re
import unicodedata

from PIL import Image

from pixelai.item_library import blank_item_spec, format_spec, item_spec, names_by_word, recipes
from pixelai.palettes import list_palettes, resolve_palette
from pixelai.tone_ramp import LIGHTS, OUTLINE_MODES

# word (lowercase, no accents) -> preset operation
PRESETS = {
    **{word: {"op": "animal_rig", "species": species} for species, words in {
        "chicken": "chicken gallina pollo", "cow": "cow vaca", "pig": "pig cerdo",
        "sheep": "sheep oveja", "duck": "duck pato", "rabbit": "rabbit conejo",
    }.items() for word in words.split()},
    **{word: {"op": "nature_rig", "kind": kind} for kind, words in {
        "tree": "tree arbol", "bush": "bush arbusto", "rock": "rock roca", "flower": "flower flor",
    }.items() for word in words.split()},
}

_ARTICLES = {"a", "an", "the", "un", "una", "unas", "unos", "el", "la", "los", "las"}
_JOINERS = {"de", "del", "of", "para", "for", "y", "and", "color", "sprite", "icon", "icono", "item", "con", "with"}


def _words(text):
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z0-9]+", plain.lower())


def match_subject(description, known):
    """Return the known word only when it names the subject, not an accessory of it."""
    words = _words(description)
    head = []
    for word in words:
        if word in ("con", "with"):
            break
        if word not in _ARTICLES:
            head.append(word)
    if not head:
        return None
    # "espada de oro" leads with the noun; "gold sword" ends with it.
    leads = any(word in ("de", "del", "of") for word in head)
    ends = (head[0], head[-1]) if leads else (head[-1], head[0])
    return next((word for word in ends if word in known), None)


def _preset_spec(word, size, palette):
    op = dict(PRESETS[word])
    spec = {"width": size, "height": size, "fresh": True, "palette": palette,
            "style": "ext_outline", "auto_pad": True, "ops": [op]}
    if op["op"] == "animal_rig":
        # A sprite request is one still image; animal rigs animate by default.
        op["pose"] = "idle"
        spec["frame_count"] = 1
    return spec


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
    """Neutral, warm and cool borders on light, middle and dark backgrounds."""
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


def check_sprite(spec_path, output_dir=None, compare_outlines=False):
    """Validate, render and build the review sheet for one spec."""
    spec_path = Path(spec_path)
    directory = Path(output_dir) if output_dir else spec_path.resolve().parent
    validation = _run(["validate", str(spec_path), "--json"])
    animated = validation["frame_count"] > 1
    sprite = directory / ("sprite.gif" if animated else "sprite.png")
    review = directory / "review.png"
    directory.mkdir(parents=True, exist_ok=True)
    rendered = _run(["render", str(spec_path), "-o", str(sprite), "--json"])
    review.unlink(missing_ok=True)
    _run(["workflow", "preview", str(spec_path), "-o", str(review), "--json"])
    warnings = list(rendered["warnings"])
    with Image.open(sprite) as image:
        if image.convert("RGBA").getbbox() is None:
            warnings.append("The sprite is empty: add drawing ops to the spec.")
    result = {
        "ok": True, "schema_version": 1, "command": "check",
        "sprite": str(sprite.resolve()), "review": str(review.resolve()),
        "width": rendered["width"], "height": rendered["height"],
        "frame_count": rendered["frame_count"], "warnings": warnings,
        "next": "Open the review image and judge it at native size. A passing check is not visual approval: "
                "edit the spec ops and run check again until the subject reads clearly.",
    }
    grip = next((item["grip"] for item in (rendered.get("attachments") or [[]])[0]
                 if item.get("type") == "item" and "grip" in item), None)
    if grip:
        result["grip"] = grip
    if compare_outlines:
        path = directory / "outlines.png"
        result["outlines"] = {"image": str(path.resolve()), "columns": _outline_sheet(spec_path, path)}
    return result


def new_sprite(description, output_dir, size=32, palette="cozy24", original=False, *,
               item=False, outline="neutral", light="warm", angle=None):
    """Write a starter spec; subjects with a recipe or generator are also rendered for review."""
    if not description.strip():
        raise ValueError("Describe the sprite, e.g. pixelai new \"red potion\" -o potion/")
    if item and original:
        raise ValueError("Choose --item (described parts) or --original (hand-placed pixels), not both")
    directory = Path(output_dir)
    spec_path = directory / "spec.json"
    if spec_path.exists():
        raise ValueError(f"{spec_path} already exists; choose a new directory or run: pixelai check {spec_path}")
    items = names_by_word()
    look = {"palette": palette, "outline": outline, "light": light, "angle": angle}
    word = None if original or item else match_subject(description, {**PRESETS, **items})
    skipped, ignored = None, []
    # Animal and nature generators draw at one native size; other sizes clip or shrink them.
    if word in PRESETS and size != 32:
        skipped, word = word, None
    if word in items:
        words = [w for w in _words(description) if w not in _ARTICLES | _JOINERS]
        spec, ignored = item_spec(items[word], words, size, **look)
        route = "item"
    elif item:
        spec, route = blank_item_spec(size, **look), "item"
    elif word:
        spec, route = _preset_spec(word, size, palette), "preset"
        ignored = [w for w in _words(description) if w not in _ARTICLES | _JOINERS and w != word]
    else:
        spec, route = _original_spec(description, size, palette), "draw"
    directory.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(format_spec(spec), encoding="utf-8")
    colors = {name: "#%02x%02x%02x" % rgba[:3] for name, rgba in resolve_palette(palette).items()}
    result = {"ok": True, "schema_version": 1, "command": "new", "spec": str(spec_path.resolve()),
              "route": route, "palette": colors}
    if route == "item":
        if word:
            result["reason"] = f"{word!r} has an editable item recipe ({items[word]})."
            result["check"] = check_sprite(spec_path)
            result["next"] = ("Open check.review. Change ops[0].colors to recolor; edit, add or remove ops[0].parts to "
                              f"change the design (pixelai guide --op item_parts), then run: pixelai check {spec_path}")
        else:
            result["reason"] = "Blank item: describe it as parts and the engine shades it."
            result["recipes"] = sorted(recipes())
            result["next"] = ("Read pixelai guide --op item_parts, add 3 to 8 parts to ops[0].parts from back to front, "
                              f"then run: pixelai check {spec_path}")
    elif route == "preset":
        op = spec["ops"][0]
        result["reason"] = f"{word!r} has a built-in generator ({op['op']})."
        result["check"] = check_sprite(spec_path)
        result["next"] = ("Open check.review. Adjust the fields of ops[0] (pixelai guide --op "
                          f"{op['op']}) and run: pixelai check {spec_path}. "
                          "If the generator does not fit the request, run new again with --original.")
    else:
        result["reason"] = (f"The {skipped!r} generator only fits a 32x32 canvas, so draw it." if skipped
                            else "No recipe or generator names this subject, so draw it.")
        result["next"] = ("If it is an object for an inventory, run new again with --item: you describe parts and "
                          "the engine shades them. Otherwise add ops to the spec, silhouette first (pixel, line, rect, circle, ellipse, polygon, "
                          "grid; pixelai guide --op NAME), then run: "
                          f"pixelai check {spec_path}")
    if ignored:
        result["warnings"] = [f"Not drawn from the request: {', '.join(ignored)}. Edit the spec to show it."]
    return result


def items_sheet(path, size=32, outline="neutral", light="warm", columns=8):
    """Render every recipe on one sheet, at native size and enlarged by an integer."""
    from pixelai.runner import run_frames

    catalog = sorted(recipes())
    zoom, cell = max(1, 128 // size), size + 4
    sheet = Image.new("RGBA", (cell * columns, cell * -(-len(catalog) // columns)), "#6f6a63")
    for index, name in enumerate(catalog):
        frame = run_frames(item_spec(name, [], size, outline=outline, light=light)[0])[0][0]
        image = Image.new("RGBA", (size, size))
        image.putdata(frame.pixels)
        sheet.alpha_composite(image, (index % columns * cell + 2, index // columns * cell + 2))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.resize((sheet.width * zoom, sheet.height * zoom), Image.Resampling.NEAREST).save(path)
    return path


def _add_look(parser):
    parser.add_argument("--outline", choices=OUTLINE_MODES, default="neutral",
                        help="Item border: neutral, warm or cool follow local color; classic is dark ink (default: neutral).")
    parser.add_argument("--light", choices=LIGHTS, default="warm",
                        help="Item light: warm light gives cool shadows, cool light gives warm shadows (default: warm).")


def register(sub):
    new = sub.add_parser("new", help="Start a sprite from a short description (starter spec, palette, preview).")
    new.add_argument("description", help="What to draw, in English or Spanish, e.g. \"poción roja\".")
    new.add_argument("-o", "--output", required=True, help="Directory for spec.json, sprite and review image.")
    new.add_argument("--size", type=int, choices=(16, 32, 64), default=32, help="Native canvas size (default: 32).")
    new.add_argument("--palette", choices=list_palettes(), default="cozy24")
    new.add_argument("--original", action="store_true", help="Draw from scratch even if a generator matches.")
    new.add_argument("--item", action="store_true",
                     help="Start a blank inventory item: you describe parts, the engine shades and outlines them.")
    new.add_argument("--angle", type=float, default=None, help="Item rotation in degrees, e.g. 0 upright, 45 inventory diagonal.")
    _add_look(new)
    new.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run_new(args: argparse.Namespace) -> int:
        print(json.dumps(new_sprite(args.description, args.output, args.size, args.palette, args.original,
                                    item=args.item, outline=args.outline, light=args.light, angle=args.angle)))
        return 0

    new.set_defaults(func=run_new)

    check = sub.add_parser("check", help="Validate, render and build a review image for a spec in one call.")
    check.add_argument("spec", help="Path to the JSON spec.")
    check.add_argument("-o", "--output", default=None, help="Directory for sprite and review (default: the spec's).")
    check.add_argument("--compare-outlines", action="store_true",
                       help="Also write outlines.png: neutral, warm and cool on three backgrounds.")
    check.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run_check(args: argparse.Namespace) -> int:
        print(json.dumps(check_sprite(args.spec, args.output, args.compare_outlines)))
        return 0

    check.set_defaults(func=run_check)

    items = sub.add_parser("items", help="List the editable inventory-item recipes, or render them on one sheet.")
    items.add_argument("-o", "--output", default=None, help="Optional PNG sheet with every recipe.")
    items.add_argument("--size", type=int, choices=(16, 32, 64), default=32)
    _add_look(items)
    items.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run_items(args: argparse.Namespace) -> int:
        catalog = recipes()
        result = {"ok": True, "schema_version": 1, "command": "items",
                  "items": [{"name": name, "words": recipe["aliases"], "colors": recipe["colors"]}
                            for name, recipe in catalog.items()]}
        if args.output:
            result["sheet"] = str(items_sheet(args.output, args.size, args.outline, args.light).resolve())
        print(json.dumps(result, ensure_ascii=True))
        return 0

    items.set_defaults(func=run_items)
