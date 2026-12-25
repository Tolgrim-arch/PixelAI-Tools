# Shading any subject

The engine lights characters, creatures, plants, vehicles and objects the same
way. You supply silhouettes and mid-tone colors. Do not place shadows or
highlights by hand.

![Subjects shaded by the engine](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/shading/sheet.png)

## Two ways in

| You have | Use |
| --- | --- |
| A new subject | `pixelai new "frost wizard" -o wizard/`, then fill `ops[0].parts` (`pixelai guide --op shaded_parts`) |
| A drawing in flat colors made with `rect`, `circle`, `polygon`, `grid`... | Add `{"op": "form_shade"}` to `post` (`pixelai guide --op form_shade`) |

A complete spec with parts:

```json
{
  "width": 32,
  "height": 32,
  "fresh": true,
  "palette": "cozy24",
  "style": "ext_outline",
  "outline": "neutral",
  "auto_pad": false,
  "ops": [
    {
      "op": "shaded_parts",
      "size": 32,
      "angle": 0,
      "light": "warm",
      "colors": {
        "b": "#5fae4b",
        "k": "#1f2430",
        "w": "#f4f1e0"
      },
      "parts": [
        {"shape": "polygon", "points": [[4, 27], [3, 20], [7, 12], [16, 6], [25, 12], [29, 20], [28, 27], [22, 29], [10, 29]], "color": "b", "smooth": true, "finish": "gloss", "id": "b"},
        {"shape": "ellipse", "cx": 12, "cy": 19, "rx": 2, "ry": 2.6, "color": "k", "form": "flat", "cast": false},
        {"shape": "ellipse", "cx": 21, "cy": 19, "rx": 2, "ry": 2.6, "color": "k", "form": "flat", "cast": false},
        {"shape": "rect", "x": 11, "y": 17, "w": 1, "h": 1, "color": "w", "form": "flat", "cast": false},
        {"shape": "rect", "x": 20, "y": 17, "w": 1, "h": 1, "color": "w", "form": "flat", "cast": false},
        {"shape": "stroke", "points": [[14, 24], [16.5, 25], [19, 24]], "width": 1, "color": "k", "form": "flat", "cast": false}
      ]
    }
  ]
}
```

## Choosing form and finish

For wood, metal, glass, stone, leather, cloth, food and similar surfaces set `material` instead of
`finish`: see [materials](materials.md). `finish` is for skin and for anything without a material.

| Surface | `form` | `finish` |
| --- | --- | --- |
| Body, head, fruit, cloth bundle, leaf mass | `round` | `matte`, or `gloss` if wet or polished |
| Trunk, limb, handle, pot, fuselage | `cylinder` | `matte` or `satin`; `metal` for steel |
| Blade | `ridge` | `metal` |
| Wall, door, crate, plate | `bevel` | `satin` |
| Eyes, lettering, flames, emblems | `flat` with `"cast": false` | |

For books, crates, ingots, anvils and anything else with corners use `"shape": "prism"`: draw the front
face, set `depth`, and the engine makes the three lit planes ([art direction](art-direction.md#pick-the-construction)).

## Textures

Add `"texture"` to a part, or to a color in `form_shade`:

```json
{"shape": "rect", "x": 6, "y": 16, "w": 20, "h": 14, "color": "#c9a77c", "form": "bevel", "texture": "stone"}
{"op": "form_shade", "colors": {"#b0503f": {"texture": "shingles"}}}
```

![Textured subjects](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/textures/sheet.png)

![Every texture on a round, bevel and cylinder form](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/textures/materials.png)

| `texture` | Use it for | Best `form` |
| --- | --- | --- |
| `brick`, `stone` | Walls, towers, wells, chimneys | `bevel` when flat, `cylinder` when round |
| `planks` | Doors, crates, floors, carts | `bevel` |
| `shingles` | Roofs | `round` with `matte` |
| `weave` | Baskets, wicker, straw hats | `round` with `matte` |
| `bark` | Trunks, logs, stumps | `cylinder` |
| `scales` | Fish, dragons, snakes | `round` |
| `fur` | Animals, beards, thatch | `round` with `matte` |
| `leaves` | Tree crowns, bushes, ivy walls | `round`; `bevel` for a wall |
| `grass` | Moss, turf roofs, mounds | `round`; `cylinder` for a ledge |

- To tune one, use `{"kind": "stone", "scale": 1.5, "angle": 0, "seed": 3}`. `scale` (0.5 to 4) sizes the blocks and `seed` gives another layout.
- On a `cylinder` the texture follows the axis, so a fallen log needs no angle. On other forms `planks` and `bark` run upright: use `"angle": 90` for level boards.
- Blocks shrink toward the rim of `round` and `cylinder` parts. Choose the form that matches the volume: `cylinder` for a round tower, `bevel` for a flat wall.
- Texture every large part made of one of these materials. A plain stone wall or coat looks like plastic. Keep faces, trims and small props plain, so the eye can rest.
- `shingles` and `fur` break the edge of the silhouette. `leaves` and `grass` are woven from whole blades, spill a pixel past the part and
  use five tones; their `color` is the sunlit one. For a whole plant or a tile use [greenery](greenery.md).
- The engine draws only part of the blocks at 32px, so the surface reads without noise.
- Under 24px the texture is ignored, because it would only add noise.
- Complete subjects to copy: `pixelai new "house" -o house/ --size 32`. Also `tower`, `well`, `dragon`, `barrel`, `basket`, `bear` and `log`.

## Getting a good result

- Draw at 16x16, or 32x32 at most, and fill the canvas. Do not scale a finished sprite.
- At 16x16 keep three to five parts and two materials. Drop a part before you shrink it under 2px.
- Pick saturated mid tones, such as `#c94f3a` for a roof or `#b0683a` for wood. Dull colors give a dull sprite.
- Give each subject the details that name it: eaves, window frames, hoops, a mushroom on a log. A bare box with a texture still looks unfinished.
- Mark details under one unit, such as doorknobs, with `"detail": true` to drop them at 16px.
- One part per volume: head, torso, each arm, each wing. A single blob gets a single light.
- Paint from back to front. Contact shadows separate the parts, so no dark lines are needed.
- Choose mid-tone colors. Near-black or near-white leaves no room for shadow or light.
- Leave about half of the big part free of details, so its form can be read.
- Look at 1x first. If the subject is unclear, change the silhouette, not the shading.
