"""Tiles, props and whole levels as text files that Tiled and Godot 4 open as they are.

Every path is relative, so the folder works wherever somebody copies it. Walls stop a walker in physics layer 1 and liquids in
layer 2, because a fish or a ghost may cross only one of them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import re
import struct
from typing import Any, Iterable, NamedTuple
from xml.sax.saxutils import quoteattr

from PIL import Image

from pixelai.color import RGBA
from pixelai.ground import GROUNDS
from pixelai.ground_tiles import BLOCK
from pixelai.mood import FLAT, LAMPS, RINGS, WARMTH, light_over
from pixelai.room_tiles import COLUMNS, Kit
from pixelai.scenery_brush import Lamp
from pixelai.walls import RAISED

Ids = list[list[int | None]]
PAINTER = "room_painter.gd"  # it lays the tiles again when the plan of a level changes
BEAT = 0.14  # seconds of a frame of water or fire
FADE = ((0.0, WARMTH[-1]), *((border, WARMTH[level - 1]) for border, level in RINGS))  # a lamp fades in steps, as the lamps of the maps do
QUADRANT = 8  # cells of a map that Godot draws at once, because 16 lamps at most reach each of these pieces
MIX, UNSHADED = 2, 1  # how a light joins others in Godot, and a material that the dark leaves alone


@dataclass(frozen=True)
class Picture:
    """The drawing of a prop. Many things on a level may share it."""

    name: str
    frames: list[Image.Image]
    place: str = "stands"  # or lies, or hangs
    body: tuple[float, float] = (0, 0)  # half width and depth of what stops a walker
    lamps: tuple[Lamp, ...] = ()

    @property
    def size(self) -> tuple[int, int]:
        return self.frames[0].size


class Thing(NamedTuple):
    """A prop on a level: the middle of its feet, and the line under them."""

    picture: str
    x: int
    foot: int


@dataclass
class Level:
    name: str
    wide: int
    tall: int
    layers: dict[str, Ids]
    pictures: dict[str, Picture] = field(default_factory=dict)
    things: list[Thing] = field(default_factory=list)
    plan: str = ""  # a letter for each cell, for the script that lays the tiles again
    lamps: list[Lamp] = field(default_factory=list)  # lights of the ground itself, such as the shore of lava

    def flat(self, lies: bool) -> list[Thing]:
        """What people walk on, or the rest, from back to front."""
        return sorted((thing for thing in self.things if (self.pictures[thing.picture].place == "lies") == lies), key=lambda thing: thing.foot)


def _stops(kind: str) -> str:
    """wall or liquid for what nobody walks on, or nothing."""
    return "" if kind in ("", "floor") else "wall" if kind in RAISED else "liquid"


# --- Tiled -------------------------------------------------------------------------------------------------------------

def _box(x: float, y: float, w: float, h: float) -> str:
    return f'<objectgroup draworder="index" id="2"><object id="1" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}"/></objectgroup>'


def tiled_tiles(kit: Kit, name: str) -> str:
    """The sheet for Tiled: what each tile is, what stops a walker, and the frames of water."""
    n, rows = kit.n, kit.rows
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             f'<tileset version="1.10" name={quoteattr(name)} tilewidth="{n}" tileheight="{n}" tilecount="{COLUMNS * rows}" columns="{COLUMNS}">',
             f' <image source="tileset.png" width="{COLUMNS * n}" height="{rows * n}"/>']
    often = {tile: weight / max(choice.weights) for rules in kit.rules.values() for rule in rules.values() for choice in rule.choices
             for version, weight in zip(choice.versions, choice.weights) for tile in version}
    for tile in kit.usable:
        kind, share = kit.kinds.get(tile, ""), often.get(tile, 1)
        inside = _box(0, 0, n, n) if _stops(kind) else ""
        if tile in kit.moves:
            inside += "<animation>" + "".join(f'<frame tileid="{frame}" duration="{round(1000 * BEAT)}"/>' for frame in kit.moves[tile]) + "</animation>"
        if kind or inside or share != 1:
            lines.append(f' <tile id="{tile}"' + (f' type="{kind}"' if kind else "") + (f' probability="{share:.3g}"' if share != 1 else "")
                         + (f">{inside}</tile>" if inside else "/>"))
    return "\n".join([*lines, "</tileset>", ""])


def tiled_props(pictures: Iterable[Picture]) -> str:
    """Every prop with its own picture, to be dropped on an object layer."""
    pictures = list(pictures)
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             f'<tileset version="1.10" name="props" tilewidth="{max(one.size[0] for one in pictures)}" tileheight="{max(one.size[1] for one in pictures)}" '
             f'tilecount="{len(pictures)}" columns="0">', ' <grid orientation="orthogonal" width="1" height="1"/>']
    for number, one in enumerate(pictures):
        (w, h), (rx, ry) = one.size, one.body
        lines.append(f' <tile id="{number}" type={quoteattr(one.name)}><image source={quoteattr(f"props/{one.name}.png")} width="{w}" height="{h}"/>'
                     + (_box(w / 2 - rx, h - 1 - 2 * ry, 2 * rx, 2 * ry) if rx else "") + "</tile>")
    return "\n".join([*lines, "</tileset>", ""])


def tiled_level(level: Level, n: int, tiles: int, *, back: RGBA) -> str:
    """The level for Tiled. ``tiles`` is how many the sheet holds, because the props are numbered after them."""
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             f'<map version="1.10" orientation="orthogonal" renderorder="right-down" width="{level.wide}" height="{level.tall}" tilewidth="{n}" tileheight="{n}" '
             f'infinite="0" backgroundcolor="#{back[0]:02x}{back[1]:02x}{back[2]:02x}" nextlayerid="{len(level.layers) + 3}" nextobjectid="{len(level.things) + 1}">',
             ' <tileset firstgid="1" source="tileset.tsx"/>', *([f' <tileset firstgid="{tiles + 1}" source="props.tsx"/>'] if level.pictures else [])]
    for number, (name, ids) in enumerate(level.layers.items(), 1):
        cells = ",\n".join(",".join(str(0 if tile is None else tile + 1) for tile in row) for row in ids)
        lines += [f' <layer id="{number}" name="{name}" width="{level.wide}" height="{level.tall}">', '  <data encoding="csv">', cells, "  </data>", " </layer>"]
    names, count = list(level.pictures), 0
    for number, (name, lies) in enumerate((("flat", True), ("props", False)), len(level.layers) + 1):
        lines.append(f' <objectgroup id="{number}" name="{name}">')
        for thing in level.flat(lies) if level.pictures else ():
            count, (w, h) = count + 1, level.pictures[thing.picture].size
            lines.append(f'  <object id="{count}" name={quoteattr(thing.picture)} gid="{tiles + 1 + names.index(thing.picture)}" '
                         f'x="{thing.x - w // 2}" y="{thing.foot}" width="{w}" height="{h}"/>')
        lines.append(" </objectgroup>")
    return "\n".join([*lines, "</map>", ""])


# --- Godot -------------------------------------------------------------------------------------------------------------

def _color(light: tuple[float, float, float]) -> str:
    return "Color({}, 1)".format(", ".join(f"{value:.3f}" for value in light))


def godot_tiles(kit: Kit) -> str:
    """The TileSet for Godot 4: collisions of walls and liquids, frames of water, and the ``kind`` of each tile for steps and sounds."""
    n, half = kit.n, kit.n / 2
    square = f"PackedVector2Array({-half:g}, {-half:g}, {half:g}, {-half:g}, {half:g}, {half:g}, {-half:g}, {half:g})"
    lines = ['[gd_resource type="TileSet" load_steps=4 format=3]', "", '[ext_resource type="Texture2D" path="tileset.png" id="1"]', "",
             '[sub_resource type="CanvasItemMaterial" id="shining"]', f"light_mode = {UNSHADED}", "",
             '[sub_resource type="TileSetAtlasSource" id="1"]', 'texture = ExtResource("1")', f"texture_region_size = Vector2i({n}, {n})"]
    for tile in kit.usable:
        cell, frames, kind = f"{tile % COLUMNS}:{tile // COLUMNS}", kit.moves.get(tile, ()), kit.kinds.get(tile, "")
        if frames:
            lines += [f"{cell}/animation_columns = {COLUMNS // BLOCK}", f"{cell}/animation_separation = Vector2i({BLOCK - 1}, {BLOCK - 1})",
                      f"{cell}/animation_speed = {1 / BEAT:.3g}", *(f"{cell}/animation_frame_{k}/duration = 1.0" for k in range(len(frames)))]
        lines.append(f"{cell}/0 = 0")
        if kind in GROUNDS and GROUNDS[kind].glows:
            lines.append(f'{cell}/0/material = SubResource("shining")')
        if _stops(kind):
            lines.append(f"{cell}/0/physics_layer_{0 if _stops(kind) == 'wall' else 1}/polygon_0/points = {square}")
        if kind:
            lines.append(f'{cell}/0/custom_data_0 = "{kind}"')
    return "\n".join([*lines, "", "[resource]", f"tile_size = Vector2i({n}, {n})", "physics_layer_0/collision_layer = 1", "physics_layer_1/collision_layer = 2",
                      'custom_data_layer_0/name = "kind"', "custom_data_layer_0/type = 4", 'sources/0 = SubResource("1")', ""])


def _cells(ids: Ids) -> str:
    """The cells of a TileMapLayer: a version, and then place, source, tile and alternative of each one in two bytes."""
    data = struct.pack("<H", 0) + b"".join(struct.pack("<hhHHHH", a, b, 0, tile % COLUMNS, tile // COLUMNS, 0)
                                           for b, row in enumerate(ids) for a, tile in enumerate(row) if tile is not None)
    return f"PackedByteArray({', '.join(map(str, data))})"


class Light(NamedTuple):
    """The dark of a level for an engine: what it multiplies everything by, and what a lamp of each tint puts in its place."""

    dark: tuple[float, float, float]
    lamps: dict[str, tuple[float, float, float]]


def light_of(counts: dict[RGBA, int], hour: str) -> Light:
    """``hour`` for a picture with these colors."""
    return Light(light_over(counts, hour), {tint: light_over(counts, hour, tint) for tint in LAMPS})


def _text(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _id(name: str) -> str:
    """Godot takes only letters, numbers and underscores."""
    return re.sub(r"\W", "_", name)


class _Scene:
    """The lines of a Godot scene: resources first, nodes after them."""

    def __init__(self) -> None:
        self.outside: list[str] = []
        self.inside: list[str] = []
        self.nodes: list[str] = []

    def file(self, kind: str, path: str) -> str:
        line = f'[ext_resource type="{kind}" path="{path}" id="{_id(path)}"]'
        if line not in self.outside:
            self.outside.append(line)
        return f'ExtResource("{_id(path)}")'

    def part(self, kind: str, name: str, **fields: Any) -> str:
        block = "\n".join([f'[sub_resource type="{kind}" id="{_id(name)}"]', *(f"{key} = {value}" for key, value in fields.items()), ""])
        if block not in self.inside:
            self.inside.append(block)
        return f'SubResource("{_id(name)}")'

    def node(self, name: str, kind: str, parent: str | None = ".", **fields: Any) -> None:
        above = "" if parent is None else f' parent="{parent}"'
        self.nodes += [f'[node name="{name}" type="{kind}"{above}]', *(f"{key} = {value}" for key, value in fields.items()), ""]

    def text(self) -> str:
        steps = len(self.outside) + len(self.inside) + 1
        return "\n".join([f"[gd_scene load_steps={steps} format=3]", "", *self.outside, "", *self.inside, *self.nodes])


def _picture(scene: _Scene, name: str, parent: str, one: Picture, thing: Thing, light: Light | None) -> None:
    """A prop with its feet on its position, so Godot sorts it by them. The dark leaves alone what gives light."""
    w, h = one.size
    fields = {"position": f"Vector2({thing.x}, {thing.foot})", "offset": f"Vector2({(w % 2) / 2:g}, {-h / 2:g})"}
    if light and one.lamps:
        fields["material"] = scene.part("CanvasItemMaterial", "shining", light_mode=UNSHADED)
    if len(one.frames) == 1:
        scene.node(name, "Sprite2D", parent, **fields, texture=scene.file("Texture2D", f"props/{one.name}.png"))
        return
    sheet = scene.file("Texture2D", f"props/{one.name}_strip{len(one.frames)}.png")
    frames = [scene.part("AtlasTexture", f"{one.name}_{k}", atlas=sheet, region=f"Rect2({k * w}, 0, {w}, {h})") for k in range(len(one.frames))]
    clip = ", ".join(f'{{"duration": 1.0, "texture": {frame}}}' for frame in frames)
    moves = scene.part("SpriteFrames", f"{one.name}_frames", animations=f'[{{"frames": [{clip}], "loop": true, "name": &"default", "speed": {1 / BEAT:.3g}}}]')
    scene.node(name, "AnimatedSprite2D", parent, **fields, sprite_frames=moves, autoplay='"default"')


def _lamp(scene: _Scene, name: str, parent: str, lamp: Lamp, x: int, y: int, light: Light) -> None:
    """A pool of light with hard steps, a pixel of its picture for each pixel of the game."""
    fade = scene.part("Gradient", "fade", interpolation_mode=1, offsets=f"PackedFloat32Array({', '.join(f'{at:g}' for at, _ in FADE)})",
                      colors=f"PackedColorArray({', '.join(f'1, 1, 1, {level:g}' for _, level in FADE)})")
    pool = scene.part("GradientTexture2D", f"pool_{lamp.radius}", gradient=fade, width=2 * lamp.radius, height=2 * round(FLAT * lamp.radius), fill=1,
                      fill_from="Vector2(0.5, 0.5)", fill_to="Vector2(1, 0.5)")
    scene.node(name, "PointLight2D", parent, position=f"Vector2({x}, {y})", color=_color(light.lamps[lamp.tint]), blend_mode=MIX, texture=pool)


def _sparse(lamps: Iterable[Lamp]) -> list[Lamp]:
    """Fewer and wider pools along a shore of lava."""
    kept: list[Lamp] = []
    for lamp in lamps:
        if all(math.hypot(lamp.x - one.x, lamp.y - one.y) > 1.5 * lamp.radius for one in kept):
            kept.append(lamp)
    return [lamp._replace(radius=round(1.35 * lamp.radius)) for lamp in kept]


def _feet(scene: _Scene, parent: str, one: Picture) -> None:
    """What a walker bumps into."""
    rx, ry = one.body
    shape = scene.part("RectangleShape2D", f"{one.name}_feet", size=f"Vector2({2 * rx:g}, {2 * ry:g})")
    scene.node("body", "StaticBody2D", parent)
    scene.node("feet", "CollisionShape2D", f"{parent}/body", position=f"Vector2(0, {-1 - ry:g})", shape=shape)


def godot_level(level: Level, light: Light | None = None) -> str:
    """The level as a Godot 4.3 scene: three TileMapLayers to go on painting, props sorted by their feet, their bodies and their lights."""
    scene = _Scene()
    tiles = scene.file("TileSet", "tileset.tres")
    painter = {"script": scene.file("Script", PAINTER), "plan": _text(level.plan), "laid": _text(level.plan), "tile_set": tiles} if level.plan else {}
    scene.node(level.name.title().replace(" ", ""), "Node2D", None, texture_filter=1, **painter)
    if light:
        scene.node("Dark", "CanvasModulate", color=_color(light.dark))
    for name, ids in level.layers.items():
        scene.node(name.title(), "TileMapLayer", tile_map_data=_cells(ids), tile_set=tiles, rendering_quadrant_size=QUADRANT)
    scene.node("Flat", "Node2D")
    scene.node("Props", "Node2D", y_sort_enabled="true")
    seen: dict[str, int] = {}
    for group, lies in (("Flat", True), ("Props", False)):
        for thing in level.flat(lies):
            one = level.pictures[thing.picture]
            seen[one.name] = seen.get(one.name, 0) + 1
            name = one.name + (f"-{seen[one.name]}" if seen[one.name] > 1 else "")
            _picture(scene, name, group, one, thing, light)
            if one.body[0]:
                _feet(scene, f"{group}/{name}", one)
            for k, lamp in enumerate(one.lamps if light else ()):
                _lamp(scene, f"light{k or ''}", f"{group}/{name}", lamp, lamp.x - one.size[0] // 2, lamp.y - one.size[1], light)
    if light and level.lamps:
        scene.node("Shining", "Node2D")
        for k, lamp in enumerate(_sparse(level.lamps)):
            _lamp(scene, f"light{k or ''}", "Shining", lamp, lamp.x, lamp.y, light)
    return scene.text()
