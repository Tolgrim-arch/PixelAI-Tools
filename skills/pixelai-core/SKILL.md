---
name: pixelai-core
description: Core CLI router, shared palettes, and base pixel primitives (pixel, line, rect, circle, ellipse, bezier, grid, polygon, fill, dither, scatter, stamp, load_png, mirror_x, mirror_y) for pixelai-tools. Use for general props/custom shapes or when routing to a specialized pixelai-* skill. DO NOT trigger directly as a substitute when a specialized skill matches (pixelai-creatures-topdown, pixelai-characters-*, pixelai-buildings-*, pixelai-portraits, pixelai-tilesets, pixelai-vfx-animations, pixelai-items-icons, pixelai-foliage-nature, pixelai-ui-hud, pixelai-vibe-palettes, pixelai-export-qa).
---

# pixelai-core (Router & Base Primitives)

## Skill Router (Load the Narrowest Match First)
- **Visual mood / game reference ("estilo Game Boy", "Stardew", "pastel"):** pair with `pixelai-vibe-palettes`
- **Items, weapons, potions, chests, gems, keys, coins:** `pixelai-items-icons`
- **Trees, bushes, rocks, ores, flowers, 4-stage crops:** `pixelai-foliage-nature`
- **UI/HUD panels, health/mana bars, hearts, buttons, inventory slots:** `pixelai-ui-hud`
- **Top-down farm animals / cozy creatures (Stardew Valley, Fields of Mistria):** `pixelai-creatures-topdown`
- **Top-down 4-dir humanoid characters:** `pixelai-characters-topdown`
- **Side-scroller / platformer characters (Celeste, Metroidvania):** `pixelai-characters-platformer`
- **Isometric 2:1 characters & creatures:** `pixelai-characters-iso`
- **Top-down 3/4 buildings (cottages, barns):** `pixelai-buildings-topdown`
- **Isometric 2:1 buildings & structures:** `pixelai-buildings-iso`
- **Dialogue / character bust portraits:** `pixelai-portraits`
- **Autotiles (16-tile Wang) & ortho/iso tilemaps:** `pixelai-tilesets`
- **Effects (explosions, fire, magic, hits, status loops), weather, keyframes, multi-layer animations:** `pixelai-vfx-animations`
- **Godot 4 `.tres`, spritesheets, Itch.io showcase, ASCII/PNG QA:** `pixelai-export-qa`

## Prompt-to-asset workflow

For a single sprite, start with `pixelai new "<description>" -o DIR` and iterate with
`pixelai check DIR/spec.json` ([agent quickstart](../../docs/agent-quickstart.md)).
The steps below add the detailed controls.

New assets must start from a new spec with `"fresh": true` and use `validate --fresh` / `render --fresh`. This rejects `extends` and `load_png`, even inside definitions or frames. Never recycle discarded artwork. Existing asset reuse is reserved for user-requested edits of accepted work. Fresh mode cannot identify geometry copied by hand.

Choose surface accents by material: `scatter.pattern` supports `rock`, `soil`, `leaves`, `bark`, `water`, `cloth`, plus `wood`, `grass`, `brick`, `cobble`, `shingle`. Use restrained color planes and `target_color` or `inside:true` to keep texture inside the surface. Seeds are deterministic; changing seed is a variation, not proof of a new design.

For complete material planes, use `{"op":"material","kind":"rock|cobble|soil|leaves|bark|grass|water|cloth|wood|roof","w":64,"h":48,"seed":42}`. `inside:true` paints only an existing opaque silhouette and preserves its alpha and marked ground shadows. `color` builds a five-plane ramp from a base tint; `colors` accepts exactly five shadow-to-highlight colors. `trunk` aliases bark and `shingle` aliases roof. This creates bounded native surfaces, not seamless autotiles.

1. Run `python -m pixelai --version`. If the runtime is missing, install the bundled project from the plugin root (two directories above this skill) using `python -m pip install "<plugin-root>"`. Use the same interpreter throughout.
2. Choose the closest specialized skill. Use reasonable defaults for unspecified art direction and use `python -m pixelai guide` for unfamiliar operations.
3. Write a JSON spec next to the intended assets. Run `python -m pixelai validate spec.json --fresh` and correct reported errors. Check warnings for accidental clipping.
4. Run `python -m pixelai workflow preview spec.json --fresh -o review.png` to inspect native size, context, zoom, and silhouette before final export. Use `--against previous.json` to tell whether a revision actually changed the occupied shape. If two attempts repeat the same visual defect, change the construction strategy before rendering another. Then use `python -m pixelai render spec.json -o output.png --fresh --json` and inspect the actual exported artifact. If a native gameplay crop exists, use `--scene map.png --at X Y` instead of guessing readability from a solid background; Use `--ground-at X Y` instead of `--at` when each rendered frame already has `runtime.ground_anchor` and you want to align by its ground point. If a one-pixel curve looks jagged at 1×, add `--stroke-steps` to locate irregular step lengths without altering the raster; reserve `stroke.keep` for deliberate corners. When the report suggests paired step lengths and pixel moves, preview it first with `--stroke-option N` at 1×. Check the context warnings for occupied pixels, clips and new neighbors before editing. If it helps, try one change on a recipe copy and verify with `--against` and `--mark-changes` at 1× before retaining it. If clean lineart or the focal detail disappears at 1× in-game, add `--values` to inspect native grayscale over the actual backdrop. Prefer adjusting the ink or backdrop values before thickening a one-pixel stroke. For a known-good exported PNG or GIF, use `pixelai visual-check candidate --against baseline --json` as an exact regression guard; add `--sheet review.png` at a fresh path to inspect the most changed comparable frame before editing. For a fixed detail inside an intentional revision, use `--region X Y W H` in native canvas coordinates; playback is still checked globally, but a regional match never certifies the full image. If only timing changed, use the duration report and inspect playback, not the pixel map. Never regenerate the baseline just to pass. See the [creation workflow](../../docs/pixel-art-workflow.md).
5. For commercial approval, follow `pixelai-export-qa`: `pixelai qa` fails closed until a separate reviewer supplies evidence for all eleven criteria. Tests and metrics never certify aesthetics.

## Aesthetic Standard (Mandatory)
- **Default (`"style": "ext_outline"`):** Lineless Interior + 1px External Outline. Pure color planes, specular bevels (`"bevel": true`), recessed cavities (`"recessed": true`), ZERO dark internal lines.
- **Pure Lineless (`--lineless` or `"style": "lineless"`):** Zero internal or external outlines.
- **Forbidden:** Internal dark outlines (`edge`/`ridge`).

## CLI Quick Usage
```powershell
python -m pixelai render - -o output.png
python -m pixelai render - -o anim.gif --fps 8
python -m pixelai inspect output.png --ascii
python -m pixelai guide
```

## Built-in Palettes & Universal Flags
- `cozy24`, `endesga32`, `sweetie16`, `pico8`, `gameboy`, `mistria_portrait`.
- Top-level `"auto_pad": true` prevents 1px external outline edge clipping.
- Universal op flags: `"inside": true` (clips shading inside existing opaque silhouette), `"outline": false` (excludes shadows/FX from 1px external outline).
- Primitives: `pixel`, `line`, `rect` (`bevel`, `recessed`), `circle`, `ellipse`, `bezier`, `polygon`, `fill`, `grid`, `dither`, `scatter`, `stamp`, `load_png`, `mirror_x`, `mirror_y`, `"extends"`.

### Work from compressed or rescaled references

For enlarged/blurry references, start with `pixelai workflow repair-reference`.
It requires a smaller reconstructed grid, so color-only cleanup cannot pass
as a repair. Use `--native-size W H` for verified still grids, or `--frame N`
and per-region `native_size` for GIFs. Use `--review-grid` on GIFs to compare
the actual sampling cuts with source edges before accepting the grid.
If softened GIFs may have lost details,
run with `--compare-matte`. Review the changed cells against the source at 1×;
the candidate can retain halos and does not replace the cleaned PNG.
To carry over only intentional accents, list their native [x,y] cells in
the region's `restore_matte_cells`, rerun with `--compare-matte` into
a new directory, and inspect the separate `restored.png` and change sheet.
Use the following workflow only for diagnosis or when the source is already
at the intended scale.

Start with `pixelai workflow reference ref.jpg -o review --crop X Y W H --output-colors 16 --json`.
Read `report.json` first, then inspect `review.png` and `grid.png` if it exists.
An uncertain grid means palette-only output; crop a single motif or give a known
`--native-size W H` instead of assuming the restored resolution. Use `--keep-grid`
for color-only edits, and `--palette-file` when you have trustworthy swatches.
If a noisy flat backdrop is consuming the palette, recrop one motif with
background visible on all sides and use `--reserve-background` with
`--output-colors`. The backdrop uses one swatch; check the cyan overlay in
`review.png` and open `background-review.png` for full size. If the mask overlaps the subject,
retry without reservation or use a fixed palette instead. Add
`--compare-background` to review both palette methods side by side on the same
grid and color budget before deciding which to keep.
On a credible grid, use `--repair-pixels` to propose only enclosed color fixes.
Inspect `repair-review.png` and keep `cleaned.png` as the baseline. A faint
deliberate accent may resemble a defect; never overwrite the reference.
With a confirmed grid and a reserved background, add `--extract-sprite` for a
separate transparent proposal. Check `sprite-review.png` on light and dark
for lost edge pixels or JPEG fringes. If you also request `--repair-pixels`,
review `sprite-repaired.png` separately before choosing it over `sprite.png`.
Compare small details at 1× before making an original recipe; never publish the
private reference or treat the workflow as an approval gate. For individual
controls and batch use, use `pixelai normalize`.
For reusable references, deliver one cleaned static transparent PNG per motif
even when the source is animated. Use `pixelai workflow split-animation --still N`
with named crop boxes and a deliberate zero-based source frame. If enlarged and
blurry, check the grid step and phase against visible edges and harmonics,
then pass a per-region `native_size` and compare the reconstructed silhouette
and important details at 1× and integer zoom. If the grid cannot be verified,
mark the source-scale version as provisional. Use `--require-reconstructed-grid`
on known enlarged, blurry input to prevent publishing source-scale output.
Background/palette cleanup and
successful pixel editing alone do not count as reconstruction. Keep the
original sheet unchanged.
Motion-preserving crops without `--still` are supplementary, not a replacement
for the static reference; their report certifies playback, not artistic cleanup.
See the [reference workflow](../../docs/normalizar-referencias.md).
