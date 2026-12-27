# Art direction: from a request to a sprite worth selling

These rules come from measuring 154 professional icons (24 to 34 px) and from
studying portraits, tilesets and interfaces of the same level. They describe
technique. Never copy the design of someone else's sprite.

![Subjects built with these rules at 16px and 32px](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/art-direction/sheet.png)

Sprites are 16x16, or 32x32 at most. This page helps most at 32; to draw at 16 read [small items](small-items.md) as well.

## What professional sprites share

| Principle | Measured in 24-34px icons | How to get it here |
| --- | --- | --- |
| Every material has its own order of tones | Metal alternates, gems glow on the far side | Set `material` on every part: [materials](materials.md) |
| Three values, one per plane | Lights and darks 0.55 apart in OKLab lightness | `prism` for anything with corners; `form` and `finish` for the rest |
| No area without form | The largest untouched area is 10% of the inside | A second plane, a fold, a cast shadow. Not a texture, not scattered marks |
| Shapes inside the shape | By eye: the pictures were compressed, so their shapes cannot be counted | Two or three big, some medium, few small. As few as name the form |
| Near-black tinted border | Lightness 0.10 to 0.25, open where the light hits | `"outline": "ink"`, the default of `pixelai new` for items and drawn subjects |
| Hue moves with light | About 50 degrees between shadow and light | Automatic. `--light cool` for magic, night or ice |
| Worn, lit edges | A bright line where the top meets the front | Automatic on `prism`; otherwise a `tone: 1` or `2` stroke with `on` |
| Tilted, uneven silhouette | Half of them overlap only 70% with their mirror image | Draw objects in 3/4 view or on the diagonal. Tilt one side |
| One surprise | A leaf on the log, a drip, a bookmark, a chip | Add exactly one, near the focal point, in an accent color |

## What makes a sprite look like plastic

- One smooth gradient over a big part, with nothing drawn on it.
- A white oval highlight on everything, including wood, bread and cloth. Only `gloss` and `metal` shine.
- A front view with perfect symmetry.
- Every edge equally sharp and every part equally detailed.
- The same texture everywhere. Detail belongs near the focal point and on the border between light and shadow.

## Design before you type coordinates

`pixelai plan "SUBJECT" -o DIR/` turns these decisions into a file and checks them. See [criterion](criterion.md).

Answer these in one line each. They decide more than any rendering option.

1. **What names it?** The one feature that tells it apart at 1x: the horn of an anvil, the pages of a book.
2. **Which view?** Objects with corners: 3/4 from above. Long objects: 45 degree diagonal. Faces and creatures: 3/4 turn.
3. **Which materials?** Two or three, with clearly different values: dark leather, pale paper, bright metal.
4. **What story?** One sign of use or life: a chip, a patch, a drip, moss, a loose strap.

## Pick the construction

| Subject | Build it with |
| --- | --- |
| Book, crate, ingot, anvil, radio, cheese, coin, block | `prism`: draw the front face and push it back with `depth` |
| Can, jar, barrel, pot, tower, well | `drum`, with a `ring` for each hoop, label or course |
| Fruit, bottle, body, head, sack, rock | `polygon` with `smooth`, `form: round`. Several overlapping volumes, not one |
| Sword, wand, bone, bolt | `stroke` or `polygon` with `ridge` or `cylinder`, and `angle: 45` on the op |
| Crystal, rock, ore | `material: crystal` or `stone`: the engine cuts the planes. A cut gem: one `tone` polygon per facet on a `gem` part |
| Cloth, hat, flag, boot | A base polygon, then folds: long thin `tone: -1` wedges next to `tone: 1` ones |
| Hair, fur, foliage | Big locks first, as separate parts; texture only after the locks read |

```json
{"shape": "prism", "id": "book", "points": [[3, 10], [19, 13], [19, 30], [3, 26]], "depth": [9, -7], "color": "cover"},
{"shape": "polygon", "points": [[20, 13.5], [27, 8], [27, 22], [20, 28]], "color": "paper", "form": "flat", "on": "book.side", "id": "pages"},
{"shape": "stroke", "points": [[22, 12], [22, 27]], "width": 1, "tone": -1, "on": "pages"}
```

`depth: [9, -7]` goes back to the right and up. The engine lights `book.top`,
`book.front` and `book.side` differently, adds the bright edge between top and front,
and lets you draw on each plane by its id. `front` sets another color for the front face.

## Work in passes

1. **Mass.** Two to four big parts. Run `pixelai check` and look only at the *Shape* view. If it does not read, change the outline. Do not add detail.
2. **Planes and materials.** Colors, `form`, and a [`material`](materials.md) or `texture` on every part.
3. **Structure.** What the real object has: seams, fittings, folds. Marks of different lengths.
4. **Accent.** The surprise and at most two glints.
5. **Critique.** Fix the entries of `critique`, then compare at 1x with the previous version. Remove a detail that does not improve it.

Expect three to six rounds of `check`. The first render is a sketch.

## Read the critique

`pixelai check` returns `critique`, a list with the measure, its value, the limit and a
fix. `pixelai critique sprite.png` does the same for any PNG at native size.

- It is a floor. [Criterion](criterion.md) says where each limit comes from.
- The limits were measured at 24 to 34 px. Under 24px `critique` uses other limits for tones, values and size.
- An empty list does not mean the sprite is good. It cannot see that an anvil looks like a mushroom. You have to look.
- Do not add noise to satisfy a number. If the subject is plain (a heart for a HUD, a snowball), keep it plain and say so.

## Where families differ

| Family | Border | Tones | Detail |
| --- | --- | --- | --- |
| Item icons | Near black, whole silhouette | Widest range, saturated accents | Dense, up to the edge |
| Portraits | Dark, colored by hair or skin | Skin stays clean with two or three tones | Almost all of it in the eyes and hair |
| Tiles and scenery | None, or a darker local color | Narrow range, so actors stand out | Clusters separated by quiet ground |
| Interface | Dark outside, light line inside | Two materials: frame and content | Corners and focal ornaments; plain where text goes |
| Enemies in silhouette | The body is the border | Two values and one glowing accent | Only the eyes and the edge |
| Flat cozy style | Colored, never black | Few flat tones, bright shadows | Rhythm of shapes instead of texture |
