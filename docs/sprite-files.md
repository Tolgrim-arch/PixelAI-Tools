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
