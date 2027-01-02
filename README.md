<div align="center">

<img src="samples/showcase/pixelai-tools-banner.gif" width="100%" alt="PixelAI-Tools — rotating sprite-stacked car, flying winged dolphin, and rigged walking monster, with the GitHub icon" />

<br />

<img src="icons-pixelai-generated/selected/pixelai-robot-v2.png" width="128" height="128" alt="PixelAI-Tools robot icon" />

# PixelAI-Tools

### Make game assets from reproducible commands

**A deterministic Python toolkit for game developers and AI coding agents.** Create sprites, sprite sheets, isometric buildings, voxel sprite stacks, procedural VFX and animation from reproducible commands and JSON recipes.

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/) [![CLI](https://img.shields.io/badge/Interface-CLI-18181B?style=flat-square)](#quickstart) [![MIT](https://img.shields.io/badge/License-MIT-16A34A?style=flat-square)](LICENSE)

[**Portfolio**](portfolio/) · [**Get started**](#quickstart) · [**Browse commands**](#explore-the-toolkit) · [**Use with AI agents**](#built-for-ai-coding-agents)

</div>

## Selected work

<p align="center">
  <a href="samples/blue-gt-stack/chase.gif"><img src="samples/blue-gt-stack/chase.gif" width="576" alt="A chase camera follows the blue Cobalt GT around a coastal circuit as smoke trails from both rear tires" /></a><br />
  <strong>Cobalt GT #07 on the coastal circuit</strong> · 64 driving angles, a follow camera and tire smoke<br />
  <a href="docs/stack-map.md">Test your own sprites on this map</a>
</p>

<details>
<summary>Render this lap with PixelAI-Tools</summary>

```sh
pixelai stack map samples/blue-gt-stack --follow --scale 3 --tire-smoke -o chase.gif
```

</details>

<p align="center">
  <a href="samples/blue-gt-stack/assembly.gif"><img src="samples/blue-gt-stack/assembly.gif" width="360" alt="Cobalt GT #07 assembles from eight parts and rotates a full 360 degrees" /></a><br />
  <strong>Cobalt GT #07</strong> · Exploded assembly and 360° sprite-stack turntable<br />
  <a href="samples/blue-gt-stack/">Build recipe and 16-direction sheet</a>
</p>

| Sailboat sprite stack | Animated character | Isometric architecture |
| :---: | :---: | :---: |
| <img src="output/sailboat/sailboat-spin.gif" width="150" alt="Pixel-art sailboat completing a full turn" /> | <img src="samples/monster_walk_v2.gif" width="130" alt="Pixel art monster walk cycle" /> | <img src="samples/showcase/stack_house_turntable.gif" width="160" alt="Rotating isometric house sprite stack" /> |
| `pixelai stack ortho` → `carve` → `bake` | `pixelai render` | `pixelai stack ortho` |

| Procedural VFX | Multi-direction animation | Seamless terrain | Red apple sprite stack |
| :---: | :---: | :---: | :---: |
| <img src="samples/showcase/vfx_gem.gif" width="150" alt="Animated faceted pixel art gem" /> | <img src="samples/showcase/sdf_dolphin_8dir_animated.gif" width="250" alt="Eight-direction animated pixel art creature" /> | <img src="samples/water_grass_autotile.png" width="170" alt="Water and grass pixel art autotile" /> | <img src="samples/manzana-stack/giro.gif" width="120" alt="Red apple rotating 360 degrees with a palette-matched outline and Bayer-dithered shadows" /> |
| `pixelai vfx` | `pixelai sdf` | `pixelai tilecheck` | [22-layer stack · 2×2 Bayer dithering](samples/manzana-stack) |

## Characters that act

<p align="center"><img src="samples/acting/cast.gif" width="720" alt="Fifteen pixel art characters and creatures of 16 pixels that breathe, walk, attack, get hurt and fall" /></p>

`pixelai act "caballero" -o knight/` gives a character its idle, walk, run, jump, attack, hurt and defeat: a sheet with one row per act, uneven times, the frame where the blow lands, Godot frames, a GIF of each act and a film to judge every pose. It also moves a figure that you drew, and farm animals or people. See [characters and motion](docs/characters-and-motion.md).

For a map seen from above, `--views all` turns them around: front, back and both sides with the light in its place, the weapon in the same hand and the point where the feet stand. `pixelai new "mago de espaldas"` draws one still. See [characters in four directions](docs/characters-in-four-directions.md).

## Shading for any subject

<p align="center"><img src="samples/shading/sheet.png" width="720" alt="Slime, wizard, cactus, rocket, owl, teapot, house and frog shaded by the same engine" /></p>

Describe shapes and flat colors; the engine places shadows, lights and the outline. The last two sprites are plain rectangles, circles and polygons with one `form_shade` step added. See [shading](docs/shading.md).

<p align="center"><img src="samples/textures/sheet.png" width="720" alt="House, tower, well, dragon, barrel, basket, bear and log at 32x32 and 64x64" /></p>

Add `"texture"` to a part for brick, stone, planks, shingles, weave, bark, scales, fur, leaves or grass. Blocks follow the curve of the form and take its light one by one, and part of the surface stays plain so it reads at 32x32. The subjects above are recipes: `pixelai new "house" -o house/ --size 32`.

## Maps and landscapes

<p align="center"><img src="samples/terrain/sheet.png" width="720" alt="Pixel art maps seen from above: a village at noon and at night, a meadow at sunset, an autumn wood, a beach, a camp, an oasis and a frozen swamp" /></p>

`pixelai new "pueblo de noche" -o town/` paints a finished map on 16x16 cells, with editable ground, props and hour of the day. `pixelai tileset "hierba y agua" -o lake/` gives the tiles for your own map in Tiled or Godot, `pixelai tileset "mazmorra" -o crypt/` a whole dungeon in tiles with props, collisions, lights and a level that both open, and `pixelai landscape "bosque al amanecer" -o wood/` a side view in planes for parallax. See [terrain](docs/terrain.md) and [landscapes](docs/landscapes.md).

<p align="center"><img src="samples/terrain/dungeons.png" width="720" alt="A pixel art dungeon with a treasure on a red rug, a cave with a camp and cold crystals, sixteen dungeon props, and the dungeon in brown stone over lava" /></p>

`pixelai new "mazmorra" -o dungeon/`, `"mazmorra con lava"` or `"cueva"` open a map with walls, and lights that decide what is seen first. See [dungeons](docs/dungeons.md).

`pixelai plan "aldea de pescadores" -o fishing/` decides a place of your own before it is drawn, and `pixelai judge fishing/` compares its versions blind. See [composition](docs/composition.md).

## Grass, bushes and trees

<p align="center"><img src="samples/greenery/sheet.png" width="720" alt="Pixel art trees, bushes, a floating grass island, a seamless grass tile, hanging turf and a grass tuft" /></p>

`pixelai new "grass" -o grass/` gives a seamless tile; `"seto rojo"`, `"grass island"` or `"mata de hierba"` give the plant. See [greenery](docs/greenery.md).

## Inventory items

<p align="center"><img src="samples/items/warm-light.png" width="720" alt="One hundred and seven pixel art inventory items: weapons, potions, minerals, crops, food and tools" /></p>

`pixelai new "iron sword" --size 16 -o sword/` starts from an editable recipe. At 16x16 each item is [typed pixel by pixel](docs/small-items.md), one letter per tone; at 32x32 it is built from parts with a [material](docs/materials.md). Choose `--outline ink|neutral|warm|cool` and `--light warm|cool|neutral`. See the [items skill](skills/pixelai-items-icons/SKILL.md).

<p align="center"><img src="samples/items/named-parts.png" width="760" alt="Swords, shields, helmets, spell books and potions in six versions each: every part has the color that the request gave it" /></p>

Name a part and its color, in English or in Spanish: `pixelai new "espada de oro con mango negro" -o sword/`, `"dark green shield with a wooden rim"`, `"corona de plata con gemas azules"`. One approved drawing gives a [whole shelf](docs/small-items.md#one-drawing-many-items), and `pixelai items save anchor anchor16/ anchor32/ --words ancla` [keeps it as a recipe](docs/small-items.md#adding-a-recipe) for every session after this one. What nobody has drawn yet does not start from zero either: `pixelai new "jabón" -o soap/` brings the closest recipe and [the feature that names it](docs/small-items.md#what-names-a-thing), and `pixelai items --ideas` lists more than 300 of them.

<p align="center"><img src="samples/items/shining-set.gif" width="630" alt="Twenty-three pixel art icons in inventory slots: a hard band of light crosses each one in turn" /></p>

A set is finished as a set. `pixelai critique items/ --set icons` names two icons that look the same at a glance, `pixelai palette share items/ -o pack/` gives all of them one palette, `pixelai fx pack/ -e sheen_sweep -o animated/` makes them shine, and `pixelai showcase animated/ -o cover.gif --fit 630x500` draws the picture above for a store page.

<p align="center"><img src="samples/items/enchanted.gif" width="684" alt="Twenty-four animated pixel art items with an element: a burning sword, a frozen axe, a poisoned dagger, a hammer with lightning, a magic staff and more" /></p>

`pixelai new "espada de fuego animada" -o sword/` puts one of 14 elements on an item, and `pixelai fx pack/ -e enchant:element=ice -o ice/` puts it on finished sprites. See [enchanted items](docs/enchanted-items.md).

## One palette for a whole game

<p align="center"><img src="samples/palettes/sheet.png" width="720" alt="The same pixel art village and the same mountains painted with twelve palettes: farm, autumn, snow, cherry trees, desert, ghosts, forest, volcano, candy, beach, haunted and swamp" /></p>

`pixelai palette design "bosque de otoño" -o pal/` mixes a palette for a place, and `--palette pal/palette.json` gives it to every sprite, map, tileset, landscape or effect, by day and by night. `pixelai palette critique` says what is wrong with any other. See [color and light](docs/color-and-light.md#one-palette-for-a-game).

## Work with existing sprites

`pixelai sprite catalog pack.zip` finds images and possible timing files. Use `pixelai sprite import hero/sheet.png -o work/` to keep a drawing editable, `pixelai sprite proof work/ -o film.png` to check every hold and `pixelai sprite export work/ -o game/` for a registered PNG atlas, JSON and Godot SpriteFrames. See [sprite files](docs/sprite-files.md).

## Sell a pack

`pixelai release build sprites/ --title "Iron Tools" -o release/` writes a ZIP for itch.io with its license, cover, screenshots and page text. It only packs what the user approved. See [release](docs/release.md).

## Effects

<p align="center"><img src="samples/effects/board.gif" width="720" alt="Animated pixel art effects: explosions, fire, magic, hits, status loops and projectiles in several elements" /></p>

`pixelai new "explosión de hielo" -o blast/` starts from an editable recipe: a timeline of flat marks, at 16x16 or 32x32, in any element or color. `pixelai effects --only fireball,explosion --theme fire,ice -o pack/` writes strips, times and Godot files. See [effects](docs/effects.md).

## Quickstart

Requires **Python 3.11+**.

```bash
git clone https://github.com/Tolgrim-arch/PixelAI-Tools.git
cd PixelAI-Tools
python -m pip install -e .
pixelai --help
pixelai vfx gem -o gem.gif --frames 16 --scale 4
```

Explore the [CLI toolkit](#explore-the-toolkit), [agent integration](#built-for-ai-coding-agents), and [visual portfolio](portfolio/).

## Why PixelAI-Tools?

| Create | Animate | Inspect |
| :--- | :--- | :--- |
| Sprites, isometric buildings, tiles and voxel stacks | Character cycles, procedural VFX and multi-direction sheets | Pixel-level differences, palette quality and tile seams |

**Built for repeatability.** JSON recipes and CLI commands make generated output reproducible. Agents can discover commands through structured JSON instead of guessing flags.

**Made for game workflows.** Export PNG sprite sheets, animated GIFs, metadata and preview assets from the same toolchain.

> [Portfolio](portfolio/) · [Full command reference](docs/SHOWCASE.md#cli-toolkit-overview) · [Agent guide](docs/cli-para-agentes.md)

## Explore the toolkit

| Workflow | Start here | Result |
| --- | --- | --- |
| Sprite rendering | `pixelai render` | PNGs, sprite sheets and GIFs from JSON recipes |
| Acts of a character | [`pixelai act "caballero" -o knight/`](docs/characters-and-motion.md) | Idle, walk, run, jump, attack, hurt and defeat with times, hit frame and Godot files; [`--views all`](docs/characters-in-four-directions.md) for four directions |
| Animation | `pixelai rig`, `pixelai pack` | Bone cycles, and every act of six farm animals |
| Side-view landscape in parallax planes | [`pixelai landscape "bosque al amanecer" -o wood/`](docs/landscapes.md) | Mountains, forest, hills, desert or coast; seasons, hours and weather; PNG planes and a Godot scene |
| Tileset playtest | [`pixelai tileplay -o meadow`](docs/tileplay.md) | Walk across seams and bridges, inspect collisions and export a GIF and Tiled map |
| Coastal test map | [`pixelai stack map samples/blue-gt-stack --guest @compact -o lap.gif`](docs/stack-map.md) | Preview sprites together, follow one actor or inspect ground anchors |
| Stack pixel repair | [`--pixel-perfect auto`](docs/stack-motion.md#pixel-perfect-projection-repair) | Clean native stack projections before outlining. Use `diagnose` to inspect candidates. |
| Rigged humanoid | [`pixelai stack animate --preset humanoid -o hero --directions 8`](docs/stack-motion.md) | Editable joints, walk and idle cycles, PNG atlas and GIF |
| 3D inspired assets | `pixelai stack`, `pixelai sdf` | Rotating sprite stacks and multi-direction sheets |
| Palette | [`pixelai palette design "mazmorra" -o pal/`](docs/color-and-light.md#one-palette-for-a-game), `palette critique`, `palette share` | A palette for a place, what is wrong with any other, and one table for a finished pack |
| Finishing | [`pixelai fx pack/ -e sheen_sweep -o animated/`](docs/small-items.md#a-set-of-icons), `pixelai showcase` | The same shine, float or flash for a whole set, and its picture for the store page |
| Quality checks | `pixelai inspect`, `pixelai tilecheck` | Pixel diagnostics and tile seam checks |

## Built for AI coding agents

Run `pixelai install codex --project . --dry-run` in your game, review the file list and repeat without `--dry-run`. Verify the installed guides with `pixelai doctor --agent codex --project .`. Choose `claude`, `antigravity`, `gemini` or `cursor` for other agents. Omit `--project .` for your user profile.

Ask for a sprite with `pixelai new "red potion" -o potion/` and iterate with `pixelai check potion/spec.json` ([agent quickstart](docs/agent-quickstart.md)). Discover available commands with `pixelai commands --json`. Inspect arguments with `pixelai commands workflow preview --json`. The [agent CLI guide](docs/cli-para-agentes.md) documents structured output; [`skills/`](skills/) contains task-specific instructions.

## More to explore

- [Visual portfolio](portfolio/)
- [Complete asset catalog](portfolio/CATALOG.md)
- [Complete showcase and command reference](docs/SHOWCASE.md)
- [Pixel art creation workflow](docs/pixel-art-workflow.md)
- [Benchmarks](benchmarks/README.md)

## Current limits

Characters turn in four directions, not eight. `critique` measures the rhythm, weight and shape of a motion, not its character: open the film and compare versions with `pixelai judge`. See the [detailed strengths and limitations](docs/SHOWCASE.md#strengths--limitations-analysis).

## License

MIT — see [LICENSE](LICENSE).

---
