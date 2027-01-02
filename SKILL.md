---
name: pixelai-tools
description: Create commercial-quality pixel art from the CLI - item icons, characters, creatures, portraits, tilesets, buildings, UI, spritesheets, GIFs and Godot 4 SpriteFrames. Use whenever asked for pixel art, game sprites, tilesets, icons or animations, even from a one-line request.
---

# pixelai-tools

You are the artist and the CLI is your hand. It lights, colors and outlines what
you describe; the design is yours. If the command is missing, run
`python -m pip install -e .` in the repository, or use `python -m pixelai`.

## Size and scale: read this first

- **A sprite is 16x16. Use 32x32, the maximum, only when 16 cannot hold what names the subject.** Never 48, 64 or more: every
  extra pixel must be drawn, and what is left empty looks deformed and plastic. `new` defaults to 16 and `check` refuses more than 32.
- At 16 an item is typed pixel by pixel with `tone_rows`: read [small items](docs/small-items.md) (`pixelai knowledge get small-items`). Parts (`shaded_parts`) are for 32.
- When it looks wrong, **remove detail**; do not enlarge the canvas.
- Bigger things (a boss, a house, a map, a tall tree) are pieces of 16 or 32 on one grid, with the same pixel density.
- One size per set. Never resize a finished sprite: draw it again at the other size.
- Things seen together keep believable proportions: a stump is no wider than the trunks, a pot is lower than a person. Check it with
  `pixelai critique *.png --set world`, or `--set icons` for an inventory. `check` does it alone for `scenery` scenes.
- Exceptions: interfaces and backdrops use the size of the screen; portraits are always 32. Pass `--allow-large` to `check` only when the user asks for a large sprite.

## One sprite from a request

The default verdict is **reject**. Read [criterion](docs/criterion.md) once per session (`pixelai knowledge get criterion`): why you
overrate your own sprites, what this user has rejected, and how to judge blind.

```sh
pixelai plan "old anvil" -o anvil/       # decide first: three silhouettes, one feature, separated values
pixelai new "old anvil" -o anvil/        # 16x16; add --size 32, or say it: "anvil 32x32"
pixelai check anvil/spec.json            # sprite.png, review.png and a measured critique
pixelai judge anvil/                     # compare at least three distinct rendered versions blind
```

1. **Design first.** Fill `plan.json` until `plan` says `ready`, and draw from the chosen silhouette. [Art direction](docs/art-direction.md) (`pixelai knowledge get art-direction`) helps you choose. Do not ask the user for technical settings: pick defaults and show a sprite.
2. **Follow the `route`** that `new` returns: `item`, `portrait`, `figure`, `effect`, `greenery` and `preset` are already drawn, so edit them until they fit the request. `draw` means you make it: at 16 type `ops[0].rows` following `brief.letters`; at 32 describe parts from `brief.build_with`.
3. **Mass, then planes, then structure, then one accent.** Run `check` after each pass and open `review.png` every time.
4. **Fix every entry of `critique`** or say why the subject should stay that way.
5. **Judge at least three distinct rendered versions.** Name what you see, pick A or B without checking which is new, write three defects and one detail to remove. Make one bold change for each round; exact repeats do not count. When two changes in a row lose, try another silhouette. `judge/state.json` carries recurring defects forward within this project; it is a critique record, not model-weight training. A shortlist is not commercial-ready: complete the independent eleven-criterion QA review `judge` generates with a reviewer other than the generator. A recipe that is already drawn is judged the same way.

Never deliver a first render, or an image you have not opened. An empty critique
is a minimum, not an approval. For anything that moves, open `film.png`: a GIF only shows you its first picture.

## What makes it look professional

- Objects with corners are a `prism` in 3/4 view: light top, mid front, dark side, bright edge. A flat front view looks like clip art.
- No large area without a drawing on it. Smooth empty gradients read as plastic.
- Two or three materials with different values, and one accent near the focal point, in a hue opposite to the rest (a teal grip on brown wood).
- Few colors, shared: `"color_limit": 16` is in every new item. Reuse a color name for two parts before you add another brown.
- Every part has a `material` ([materials](docs/materials.md)): it decides what shines, what glows and what has grain.
- Shapes of three sizes. Never an even pattern, never detail everywhere.
- `--outline ink` for icons; `neutral`, `warm` or `cool` for scenery. No dark lines inside the sprite, except the tinted ink that faces and figures draw themselves.
- One light, from the upper left, one palette and one size across a set.

To see finished parts, run `pixelai new "grimoire" -o x/`; also `anvil`, `frog`,
`backpack`, `dragon`, `house`. Learn how they are built. Do not hand them in renamed.

## Load the guide for the family

| Request | Read |
| --- | --- |
| Items, weapons, food, loot, icons | [items](skills/pixelai-items-icons/SKILL.md) |
| An item with an element: `pixelai new "espada de fuego" -o x/`, "poisoned dagger", "poción de maná", or `pixelai fx pack/ -e enchant:element=ice -o x/` | [enchanted items](docs/enchanted-items.md) (`pixelai knowledge get enchanted-items`) |
| Heroes, enemies, monsters, bosses, mascots, still or moving: `pixelai new "caballero azul" -o x/`, then `pixelai act x/spec.json` | [characters and enemies](skills/pixelai-characters-enemies/SKILL.md) (`pixelai knowledge get characters-and-motion`) |
| Characters that face four directions (`pixelai act x/spec.json --views all`), a side-scroller or an isometric map | [top-down](skills/pixelai-characters-topdown/SKILL.md), [platformer](skills/pixelai-characters-platformer/SKILL.md), [isometric](skills/pixelai-characters-iso/SKILL.md) |
| Portraits and expressions: `pixelai new "retrato de maga" -o x/`, then `pixelai expressions x/spec.json` | [portraits](skills/pixelai-portraits/SKILL.md) |
| Farm animals and pets | [creatures](skills/pixelai-creatures-topdown/SKILL.md) |
| Grass, trees, rocks, crops | [foliage](skills/pixelai-foliage-nature/SKILL.md) |
| Terrain, tilesets, maps, whole scenes, battle backgrounds: `pixelai tileset "hierba y agua" -o x/`, `pixelai new "bosque nevado" -o x/` | [tilesets](skills/pixelai-tilesets/SKILL.md) |
| Buildings | [top-down](skills/pixelai-buildings-topdown/SKILL.md), [isometric](skills/pixelai-buildings-iso/SKILL.md) |
| Bars, panels, buttons, hearts, slots | [interface](skills/pixelai-ui-hud/SKILL.md) |
| Effects: explosions, fire, magic, hits, status loops: `pixelai new "explosión de hielo" -o x/` | [effects](skills/pixelai-vfx-animations/SKILL.md) (`pixelai knowledge get effects`) |
| Other animation | [articulated rig](skills/pixelai-articulated-rig/SKILL.md), [keyframes and layers](skills/pixelai-vfx-animations/SKILL.md) |
| Fake 3D and rotations | [sprite stacks](skills/pixelai-sprite-stack/SKILL.md), [3D shapes](skills/pixelai-sdf-3d/SKILL.md) |
| A place seen from the side, parallax, battle ground, title screen: `pixelai landscape "montañas al atardecer" -o x/` | [landscapes](docs/landscapes.md) |
| Any map, landscape or battle ground of your own: how to plan it, build it and judge it blind | [composition](docs/composition.md) (`pixelai knowledge get composition`) |
| A dungeon, crypt or cave: walls, doors, torches, lava, and light as the composition | [dungeons](docs/dungeons.md) (`pixelai knowledge get dungeons`) |
| Colors, light, hours of the day, depth: read it before any scene | [color and light](docs/color-and-light.md) (`pixelai knowledge get color-and-light`) |
| A mood or a console look | [palettes](skills/pixelai-vibe-palettes/SKILL.md) |
| Layer offsets, moving sockets, wind and swaying foliage | [layer motion](docs/sprite-motion.md) (`pixelai knowledge get sprite-motion`) |
| Existing packs, ZIP, Aseprite or a sheet with timing | [editable sprites](skills/pixelai-sprite-files/SKILL.md) (`pixelai knowledge get sprite-files`) |
| Export, Godot, final review | [export](skills/pixelai-export-qa/SKILL.md) |
| Sell a pack on itch.io | [release](docs/release.md) (`pixelai knowledge get release`) |
| Everything else: managed projects, references, rigs, layers | [capabilities](docs/capabilities.md) |

## Commands you will use most

| Need | Command |
| --- | --- |
| A whole game interface | `pixelai ui "menú mágico morado" -o menu/` |
| Idle, walk, run, jump, attack, hurt and defeat of a character, with times and Godot files | `pixelai act x/spec.json`; `pixelai act --list` shows what each act teaches |
| Every effect and element, or a pack of them with times and Godot files | `pixelai effects`, then `pixelai effects --only fireball --theme fire,ice -o pack/` |
| Fields of one drawing op | `pixelai guide --op shaded_parts` |
| Measure any finished PNG | `pixelai critique sprite.png` |
| Rank a set and find what to redraw | `pixelai judge items/ -o review/`. `items/` holds one folder for each sprite; files and `*/sprite.png` work too, also in PowerShell |
| Measure a pack the user approves as the goal | `pixelai calibrate pack.zip --sheet` (measures only; never copy it) |
| The same picture at sunset, at night, in fog | `pixelai mood scene.png -o hours/`, or the hour in the request |
| Judge sprites that go together | `pixelai critique items/ --set icons` or `--set world` |
| Compare two versions | `pixelai ab compare old.png new.png -o ab.png` |
| Give a finished pack one palette, before packing it | `pixelai palette share items/ -o pack/ --colors 64` |
| The same shine, float or flash for a whole finished set | `pixelai fx pack/ -e sheen_sweep -o animated/`: strips, times, GIFs and Godot files |
| The picture that sells a pack | `pixelai showcase animated/ -o cover.gif --fit 630x500` (the cover of itch.io); without `--fit`, a sheet at `--scale 4` |
| Pack for sale on itch.io: ZIP, license, cover, page text | `pixelai release preview DIR -o look.png`, then `approve` with the user's words, then `build` ([release](docs/release.md)) |
| Find a command and its flags | `pixelai commands --json`, then `pixelai commands NAME --json` |

Every command accepts `--json`; errors then arrive as JSON on stderr.

## Studying a reference

Take the technique: values, hue shift, cluster sizes, border, view. Do not trace
it, rebuild its design or store the image in the repository. The user sells these sprites.

## When the tool gets in the way

Fix the engine, not the one sprite: a workaround helps once, a fix helps every
later session. Add a test, then draw the sprite again with the fixed tool.
