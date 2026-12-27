"""One sheet to judge a palette: its ramps, the same ramps in gray, and what it does to a pack, a map and a landscape.

A row of squares says little about a palette. What counts is whether a drawing keeps its volume, whether materials can be
told apart and whether the place is recognized at a glance, so finished drawings of the tool are painted with it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from PIL import Image, ImageDraw

from pixelai.canvas import Canvas
from pixelai.character_request import figure_spec
from pixelai.color import RGBA
from pixelai.item_library import item_spec
from pixelai.landscape_sky import AIRS
from pixelai.palette_files import in_ramps
from pixelai.palette_places import Place
from pixelai.repaint import repaint
from pixelai.runner import run_frames
from pixelai.scene_library import place_spec
from pixelai.tone_ramp import to_oklab, to_oklch

WIDTH, ZOOM, LAND = 648, 2, (320, 180)
_PAPER, _TEXT, _MARK = "#2b2d36", "#f2ede0", "#ff5d73"
_LABEL, _SWATCH, _ROW = 52, 25, 14  # pixels of a name, of a color and of a line of colors
_TONES = ("dd", "d", "", "l", "ll")
_COLUMNS = 8  # of the pack
ACTORS = ("knight", "mage", "slime", "golem", "bat", "ghost", "jester", "moth")
ITEMS = """sword shield potion apple chest coin gem heart key bow mushroom fish cheese book lantern bomb helmet axe carrot meat crystal ring bag barrel
scroll honey anvil dragon frog bread armor staff""".split()


def _pack() -> Canvas:
    """Characters and items in one picture, so one table of colors serves all of them as it would in a real pack."""
    specs = [figure_spec(name, [])[0] for name in ACTORS] + [item_spec(name, [], 16)[0] for name in ITEMS]
    frames = [run_frames(spec)[0][0] for spec in specs]
    side = max(max(frame.width, frame.height) for frame in frames) + 2
    board = Canvas(side * _COLUMNS, side * -(-len(frames) // _COLUMNS))
    for number, frame in enumerate(frames):
        left, foot = number % _COLUMNS * side + (side - frame.width) // 2, (number // _COLUMNS + 1) * side - 1
        for k, color in enumerate(frame.pixels):
            if color[3]:
                board.pixels[(foot - frame.height + k // frame.width) * board.width + left + k % frame.width] = color
    return board


def _drawn(spec: dict[str, Any], paints: list[str]) -> Canvas:
    return run_frames({**spec, "color_limit": None, "repaint": paints})[0][0]


def pictures(paints: Sequence[RGBA], place: Place, hour: str | None = None) -> dict[str, Canvas]:
    """A pack, a map and a landscape as this palette paints them, each with its warnings. Hours change places, not items."""
    pack, codes = _pack(), ["#%02x%02x%02x" % color[:3] for color in paints]
    repaint([pack], list(paints))
    land = {**place.land, **({"hour": hour} if hour in AIRS else {})}
    return {"pack": pack,
            "map": _drawn({**place_spec(*place.scene), **({"mood": hour} if hour else {})}, codes),
            "landscape": _drawn({"width": LAND[0], "height": LAND[1], "ops": [{"op": "landscape", **land}]}, codes)}


def rows_of(colors: Mapping[str, RGBA]) -> list[tuple[str, list[RGBA | None]]]:
    """Lines of the sheet: a material and its five tones, or a family of hues when the names say nothing."""
    toned = {name for name in colors if name.rpartition("_")[0] in colors and name.rpartition("_")[2] in _TONES}
    if 2 * len(toned) >= len(colors):
        return [(name, [colors.get(f"{name}_{tone}" if tone else name) for tone in _TONES]) for name in colors if name not in toned]
    families: dict[int, list[RGBA | None]] = {}
    for color in in_ramps(set(colors.values())):
        _, chroma, hue = to_oklch(color)
        families.setdefault(int(hue // 40) if chroma > 0.04 else -1, []).append(color)
    return [("", line[at:at + len(_TONES)]) for line in families.values() for at in range(0, len(line), len(_TONES))]


def _ramps(colors: Mapping[str, RGBA], marked: Mapping[RGBA, str]) -> Image.Image:
    """Colors on the left, how light they are on the right, and a number on those that an issue names."""
    rows = rows_of(colors)
    image = Image.new("RGB", (_LABEL + 2 * _SWATCH * len(_TONES) + 8, _ROW * len(rows)), _PAPER)
    draw = ImageDraw.Draw(image)
    for line, (name, tones) in enumerate(rows):
        draw.text((2, line * _ROW + 1), name, fill=_TEXT)
        for column, color in enumerate(tones):
            if color is None:
                continue
            x, y, value = _LABEL + column * _SWATCH, line * _ROW, round(255 * to_oklab(color)[0])
            right = x + _SWATCH * len(_TONES) + 8
            draw.rectangle((x, y, x + _SWATCH - 1, y + _ROW - 1), fill=color[:3])
            draw.rectangle((right, y, right + _SWATCH - 1, y + _ROW - 1), fill=(value,) * 3)
            if color in marked:
                draw.rectangle((x, y, x + 6 * len(marked[color]) + 2, y + _ROW - 1), fill=_MARK)
                draw.text((x + 2, y + 1), marked[color], fill="#ffffff")
    return image


def _grown(canvas: Canvas) -> Image.Image:
    image = Image.new("RGBA", (canvas.width, canvas.height))
    image.putdata(canvas.pixels)
    return image.resize((image.width * ZOOM, image.height * ZOOM), Image.Resampling.NEAREST)


def _stacked(parts: Sequence[tuple[str, Image.Image]]) -> Image.Image:
    """Every picture under its title, one above another."""
    sheet = Image.new("RGB", (WIDTH, sum(image.height + 18 for _, image in parts)), _PAPER)
    draw, y = ImageDraw.Draw(sheet), 0
    for title, image in parts:
        draw.text((2, y + 2), title, fill=_TEXT)
        sheet.paste(image, (0, y + 16))
        y += image.height + 18
    return sheet


def palette_sheet(title: str, colors: Mapping[str, RGBA], place: Place, hour: str | None = None,
                  marked: Mapping[RGBA, str] | None = None) -> tuple[Image.Image, list[str]]:
    """The sheet, and what the palette cannot do well in it."""
    paints = list(dict.fromkeys(colors.values()))
    done = pictures(paints, place, hour)
    ramps, pack = _ramps(colors, marked or {}), _grown(done["pack"])
    top = Image.new("RGB", (WIDTH, max(ramps.height, pack.height)), _PAPER)
    top.paste(ramps, (0, 0))
    top.paste(pack, (WIDTH - pack.width, 0), pack)
    views = [(f"{title}: {len(paints)} colors, how light they are, and a pack painted with them", top)]
    views += [(f"A {name}{f' at {hour}' if hour else ''}", _grown(done[name])) for name in ("map", "landscape")]
    return _stacked(views), [text.replace("this drawing", f"a {name}") for name, canvas in done.items() for text in canvas.warnings if text.startswith("The palette erases")]
