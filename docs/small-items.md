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
pixelai new "espada azul con mango negro" -o sword/   # a color goes to the part that it describes
pixelai new "brazier" -o brazier/          # no recipe: an empty 14x14 drawing and a brief
pixelai items --ideas                      # what games ask for and nobody has drawn yet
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
| Skull | Eye sockets two or three pixels wide with ink inside, a nose of two, teeth cut by short dark lines. Brow, cheekbones and forehead are light |
| Crown, egg, glove | Never a mirror of itself: turn a crown and an egg a little, and light one side of the glove |
| Scales | At 16, a net of one step darker laid in diagonals. Lone dark pixels turn a dragon egg into a strawberry. At 32, rows of pointed edges, each one half a scale to the side |
| Leaves of a herb | Pointed, in a fan, told apart by tone. Gaps between them fill with border and become black sticks |
| Glove | A cuff narrower than the hand, or it looks like a stand. A color that is neither skin nor barrel |

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| "The problems here are in construction, lighting, and texturing, not the colours" | [eishiya](https://pixeljoint.com/forum/printer_friendly_posts.asp?TID=26374), to somebody who asked for help with a first set of items | Do not repaint an icon that looks wrong. Thin the edge of the axe, put a shadow on the sides of the shield, turn the ring and make it small |
| "the brows, cheekbones, and forehead highlighted to give the skull some noticeable form" | [imonk](https://itch.io/t/1835395/pixel-tutorial-skeleton-heads) | Decide the expression with the sockets, then light the bones that stick out |
| "one must strike a balance between necessary information and implied details" | [Raymond Schlitter](https://www.slynyrd.com/blog/2023/11/26/pixelblog-47-tiny-pixels) | Draw the two or three scales, planks or strings that the light touches. The eye adds the others |

## What names a thing

Say in one sentence what a player has to see, before the first pixel. For more than 300 things without a drawing the library says it already:

```sh
pixelai items --ideas            # their names, by kind
pixelai items --ideas food       # one kind, with the sentence for each thing
pixelai new "jabón" -o soap/     # starts from the closest recipe, an ingot, in the colors of soap
```

`names_it` in the answer is that sentence: "A pale bar with round corners and a pressed mark, with three bubbles of different sizes above it." `check` answers `still_the_start` while the drawing is
an ingot in other colors, and `pixelai items save soap soap16/ soap32/` takes the soap off the list. For a thing that is not there, write the sentence yourself:

1. **Look for what its nearest neighbor does not have.** The barb names a fish hook, the ring at its end a kunai, the magazine a rifle. That part gets a third of the drawing.
2. **Cut it or take a slice** when the whole is a ball: watermelon, coconut, avocado, cake, pizza.
3. **Draw two or three** when one is a scratch: nails, cherries, coins, cartridges.
4. **Leave air.** The gaps name a cage, a ladder, a fork and a chain. Under two pixels the border fills them, and the cage is a basket.
5. **Choose the view that shows the name**: the diagonal for what is long, the front for what is equal on both sides, 3/4 from above for bowls, rings and dishes.

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| "you're trying to show only what you need, to convince the viewer that this icon is what it says it is" | [Shadow Heroes](https://www.moddb.com/news/developer-blog-the-anatomy-of-an-icon), on the parts of an icon | One sentence, one feature. A detail that is not in it is a candidate to delete |
| "The cabbage simply reads better this way" | [Raymond Schlitter](https://www.slynyrd.com/blog/2021/10/24/pixelblog-34-on-the-farm), who tilts every crop of a farm except that one | A rule of the set gives way when the thing loses its name |
| "excessive colors and no outlines would result in them simply looking like down scaled photos" | [Raymond Schlitter](https://www.slynyrd.com/blog/2020/9/30/pixelblog-30-food), on food | Few colors, far apart, and the border. Do not copy the texture of a photo |
| "it is always good to simplify the shapes and focus on giving them volume" | [iLKke](https://photonstorm.com/art/tutorials-art/16x16-pixel-art-tutorial), on tiles of 16x16 | First the outline, then the light on it. No detail repairs a bad shape |

## One drawing, many items

<p align="center"><img src="../samples/items/named-parts.png" width="760" alt="Five items in six colors each: swords, shields, helmets, spell books and potions whose parts were named in the request" /></p>

Name the part and its color, in English or in Spanish:

```sh
pixelai new "espada de oro con mango negro y gema roja" -o a/
pixelai new "dark green shield with a wooden rim and a golden emblem" -o b/
pixelai new "casco de hierro negro con penacho blanco" -o c/
```

- A color paints what it describes, the word after it in English and the word before it in Spanish. The rest keeps its own colors.
- The usual names work: grip, hilt or handle (mango, empuñadura), guard, gem, rim or border (borde), emblem, plume, strap, sole, cuff, cork, string, pages, spots, roof... `pixelai items` lists the colors of every recipe.
- "With gold" and "con rubíes" go to the trim and to the gems. In "red and gold sword" the second color goes to the trim. "Dark blue", "verde claro" and "red leather" work too.
- A part can hold an element: "espada con gema de fuego" ([enchanted items](enchanted-items.md)).
- What the drawing does not have is said in `warnings` and paints nothing. At 16 a sword has no gem: add it to the rows.

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| Start from a finished weapon: "swap around the colors, maybe add or remove some parts" | cheddar29, [Fire Emblem Universe](https://feuniverse.us/t/item-icons-how/20341) | One approved recipe gives a whole shelf. Change the blade, the guard and the grip, and not only the hue of everything |
| A simple color swap serves for items of one family, as with power-ups | [Raymond Schlitter](https://www.slynyrd.com/blog/2019/12/21/pixelblog-24-items) | Use it for tiers and for elements. Two items with different uses need two silhouettes |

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

A recipe is an approved drawing that everybody gets with `pixelai new NAME`. Without one, each session draws that item again from zero.
Draw it at 16 and at 32, each on its own grid, and save both:

```sh
pixelai items save brazier brazier16/ brazier32/ --words brasero "fire bowl" --color flame --material metal --charge flame
```

`--color` is what "blue brazier" paints, `--material` what "iron brazier" paints and `--charge` what an element fills.
Nothing is written while something is wrong. The answer lists every repair at once:

| It refuses | Because | Do this |
| --- | --- | --- |
| A name that leads to another drawing | Nobody could ask for the item | Choose another name, or take it from the old recipe if it belongs here |
| A color that no word names | "With a red handle" would paint nothing | Use the names that people use: `blade`, `grip`, `handle`, `gem`, `strap`, `lid`, `glass` |
| An entry of the critique | Everybody would copy the fault | Fix it, or say why it is right for this item: `--keep pillow="it glows from the inside"` |
| A color without pixels | A request for it would change nothing | Draw it or delete it |
| An item that looks like another one at a glance | A player mixes them up in a full bag | Change the silhouette first, then the main color |
| A drawing that breaks on fire, holy or in shadow | Its light and dark sides are not clear | Repair the plain drawing, not the fire |

A thing from `pixelai items --ideas` brings its names with it and leaves the list, so commit `library/ideas.json` too.

Then open `recipe.png`: the item plain, blue, golden, on fire and frozen, beside the three items that look most like it. `parts` in the answer has the words
that paint each color. If a usual one is missing, give that color another key.

To repair a recipe, take it out with `pixelai new NAME -o DIR`, edit its spec and save it with `--replace`. What you do not give stays:
`pixelai items save lantern --replace --words farolillo` only adds a name. Commit the file of `library/items/`.
