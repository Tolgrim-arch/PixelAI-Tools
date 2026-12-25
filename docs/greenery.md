# Grass, leaves and trees

![Trees, bushes, a floating island, seamless grass and tufts](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/greenery/sheet.png)

Every blade is a whole stamp that takes one tone from the light where it grows. You choose the plant, its color and a seed;
do not draw blades, dithering or shadows by hand.

## Ask for one

```sh
pixelai new "arbusto rojo" -o bush/ --size 64     # English or Spanish; --size 32 is the default
pixelai check bush/spec.json
```

| Words | You get |
| --- | --- |
| hierba, pasto, grass | Quiet floor of the `terrain` op, the same turf as tilesets and maps; `check` also writes `tiled.png`, the tile repeated 3x3 |
| hojas, follaje, leaves | Seamless tile of leaves |
| borde de hierba, grass edge | Turf hanging over a ledge, transparent below |
| isla de hierba, grass island | Floating island or mound |
| arbusto, seto, bush, hedge | Bush with a ground shadow |
| mata de hierba, grass tuft | Standing blades |
| topiario, topiary | Clipped ball |
| arbol, tree | Trunk and leafy crown, as editable `shaded_parts` |

Color words work on all of them: `"árbol rosa"`, `"orange bush"`.

## Tune it

`pixelai guide --op greenery` lists every field. The ones that matter most:

```json
{"op": "greenery", "kind": "bush", "color": "#76b945", "seed": 4}
```

- `color` is the sunlit color. The engine grows the darker tones and turns them toward blue (or toward warm tones with `"light": "cool"`).
- `seed` grows another plant of the same kind. Make three or four for a set.
- `kind: tile` is a dense weave of tall grass or leaves, for hedge tops and thickets. Under characters use
  `{"op": "terrain", "ground": "grass", "tile_size": 16}`. `calm` (tile only) goes from 0, dense, to 1, open with patches of blades.
- `sway: true` gives a 4-frame wind loop.
- `ramp` sets four or five exact colors, dark to light, when a game has a fixed palette.
- Bushes, islands, balls and tufts fill the canvas and leave room for the outline. Use a 16x16 or 32x32 canvas and omit `w` and `h`: at 64x64 the leaves grow and look like plastic.

## Leaves on anything else

In `shaded_parts` or `form_shade`, `"texture": "leaves"` or `"grass"` covers one part: a tree crown, an ivy wall, a mossy rock, a
turf roof. See [shading](shading.md). `nature_rig` trees and bushes use the same leaves.

## A scene

![Meadow built from one spec](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/greenery/meadow.png)

`samples/greenery/meadow.json` paints 16px turf first and the plants on top. Ground shadows darken the grass under them. The other
specs in `samples/greenery/` are the sprites in the first image.
