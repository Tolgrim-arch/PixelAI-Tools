---
name: pixelai-tilesets
description: Use when the user asks for ground, terrain, tilesets, autotiles or a map seen from above - grass, sand, water, paths, snow or lava, tiles for Godot, Tiled or RPG Maker, a village, forest, camp, beach, dungeon, crypt or cave with its walls, doors and torches, or the background of a battle. Not for a place seen from the side with parallax (docs/landscapes.md), one house (pixelai-buildings-topdown), one plant or rock (pixelai-foliage-nature) or people and animals.
---

# Grounds, tilesets and maps

| The user wants | Run |
| --- | --- |
| Tiles with borders for a game: PNG, Tiled, Godot | `pixelai tileset "hierba y agua" -o lake/`. `--animate` moves the water |
| A dungeon, castle or wall in tiles, with props and a level for Tiled and Godot | `pixelai tileset "mazmorra" -o crypt/`, `"pared de ladrillo"`, `"castillo con foso"`. `--plan plan.txt` lays your own level |
| One ground that repeats without a seam | `pixelai new "camino de piedra" -o floor/` |
| A finished map: town, meadow, forest, camp, beach, swamp, oasis | `pixelai new "bosque nevado de noche" -o snow/` |
| A picture of a dungeon, a crypt, a cave or a mine | `pixelai new "mazmorra" -o dungeon/`, `"mazmorra con lava"`, `"cueva"`. Then read [dungeons](../../docs/dungeons.md) |
| A battle ground in one color | `pixelai new "fondo de combate remolino azul" -o bg/` |
| A battle ground that is a real place | `pixelai landscape "fondo de combate en el bosque" -o duel/` |
| All of it in the same colors | `pixelai palette design "bosque de otoño" -o pal/`, then `--palette pal/palette.json` in every command |

Cells are 16x16, props 16x16 and trees 32x32. A bigger place has more cells and more props, never bigger ones.
The default verdict is **reject**, as for any sprite: [criterion](../../docs/criterion.md).

## A map of your own

Never hand in the finished map as it comes: every other user of the tool gets the same one.

```sh
pixelai plan "aldea de pescadores al atardecer" -o fishing/   # three sketches of masses, one heart, a way in, light and colors
pixelai new "aldea de pescadores al atardecer" -o fishing/    # the nearest finished map, to be moved to your sketch
pixelai check fishing/spec.json                               # after every edit; open review.png
pixelai judge fishing/                                        # A and B without saying which is new, until it wins
```

- **Ground**: each letter of `ops[0].rows` is a cell (`pixelai guide --op terrain`). A path or a river takes two cells or more, because uneven borders eat one.
- **Props** are `scenery` ops, ordered by the y of their feet (`pixelai guide --op scenery`). Give each copy another `seed` and `"shadow": "cast"`.
- **Groups**: a big thing, a middle one and a small one that overlap, then empty ground. In a row they look like a fence, at even distances like stickers.
- **Hour**: `"mood": "sunset"` at the root of the spec. Paint by day first.
- **Walls**: `#` is a wall and `%` is rock, two rows over each room. Doors, torches and banners hang on its front: `y` plus their height is the first row of floor.

What to look at and why, with its sources: [composition](../../docs/composition.md) before you draw, [color and light](../../docs/color-and-light.md) before you light,
[terrain](../../docs/terrain.md) for grounds, faults that `check` names, and the steps in Godot.

## What the user has rejected

1. A ground whose repetition can be found. Open `tiled.png`, or `preview.png` of a tileset: if the eye finds the same mark twice in a line, change the seed or take marks away.
2. Water that runs like a river where there is a sea, and grass with dirty spots at its edges.
3. A bridge that looks like an indoor floor. Over water use the `bridge` prop; `planks` is for decks and houses.
4. Stumps wider than the trunks around them, and props that a character of 16x16 could not use.

## Tiles that you draw

`tilemap` repeats drawings of your own, with variants that share their borders, also on 2:1 diamonds. `autotile` joins two plain colors in 16 tiles.
Fields: `pixelai guide --op tilemap`. How to find and repair a seam: [seams](../../docs/tile-seams.md).
