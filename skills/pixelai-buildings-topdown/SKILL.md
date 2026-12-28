---
name: pixelai-buildings-topdown
description: Use when the user asks for houses, cottages, cabins, wells, bridges, tents, fences or street lamps that stand on a map seen from above at 3/4, as in farming games and RPGs. Not for buildings on diamond tiles (pixelai-buildings-iso), a whole village (pixelai-tilesets) or the icon of a house (pixelai-items-icons).
---

# Houses and what people build

A building is made of the same 16x16 cells as the map: more tiles on the roof and more stones in the wall, never bigger ones. A door fits a person of 16 pixels.

| The user wants | Run |
| --- | --- |
| A house | `pixelai new "casa para mapa" -o house/`. Also `"cabaña de troncos para mapa"`, `"casa de piedra azul para mapa"`, `"casa nevada para mapa"` |
| What stands around it | `pixelai new "pozo para mapa" -o well/`, `"puente"`, `"carpa"`, `"valla de madera"`, `"farola"`, `"cartel"`, `"bote"` |
| A street or a village | `pixelai new "pueblo al atardecer" -o town/`, then [the skill of maps](../pixelai-tilesets/SKILL.md) |
| All of it in the colors of the game | add `--palette pal/palette.json` |

Say "para mapa": a house alone is an icon. The default verdict is **reject**: [criterion](../../docs/criterion.md).

```json
{"width": 80, "height": 80, "style": "lineless", "auto_pad": false, "ops": [
  {"op": "scenery", "kind": "house", "x": 8, "y": 12, "w": 64, "h": 64, "wall": "stone", "color": "#5b6f9c", "accent": "#ecdcb9", "seed": 3}]}
```

- `w` goes from 48 to 112 and `h` from 48 to 96, in steps of 16. `color` is the roof, `accent` the plaster, `wall` is plaster, logs or stone; the seed moves the door and the chimney.
- **Two houses of one street** differ in width, in roof color and in wall, not only in color. The third one is smaller.
- **At night** the windows light the ground: `"mood": "night"` at the root of the spec.
- `"snow": true` for winter, on every prop of the map or on none.
- The older `building` op draws large smooth walls. The user rejects that look as plastic. Do not sell it.

```sh
pixelai plan "herrería con techo de pizarra" -o smithy/   # what makes this house different from the next one
pixelai check smithy/spec.json                            # after every edit; open review.png
pixelai judge smithy/                                     # A and B without saying which is new, until it wins
```

## Look before you deliver

1. In gray, roof, wall and base are three values. The roof is the biggest one and the calmest.
2. The house says who lives there: a shop has a sign and barrels, a farm has a fence and flowers. Put those props beside the wall, overlapping it.
3. Next to a character of 16 pixels the door is a little taller than they are.
4. A type of building that no recipe draws yet (castle, church, mill) is a map: ground, walls and props in 16x16 cells. Never one big smooth picture.
