---
name: pixelai-ui-hud
description: Generate matching pixel art game interfaces with pixelai ui - panels, buttons with every state, health and mana bars, liquid orbs, heart containers, inventory slots, tabs, banners, cursors - with slice margins, atlas and preview. Use whenever the user asks for UI, HUD, menus, health bars, hearts, dialogue frames, inventory grids or buttons. DO NOT trigger for the item icons inside slots (use pixelai-items-icons) or dialogue portraits (use pixelai-portraits).
---

# pixelai-ui-hud

## From a request to a set

```sh
pixelai ui "interfaz de fantasía dorada" -o kit/   # everything, in one look
pixelai ui "menú mágico morado" -o menu/           # only what the sentence names
pixelai ui 'botón "Jugar" verde' -o play/          # quoted text becomes the label
pixelai ui kit/kit.json                            # render again after an edit
```

1. Pass the user's own sentence. Do not ask for technical settings. A missing choice gets a default.
2. **Open `screen_x4.png` and `sheet.png`.** The screen is a made-up game view: check that text reads, that the normal, hover, pressed and disabled buttons differ at a glance, and that full and empty bars differ in value.
3. Read `warnings`: words the tool did not use. Set them in `kit.json`.
   The default verdict is **reject** ([criterion](../../docs/criterion.md)). Look at the screen at 1x and answer: what do you read first, and is it the health? Which button is chosen? Could you read the text in half a second? One "no" and you change `look`.
4. To change the set edit `look` (all parts) or one entry of `parts`, then run the last command. Add parts freely: any `ui_part` fields work (`pixelai guide --op ui_part`).

| Style | Looks like | Words that pick it |
| --- | --- | --- |
| `metal` | Beveled rails, riveted corners with a stone, glassy fills | medieval, fantasy, gothic, dark |
| `arcane` | Bright line, thick colored lower edge, clouds behind the text | magic, night, dream, purple |
| `cozy` | Colored border, cream line, flat warm faces | farm, cute, puzzle, mobile |
| `retro` | White line, stitched trim, plaid, buttons that invert when chosen | classic RPG, turn-based, battle |

`frame` is a material (silver, iron, gold, bronze, wood, bone, amethyst, navy, ink) or a color.
`accent` colors buttons, stones and banners; `content` is the inside of panels and slots.

## What the kit gives a game

- `parts/NAME.png`, `atlas.png`, and `manifest.json` with `region`, `slice` margins and the `content` or `fill` box of each part.
- **Resize panels and buttons by slicing.** Fixed corners, and set the edges and center to **tile**, not stretch (Godot `axis_stretch_*` = Tile; Unity Image Type = Tiled). Buttons and bars grow in width only.
- **Bars**: draw `under`, then `progress` cropped at the fill level, then `tip` with its right side on that point. Godot `TextureProgressBar` takes the first two directly. A bar with `segments` has no slice: render it at each width.
- All button states share one canvas. A pressed button moves down by `press_offset`; move its text with it.

## Rules behind the look

Read [interfaces](../../docs/interfaces.md) before you add a part or a style. In short: two materials (frame and content), dark border outside, light line inside, light from the upper left, decoration at the corners and nothing where text goes.

## Inside a larger spec

```json
{"width": 128, "height": 48, "style": "lineless", "auto_pad": false, "ops": [
  {"op": "ui_part", "part": "panel", "w": 128, "h": 48, "style": "metal", "frame": "gold"},
  {"op": "ui_part", "part": "gauge", "shape": "heart", "w": 17, "level": 0.5, "fill": "side", "x": 12, "y": 14, "accent": "#c8262c"},
  {"op": "ui_part", "part": "bar", "w": 80, "h": 14, "level": 0.6, "x": 34, "y": 15, "accent": "#c8262c", "frame": "gold"}
]}
```

Use `"style": "lineless"` in the spec, because every part draws its own border.
The older `ui_rig` op still renders existing specs and backs the managed `uicheck` flow. Use `ui_part` for new art.
