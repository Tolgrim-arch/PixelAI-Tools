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
| hierba, pasto, grass | Seamless tile; `check` also writes `tiled.png`, the tile repeated 3x3 |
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
{"op": "greenery", "kind": "tile", "w": 32, "h": 32, "color": "#66bb3c", "calm": 0.7, "seed": 4}
```

- `color` is the sunlit color. The engine grows the darker tones and turns them toward blue (or toward warm tones with `"light": "cool"`).
- `seed` grows another plant of the same kind. Make three or four for a set.
- `calm` (tile only): 0 is a dense weave, 1 an open lawn with patches of blades. Use 0.5 or more under characters.
- `sway: true` gives a 4-frame wind loop.
- `ramp` sets four or five exact colors, dark to light, when a game has a fixed palette.
- Bushes, islands, balls and tufts fill the canvas and leave room for the outline. Use a 32x32 or 64x64 canvas and omit `w` and `h`.

## Leaves on anything else

In `shaded_parts` or `form_shade`, `"texture": "leaves"` or `"grass"` covers one part: a tree crown, an ivy wall, a mossy rock, a
turf roof. See [shading](shading.md). `nature_rig` trees and bushes use the same leaves.

## A scene

![Meadow built from one spec](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/greenery/meadow.png)

`samples/greenery/meadow.json` puts a calm tile first and the plants on top. Ground shadows darken the grass under them. The other
specs in `samples/greenery/` are the sprites in the first image.
