"""``pixelai tileset``: two grounds or a place with walls in, a tileset ready for Tiled and Godot out."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
from xml.sax.saxutils import quoteattr

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.color import RGBA
from pixelai.exporter import _canvas_to_image, _flat, _rgba_to_gif_frame as gif_frame
from pixelai.ground import GROUNDS, tones_of
from pixelai.ground_tiles import ALTERNATES, CORNERS, SIZES, order, paint_tile
from pixelai.mood import mood_name, split_mood
from pixelai.palettes import get_palette, palette_in
from pixelai.repaint import recolor
from pixelai.scene_library import LIQUIDS, place_spec
from pixelai.world_ops import FRAMES
from pixelai.world_request import MOVING, THEMES, pair_in, place_in, room_in

COLUMNS, ROWS = 4, 6  # 16 border tiles, then four versions of each full ground
WEIGHTS = (6, 3, 3, 1)  # the quiet version leads, and the others come often enough to hide its repetition
UPPER, LOWER = 15, 0


def _image(pixels: list[RGBA], w: int, h: int) -> Image.Image:
    image = Image.new("RGBA", (w, h))
    image.putdata(pixels)
    return image


def tile_plan() -> list[tuple[int, int]]:
    """(mask, variant) of every cell of the sheet, row by row."""
    return [(mask, 0) for mask in range(16)] + [(UPPER, v) for v in range(ALTERNATES)] + [(LOWER, v) for v in range(ALTERNATES)]


def build_sheets(upper: str, lower: str, n: int, *, seed=0, frames=1, tones=None) -> list[Image.Image]:
    """One sheet of 4 x 6 tiles for each frame."""
    still: dict = {}
    sheets = []
    for frame in range(frames):
        sheet = Image.new("RGBA", (COLUMNS * n, ROWS * n))
        for k, (mask, variant) in enumerate(tile_plan()):
            fixed = mask == UPPER and not GROUNDS[upper].animated
            tile = still.get((mask, variant)) if fixed else None
            if tile is None:
                tile = _image(paint_tile(upper, lower, n, mask, seed=seed, variant=variant, phase=frame / frames, tones=tones), n, n)
                still[mask, variant] = tile
            sheet.paste(tile, (k % COLUMNS * n, k // COLUMNS * n))
        sheets.append(sheet)
    return sheets


def sample_corners(wide: int, tall: int, seed: int) -> list[list[bool]]:
    """Blobs of upper ground on a grid of corners, with every border shape somewhere in it."""
    best, most = [], -1
    for attempt in range(60):
        luck = random.Random(f"{seed}:{attempt}")
        raw = [[luck.random() for _ in range(wide + 1)] for _ in range(tall + 1)]
        grid = [[sum(raw[min(tall, max(0, y + b))][min(wide, max(0, x + a))] * (2 if a == b == 0 else 1)
                     for a in (-1, 0, 1) for b in (-1, 0, 1)) / 10 > 0.5 for x in range(wide + 1)] for y in range(tall + 1)]
        kinds = len({mask_at(grid, x, y) for y in range(tall) for x in range(wide)})
        if kinds > most:
            best, most = grid, kinds
        if most == 16:
            break
    return best


def mask_at(grid: list[list[bool]], x: int, y: int) -> int:
    return sum(bit for bit, dx, dy in CORNERS if grid[y + dy][x + dx])


def sample_ids(grid: list[list[bool]], seed: int) -> list[list[int]]:
    luck = random.Random(seed + 1)
    ids = []
    for y in range(len(grid) - 1):
        row = []
        for x in range(len(grid[0]) - 1):
            mask = mask_at(grid, x, y)
            start = {UPPER: 16, LOWER: 16 + ALTERNATES}.get(mask)
            row.append(mask if start is None else start + luck.choices(range(ALTERNATES), WEIGHTS)[0])
        ids.append(row)
    return ids


def lay(sheet: Image.Image, ids: list[list[int]], n: int) -> Image.Image:
    """Build a map only from tiles of the sheet, as a game would."""
    scene = Image.new("RGBA", (len(ids[0]) * n, len(ids) * n))
    for y, row in enumerate(ids):
        for x, k in enumerate(row):
            u, v = k % COLUMNS * n, k // COLUMNS * n
            scene.paste(sheet.crop((u, v, u + n, v + n)), (x * n, y * n))
    return scene


def _weight(k: int) -> float:
    return WEIGHTS[(k - 16) % ALTERNATES] / WEIGHTS[0] if k >= 16 else 1


def tiled_tsx(name: str, upper: str, lower: str, n: int, frames: int, colors: dict[str, RGBA]) -> str:
    """Tiled tileset with a corner Wang set, so the terrain brush works as soon as the file is added."""
    wide = COLUMNS * frames
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             f'<tileset version="1.10" name={quoteattr(name)} tilewidth="{n}" tileheight="{n}" tilecount="{wide * ROWS}" columns="{wide}">',
             f' <image source="tileset.png" width="{wide * n}" height="{ROWS * n}"/>']
    ids = [k // COLUMNS * wide + k % COLUMNS for k in range(COLUMNS * ROWS)]
    for k, tile in enumerate(ids):
        steps = ""
        if frames > 1:
            steps = "<animation>" + "".join(f'<frame tileid="{tile + COLUMNS * f}" duration="140"/>' for f in range(frames)) + "</animation>"
        if steps or _weight(k) != 1:
            lines.append(f' <tile id="{tile}" probability="{_weight(k):.3g}">{steps}</tile>')
    lines.append(f' <wangsets><wangset name={quoteattr(name)} type="corner" tile="-1">')
    for ground in (upper, lower):
        lines.append(f'  <wangcolor name={quoteattr(ground)} color="#%02x%02x%02x" tile="-1" probability="1"/>' % colors[ground][:3])
    for k, (mask, _) in enumerate(tile_plan()):
        if k in (UPPER, LOWER):
            continue  # the same tile comes again among the full versions
        nw, ne, se, sw = (1 if mask & bit else 2 for bit, _, _ in CORNERS)
        lines.append(f'  <wangtile tileid="{ids[k]}" wangid="0,{ne},0,{se},0,{sw},0,{nw}"/>')
    return "\n".join([*lines, " </wangset></wangsets>", "</tileset>", ""])


def godot_tres(upper: str, lower: str, n: int, frames: int, colors: dict[str, RGBA]) -> str:
    """Godot 4 TileSet with one corner terrain set. Expects tileset.png in the same folder of the project."""
    lines = ['[gd_resource type="TileSet" load_steps=3 format=3]', "",
             '[ext_resource type="Texture2D" path="tileset.png" id="1"]', "",
             '[sub_resource type="TileSetAtlasSource" id="1"]', 'texture = ExtResource("1")', f"texture_region_size = Vector2i({n}, {n})"]
    corners = ("top_left_corner", "top_right_corner", "bottom_right_corner", "bottom_left_corner")
    for k, (mask, _) in enumerate(tile_plan()):
        cell = f"{k % COLUMNS}:{k // COLUMNS}"
        if frames > 1:
            lines += [f"{cell}/animation_columns = {frames}", f"{cell}/animation_separation = Vector2i({COLUMNS - 1}, 0)", f"{cell}/animation_speed = 7.0"]
            lines += [f"{cell}/animation_frame_{f}/duration = 1.0" for f in range(frames)]
        lines.append(f"{cell}/0 = 0")
        if k in (UPPER, LOWER):
            continue
        lines += [f"{cell}/0/terrain_set = 0", f"{cell}/0/terrain = {0 if mask else 1}"]
        lines += [f"{cell}/0/terrains_peering_bit/{name} = {0 if mask & bit else 1}" for name, (bit, _, _) in zip(corners, CORNERS)]
        if _weight(k) != 1:
            lines.append(f"{cell}/0/probability = {_weight(k):.3g}")
    lines += ["", "[resource]", f"tile_size = Vector2i({n}, {n})", "terrain_set_0/mode = 1"]
    for k, ground in enumerate((upper, lower)):
        r, g, b = (f"{v / 255:.3f}" for v in colors[ground][:3])
        lines += [f'terrain_set_0/terrain_{k}/name = "{ground}"', f"terrain_set_0/terrain_{k}/color = Color({r}, {g}, {b}, 1)"]
    return "\n".join([*lines, 'sources/0 = SubResource("1")', ""])


def _recolored(sheets: list[Image.Image], mood, palette) -> list[Image.Image]:
    """Every sheet at another hour or with another palette, all with the same table of colors, so tiles still meet and water does not flicker."""
    frames = []
    for sheet in sheets:
        frame = Canvas(*sheet.size)
        frame.pixels = _flat(sheet)
        frames.append(frame)
    recolor(frames, list(get_palette(palette).values()) if palette else None, mood)
    return [_canvas_to_image(frame) for frame in frames]


def _main_color(sheet: Image.Image, n: int, tile: int) -> RGBA:
    """The color that rules a whole tile, for the brush of the engine."""
    x, y = tile % COLUMNS * n, tile // COLUMNS * n
    return max(sheet.crop((x, y, x + n, y + n)).getcolors(n * n))[1]


def make_tileset(first: str, second: str, output, n=None, *, seed=0, animate=False, colors=None, mood=None, palette=None) -> dict:
    from pixelai.tileqa import diagnose_tiles

    upper, lower = order(first, second)
    n = n or (32 if {upper, lower} & {"sea", "cobble"} else 16)
    if n not in SIZES:
        raise ValueError(f"--tile-size must be one of {', '.join(map(str, SIZES))}")
    unknown = set(colors or {}) - {upper, lower}
    if unknown:
        raise ValueError(f"--color {sorted(unknown)[0]} is not in this tileset; it has {upper} and {lower}")
    out = Path(output)
    if (out / "tileset.png").exists():
        raise ValueError(f"{out / 'tileset.png'} already exists; choose a new directory")
    if animate and not any(GROUNDS[name].animated for name in (upper, lower)):
        raise ValueError(f"nothing moves in {upper} and {lower}; --animate needs water, sea, swamp or lava")
    tones = {name: tones_of(name, color) for name, color in (colors or {}).items()}
    frames = FRAMES if animate else 1
    sheets = build_sheets(upper, lower, n, seed=seed, frames=frames, tones=tones)
    if mood or palette:
        sheets = _recolored(sheets, mood, palette)
    out.mkdir(parents=True, exist_ok=True)
    strip = Image.new("RGBA", (COLUMNS * n * frames, ROWS * n))
    for f, sheet in enumerate(sheets):
        strip.paste(sheet, (f * COLUMNS * n, 0))
    strip.save(out / "tileset.png")
    sheets[0].crop((0, 0, COLUMNS * n, COLUMNS * n)).save(out / "atlas.png")
    main = {name: (tones.get(name) or tones_of(name))["base"] for name in (upper, lower)}
    if mood or palette:
        main = {name: _main_color(sheets[0], n, tile) for name, tile in ((upper, UPPER), (lower, LOWER))}
    (out / "tileset.tsx").write_text(tiled_tsx(f"{upper}-{lower}", upper, lower, n, frames, main), encoding="utf-8")
    (out / "tileset.tres").write_text(godot_tres(upper, lower, n, frames, main), encoding="utf-8")
    ids = sample_ids(sample_corners(max(8, 384 // n), max(6, 240 // n), seed), seed)
    zoom = 2
    scenes = [lay(sheet, ids, n) for sheet in sheets]
    scenes = [scene.resize((scene.width * zoom, scene.height * zoom), Image.Resampling.NEAREST) for scene in scenes]
    scenes[0].save(out / "preview.png")
    if frames > 1:
        flat = [gif_frame(scene) for scene in scenes]
        flat[0].save(out / "preview.gif", save_all=True, append_images=flat[1:], duration=140, loop=0)
    diagnose_tiles(out / "atlas.png", out / "qa", mode="wang16", tile_size=n, seed=seed)
    files = {"tileset": "tileset.png", "atlas": "atlas.png", "tiled": "tileset.tsx", "godot": "tileset.tres", "preview": "preview.png", "seams": "qa/seams.json"}
    if frames > 1:
        files["animation"] = "preview.gif"
    return {"ok": True, "schema_version": 1, "command": "tileset", "upper": upper, "lower": lower, "tile_size": n, "frames": frames, **({"mood": mood} if mood else {}),
            **({"palette": palette} if palette else {}),
            "layout": "4 columns. Rows 0-3: masks 0-15 (NW 1, NE 2, SE 4, SW 8 = upper ground). Row 4: upper ground x4. Row 5: lower ground x4."
                      + (" Each further frame is 4 columns to the right." if frames > 1 else ""),
            "files": {key: str((out / name).resolve()) for key, name in files.items()},
            "next": "Open preview.png: it uses only these tiles. Judge it at native size with a character on top. Try another --seed for other "
                    "borders, or --color GROUND=#RRGGBB. To paint a scene instead of tiles: pixelai guide --op terrain."}


def from_request(words: list[str], output, size: int | None = None, *, seed=0, animate=False, colors=None, mood=None, palette=None, plan=None) -> dict:
    """The set that a request names: a place with walls and its props, or two grounds."""
    words, hour = split_mood(words, THEMES)
    look = {"seed": seed, "animate": animate or bool(MOVING & set(words)), "mood": mood or hour, "palette": palette}
    room = room_in(words)
    if room or plan:
        from pixelai.room_files import make_room, read_plan

        fields, ignored = room or room_in(["mazmorra"])
        first = next(iter(fields["liquids"] or ["pit"]))
        spec = read_plan(plan) if plan else place_spec("dungeon", moving=look["animate"], liquid=first if first in LIQUIDS else None)
        result = make_room(output, spec, n=size or 16, **{**look, **fields, "colors": {**fields["colors"], **(colors or {})}})
        return {**result, "warnings": [f"Not drawn from the request: {', '.join(ignored)}."]} if ignored else result
    pair = pair_in(words)
    if pair is None:
        cave = place_in(words) == "cave"
        raise ValueError("A cave has no loose tiles yet: pixelai new paints the whole map, and \"mazmorra\" is the place that comes in tiles" if cave else
                         f"No ground named in {' '.join(words)!r}. Known grounds: {', '.join(GROUNDS)}. A place with walls: mazmorra, cripta, castillo, muro")
    return make_tileset(*pair, output, size, colors=colors, **look)


def _colors(pairs: list[str]) -> dict[str, str]:
    out = {}
    for pair in pairs:
        name, _, color = pair.partition("=")
        if not color:
            raise ValueError(f"--color expects GROUND=#RRGGBB, not {pair!r}")
        out[name.strip()] = color.strip()
    return out


def register(sub) -> None:
    parser = sub.add_parser("tileset", help="Make the tiles of two grounds, or of a dungeon with its props and a level, ready for Tiled and Godot, from a short request.",
                            description="Two grounds give the 16 borders between them. A place with walls (mazmorra, dungeon, cripta, castillo, muro) gives walls, floors, "
                                        "canals and pits, its props with their feet and lights, and a level that opens in Tiled and in Godot. Grounds: " + ", ".join(GROUNDS) + ".")
    parser.add_argument("description", help='Two grounds, or a place with walls, in English or Spanish, e.g. "hierba y agua", "beach", "stone path on grass", '
                                            '"mazmorra con lava", "pared de ladrillo", "castle with planks floor".')
    parser.add_argument("-o", "--output", required=True, help="New directory for the sheet, engine files and previews.")
    parser.add_argument("--tile-size", type=int, choices=SIZES, help="Tile side in pixels (default: 16; 32 when cobble or sea take part, so their shapes fit).")
    parser.add_argument("--seed", type=int, default=0, help="Another number gives other borders and marks.")
    parser.add_argument("--color", action="append", default=[], metavar="GROUND=#RRGGBB", help="Recolor one ground, or the wall, as a family; repeat for the other.")
    parser.add_argument("--animate", action="store_true", help=f"Loop water, sea, swamp, lava and flames in {FRAMES} frames.")
    parser.add_argument("--mood", metavar="HOUR", help="Hour or weather of the whole set (dawn, sunset, dusk, night, overcast, fog, cave). "
                                                       "Naming it in the request works too: \"hierba y agua de noche\".")
    parser.add_argument("--palette", metavar="NAME|FILE", help="Repaint the whole set with a palette: a name from pixelai palette list or a file.")
    parser.add_argument("--plan", metavar="FILE", help="For a place with walls: your own level, as a text with a letter for each cell (# wall, . floor, w water, v lava, o pit) "
                                                       "or the spec.json of a map with its props.")
    parser.add_argument("--json", action="store_true", help="Use JSON for errors; results are always JSON.")

    def run(args: argparse.Namespace) -> int:
        from pixelai.subject import words_of

        named, description = palette_in(args.description)
        print(json.dumps(from_request(words_of(description), args.output, args.tile_size, seed=args.seed, animate=args.animate, colors=_colors(args.color),
                                      mood=mood_name(args.mood) if args.mood else None, palette=args.palette or named, plan=args.plan)))
        return 0

    parser.set_defaults(func=run)
