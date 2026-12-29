---
name: pixelai-characters-iso
description: Use when the user asks for characters, units, monsters or animals that stand on isometric (2:1 diamond) tiles, as in tactical RPGs, strategy or isometric simulation games, facing diagonals se, sw, ne or nw. Not for square maps seen from above (pixelai-characters-topdown), side-scrollers (pixelai-characters-platformer) or isometric houses (pixelai-buildings-iso).
---

# Isometric units

A unit of a tactics game is seen from the front almost all the time, so spend the work there.
A figure looks a little to the right when you do not name a direction, which is `se`. Do not use `--views right`: that is a strict side.

| Facing | Use |
| --- | --- |
| `se` (front, looking right) | A figure of [characters and enemies](../pixelai-characters-enemies/SKILL.md) with its acts |
| `sw` (front, looking left) | The same frames, mirrored by the game |
| `ne`, `nw` (back) | The same figure from behind, for both: `pixelai act unit/spec.json --views up -o unit/back` |
| Plain people in the four diagonals | `char_rig` with `"perspective": "iso"`, only if the game turns its units around |

```sh
pixelai plan "goblin lancero" -o unit/      # only when no recipe of `pixelai figures` fits
pixelai new "skeleton" -o unit/             # 16x16 for tiles 32 wide; --size 32 for tiles 64 wide
pixelai check unit/spec.json
pixelai act unit/spec.json                  # idle, walk, attack, hurt, defeat... open film.png
pixelai judge unit/acts/                    # now, and again after each change
```

The rhythm and the poses are explained in [characters and motion](../../docs/characters-and-motion.md).

## On the tile

- **The feet go at the center of the diamond**, not on its lower corner: put the point `feet` of `sheet.json` 2 or 3 pixels under the center.
- **One unit, one tile.** The body may rise over the tile behind. The feet stay inside the diamond, or nobody knows where the unit is.
- **No painted shadow** if the game highlights tiles: a shadow under the feet hides the color of the selection.
- **Judge it on the board**: four units of both sides on grass and on stone, at 1x. Team colors go on the biggest part of the body, not on a detail.

Only for units that turn around, with the same plain people in all four diagonals: write one `char_rig` and run `pixelai act` on it.

```json
{
  "width": 32, "height": 32, "palette": "cozy24", "style": "ext_outline",
  "ops": [
    {"op": "char_rig", "size": 32, "perspective": "iso", "dir": "se", "pose": "idle", "shirt": "water_d", "hair": "soil_d", "shadow": false}
  ]
}
```
