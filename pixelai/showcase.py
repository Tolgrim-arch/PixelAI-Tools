"""``pixelai showcase``: the picture that sells a pack, with every sprite in its slot and one pixel density for all of them."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

from pixelai.exporter import _canvas_to_image, _rgba_to_gif_frame
from pixelai.finished import gather, names_of
from pixelai.tone_ramp import _from_oklch, to_oklch

Take = tuple[list[Image.Image], list[int]]  # the drawings of one sprite, and how many milliseconds each one stays
GROUND = "#22242e"
ROOM = 3  # around a sprite: one pixel of ground, one of border and one of air
WIDE = 1.4  # width against height of a sheet when nobody gives its size
MOST_PIXELS = 80_000_000  # of all the pictures together, once enlarged
MOST_PICTURES = 160
STEPS = (20, 40, 60, 100)  # ms between two looks at the clock; a long set needs a slower one
LONGEST = 8000  # ms until every sprite starts again at once
REST, TURN = 300, 120  # a drawing that stays this long is a rest, and then the sprites take turns, one slot after another


def take(path: Path, fps: int | None = None) -> Take:
    """A still, a GIF, or a strip with the times that our commands write in the .json of the same name."""
    from pixelai.filter_cli import load_image_frames

    canvases, times, _ = load_image_frames(path)
    frames, meta = [_canvas_to_image(canvas) for canvas in canvases], path.with_suffix(".json")
    if len(frames) == 1 and meta.is_file():
        cells = json.loads(meta.read_text(encoding="utf-8-sig")).get("frames")
        if isinstance(cells, list) and cells and all(isinstance(cell, dict) and {"x", "y", "w", "h"} <= cell.keys() for cell in cells):
            frames = [frames[0].crop((cell["x"], cell["y"], cell["x"] + cell["w"], cell["y"] + cell["h"])) for cell in cells]
            times = [cell.get("duration_ms", 125) for cell in cells]
    return frames, [round(1000 / fps)] * len(frames) if fps else times


def _best_still(frames: list[Image.Image], times: list[int]) -> Image.Image:
    """The drawing that shows the most of the sprite, and then the one that stays longest: the peak of an explosion, a sword at rest."""
    return max(zip(frames, times), key=lambda one: (sum(alpha > 0 for alpha in one[0].getchannel("A").tobytes()), one[1]))[0]


def _columns(count: int, cell: tuple[int, int], fit: tuple[int, int] | None) -> int:
    """The grid with the biggest sprites inside a fixed size, or one that is a little wider than tall. Then, few empty slots."""
    def cost(columns):
        rows = -(-count // columns)
        empty = (columns * rows - count) / count
        if fit:
            return -min(fit[0] // (columns * cell[0]), fit[1] // (rows * cell[1])), empty
        return empty + abs(columns - ideal) / ideal, 0

    ideal = math.sqrt(count * WIDE * cell[1] / cell[0])
    return min(range(1, count + 1), key=cost)


def _tones(ground: str) -> tuple:
    """The ground, the inside of a slot and its border: three steps of one color, away from its own end of the scale."""
    from pixelai.color import parse_color

    base = parse_color(ground)
    light, chroma, hue = to_oklch(base)
    way = 1 if light < 0.55 else -1
    return base, _from_oklch(light + way * 0.05, chroma, hue), _from_oklch(light + way * 0.13, chroma, hue)


def _slots(rows: list[int], cell: tuple[int, int], tones, centered: bool) -> tuple[Image.Image, list[tuple[int, int]]]:
    """Empty slots, ``rows[k]`` of them in row k, and the corner of each one. One pixel here is one pixel of a sprite."""
    w, h = cell
    ground, inside, border = tones
    sheet = Image.new("RGBA", (max(rows) * w, len(rows) * h), ground)
    draw, spots = ImageDraw.Draw(sheet), []
    for row, count in enumerate(rows):
        for column in range(count):
            x, y = column * w + ((max(rows) - count) * w // 2 if centered else 0), row * h
            draw.rectangle((x + 1, y + 1, x + w - 2, y + h - 2), fill=inside, outline=border)
            spots.append((x, y))
    return sheet, spots


def _filled(sheet: Image.Image, spots, cell, sprites) -> Image.Image:
    out = sheet.copy()
    for (x, y), sprite in zip(spots, sprites):
        out.alpha_composite(sprite, (x + (cell[0] - sprite.width) // 2, y + (cell[1] - sprite.height) // 2))
    return out


def _clock(times: list[list[int]], late: list[int]) -> list[tuple[tuple[int, ...], int]]:
    """Which drawing of each sprite is on screen and for how long, until all of them can start again."""
    lengths = [sum(one) for one in times]
    whole = math.lcm(*lengths)
    if whole > LONGEST:
        whole = max(2400, 2 * max(lengths))

    def drawing(one, now):
        for k, stays in enumerate(one):
            if now < stays:
                return k
            now -= stays
        return 0

    for step in STEPS:
        shown: list[list] = []
        for now in range(0, whole, step):
            seen = tuple(drawing(one, (now + wait) % length) for one, wait, length in zip(times, late, lengths))
            if shown and shown[-1][0] == seen:
                shown[-1][1] += step
            else:
                shown.append([seen, step])
        if len(shown) <= MOST_PICTURES:
            break
    return [(seen, stays) for seen, stays in shown]


def _grown(small: Image.Image, scale: int, fit: tuple[int, int] | None, ground) -> Image.Image:
    """Enlarge by a whole number and, for a fixed size, center the result on more ground."""
    big = small.resize((small.width * scale, small.height * scale), Image.Resampling.NEAREST)
    if not fit or big.size == fit:
        return big
    out = Image.new(big.mode, fit, ground)
    if big.mode == "P":
        out.putpalette(big.getpalette())
    out.paste(big, ((fit[0] - big.width) // 2, (fit[1] - big.height) // 2))
    return out


def showcase(takes: list[Take], path, scale: int = 4, columns: int | None = None, fit: tuple[int, int] | None = None, ground: str = GROUND) -> dict:
    """Draw every take on one sheet: a .gif where all of them move at their own pace, or a .png.

    The .png has one slot for each still. When something moves, each sprite gets a row with its drawings in order,
    unless ``fit`` fixes the size: then one slot shows the best drawing.
    """
    path, tones = Path(path), _tones(ground)
    kind = path.suffix.lower()
    if kind not in (".png", ".gif"):
        raise ValueError(f"-o {path}: use a .png for a still sheet or a .gif where the sprites move")
    widest, tallest = (max(getattr(frame, side) for frames, _ in takes for frame in frames) for side in ("width", "height"))
    cell = widest + 2 * ROOM, tallest + 2 * ROOM
    reel = kind == ".png" and not fit and any(len(frames) > 1 for frames, _ in takes)
    if reel:
        rows = [len(frames) for frames, _ in takes]
    else:
        across = min(columns or _columns(len(takes), cell, fit), len(takes))
        rows = [min(across, len(takes) - start) for start in range(0, len(takes), across)]
    if fit:
        scale = min(fit[0] // (max(rows) * cell[0]), fit[1] // (len(rows) * cell[1]))
        if scale < 1:
            raise ValueError(f"{len(takes)} sprites do not fit in {fit[0]}x{fit[1]} at their own size. Choose the best ones: a cover needs from 6 to 20")
        spare = min(fit[0] // scale // max(rows) - cell[0], fit[1] // scale // len(rows) - cell[1]) // 2
        cell = cell[0] + 2 * spare, cell[1] + 2 * spare  # what is left over goes to the slots, not to the margins
    size = fit or (max(rows) * cell[0] * scale, len(rows) * cell[1] * scale)

    shown = [((0,) * len(takes), 0)]
    if kind == ".gif":
        turns = [(k // max(rows) + k % max(rows)) * TURN if max(times) >= REST and len(times) > 1 else 0 for k, (_, times) in enumerate(takes)]
        shown = _clock([times for _, times in takes], turns)
    if size[0] * size[1] * len(shown) > MOST_PIXELS:
        raise ValueError(f"the showcase would be {size[0]}x{size[1]} with {len(shown)} pictures, because the largest sprite is "
                         f"{widest}x{tallest}. Leave out what is not a sprite, or give a lower --scale")

    sheet, spots = _slots(rows, cell, tones, centered=not reel)
    path.parent.mkdir(parents=True, exist_ok=True)
    if kind == ".png":
        sprites = [frame for frames, _ in takes for frame in frames] if reel else [_best_still(*one) for one in takes]
        _grown(_filled(sheet, spots, cell, sprites), scale, fit, tones[0]).save(path)
    else:
        pictures = []
        for seen, _ in shown:
            small = _rgba_to_gif_frame(_filled(sheet, spots, cell, [frames[k] for k, (frames, _) in zip(seen, takes)]))
            pictures.append(_grown(small, scale, fit, small.getpixel((0, 0))))  # the corner is always ground
        # Nothing is transparent, so each picture only stores what changed: a store page has a limit of weight.
        pictures[0].save(path, save_all=True, append_images=pictures[1:], duration=[stays or 100 for _, stays in shown], loop=0, disposal=1)
    return {"image": str(path.resolve()), "width": size[0], "height": size[1], "scale": scale, "columns": max(rows),
            "sprites": len(takes), "pictures": len(shown)}


def register(sub) -> None:
    parser = sub.add_parser(
        "showcase", help="One picture with a whole pack, for the store page: a .png sheet, or a .gif where everything moves.",
        description="Put finished sprites in slots, all at the same pixel density. Give files, the folder of a pack, or the folder that holds "
                    "one folder for each sprite. A folder counts each sprite once, as its GIF or else as its PNG, and leaves films and reviews out. "
                    "In a .gif every sprite keeps its own times. The cover of a page on itch.io: --fit 630x500.")
    parser.add_argument("sources", nargs="+", help="PNG, GIF or strips with their .json, or folders of them.")
    parser.add_argument("-o", "--output", required=True, help=".png or .gif. A .png of animations shows the drawings of each one in a row.")
    parser.add_argument("--scale", type=int, default=4, help="Whole number that enlarges the sheet (default: 4). --fit chooses its own.")
    parser.add_argument("--columns", type=int, default=None, help="Sprites in a row (default: a sheet a little wider than tall).")
    parser.add_argument("--fit", default=None, metavar="WxH", help="Exact size of the picture. The sprites grow as much as a whole number allows.")
    parser.add_argument("--ground", default=GROUND, metavar="COLOR", help=f"Color behind the slots (default: {GROUND}). Use a light one for dark sprites.")
    parser.add_argument("--fps", type=int, default=None, help="The same time for every drawing (default: the times of each sprite).")

    def run(args: argparse.Namespace) -> int:
        from pixelai.filter_cli import _parse_wh

        if args.scale < 1 or (args.columns is not None and args.columns < 1) or (args.fps is not None and args.fps < 1):
            raise ValueError("--scale, --columns and --fps start at 1")
        paths = gather(args.sources, (".gif", ".png"))
        found = showcase([take(path, args.fps) for path in paths], args.output, args.scale, args.columns, _parse_wh(args.fit) if args.fit else None, args.ground)
        print(json.dumps({"ok": True, "schema_version": 1, "command": "showcase", **found, "sprites": names_of(paths),
                          "next": "Open it. A buyer sees it small first: the best sprites go in the first row, and nothing may be hard to read on this ground."},
                         ensure_ascii=True))
        return 0

    parser.set_defaults(func=run)
