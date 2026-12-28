"""Film strips: an animation laid out so that it can be judged without playing it.

One row per clip (side by side when they are many). It starts with the sprite at its real size, on dark and on light.
Every frame is then enlarged by a whole number and stands on the same ground; the bar
under it is as long as the frame lasts and turns red where the blow lands. The black
shapes below show whether the pose reads without its colors, and the last cell lays
every shape over the others: what moves is light, what stays is dark.

A character that looks in four directions has too many clips for one picture. Then the
film is a board, a row per act and a column per direction with the same moment of each,
and every direction has a film of its own beside it.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from pixelai.animation_review_sheet import _font
from pixelai.rig_acts import ISO, MAP, split_view

BACKDROP, PAPER, INK, FAINT = "#7d8590", "#eceae4", "#1b1824", "#c9ccd2"
GROUNDS = ("#2b2a3a", "#d9cfb4", "#6aa84f")  # dungeon, parchment, grass
GAP, LABEL, BAR = 6, 16, 14
WIDEST, TALLEST = 1800, 2000  # beyond this a viewer shrinks the picture and the pixels blur
FEW = 8  # clips; more of them share the picture at a smaller enlargement
CLEAR = 3  # enlargement under which the pixels of a pose are hard to count
SMALL, MOST = 96, 96  # side of a frame and number of frames up to which a film can be looked at


def pixels_of(image) -> list:
    return list(getattr(image, "get_flattened_data", image.getdata)())  # Pillow is renaming it


def picture(canvas) -> Image.Image:
    image = Image.new("RGBA", (canvas.width, canvas.height))
    image.putdata(canvas.pixels)
    return image


def directions(names):
    """Where the clips of a set look, in the order of a map: walk_up and walk_down give down and up. A set drawn from one side gives none."""
    seen = {split_view(name)[1] for name in names}
    return [view for view in (*MAP, *ISO.values()) if view in seen]


def fits(width, height, count, names=()):
    """Whether an animation can be looked at as a film. ``names`` of its clips tell a set in four directions, which has four times the frames."""
    return count > 1 and max(width, height) <= SMALL and count <= MOST * max(1, len(directions(names)))


def stand_in(images, hit=None):
    """The picture that stands for an animation: the blow, else the pose it starts from, else the fullest when it starts from almost nothing."""
    if hit is not None:
        return images[hit]
    covers = [sum(image.getchannel("A").histogram()[128:]) for image in images]
    return images[0 if covers[0] >= .6 * max(covers) else covers.index(max(covers))]


def farthest(images, rest):
    """The pose that looks the least like standing still: the strongest one of an act."""
    still = pixels_of(rest)
    return max(images, key=lambda image: sum(a != b for a, b in zip(pixels_of(image), still)))


def _box(images):
    """What the clip uses of its cell, down to the ground, with one free pixel around."""
    boxes = [box for box in (image.getbbox() for image in images) if box]
    width, height = images[0].size
    if not boxes:
        return 0, 0, width, height
    return max(0, min(b[0] for b in boxes) - 1), max(0, min(b[1] for b in boxes) - 1), min(width, max(b[2] for b in boxes) + 1), height


def _shape(image, color):
    out = Image.new("RGBA", image.size)
    out.paste(color, mask=image.getchannel("A").point(lambda a: 255 if a else 0))
    return out


def _overlay(images):
    """How often each pixel is covered: dark always, light once."""
    out = Image.new("RGBA", images[0].size)
    covers = [pixels_of(image.getchannel("A")) for image in images]
    pixels = []
    for values in zip(*covers):
        share = sum(1 for value in values if value) / len(images)
        tone = round(205 - 170 * share)
        pixels.append((tone, tone, round(tone * .96 + 9), 255) if share else (0, 0, 0, 0))
    out.putdata(pixels)
    return out


def _large(image, zoom, background):
    view = Image.new("RGBA", image.size, background)
    view.alpha_composite(image)
    return view.resize((image.width * zoom, image.height * zoom), Image.Resampling.NEAREST).convert("RGB")


def _strip_size(images, zoom):
    left, top, right, bottom = _box(images)
    wide, tall = right - left, bottom - top
    return (GAP // 2 + wide + GAP + (len(images) + 1) * (wide * zoom + GAP),
            max(LABEL + tall * zoom + BAR + tall * max(1, zoom // 2) + GAP, LABEL + (tall + 3) * len(GROUNDS)))


def strip(name, images, times, *, loop=True, hit=None, zoom=5) -> Image.Image:
    """One clip: a line of text, the frames, their times and their shapes."""
    box = _box(images)
    crops = [image.crop(box) for image in images]
    native, shown = crops[0].width, crops[hit or 0]
    wide, tall = native * zoom, crops[0].height * zoom
    small = max(1, zoom // 2)
    longest, first = max(times), GAP // 2 + native + GAP
    out = Image.new("RGB", _strip_size(images, zoom), "#2a2833")
    draw, font = ImageDraw.Draw(out), _font("DejaVuSans.ttf", 11)
    draw.text((GAP // 2, 1), f"{name}   {len(crops)} frames   {sum(times)} ms   {'loop' if loop else 'once'}", fill="#f0eee8", font=font)
    for row, ground in enumerate(GROUNDS):
        out.paste(_large(shown, 1, ground), (GAP // 2, LABEL + row * (crops[0].height + 3)))
    for index, (crop, time) in enumerate(zip(crops, times)):
        x = first + index * (wide + GAP)
        out.paste(_large(crop, zoom, BACKDROP), (x, LABEL))
        long = max(2, round((wide - 34) * time / longest))
        draw.text((x + 2, LABEL), str(index), fill="#e9ebee", font=font)
        draw.rectangle((x, LABEL + tall + 4, x + long, LABEL + tall + 9), fill="#e0564a" if index == hit else FAINT)
        draw.text((x + long + 4, LABEL + tall + 1), str(time), fill="#f0eee8", font=font)
        shape = _large(_shape(crop, INK), small, PAPER)
        out.paste(shape, (x + (wide - shape.width) // 2, LABEL + tall + BAR))
    x = first + len(crops) * (wide + GAP)
    out.paste(_large(_overlay(crops), zoom, PAPER), (x, LABEL))
    draw.text((x, LABEL + tall + 1), "all of them", fill="#f0eee8", font=font)
    return out


def zoom_for(clips):
    """The largest whole enlargement at which the longest clip fits on a screen."""
    cells = max((len(clip["images"]) + 1) * (box[2] - box[0]) for clip in clips for box in [_box(clip["images"])])
    return max(2, min(6, WIDEST // cells))


def _grid(sizes, columns):
    """Left edge of every column and top edge of every line, with the full size at the end of each list."""
    wide = [max(width for width, _ in sizes[column::columns]) for column in range(columns)]
    tall = [max(height for _, height in sizes[start:start + columns]) for start in range(0, len(sizes), columns)]
    return ([sum(wide[:i]) + GAP * i for i in range(columns + 1)], [sum(tall[:i]) + GAP * i for i in range(len(tall) + 1)])


def _layout(clips, zoom):
    """(lefts, tops) of the strips: one column, or more when they are too tall and there is room beside them."""
    sizes, columns = [_strip_size(clip["images"], zoom) for clip in clips], 1
    while columns < len(sizes) and _grid(sizes, columns)[1][-1] - GAP > TALLEST and _grid(sizes, columns + 1)[0][-1] - GAP <= WIDEST:
        columns += 1
    return _grid(sizes, columns)


def film(clips, path=None, zoom=None) -> Image.Image:
    """``clips``: name, images, times, loop and hit of each one. Writes a PNG when given a path. The enlargement is the largest that a screen holds."""
    most = zoom or min(4 if len(clips) > FEW else 6, zoom_for(clips))
    least = zoom or min(most, CLEAR)
    for zoom in range(most, least - 1, -1):
        lefts, tops = _layout(clips, zoom)
        if lefts[-1] - GAP <= WIDEST and tops[-1] - GAP <= TALLEST:
            break
    columns = len(lefts) - 1
    sheet = Image.new("RGB", (lefts[-1] - GAP, tops[-1] - GAP), "#1b1824")
    for index, clip in enumerate(clips):
        row = strip(clip["name"], clip["images"], clip["times"], loop=clip.get("loop", True), hit=clip.get("hit"), zoom=zoom)
        sheet.paste(row, (lefts[index % columns], tops[index // columns]))
    if path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(path)
    return sheet


def _moments(clips):
    """{act: {direction: picture}}, the same moment of an act from every side: its blow, else the pose that is the farthest from standing still."""
    out, still = {}, {split_view(clip["name"])[1]: clip["images"][0] for clip in clips if split_view(clip["name"])[0] == "idle"}
    for clip in clips:
        act, view = split_view(clip["name"])
        images, hit = clip["images"], clip.get("hit")
        sides = out.setdefault(act, {})
        if "at" not in sides:  # the first direction chooses for the rest
            sides["at"] = 0 if act == "idle" else images.index(farthest(images, still.get(view, images[0])))
        sides[view] = images[hit if hit is not None else min(sides["at"], len(images) - 1)]
    return {act: {view: image for view, image in sides.items() if view != "at"} for act, sides in out.items()}


def board(clips, path=None) -> Image.Image:
    """A set in several directions at a glance: a row per act, a column per direction. All of them stand on the same ground."""
    rows, views = _moments(clips), directions(clip["name"] for clip in clips)
    box = _box([image for sides in rows.values() for image in sides.values()])
    wide, tall = box[2] - box[0], box[3] - box[1]
    first = GAP + 2 * (wide + 3) + GAP
    zoom = max(2, min(6, (WIDEST - first) // (len(views) * wide + GAP), int((TALLEST / len(rows) - LABEL - GAP) / (1.5 * tall))))
    small, font = max(1, zoom // 2), _font("DejaVuSans.ttf", 11)
    high = max(LABEL + tall * (zoom + small) + GAP, LABEL + -(-len(views) // 2) * (tall + 3) + GAP)
    out = Image.new("RGB", (first + len(views) * (wide * zoom + GAP), high * len(rows)), "#2a2833")
    draw = ImageDraw.Draw(out)
    for row, (act, sides) in enumerate(rows.items()):
        top = row * high
        draw.text((GAP, top + 1), act, fill="#f0eee8", font=font)
        for column, view in enumerate(views):
            if view not in sides:
                continue
            crop, x = sides[view].crop(box), first + column * (wide * zoom + GAP)
            out.paste(_large(crop, 1, GROUNDS[row % len(GROUNDS)]), (GAP + column % 2 * (wide + 3), top + LABEL + column // 2 * (tall + 3)))
            draw.text((x, top + 1), view, fill="#f0eee8", font=font)
            out.paste(_large(crop, zoom, BACKDROP), (x, top + LABEL))
            shape = _large(_shape(crop, INK), small, PAPER)
            out.paste(shape, (x + (wide * zoom - shape.width) // 2, top + LABEL + tall * zoom))
    if path:
        out.save(path)
    return out


def show(clips, path=None, zoom=None):
    """(picture to open first, {direction: its own film}). The film of a small set is that picture; a big one starts with its board."""
    views = directions(clip["name"] for clip in clips)
    if len(views) < 2 or len(clips) <= FEW:
        return film(clips, path, zoom), {}
    films = {view: [clip for clip in clips if split_view(clip["name"])[1] == view] for view in views}
    if path:
        films = {view: str((Path(path).with_name(f"{Path(path).stem}-{view}.png")).resolve()) for view, own in films.items()
                 if film(own, Path(path).with_name(f"{Path(path).stem}-{view}.png"))}
    return board(clips, path), films


def clips_of(images, records):
    """The input of ``film``: the frames of each clip in ``records`` (name, frames, times, loop and maybe hit_frame)."""
    return [{"name": clip["name"], "images": [images[i] for i in clip["frames"]], "times": clip["times"], "loop": clip["loop"],
             "hit": clip.get("hit_frame")} for clip in records]
