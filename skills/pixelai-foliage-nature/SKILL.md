---
name: pixelai-foliage-nature
description: Use when the user asks for trees, bushes, hedges, grass, flowers, mushrooms, reeds, rocks, stumps, logs or crops, as sprites or as props of a map. Not for whole maps or ground tiles (pixelai-tilesets), a fruit or a log as an inventory icon (pixelai-items-icons) or animals (pixelai-creatures-topdown).
---

# Trees, plants and rocks

| The user wants | Run |
| --- | --- |
| A tree or a plant that stands on a map | `pixelai new "pino nevado" -o pine/`. Also tree, palm, willow, dead tree, bush, fern, flowers, reeds, water lily, mushrooms, rock, stump, log, pot |
| A bush, a hedge, a tuft or an islet drawn leaf by leaf | `pixelai new "seto" -o hedge/` ([greenery](../../docs/greenery.md)) |
| A ground of grass or snow | `pixelai new "hierba" -o turf/` |
| Several that go together | One command for each, then `pixelai critique tree.png stump.png hero.png --set world` |

Sizes are fixed: 16x16, and 32x32 for trees. For more presence use three trees that overlap, each with its own `seed`, not a bigger one.
The default verdict is **reject**, as for any sprite: [criterion](../../docs/criterion.md).

```json
{"width": 32, "height": 32, "style": "lineless", "auto_pad": false, "ops": [
  {"op": "scenery", "kind": "tree", "color": "#d98a3a", "build": "round", "seed": 2}]}
```

- `color` is the main one (leaves, stone), `accent` the second one (trunk, petals). `build` of a tree: round, tall, wide or young. `"snow": true` for winter.
- Every wood of a set is one wood: recolor trunks, stumps, fences and bridges together or not at all.
- On a map add `"shadow": "cast"`; alone, the default shadow stays inside the cell. Fields: `pixelai guide --op scenery`, `pixelai guide --op greenery`.

```sh
pixelai check pine/spec.json     # after every edit; open review.png
pixelai judge pine/              # A and B without saying which is new, until it wins
```

## What the user has rejected

1. A stump wider than the trunks of its set, or a trunk as thick as the crown. A trunk of 4 pixels carries a crown of 28.
2. A crown that is one ball, or a ball with noise. It needs three or four unequal masses, light above, and notches that let the background in.
3. A pine that is a triangle. Its boughs come out by steps, uneven, with dark gaps.
4. A rock that is an egg with cracks. Give it flat planes: a light top, a middle front and a dark side.
5. Flowers and fruits as loose dots. Each one is a group of 2 to 4 pixels with one light pixel.

`nature_rig` is the older engine, with a trunk that is too heavy at these sizes. Its cherry tree (`"variant": "sakura"`) and its ore rock are still useful.
