---
name: pixelai-portraits
description: Use when the user asks for a portrait, avatar, talk sprite, bust, face, expressions or emotions of a character for a dialogue box, a menu or a card, one face or a whole set in several colors. Not for full bodies or enemies (pixelai-characters-enemies), people who walk (pixelai-characters-topdown, pixelai-characters-platformer, pixelai-characters-iso) or animals (pixelai-creatures-topdown).
---

# Dialogue portraits

```sh
pixelai plan "elfa arquera de pelo blanco" -o elfa/                    # the gesture and the values, before any trait
pixelai new "retrato de elfa de pelo blanco y ojos verdes" -o elfa/    # always 32x32
pixelai check elfa/spec.json                                           # after editing traits
pixelai judge elfa/                                                    # until the neutral face wins
pixelai expressions elfa/spec.json                                     # every expression: PNGs, sheet and JSON rects
pixelai expressions elfa/spec.json --only smile,angry,sad --variant "night:hair=#3d3752,eye_color=#d8344a"
```

- Deliver a first portrait with sensible traits instead of asking technical questions.
- Portraits are 32x32 and the op refuses more: bigger faces look like plastic. For a larger dialogue box enlarge the PNG by a whole number.
- Edit traits in `ops[0]`: `pixelai guide --op face` lists every hair, eye, outfit, gear and expression value.
- Settle the neutral face first, then make the set. Every expression follows the same spec, so they always match.
- Open the review image. Check at 1x that the eyes read first, that the emotion is clear without its name, and that hair and background do not merge.
- An emotion lives in brows, eyelids and mouth together. If two faces of the set look alike at 1x, push the brows of one before anything else.
- Two characters of one game should differ in silhouette (`hair_length`, `hair_style`, `gear`), not only in color.
- The portrait and the walking sprite are the same person: same hair shape, same main color, same accent.
- Something missing (an emotion, a mouth, a hat)? Add it to the engine tables: [technique and extension points](../../docs/faces-and-figures.md).

Old specs may hold a `portrait_rig` op. Render them as they are (`pixelai guide --op portrait_rig`) and never start a new portrait with it: it draws far above the limit.
