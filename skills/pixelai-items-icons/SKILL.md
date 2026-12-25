---
name: pixelai-items-icons
description: Generate pixel art RPG items, inventory icons, potions, swords, shields, chests, gems, keys, coins, and food with warm/cool shading and a neutral, warm or cool outline. Use whenever the user asks for item icons, loot drops, weapons, potions, chests, gems, keys, or inventory sprites. DO NOT trigger for HUD bars/panels/hearts (use pixelai-ui-hud), trees/crops/rocks (use pixelai-foliage-nature), or characters/creatures (use pixelai-characters-* / pixelai-creatures-topdown).
---

# pixelai-items-icons

Build items from described parts. The engine lights them, picks warm and cool
tones and draws the external outline; you decide the design.

## 1. Start

```sh
pixelai items                                  # recipes and the words that select them
pixelai new "iron sword" -o sword/             # editable recipe, already rendered
pixelai new "war drum" -o drum/                # no recipe: describe it as parts
```

| Option | Values | Use |
| --- | --- | --- |
| `--size` | 16 (default), 32 | Native size. Each size is drawn natively, not resized. Use one size for the whole set; 32 only if 16 cannot hold what names the item. |
| `--outline` | `ink` (default), `neutral`, `warm`, `cool`, `classic` | External 1px border. `ink` is near-black and opens on lit edges. The next three darken the color they touch; `classic` is one fixed dark. |
| `--light` | `warm`, `cool`, `neutral` | Warm light gives cool shadows. Cool light gives warm shadows. |
| `--angle` | degrees | 45 for the inventory diagonal, 0 upright, any other for an item in use. Light stays upper left. |

`pixelai items --materials -o m.png` shows every material.

Color and material words in the request are applied (`"espada de oro"`,
`"ruby ring"`). Words that were not drawn come back in `warnings`: add them by
editing parts. Pick sensible defaults and deliver a first sprite instead of
asking the user technical questions.

## 2. Edit parts

`ops[0].colors` recolors. `ops[0].parts` holds the design, one part per line,
from back to front. Full field list: `pixelai guide --op shaded_parts`.

```json
{"id": "body", "shape": "ellipse", "cx": 16, "cy": 21, "rx": 9, "ry": 10, "color": "wood", "material": "wood"}
```

- Two or three big parts give the silhouette. Check it before adding trims.
- Set `material` on every part: `metal`, `glass`, `liquid`, `gem`, `crystal`, `wood`, `stone`, `leather`, `cloth`, `paper`, `fruit`, `baked`, `meat`, `bone`. It brings reflections, worn edges, glints and grain. A bare color looks like plastic. Read [materials](../../docs/materials.md) (`pixelai knowledge get materials`) before a new item: it lists how to build potions, books, ingots, crystals and more.
- Anything with corners is a `prism` in 3/4 view. Draw details `"on": "ID.front"`, `ID.top` or `ID.side`.
- `texture` (`planks`, `weave`, `scales`, `fur`...) is for walls, roofs, wicker and animals from 24px up. See [shading](../../docs/shading.md#textures).
- `tone` marks (-2..2, usually with `on`) add seams, folds and dents. A few are enough.
- Never draw a dark line between parts: contact shadows already separate them.
- A material word in the request changes the surface too: `"wooden shield"`, `"espada de cristal"`.

## 3. Check

```sh
pixelai check sword/spec.json
pixelai check sword/spec.json --compare-outlines   # neutral, warm, cool on three backgrounds
```

Open `review.png` and judge it at 1x: is the object recognizable without its
name? Fix the silhouette before the shading. `grip` in the result is the pixel
where a hand holds the item. A passing check is not visual approval.

## Sets

Keep `size`, `light` and `outline` equal across one inventory.
`pixelai items -o sheet.png --outline warm` previews every recipe with one look.
The older `item_rig` op still renders existing specs; use recipes for new items.
