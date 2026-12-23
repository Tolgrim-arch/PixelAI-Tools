# Coastal sprite test map

Render a looping GIF from a sprite or stack export. Run from the repository root to use the included Cobalt GT.

![Cobalt GT and the compact mannequin on two paths](../samples/stack-map/circuit.gif)

```sh
pixelai stack map samples/blue-gt-stack --guest @compact -o lap.gif
pixelai stack map samples/blue-gt-stack --follow --scale 3 -o chase.gif
pixelai stack map @compact --grid --follow --scale 3 -o contact.gif
pixelai stack map @compact --clip idle --route stand -o idle-spin.gif
pixelai stack map samples/farmer_4dir_sheet.png --cell 64 64 --row-angles 0 180 270 90 --frame-ms 150 --follow --scale 3 -o farmer.gif
```

## Pick the input

| Source | How it renders |
| --- | --- |
| `@compact`, `@mannequin`, `@humanoid` or a jointed `rig.json` | Runs the stack animator in temporary storage with eight views. Defaults to `--clip walk --slot 32`. The compact preset uses anime eyes and cool ink. |
| `animation.json` | Reads the named atlas, frame timing, view angles and ground anchor from a stack animation export. |
| `directions.json` | Reads the adjacent same-stem PNG as a grid of baked headings. |
| Horizontal slice strip or rigid `rig.json` | Renders 64 headings by default. Supply `--slices N` for a strip. A file named slices.png can read the count, squash and spacing from adjacent directions.json. |
| Export directory | Tries animation.json, slices.png, directions.json and rig.json in that order. |
| Flat PNG or GIF | Retains its facing throughout the lap. GIF timing is read per frame. Use a transparent background. |
| Regular PNG atlas | Use `--cell W H`. Columns are poses and rows are headings, evenly spaced from down toward right. Override with `--row-angles` in degrees and `--frame-ms` for pose duration. |

## Review a sprite

- Use `--route circuit` for the road, `--route park` for the shorter footpath or `--route stand` to turn in place. The default depends on the zero-angle facing. A second source supplied via `--guest` takes the other path. Use a self-describing source for the guest.
- Set `--front up|right|down|left` when the zero-angle view points the wrong way. Use `--anchor X Y` to override the primary ground contact in cell coordinates. Flat assets share a bottom anchor across all poses. Check a full lap with `--grid` to inspect the pink anchor crosses against a 16 px grid.
- The native map is 384×232 pixels. `--follow` crops a 192×116 view around the primary actor and stops at the map edge. `--scale` enlarges the complete view by a whole number (default 2). Inspect the silhouette on the curves at native scale.
- `--pixel-perfect auto` is the default for new projections. Use `off` to compare. Pre-rendered inputs retain their supplied poses. The final GIF uses one shared palette and can quantize colors.
- `--frames 160 --fps 20` produces an eight-second lap. GIF delays round to 10 ms. Each animation repeats a whole number of cycles to close the loop. Speed is set by lap duration, so adjust the frame count if footsteps slide. This is a scripted preview with no collision or driving simulation.
- Use `--json` for canvas dimensions, requested ticks, total duration, actor metadata and the number of placements clipped at the world bounds. A guest outside the follow camera is still inside the world. GIF encoders can merge repeated frames.

## Tire smoke and road grit

```sh
pixelai stack map samples/blue-gt-stack --follow --scale 3 --tire-smoke -o chase.gif
pixelai stack map samples/blue-gt-stack --guest @compact --tire-smoke -o lap.gif
```

Use `--tire-smoke` for the primary vehicle. Two emitters follow its rear axle. Dust spreads and fades along the road, with denser smoke in bends and small particles thrown outward. The trail wraps across the first frame and stays off on the stationary route. It leaves the source sprites unchanged.

For a different vehicle set `--rear-axle SETBACK HALF_TRACK` in native map pixels before camera enlargement. Measure backward from the ground anchor to the rear axle, then sideways from the centerline to one tire. The default `13 11` fits the Cobalt GT.
