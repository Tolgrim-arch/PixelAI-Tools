# Compact game mannequin

![Breathing](idle.gif) ![Walking](walk.gif)

Use the compact preset for a rounded, smiling figure roughly three heads tall. The native frame is 48×64 with the ground at (24, 53). The original [tall mannequin](../stack-mannequin/) remains available with `--preset mannequin`.

```sh
python -m pixelai stack animate --preset compact --clip idle --angle 0 --directions 8 --scale 7 -o compact
python -m pixelai stack animate --from-manifest compact/rig.json --angle 0 --directions 8 --scale 7 -o compact/walk
python -m pixelai stack animate --from-manifest compact/rig.json --angle 26 --scale 7 -o compact/three-quarter
```

Read animation.json in each directory for the atlas layout. The first two PNGs use eight rows starting at the front. The last command makes a separate angled walk preview. The scale option affects only GIF playback.

The rig uses a face_mark in rest coordinates. Its center, radius, part name and RGBA ink color are editable. The renderer projects the expression onto visible head pixels after depth testing. Remove face_mark for a blank model. The raw volume strips contain the blank head.

## Adaptive one-pixel outlines

![Neutral, warm and cool on light and dark backgrounds](outlines.png)

New compact rigs default to neutral. The previews at the top use the original classic ink. For each empty pixel next to the sprite, the renderer darkens the darkest touching color. The warm and cool modes shift that color toward brown or blue. All modes preserve the same silhouette.

```sh
python -m pixelai stack animate --from-manifest compact/rig.json --outline warm --clip idle --angle 0 --directions 8 -o warm
python -m pixelai stack animate --from-manifest compact/rig.json --outline cool --clip idle --angle 0 --directions 8 -o cool
```

Set the top-level outline field in rig.json to neutral, warm, cool or classic for a persistent preference. Older manifests without this field retain classic ink. The CLI override applies to one export and leaves the source rig untouched.

## Anime face options

![Neutral, smile, serious, surprised and happy](expressions.png)

Use [the face workflow](../../docs/stack-motion.md#anime-eyes-for-the-compact-mannequin) to set the iris, expression and blink on the rig.
