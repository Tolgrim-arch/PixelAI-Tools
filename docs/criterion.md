# Criterion: how to decide, judge and reject a sprite

Read this before drawing anything new. The rest of the documentation says how to
draw; this page says how to know that a drawing is not good enough yet.
Four subjects have their own page: [composition](composition.md) for maps and landscapes, [color and light](color-and-light.md), [characters and motion](characters-and-motion.md), and [effects](effects.md). The last two are judged in time.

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

## What the masters teach

The criterion comes from artists explaining their own work, not from the average of free packs.

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| Start with surfaces, refine them "like sculpting", and add lines last. Imagine the subject as a solid you can turn | Kazuko Shibuya, Final Fantasy ([1](https://novacrystallis.com/2023/07/final-fantasy-35th-anniversary-special-interview-part-2-of-2-transcription/), [2](https://shmuplations.com/kazukoshibuya/)) | `volumes` in the plan. Fill the big areas before any mark |
| "You should add no more than is needed" of shading. If a sprite is stuck, start from zero. Each character has its own pose | [Kazuko Shibuya](https://shmuplations.com/kazukoshibuya/) | After two lost rounds, take another idea. Do not reuse a pose |
| Too much detail "will clutter things up". He removes details after not looking at the piece for a while | [Henk Nieborg](https://www.sega-16.com/2016/04/interview-henk-nieborg/), Lionheart, Contra 4 | `remove` in every round of `judge` |
| Four to six tones for a color. The sixteen of an older game were "a little bit overdoing it" | [Henk Nieborg](https://nfgworld.com/interview-with-henk-nieborg-2/) | Five letters at 16px. Never add a tone to fix a form |
| Similar colors "blend together and get lost". Nothing one pixel thick. Build a tree from a few balls. Flip the picture and take its color away to see the flaws | Derek Yu, Spelunky ([basics](https://derekyu.com/makegames/pixelart.html), [mistakes](https://derekyu.com/makegames/pixelart2.html)) | `near_tones`, `cardboard`, `volumes`, and the gray and mirrored views |
| A flat face has one uniform color; only curves have a ramp. The border between light and shadow is sharp. "Good pixel art eliminates all unnecessary detail" | [Pedro Medeiros](https://saint11.art/pixel_art_articles/article4/), Celeste | `lights`, `plastic`, `soft` |
| As few clusters as possible, and one-pixel clusters avoided "by all means" except glints, eyes and smoothing | [Pedro Medeiros](https://saint11.art/pixel_art_articles/article2/) | `idle_pixels`, `noise` |
| Each pixel changes hue, value or smooths an edge. Another shade "often creates more of a mess" | [Jeremy](https://pixeljoint.com/2022/03/29/6589/Pixel_Artist_-_Jeremy.htm), Pixel Joint | Ask what a pixel does. If nothing, delete it |
| Highlights look shinier when they cover less. Even a good drawing is "ruined" by careless placement of color | [Snake](https://pixeljoint.com/2015/10/06/4781/Pixel_Artist_-_Snake.htm), Pixel Joint | One to three glints. Decide where each material goes in the plan |
| Pick a few "sweet spots" for detail "and prune the rest". Dull materials get no highlight | [Arne Niklas Jansson](https://www.androidarts.com/pixtut/pixelart.htm) | `focal` and `rest` in the plan |
| One light, never more. Filling every empty spot makes "an incoherent mess" | [Metal Slug style guide](https://6th-divisions-den.com/ms_tutorial.html), by fans of the series | `lights`, `even` |
| Set the color limit first "and then try to get the most out of" it, and keep one or two colors for the finish. "Light and darkness have their own color", so every ramp ends in the same darks and lights | [iLKke](https://pixeljoint.com/2009/02/20/2758/Pixel_Artist_-_iLKke.htm), Pixel Joint | `color_limit`: 16 in every new item. Materials end in shared tones |
| Remove colors "by creating tones that can be shared by several color ramps". One palette of 45 colors serves all his work | [Jinn](https://pixeljoint.com/2011/05/31/3475/Pixel_Artist_-_Jinn.htm), Pixel Joint | `pixelai palette share` gives a finished pack one palette |
| "Pixel art looks best when there is no wasted colors" | [Syosa](https://pixeljoint.com/2009/10/03/2938/Pixel_Artist_-_Syosa.htm), Pixel Joint | The same limit. A color used by three pixels must be an eye, a glint or an accent |
| Main color, then light, then shadow. An orange goes to yellow in the light and to red in the shadow | [Gas13](https://pixeljoint.com/2007/10/03/2335/Pixel_Artist_-_Gas13.htm), Pixel Joint | The ramps of the engine do this. Do the same with typed colors |
| Halfway, ask "what colors are missing here?" His answer is usually a blue accent. And "good colors with bad forms makes bad images" | [Adarias](https://pixeljoint.com/2008/01/05/2408/Pixel_Artist_-_Adarias.htm), Pixel Joint | One small accent from the other side of the wheel: a teal grip on brown wood. `plan` warns when all is one hue. Form first |
| Shapes in clusters first, "somewhat similar to sculpting", in gray. The middle tones set the mood, and a few areas get the strong color | [a3um](https://pixeljoint.com/2013/11/01/4154/Pixel_Artist_-_a3um.htm), Pixel Joint | Judge the gray view before the color |
| No clean line art to fill in later. If the style needs a border, it goes on at the end | [Vierbit](https://pixeljoint.com/2015/05/26/4653/Pixel_Artist_-_Vierbit.htm), Pixel Joint | Draw `parts` or letters; `outline` is added by the engine |
| At most five colors for a character. A generic first version got an orange apron against the blue: a new shape and the opposite color | [Yacht Club Games](https://old.yachtclubgames.com/2020/03/creating-a-shovel-knight-character-sprite), Shovel Knight | If it is `generic`, add one object of its trade in the opposite hue |
| "Collect similar colors in one single color, simplify complex shapes" | [Yuuta Toyoi](https://www.pixivision.net/en/a/2686), 1041uuu | Fewer materials: a pail in the wood of the beam, not a third brown |
| Symbols that are "simple - not too many extraneous details - and meaningful" last. She tried many versions and asked people what they saw | [Susan Kare](https://creativebloq.com/apple/mac-os-icons-susan-kare-5132740), Macintosh ([method](https://web.stanford.edu/dept/SUL/sites/mac/primary/interviews/kare/trans.html)) | Three ideas in `plan`; `reads_as` and `could_be` in `judge` |
| "Every item icon needs to have a distinct silhouette and color palette so that it's instantly recognizable" | [Riot Games](https://www.leagueoflegends.com/en-us/news/dev/preseason-item-shop-update/), League of Legends | `critique --set icons` reports `same_look`: two items that get mixed up at a glance. Change the silhouette before the color |
| Start from one good drawing. In an animation, the design holds in every frame | Jason Keyser and Chris Graf, Riot Games ([talk](https://media.gdcvault.com/gdc2017/Presentations/Chamberlin_Keyser_ArtisticPrinciplesVFX.pdf)) | Open the film, not the GIF, and fix its ugliest drawing: [effects](effects.md) |
| The restrictions an artist chooses are "the most important decision in their artwork" | [Cyangmou](https://pixeljoint.com/2020/07/03/6189/Pixel_Artist_-_Cyangmou.htm), Pixel Joint | Size, colors, light and border are fixed before drawing, and are the same for the whole set |

They agree on one point that this tool had backwards: **a weak sprite needs fewer and clearer
marks, not more.** `critique` no longer asks for more tones or more shapes.

They also agree on **few colors, shared**. Our items used up to 44 colors each and 702 in a set of 65, because each
material brought its own ramp. With 16 for each and 64 for the set they look the same or better, and belong together.
Portraits keep more: joining tones takes the color out of the eyes.

### The style this user wants

Taken from the pictures the user sent as the goal. Look at them if they are in the project; never copy one.

- **Items**: a chunky object, turned to 3/4 or on the diagonal, with a near-black tinted border and a silhouette that is not a box.
- **Light**: few planes with hard edges and a wide jump from light to dark. Shadows change hue: gold goes to orange and red brown, blue to violet.
- **Materials** that differ at a glance: metal jumps, gems glow on the far side, wood and leather stay dull.
- **One surprise** in each object: an ember, a leaf, a bookmark, a broken corner.
- **Portraits**: clean skin and all the contrast in eyes and hair. **Ground**: quiet, in soft shapes, below the actors.
- **Not wanted**: minimal flat 16px packs, soft plastic shading, frontal clip art.

## 1. Plan: decide before you draw

```sh
pixelai plan "old anvil" -o anvil/      # writes plan.json
pixelai plan -o anvil/                  # checks it and draws plan.png
```

It refuses to be ready until you have:

- **Three black thumbnails that really differ** in view, pose or proportions. Pick by looking at them at 1x. The first idea is usually the cliche.
- **One feature that names the subject**, at least a third of its longest side.
- **Two things it could be mistaken for** and the shape that rules each one out. It also compares your thumbnail with the shapes of the library.
- **The solid under each main part** (box, cylinder, ball, cone, wedge, ring, slab, sheet), so that light has something to fall on.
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
5. **Mirror image.** Your eye is used to the drawing. Flipped, a crooked handle or a heavy side shows at once.

Then pick A or B if there are two versions, name three defects of the winner, and one detail to `remove`.
Change **one bold thing** for each round. An ornament that dirties the outline
usually loses, however nice the idea was. When two changes in a row lose, polishing is over: try another thumbnail.

**Something that moves is judged the same way, in its film.** The sheet shows every frame with its time and its black shape. When there are two
versions it only shows the acts that changed, so repair one act for each round. A defect also names its `clip` and `frame`. `reads_as` says what it does:
"a knight", not "a knight that attacks", means that the blow is not read. The acts of a recipe from the library need no plan, because its drawing is settled.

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

For a set, `pixelai judge items/ -o review/` mixes the sprites and hides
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
| `soft` | Neighboring tones nearly the same | Fewer tones, farther apart | [Derek Yu](https://derekyu.com/makegames/pixelart2.html) |
| `lights` | Parts lit from different sides, or a gradient on a flat face | One light; one tone for each flat face | [Saint11](https://saint11.art/pixel_art_articles/article4/) |
| `cardboard` | Limbs and handles like cut paper | Thicker than in real life, with a lit and a shaded side | [Derek Yu](https://derekyu.com/makegames/pixelart2.html) |
| `noise` | Single pixels that belong to no cluster | Join or delete. Keep only eyes and glints | [Saint11](https://saint11.art/pixel_art_articles/article2/) |
| `banding`, `jagged` | Lines of tone that end together; a step longer than its neighbors | Offset the ends; order the steps 1, 1, 2, 3 | [Pixel Parmesan](https://pixelparmesan.com/anti-aliasing-fundamentals-for-pixel-artists), [Lospec](https://lospec.com/articles/pixel-art-outlines) |
| `even` | Texture everywhere | Imply it in a few places and leave the rest empty | [Slynyrd](https://www.slynyrd.com/blog/2018/2/15/pixelblog-2-texture) |
| `grid` | The repetition shows, or the ground is louder than what stands on it | Several versions of the tile, less contrast | [OpenGameArt](https://opengameart.org/content/chapter-8-a-world-of-tiles) |
| `mixed` | Another pixel size, border, light or level of detail | Redraw with the options of the set | [icon design](https://pixune.com/blog/how-to-design-game-icons/) |
| `palette` | Near-identical colors, gray shadows | Share tones; shift the hue of shadows | [Pixel Parmesan](https://pixelparmesan.com/color-theory-for-pixel-artists-its-all-relative/) |
| `border`, `grounding`, `stiff`, `generic` | Double lines, floating objects, mirrored outline, nothing to remember | One pixel outside, a flat base, a turned view, one sign of use | [Lospec](https://lospec.com/articles/pixel-art-outlines) |

Only for what moves, and explained with their sources in [characters and motion](characters-and-motion.md):

| Cause | Pattern | Repair |
| --- | --- | --- |
| `weak_pose` | As a black shape, the blow could be the resting pose | Push hips, lean and hand further than feels right, then hold it |
| `weightless` | No dip when a foot lands, no crouch before the effort | Hips down on contact and up when the feet pass |
| `slides` | Feet skate, or the drawing moves as one piece | One foot stays in every step. Move parts, never the picture |
| `off_model`, `flickers` | Parts change size or tone from frame to frame | Move the same parts with their clusters |
| `timing`, `unison` | Equal times. Everything starts and stops together | Hold the poses, rush the rest. Cloth and tail arrive one frame later |

A curated gallery rejects for the same reasons: placement without intention, uncontrolled palettes,
rescaled images and minimal effort ([Pixel Joint](https://pixeljoint.com/forum/forum_posts.asp?TID=26266)).

## 4. What the numbers catch

`critique` runs inside `judge`, and a measured failure blocks a candidate.

| Measure | Where the limit comes from |
| --- | --- |
| `near_tones` | Derek Yu's first mistake: tones that cannot be told apart. At most 18% of the borders between tones |
| `idle_pixels`, `lone_pixels` | Medeiros and Jeremy: a single pixel softens a step or stands out, or it goes |
| `pillow`, `largest_area` | All of them: light falls on volumes. The numbers come from the references of the user |
| `mirror` | 2 of 120 icons in those references are nearly symmetrical. None of our 65 at 32px is, since 19 were redrawn. Not applied under 24px, where a bottle or a shield is drawn from the front |
| `value_range`, `outline_lightness`, `fill` | The references of the user. Under 24px, `fill` allows a 10px object with its border |
| `tones` under 24px | Four materials with three tones each, an eye and a glint |
| `same_look`, `mixed_scale`, `many_colors` (with `--set icons`) | The pairs of our own 65 items that were easiest to mix up, such as a loaf and an ingot; the palette of 64 that serves a whole pack |

What moves has its own measures, from `barely_moves` to `twin_steps`: [the list](characters-and-motion.md#what-critique-measures-in-motion).
Maps and landscapes have measures of their own: [their layout](terrain.md#check-it) and [their colors](color-and-light.md#before-you-deliver).

Numbers cannot tell that a horn looks like a duck. Nothing replaces reading the sheet.

A measure can be wrong for a subject: a heart or a round shield is symmetrical. Only then,
write why in `keep` inside `answers.json`, in a sentence of four words or more. An empty or
shorter reason leaves the block in place. "It looks fine" is not a reason; redraw instead.

### Do not calibrate with whatever is at hand

Two mistakes were made here and undone. Do not repeat them.

1. **Counting shapes and tones in compressed pictures.** The references arrived as JPEG: only 2% of their neighboring pixels
   have exactly the same color, against about half in our sprites. The counts of 21 tones and 24 shapes per 100 pixels were in part
   compression, and the limits built on them asked agents for more detail. They are gone.
2. **Taking a volunteer or minimal pack as a ruler.** Its numbers say what is common, not what is excellent, and the user
   rejected that style.

`pixelai calibrate PACK` still compares sprites with the limits and says when they are compressed. Use it only on
sprites the user has approved as the goal. To learn something new, look for artists who explain their own work, and add
the lesson with its source to the table above. Respect sites that do not admit AI agents, and never trace or recolor a reference: our sprites are sold.

## 5. What this user has already rejected and approved

This is the most reliable evidence there is. **Add a row for each new verdict.**

| Verdict | What | Rule |
| --- | --- | --- |
| Rejected | Sprites at 64x64: deformed and plastic | 16x16, 32x32 at most. More pixels need more drawing |
| Rejected | A stump thicker than every tree | Compare each thing with its neighbors (`critique --set world`) |
| Rejected | A bridge made of tiles "like the floor of a bar" | Use the material and the structure of the real thing, not the closest texture |
| Rejected | Ugly trunks under good crowns, fences and flower pots out of place | A prop is as good as its worst part, and must match its scene |
| Rejected | Results "plastic, lifeless" | Hard planes and a gesture instead of soft shading |
| Rejected | Minimal 16px packs (Tiny Dungeon) as the model: "not the style I am looking for", "learn from experts, not from mediocre art" | The bar is what masters teach and the pictures the user sent |
| Could be better | Grass and sand | A ground is finished when its repetition cannot be found |
| Approved as an improvement | The criterion taken from masters, and its first samples ("excellent, an improvement shows") | Turned objects with one surprise: `pixelai items --size 32` shows the 65 recipes ([sheet](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/items/size-32.png)) |
| Approved | Menus; beach water and its animation | Use them as the bar for finish and movement |

## When the judge lets something bad through

The judge is wrong before the user is. Add the verdict to the table above and find the cause that should
have caught it. If a number can see it, add it to `pixelai/critique.py` and
test it against good and bad examples. If not, add the cause to `CAUSES` in `pixelai/criterion.py`.
