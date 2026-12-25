"""``pixelai ui``: a matching interface set from one sentence, with states, slices and a preview."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from PIL import Image

from pixelai.color import parse_color, rgba_to_hex
from pixelai.item_library import COLOR_WORDS, item_spec, recipes
from pixelai.sprite_cli import _words as words_of
from pixelai.ui_look import FRAMES, PATTERNS, STYLES, ramp
from pixelai.ui_parts import BUTTON_STATES, PATTERN_TILE, SLOT_STATES, paint_part
from pixelai.ui_text import text_pixels

RESOURCES = {"health": "#c8262c", "mana": "#2c62d0", "stamina": "#3fa648", "xp": "#e0a52a"}
GROUPS = ("panel", "button", "icon", "slot", "bar", "orb", "pip", "tab", "banner", "extras")
KIT_ICONS = ("check", "cross", "left", "right", "menu", "gear")
_LOOK_KEYS = ("style", "frame", "content", "accent", "pattern")


def _table(**groups: str) -> dict[str, str]:
    return {word: name for name, words in groups.items() for word in words.split()}


STYLE_WORDS = _table(
    metal="metal metalico metalica metallic gothic gotico gotica medieval fantasy fantasia dark oscuro oscura souls dungeon mazmorra acero steel",
    arcane="arcane arcano arcana magic magico magica mago wizard night noche nocturno nocturna dream sueno moon luna mystic mistico mistica space espacio espacial",
    cozy="cozy acogedor acogedora cute lindo linda tierno tierna farm granja farming puzzle mobile movil casual kawaii beach playa editor",
    retro="retro jrpg turnos turn 8bit snes nes clasico clasica classic combate battle batalla")
FRAME_WORDS = _table(
    silver="silver plata plateado plateada", iron="iron hierro acero steel", gold="gold golden oro dorado dorada dorados doradas",
    bronze="bronze bronce cobre copper", wood="wood wooden madera", bone="bone hueso marfil ivory")
RESOURCE_WORDS = _table(
    health="health vida vidas salud hp life", mana="mana mp magia energia energy", stamina="stamina aguante resistencia vigor",
    xp="xp exp experiencia experience")
GROUP_WORDS = _table(
    panel="panel paneles panels ventana ventanas window windows marco marcos frame frames cuadro dialogo dialogos dialogue dialog caja box",
    button="button buttons boton botones menu menus", icon="icon icons icono iconos",
    slot="slot slots ranura ranuras inventory inventario", bar="bar bars barra barras healthbar",
    orb="orb orbs orbe orbes esfera esferas globe", pip="heart hearts corazon corazones gem gems gema gemas",
    tab="tab tabs pestana pestanas", banner="banner banners cinta cintas ribbon titulo title estandarte",
    extras="checkbox casilla cursor puntero slider divisor divider")
_WHOLE = {"ui", "gui", "hud", "interface", "interfaz", "interfaces", "kit", "set", "juego", "completo", "completa", "full"}
_GLUE = set("a an the un una unas unos el la los las de del of para for y and con with in en color colores estilo style game mi my que "
            "sprites sprite rpg pixel pixelart art arte tipo".split())
# Words that name an interface on their own, for ``pixelai new``.
SUBJECT_WORDS = {w for w, g in GROUP_WORDS.items() if g in ("button", "tab")} | {
    "ui", "gui", "hud", "interface", "interfaz", "panel", "paneles", "panels", "healthbar", "menu", "slot", "slots", "ranura", "ranuras",
    "checkbox", "inventario", "inventory"}


def is_interface(description: str) -> bool:
    """True when the subject itself is an interface; 'barra de oro' and 'corazón' are items."""
    words = [w for w in words_of(description) if w not in _GLUE]
    if not words:
        return False
    if words[0] in SUBJECT_WORDS or words[-1] in {"ui", "gui", "hud", "interface", "button", "buttons", "panel", "slot", "healthbar"}:
        return True
    gauge = any(GROUP_WORDS.get(w) in ("bar", "orb") for w in words)
    return gauge and any(w in RESOURCE_WORDS for w in words)


def parse_request(text: str) -> dict:
    """Look, groups, resources and labels named in a sentence, and the words nobody used."""
    labels = [a or b for a, b in re.findall(r'"([^"]+)"|\'([^\']+)\'', text)]
    plain = re.sub(r'"[^"]+"|\'[^\']+\'', " ", text)
    found: dict = {"look": {}, "groups": [], "resources": [], "labels": labels, "ignored": []}
    look = found["look"]
    tint = None
    for word in words_of(plain):
        known = word in _GLUE or word in _WHOLE
        if word in STYLE_WORDS:
            look.setdefault("style", STYLE_WORDS[word])
            known = True
        if word in FRAME_WORDS:
            look.setdefault("frame", FRAME_WORDS[word])
            known = True
        elif color := next((COLOR_WORDS[w] for w in (word, word[:-1], word[:-2]) if w in COLOR_WORDS), None):
            tint = tint or color  # azules, rojos
            known = True
        if word in RESOURCE_WORDS:
            found["resources"].append(RESOURCE_WORDS[word])
            known = True
        if word in GROUP_WORDS:
            found["groups"].append(GROUP_WORDS[word])
            known = True
            if word.startswith("menu"):
                found["groups"] += ["panel", "banner"]
        if not known:
            found["ignored"].append(word)
    if labels and not found["groups"]:
        found["groups"].append("button")
    found["resources"] = list(dict.fromkeys(found["resources"]))
    if found["resources"] and not found["groups"]:
        found["groups"].append("bar")
    if any(w in _WHOLE - {"juego", "kit", "set"} for w in words_of(plain)) or not found["groups"]:
        found["groups"] = list(GROUPS)
    found["groups"] = [g for g in GROUPS if g in found["groups"]]
    fills = set(found["groups"]) <= {"bar", "orb", "pip"}
    if tint and fills:
        found["fill"] = tint
    elif tint in (COLOR_WORDS["purple"], COLOR_WORDS["amethyst"]) and look.setdefault("style", "arcane") == "arcane":
        pass  # the native colors of that style, with cooler lines than a derived set
    elif tint:
        look["accent"] = tint
    return found


def complete_look(look: dict) -> dict:
    """Fill in what follows from the choices, so a new color still gives a matching set."""
    look = {key: value for key, value in look.items() if value is not None}
    style = STYLES[look.setdefault("style", "metal")]
    accent = look.get("accent")
    if look["style"] == "arcane" and accent:
        tones = ramp(parse_color(accent))
        look.setdefault("content", rgba_to_hex(tones[2]))
        look.setdefault("frame", rgba_to_hex(tones[4]))
    if look["style"] == "metal" and look.get("frame") == "wood":
        look.setdefault("accent", "#4f8f45")
        look.setdefault("content", "#4a3230")
    return {"style": look["style"], "frame": look.get("frame", style.frame), "content": look.get("content", style.content),
            "accent": look.get("accent", style.accent), **({"pattern": look["pattern"]} if "pattern" in look else {})}


def kit_parts(groups, resources, labels, colors) -> dict[str, dict]:
    """Named parts of the set. Each value is a ``ui_part`` op without the shared look."""
    parts: dict[str, dict] = {}
    if "panel" in groups:
        parts["panel"] = {"part": "panel", "w": 0, "h": 0}  # 0: the smallest slice source
    if "button" in groups:
        for state in BUTTON_STATES:
            parts[f"button_{state}"] = {"part": "button", "state": state, "w": 0, "h": 20}
        for index, label in enumerate(labels):
            name = re.sub(r"[^a-z0-9]+", "_", "_".join(words_of(label))) or str(index)
            for state in BUTTON_STATES:
                parts[f"button_{name}_{state}"] = {"part": "button", "state": state, "label": label,
                                                   "w": max(40, text_pixels(label)[1] + 22), "h": 20}
    if "icon" in groups or "button" in groups and not labels:
        for icon in KIT_ICONS:
            for state in ("normal", "pressed"):
                parts[f"icon_{icon}_{state}"] = {"part": "button", "icon": icon, "state": state, "w": 22, "h": 22}
    if "slot" in groups:
        for state in SLOT_STATES:
            parts[f"slot_{state}"] = {"part": "slot", "state": state, "w": 24, "h": 24}
    if "bar" in groups:
        for name in resources:
            shape = {"w": 73, "h": 10, "segments": 10} if name == "stamina" else {"w": 72, "h": 8} if name == "xp" else {"w": 72, "h": 14}
            bar = {"part": "bar", "accent": colors[name], **shape}
            parts[f"bar_{name}"] = {**bar, "level": 0.65}
            for layer in ("under", "progress", "tip"):
                parts[f"bar_{name}_{layer}"] = {**bar, "layer": layer}
    if "orb" in groups:
        for name in resources[:2]:
            for level in (100, 75, 50, 25, 0):
                parts[f"orb_{name}_{level:03d}"] = {"part": "gauge", "shape": "orb", "w": 32, "ring": "thick",
                                                    "accent": colors[name], "level": level / 100}
    if "pip" in groups:
        shapes = {"health": "heart", "mana": "drop", "stamina": "gem", "xp": "shield"}
        for name in resources[:3]:
            for state, level in (("full", 1), ("half", 0.5), ("empty", 0)):
                parts[f"{shapes[name]}_{state}"] = {"part": "gauge", "shape": shapes[name], "w": 17 if name == "health" else 15,
                                                    "accent": colors[name], "level": level, "fill": "side"}
    if "tab" in groups:
        for state in ("active", "inactive"):
            parts[f"tab_{state}"] = {"part": "tab", "state": state, "w": 44, "h": 16}
    if "banner" in groups:
        parts["banner"] = {"part": "banner", "w": 120, "h": 22}
    if "extras" in groups:
        parts.update({"checkbox_on": {"part": "checkbox"}, "checkbox_off": {"part": "checkbox", "state": "off"},
                      "knob": {"part": "knob"}, "crest": {"part": "crest"}, "divider": {"part": "divider"}, "cursor": {"part": "cursor"}})
    return parts


# ---------------------------------------------------------------- rendering

def _sized(op: dict, look: dict) -> dict:
    """Replace a 0 size with the smallest texture that can be sliced for this look."""
    op = {**look, **op}
    if 0 in (op.get("w"), op.get("h")):
        probe = {**op, **{k: v or 80 for k, v in op.items() if k in ("w", "h")}}
        cut = paint_part(probe)[3]["slice"]
        middle = PATTERN_TILE  # every pattern and the plain surface repeat at this distance
        op["w"] = op["w"] or cut["left"] + middle + cut["right"]
        op["h"] = op["h"] or cut["top"] + middle + cut["bottom"]
    return op


def part_image(op: dict) -> tuple[Image.Image, dict]:
    grid, w, h, info = paint_part(op)
    image = Image.new("RGBA", (w, h))
    for (x, y), color in grid.items():
        image.putpixel((x, y), color)
    return image, info


def slice_image(image: Image.Image, cut: dict, w: int, h: int) -> Image.Image:
    """Resize like a game engine does: fixed corners, tiled edges and center."""
    if w < cut["left"] + cut["right"] or h < cut["top"] + cut["bottom"]:
        raise ValueError("The target is smaller than the fixed corners")
    out = Image.new("RGBA", (w, h))

    def spans(size, source, start, end):
        middle = source - start - end
        return [i if i < start else source - (size - i) if i >= size - end else start + (i - start) % middle for i in range(size)]

    columns = spans(w, image.width, cut["left"], cut["right"])
    rows = spans(h, image.height, cut["top"], cut["bottom"])
    pixels, target = image.load(), out.load()
    for y, sy in enumerate(rows):
        for x, sx in enumerate(columns):
            target[x, y] = pixels[sx, sy]
    return out


def _atlas(images: dict[str, Image.Image], width: int = 256) -> tuple[Image.Image, dict]:
    regions, x, y, row = {}, 1, 1, 0
    for name, image in sorted(images.items(), key=lambda item: (-item[1].height, item[0])):
        if x + image.width + 1 > width:
            x, y, row = 1, y + row + 2, 0
        regions[name] = [x, y, image.width, image.height]
        x, row = x + image.width + 2, max(row, image.height)
    atlas = Image.new("RGBA", (width, y + row + 1))
    for name, (left, top, _, _) in regions.items():
        atlas.paste(images[name], (left, top))
    return atlas, regions


def _item_icon(name: str) -> Image.Image | None:
    from pixelai.runner import run_frames

    if name not in recipes():
        return None
    frame = run_frames(item_spec(name, [], 16, outline="ink")[0])[0][0]
    image = Image.new("RGBA", (frame.width, frame.height))
    image.putdata(frame.pixels)
    return image


BACKDROPS = {"metal": ("#4b4a50", "#434248"), "arcane": ("#191327", "#1f1830"), "cozy": ("#8fc7a0", "#87bf99"), "retro": ("#7a2436", "#702032")}


def screen(look: dict, colors: dict) -> Image.Image:
    """A made-up game screen: parts must agree with each other, not only look good alone."""
    light, dark = (parse_color(c) for c in BACKDROPS[look["style"]])
    view = Image.new("RGBA", (256, 176), light)
    for y in range(176):
        for x in range(256):
            if (x // 16 + y // 16) % 2:
                view.putpixel((x, y), dark)

    def put(x, y, **op):
        image, info = part_image({**look, **op})
        view.alpha_composite(image, (x, y))
        return image, info

    def tag(x, y, text):
        image, _ = part_image({**look, "part": "label", "label": text, "on": "panel"})
        view.alpha_composite(image, (x, y))

    put(8, 6, part="gauge", shape="orb", w=32, ring="thick", accent=colors["health"], level=0.62)
    put(43, 6, part="bar", w=72, h=14, accent=colors["health"], level=0.62)
    put(43, 21, part="bar", w=60, h=10, accent=colors["mana"], level=0.8)
    put(43, 32, part="bar", w=49, h=8, accent=colors["xp"], level=0.35)
    for index, level in enumerate((1, 1, 0.5, 0)):
        put(177 + index * 18, 6, part="gauge", shape="heart", w=17, accent=colors["health"], level=level, fill="side")
    for index, level in enumerate((1, 1, 0)):
        put(202 + index * 16, 24, part="gauge", shape="gem", w=15, accent=colors["stamina"], level=level, fill="side")
    put(20, 57, part="tab", w=44, h=16, label="Bolsa")
    put(66, 57, part="tab", w=44, h=16, label="Mapa", state="inactive")
    _, box = put(10, 72, part="panel", w=132, h=96)
    left, top = 10 + (132 - 4 * 26 + 2) // 2, 72 + 13
    things = ["potion", "sword", "shield", "ring", "scroll"]
    for index in range(8):
        x, y = left + index % 4 * 26, top + index // 4 * 26
        state = "selected" if index == 1 else "disabled" if index == 7 else "normal"
        image, info = put(x, y, part="slot", w=24, h=24, state=state)
        icon = _item_icon(things[index]) if index < len(things) else None
        if icon:
            view.alpha_composite(icon, (x + (24 - icon.width) // 2, y + (24 - icon.height) // 2))
    put(left, top + 54, part="checkbox")
    tag(left + 18, top + 56, "Sonido")
    put(left + 54, top + 58, part="bar", w=48, h=8, accent=look["accent"], level=0.6)
    put(left + 78, top + 56, part="knob")
    put(146, 47, part="banner", w=104, h=22, label="Pausa")
    for index, (label, state) in enumerate((("Continuar", "hover"), ("Opciones", "normal"), ("Cargar", "disabled"))):
        put(156, 74 + index * 22, part="button", w=84, h=20, label=label, state=state)
    for index, (icon, state) in enumerate((("left", "normal"), ("gear", "pressed"), ("right", "focus"))):
        put(163 + index * 25, 143, part="button", w=22, h=22, icon=icon, state=state)
    put(226, 86, part="cursor")
    return view


def _backed(image: Image.Image, color) -> Image.Image:
    out = Image.new("RGBA", image.size, color)
    out.alpha_composite(image)
    return out


def build_kit(kit: dict, directory: Path) -> dict:
    """Render a kit description into parts, atlas, manifest and preview images."""
    if not isinstance(kit, dict) or not isinstance(kit.get("look"), dict) or not isinstance(kit.get("parts"), dict) or not kit["parts"]:
        raise ValueError("A kit file needs look (style, frame, content, accent, pattern) and parts (name: ui_part fields)")
    extra = set(kit["look"]) - set(_LOOK_KEYS)
    if extra:
        raise ValueError(f"look does not use {', '.join(sorted(extra))}. It accepts {', '.join(_LOOK_KEYS)}")
    look = complete_look(kit["look"])
    colors = {**RESOURCES, **kit.get("colors", {})}
    images, records = {}, {}
    for name, op in kit["parts"].items():
        if not re.fullmatch(r"[\w-]+", name):
            raise ValueError(f"Part name {name!r} becomes a file name: use letters, numbers, _ and - only")
        try:
            sized = _sized(op, look)
            images[name], info = part_image(sized)
        except ValueError as error:
            raise ValueError(f"parts.{name}: {error}") from None
        record = {"file": f"parts/{name}.png", "part": op["part"], "size": list(images[name].size), **info}
        if "slice" in info:
            record["stretch"] = "both" if op["part"] == "panel" else "horizontal"
            record["fill_mode"] = "tile"
        records[name] = record
    folder = directory / "parts"
    folder.mkdir(parents=True, exist_ok=True)
    for name, image in images.items():
        image.save(folder / f"{name}.png")
    atlas, regions = _atlas(images)
    atlas.save(directory / "atlas.png")
    for name, region in regions.items():
        records[name]["region"] = region
    (directory / "manifest.json").write_text(json.dumps(
        {"schema_version": 1, "type": "ui_kit", "atlas": "atlas.png", "look": look, "parts": records}, indent=1), encoding="utf-8")
    zoom = 4
    back = parse_color(BACKDROPS[look["style"]][0])
    sheet = _backed(atlas, back)
    sheet.resize((sheet.width * zoom, sheet.height * zoom), Image.Resampling.NEAREST).save(directory / "sheet.png")
    view = screen(look, colors)
    view.save(directory / "screen.png")
    view.resize((view.width * zoom, view.height * zoom), Image.Resampling.NEAREST).save(directory / "screen_x4.png")
    return {"look": look, "parts": sorted(images), "atlas": str((directory / "atlas.png").resolve()),
            "manifest": str((directory / "manifest.json").resolve()), "sheet": str((directory / "sheet.png").resolve()),
            "screen": str((directory / "screen_x4.png").resolve())}


def new_kit(request: str, output, **overrides) -> dict:
    """Interpret a sentence, write ``kit.json`` and render it."""
    if not request.strip():
        raise ValueError('Describe the interface, e.g. pixelai ui "interfaz dorada de fantasía" -o kit/')
    directory = Path(output)
    path = directory / "kit.json"
    if path.exists():
        raise ValueError(f"{path} already exists; choose a new directory or render it again with: pixelai ui {path}")
    found = parse_request(request)
    look = complete_look({**found["look"], **{k: v for k, v in overrides.items() if v is not None}})
    resources = found["resources"]
    colors = dict(RESOURCES)
    if "fill" in found:
        resources = resources or ["health"]
        colors[resources[0]] = found["fill"]
    parts = kit_parts(found["groups"], resources or list(RESOURCES), found["labels"], colors)
    kit = {"look": look, "colors": colors, "parts": parts}
    result = build_kit(kit, directory)
    path.write_text(_format(kit), encoding="utf-8")
    result = {"ok": True, "schema_version": 1, "command": "ui", "kit": str(path.resolve()), "groups": found["groups"], **result,
              "next": f"Open screen and sheet. To change the set edit look, colors or one entry of parts in the kit file "
                      f"(fields: pixelai guide --op ui_part), then run: pixelai ui {path}"}
    if found["ignored"]:
        result["warnings"] = [f"Not used from the request: {', '.join(found['ignored'])}. Set it in the kit file."]
    return result


def _format(kit: dict) -> str:
    rows = ",\n".join(f"  {json.dumps(name)}: {json.dumps(op)}" for name, op in kit["parts"].items())
    return (f'{{\n "look": {json.dumps(kit["look"])},\n "colors": {json.dumps(kit["colors"])},\n "parts": {{\n{rows}\n }}\n}}\n')


def register(sub) -> None:
    parser = sub.add_parser(
        "ui", help="Create a matching game interface from a sentence: panels, buttons with states, bars, orbs, hearts, slots.",
        description="Create a matching interface set. Writes kit.json (editable), one PNG per part and state, atlas.png, "
                    "manifest.json with slice margins and fill boxes, and two previews. Give a kit.json to render it again.",
        epilog="Styles: " + " ".join(f"{name}: {style.about}" for name, style in STYLES.items()))
    parser.add_argument("request", help="Sentence in English or Spanish, e.g. \"menú mágico morado\", \"barra de vida dorada\", "
                                        "'botón \"Jugar\" verde'; or the path of a kit.json.")
    parser.add_argument("-o", "--output", default=None, help="Directory to write (default for a kit.json: its own).")
    parser.add_argument("--style", choices=tuple(STYLES), default=None, help="Override the style read from the sentence.")
    parser.add_argument("--frame", default=None, help=f"Frame material or color: {', '.join(FRAMES)}, or a hex color.")
    parser.add_argument("--accent", default=None, help="Color of buttons, stones and banners.")
    parser.add_argument("--content", default=None, help="Color inside panels and slots.")
    parser.add_argument("--pattern", choices=PATTERNS, default=None, help="Quiet texture inside panels.")
    parser.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run(args: argparse.Namespace) -> int:
        chosen = {key: getattr(args, key) for key in _LOOK_KEYS}
        if args.request.endswith(".json"):
            path = Path(args.request)
            kit = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(kit, dict) and isinstance(kit.get("look"), dict):
                kit["look"] = {**kit["look"], **{k: v for k, v in chosen.items() if v is not None}}
            directory = Path(args.output) if args.output else path.resolve().parent
            result = {"ok": True, "schema_version": 1, "command": "ui", "kit": str(path.resolve()), **build_kit(kit, directory)}
        elif not args.output:
            raise ValueError("Give a directory with -o, e.g. pixelai ui \"menú morado\" -o menu/")
        else:
            result = new_kit(args.request, args.output, **chosen)
        print(json.dumps(result))
        return 0

    parser.set_defaults(func=run)
