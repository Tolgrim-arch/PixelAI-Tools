# Sprite quickstart for agents

One route for a request such as "make me a red potion sprite".

## 0. Decide

For anything you will deliver, run `pixelai plan "red potion" -o potion/` first and fill the plan. Read [criterion](criterion.md): a sprite is rejected until two attempts to beat it fail.

If the sprite belongs to a game or a pack, its palette comes first: `pixelai palette design "mazmorra" -o pal/`, and then `--palette pal/palette.json` in every command
([color and light](color-and-light.md#one-palette-for-a-game)). Sprites with a palette for each one never look like a set. A console named in the request works too: `pixelai new "espada estilo game boy" -o sword/`.

## 1. Start

```sh
pixelai new "red potion" -o potion/            # 16x16; --size 32 is the maximum
```

The JSON result has `route`, the `spec` path and the `palette`.

| `route` | Meaning | What you do |
| --- | --- | --- |
| `item` | An editable inventory-item recipe matches, already rendered. | Open `check.review`. Edit `ops[0].colors` and `ops[0].parts` (`pixelai guide --op shaded_parts`). |
| `portrait` | A 32x32 face, already rendered. | Open `check.review`. Edit traits (`pixelai guide --op face`), then `pixelai expressions SPEC` for the set. |
| `figure` | A character, creature or enemy recipe at 16x16 (`--size 32` is the maximum), already rendered. | Open `check.review`. Edit colors, `style`, and `rows` with `joints` at 16 or `parts` at 32 (`pixelai guide --op pixel_figure` or `cel_parts`). Then `pixelai act SPEC` for its idle, walk, attack and the rest. A request with a verb ("caballero atacando") already comes animated: open `check.film`. |
| `greenery` | Grass, leaves, a bush, an island or a tree, already rendered. | Open `check.review` and, for tiles, `check.tiled`. Adjust `color` and `seed` ([greenery](greenery.md)). |
| `tileset` | Two grounds with every border tile, for Tiled and Godot. | Open `files.preview`. Another `--seed` or `--color` ([terrain](terrain.md)). |
| `scene` | A finished map from above ("pueblo de noche", "bosque nevado", "playa", "mazmorra", "cueva"). | Open `check.review`. Redraw `ops[0].rows` and move the `scenery` ops ([terrain](terrain.md)). |
| `landscape` | A place from the side, in planes for parallax ("paisaje de bosque", "fondo de montañas"). | Open `files.picture` and `files.preview` ([landscapes](landscapes.md)). |
| `floor`, `prop`, `backdrop` | One seamless ground, one map prop ("palmera", "casa para mapa"), or a battle background. | Open `check.review`. Adjust `ops[0]` (`pixelai guide --op terrain`, `scenery`, `backdrop`). |
| `preset` | A built-in generator covers the subject. It is already rendered. | Open `check.review`. Adjust fields of `ops[0]` (`pixelai guide --op animal_rig`). Farm animals act too: `"gallina picoteando"`, or `pixelai act "vaca" -o cow/` for four directions. |
| `draw` | Nobody has drawn it. With an `idea` in the answer, `names_it` says what a player has to see, and the spec may hold the closest recipe painted in its colors: that is a start and no drawing. Without one, `ops[0].rows` (16) or `ops[0].parts` (32) are empty. | At 16 type the rows ([small items](small-items.md)). At 32 describe parts, big shapes first ([shading](shading.md)). Do not swap in a generator that looks similar. |

You describe shapes and mid-tone colors; the engine adds the shading. `--outline ink|neutral|warm|cool` and `--light warm|cool|neutral`
set the look; items and drawn subjects default to `ink`, the near-black border of commercial icons, and plants to `neutral`. `pixelai items` lists the recipes.
On the `draw` route the result also has a `brief`: what to decide first, starter parts and the passes. Design rules: [art direction](art-direction.md).

A size written in the request counts: `"iron sword 32x32"`. `check` refuses a subject over 32x32; simplify it, or build it from pieces.
For sprites that go together run `pixelai critique a.png b.png --set icons` (one canvas, border and level of detail) or `--set world` (relative heights, stumps and trunks).

Use `--original` to place every pixel yourself, with no automatic shading.

## 2. Look, fix, repeat

```sh
pixelai check potion/spec.json
```

It validates, renders `sprite.png` (`sprite.gif` for animations) and writes
`review.png` next to the spec. **Open the review image.** Judge the sprite at
native size: can you tell what it is without its name? Then work through
`critique`: each entry names a weakness, where it is and the usual fix, measured
against professional icons. `pixelai critique image.png` does the same for any PNG.
Edit the ops and check again. An empty critique is not visual approval.
Maps and landscapes have a plan of their own ([composition](composition.md)) and another sheet: values in gray with two actors, the three masses you see with half closed eyes, and every fault boxed with its number ([terrain](terrain.md#check-it)).

## Which rules apply

| | `item`, `greenery`, `portrait`, `figure`, `preset` and `draw` specs | `--original` spec |
| --- | --- | --- |
| `style` | `ext_outline`; `lineless` for `portrait` and `figure`, which draw their own ink | `lineless`; draw any contour yourself |
| `creation` contract | not used | required, already written by `new` |
| Allowed ops | `shaded_parts`, `cel_parts`, `pixel_figure`, `face` or the generator | primitives: `pixel`, `line`, `stroke`, `rect`, `circle`, `ellipse`, `bezier`, `polygon`, `fill`, `grid`, `assembly`, `stamp` |

Drawing by hand: read [original small sprites](original-small-sprites.md) for
silhouette, color budget and review steps.

## Good to know

- Every command accepts `--json`; errors then arrive as JSON on stderr.
- Colors: `#RRGGBB`, a palette key, or `white`, `black`, `red`, `green`, `blue`,
  `yellow`, `orange`, `purple`, `pink`, `brown`, `gray`, `cyan`.
- Characters that move: [characters and motion](characters-and-motion.md). An animation is judged in `film.png`, never in its GIF.
- Other animations, tilesets, buildings and isometric art: use the specialized skills
  listed in `SKILL.md`.
