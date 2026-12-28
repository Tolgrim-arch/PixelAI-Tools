"""What sells the pack on itch.io: cover, screenshots and the text of the page."""

from __future__ import annotations

from collections import Counter
import math
from pathlib import Path

from PIL import Image

from pixelai.color import parse_color
from pixelai.effects_cli import board
from pixelai.film import farthest, stand_in
from pixelai.release_files import canvas_of
from pixelai.rig_acts import split_view
from pixelai.text_cli import render_bitmap_text
from pixelai.tone_ramp import _from_oklch, to_oklch
from pixelai.ui_text import ASCENT, DESCENT, HEIGHT, text_pixels

COVER = (630, 500)  # itch.io shows covers at 315x250; twice that stays sharp
_NEUTRAL = "#4b4a55"
_ON_COVER = 8
_PER_SHOT = 40
_ON_BOARD = 24


def _enlarge(image, zoom):
    return image.resize((image.width * zoom, image.height * zoom), Image.Resampling.NEAREST)


def ground_of(images) -> list[tuple]:
    """Four quiet tones, dark to light, in the hue opposite to the pack so the sprites stand out."""
    x = y = 0.0
    for image in images:
        for count, color in image.getcolors(image.width * image.height):
            if color[3] == 255:
                _, chroma, hue = to_oklch(color)
                x += count * chroma * math.cos(math.radians(hue))
                y += count * chroma * math.sin(math.radians(hue))
    hue = (math.degrees(math.atan2(y, x)) + 180) % 360
    return [_from_oklch(light, 0.045, hue) for light in (0.27, 0.31, 0.35, 0.40)]


def _write(picture, text, center, top, color, ink, zoom=1):
    """One centered line with a border, on the pixel grid of the picture."""
    pixels, width = text_pixels(text)
    line = Image.new("RGBA", (width + 2, ASCENT + HEIGHT + DESCENT + 3))
    spots = {(x + 1, y + ASCENT + 1) for x, y in pixels}
    for x, y in spots:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1, 2):
                if 0 <= y + dy < line.height:
                    line.putpixel((x + dx, y + dy), ink)
    for spot in spots:
        line.putpixel(spot, color)
    line = _enlarge(line, zoom)
    picture.alpha_composite(line, (max(0, center - line.width // 2), top))
    return line.height


def _lines(title, room):
    """The title in one or two lines, at the largest zoom that fits."""
    words = title.split()
    ways = [[title]] + [[" ".join(words[:k]), " ".join(words[k:])] for k in range(1, len(words))]
    fits = []
    for lines in ways:
        widest = max(text_pixels(line)[1] + 2 for line in lines)
        zoom = min(4 if len(lines) == 1 else 3, room // widest)
        if zoom:
            fits.append((zoom, -len(lines), -widest, lines))
    if not fits:
        raise ValueError(f"The title {title!r} is too long for the cover; use a shorter --title")
    zoom, *_, lines = max(fits)
    return lines, zoom


def _picked(drawings, wanted):
    """The best frame of a few sprites spread over the pack, or the ones asked for."""
    if wanted:
        known = {drawing.name: drawing for drawing in drawings}
        missing = [name for name in wanted if name not in known]
        if missing:
            raise ValueError(f"--cover: no sprite called {', '.join(missing)}. The pack has: {', '.join(known)}")
        chosen = [known[name] for name in wanted]
    else:
        once = {b"".join(frame.tobytes() for frame in drawing.frames): drawing for drawing in reversed(drawings)}
        different = [drawing for drawing in drawings if any(drawing is one for one in once.values())]
        small = [drawing for drawing in different if max(drawing.size) <= 64] or different
        count = min(_ON_COVER, len(small))
        chosen = [small[k * len(small) // count] for k in range(count)]
    return [best_frame(drawing) for drawing in chosen]


def best_frame(drawing):
    """An explosion at its peak, a knight at the moment of the blow."""
    frame = stand_in(drawing.frames, drawing.blow)
    return frame.crop(frame.getbbox())


def cover(path: Path, title: str, subtitle: str, drawings, scenes, wanted=()) -> None:
    """Title and a few sprites as large as they fit, all on one pixel grid."""
    heroes = _picked(drawings, wanted) if drawings else []
    best = None
    for zoom in range(8 if heroes else 3, 1, -1):  # a scene needs room to be seen
        w, h = -(-COVER[0] // zoom), -(-COVER[1] // zoom)
        try:
            lines, big = _lines(title, w - 8)
        except ValueError:
            continue
        head = 6 + len(lines) * big * (ASCENT + HEIGHT + DESCENT + 2)
        foot = ASCENT + HEIGHT + DESCENT + 6
        if text_pixels(subtitle)[1] > w - 6:
            continue
        # All the sprites grow by the same whole number, so they keep one pixel size between them.
        for times in range(8, 0, -1):
            large = [_enlarge(image, times) for image in heroes]
            rows = _rows(large, w - 12, h - head - foot)
            if rows is not None:
                if best is None or zoom * times > best[0]:
                    best = (zoom * times, zoom, w, h, lines, big, head, foot, rows)
                break
    if best is None:
        raise ValueError("The cover has no room for this title and these sprites; use a shorter --title or fewer names in --cover")
    _, zoom, w, h, lines, big, head, foot, rows = best
    tones = ground_of(heroes or scenes)
    picture = Image.new("RGBA", (w, h), tones[0])
    if scenes and not heroes:
        scene = scenes[0]
        times = max(1, -(-w // scene.width), -(-h // scene.height))
        scene = _enlarge(scene, times)
        left, top = (scene.width - w) // 2, scene.height - h
        picture.alpha_composite(scene.crop((left, top, left + w, top + h)))
    else:
        middle = head + (h - head - foot) / 2
        for y in range(h):
            for x in range(w):
                far = math.hypot((x - w / 2) / (w * 0.62), (y - middle) / (h * 0.5))
                picture.putpixel((x, y), tones[3 if far < 0.45 else 2 if far < 0.72 else 1 if far < 1 else 0])
    ink, paper = parse_color("#17141f"), parse_color("#fff6e0")
    y = 5
    for line in lines:
        y += _write(picture, line, w // 2, y, paper, ink, big) - big
    spare = h - head - foot - sum(max(image.height for image in row) for row in rows)
    gap = spare / (len(rows) + 1)
    y = head + gap
    for row in rows:
        tall = max(image.height for image in row)
        room = w - 12 - sum(image.width for image in row)
        between = min(room / (len(row) + 1), 14)
        x = (w - sum(image.width for image in row) - between * (len(row) - 1)) / 2
        for image in row:
            picture.alpha_composite(image, (round(x), round(y) + (tall - image.height) // 2))
            x += image.width + between
        y += tall + gap
    _write(picture, subtitle, w // 2, h - foot + 1, paper, ink)
    path.parent.mkdir(parents=True, exist_ok=True)
    _enlarge(picture, zoom).crop((0, 0, *COVER)).convert("RGB").save(path)


def _rows(images, width, height, gap=4):
    """Share the images among as few even rows as fit, or None when they do not."""
    for count in range(1, len(images) + 1):
        ends = [k * len(images) // count for k in range(count + 1)]
        rows = [images[a:b] for a, b in zip(ends, ends[1:])]
        if (all(sum(image.width + gap for image in row) <= width for row in rows)
                and sum(max(image.height for image in row) + gap for row in rows) <= height):
            return rows
    return [] if not images else None


def flow(path: Path, images, zoom, ground, labels=None, width=1200) -> None:
    """Pictures side by side in rows, enlarged by a whole number, with an optional name under each."""
    placed, x, y, tall = [], 0, 0, 0
    for k, image in enumerate(images):
        big = _enlarge(image, zoom if image.width * zoom <= width else max(1, width // image.width))
        label = render_bitmap_text(labels[k], font="5x7", scale=2, padding=0) if labels else None
        w = max(big.width, label.width if label else 0) + 6 * zoom
        h = big.height + 6 * zoom + (18 if label else 0)
        if x and x + w > width:
            x, y, tall = 0, y + tall, 0
        placed.append((big, label, x, y, w, h))
        x, tall = x + w, max(tall, h)
    sheet = Image.new("RGBA", (max(x + w for *_, x, _, w, _ in placed), y + tall), ground)
    for big, label, x, y, w, _ in placed:
        sheet.alpha_composite(big, (x + (w - big.width) // 2, y + 3 * zoom))
        if label:
            sheet.alpha_composite(label, (x + (w - label.width) // 2, y + 5 * zoom + big.height))
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(path)


def _used(drawing):
    """The part of the cell that some frame uses: the air that a sword needs in one act is not worth showing in all of them."""
    boxes = [box for box in (frame.getbbox() for frame in drawing.frames) if box]
    return min(box[0] for box in boxes), min(box[1] for box in boxes), max(box[2] for box in boxes), max(box[3] for box in boxes)


def _strip(drawing, most=8):
    """A few frames in order, on one picture. A character shows the strongest pose of each act."""
    rest, count = drawing.frames[0], min(most, len(drawing.frames))
    frames = [drawing.frames[k * len(drawing.frames) // count] for k in range(count)]
    if drawing.character:
        frames = [drawing.frames[clip["frames"][clip["hit_frame"]]] if "hit_frame" in clip else
                  rest if 0 in clip["frames"] else farthest([drawing.frames[k] for k in clip["frames"]], rest) for clip in drawing.clips.values()]
        frames = [frame.crop(_used(drawing)) for frame in frames]
    strip = Image.new("RGBA", (sum(frame.width + 2 for frame in frames) - 2, frames[0].height))
    for k, frame in enumerate(frames):
        strip.paste(frame, (k * (frame.width + 2), 0))
    return strip


def look(path: Path, drawings, scenes) -> list[str]:
    """Numbered sheet for the user to approve from. Returns the names in the order of the numbers."""
    names = [drawing.name for drawing in drawings] + [name for name, _ in scenes]
    images = [_strip(drawing) for drawing in drawings] + [scene for _, scene in scenes]
    flow(path, images, 4, parse_color(_NEUTRAL), [f"{k} {name.replace('-', ' ')}" for k, name in enumerate(names, 1)])
    return names


def _moving(drawings):
    """What fits on a board where everything plays at once."""
    return [drawing for drawing in drawings if drawing.animated and max(drawing.size) <= 64][:_ON_BOARD]


def moving_board(path: Path, drawings, ground=None) -> None:
    """Every animation at its own pace. Characters stand on the floor of their slot and the rest float in the middle."""
    moving = _moving(drawings)
    boxes = [_used(drawing) for drawing in moving]
    side = max(max(right - left, bottom - top) for left, top, right, bottom in boxes)
    takes = []
    for drawing, box in zip(moving, boxes):
        frames, w, h = [], box[2] - box[0], box[3] - box[1]
        for frame in drawing.frames:
            square = Image.new("RGBA", (side, side))
            square.paste(frame.crop(box), ((side - w) // 2, side - h if drawing.character else (side - h) // 2))
            frames.append(canvas_of(square))
        takes.append((drawing.name, frames, drawing.durations, drawing.loops or drawing.character))
    columns = max(1, math.ceil(math.sqrt(len(moving) * 1.6)))
    path.parent.mkdir(parents=True, exist_ok=True)
    board(takes, path, columns=columns, zoom=max(1, min(6, 640 // (columns * (side + 4)))), ground=ground)


def screenshots(folder: Path, drawings, scenes) -> list[str]:
    """Moving picture first, then every sprite, then each scene."""
    folder.mkdir(parents=True)
    made = []
    tones = ground_of([best_frame(drawing) for drawing in drawings]) if drawings else None
    moving = _moving(drawings)
    if moving:
        moving_board(folder / "01-animations.gif", drawings, "#%02x%02x%02x" % tones[2][:3])
        made.append("01-animations.gif")
    still = [_strip(drawing) for drawing in drawings if drawing.character or not any(drawing is one for one in moving)]
    for k in range(0, len(still), _PER_SHOT):
        name = f"{len(made) + 1:02d}-sprites.png"
        flow(folder / name, still[k:k + _PER_SHOT], 5, tones[2])
        made.append(name)
    for title, scene in scenes:
        name = f"{len(made) + 1:02d}-{title}.png"
        _enlarge(scene, max(1, 960 // scene.width)).convert("RGB").save(folder / name)
        made.append(name)
    return made


def _acts_told(group) -> str:
    """Each act once, and in how many directions, instead of the twenty names of the clips."""
    pairs = [split_view(name) for drawing in group for name in drawing.clips]
    views = {view for _, view in pairs if view}
    return ", ".join(dict.fromkeys(act.replace("_", " ") for act, _ in pairs)) + (f", in {len(views)} directions" if views else "")


def contents_of(units, drawings) -> list[str]:
    """Plain counts: a buyer compares packs by them."""
    def many(count, one):
        return f"{count} {one}{'' if count == 1 else 's'}"

    lines = []
    for w, h in sorted({drawing.figure for drawing in drawings if drawing.character}):
        group = [drawing for drawing in drawings if drawing.character and drawing.figure == (w, h)]
        lines.append(f"{many(len(group), 'character')} of {w}x{h} with {many(sum(len(drawing.clips) for drawing in group), 'animation')}: {_acts_told(group)}")
    lines += [f"{many(count, 'sprite')} of {w}x{h}" for (w, h), count in
              sorted(Counter(drawing.size for drawing in drawings if not drawing.animated).items())]
    lines += [f"{many(count, 'animation')} of {w}x{h}" for (w, h), count in
              sorted(Counter(drawing.size for drawing in drawings if drawing.animated and not drawing.character).items())]
    kinds = Counter(unit.kind for unit in units)
    props = sum(1 for unit in units if unit.kind == "dungeon" for path in (unit.frozen / "files" / "props").glob("*.png") if "_strip" not in path.stem)
    return lines + [many(kinds[kind], one) + more for kind, one, more in (
        ("tileset", "tileset", ""), ("dungeon", "dungeon tileset", f" with {props} props and a level for Tiled and Godot"),
        ("landscape", "parallax background", ""), ("interface", "interface kit", "")) if kinds[kind]]


def tagline(units, drawings) -> str:
    """One short line for the cover."""
    sizes = sorted({drawing.figure for drawing in drawings})
    if not drawings or len(sizes) > 2:
        return f"{len(units)} pixel art pieces" if len(units) > 1 else "pixel art"
    what = ("characters" if all(drawing.character for drawing in drawings) else
            "animations" if all(drawing.animated for drawing in drawings) else "sprites")
    return f"{len(drawings)} pixel art {what if len(drawings) > 1 else what[:-1]} - {' and '.join(f'{w}x{h}' for w, h in sizes)}"


def _tags(units, drawings):
    sizes = [f"{w}x{h}" for (w, h), _ in Counter(drawing.figure for drawing in drawings).most_common(2)]
    kinds = {unit.kind for unit in units}
    return ["pixel-art", "2d", "sprites", *sizes, *(["characters"] if any(drawing.character for drawing in drawings) else []),
            *(["animation"] if any(drawing.animated for drawing in drawings) else []),
            *(["tileset"] if {"tileset", "dungeon"} & kinds else []), *(["dungeon"] if "dungeon" in kinds else []), *(["parallax", "backgrounds"] if "landscape" in kinds else []),
            *(["user-interface"] if "interface" in kinds else []), "godot"][:10]


def page_text(title, contents, terms, units, drawings, shots, zip_name, summary) -> str:
    """The description to paste and the choices of the itch.io form."""
    formats = ["PNG with transparent background", *(["JSON with positions and milliseconds, in the Aseprite layout", "Godot 4 SpriteFrames"]
                                                    if any(drawing.animated for drawing in drawings) else []),
               *(["Tiled .tsx and Godot 4 TileSet"] if any(unit.kind in ("tileset", "dungeon") for unit in units) else []),
               "Palette in .hex and .gpl"]
    stop = ["> **Do not publish yet:** the license is a draft. Choose one and build again with `--license`.", ""] if terms["draft"] else []
    return "\n".join([
        f"# {title}", "", *stop, "## Description to paste", "", summary or f"Pixel art for your game: {', '.join(contents)}.", "",
        "**What you get**", "", *(f"- {line}" for line in contents), "", "**Formats**", "", *(f"- {line}" for line in formats), "",
        f"**License:** {terms['short']}", "", "## The itch.io form", "",
        "- Kind of project: Downloadable. Classification: Game assets.",
        f"- Upload: `{zip_name}`. Do not mark a platform: it is not a program.",
        "- Cover image: `cover.png` (630x500).",
        f"- Screenshots, in this order: {', '.join(f'`{name}`' for name in shots)}.",
        f"- Tags: {', '.join(_tags(units, drawings))}. Prefer the tags itch.io suggests, and add the theme of the pack.",
        "- AI disclosure: itch.io requires an answer on asset pages and can remove untagged ones from search. If an AI agent designed these sprites, "
        "answer Yes and mark Graphics. The seller decides and answers for it.",
        "- Price: the seller decides.", "- Save as Draft, look at the page, and only then make it Public.", "",
        "Rules: https://itch.io/docs/creators/quality-guidelines", ""])
