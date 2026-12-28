"""Pictures of the item library: every recipe, every material, and one recipe as requests will use it."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from pixelai.canvas import Canvas
from pixelai.film import picture
from pixelai.item_library import MATERIAL_SAMPLES, item_spec, material_spec, on_trial, recipes
from pixelai.item_request import requested_spec
from pixelai.item_review import nearest
from pixelai.runner import run_frames
from pixelai.sizing import SPRITE_SIZES

GROUND = "#6f6a63"  # a middle tone, where a pale item and a dark one both show
SIDE = 128  # an enlarged item, whatever its size


def items_sheet(path: str | Path, size: int = 32, outline: str = "ink", light: str = "warm", columns: int = 8) -> Path:
    """Render every recipe on one sheet, at native size and enlarged by an integer."""
    return _sheet(path, [item_spec(name, [], size, outline=outline, light=light)[0] for name in sorted(recipes())], size, columns)


def materials_sheet(path: str | Path, size: int = 32, outline: str = "ink", light: str = "warm") -> Path:
    """Render every material on a round, a faceted and a prism solid."""
    return _sheet(path, [material_spec(name, size, form, outline=outline, light=light)
                         for name in MATERIAL_SAMPLES for form in ("round", "facets", "prism")], size, 9)


def _sheet(path: str | Path, catalog: list[dict[str, Any]], size: int, columns: int) -> Path:
    cell = size + 4
    sheet = Image.new("RGBA", (cell * columns, cell * -(-len(catalog) // columns)), GROUND)
    for index, spec in enumerate(catalog):
        sheet.alpha_composite(picture(run_frames(spec)[0][0]), (index % columns * cell + 2, index // columns * cell + 2))
    return _saved(_enlarged(sheet, max(1, SIDE // size)), path)


def _enlarged(image: Image.Image, zoom: int) -> Image.Image:
    return image.resize((image.width * zoom, image.height * zoom), Image.Resampling.NEAREST)


def _saved(image: Image.Image, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    return path


def requests_for(recipe: dict[str, Any]) -> list[str]:
    """What people will ask of an item: as it is, in a color, in a material and with an element."""
    name = recipe["name"].replace("_", " ")
    return [name, *(f"{word} {name}" for word in ("blue", "golden", *(("fire", "ice") if "charge" in recipe else ())))]


def proof_sheet(recipe: dict[str, Any], path: str | Path) -> Path:
    """A recipe in use at both sizes, small and enlarged. On the right, the items of the library that look most like it."""
    rows = []
    with on_trial(recipe):
        for size in SPRITE_SIZES:
            asked = [(text, requested_spec(recipe["name"], text, recipe["name"].split("_"), size, outline="ink")[0]) for text in requests_for(recipe)]
            alike = [(f"{name} {apart:.2f}", item_spec(name, [], size, outline="ink")[0]) for apart, name in nearest(recipe, size)]
            rows.append([[(label, run_frames(spec)[0][0]) for label, spec in group] for group in (asked, alike)])
    wide, tall, gap = SIDE + 12, SIDE + max(SPRITE_SIZES) + 26, 24
    sheet = Image.new("RGBA", (12 + gap + wide * max(sum(map(len, row)) for row in rows), tall * len(rows) + 8), GROUND)
    for y, row in enumerate(rows):
        x = 12
        for group in row:
            for label, canvas in group:
                _cell(sheet, (x, 8 + y * tall), label, canvas)
                x += wide
            x += gap
    return _saved(sheet, path)


def _cell(sheet: Image.Image, at: tuple[int, int], label: str, canvas: Canvas) -> None:
    (x, y), image = at, picture(canvas)
    ImageDraw.Draw(sheet).text((x, y), label, fill="white")
    sheet.alpha_composite(_enlarged(image, SIDE // image.width), (x, y + 12))
    sheet.alpha_composite(image, (x, y + 16 + SIDE))
