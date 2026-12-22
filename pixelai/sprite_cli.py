"""``pixelai new`` and ``pixelai check``: one way to start a sprite and one way to look at it."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import re
import unicodedata

from PIL import Image

from pixelai.color import COMMON_COLORS
from pixelai.palettes import list_palettes, resolve_palette

# word (lowercase, no accents) -> preset operation
PRESETS = {
    **{word: {"op": "item_rig", "kind": kind} for kind, words in {
        "potion": "potion pocion", "sword": "sword espada", "shield": "shield escudo",
        "chest": "chest cofre", "gem": "gem gema", "key": "key llave", "coin": "coin moneda",
        "apple": "apple manzana", "axe": "axe hacha", "pickaxe": "pickaxe",
        "carrot": "carrot zanahoria", "bread": "bread pan", "fish": "fish pez pescado",
        "lantern": "lantern linterna farol",
    }.items() for word in words.split()},
    **{word: {"op": "animal_rig", "species": species} for species, words in {
        "chicken": "chicken gallina pollo", "cow": "cow vaca", "pig": "pig cerdo",
        "sheep": "sheep oveja", "duck": "duck pato", "rabbit": "rabbit conejo",
    }.items() for word in words.split()},
    **{word: {"op": "nature_rig", "kind": kind} for kind, words in {
        "tree": "tree arbol", "bush": "bush arbusto", "rock": "rock roca", "flower": "flower flor",
    }.items() for word in words.split()},
}

COLOR_WORDS = {
    **{name: name for name in COMMON_COLORS},
    "blanco": "white", "blanca": "white", "negro": "black", "negra": "black", "rojo": "red", "roja": "red",
    "verde": "green", "azul": "blue", "amarillo": "yellow", "amarilla": "yellow", "naranja": "orange",
    "morado": "purple", "morada": "purple", "rosa": "pink", "rosado": "pink", "gris": "gray",
}

_ARTICLES = {"a", "an", "the", "un", "una", "el", "la"}


def _words(text):
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z0-9]+", plain.lower())


def match_preset(description):
    """Return the preset word only when it names the subject, not an accessory of it."""
    words = _words(description)
    head = []
    for word in words:
        if word in ("con", "with"):
            break
        if word not in _ARTICLES:
            head.append(word)
    if not head:
        return None
    # Spanish puts the noun first ("pocion roja"), English last ("red potion").
    return next((word for word in (head[0], head[-1]) if word in PRESETS), None)


def _preset_spec(word, description, size, palette):
    op = dict(PRESETS[word])
    color = next((COLOR_WORDS[w] for w in _words(description) if w in COLOR_WORDS), None)
    unused_color = None
    if op["op"] == "item_rig":
        op["size"] = size
        if color:
            op["color"] = "#" + COMMON_COLORS[color]
    elif color:
        unused_color = color
    spec = {"width": size, "height": size, "fresh": True, "palette": palette,
            "style": "ext_outline", "auto_pad": True, "ops": [op]}
    if op["op"] == "animal_rig":
        # A sprite request is one still image; animal rigs animate by default.
        op["pose"] = "idle"
        spec["frame_count"] = 1
    return spec, unused_color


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


def check_sprite(spec_path, output_dir=None):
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
    return {
        "ok": True, "schema_version": 1, "command": "check",
        "sprite": str(sprite.resolve()), "review": str(review.resolve()),
        "width": rendered["width"], "height": rendered["height"],
        "frame_count": rendered["frame_count"], "warnings": warnings,
        "next": "Open the review image and judge it at native size. A passing check is not visual approval: "
                "edit the spec ops and run check again until the subject reads clearly.",
    }


def new_sprite(description, output_dir, size=32, palette="cozy24", original=False):
    """Write a starter spec; preset subjects are also rendered for review."""
    if not description.strip():
        raise ValueError("Describe the sprite, e.g. pixelai new \"red potion\" -o potion/")
    directory = Path(output_dir)
    spec_path = directory / "spec.json"
    if spec_path.exists():
        raise ValueError(f"{spec_path} already exists; choose a new directory or run: pixelai check {spec_path}")
    word = None if original else match_preset(description)
    # Animal and nature generators draw at one native size; other sizes clip or shrink them.
    fixed_size = bool(word) and PRESETS[word]["op"] != "item_rig" and size != 32
    skipped, word = (word, None) if fixed_size else (None, word)
    unused_color = None
    if word:
        spec, unused_color = _preset_spec(word, description, size, palette)
    else:
        spec = _original_spec(description, size, palette)
    directory.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    colors = {name: "#%02x%02x%02x" % rgba[:3] for name, rgba in resolve_palette(palette).items()}
    result = {"ok": True, "schema_version": 1, "command": "new", "spec": str(spec_path.resolve()),
              "route": "preset" if word else "draw", "palette": colors}
    if word:
        op = spec["ops"][0]
        result["reason"] = f"{word!r} has a built-in generator ({op['op']})."
        result["check"] = check_sprite(spec_path)
        result["next"] = ("Open check.review. Adjust the fields of ops[0] (pixelai guide --op "
                          f"{op['op']}) and run: pixelai check {spec_path}. "
                          "If the generator does not fit the request, run new again with --original.")
        if unused_color:
            result["warnings"] = [f"The color {unused_color!r} was not applied; this generator needs its own fields."]
    else:
        result["reason"] = (f"The {skipped!r} generator only fits a 32x32 canvas, so draw it." if skipped
                            else "No built-in generator names this subject, so draw it.")
        result["next"] = ("Add ops to the spec, silhouette first (pixel, line, rect, circle, ellipse, polygon, "
                          "grid; pixelai guide --op NAME), then run: "
                          f"pixelai check {spec_path}")
    return result


def register(sub):
    new = sub.add_parser("new", help="Start a sprite from a short description (starter spec, palette, preview).")
    new.add_argument("description", help="What to draw, in English or Spanish, e.g. \"poción roja\".")
    new.add_argument("-o", "--output", required=True, help="Directory for spec.json, sprite and review image.")
    new.add_argument("--size", type=int, choices=(16, 32, 64), default=32, help="Native canvas size (default: 32).")
    new.add_argument("--palette", choices=list_palettes(), default="cozy24")
    new.add_argument("--original", action="store_true", help="Draw from scratch even if a generator matches.")
    new.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run_new(args: argparse.Namespace) -> int:
        print(json.dumps(new_sprite(args.description, args.output, args.size, args.palette, args.original)))
        return 0

    new.set_defaults(func=run_new)

    check = sub.add_parser("check", help="Validate, render and build a review image for a spec in one call.")
    check.add_argument("spec", help="Path to the JSON spec.")
    check.add_argument("-o", "--output", default=None, help="Directory for sprite and review (default: the spec's).")
    check.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run_check(args: argparse.Namespace) -> int:
        print(json.dumps(check_sprite(args.spec, args.output)))
        return 0

    check.set_defaults(func=run_check)
