---
name: pixelai-tilesets
description: Paint terrain (grass, sand, sea, water, stone paths, snow, lava...), export border tilesets for Tiled and Godot, whole top-down scenes and battle backgrounds. Generate 16-tile Wang bitmask autotilesets, seamless terrain textures (grass, soil, cobble, wood, brick, water), and orthogonal or 2:1 isometric tilemaps using pixelai-tools (autotile, tilemap, scatter, dither, iso_tile). Use whenever the user asks for terrain tilesets, Godot TileSet atlases, RPG Maker autotiles, ground textures, or tilemap mockups. DO NOT trigger for buildings (use pixelai-buildings-topdown or pixelai-buildings-iso) or characters/creatures (use pixelai-characters-* or pixelai-creatures-topdown).
---

# pixelai-tilesets

## Start here: one sentence
```sh
pixelai tileset "hierba y agua" -o lake/            # border tiles for a game: PNG, Tiled .tsx, Godot .tres, preview
pixelai tileset "arena y mar" -o shore/ --animate   # 8-frame water; --tile-size 16|24|32, --seed, --color grass=#c9a24a
pixelai new "bosque nevado" -o snow/                # a finished scene: playa, pradera, bosque, pantano, pueblo; add nevado or otoño
pixelai new "camino de piedra" -o floor/            # one seamless ground
pixelai new "fondo de combate remolino azul" -o bg/ # battle background in one color: flow, swirl or rays
pixelai landscape "fondo de combate en el bosque" -o duel/ # a real place from the side, in planes for parallax
```
Cells are 16x16, props 16x16 and trees 32x32: never larger. For a bigger scene add cells and props.
Then open the preview or the review sheet. To design your own map, edit the letters in `ops[0].rows` of a scene
(`pixelai guide --op terrain`) and place `scenery` props back to front (`pixelai guide --op scenery`).
Technique, design rules and Godot steps: [docs/terrain.md](../../docs/terrain.md). Use the older `autotile` and `tilemap` ops
below for isometric maps, for maps made of your own tile drawings, and to edit existing specs.

## Aesthetic Standard & CLI (Self-Contained)
- **Tilesets Usually Use Pure Lineless (`--lineless` or `"style": "lineless"`):** Ground tiles and autotile atlases tile seamlessly without external 1px black borders! Use `"style": "ext_outline"` only for standalone isolated props/islands.
- **Render CLI:** `python -m pixelai render - -o tileset.png --lineless`

## Art direction checklist
Use the following design choices to interpret the brief. Use sensible defaults for choices the user leaves open so a single prompt can produce a first asset. Ask one plain-language question only if a missing choice would make the result unusable.
1. **Vista del juego:** ¿Vista desde arriba (top-down clásico) o en ángulo isométrico tipo rombo?
2. **Qué necesitas:** ¿Un set completo de bordes para unir agua/tierra con pasto automáticamente, un par de suelos repetibles, o un mapa de ejemplo ya armado?
3. **Terrenos y bordes:** ¿Qué materiales se conectan (ej. agua con pasto, camino de tierra sobre pasto, adoquín con musgo) y de qué tamaño son los cuadros del mapa (ej. 16x16 o 32x32)?

## Grass ground
`{"op": "terrain", "ground": "grass", "tile_size": 16}` is a seamless lawn, the same turf as tilesets and maps.
In `greenery`, `"kind": "edge"` is turf that hangs over a dirt or
stone tile, and `"kind": "fade"` runs from light to shade. `pixelai check` writes `tiled.png` to inspect the seams.

## `autotile` & `tilemap` Reference
- **4x4 Wang Bitmask Atlas (16 tiles = `4*tile_size x 4*tile_size`):**
  `{"op": "autotile", "x": 0, "y": 0, "tile_size": 16, "inner": "water", "outer": "grass", "lip": "soil_d", "seed": 42}`
- **Tilemap Composition (`ortho` or `iso`):**
  `{"op": "tilemap", "mode": "ortho|iso", "tile_w": 16, "tile_h": 16, "map": {"G": "grass_tile", "W": "water_tile"}, "rows": ["GGG", "GWG", "GGG"]}`

## JSON Example (64x64 Seamless 16-Tile Water-to-Grass Autotile)
```json
{
  "width": 64,
  "height": 64,
  "palette": "cozy24",
  "style": "lineless",
  "ops": [
    {"op": "autotile", "x": 0, "y": 0, "tile_size": 16, "inner": "water", "outer": "grass", "lip": "soil_d", "seed": 42}
  ]
}
```


## Review tiles in repetition before export

```sh
pixelai tilecheck tileset.png --mode wang16 --tile-size 16 --output review-tiles --focus 8
```

For one repeatable tile, use `--mode repeat` and omit `--tile-size`. Open
`mosaic.png` at 1× first: check distracting repetition, visual weight and
whether clusters continue across joins. See
[Raymond Schlitter's tile-making tutorial](https://www.slynyrd.com/blog/2019/8/27/pixelblog-20-top-down-tiles)
for the reasoning behind checking the assembled pattern instead of isolated tiles.

Then use `seam_focus.png` to inspect local jumps that a mean can hide.
Each pair appears at 1× and 4×; the cyan ticks stay outside the zoomed art.
The two atlas cells are labeled by column and row, starting at zero. In
`seams.json`, `tile_pixel_pair` gives coordinates within each tile, while
`source_trace.peak_points` gives the same positions in the input PNG.
The ranking is a review
queue, not a verdict: a high peak can be intentional, and a low peak cannot
clear repetitive patterns, incompatible terrain shapes, or temporal seams.

If a visible strip gets buried behind isolated highlights, run the same
Wang16 command with `--focus-by span`. It ranks legal pairs by the longest
contiguous run of jumps over the adjacent texture. Amber marks show the
runs outside the artwork. `span_profile.spans` offsets are rows for left/right
joins and columns for top/bottom joins. For each reported span,
`source_trace.span_edge_rect_pairs` gives the two annotated edges in the
input PNG as `[x, y, width, height]` boxes. A wrapped span in repeat
mode has two pairs of boxes, one at each end. Separate ends of a Wang edge do
not count as one run: the next neighbors along that edge may differ.
Check whether the stripe breaks a material or cluster before editing.
Use default peak ranking as well to catch single-pixel errors.

If many legal Wang16 pairs show the same problem, add `--focus-distinct`
to either ranking. It keeps one representative for each pair of matching
two-pixel-deep border strips, including the first inside row or column
on each side. Fully transparent pixels are compared by visibility, not
hidden RGB. Read `same_border_pairs` in `seams.json` to find every grouped
pair and its rectangle in the native comparison sheets. The interiors
may still differ. Check the mosaic for missed shape and pattern changes;
the option does not remove tiles or legal pairs.

To check where **four** Wang16 tiles meet, add `--corner-focus 8`. It
checks all 512 legal 2×2 arrangements regardless of the mosaic seed.
`corner_focus.png` shows 1× on light and dark and 4× with margin marks.
It flags only a fully transparent corner pixel surrounded by eight opaque
pixels, or the reverse. `atlas_pixel` locates the suspect in the input;
`masks` lists the four representative tiles (top-left, top-right,
bottom-left, bottom-right). Inspect before editing: empty results do not
rule out color breaks, intentional translucency or larger holes.

For opaque ground, add `--corner-color` alongside `--corner-focus`.
Cyan ticks show a single opaque pixel that differs strongly from all
eight neighboring pixels, but only when the neighbors are close to
one another in color. An ordinary boundary between strongly different
materials does not meet that condition. `color_evidence` reports the
closest color jump and the largest jump within the ring. An intentional
glint can still be flagged: inspect it at 1× before changing anything.

After editing a corner, run the same review on the new atlas and add
`--corner-against before.png`. Use the same tile order and atlas dimensions.
`corner_changes.png` shows the same arrangement before and after at 1×
and 4×. The JSON compares all detected cases, even when the sheet shows
only the first N: it lists resolved and introduced warnings, plus warnings
that now occur in a different set of arrangements. This compares warning
coverage, not every pixel; still inspect the mosaic for visual regressions.

For a single repeatable tile, add `--center-seams`. Compare
`seam_center.png` at 1× with `seam_center_4x.png`. The original boundaries
now meet inside the tile, without guide marks or filtering. Find the first
column and row after the join in `centered_seams` in `seams.json`. Follow
clusters across the join; if a motif is clipped, repair its wrapped stamp
instead of forcing equal edge colors. Use the mosaic to review repetition
and `--focus` for legal Wang pairs; the centered view is only for repeat
mode.

If several repetitions look like a grid, add `--seam-profile` in repeat
mode. It flags where the join jump is more than four units stronger than
both adjoining interior steps, using premultiplied RGBA. The margin ticks
in `seam_profile.png` run alongside the shifted tile without covering
the artwork. Check the longest span in `seams.json` (original tile
coordinates, including spans that wrap); a single peak and an extended
stripe may have equal strength. For a stripe, revise the band or wrap
the cluster; for an isolated point, first decide whether it belongs to
the motif. This is local contrast evidence, not a pass/fail quality gate.

### Continue a cluster across the tile boundary

For a single repeating tile, define a small low-contrast motif and draw it
once using `{"op":"stamp","def":"sprig","x":22,"y":4,"wrap":"xy"}` on a
24×24 tile. The overflow appears on the opposite edge. Use `"x"` or `"y"`
when only one axis should wrap. Keep the motif unrotated and no larger
than the canvas along each wrapped axis. Do this inside a tile definition
before composing the map. See the
[reproducible grass study](../../samples/tiles-wrap/README.md).

## Mix compatible ground variants

Use varying density and occasional motifs instead of adding random pixel
noise. Start with a single repeatable base and stamp it into alternatives
of the same size. Only edit the interiors. For orthogonal maps:

```json
{"op":"tilemap","mode":"ortho","tile_w":24,"tile_h":24,"map":{"G":"grass"},
 "variants":{"G":["grass_sparse","grass_dense"]},"variant_seed":17,"rows":["GGG","GGG"]}
```

The mapped base is included automatically. PixelBot rejects differing
pixels within two pixels of any boundary and reports the local coordinate.
This preserves the base joins, not the artistic quality of the base:
review the base mosaic and the mixed map at 1×. Do not substitute this
for legal Wang terrain transitions or apply it to overlapping isometric
tiles. See the [reproducible mixed grass study](../../samples/tiles-variants/README.md).

For occasional accents, set relative weights by token and def:
`"variant_weights":{"G":{"grass":4,"grass_sparse":8,"grass_dense":3,"grass_buds":1}}`
(if all four defs participate). Weights are integers from 1 to 1000 and
omitted defs count as 1. The same seed and ratios produce the same map;
this is a preference, not a per-map quota. Check the actual density at 1×,
especially when the map is small. Give the visually quiet tiles most of
the area so that accents and gameplay sprites have room to read.

## Add a loose material transition without a second outline

In a Wang atlas, use `autotile.shore_fragments` for small opaque fragments
on the inner material near the boundary, for example
`"shore_fragments":{"color":"chip","shadow":"chip_shadow","reach":6,"density":65}`.
Keep the mass and lip readable first. Detached 2–3 px clusters thin out
away from the boundary; the outer 2px of each tile stay untouched.
Lower density or reach when you see a stripe rather than a few chips.
Compare a base render and the textured mosaic at 1× using the same
`tilecheck` seed. See the [original slate-bank example](../../samples/orilla-de-pizarra/README.md).
