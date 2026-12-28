"""The review sheet of a whole picture, and what its numbers and its layout say.

The picture comes first, as it will be delivered. Under it are the questions that the eye answers better without color:
does somebody who walks here stand out, is there one mass of light and one of dark, where are the faults, what moves.
"""

from __future__ import annotations

from collections import defaultdict
import math
from pathlib import Path
from typing import Any, Sequence

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from pixelai.canvas import Canvas
from pixelai.character_request import figure_spec
from pixelai.film import pixels_of
from pixelai.inspect_tool import load_frames_as_canvases
from pixelai.landscape_view import FLOOR
from pixelai.layout_check import DECKS, LIQUID, Stand, layout_issues, stands_in, still_canvas
from pixelai.picture_critique import critique, is_picture
from pixelai.tone_ramp import to_oklab
from pixelai.walls import RAISED
from pixelai.world_ops import read_map

WIDTH, GAP = 648, 8  # the sheet is seen whole without anybody shrinking it, and a picture of 320px fits twice in a row
SQUINT = 3  # radius in pixels of what melts together when the eyes are half closed
_PAPER, _MARK = "#2b2d36", "#ff5d73"
ACTORS = ("knight", "slime")
View = tuple[str, Image.Image]
Spot = tuple[int, int]


def _picture(canvas: Canvas) -> Image.Image:
    image = Image.new("RGB", (canvas.width, canvas.height))
    image.putdata([color[:3] for color in canvas.pixels])
    return image


def values_of(canvas: Canvas) -> Image.Image:
    """The picture in gray, as light as each color looks."""
    light = {color: round(255 * to_oklab(color)[0]) for color in set(canvas.pixels)}
    gray = Image.new("L", (canvas.width, canvas.height))
    gray.putdata([light[color] for color in canvas.pixels])
    return gray


def three_values(gray: Image.Image) -> Image.Image:
    """The three masses that remain when the eyes are half closed, each as light as it is on average."""
    soft = gray.filter(ImageFilter.BoxBlur(SQUINT))
    counts = soft.histogram()
    seen = [value for value in range(256) if counts[value]]
    centers = [seen[0], seen[len(seen) // 2], seen[-1]]
    nearest: list[int] = []
    for _ in range(12):
        nearest = [min(range(3), key=lambda k: abs(value - centers[k])) for value in range(256)]
        for k in range(3):
            total = sum(counts[value] for value in seen if nearest[value] == k)
            centers[k] = sum(value * counts[value] for value in seen if nearest[value] == k) / total if total else centers[k]
    return soft.point([round(centers[k]) for k in nearest])


def moving(frames: Sequence[Canvas]) -> Image.Image:
    """The pixels that change at some moment of the loop, in white over the dark picture."""
    still = [len(set(moments)) == 1 for moments in zip(*(frame.pixels for frame in frames))]
    alive = Image.new("L", (frames[0].width, frames[0].height))
    alive.putdata([0 if one else 255 for one in still])
    return ImageChops.lighter(alive, values_of(frames[0]).point([value // 4 for value in range(256)]))


def standing_places(spec: dict[str, Any], stands: Sequence[Stand], size: Spot) -> list[Spot]:
    """Where the feet of two actors may be: free cells of a map near its middle, or the ground of a side view."""
    w, h = size
    ops = [op for op in spec.get("ops", []) if isinstance(op, dict)]
    ground = next((op for op in ops if op.get("op") == "terrain" and op.get("kind") == "map"), None)
    if not ground:
        floor = next((float(op.get("floor", FLOOR)) for op in ops if op.get("op") == "landscape"), None)
        foot = round(h * (1 - floor)) + 2 if floor else round(0.7 * h)
        return [(round(0.3 * w), foot), (round(0.7 * w), foot)]
    n, taken = int(ground.get("tile_size", 16)), set().union(*(one.spots for one in stands if one.kind not in DECKS))
    free = []
    for r, row in enumerate(read_map(ground)):
        for c, name in enumerate(row):
            x, y = int(ground.get("x", 0)) + c * n + n // 2, int(ground.get("y", 0)) + r * n + n - 1
            body = {(x + dx, y - dy) for dx in range(-8, 9, 4) for dy in range(0, 16, 4)}
            if name not in LIQUID and name not in RAISED and not body & taken and 8 <= x <= w - 8 and 16 <= y < h:
                free.append((x, y))
    if not free:
        return []
    first = min(free, key=lambda spot: math.dist(spot, (w / 2, 0.6 * h)))
    return [first, max(free, key=lambda spot: min(math.dist(spot, first), w / 4) - 0.5 * math.dist(spot, (w / 2, h / 2)))]


def _with_actors(spec: dict[str, Any], feet: Sequence[Spot]) -> Canvas:
    """The first moment of the picture with two small characters on it, in the light of the place."""
    figures = [(figure_spec(name, [])[0]["ops"][0], spot) for name, spot in zip(ACTORS, feet)]
    return still_canvas(spec, *({**figure, "x": x - len(figure["rows"][0]) // 2, "y": y - len(figure["rows"]), "dx": 0, "dy": 0}
                                for figure, (x, y) in figures))


def _marked(gray: Image.Image, stands: Sequence[Stand], issues: Sequence[dict[str, Any]], zoom: int) -> Image.Image:
    """A box around everything that has to be repaired, with the numbers of its issues."""
    view = gray.point([64 + value // 2 for value in range(256)]).convert("RGB").resize((gray.width * zoom, gray.height * zoom), Image.Resampling.NEAREST)
    places, boxes = {one.index: one.box for one in stands}, defaultdict(list)
    for number, issue in enumerate(issues):
        for box in [places[index] for index in issue.get("ops", []) if index in places] + ([tuple(issue["area"])] if "area" in issue else []):
            boxes[box].append(str(number))
    draw = ImageDraw.Draw(view)
    for x, y, w, h in boxes:
        draw.rectangle((x * zoom, y * zoom, (x + w) * zoom - 1, (y + h) * zoom - 1), outline=_MARK)
    for (x, y, _, _), numbers in boxes.items():
        at, text = (max(0, x * zoom) + 2, max(0, y * zoom) + 1), " ".join(numbers)
        draw.rectangle(draw.textbbox(at, text), fill=_MARK)
        draw.text(at, text, fill="#ffffff")
    return view


def _fit(image: Image.Image, width: int) -> Image.Image:
    """The biggest whole zoom that fits, or half, a third... of a picture that is too large."""
    if image.width <= width:
        zoom = width // image.width
        return image.resize((image.width * zoom, image.height * zoom), Image.Resampling.NEAREST)
    return image.reduce(math.ceil(image.width / width))


def _sheet(top: View, pairs: Sequence[View]) -> Image.Image:
    """One big view over a grid of two columns, each under its title."""
    half, rows = (WIDTH - GAP) // 2, [[(top[0], _fit(top[1], WIDTH))]]
    for at in range(0, len(pairs), 2):
        rows.append([(title, _fit(view, half)) for title, view in pairs[at:at + 2]])
    heights = [16 + max(view.height for _, view in row) for row in rows]
    sheet = Image.new("RGB", (WIDTH, sum(heights) + 4 * len(rows)), _PAPER)
    draw, y = ImageDraw.Draw(sheet), 0
    for row, height in zip(rows, heights):
        for column, (title, view) in enumerate(row):
            draw.text((column * (half + GAP) + 2, y + 2), title, fill="#ffffff")
            sheet.paste(view, (column * (half + GAP), y + 16))
        y += height + 4
    return sheet


def _canvas_of(image: Image.Image) -> Canvas:
    canvas = Canvas(*image.size)
    canvas.pixels = pixels_of(image.convert("RGBA"))
    return canvas


def is_whole_picture(image: Image.Image) -> bool:
    """A map, a landscape or a battle ground: large and opaque everywhere."""
    return is_picture(_canvas_of(image))


def judged_views(image: Image.Image) -> Image.Image:
    """How two versions of a place are compared: the picture; its values and its three masses; its mirror image and how it looks from afar."""
    gray, half = values_of(_canvas_of(image)), (WIDTH - GAP) // 2
    small = _fit(image, half // 2) if image.width > half // 2 else image
    columns = [[_fit(image, WIDTH - GAP)], [_fit(gray, half), _fit(three_values(gray), half)],
               [small.transpose(Image.Transpose.FLIP_LEFT_RIGHT), small.reduce(2), _fit(gray, half // 2) if gray.width > half // 2 else gray]]
    sheet = Image.new("RGB", (sum(max(view.width for view in column) + GAP for column in columns) - GAP,
                              max(sum(view.height + GAP for view in column) - GAP for column in columns)), _PAPER)
    x = 0
    for column in columns:
        y = 0
        for view in column:
            sheet.paste(view.convert("RGB"), (x, y))
            y += view.height + GAP
        x += max(view.width for view in column) + GAP
    return sheet


def _on_purpose(spec: dict[str, Any]) -> set[str]:
    """Measures that do not count here. Fog takes values and hues away; bare ground and battle backgrounds leave the values to the actors."""
    mood, ops = spec.get("mood"), {op.get("op") for op in spec["ops"]}
    hours = {mood.get("hour") if isinstance(mood, dict) else mood, *(op.get("hour") for op in spec["ops"])}
    if "fog" in hours:
        return {"value_range", "gray_shadow"}
    return {"value_range"} if "backdrop" in ops or ops == {"terrain"} else set()


def review_picture(spec: dict[str, Any], sprite: str | Path, path: str | Path) -> list[dict[str, Any]] | None:
    """Write the sheet of a rendered picture and return its issues, or None when it is not a whole picture."""
    frames = load_frames_as_canvases(sprite)
    first = frames[0]
    if not is_picture(first):
        return None
    meant, stands, gray = _on_purpose(spec), stands_in(spec), values_of(first)
    issues = layout_issues(spec) + [issue for issue in critique(first)["issues"] if issue["measure"] not in meant]
    crowd = _with_actors(spec, standing_places(spec, stands, (first.width, first.height)))
    views: list[View] = [("In gray, with two actors: do they stand out?", values_of(crowd)), ("Eyes half closed: where do you look first?", three_values(gray))]
    if any("ops" in issue or "area" in issue for issue in issues):
        views.append(("The numbers of critique", _marked(gray, stands, issues, max(1, WIDTH // 2 // first.width))))
    if len(frames) > 1:
        views.append(("White is what moves in the loop", moving(frames)))
    _sheet((f"{first.width}x{first.height}" + (f", frame 0 of {len(frames)}" if len(frames) > 1 else ""), _picture(first)), views).save(path)
    return issues


def with_picture(result: dict[str, Any], spec: dict[str, Any]) -> dict[str, Any]:
    """The answer of ``check`` for a map or a landscape: its own sheet, its faults and how to look at it. Tiles keep theirs."""
    issues = review_picture(spec, result["sprite"], result["review"])
    if issues is None:
        return result
    issues = result.get("critique", []) + issues
    todo = (f"The numbers on the picture are the entries of critique: fix critique[0] ({issues[0]['measure']}) in the spec and run check again."
            if issues else "Then change the weakest corner, one thing at a time, and run check again. How a place is composed and judged blind: pixelai knowledge get composition.")
    return {**result, "critique": issues,
            "next": "Open the review image. In gray, both actors must stand out from the ground. With the eyes half closed you must see one mass first, "
                    f"and it must be the heart of the place. {todo}"}
