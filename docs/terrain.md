# Terrain, scenes and battle backgrounds

![Tilesets, scenes, props and backdrops made with one sentence each](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/terrain/sheet.png)

## Ask for it

| You want | Command |
| --- | --- |
| Tiles for a game | `pixelai tileset "hierba y agua" -o lake/` |
| The same with moving water | `pixelai tileset "arena y mar" -o shore/ --animate` |
| Walls, floors and pits, with props and a level | `pixelai tileset "mazmorra" -o crypt/`. See [dungeons](dungeons.md#in-tiles-for-your-game) |
| Any of them in the colors of your game | add `--palette pal/palette.json` ([one palette for a game](color-and-light.md#one-palette-for-a-game)) |
| A finished scene | `pixelai new "pueblo al atardecer" -o town/` (pueblo, pradera, bosque or campamento, playa, pantano, oasis, mazmorra, cueva; nevado, en otoño, de noche, animado) |
| One seamless ground | `pixelai new "camino de piedra" -o path/` |
| One prop | `pixelai new "palmera" -o palm/`. For a word that is also an icon, say where it goes: `"casa para mapa"`, `"pozo para mapa"` |
| A battle background in one color | `pixelai new "fondo de combate remolino azul" -o bg/` |
| A place seen from the side, in planes for parallax | `pixelai landscape "montañas al atardecer" -o sierra/` ([landscapes](landscapes.md)) |

English works too. Grounds: grass, forest, autumn, snow, sand, dirt, cobble, pebbles, slabs, flagstones, brick, planks, water, sea, swamp, lava, ice.
Walls, rock, doors, torches and everything that lives under a roof: [dungeons](dungeons.md).

## Draw your own map

Start from a scene and edit its `spec.json`. Each letter is a cell; `pixelai guide --op terrain` lists them.

```json
{"width": 128, "height": 96, "style": "lineless", "auto_pad": false, "mood": "sunset", "ops": [
  {"op": "terrain", "kind": "map", "tile_size": 16, "seed": 1,
   "rows": ["gggggggg", "gggggggg", "ddddgggg", "ddddddww", "ggggddww", "gggggwww"]},
  {"op": "scenery", "kind": "pine", "x": 74, "y": 2, "seed": 1, "shadow": "cast"},
  {"op": "scenery", "kind": "tree", "x": 86, "y": 10, "seed": 2, "shadow": "cast"},
  {"op": "scenery", "kind": "campfire", "x": 30, "y": 62, "shadow": "cast"}]}
```

| Props | Cell |
| --- | --- |
| tree, pine, palm, willow, bare (dead tree), well, tent, boat | 32x32 |
| bush, rock, fern, flowers, reeds, lily, mushrooms, stump, pot, barrel, crate, sign, campfire, fence | 16x16 |
| log 32x16, lamp 16x32 | |
| door, stairs, chest, brazier, torch, pillar, statue, banner, bones, crystal and more | [dungeons](dungeons.md) |
| house 48 to 112 wide and 48 to 96 tall, bridge 16 to 160 on each side | built from more tiles and boards, never from bigger ones |

**Stay small.** Pixel art drawn large by a program looks like plastic; placed pixel by pixel on a 16px cell it looks made by hand. A bigger scene
has more cells and more props, not bigger ones. Paths and rivers need two cells of width, because uneven borders shrink one cell to a thread.

**Compose it.** Decide before you draw, and judge blind at the end: [composition](composition.md). `pixelai/scene_library.py` holds eight finished places to copy from. All of them follow this:

1. One place catches the eye: a square with a well, a bridge, a camp. It has the strongest contrast, the paths lead to it and nothing competes with it.
2. Trees frame the view in groups of two to four that overlap and leave the picture. One by one in a row they look like a fence.
3. Small things keep company with big ones: a bush beside a trunk, a barrel against a wall, reeds on a bank.
4. The middle and at least a third of the ground stay empty, because somebody has to walk there.
5. Two outlines never just touch. A rock behind a chimney becomes part of the chimney: overlap them clearly or move them apart.
6. The floor is duller than what stands on it. In autumn the crowns are red and gold, so the grass turns olive, not orange.

**Light it.** Set `"mood"` to an hour or a weather ([color and light](color-and-light.md)) and `"shadow": "cast"` on every prop. Shadows then fall to the side
that belongs to the hour, lie flat on the ground in its own color, and stay one tone where they overlap. Lamps, campfires and windows light up after sunset.
Loose sprites keep the default, `"shadow": "contact"`, which stays inside the cell.

**Order** props by the y of their feet, back to front, and change `seed` on every copy. Bridges go first. `"color_limit": 64` ties a finished picture together.
Over water use the `bridge` prop: `planks` is a floor for houses and decks.

## Check it

`pixelai check town/spec.json` treats a map or a landscape as a whole picture. Open `review.png`. This one belongs to a careless map:

![The review of a map with seven faults](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/terrain/review.png)

| View | Ask yourself |
| --- | --- |
| The picture | What is this place for? Which corner is the weakest? |
| In gray, with two actors in the light of the place | Do they stand out from the ground? If not, calm or change the ground, never the actors |
| Eyes half closed: three masses | What do you see first? It must be the heart of the place. If everything is one mass, group the dark things |
| The numbers of critique | Each box is an entry of `critique` in the answer |
| White is what moves | Water, fire and leaves. If half of the picture moves, nothing calls the eye |

`critique` finds these faults by itself, and says which `ops` to change:

| Measure | Fault |
| --- | --- |
| `wet_feet` | A prop stands in water, sea, swamp or lava. Only boats, lilies, reeds, rocks and bridges may |
| `in_the_wall`, `hangs_from_nothing` | A prop stands inside a wall, or something of a wall is not on its front ([dungeons](dungeons.md)) |
| `paint_order` | Something behind is painted over something in front |
| `in_a_row`, `same_drawing` | Four of a kind at even steps, or copies with the same `seed` |
| `mixed_shadows` | Some props cast a shadow on the ground and others do not |
| `thin_path` | A path or river one cell wide |
| `no_room` | Less than 30% of the map is free to walk |
| `melted_props`, `sunken_prop` | Two props, or a prop and its ground, have the same tones where they meet |
| `value_range`, `loud_area`, `gray_shadow`, `quiet_area`, `lone_pixels`, `twin_colors` | The colors of the whole picture ([color and light](color-and-light.md#before-you-deliver)) |

An empty critique only means that none of these faults is there. `pixelai critique picture.png` measures the colors of any finished picture.

## Use the tileset in an engine

`tileset.png` has 4 columns. Rows 0 to 3 are the masks 0 to 15: add 1 when the upper ground holds the NW corner, 2 NE, 4 SE, 8 SW.
Rows 4 and 5 are four versions of each full ground, the first one much more frequent. Each animation frame is 4 columns further right.

- **Tiled**: add `tileset.tsx` and paint with its terrain brush.
- **Godot 4**: copy `tileset.png` and `tileset.tres` to the same folder and give the `.tres` to a `TileMapLayer`. If they are not in the
  root of the project, that is fine: the path is relative. First fill the map with the **lower** ground, then paint the upper one in patches of
  2x2 cells or more. From code:

  ```gdscript
  layer.set_cells_terrain_connect(all_cells, 0, 1, false)   # lower ground everywhere
  layer.set_cells_terrain_connect(land_cells, 0, 0, false)  # upper ground, with its borders
  ```
- **Your own code**: keep a grid of corners, not of cells, and look up the mask of the four corners of each tile.

## Why it looks right

Measured on professional terrain sheets, after recovering their native pixel grid. Keep these rules when you extend the engine.

1. **One tone rules.** A single tone covers half to three quarters of each ground, with two or three neighbors. Detail sits in a few clusters.
2. **Borders are lobes.** Discs of 2 to 4 pixels joined into a ragged line, with a few loose clumps. Never noise pixel by pixel.
3. **Everything thick has a foot.** Turf drops a dark line on what lies below it; stones have a bluish-purple shadow under them.
4. **Stones are whole or absent.** A path ends where a stone ends. What people build (planks) has straight sides and square corners.
   In turf, every tone change is made of whole tufts of 3 to 5 pixels, in neighboring tones; the strong contrast waits for the front edge
   (`turf.py`). A bigger tile holds more grass, not bigger grass. The size to design for is 16px.
5. **Ponds are quiet, the sea is not.** Pond net: thin and close to the base in lightness. Sea foam: white, thin, thicker at the knots, over cells lit
   from one side. Next to it, a band of wet sand.
6. **Crowns are masses.** Eight or nine clumps of leaves, each over its own shade, a darker lower half, sun on a few leaves of the upper left.
7. **One world, one wood.** Trunks, stumps, fences, bridges, barrels and doors share a dark plum-brown ramp (`WOOD` in `scenery_brush.py`). A stump
   is as wide as the trunk it came from. Before you add a prop, put it on grass beside a tree: if your eye goes to it first, lower its light and color.
8. **Small props are drawn, not computed.** At 16 pixels each pixel is a decision, so they live as letters in `scenery_art.py`. Only what must vary
   or grow (crowns, fronds, roofs, walls, bridges) is built by code, from the same few tones.
9. **Backdrops whisper.** One hue, three to five tones in a narrow range of lightness, the strongest one far from where the fighters stand.

## For whoever extends the engine

| File | Role |
| --- | --- |
| `pixelai/terrain.py` | Noise, scattered points and borders as signed distances, all of them closed on the tile |
| `pixelai/ground.py` | The grounds: tones, painter and border of each. Add one entry to `GROUNDS` and it works everywhere |
| `pixelai/ground_tiles.py` | One tile, or a whole map in one piece |
| `pixelai/turf.py` | Grass, forest floor and autumn leaves: tufts, patches and the front edge |
| `pixelai/scenery.py` | The `scenery` op: the table of props (`KINDS`), snow and shadows |
| `pixelai/scenery_art.py`, `scenery_trees.py`, `scenery_built.py` | Small props as letters, trees, and what people build |
| `pixelai/scenery_brush.py` | The cell they are painted on, and the woods, stones and leaves that all of them share |
| `pixelai/walls.py`, `kerbs.py` | What stands higher than the floor, and what lies lower |
| `pixelai/dungeon_props.py`, `dungeon_art.py` | The props of dungeons and caves, and their letters |
| `pixelai/scene_library.py` | The eight places: rows of letters, and each prop by the middle of its feet. Add one and `pixelai new` finds its words |
| `pixelai/layout_check.py`, `picture_critique.py`, `scene_review.py` | The faults of a map, the measures of a whole picture and the sheet of `check`. The eight places must pass them |
| `pixelai/backdrop.py` | Battle backgrounds in one color. Real places are in [landscapes](landscapes.md) |
| `pixelai/world_request.py` | Which words lead to which generator |
| `pixelai/tileset_cli.py` | Sheets, preview, Tiled and Godot files of two grounds; what a request asks for |
| `pixelai/room_tiles.py`, `room_files.py`, `level_files.py` | A place with walls in tiles, its folder, and levels for Tiled and Godot |

Tiles meet because whatever touches a side reads only the two corners of that side (`Domain.lock`, `ring_sites`). The versions of a full tile share
their outer pixels. `tests/test_world.py` checks both for every ground. If a new mark crosses a side, lock it or keep it inside.
