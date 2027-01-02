# Existing sprites and animation packs

Start here when the user supplies a file or you already have the result of
`pixelai act`. For a new design start with [art direction](art-direction.md).
Keep source packs, purchase records and drafts outside release folders.

## Identify the art and its terms

```sh
pixelai sprite catalog packs/ --match walk --json
pixelai sprite info packs/ --member 'actors.zip!hero/walk.png' --json
pixelai sprite info actors.zip --member hero/walk.png --clip walk
pixelai sprite info hero/sheet.json
```

Use the exact ID, including its case. Inside a directory, the ZIP filename
and `!` precede the member name. When the ZIP itself is the argument, omit
that prefix. The commands read images and metadata in memory. They never
run files in a pack or extract a directory. Optional `-o report.json` writes
a new report. Keep that report private.

- `terms_candidates` locates possible terms and credits. Read them and establish
  the rights to modify and redistribute art before including it in a sale.
- `duplicates` lists byte-identical files. Repeated names within a ZIP,
  unsafe archive paths, oversized and unreadable images appear under `skipped`.
- Limit a scan with `--match` or a smaller folder. Limits are 20,000 files,
  128 archives, 32 MiB per member and 256 MiB of images per scan. A sheet
  can hold up to 4,096 cells and 16,777,216 decoded pixels.

## Recover time and placement

An unambiguous timing file beside a PNG with the same stem wins. If there
are two, choose `--timing hero/walk.aseprite` or `--timing hero/walk.json`.
Use its full member ID, including the ZIP prefix if applicable.

- Native sheets, universal manifests and unrotated Aseprite JSON preserve
  frame order and holds. Trimmed rectangles return to their position in
  the original cell. A universal manifest also checks the texture digest.
- Binary .ase and .aseprite files provide cell dimensions, durations and
  frame tags for a matching row-major PNG. Flatten or export the PNG in the
  authoring tool first. No executable or editor is needed here.
- GIF, animated WebP and APNG use their stored frames and durations. An APNG
  poster is separate from animation.
- Without timing metadata a still is one frame. For a grid, specify the
  layout. `--ms` replaces **every** hold. Only use it to change the speed
  deliberately or if the source has no timing.

```sh
pixelai sprite info run.png --cell 16 16 --count 6 --ms 85 --pivot 8 15 --clip run --loop
pixelai sprite info hero/sheet.png --clip attack --once --json
```

`--count` skips unused cells at the end of a grid. Blank holds inside an
action still count. A single estimated pivot uses horizontal center and the
lowest painted row plus one. A raised sword, a cast shadow or a dust puff
can mislead it. Inspect the contact pose, stride extremes and landing at
game size. Override the pivot once across the action. For a jump, keep the
same ground even when the feet leave it.

Run [animation-check](animation-check.md) on the exported JSON and inspect
the review. Timing and registration checks cannot approve a sprite.

## Keep the drawing editable

```sh
pixelai act "caballero" --acts idle,walk -o hero/
pixelai sprite import hero/sheet.png -o hero-art/
pixelai sprite info hero-art/ --json
pixelai sprite proof hero-art/ -o film.png
pixelai sprite proof hero-art/ --clip walk --at-ms 130 -o pose.png
pixelai sprite proof hero-art/ --clip walk -o walk.apng
pixelai sprite export hero-art/ -o game/
pixelai animation-check game/sheet.json --strict --sheet review.png
pixelai simulate game/runtime.json
```

Use fresh outputs. Import takes the same options as `sprite info`. To stack
aligned artwork, add `--base-layer body --layer coat=coat.png --layer hat=hat.png`.
A layer must have the same cell dimensions and either a single pose or the
same number of frames and holds as the base.

The editable folder contains `sprite.json` and cropped `ink/*.png` files.
Frames are in storage order. Each named clip lists the zero-based frames it
plays, including repeats. A frame stores `duration_ms`, `pivot`, `ground_anchor`
and `sort_origin` in the original cell. Draw layers back to front. Their
`at` coordinates give the top left of each crop. Linked image paths share
one drawing even if the layer has moved. A layer cannot run off its cell.

Optional fields of a frame can describe points, supported feet, cues and
convex game regions. Only declare support during the actual plant.

```json
{
  "sockets": {"grip": [11, 8], "heel": [6, 14]},
  "contacts": ["heel"],
  "events": ["step"],
  "regions": [{"id": "body", "role": "hurt", "polygon": [[5,4],[10,4],[10,12],[5,12]]}]
}
```

`proof` writes a PNG film with native samples and silhouettes. Choose
`--frame 2` for an exact storage cell, or `--clip walk --at-ms 130` for a
sample on the playback clock. Movies use one clip. Use .apng or lossless
.webp for exact review. GIF rounds holds and has limited color and alpha.

`export` reopens the sheet and compares visible pixels, timings and
registration. The folder holds `sheet.png`, Aseprite-style `sheet.json`
with exact clip indices under `meta.clips` and per-frame `pixelai`
registration, a portable Godot 4 `sheet.tres` and a checked `runtime.json`
manifest. A blank exposure stays on the atlas but precludes a universal
manifest. A Godot SpriteFrames resource stores timing and rectangles. Read
the JSON as well for per-frame pivots, events, contacts and sockets. Use
`--no-godot` for PNG and JSON alone. Private layer paths stay in the source.

## Trace a mistake before repainting

```sh
pixelai sprite trace hero-art/ 11 25 --frame 0 --json
pixelai sprite retouch propose hero-art/ --frame 0 --set 11 25 '#fee395' --scope frame -o change/
pixelai sprite retouch apply hero-art/ change/ -o revised/
pixelai sprite retouch list revised/ --json
pixelai sprite retouch undo revised/ 1 -o restored/
```

Inspect **every** `affected*.png` before applying. Each row puts the original
and revised frame next to the changed pixels, with native samples on two
backgrounds. Pink marks erasures, gold marks added or recolored pixels.
Check both the number of affected frames and the number visibly changed.
The source and preview must still match the proposal at application time.
Use exact hex colors, `transparent` to erase and repeated `--set X Y COLOR`
to change neighbors together. To bring a larger patch, save a pose with
`sprite proof --frame 0`, edit a copy at native size with `pixelai grid` and
pass `--edited pose.png` instead.

| Scope | Reach |
| --- | --- |
| `frame` | One storage cell. Repeats of that cell share the change. |
| `ink` | A pixel on the front painted layer follows the same source across poses. Erasing it can uncover the lower layer. |
| `layout` | All cells with identical layer identities, order and placement. |
| `overlap --against NAME` | Only the matching relative overlap of the front layer and a covered layer. Read their names in the trace. |

Frame, layout and overlap patches affect the composed image. Erasing a
composed pixel clears it. Shared paint edits are applied first. Each batch
keeps the guards for the original pixel and its neighbors. After a redraw,
use `pixelai sprite retouch reapply revised/ clean-revision/ -o checked/`.
The revision needs the same grid and clip order. A change near the patch
stops export with its location. Inspect a suggested move before making a
new proposal. Undo newer dependent edits first. Keep the original and the
revision until both playback and the affected frames have been reviewed.

## Track a moving socket

```sh
pixelai act "caballero" --acts walk,attack -o poses --json
pixelai sprite import poses/sheet.png -o hero --json
pixelai sprite paths hero --clip walk --socket foot_l --socket foot_r -o feet.png --json
pixelai sprite paths hero --clip walk --velocity 20 0 --max-slip 1 --strict --json
pixelai sprite paths hero --clip attack --socket hand --socket tip -o strike.png --json
```

A new 16 or 32 pixel figure sheet carries the solved pose for a single actor.
The available points depend on the drawing. The primary hand, offhand and weapon
follow the facing. Visible feet have points on the soles. Only planted feet
appear in `contacts`. Inspect `events` for the instant a hit lands. Multiple
figures in one frame need explicit runtime registration to avoid ambiguity.
For an older or imported sheet, add named `sockets` in cell pixels and list
the names touching the ground in each frame's `contacts`.

Read the native poses above the magnified marks. Rings indicate contact.
At each adjacent pair of holds with the same contact, the test adds root
travel to the change in socket position relative to the pivot. A loop includes
the last hold. The suggested velocity is a least-squares fit in pixels/second,
with positive Y down. Inspect it before using it as a game speed. A clip
without consecutive contacts reports an unmeasured result. Specify the true
velocity and use `--strict` in CI. Require particular points with repeated
`--socket`. An intentionally floating muzzle may be off visible paint.

## Combine actions from different drawings

```sh
pixelai sprite assemble walking attacking --take resting default idle -o cast --json
pixelai sprite proof cast -o cast.png
pixelai sprite export cast -o game
```

Inputs are editable folders. Each positional input contributes all its
actions. Repeat `--take DIR CLIP NEW_NAME` for individual actions. Keep names
distinct. Shared indices, hit slots, holds, events and selected transitions
survive. Coordinates of sockets, contact points, polygons, sort origins and
ground anchors move with the paint. The smallest common cell fitting all
source cells is padded around a shared pivot. Use `--border 2` for extra air.
Fractional pivots must share the same fractional part on each axis.

Compare `socket_coverage` across clips before mounting a weapon. A point
present on one action may be missing on another. Exact matches of name and
cropped pixels reuse paint. The new folder contains the resolved edits on
separate layers. Keep the original folders for their undo history. A stale
correction stops the operation.

## Draw and isolate parts without an editor

For a layered still use `pixelai sprite draw drawing.json -o work`. Define
`size` in native pixels and list layers from back to front. Use 16×16 by
default, 32×32 for a separately designed larger drawing. Each layer accepts
a relative still `png` or text `rows` like those from `pixelai grid read`.
A dot or a space means transparent. A layer legend overrides the shared
one. Specify `at` for the top left of the untrimmed rows. The pivot defaults
to the bottom center. A simple grid for checking registration follows.

```json
{
  "size": [16, 16], "pivot": [8, 14], "sockets": {"tip": [10, 5]},
  "legend": {"i": "#221A32", "g": "#F9BD4C", "r": "#A33250"},
  "layers": [
    {"name": "post", "at": [7, 5], "rows": ["ig","ig","ig","ig","ig","ig","ig","ig","ii"]},
    {"name": "cloth", "at": [8, 5], "rows": ["iiii","irri","iri.","ii.."]}
  ]
}
```

For existing paint inspect the stack, isolate a piece, then view it alone.

```sh
pixelai sprite layer list hero --frame 0 --json
pixelai sprite layer split hero shield --relative-to offhand --island 0 0 --color '#2e0410' --color '#b83a48' --color '#e0b04a' -o parts
pixelai sprite layer set parts shield --solo -o isolated
pixelai sprite proof isolated -o inspect.png
pixelai sprite layer set parts shield --offset -1 0 --socket offhand --above paint -o moved
```

The example colors belong to a small knight. Sample your own with
`sprite trace` or `grid read`. The selector uses the union of repeated
`--rect X Y W H` areas, the listed RGBA colors and nonzero alpha in a
cell-sized `--mask` PNG. A pixel must match each filter provided.
`--island X Y` keeps the four-connected component of a seed after filtering.
Use `--relative-to` to move rectangles and seeds with a socket across poses.
`--frame N` restricts an edit to one storage index. Inspect
`pixels_by_frame` for empty selections and check for underpaint when moving
a part taken from a flat drawing. Splitting preserves the original composite
exactly. Hidden detail behind the extracted piece may need drawing.

Use `layer set` with `--below`, `--above`, `--show`, `--hide`, `--rename`
or `--offset DX DY`. Repeat `--socket` for each point that should move with
the layer. All frames get the same transparent padding if needed. Use
`--fixed` to reject motion outside the original cell.
