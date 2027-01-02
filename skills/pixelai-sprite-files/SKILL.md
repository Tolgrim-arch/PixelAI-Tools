---
name: pixelai-sprite-files
description: Inspect a sprite pack, recover exact timing and registration, edit native layers and export verified game sheets with PixelAI.
---

# Existing art, from an archive to a game

Run `pixelai doctor --json`. Read `pixelai knowledge get sprite-files` and use
`pixelai commands sprite NAME --json` to inspect just the operation you need.
Use `python -m pixelai` if the executable is unavailable.

1. Establish the rights to use the input. Inventory a local pack with
   `pixelai sprite catalog PACK --match walk --json`. Inspect the terms. Keep
   private files, credits records, sources and drafts out of delivery folders.
2. Run `pixelai sprite info PACK --member ID --json`. Check the cell size,
   pivots, named clips and exact durations. Resolve competing matches using
   `--timing ID`. Preserve the supplied holds unless asked to change them.
3. Repeat those input options with `pixelai sprite import PACK --member ID -o work`.
   For a new layered still, use `sprite draw` with grids and a legend.
   To lift existing paint, use `sprite layer split` then inspect the piece
   with `sprite layer set --solo`. Check which areas need underpainting.
   Read `pixelai knowledge get sprite-motion` to animate whole parts.
   Start with `sprite motion work --template -o tracks.json`. After applying
   tracks, run `sprite gaps animated --budget 0 -o gaps.png`. Inspect the
   marks and decide which gaps are intentional before proposing edits.
   Edit the PNG pieces and `work/sprite.json` on the native grid. A repeated
   image path shares pixels. Use `sprite trace`, then `sprite retouch propose`.
   Inspect each affected frame before applying to a separate folder. Use
   `sprite retouch list` to catch edits invalidated by a redraw.
4. Join separate actions with `sprite assemble walk attack -o work` when
   needed. Verify the common pivot and socket coverage per clip.
   Run `pixelai sprite proof work -o film.png`. Open it. Check the contact,
   anticipation, extreme and recovery at 1×, the silhouette and edge rhythm
   at integer zoom, then `pixelai sprite proof work --clip walk -o walk.apng`.
   Check the seam at playback speed. For an animated figure, inspect
   `sprite paths work --clip walk --socket foot_r --socket foot_l -o feet.png`
   and repeat with the real `--velocity VX VY --strict`. Check hand and tip on
   the hit pose. A zero-warning report cannot judge art.
5. Run `pixelai sprite export work -o game`, then
   `pixelai animation-check game/sheet.json --strict --sheet check.png`.
   Inspect the output. Use the VFX profile only for intentional effect frames.
   If available, run `pixelai simulate game/runtime.json` and verify the
   registered points in the target engine. For sale, follow
   `pixelai knowledge get release` and obtain real approval.
