# Animate a sprite stack

For a shorter, smiling figure with eight-view exports, use the [compact mannequin](../samples/stack-compact/).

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

## Animate a light-skinned artist's mannequin

```sh
python -m pixelai stack animate --preset mannequin --clip idle --directions 8 --angle 30 --scale 6 -o mannequin
python -m pixelai stack animate --from-manifest mannequin/rig.json --directions 8 --angle 30 --scale 6 -o mannequin/walk
```

The 52×72 figure has a separate pelvis, abdomen, spine, chest, neck and head. The 32-frame idle takes 3.2 seconds. Each knee bends slightly while the shoulders rise, the chest tilts and the head follows. The 12-frame walk turns the shoulders against the hips. The optional timing map supplies frames and fps per clip. Explicit CLI values override it. GIF delays use whole centiseconds.

Edit the breath track to tune vertical displacement. For hinge_axis lift, track values and the existing default_deg, min_deg and max_deg fields use voxel units. All other tracks remain in degrees. The spine turns about Z, the torso pitches about X and the neck turns independently. Keep the ankle and knee tracks coordinated for planted feet. The optional snap_pivots list rounds each selected pivot's displacement to whole voxels. It does not solve inverse kinematics. The rounded_voxels flag fills neighboring pixel centers on curved limbs with opaque color.

## Fit an animation in a square game slot

Use `--slot N` (minimum 16) to fit the union of all poses and directions before applying a one-pixel outline. The anchor in animation.json is shared across that export. Use `--scale 1` for a native GIF. The PNG always uses native cells.

For the stock compact mannequin only, use this frontal idle recipe with 16, 32 or 64. The optional detail mode uses a hand-drawn miniature driven by the breath and neck tracks at 16. At 32 and 64 it redraws the original smile after resizing. Omit this flag for custom art, other angles or other actions.

```sh
pixelai stack animate --preset compact --clip idle --angle 0 --slot 32 --compact-detail --outline cool --scale 1 -o idle32
```

## Anime eyes for the compact mannequin

```sh
pixelai stack animate --preset compact --clip idle --angle 0 --face anime --iris 238aff --blink --outline cool --slot 64 --compact-detail --scale 1 -o hero
pixelai stack animate --from-manifest hero/rig.json --clip idle --angle 0 --expression serious --iris 9460ed --no-blink --outline cool --slot 32 --compact-detail --scale 1 -o serious
pixelai stack animate --from-manifest hero/rig.json --clip idle --angle 0 --directions 8 --outline cool -o views
```

The frontal iris scales with the shorter cell dimension before GIF enlargement. The upper lid occupies a separate row. At 64×64 the two middle pixels of each iris are black, forming a centered vertical pupil.

| Cell size | Iris width × height | Pupil |
| --- | --- | --- |
| 16×16 | 1×1 | Integrated into the iris |
| 32×32 | 1×2 | Dark upper pixel |
| Native 48×64 | 2×3 | Shaded iris |
| 64×64 | 3×4 | Black 1×2 |

The renderer draws the eyes on visible head pixels after fitting the slot. A turn can hide the far eye. For the stock front idle use --compact-detail at 16, 32 or 64. The 16px version uses a broader head and a simplified mouth. For rotations and other motions omit --compact-detail and use the native frame or a 64px slot.

New rigs store the settings under face_mark.anime. Choose neutral (default, with the whites toward the outer corners), smile, serious, surprised or happy (closed eyes). The iris accepts six hexadecimal RGB digits. The optional blink closes the eyes for one frame near 72% of each cycle. Use --no-blink when replaying a short loop. CLI overrides on replay leave the source rig unchanged. Use --face classic to restore the dot eyes. Raw head strips remain blank.

## Stable eight-way compact idle

```sh
pixelai stack animate --preset compact --clip idle --face anime --blink --slot 32 --angle 0 --directions 8 --outline cool --scale 1 -o idle32
```

The first row of sheet.png should match the same front view exported alone. Inspect all eight rows over a full loop. Check both profiles for one intact iris, both front diagonals for two, and the rear views for none. Check the soles, arm gaps and crown across adjacent frames and at the loop seam.

For compact anime idle slots from 24 to 39 pixels, the renderer collects each part's visible surface before other parts cover it. It aligns small movements, integrates coverage across the cycle and moves the resulting part silhouettes in whole pixels with a common lift for the shoulders, neck and head. The porcelain palette uses screen-space light and contact shadows. Small head turns keep the same eye layout within a view. The blink remains a separate timed event.

This intentionally holds some poses over several ticks. For repainted parts, large changes to the rig, or to retain subpixel motion sampled frame by frame, set the top-level `idle_sampling` field in rig.json to `"raw"`. Other clips, large swings and other slot sizes retain per-frame projection.

## Pixel-perfect projection repair

Use `--pixel-perfect auto` on `stack animate`, `stack bake`, `stack rig` or `stack carve` for new raster exports. Omit the flag to reproduce a legacy export. The pass works in native pixels before external ink and preview zoom. Raw slice strips, rig data, maps and interactive HTML remain unchanged. For carve and rig, request a rendered output such as `--bake` or `--gif`.

```sh
pixelai stack animate --preset compact --face anime --clip walk --slot 32 --directions 8 --outline cool --pixel-perfect auto --json -o walk32
pixelai stack rig tank -o tank --bake tank.png --directions 8 --pixel-perfect auto --json
pixelai stack bake tank/hull_slices.png --slices 10 -o check.png --pixel-perfect diagnose --meta check.json
```

| Mode | Behavior |
| --- | --- |
| off (default) | Keep the existing renderer, including any preset-specific idle stabilization. |
| diagnose | Count suspected defects on the original render. Preserve the exported pixels. |
| conservative | Recover strongly covered pixels missed during resizing and transient enclosed gaps. |
| auto | Also recover thin strokes, close voxel-backed seams and suppress brief silhouette spikes, dents and low-contrast shade flashes. |
| strict | Also close persistent pinholes with a dominant neighboring color, repair single-pixel defects along straight and 45° edges and remove transient isolated pixels. Inspect openings, sparks and narrow tips. |

The resize pass samples opaque source colors and skips inputs with fractional alpha. A half-covered sample adjacent to solid pixels is ambiguous and reserved for strict mode. The joint projector checks nearby voxel centers for gaps on square-voxel rigs. A rendered image alone cannot establish the intent behind a missing pixel. A persistent isolated mark is reported by diagnose and strict and retained.

Only `animate` treats poses as a time series. Each direction has its own circular window of at least four frames. The immediately adjacent poses must agree, with support from at least one further pose. The filter checks neighboring motion and avoids smoothing high-contrast color changes such as blinks. Direction sheets and rotating turntables use spatial checks only. This pass cannot fix incorrect joint transforms, redraw lost facial features or guarantee smooth outlines at every angle.

Read `pixel_perfect` in animation.json, bake metadata, or the rig/carve JSON result. Without `--json` the CLI also prints the report on stderr. Counts aggregate all requested projections including previews. `candidates` counts inspected matches and `edits` counts accepted operations, including on intermediate slices that may be occluded later. Diagnose includes ambiguous cases and can differ from auto after earlier repairs. Compare a full loop at native size and integer zoom, particularly one-pixel accents, feet, eyes and openings. Use conservative or off if a deliberate detail changes.
