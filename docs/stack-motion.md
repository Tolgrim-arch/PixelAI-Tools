# Animate a sprite stack

Run these from the repository root with Pillow installed.

```sh
python -m pixelai stack animate --preset humanoid -o hero --directions 8 --json
python -m pixelai stack animate --from-manifest hero/rig.json --clip idle -o hero/idle --angle 0 --json
```

Use a fresh directory for the preset. Keep the generated strips beside rig.json. Replay reads the original artwork, so you can repaint a slice strip or edit a track without rebuilding the model. Replay replaces sheet.png, preview.gif and animation.json in the destination. Use a different destination for each take.

* Read animation.json for the frame size, ground anchor in pixels from top left, playback duration per frame and row angles. File paths are relative to this JSON.
* In sheet.png each row is one direction and each column is one time sample. The default cycle has eight 48×60 frames at 10 fps. Inspect every row at native resolution. The transparent GIF shows the first row at integer zoom. Set `--scale 1` for native playback.
* Use `--angle 0` for the front or `--angle 90` for the profile. Positive rotation takes the nose toward screen right. Set `--frames 16 --fps 20` to double sampling at the same cycle length. GIF delays round to the nearest 10 ms.

## Add a motion

Add this entry inside the rig's `clips` object and render with `--clip signal`.

```json
"signal": {
  "head": [0, 18, 0, -12],
  "left_arm": [0, 65, 65, 0],
  "left_forearm": [10, 75, 50, 10]
}
```

Each array holds evenly spaced local angles in degrees. The final key interpolates back to the first. Omitted joints use default_deg. Stay within min_deg and max_deg. The arm carries its forearm and the thigh carries the shin and boot. This is forward kinematics without automatic foot locking.

## Adapt the skeleton

The optional `joints` map enables hierarchical rendering. Each unique part name needs one world-space rest pivot [x, y, z]. X goes right, Y forward and Z up. The center of the lowest slice sits at [offset[0], offset[1], z_base]. The strip stores slices left to right from bottom to top. Pitch rotates around X, roll around Y and yaw around Z. The renderer applies local rotation before each ancestor and finally the camera. Give each part a parent name or null. For longer limbs enlarge frame_size and adjust ground_margin (twice the bottom clearance at default squash).

Use stack animate for clip previews. The older HTML viewer only approximates hinges and does not play these tracks. Existing rigs without joints retain their original rendering and need pivots, frame_size, ground_margin and clips before they can run here.
