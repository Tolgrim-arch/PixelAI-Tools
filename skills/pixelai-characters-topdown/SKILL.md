---
name: pixelai-characters-topdown
description: Use when the user asks for people who turn in four directions on a map seen from above - farmers, villagers, merchants, NPCs or the player of an RPG, farming or adventure game - standing, walking, running or using a tool. Not for animals (pixelai-creatures-topdown), heroes and monsters that only face the front or one side (pixelai-characters-enemies), side-scrollers (pixelai-characters-platformer), isometric units (pixelai-characters-iso) or dialogue faces (pixelai-portraits).
---

# People in four directions

Choose the engine by what the game shows:

| The game shows | Use |
| --- | --- |
| Battles, shops, menus, enemies that always face the player | A figure with a design of its own: [characters and enemies](../pixelai-characters-enemies/SKILL.md) |
| A person seen from the front, both sides and the back | `char_rig`, here |

`char_rig` gives four views that match, with plain people. Its good size is 32x32, the maximum; at 16x16 it only changes hair, hat and clothes colors.
The default verdict is **reject**, as for any sprite: [criterion](../../docs/criterion.md).

```sh
pixelai plan "aldeana con delantal" -o villager/   # what makes this person different from the next one
pixelai check villager/spec.json                   # after every edit; open review.png
pixelai judge villager/                            # the still from the front, until it wins
pixelai act villager/spec.json                     # villager/acts/: idle, walk, run and attack in four directions, and film.png
pixelai judge villager/acts/                       # the movement, now and after each change
```

`villager/spec.json` is one person, still and from the front:

```json
{
  "width": 32, "height": 32, "palette": "cozy24", "style": "ext_outline",
  "ops": [
    {"op": "char_rig", "size": 32, "dir": "down", "pose": "idle", "hair": "wheat_d", "hair_style": "ponytail",
     "outfit": "apron", "trim": "cream", "shirt": "water_d", "morphology": {"body_plan": "stocky"}, "shadow": false}
  ]
}
```

- **Two people must differ as black shapes**: `morphology.body_plan` (`stocky`, `slender`, `heavy`...), `hair_style`, `hat`, `outfit`. A new shirt color is the same person.
  All options: `pixelai guide --op char_rig`.
- **The set** has one row for each act and direction, in the order down, left, right, up. `--views down,right,up` leaves out the side that the game mirrors;
  `--acts idle,walk` leaves out what this person never does. `attack` is the swing of a tool.
- **The rhythm** comes with it. Change one frame in `ops[0]`: `"acting": {"poses": {"walk": {"0": {"ms": 160}}}}`. An old man is slower, a child faster.
  Reasons and sources: [characters and motion](../../docs/characters-and-motion.md).
- **Shadow**: the game draws it, so the set has none.

## Look before you deliver

1. In film.png the black shapes of front and back are alike and the side one is narrower. The head has the same height in all of them.
2. Left and right step are two different pictures and the head bobs 1 pixel.
3. The tool never leaves the hand, and the red frame is the strongest shape of its row.
