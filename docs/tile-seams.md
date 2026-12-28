# Seams: tiles that you draw yourself

`pixelai tileset` and the `terrain` op already join without a seam. This page is for tiles drawn by hand, bought or edited.
Judge the assembled pattern, never a tile alone ([Raymond Schlitter explains why](https://www.slynyrd.com/blog/2019/8/27/pixelblog-20-top-down-tiles)).

```sh
pixelai tilecheck tileset.png --mode wang16 --tile-size 16 --output review-tiles --focus 8   # the 16 tiles of a border set
pixelai tilecheck grass.png --mode repeat --output review-grass --center-seams              # one tile that repeats
```

Open `mosaic.png` at 1x first: does a mark repeat, is one tile heavier than the others, do clusters go on across the joins?
Then use the measures. They rank places to look at; they are not a verdict.

| Add | You get | Use it when |
| --- | --- | --- |
| `--focus 8` | `seam_focus.png`: the strongest jumps at 1x and 4x. `source_trace` in `seams.json` gives their pixels in your PNG | Always |
| `--focus-by span` | The longest runs instead of the strongest points | A stripe hides behind loose highlights |
| `--focus-distinct` | One example for each pair of borders; `same_border_pairs` lists the others | Many pairs show one problem |
| `--corner-focus 8` | Holes of one pixel where four tiles meet, in the 512 possible corners | Tiles with transparency |
| `--corner-color` with it | One pixel of another color where four opaque tiles meet | Opaque ground. A glint can be right |
| `--corner-against before.png` | What an edit repaired and what it broke | After you repair a corner |
| `--center-seams` | The join in the middle of the picture, without marks | One tile. Follow each cluster across it |
| `--seam-profile` | Runs where the join jumps more than the texture beside it | One tile whose repetition looks like a grid |

Repair the drawing, not the number: move or continue the cluster that is cut. Two borders forced to one color make a line of their own.

## A cluster that crosses the border

Draw it once as a `def` and stamp it with `"wrap"`. What leaves the tile comes back on the other side ([study](../samples/tiles-wrap/README.md)):

```json
{"op": "stamp", "def": "sprig", "x": 22, "y": 4, "wrap": "xy"}
```

## Several tiles for one ground

A ground is finished when its repetition cannot be found. Copy the quiet tile, change only its inside, and let the map mix them ([study](../samples/tiles-variants/README.md)):

```json
{"op": "tilemap", "mode": "ortho", "tile_w": 24, "tile_h": 24, "map": {"G": "grass"},
 "variants": {"G": ["grass_sparse", "grass_dense"]}, "variant_seed": 17,
 "variant_weights": {"G": {"grass": 4, "grass_sparse": 8, "grass_dense": 3}}, "rows": ["GGG", "GGG"]}
```

The two outer pixels of a variant must equal those of its base; the tool refuses it otherwise and says where. Give the quiet tiles most of the
weight, so that accents and characters have room. This is for square maps, not for borders between grounds or 2:1 diamonds.

## Loose pieces between two materials

`autotile` accepts `"shore_fragments": {"color": "chip", "shadow": "chip_shadow", "reach": 6, "density": 65}`: groups of 2 or 3 pixels that thin out
away from the border. If they make a stripe, lower `density` or `reach` ([example](../samples/orilla-de-pizarra/README.md)).
