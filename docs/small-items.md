# Small items: drawing at 16x16

Items are drawn at 16x16, or at 32x32 when a game really needs it. Never larger:
every extra pixel asks for detail, and detail without a trained hand turns into
lumps and plastic shading.

A 16x16 item is typed, pixel by pixel, with the `tone_rows` op. Do not scale a
bigger design down, and do not use `shaded_parts` at this size: an edge that
falls between two pixels rounds to a bump, and a buckle that takes a tenth of
the object becomes one gray dot.

```sh
pixelai new "red potion" -o potion/        # a recipe, already drawn: edit rows or colors
pixelai new "compass" -o compass/          # no recipe: an empty 14x14 drawing and a brief
pixelai items --size 16 -o sheet.png       # all recipes, to match their look
```

## The letters

Each color owns five letters, dark to light. Position 3 is the color itself.

| Color in `colors` | Deep shadow | Shadow | Base | Light | Glint |
| --- | --- | --- | --- | --- | --- |
| 1st | `1` | `2` | `3` | `4` | `5` |
| 2nd | `a` | `b` | `c` | `d` | `e` |
| 3rd | `v` | `w` | `x` | `y` | `z` |
| 4th | `A` | `B` | `C` | `D` | `E` |

`.` is empty and `#` is ink for eyes, slits and holes. The engine turns shadows
cool and lights warm, and adds the border, so draw at most 14x14 and never type
the border.

```json
{"op": "tone_rows", "colors": {"liquid": "#cf2f48", "glass": "#a9cfdc", "cork": "#b0733f"}, "rows": [
  "....yyxw....",
  "....xxww....",
  "...eddddc...",
  "....dcbb....",
  "....dcbb....",
  "...dcccbb...",
  "..dcccccbb..",
  ".d44444444b.",
  ".de4333332b.",
  ".de3333332b.",
  ".dd3333322b.",
  "..d333322b..",
  "...cbbbbb..."]}
```

## How to draw one

1. **Name the feature.** A key is a ring and teeth. A frog is two eyes above a wide mouth. Draw that feature larger than it is and leave out what does not help to name the object.
2. **Draw three outlines** in `pixelai plan` and pick one at 1x ([criterion](criterion.md)).
3. **Type the outline first**, filled with the base letter of each material. Render it. If the black shape in the review does not name the object, no shading will.
4. **Shade by side, not by ring.** Light letters on the upper left, base in the middle, shadow on the lower right. Rings of tone that follow the outline make a pillow, which is the plastic look.
5. **Keep tones in patches of three pixels or more.** Single pixels are for eyes, glints and rivets.
6. **Change the order of the letters with the material**, as in the table below.
7. **Stop.** Two or three materials, one accent, one to three glints.

| Material | Rows across the form, lit side first | Mark |
| --- | --- | --- |
| Metal blade | `4432` with one `5` at the tip | A hard step between 4 and 3, no soft middle |
| Gold, coin | `5543322`, and a `2` line inside the rim | Relief is one dark edge and one light edge |
| Wood | `4434432` repeated down the boards | Shadow lines run along the grain |
| Stone | Flat patches of `4`, `3` and `2` | Broken corners, no glint |
| Cut gem | `455443` above, `3` line at the girdle, `4332` below | Rows change at once, never blend |
| Glass | Border `d`, inside `c` and `b`, liquid with a light top row | The top row of a liquid is all light |
| Fruit, meat | `455443332` | The glint sits inside, not on the edge |
| Paper | Almost all `4`, edges `3` | Text is short runs of a dark letter |

## Shapes that work

| Object | Drawing |
| --- | --- |
| Sword, spear, arrow, staff, axe, pickaxe | Diagonal from bottom left to top right. A shaft is `dcb` moved one pixel per row; a blade is four letters wide |
| Shield, heart, helmet, armor, hat | From the front, symmetrical outline, with the light on one side only |
| Book, chest, scroll, can, jar | From the front with a light top row or lid. A 3/4 view needs 32px |
| Crate, box | Turned to 3/4: a lit top of three rows, the front with a pale frame, a dark inside and one brace, and a side three pixels wide |
| Rock, ore, coal, loaf | Wider than tall, flat base, highest point off center |
| Animal | Big head, `#` eyes with one glint above or beside, body smaller than the head |

## A set of icons

A player finds an item by its shape and its main colors, before any detail.

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| "Every item icon needs to have a distinct silhouette and color palette so that it's instantly recognizable" | [Riot Games](https://www.leagueoflegends.com/en-us/news/dev/preseason-item-shop-update/), League of Legends | `pixelai critique items/ --set icons` compares every pair at a glance and names the ones that get mixed up (`same_look`). Change the silhouette first |
| 16x16 for a world of 16px tiles, about 6 colors or fewer, and the same projection for all | [Raymond Schlitter](https://www.slynyrd.com/blog/2019/12/21/pixelblog-24-items), Slynyrd | One `--size`, `--light` and `--outline`. `pixelai palette share items/ -o pack/` when the set is finished |
| "Idle animations should be simple and non-distracting", and equal in the whole set | Raymond Schlitter | In an inventory, only a shine: `pixelai fx pack/ -e sheen_sweep -o animated/`. On the ground, add `-e float_bob:amplitude=1 --frames 24` |

Two items with the same material need two silhouettes: our loaf was an ingot in brown until it became round.
An item with fire, ice or venom on it: see [enchanted items](enchanted-items.md).

## When it fails

| You see | Cause | Fix |
| --- | --- | --- |
| A lump with no name | Too many parts, or the main feature is too small | Remove parts until the outline reads, then enlarge the feature |
| Plastic | Tones follow the outline, or every material has the same smooth steps | Light one side only and use the material rows above |
| Dirt | Single pixels of tone | Join them into patches or delete them |
| A different object (a horn that looks like a bird) | The outline is shared with something more common | Turn it or add its telling part: the strap, the ring, the teeth |
| Thin parts vanish | One pixel wide, close in value to the border | Two pixels wide with a light letter on the lit side |
| It looks bigger than the rest of the set | It fills 14x14 with one block | Leave air: draw small objects 10 to 12 pixels long; the border adds two |

## At 32x32

`shaded_parts` works from this size up: see [materials](materials.md). Keep the
same discipline: under ten parts, no rivets or stitches, and one accent. The
engine already joins crumbs of tone into the area around them.

## Adding a recipe

Each file in `library/items/` has `parts` for 32px and `small` for 16px, with its
`tones` and `rows`. Add both, render `pixelai items --size 16 -o sheet.png`, and
judge the new item next to the others at its real size.
