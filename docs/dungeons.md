# Dungeons, caves and crypts

![A dungeon with a treasure at the end of a red rug, a cave with a camp and cold crystals, every prop by day, and the same dungeon in brown stone over lava](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/terrain/dungeons.png)

Under a roof there is no sun. Dark is what surrounds the picture, floor is what one walks on, and the few lights decide what is seen first.
The rest of a map works as outdoors: [terrain](terrain.md). How to decide a place of your own: [composition](composition.md).

## Ask for it

| You want | Command |
| --- | --- |
| A finished map | `pixelai new "mazmorra" -o dungeon/` or `"cueva"` (dungeon, cripta, catacumbas, templo; caverna, gruta, mina) |
| Other water | `"mazmorra con lava"`, `"cueva de hielo"` |
| With its flames and its water in motion | `"mazmorra animada"` |
| At another hour | `"mazmorra al atardecer"`. Without one it is dark (`"mood": "cave"`) |
| Its tiles, for a game | `pixelai tileset "mazmorra" -o crypt/`. See [below](#in-tiles-for-your-game) |
| One prop | `"puerta"`, `"reja"`, `"columna rota"`, `"estandarte azul"`, `"escaleras"`, `"huesos"`. For a word that is also an icon say where it goes: `"cofre abierto para mapa"` |

## Draw your own

```json
{"width": 160, "height": 128, "style": "lineless", "auto_pad": false, "mood": "cave", "color_limit": 64, "ops": [
  {"op": "terrain", "kind": "map", "seed": 1, "colors": {"water": "#3b6f7a"},
   "rows": ["##########", "##########", "##kkkkkk##", "##kkkkkk##", "##kkkkkk##", "wwwwwwwwww", "wwwwwwwwww", "kkkkkkkkkk"]},
  {"op": "scenery", "kind": "bridge", "x": 64, "y": 76, "w": 32, "h": 42, "shadow": "cast"},
  {"op": "scenery", "kind": "torch", "x": 40, "y": 0, "shadow": "cast"},
  {"op": "scenery", "kind": "door", "x": 64, "y": 0, "shadow": "cast"},
  {"op": "scenery", "kind": "torch", "x": 104, "y": 0, "shadow": "cast"}]}
```

| Letter | What it is |
| --- | --- |
| `#` wall, `%` rock | Stands higher than the floor. It shows its front, a cell and a half tall, in its own last rows and never covers a cell of floor |
| `k` flagstones | A worn floor in one quiet value. Where it ends at water, lava or a pit it gets a kerb, and its side can be seen |
| `d` dirt | The floor of a cave. `"colors": {"dirt": "#8f8278"}` takes the sun out of it |
| `o` pit | Nothing: the side of the floor goes down into the dark |
| `v` lava | Gives its own light, at any hour and with any palette |

1. **Two rows of wall over each room.** The front needs one and a half. With a single row it is cut, as the back of a thin wall is.
2. **What hangs shares one line.** Doors, torches and banners: `y` plus their height is the first row of floor under the wall. A web goes in an upper corner of the front.
3. **What lies goes first**: rugs, bridges and stairs, then everything else by the y of its feet.
4. **A door in the south cannot be seen**, because that wall shows its back. Leave a gap in the wall there, or let the floor leave the picture.

## Light is the composition

1. **Join lights into one mass.** Two braziers and two torches around the treasure are one large light. Five lonely torches at even distances are five stickers.
2. **The heart has the largest light**, the way in has the second one, and one room stays dark on purpose.
3. **Warm against cool.** Fire is where people are. Crystals are where nobody has been. One of the two rules, the other one is small.
4. **Light the trace of a story**: a skeleton under a torch tells more than ten in the dark.
5. **Look at the squint view of `check`.** You must be able to point at one light mass and say what is there.

## In tiles, for your game

![The sheet of a brick dungeon with its walls, kerbs and floor, and a level made with it, by day and with its own lights](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/terrain/dungeon-tileset.png)

`pixelai tileset "mazmorra" -o crypt/` writes the same dungeon in pieces, with a level that Tiled and Godot 4.3 open as it is.

| You want | Request |
| --- | --- |
| Other walls | `"pared de ladrillo"`, `"muro blanco"`, `"castillo azul"`, or `--color wall=#8a5a3b` |
| Another floor | `"mazmorra con suelo de madera"`, `"muro sobre hierba"` |
| Only some canals | `"mazmorra con lava"`, `"cripta con foso"`. Without a name the sheet has water, lava and a pit |
| Water and flames that move | `--animate` |
| Your own level | `--plan plan.txt`, or `--plan spec.json` with a finished map and its props |
| Cells of 32 | `--tile-size 32`. Its props keep their size, and its level comes empty |

```text
################
################
##....####....##
##....####....##
##............##
##....####....##
###.######....##
##...vvvv.....##
##...vvvv.....##
################
```

`#` is a wall, `.` the floor, `w` water, `v` lava, `o` a pit, and whatever is outside of the plan is wall. The tiles find their own joints.

| File | What it is |
| --- | --- |
| `tileset.png` | Floors, walls, kerbs, shades and liquids. The drawing of a wall is there as in a level, so a person finds each corner |
| `props/` | Every prop in a file of its own, with the shade under it |
| `level.tmx`, `level.tscn` | The level: walls stop physics layer 1, liquids and pits layer 2, props are sorted by their feet, lamps are lights |
| `room_painter.gd` | In Godot, a change of `plan` in the inspector lays the tiles again. `lay(rows)` does it for a dungeon that the game invents |
| `autotile.json`, `README.txt` | The rules as plain data, and the six steps that lay a plan in any other engine |

Why it does not look like a sheet of tiles:

1. **Every tile was cut from a painted map.** A cell of wall looks at eleven neighbors, so there are 129 joints and none was drawn as an exception.
2. **The floor repeats every 8 cells**, and a worn version of each stone takes the place of a clean one now and then.
3. **A rare mark never comes twice together.** Moss, a crack or a stone that fell out keep 7 cells away from their equal.
4. **Nothing hides the floor.** Kerbs and sides lie on the lower cell, fronts on the cell of the wall. What is drawn as floor can be walked.

## What the masters do

| Lesson | Who says it | What the tool does with it |
| --- | --- | --- |
| Walls and floors need "huge value differences" and two different hues, and each set needs many variations | [I Am Overburdened](https://gamedev.net/blogs/entry/2262738-i-am-overburdened-miles-of-tiles) | Three values: light floor, middle front, dark inside. The bond of the bricks never repeats on a map |
| Without definition, walls, floor and ceiling blend; without a source of light tiles "lack the illusion of height" | [StoneStephenT at Pixel Joint](https://pixeljoint.com/Forum/printer_friendly_posts.asp?TID=16861) | A lit crown on each wall, a front that darkens at its foot, a shade on the floor |
| The top of a wall is much brighter than its sides. "Simply changing the grout from light to dark makes a dramatic difference." | [Raymond Schlitter](https://www.slynyrd.com/blog/2023/7/21/pixelblog-45-bricks-walls-doors-and-more) | Crown in the lightest tone, dark joints, few bricks with a lit edge |
| "No matter how tall the rock wall all shadows are the same length." Shadows "must be conservative in design" | [Raymond Schlitter](https://www.slynyrd.com/blog/2023/3/26/pixelblog-43-top-down-tiles-part-2) | The shade under any wall is 4 pixels long |
| 16x16 is "the most balanced size" indoors, and stairs go "in proportion to the character sprites and wall height" | [Raymond Schlitter](https://www.slynyrd.com/blog/2021/11/30/pixelblog-35-top-down-interiors) | Every door is one character wide and one and a half tall |
| Drawings lit by real lights, like puppets on a stage | [Arvin Garousi](https://techraptor.net/content/how-dead-mage-created-the-art-for-children-of-morta), Children of Morta | `mood` lights whatever is near a flame, in three hard steps |
| "We wanted the world to feel alive through small details" | [Javier Giménez](https://80.lv/articles/moonlighter-building-pixel-art-preparing-for-switch/), Moonlighter | Webs, broken urns and chipped stones, always beside something bigger |

## Check it

`pixelai check dungeon/spec.json` knows what a wall is. Besides [the faults of any map](terrain.md#check-it) it finds:

| Measure | Fault |
| --- | --- |
| `in_the_wall` | The feet of a prop are inside a wall |
| `hangs_from_nothing` | A torch, door, banner or web is not on the front of a wall |

## For whoever extends it

`pixelai/room_tiles.py` cuts a map into tiles and writes their rules, `level_files.py` writes for Tiled and Godot, and `room_files.py` puts the folder together.
`pixelai/walls.py` paints what stands higher (add an entry to `RAISED`: tones, height, painters of its front and its top), `kerbs.py` what lies lower,
`dungeon_props.py` holds the props and `dungeon_art.py` their letters. `Prop.builds` names the versions of a prop, and `Prop.place` says if it stands, lies or hangs.
