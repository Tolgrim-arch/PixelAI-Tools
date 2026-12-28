---
name: pixelai-vibe-palettes
description: Use when the user describes a mood, a console or a game they like instead of colors - "estilo Game Boy", "Stardew", "pastel cozy", "oscuro", "cyberpunk", "retro 8 bits" - or wants a whole game or pack to share one palette. Use it together with the skill of what is being drawn. Not for the hour or weather of one picture (docs/color-and-light.md).
---

# From a mood to a palette

The user does not know palettes, bitmasks or outlines. Never ask about them: choose, show the result and offer another one.
One palette for everything the game shows: sprites with a palette each never look like a set.

| The user says | Do |
| --- | --- |
| A place: castle, autumn forest, volcano, farm, beach, dungeon... | `pixelai palette design "castillo embrujado" -o pal/`. `--list` shows the places |
| "Cozy", "Stardew", "granja" | `pixelai palette design "granja" -o pal/` |
| "Neón", "cyberpunk", "arcade" | `pixelai palette design "neón" -o pal/` |
| "Game Boy", "4 colores", "verde retro" | Say it in the request: `pixelai new "espada estilo game boy" -o sword/`. Maps lose their trees in 4 tones: use it for sprites and menus |
| "PICO-8" | `pixelai new "caballero estilo pico-8" -o knight/`. It has two greens, so put its maps on sand, snow or stone |
| "SNES", "16 bits", "colorido" | `--palette sweetie16` or `--palette endesga32` |
| "Melancólico", "atardecer eterno", "pastel", "indie con pocos colores" | `--palette nyx8`, `--palette slso8`, `--palette oil6`. With 6 or 8 colors a whole map keeps its shapes and nobody forgets it |
| "Oscuro", "metroidvania" | `pixelai palette design "mazmorra" -o pal/`, and `"mood": "cave"` in the maps |
| Colors of their own, or of a logo | `pixelai palette design --color metal=#7d8bab --color cloth=#3f5288 --color gold=#ff9440 -o pal/` |

A game that they name is a direction, not a source: take how dark, how warm and how loud it is. Never load a palette taken from its images. The user sells these sprites.

## Use it everywhere

```sh
pixelai palette design "bosque de otoño" -o pal/                         # open review.png: ramps, grays, a pack, a map and a landscape
pixelai new "espada" --palette pal/palette.json -o sword/
pixelai new "pueblo de noche" --palette pal/palette.json -o town/        # painted by day, then the night
pixelai landscape "montañas" --palette pal/palette.json -o sierra/
pixelai palette share items/ --palette pal/palette.json -o pack/         # sprites that were finished before
```

The result says it when a palette erases shapes. Then use one with more tones; do not deliver a tree that melts into the grass.

## Your own colors, or a palette that the user brings

```sh
pixelai palette critique mine.hex -o sheet.png     # values, holes, twins, loud colors, tones that nobody can shade
pixelai palette check-ramp ink plum berry rojo coral --palette pixelbot13 -o ramp.png
```

1. Squint at the gray version. Dark, middle and light must be three groups, before any hue.
2. Shadows turn toward blue or purple and lights toward yellow. Black in the shadows and white in the lights looks like plastic.
3. The purest color is the smallest: it goes where the player must look.
4. The ground is duller than anybody who walks on it.

Reasons, sources and measures: [color and light](../../docs/color-and-light.md#one-palette-for-a-game).
