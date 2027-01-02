# Moving parts on the native grid

Start with [an editable drawing](sprite-files.md). Inspect the source at
game scale first. A good motion plan moves masses that have a clear shape
at rest. Complete the branch behind a leaf cluster or the shirt behind a
scarf before shifting it. Keep a few pixels of overlap at each seam.

## Author a cycle

```sh
pixelai sprite layer list tree --frame 0 --json
pixelai sprite motion tree --template -o sway.json
```

Replace the zero offsets with the motion you want. Each layer has one
integer pair per phase. Values are offsets from **rest**. Positive X goes
right, positive Y down. A layer without a track stays fixed. The socket
and region links below assume an existing bud socket and leaf region.

```json
{
  "clip": "sway",
  "durations_ms": [130, 90, 110, 140, 80, 110],
  "tracks": {
    "branch": [[0,0],[1,0],[1,0],[0,0],[0,0],[0,0]],
    "leaves": [[0,0],[1,0],[2,-1],[1,0],[0,0],[-1,0]]
  },
  "sockets": {"bud": "leaves"},
  "regions": {"leaf": "leaves"},
  "events": {"2": ["rustle"]}
}
```

Use the actual layer and point names. Omit links you do not need. The
trunk stays where it was. The branch leads, the leaves follow and rebound.
Use `ms` instead of `durations_ms` for even spacing. In a single clip,
`"loop": false` stops on the last pose. Events are keyed by zero-based phase.
Existing pose events carry to phase zero unless replaced. Leave them off
other phases to avoid repeated gameplay triggers.

```sh
pixelai sprite motion tree --tracks sway.json -o animated --json
pixelai sprite proof animated -o motion.png
pixelai sprite paths animated --socket bud -o bud.png
pixelai sprite proof animated --clip sway -o motion.apng
```

Use `--frame N` to start from one pose of an existing animation. This
produces a new action from that pose. Use `sprite assemble` to combine it
with other actions. If travel requires more room the whole set gains the
same transparent padding. `--fixed` rejects that and reports the required
space. Review the native silhouettes, overlap and the seam between the last
hold and the first.

## Both directions of wind

```sh
pixelai sprite motion tree --tracks sway.json --wind 3 -o breeze --json
pixelai sprite proof breeze --clip left_3 -o west.png
pixelai sprite proof breeze --clip right_3 -o east.png
pixelai sprite export breeze -o atlas
```

`--wind N` or `levels` in JSON makes a looping clip for calm and each
strength on either side. The given tracks represent full positive wind.
Negative wind reverses X offsets. Use `left_tracks` with absolute offsets
from rest to design the other direction independently. Vertical motion
keeps its sign. Intermediate strengths round symmetrically to whole pixels.
All clips share the exact phase clock and carry a signed `wind_level` in
the sheet. During a gust switch clips at the same elapsed time.

Compare `arrangements`, `unique_images` and `layer_uses`. Poses reuse the
original pixels even when a layer travels. Small offsets may produce the
same shape at adjacent strengths. Prefer fewer levels when the difference
does not read at 1×. Retouch a shared layer only after checking its other
appearances with `sprite trace`.

## Check holes between parts

```sh
pixelai sprite gaps breeze -o gaps.png --report gaps.json --budget 0 --json
```

Compare the reference with the enlarged orange and pink marks, then look
at the unmarked native poses. The first calm pose is the usual reference.
Use `--rest N` to choose a storage index or `--clip NAME` to narrow the
inspection. Cells are aligned by pivot. The default looks for one or two
transparent pixels enclosed by four-connected edges. Transparent space
connected to the boundary is exterior. A hole overlapping or sharing an
edge with any resting hole is excluded. Set `--size` to inspect larger
regions or `--alpha` to change the coverage threshold.

Check both `with_net_increase` and `with_candidates`. A hole can close in
one spot and open in another without changing the count. The budget covers
new regions once per distinct arrangement. A failed budget still writes
the proofs and report. Proposals rank local coordinates by the number of
affected poses. The first 128 suggestions are returned. Coordinates are
relative to the named PNG. A point outside the crop needs an expanded
layer and a corresponding offset adjustment. Review neighboring pixels
with `sprite trace`. A gap under an arm or between straps can be intentional.
The audit does not touch the input.
