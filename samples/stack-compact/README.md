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
