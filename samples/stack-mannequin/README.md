# Tall artist’s mannequin

![Breathing](preview.gif) ![Walking](walk/preview.gif)

These are the 52×72 reference outputs. Regenerate the complete editable rig, including the rig.json referenced by the atlas metadata, from the repository root in a fresh directory.

```sh
python -m pixelai stack animate --preset mannequin --clip idle --angle 30 --scale 6 --directions 8 -o tall
python -m pixelai stack animate --from-manifest tall/rig.json --angle 30 --scale 6 --directions 8 -o tall/walk
```
