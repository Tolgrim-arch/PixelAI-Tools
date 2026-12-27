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
pixelai check villager/spec.json                   # after every edit; open review.png and film.png
pixelai judge villager/                            # one direction until it wins; then copy it to the others
```

`villager/spec.json`, one direction and one pose per file:

```json
{
  "width": 32, "height": 32, "palette": "cozy24", "style": "ext_outline",
  "frame_count": 4, "durations_ms": [130, 130, 130, 130],
  "ops": [
    {"op": "char_rig", "size": 32, "dir": "down", "pose": "walk", "hair": "wheat_d", "hair_style": "ponytail",
     "outfit": "apron", "trim": "cream", "shirt": "water_d", "morphology": {"body_plan": "stocky"}, "shadow": false}
  ]
}
```

- **Directions**: copy the approved file and change only `dir`: `down`, `right`, `up`, `left`. Never change colors or body between them.
- **Poses**: `idle`, `walk`, `run`, `work` (a tool swing). Four frames each, and the times make the acting:
  idle `[420, 110, 320, 110]`, walk `[130, 130, 130, 130]`, run `[80, 90, 80, 90]`, work `[120, 40, 130, 80]`. See [characters and motion](../../docs/characters-and-motion.md).
- **Two people must differ as black shapes**: `morphology.body_plan` (`stocky`, `slender`, `heavy`...), `hair_style`, `hat`, `outfit`. A new shirt color is the same person.
  All options: `pixelai guide --op char_rig`.
- **Shadow**: `false` when the game draws it. If you keep it, every frame has it.

## Look before you deliver

1. The black shapes of front and back are alike, but the side one is narrower. The head has the same height in all four.
2. In the film, left and right step are two different pictures and the head bobs 1 pixel.
3. The tool never leaves the hand, and in `work` the third frame is the strongest shape.
4. `left` really looks to the left in every pose.
