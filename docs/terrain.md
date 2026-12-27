# Terrain, scenes and battle backgrounds

![Tilesets, scenes, props and backdrops made with one sentence each](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/terrain/sheet.png)

## Ask for it

| You want | Command |
| --- | --- |
| Tiles for a game | `pixelai tileset "hierba y agua" -o lake/` |
| The same with moving water | `pixelai tileset "arena y mar" -o shore/ --animate` |
| A finished scene | `pixelai new "bosque nevado" -o snow/` (playa, pradera, bosque, pantano, pueblo; nevado, otoño, animado) |
| One seamless ground | `pixelai new "camino de piedra" -o path/` |
| One prop | `pixelai new "valla de madera" -o fence/` (árbol en escena, pino, tocón, roca, maceta, helecho, puente) |
| A battle background in one color | `pixelai new "fondo de combate remolino azul" -o bg/` |
| A place seen from the side, in planes for parallax | `pixelai landscape "montañas al atardecer" -o sierra/` ([landscapes](landscapes.md)) |

English works too. Grounds: grass, forest, autumn, snow, sand, dirt, cobble, pebbles, slabs, brick, planks, water, sea, swamp, lava, ice.

## Draw your own map

Start from a scene and edit its `spec.json`. Each letter is a cell; `pixelai guide --op terrain` lists them.

```json
{"width": 128, "height": 96, "style": "lineless", "auto_pad": false, "ops": [
  {"op": "terrain", "kind": "map", "tile_size": 16, "seed": 1,
   "rows": ["gggggggg", "gggggggg", "ddddgggg", "ddddddww", "ggggddww", "gggggwww"]},
  {"op": "scenery", "kind": "pine", "x": 74, "y": 2, "seed": 1},
  {"op": "scenery", "kind": "rock", "x": 30, "y": 70, "seed": 2}]}
```

- **Stay small.** Cells are 16x16. Props are 16x16, trees 32x32, and nothing is larger. A bigger scene has more cells and more props, not
  bigger ones. Pixel art drawn large by a program looks like plastic; placed pixel by pixel at 16 it looks made by hand.
- Paths and rivers need two cells of width. One cell shrinks to a thread because borders are uneven.
- Order props by the y of their base, back to front, and change `seed` on every copy.
- Leave the middle open. Group trees along the edges, let some leave the frame, and overlap two or three.
- Over water use the `bridge` prop. `planks` is a floor for houses and decks.
- One focal point for each screen: a square, a pond, a dock. Not all three at the same size.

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
7. **One world, one wood.** Trunks, stumps, fences, bridges and pots share a dark plum-brown ramp (`WOOD` in `scenery.py`). A stump is as wide
   as the trunk it came from. Before you add a prop, put it on grass beside a tree: if your eye goes to it first, lower its light and color.
8. **Props are drawn, not computed.** At 16 pixels each pixel is a decision, so they live as letters in `scenery_art.py`. Only crowns and
   bridges, which must vary, are built by code.
9. **Backdrops whisper.** One hue, three to five tones in a narrow range of lightness, the strongest one far from where the fighters stand.

## For whoever extends the engine

| File | Role |
| --- | --- |
| `pixelai/terrain.py` | Noise, scattered points and borders as signed distances, all of them closed on the tile |
| `pixelai/ground.py` | The grounds: tones, painter and border of each. Add one entry to `GROUNDS` and it works everywhere |
| `pixelai/ground_tiles.py` | One tile, or a whole map in one piece |
| `pixelai/scenery_art.py`, `pixelai/scenery.py` | Props: their pixels as letters, and how they are colored, shaded and snowed on |
| `pixelai/backdrop.py` | Battle backgrounds in one color. Real places are in [landscapes](landscapes.md) |
| `pixelai/world_request.py` | Which words lead to which generator, and the scene layouts |
| `pixelai/tileset_cli.py` | Sheets, preview, Tiled and Godot files |

Tiles meet because whatever touches a side reads only the two corners of that side (`Domain.lock`, `ring_sites`). The versions of a full tile share
their outer pixels. `tests/test_world.py` checks both for every ground. If a new mark crosses a side, lock it or keep it inside.
