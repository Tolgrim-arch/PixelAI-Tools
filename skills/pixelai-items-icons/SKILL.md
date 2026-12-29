---
name: pixelai-items-icons
description: Generate pixel art RPG items, inventory icons, potions, swords, shields, chests, gems, keys, coins, and food with warm/cool shading and a neutral, warm or cool outline. Use whenever the user asks for item icons, loot drops, weapons, potions, chests, gems, keys, inventory sprites, or items with an element such as a fire sword, a poisoned dagger or a mana potion. DO NOT trigger for HUD bars/panels/hearts (use pixelai-ui-hud), trees/crops/rocks (use pixelai-foliage-nature), or characters/creatures (use pixelai-characters-* / pixelai-creatures-topdown).
---

# pixelai-items-icons

Items are 16x16. Use 32x32 only when the game needs it, and nothing larger: big
canvases ask for detail that ends up lumpy and plastic. Read
[small items](../../docs/small-items.md) (`pixelai knowledge get small-items`)
before drawing one, and [criterion](../../docs/criterion.md) once per session: the default
verdict is **reject**.

## 1. Start

```sh
pixelai plan "war drum" -o drum/               # new design: three silhouettes, one feature, separated values
pixelai items --size 16 -o sheet.png           # recipes, and a sheet to match their look
pixelai new "iron sword" --size 16 -o sword/   # editable recipe, already rendered
pixelai new "war drum" --size 16 -o drum/      # no recipe: names_it says what a player must see, and the closest recipe is the start
pixelai items --ideas weapons                  # what games ask for and nobody has drawn: the next ones to draw
```

| Option | Values | Use |
| --- | --- | --- |
| `--size` | 16 (default), 32 | 16 is typed pixel by pixel; 32 is built from parts. Neither is a resize of the other. One size for the whole set; 32 only if 16 cannot hold what names the item. |
| `--outline` | `ink` (default), `neutral`, `warm`, `cool`, `classic` | External 1px border. `ink` is near-black and opens on lit edges. The next three darken the color they touch; `classic` is one fixed dark. |
| `--light` | `warm`, `cool`, `neutral` | Warm light gives cool shadows. Cool light gives warm shadows. |
| `--angle` | degrees | 45 for the inventory diagonal, 0 upright, any other for an item in use. Light stays upper left. Only at 32. |

`pixelai items --materials -o m.png` shows every material.

Color and material words in the request are applied (`"espada de oro"`,
`"ruby ring"`), each one to the part that it describes: `"escudo azul con borde dorado"`,
`"sword with a red grip and a blue gem"`. So are elements: `"espada de fuego"` burns and
`"daga envenenada"` drips. Pass the words of the user as they are, in their language.
Words that were not drawn come back in `warnings`: add them by editing the drawing.
Pick sensible defaults and deliver a first sprite instead of asking the user technical questions.

For a shelf of one item (tiers, elements, factions) ask for it several times and change
two or three parts each time: [one drawing, many items](../../docs/small-items.md#one-drawing-many-items).

## 2. Draw at 16x16

`ops[0].rows` holds one letter per pixel and `ops[0].colors` the materials. Each
color owns five letters from dark to light: `12345`, `abcde`, `vwxyz`, `ABCDE`.

- Fill the outline with base letters first (`3`, `c`, `x`), check, and go on only if the black shape names the object.
- Light on the upper left, shadow on the lower right, in patches of three pixels or more. Never in rings.
- Enlarge the feature that names the object (`names_it` in the answer of `new`) and leave out the rest. Two or three materials, one accent. See [what names a thing](../../docs/small-items.md#what-names-a-thing).
- Draw at most 14x14. The engine adds the border.

## 3. Edit parts at 32x32

`ops[0].colors` recolors. `ops[0].parts` holds the design, one part per line,
from back to front. Full field list: `pixelai guide --op shaded_parts`.

```json
{"id": "body", "shape": "ellipse", "cx": 16, "cy": 21, "rx": 9, "ry": 10, "color": "wood", "material": "wood"}
```

- Two or three big parts give the silhouette. Check it before adding trims.
- Set `material` on every part: `metal`, `glass`, `liquid`, `gem`, `crystal`, `wood`, `stone`, `leather`, `cloth`, `paper`, `fruit`, `baked`, `meat`, `bone`. It brings reflections, worn edges, glints and grain. A bare color looks like plastic. Read [materials](../../docs/materials.md) (`pixelai knowledge get materials`) before a new item: it lists how to build potions, books, ingots, crystals and more.
- Anything with corners is a `prism` in 3/4 view. Draw details `"on": "ID.front"`, `ID.top` or `ID.side`.
- Handles and hoops are a `loop`. Rope, braids and wrapped grips are a `stroke` or a `loop` with a `wrap`.
- `texture` (`planks`, `weave`, `scales`, `fur`...) is for walls, roofs, wicker and animals from 24px up. See [shading](../../docs/shading.md#textures).
- `tone` marks (-2..2, usually with `on`) add seams, folds and dents. A few are enough.
- Never draw a dark line between parts: contact shadows already separate them.
- A material word in the request changes the surface too: `"wooden shield"`, `"espada de cristal"`.

## An element on an item

```sh
pixelai new "espada de fuego" -o sword/            # a still; add "animada" for its loop of 8 drawings
pixelai fx pack/ -e enchant:element=ice -o ice/    # the same for finished files, also of other artists
```

Read [enchanted items](../../docs/enchanted-items.md) (`pixelai knowledge get enchanted-items`) before you edit one. Three rules decide most of it:

- Judge the item without its `fx` first. Flames do not repair a silhouette that nobody can name.
- One part burns: the blade, not the grip. The part that stays cold makes the other look hot.
- One element for each item, and only on the special ones. In the hand of a character, keep `colors` and delete `fx`: the game adds the sparks.

## 4. Check

```sh
pixelai check sword/spec.json
pixelai check sword/spec.json --compare-outlines   # neutral, warm, cool on three backgrounds
pixelai judge sword/                               # blind: at least three distinct versions, three defects each
```

Fix every entry of `critique`, or say why the subject should stay that way.

Open `review.png` and judge it at 1x: is the object recognizable without its
name? Fix the silhouette before the shading. `grip` in the result is the pixel
where a hand holds the item. A passing check is not visual approval.

## 5. Keep it for the next session

An item without a recipe is drawn again from zero every time. Save it once it is approved, at both sizes:

```sh
pixelai items save brazier brazier16/ brazier32/ --words brasero "fire bowl" --color flame --material metal --charge flame
```

`--color` is what "blue brazier" paints, `--material` what "iron brazier" paints and `--charge` what an element fills. A refusal writes nothing and lists every repair.
Open `recipe.png` before you commit: it shows the item in use and beside those that look most like it. See [adding a recipe](../../docs/small-items.md#adding-a-recipe).

## Sets

Keep `size`, `light` and `outline` equal across one inventory. Each item needs its own silhouette **and** its own main color.

```sh
pixelai critique items/ --set icons                  # items/ holds one folder for each icon. Pairs that get mixed up at a glance, odd sizes, odd borders, too many colors
pixelai judge items/ -o review/                      # name them blind and rank them; redraw the worst quarter
pixelai palette share items/ -o pack/ --colors 64    # one palette for the finished set
pixelai fx pack/ -e sheen_sweep -o animated/         # the same idle for all: strips, times, GIFs and Godot files
pixelai showcase animated/ -o cover.gif --fit 630x500   # the cover of the pack, with all of them shining in turns
```

An icon in a menu only shines. A pickup on the ground also floats: add `-e float_bob:amplitude=1 --frames 24`.
Open `animated/film.png`: a GIF only shows you its first picture. A blast or a cut that the item makes is an [effect](../pixelai-vfx-animations/SKILL.md) in its own file.

`pixelai items --size 16 -o sheet.png --outline warm` previews every recipe with one look.
The older `item_rig` op still renders existing specs; use recipes for new items.
