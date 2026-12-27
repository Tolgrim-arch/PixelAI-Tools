"""Palettes in files. One reader for every format that artists share, and one writer for the programs they paint with."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any, Iterable

from PIL import Image

from pixelai.color import RGBA, parse_color
from pixelai.tone_ramp import to_oklch

FORMATS = (".json", ".hex", ".gpl", ".pal", ".png")
MOST = 256
_ROW = re.compile(r"\s*(\d{1,3})\s+(\d{1,3})\s+(\d{1,3})\s*(.*)$")


def is_palette_file(value: Any) -> bool:
    """Whether a ``palette`` or ``repaint`` field names a file, such as pal/autumn.json, and not a palette of the tool."""
    return isinstance(value, str) and Path(value).suffix.lower() in FORMATS


def _from_json(data: Any) -> Any:
    while isinstance(data, dict) and isinstance(data.get("colors", data.get("palette")), (list, dict)):
        data = data.get("colors", data.get("palette"))
    return data


def _from_rows(text: str) -> list[tuple[str, str]]:
    """GIMP and JASC: three numbers in each line, and maybe a name."""
    rows = [_ROW.match(line) for line in text.splitlines()]
    return [(row[4].strip(), "#%02x%02x%02x" % tuple(min(255, int(row[k])) for k in (1, 2, 3))) for row in rows if row]


def _from_image(path: Path) -> list[str]:
    """The colors of an image in reading order: a Lospec strip, or a drawing whose palette you want."""
    with Image.open(path) as image:
        rgba = image.convert("RGBA")
        found = rgba.getcolors(rgba.width * rgba.height)
        if len(found) > 4 * MOST:
            raise ValueError(f"{path} has {len(found)} colors: that is a picture, not a palette. Reduce it with pixelai palette share --colors 64")
        first = dict.fromkeys(rgba.getpixel((x, y)) for y in range(rgba.height) for x in range(rgba.width))
    return ["#%02x%02x%02x" % color[:3] for color in first if color[3] == 255]


def read_palette(path: str | Path) -> dict[str, RGBA]:
    """Colors of a .json (a list, names, or an object with "colors"), .hex, .gpl, .pal or .png file, by name or by number."""
    path = Path(path)
    kind = path.suffix.lower()
    if kind not in FORMATS:
        raise ValueError(f"{path}: a palette file ends in {', '.join(FORMATS)}")
    if not path.is_file():
        raise ValueError(f"No palette file at {path}")
    if kind == ".png":
        found: Any = _from_image(path)
    elif kind == ".json":
        found = _from_json(json.loads(path.read_text(encoding="utf-8-sig")))
    elif kind == ".hex":
        found = [f"#{line.strip().lstrip('#')}" for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip() and not line.startswith(";")]
    else:
        rows = _from_rows(path.read_text(encoding="utf-8-sig"))
        names = [name for name, _ in rows]
        found = dict(rows) if all(names) and len(set(names)) == len(names) else [code for _, code in rows]
    if isinstance(found, list):
        found = {str(k): code for k, code in enumerate(found)}
    if not isinstance(found, dict) or not found or not all(isinstance(code, str) for code in found.values()):
        raise ValueError(f'{path} has no colors. Write a list such as ["#1a1c2c", "#f4f4f4"], or names such as {{"ink": "#1a1c2c"}}')
    if len(found) > MOST:
        raise ValueError(f"{path} has {len(found)} colors; a palette has {MOST} at most")
    return {name: parse_color(code, {}) for name, code in found.items()}


def _in_ramps(colors: Iterable[RGBA]) -> list[RGBA]:
    """Grays first, then by hue and from dark to light."""
    def place(color: RGBA):
        light, chroma, hue = to_oklch(color)
        return chroma > 0.04, hue // 40 if chroma > 0.04 else 0, light
    return sorted(colors, key=place)


def write_palette(colors: Iterable[RGBA], folder: Path, name: str = "palette", title: str = "pack", names: dict[str, RGBA] | None = None) -> list[RGBA]:
    """Save colors as .hex (Lospec) and .gpl (GIMP, Aseprite, Krita). ``names`` keeps their order and adds a .json for specs."""
    ordered = list(dict.fromkeys(names.values())) if names else _in_ramps(colors)
    called = {color: key for key, color in reversed((names or {}).items())}
    codes = ["%02x%02x%02x" % color[:3] for color in ordered]
    (folder / f"{name}.hex").write_text("\n".join(codes) + "\n", encoding="utf-8", newline="\n")
    rows = [f"{color[0]:3d} {color[1]:3d} {color[2]:3d}\t{called.get(color, '#' + code)}" for color, code in zip(ordered, codes)]
    (folder / f"{name}.gpl").write_text("\n".join(["GIMP Palette", f"Name: {title}", "Columns: 8", "#", *rows]) + "\n", encoding="utf-8", newline="\n")
    if names:
        lines = ",\n".join(f'  {json.dumps(key)}: "#%02x%02x%02x"' % color[:3] for key, color in names.items())
        (folder / f"{name}.json").write_text("{\n" + lines + "\n}\n", encoding="utf-8", newline="\n")
    return ordered
