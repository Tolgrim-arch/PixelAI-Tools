"""``pixelai tileset "mazmorra"``: a dungeon in pieces, and a level made of them.

The folder that comes out has the sheet of tiles with its files for Tiled and Godot, every prop in a file of its own, the table
that lays the tiles in any engine, and a level to open and go on from. The level is the finished dungeon, or the plan of the user.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
import json
from pathlib import Path
import shutil
from typing import Any, Iterable

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.color import RGBA
from pixelai.exporter import _canvas_to_image, _flat, _rgba_to_gif_frame as gif_frame
from pixelai.ground import GROUNDS, tones_of
from pixelai.ground_tiles import LEGEND, SIZES
from pixelai.kerbs import FLOOR
from pixelai.layout_check import LOW
from pixelai.level_files import BEAT, PAINTER, Level, Light, Picture, Thing, godot_level, godot_tiles, light_of, tiled_level, tiled_props, tiled_tiles
from pixelai.mood import apply_mood
from pixelai.palettes import get_palette
from pixelai.repaint import recolor
from pixelai.resources import library_root
from pixelai.room_tiles import COLUMNS, Kit, build_kit, kinds_of, lay, table_of
from pixelai.scene_library import PLACES
from pixelai.scenery import KINDS, draw_scenery
from pixelai.scenery_brush import Lamp
from pixelai.walls import MARKS, RAISED, wall_tones
from pixelai.world_ops import FRAMES, shining, shore_lamps

KINDS_OF_ROOM = ("door", "torch", "banner", "web", "stairs", "rug", "bridge", "chest", "brazier", "candles", "pillar", "statue", "urn", "bones", "rubble",
                 "barrel", "crate", "crystal", "stalagmite")
TWINS = 3  # drawings of one kind that go into the set, when its seed changes them
ZOOM = 2
HOUR = "cave"  # the light of the level where nobody asks for another
NEXT = ("Open preview.png: it is made only of these tiles and props, by day and with its own lights. To lay your own level, edit plan.txt (# wall, . floor, w water, "
        "v lava, o pit) and run the same request with --plan plan.txt in a new directory, or give --plan the spec.json of a map with its props. "
        "README.txt tells how to use the set in Tiled, in Godot and, with autotile.json, in any other engine.")


# --- props -------------------------------------------------------------------------------------------------------------

def _picture(name: str, op: dict[str, Any], frames: int) -> Picture:
    """A prop on a cell of its own, with the shade under it, and where its light is."""
    prop = KINDS[op["kind"]]
    w, h = (int(op.get(side, native)) for side, native in zip("wh", prop.size))
    steps, drawn = frames if prop.moves else 1, []
    for frame in range(steps):
        canvas = Canvas(w, h)
        draw_scenery(canvas, 0, 0, {}, {**op, "shadow": "contact", "animate": steps > 1}, frame, steps)
        drawn.append(canvas)
    lamps = tuple(Lamp(*item["at"], item["radius"], item["tint"]) for item in drawn[0].attachments if item.get("type") == "lamp")
    solid = prop.place == "stands" and op["kind"] not in LOW
    return Picture(name, [_canvas_to_image(canvas) for canvas in drawn], prop.place, (prop.foot[0] or w / 2 - 2, max(2.0, 1.5 * prop.foot[1])) if solid else (0, 0), lamps)


def _pixels(picture: Picture) -> bytes:
    return picture.frames[0].tobytes() + bytes(str(picture.size), "ascii")


class Props:
    """The pictures of a set by name. Two ops that draw the same pixels share one."""

    def __init__(self, frames: int = 1):
        self.frames, self.found, self.by_look = frames, {}, {}

    def name_of(self, op: dict[str, Any]) -> str:
        kind, build = op["kind"], op.get("build")
        own = [str(op[side]) for side, native in zip("wh", KINDS[kind].size) if op.get(side, native) != native or kind in ("rug", "bridge") and side in op]
        base = "-".join([kind, *([build] if build else []), *(["x".join(own)] if own else [])])
        picture = _picture(base, op, self.frames)
        if _pixels(picture) in self.by_look:
            return self.by_look[_pixels(picture)]
        name = next(name for name in (base, *(f"{base}-{k}" for k in range(2, 99))) if name not in self.found)
        self.found[name] = replace(picture, name=name)
        self.by_look[_pixels(picture)] = name
        return name

    def add_set(self, kinds: Iterable[str]) -> None:
        for kind in kinds:
            for fields in [{"build": build} for build in KINDS[kind].builds] or [{"seed": seed} for seed in range(TWINS)]:
                self.name_of({"kind": kind, **fields})


# --- the level ---------------------------------------------------------------------------------------------------------

def read_plan(path: str | Path) -> dict[str, Any]:
    """A plan as the ops of a spec: a text file with a letter for each cell, or the spec.json of a map with its props."""
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"{path} does not exist. A plan is a text file with a letter for each cell (# wall, . floor, w water, v lava, o pit) or the spec.json of a map")
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix == ".json":
        spec = json.loads(text)
        maps = [op for op in spec.get("ops", []) if op.get("op") == "terrain" and op.get("kind") == "map"]
        if len(maps) != 1:
            raise ValueError(f"{path} needs one terrain op of kind map; it has {len(maps)}")
        return {"ops": [maps[0], *(op for op in spec["ops"] if op.get("op") == "scenery")]}
    rows = text.strip("\r\n").splitlines()
    if not any(rows):
        raise ValueError(f"{path} is empty")
    wide = max(map(len, rows))
    return {"ops": [{"op": "terrain", "kind": "map", "rows": [row.ljust(wide, "#") for row in rows], "colors": PLACES["dungeon"].colors}]}


def _things(spec: dict[str, Any], props: Props, n: int) -> list[Thing]:
    """The props of a map in their places. With cells of another size those places are gone, so the level comes empty."""
    ground, *ops = spec["ops"]
    if ground.get("tile_size", 16) != n:
        return []
    things, (left, top) = [], (int(ground.get(side, 0)) for side in "xy")
    for op in ops:
        w, h = (int(op.get(side, native)) for side, native in zip("wh", KINDS[op["kind"]].size))
        name = props.name_of({key: value for key, value in op.items() if key not in ("op", "x", "y", "shadow", "animate")})
        things.append(Thing(name, int(op.get("x", 0)) - left + w // 2, int(op.get("y", 0)) - top + h))
    return things


def sheet_image(kit: Kit) -> Image.Image:
    n, sheet = kit.n, Image.new("RGBA", (COLUMNS * kit.n, kit.rows * kit.n))
    for number, pixels in kit.tiles.items():
        tile = Image.new("RGBA", (n, n))
        tile.putdata(pixels)
        sheet.paste(tile, (number % COLUMNS * n, number // COLUMNS * n))
    return sheet


def draw_level(level: Level, kit: Kit, sheet: Image.Image, frame: int = 0) -> Image.Image:
    """The level put together from its tiles and its props, as an engine would."""
    n, out = kit.n, Image.new("RGBA", (level.wide * kit.n, level.tall * kit.n))
    for ids in level.layers.values():
        for b, row in enumerate(ids):
            for a, tile in enumerate(row):
                if tile is not None:
                    steps = kit.moves.get(tile, (tile,))
                    x, y = steps[frame % len(steps)] % COLUMNS * n, steps[frame % len(steps)] // COLUMNS * n
                    out.alpha_composite(sheet.crop((x, y, x + n, y + n)), (a * n, b * n))
    for thing in level.flat(True) + level.flat(False):
        one = level.pictures[thing.picture]
        picture, (w, h) = one.frames[frame % len(one.frames)], one.size
        spot = Image.new("RGBA", out.size)
        spot.paste(picture, (thing.x - w // 2, thing.foot - h))
        out.alpha_composite(spot)
    return out


def _shadow_play(picture: Image.Image, shines: bool) -> Image.Image:
    """The same shape in white if it gives light, and in black if it does not."""
    flat = Image.new("RGBA", picture.size, "#fff" if shines else "#000")
    flat.putalpha(picture.getchannel("A"))
    return flat


def _shining(level: Level, kit: Kit, sheet: Image.Image, frame: int) -> Image.Image:
    """White where the level gives light, behind whatever stands in front of it."""
    n, plays = kit.n, _shadow_play(sheet, False)
    for tile in (one for tile, kind in kit.kinds.items() if kind in GROUNDS and GROUNDS[kind].glows for one in kit.moves.get(tile, (tile,))):
        plays.paste("#fff", (tile % COLUMNS * n, tile // COLUMNS * n, (tile % COLUMNS + 1) * n, (tile // COLUMNS + 1) * n))
    pictures = {name: replace(one, frames=[_shadow_play(drawn, bool(one.lamps)) for drawn in one.frames]) for name, one in level.pictures.items()}
    return draw_level(replace(level, pictures=pictures), kit, plays, frame).convert("L")


def _in_the_dark(day: Image.Image, shining: Image.Image, level: Level, hour: str) -> Image.Image:
    """The same level with only its own lights, as the scene for Godot shows it."""
    canvas = _canvas(day)
    placed = [Lamp(thing.x - one.size[0] // 2 + lamp.x, thing.foot - one.size[1] + lamp.y, lamp.radius, lamp.tint)
              for thing in level.things for one in [level.pictures[thing.picture]] for lamp in one.lamps]
    canvas.attachments = [{"type": "lamp", "at": [lamp.x, lamp.y], "radius": lamp.radius, "tint": lamp.tint} for lamp in (*placed, *level.lamps)]
    apply_mood([canvas], hour)
    return Image.composite(day, _canvas_to_image(canvas), shining)


# --- another palette or another hour -----------------------------------------------------------------------------------

def _canvas(picture: Image.Image) -> Canvas:
    canvas = Canvas(*picture.size)
    canvas.pixels = _flat(picture)
    return canvas


def _recolored(sheet: Image.Image, props: Props, glow: list[RGBA], palette, mood) -> Image.Image:
    """The sheet and the props with one table of colors for all of them, so they still belong together. The night leaves the colors of ``glow`` alone."""
    frames = [_canvas(picture) for picture in (sheet, *(frame for one in props.found.values() for frame in one.frames))]
    frames[0].attachments = [{"type": "glow", "colors": [list(color) for color in glow]}]
    recolor(frames, list(get_palette(palette).values()) if palette else None, mood)
    done = iter([_canvas_to_image(canvas) for canvas in frames])
    sheet = next(done)
    props.found = {name: replace(one, frames=[next(done) for _ in one.frames]) for name, one in props.found.items()}
    return sheet


# --- the folder --------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Room:
    """Everything that a folder is written from."""

    kit: Kit
    sheet: Image.Image
    level: Level
    lower: list[str]
    frames: int
    light: Light | None  # None for a level that is shown by day only


def _save_props(folder: Path, pictures: Iterable[Picture]) -> None:
    (folder / "props").mkdir(exist_ok=True)
    for one in pictures:
        one.frames[0].save(folder / "props" / f"{one.name}.png")
        if len(one.frames) > 1:
            strip = Image.new("RGBA", (len(one.frames) * one.size[0], one.size[1]))
            for k, frame in enumerate(one.frames):
                strip.paste(frame, (k * one.size[0], 0))
            strip.save(folder / "props" / f"{one.name}_strip{len(one.frames)}.png")


def _stacked(pictures: list[Image.Image]) -> Image.Image:
    wide, tall = pictures[0].size
    out = Image.new("RGBA", (wide * ZOOM, (tall * len(pictures) + 4 * (len(pictures) - 1)) * ZOOM), "#101014")
    for k, picture in enumerate(pictures):
        out.paste(picture.resize((wide * ZOOM, tall * ZOOM), Image.Resampling.NEAREST), (0, k * (tall + 4) * ZOOM))
    return out


def _grounds(plan: list[list[str]], liquids: Iterable[str], pit: bool) -> list[str]:
    """What the sheet needs below its floor: what was asked for, and what the plan uses."""
    if any(kind == "rock" for row in plan for kind in row):
        raise ValueError("Rock (%) has no loose tiles yet: use # for the walls of a plan, or paint the whole map with pixelai new")
    used = [kind for row in plan for kind in row if kind not in ("floor", "wall")]
    return list(dict.fromkeys([*(name for name in liquids if name != "pit"), *(name for name in used if name != "pit"), *(["pit"] if pit or "pit" in used else [])]))


def _tones(ground: dict[str, Any], colors: dict[str, str], names: set[str]) -> dict[str, dict[str, RGBA]]:
    """The tones of every ground that has a color of its own. ``colors`` comes from the request, so each one must be in the set."""
    unknown = sorted(set(colors) - names)
    if unknown:
        raise ValueError(f"--color {unknown[0]} is not in this set; it has {', '.join(sorted(names))}")
    return {name: (wall_tones if name in RAISED else tones_of)(name, color) for name, color in {**ground.get("colors", {}), **colors}.items()}


def paint_room(spec: dict[str, Any], *, n: int, floor: str, liquids: Iterable[str], pit: bool, seed: int, frames: int, colors: dict[str, str],
               mood: str | None, palette) -> Room:
    """The tiles, the props and the level of a map."""
    ground = spec["ops"][0]
    plan = kinds_of(ground["rows"], ground.get("legend"))
    lower = _grounds(plan, liquids, pit)
    tones = _tones(ground, colors, {"wall", floor, FLOOR, *lower})
    kit = build_kit(n, floor=floor, liquids=[name for name in lower if name != "pit"], pit="pit" in lower, seed=seed, frames=frames, tones=tones)
    props, sheet = Props(frames), sheet_image(kit)
    props.add_set(KINDS_OF_ROOM)
    things = _things(spec, props, n)
    if mood or palette:
        sheet = _recolored(sheet, props, [color for name in shining([lower]) for color in (tones.get(name) or tones_of(name)).values()], palette, mood)
    level = Level("level", len(plan[0]), len(plan), lay(kit, plan, seed + 1), props.found, things, "\n".join("".join(map(_letter, row)) for row in plan), shore_lamps(plan, n))
    lit = not mood and bool(level.lamps or any(props.found[thing.picture].lamps for thing in things))  # a level without lamps would only be dark
    return Room(kit, sheet, level, lower, frames, light_of(Counter(_flat(draw_level(level, kit, sheet))), HOUR) if lit else None)


def _save_views(out: Path, room: Room) -> dict[str, str]:
    """The level in every frame, by day and, where its own lights matter, in the dark."""
    views = []
    for frame in range(room.frames):
        day = draw_level(room.level, room.kit, room.sheet, frame)
        views.append(_stacked([day, _in_the_dark(day, _shining(room.level, room.kit, room.sheet, frame), room.level, HOUR)] if room.light else [day]))
    views[0].save(out / "preview.png")
    if len(views) == 1:
        return {"preview": "preview.png"}
    flat = [gif_frame(view) for view in views]
    flat[0].save(out / "preview.gif", save_all=True, append_images=flat[1:], duration=round(1000 * BEAT), loop=0)
    return {"preview": "preview.png", "animation": "preview.gif"}


def _write(out: Path, room: Room) -> dict[str, str]:
    """Put a room in a folder. Returns the name of each file by what it is for."""
    kit, level = room.kit, room.level
    out.mkdir(parents=True, exist_ok=True)
    room.sheet.save(out / "tileset.png")
    _save_props(out, level.pictures.values())
    for path in sorted((library_root() / "rooms").iterdir()):
        shutil.copyfile(path, out / path.name)
    rules = {"image": "tileset.png", "tile_size": kit.n, "columns": COLUMNS, **table_of(kit, {_letter(kind): kind for kind in ("wall", "floor", *room.lower)})}
    texts = {"tileset.tsx": tiled_tiles(kit, "dungeon"), "tileset.tres": godot_tiles(kit), "props.tsx": tiled_props(level.pictures.values()),
             "level.tmx": tiled_level(level, kit.n, COLUMNS * kit.rows, back=_void(room.sheet, kit)), "level.tscn": godot_level(level, room.light),
             "autotile.json": json.dumps(rules, separators=(",", ":")) + "\n", "plan.txt": level.plan + "\n"}
    for name, content in texts.items():
        (out / name).write_text(content, encoding="utf-8", newline="\n")
    return {"tileset": "tileset.png", "props": "props", "tiled": "level.tmx", "godot": "level.tscn", "rules": "autotile.json", "script": PAINTER, "plan": "plan.txt",
            "guide": "README.txt", **_save_views(out, room)}


def make_room(output, spec: dict[str, Any], *, n: int = 16, floor: str = FLOOR, liquids: Iterable[str] = ("water", "lava"), pit: bool = True, seed: int = 0,
              animate: bool = False, colors: dict[str, str] | None = None, mood: str | None = None, palette=None) -> dict[str, Any]:
    """Write the set and its level. ``spec`` is a map: its first op is the plan and the others are its props."""
    out = Path(output)
    if (out / "tileset.png").exists():
        raise ValueError(f"{out / 'tileset.png'} already exists; choose a new directory")
    if n not in SIZES:
        raise ValueError(f"--tile-size must be one of {', '.join(map(str, SIZES))}")
    room = paint_room(spec, n=n, floor=floor, liquids=liquids, pit=pit, seed=seed, frames=FRAMES if animate else 1, colors=colors or {}, mood=mood, palette=palette)
    files = _write(out, room)
    return {"ok": True, "schema_version": 1, "command": "tileset", "kind": "room", "floor": floor, "lower": room.lower, "tile_size": n,
            "frames": room.frames, "tiles": len(room.kit.usable), "props": len(room.level.pictures), "level": [room.level.wide, room.level.tall],
            **({"mood": mood} if mood else {}), **({"palette": palette} if palette else {}),
            "files": {key: str((out / name).resolve()) for key, name in files.items()}, "next": NEXT}


def _void(sheet: Image.Image, kit: Kit) -> RGBA:
    """The dark inside of the walls, for what is outside of a level."""
    tile = kit.rules["ground"]["wall"].choices[0].versions[0][0]
    return sheet.getpixel((tile % COLUMNS * kit.n, tile // COLUMNS * kit.n))


def _letter(kind: str) -> str:
    return next((mark for mark, name in {".": "floor", **MARKS, **LEGEND}.items() if name == kind), ".")
