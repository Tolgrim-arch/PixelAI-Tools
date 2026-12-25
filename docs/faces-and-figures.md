# Faces and figures: technique and how to use it

Two ops draw characters: `face` (portraits with expressions) and `cel_parts`
(whole characters, creatures and enemies). The rules below were measured on
professional 48x48 expression sheets and RPG battle sprites after recovering
their native pixel grid. They are built into the ops; read them to judge a
result or to extend the engine.

## Portraits

| Rule | Measured | In the engine |
| --- | --- | --- |
| Close framing | The face fills 48x48; hair leaves the frame | 48 is a close-up, 64 a bust, 96 a half body. Features keep the same pixel scale |
| Tilted three-quarter head | One eye 3 px higher than the other | `facing`, `tilt` (8 degrees by default) |
| Few pixels carry the emotion | Only brows, eyes and mouth change, a few percent of the image | `expression` swaps stamps in `face_parts.py`; hair, clothes and skin stay identical |
| Eyes are the darkest and lightest point | 8-10 px wide, heavy lash above, white on both sides, iris dark above and bright below, 2 px glint | `EYES` and `IRISES` stamps |
| Eyes and brows sit over the hair | They stay readable through the fringe | Drawn after the hair |
| Almost no nose | A small lit cluster and one shade pixel | Same |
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
- **Head about a third of the height** for people; hands and feet are simple blobs.
- **Three tones per material**: base, one crisp shadow plane at the lower right,
  a thin lit edge at the upper left. No gradients, no dithering.
- **One accent.** Glowing eyes, a gem or a scarf. Everything else stays quieter.
- **Black enemies** use four near-black tones. The lit edge separates overlapping
  parts and only `glow` parts and `burn` eyes keep color. Put them on a lit or saturated background.
- **White characters** read with a colored line instead of black: `"line": "#33489c"`.
- **Flat colored ground shadow**, not a transparent gray one.

```sh
pixelai figures -o cast.png                  # every recipe; --style ink for silhouettes
pixelai new "enemigo lobo oscuro" -o lobo/   # shadow, dark, silueta: black figure with glowing eyes
pixelai new "red slime" -o slime/        # 32x32
pixelai guide --op cel_parts                 # design another one
```

Set `"idle": true` in `ops[0]` for a 4-frame loop. For a subject without a
recipe, copy the nearest file of `library/figures/` and replace its parts: back
to front, on the 64x64 grid, feet near y=59. To make it permanent, save it there
with `name`, `aliases`, `color_key` and optional `follow` (colors that darken with the main one).

## Limits

- `check` reports only noise and light direction for `cel_parts`: the other `critique` limits were measured on item icons, and these figures are flat on purpose.
- `face` draws human-like heads. Animal heads need `cel_parts`.
- `cel_parts` recipes face front. For walking in four directions use `char_rig`.
- Study references for technique only. Do not copy a character from one or commit the image.
