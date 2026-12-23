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

| Surface | `form` | `finish` |
| --- | --- | --- |
| Body, head, fruit, cloth bundle, leaf mass | `round` | `matte`, or `gloss` if wet or polished |
| Trunk, limb, handle, pot, fuselage | `cylinder` | `matte` or `satin`; `metal` for steel |
| Blade | `ridge` | `metal` |
| Wall, door, crate, plate | `bevel` | `satin` |
| Eyes, lettering, flames, emblems | `flat` with `"cast": false` | |

## Getting a good result

- One part per volume: head, torso, each arm, each wing. A single blob gets a single light.
- Paint from back to front. Contact shadows separate the parts, so no dark lines are needed.
- Choose mid-tone colors. Near-black or near-white leaves no room for shadow or light.
- Leave about half of the big part free of details, so its form can be read.
- Look at 1x first. If the subject is unclear, change the silhouette, not the shading.
