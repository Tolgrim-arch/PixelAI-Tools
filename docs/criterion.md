# Criterion: how to decide, judge and reject a sprite

Read this before drawing anything new. The rest of the documentation says how to
draw; this page says how to know that a drawing is not good enough yet.

The default verdict is **reject**. Two honest blind challenges losing only make
a shortlist, never commercial approval. Review at least three distinct rendered
drawings; reopening an old draft cannot count as a new challenger. A shortlist
becomes a candidate only after a reviewer other than the generator passes the
independent commercial QA gate. Only the user approves delivery.

## Why you cannot trust your first opinion

You are a language model looking at your own picture. This is measured, not modesty:

| Finding | What the tool does about it |
| --- | --- |
| The best of 20 frontier models found both the best and the worst image in 26.5% of sets; human experts, in 68.9% ([Visual Aesthetic Benchmark](https://arxiv.org/abs/2605.12684)) | Never says "good". It says "reject" or "candidate" |
| Scores for single images agree poorly with people and change between runs; comparing two images agrees far better, 0.36 against 0.86 in one arena ([GenArena](https://arxiv.org/pdf/2602.06013)) | No scores. `judge` shows A and B without saying which is new |
| Model critiques wrap every fault in praise, mention everything and select nothing; small models explain defects as choices ([critique study](https://arxiv.org/pdf/2606.29689)) | Three defects with their place and the edit. Praise is refused |
| Judges can favor their own output ([self-preference](https://sword.com/research/judges-still-favor-themselves)) | If another agent or person can see the sheet, let them fill the answers |

Never write "intentional", "stylized" or "charming" about something you did not plan.

## 1. Plan: decide before you draw

```sh
pixelai plan "old anvil" -o anvil/      # writes plan.json
pixelai plan -o anvil/                  # checks it and draws plan.png
```

It refuses to be ready until you have:

- **Three black thumbnails that really differ** in view, pose or proportions. Pick by looking at them at 1x. The first idea is usually the cliche.
- **One feature that names the subject**, at least a third of its longest side.
- **Two things it could be mistaken for** and the shape that rules each one out. It also compares your thumbnail with the shapes of the library.
- **Two or three materials with different values** before shading, one of them dominant.
- One focal point, one quiet area, a gesture, and two real details you leave out.

## 2. Draw, then judge

```sh
pixelai judge anvil/                                   # sheet.png and answers.json
pixelai judge anvil/ --answers anvil/judge/answers.json
```

Look in this order, and stop at the first failure. Do not polish what fails earlier.

1. **1x on grass, dungeon and parchment.** Write what you *see* in `reads_as`, and what else it could be in `could_be`.
2. **Black shape.** Does it still name the subject?
3. **Gray.** Do the parts separate? Does it sink into the background?
4. **Color, enlarged.** Only now look at clusters, edges and materials.

Then pick A or B if there are two versions, and name three defects of the winner.
Change **one bold thing** for each round. An ornament that dirties the outline
usually loses, however nice the idea was. When two changes in a row lose, polishing is over: try another thumbnail.

The judge saves each reviewed version's pixel identity and the selected defects
in `judge/state.json`. It refuses an exact repeat and carries recurring defect
causes into the next round, so the review can target known weaknesses instead
of starting from zero. This is a persistent critique trail for that sprite
project, not model-weight training; it does not learn across unrelated output
folders. Reusable lessons still belong in this criterion or the relevant
family guide after a human verifies them.

After the blind rounds, `judge` writes a review template tied to the exact
shortlisted pixels. A reviewer must inspect the art at native size and integer
zoom, cite a professional comparison, define the delivery contract, and provide
evidence for all eleven commercial criteria. Complete that form and run:

```sh
pixelai judge anvil/ --commercial-review anvil/judge/commercial-review-abcdef012345.json
```

Replace the example hash with the exact path printed by the previous `judge`
command. An incomplete review remains pending; a failed criterion rejects the shortlist.
If the artifact changes, its review is stale. An optional `--catalog` checks
past rejections and records the result. Passing this independent gate still
does not promise a particular sale price or replace the user's final approval.

For a set, `pixelai judge */sprite.png -o review/` mixes the sprites and hides
their names. You name each one and order them from worst to best. The misread ones and the
worst quarter are redrawn.

## 3. Causes, from the outside in

| Cause | Pattern | Repair | Source |
| --- | --- | --- | --- |
| `unreadable` | The shape or the 1x view could be something else | Redraw the silhouette around the naming feature | [Slynyrd](https://www.slynyrd.com/blog/2019/12/21/pixelblog-24-items), [icon design](https://pixune.com/blog/how-to-design-game-icons/) |
| `proportion`, `view` | A part or an object is too big for its neighbor, or seen from another angle | Compare with the neighbor; one projection for all | [Slynyrd](https://www.slynyrd.com/blog/2019/9/18/pixelblog-21-top-down-objects) |
| `values` | In gray, two parts are one blob | Separate materials by value before adding tones | [Pixel Parmesan](https://pixelparmesan.com/color-theory-for-pixel-artists-its-all-relative/) |
| `plastic`, `material` | The same soft highlight on wood, cloth and metal | Dull materials get no glint; metal jumps from light to dark | [Arne](https://www.androidarts.com/pixtut/pixelart.htm) |
| `pillow` | Tones follow the outline like rings | Light upper left planes, dark lower right, a hard terminator | [Pixel art tutorial](https://gwern.net/doc/www/pixeljoint.com/ddfba8b00ecdc232df4936b61575ca99d5aba345.html) |
| `noise` | Single pixels that belong to no cluster | Join or delete. Keep only eyes and glints | [Saint11](https://saint11.art/pixel_art_articles/article2/) |
| `banding`, `jagged` | Lines of tone that end together; a step longer than its neighbors | Offset the ends; order the steps 1, 1, 2, 3 | [Pixel Parmesan](https://pixelparmesan.com/anti-aliasing-fundamentals-for-pixel-artists), [Lospec](https://lospec.com/articles/pixel-art-outlines) |
| `even` | Texture everywhere | Imply it in a few places and leave the rest empty | [Slynyrd](https://www.slynyrd.com/blog/2018/2/15/pixelblog-2-texture) |
| `grid` | The repetition shows, or the ground is louder than what stands on it | Several versions of the tile, less contrast | [OpenGameArt](https://opengameart.org/content/chapter-8-a-world-of-tiles) |
| `mixed` | Another pixel size, border, light or level of detail | Redraw with the options of the set | [icon design](https://pixune.com/blog/how-to-design-game-icons/) |
| `palette` | Near-identical colors, gray shadows | Share tones; shift the hue of shadows | [buyer comments](https://fartfish.itch.io/pixelike-ii/comments) |
| `border`, `grounding`, `stiff`, `generic` | Double lines, floating objects, mirrored outline, nothing to remember | One pixel outside, a flat base, a turned view, one sign of use | [Lospec](https://lospec.com/articles/pixel-art-outlines) |

A curated gallery rejects for the same reasons: placement without intention, uncontrolled palettes,
rescaled images and minimal effort ([Pixel Joint](https://pixeljoint.com/forum/forum_posts.asp?TID=26266)).
Buyers add that they must recognize every icon and be able to combine the whole pack ([example](https://cyangmou.itch.io/pixel-fantasy-rpg-icons-16x16/comments)).

## 4. What the numbers catch

`critique` runs inside `judge`, and a measured failure blocks a candidate. Two of its limits
come from comparing 120 professional 24-34px icons with our library:

- **`mirror`**: 2 of the 120 are nearly symmetrical. At 32px, 20 of our 65 items were. It is the clearest difference between a pack and clip art. Under 24px it is not applied: 36% of the 16px icons we measured are nearly symmetrical, and so are bottles, shields and armor in general.
- **`pillow`**: 118 of 120 stay under the limit.

Numbers cannot tell that a horn looks like a duck. Nothing replaces reading the sheet.

A measure can be wrong for a subject: a heart or a round shield is symmetrical. Only then,
write why in `keep` inside `answers.json`, in a sentence of four words or more. An empty or
shorter reason leaves the block in place. "It looks fine" is not a reason; redraw instead.

### At 16x16

Measured on 113 different shapes (248 icons, recolors counted once) from Luanti / Minetest Game and its mods
ethereal, xdecor, 3d_armor, mobs_redo, basic_materials, nether, moreores and throwing_arrows, in the Ubuntu
packages `minetest-data` and `minetest-mod-*`. They are free licenses (CC BY-SA, MIT, WTFPL, zlib, MPL). No picture is stored here.

| Measure | Limit | References (10%, half, 90%) | Our 65 items | Beyond the limit | Decision |
| --- | --- | --- | --- | --- | --- |
| `value_range` | at least 0.24 | 0.12, 0.37, 0.65 | 0.32, 0.49, 0.73 | 27% | Keep. Those beyond it look washed out |
| `tones` | at most 16 | 3, 6, 17 | 5, 8, 11 | 12% | Keep. Most are fish with one-pixel shading. Aim for 6 to 9 |
| `lone_pixels` | at most 0.30 | 0.01, 0.14, 0.45 | 0.01, 0.03, 0.09 | 20% | Keep. Those beyond it are the noisy ones |
| `outline_lightness` | at most 0.36 | 0.22, 0.48, 0.73 | 0.17, 0.17, 0.17 | 69% | Keep. They use a border of the local color; ours is ink so an icon stands out on any ground |
| `fill` | at least 0.69, was 0.80 | 0.69, 0.88, 1.00 | 0.88, 1.00, 1.00 | 5% | Changed. The old limit rejected a 10px drawing plus its border, which the 16px guide asks for |
| `pillow`, `dark_mass` | 0.55, 0.77 | up to 0.36, 0.74 | up to 0.12, 0.31 | 4%, 10% | Keep |

**These icons are a floor, not a goal.** They are hand-made and shipped in a real game, but by volunteers, and side by side most
of our recipes have more volume. Passing these limits means "not broken". For how good a sprite must be, use the
references of the user and `judge`. A set by a professional at 16px is still missing.

What they do better than us: an apple, a key or a lump of coal is drawn small next to a sword, so a full inventory
has rhythm. Ours nearly all fill the canvas.

### Calibrating with another pack

```sh
pixelai calibrate pack.zip --sheet --gap 1      # files, folders or zip; --size 32 for bigger icons
```

It says which share of the references is beyond each limit, with names to open. Loosen a limit only when the sprites
beyond it look better than ours at 1x, never to make more sprites pass.

Where to get packs: opengameart.org forbids AI agents in its `robots.txt` and kenney.nl answers 403 to them (December 2026).
Opening the network does not change that, so do not download from them or disguise the client. Ask the user to download the pack and
attach the zip, or use what package registries distribute (`apt-get download`, npm, PyPI). Check the license of each
work, keep the files out of the repository, and never trace or recolor them: our sprites are sold.

## 5. What this user has already rejected and approved

This is the most reliable evidence there is. **Add a row for each new verdict.**

| Verdict | What | Rule |
| --- | --- | --- |
| Rejected | Sprites at 64x64: deformed and plastic | 16x16, 32x32 at most. More pixels need more drawing |
| Rejected | A stump thicker than every tree | Compare each thing with its neighbors (`critique --set world`) |
| Rejected | A bridge made of tiles "like the floor of a bar" | Use the material and the structure of the real thing, not the closest texture |
| Rejected | Ugly trunks under good crowns, fences and flower pots out of place | A prop is as good as its worst part, and must match its scene |
| Rejected | Results "plastic, lifeless" | Hard planes and a gesture instead of soft shading |
| Could be better | Grass and sand | A ground is finished when its repetition cannot be found |
| Approved | Menus; beach water and its animation | Use them as the bar for finish and movement |

## When the judge lets something bad through

The judge is wrong before the user is. Add the verdict to the table above and find the cause that should
have caught it. If a number can see it, add it to `pixelai/critique.py` and
test it against good and bad examples. If not, add the cause to `CAUSES` in `pixelai/criterion.py`.
