# Faces and figures: technique and how to use it

Three ops draw characters: `pixel_figure` (16x16 characters, creatures and
enemies), `cel_parts` (the same subjects at 32x32) and `face` (32x32 portraits
with expressions). How they stand, walk and attack is in [characters and motion](characters-and-motion.md). The rules below were measured on professional expression
sheets and RPG battle sprites after recovering their native pixel grid. They are
built into the ops; read them to judge a result or to extend the engine.

## Size comes first

**16x16 is the normal size and 32x32 the maximum. The ops refuse more.** A
64x64 canvas invites smooth volumes and small details, and the result looks
deformed and plastic. With few pixels each one has to mean something, and all the
sprites of a game share one pixel size.

- Draw every size on its own grid. Never scale a 32 drawing down or a 16 drawing up.
- For a bigger enemy on screen, enlarge the finished PNG by a whole number (x2, x3).
- If a detail needs less than 2 pixels, leave it out.

## Portraits

| Rule | Measured | In the engine |
| --- | --- | --- |
| Close framing | The face fills the frame; wide hair leaves it | 32x32, head and collar only. Tall gear moves the head down |
| Tilted three-quarter head | One eye 1 px higher than the other | `facing`, `tilt` (8 degrees by default) |
| Few pixels carry the emotion | Only brows, eyes and mouth change, a few percent of the image | `expression` swaps stamps in `face_parts.py`; hair, clothes and skin stay identical |
| Eyes are the darkest and lightest point | 5 px wide and 4 tall, heavy lash above, a 2 px iris dark above and bright below, 1 px glint | `EYES` and `IRISES` stamps |
| Eyes and brows sit over the hair | They stay readable through the fringe | Drawn after the hair |
| Almost no nose | One lit pixel and one shade pixel | Same |
| Hair is locks, not lines | Tapered shapes fanning from the crown, each with a lit side and one dark edge | `face_hair.py`, `Lock` |
| Broken shine band | Uneven vertical streaks across the upper hair | Distance to the crown plus a per-lock offset |
| Hue shift | Shadows turn to wine or navy, lights to peach or cyan. Skin shades are redder, never gray | `hair_ramp`, `skin_ramp` |
| Colored ink | Line work is a very dark version of the material it borders | `Sketch.border`, outline by owner |

```sh
pixelai new "retrato de maga de pelo azul y ojos verdes" -o maga/
pixelai expressions maga/spec.json                         # 26 expressions: PNGs, sheet, JSON rects
pixelai expressions maga/spec.json --only smile,angry,sad --variant "night:hair=#3d3752,eye_color=#d8344a"
pixelai guide --op face                                    # every trait and value
```

Traits stated in the request are applied. The rest are chosen from the text of
the request, so the same words give the same character.

To add an expression, add one row to `EXPRESSIONS` in `pixelai/face_parts.py`
(eye shape, brows, mouth, blush, marks). A new mouth or eye is a small text
stamp in the same file. Never redraw the head for an emotion.

## Characters and enemies

- **Silhouette first.** Two or three big shapes and one feature that sticks out
  (hat, wings, claws, plume). Fill it with one color: if it is not recognizable, change the shape.
- **Big head**: half of the height at 16x16, a third or more at 32x32. Hands and feet are simple blobs.
- **Eyes are 1x2 pixels at 16x16** and 2x2 or 2x3 at 32x32, with free pixels between them and any dark line.
- **Three tones per material**: base, one crisp shadow plane at the lower right,
  a thin lit edge at the upper left. No gradients, no dithering.
- **Only one dark material.** Two dark grayish parts that touch melt into one blob at 16x16: make the bigger one lighter
  or more colorful and put pale pixels at the seam. `check` reports it as `dark_mass`.
- **One accent.** Glowing eyes, a gem or a scarf. Everything else stays quieter.
- **Black enemies** use four near-black tones. The lit edge separates overlapping
  parts and only `glow` parts and `burn` eyes keep color. Put them on a lit or saturated background.
- **White characters** read with a colored line instead of black: `"line": "#33489c"`.
- **No ground shadow in the sprite.** The game engine adds it; `"shadow": true` in `cel_parts` draws one if asked.

```sh
pixelai figures -o cast.png                  # every recipe at 16x16; --size 32, --style ink for silhouettes, --views all from every side, cast.gif to see them move
pixelai new "enemigo lobo oscuro" -o lobo/   # shadow, dark, silueta: black figure with glowing eyes
pixelai new "red slime" -o slime/ --size 32
pixelai new "golem de hielo" -o golem/       # fuego, hielo, veneno, lava... color a figure
pixelai act lobo/spec.json                   # idle, walk, run, jump, attack, hurt and defeat, ready for a game
pixelai guide --op pixel_figure              # design another one at 16x16; --op cel_parts for 32x32
```

For a subject without a recipe, copy the nearest file of `library/figures/`: `tiny` holds the 16x16 rows
and `parts` the 32x32 drawing, back to front, feet near y=29. To make it
permanent, save it there with both, plus `name`, `aliases`, `color_key`, `acting` (its body, its attack and its stance), `joints` for the rows,
a `bone` for each part and the optional `follow` (colors that darken with the main one). `pixelai act` guesses joints and bones: copy them from its spec.

## Limits

- `check` reports only noise, light direction and `dark_mass` for figures: the other `critique` limits were measured on item icons, and these figures are flat on purpose.
- `face` draws human-like heads. Animal heads need a figure.
- Draw a figure from the front, looking a little to the right. For the other directions of a map it also needs a side and a back, which `pixelai act --views all` starts for you:
  [characters in four directions](characters-in-four-directions.md).
- Study references for technique only. Do not copy a character from one or commit the image.
