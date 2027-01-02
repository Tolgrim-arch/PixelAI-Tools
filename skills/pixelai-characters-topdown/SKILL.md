---
name: pixelai-characters-topdown
description: Use when the user asks for people or characters who turn in four directions on a map seen from above - farmers, villagers, merchants, NPCs, the player or the enemies of an RPG, farming or adventure game - standing, walking, running, fighting or using a tool. Not for animals (pixelai-creatures-topdown), heroes and monsters seen from one side (pixelai-characters-enemies), side-scrollers (pixelai-characters-platformer), isometric units (pixelai-characters-iso) or dialogue faces (pixelai-portraits).
---

# People in four directions

Choose the engine by what the game shows:

| The game shows | Use |
| --- | --- |
| A hero, an enemy or a monster with a design of its own, to every side | A figure: `pixelai act "caballero" -o hero/ --views all`. Read [characters in four directions](../../docs/characters-in-four-directions.md) |
| Many plain people with other clothes and hair | `char_rig`, below |
| Battles, shops, menus, enemies that always face the player | A figure from one side: [characters and enemies](../pixelai-characters-enemies/SKILL.md) |

The default verdict is **reject**, as for any sprite: [criterion](../../docs/criterion.md).

## A hero or an enemy

```sh
pixelai new "caballero en cuatro direcciones" -o hero/   # idle and walk; a recipe of `pixelai figures`, 16x16 or --size 32
pixelai act hero/spec.json --acts all                    # the rest of its acts to the same sides
pixelai judge hero/                                      # the board of film.png: one character from four sides?
```

For somebody without a recipe:

1. Look at how ours turn: `pixelai figures -o cast.png --views all`.
2. Draw the front until it wins ([characters and enemies](../pixelai-characters-enemies/SKILL.md)).
3. `pixelai act goblin/spec.json --views all` guesses the side and the back and writes them in `goblin/acts/spec.json`. Correct them there: a guess is a start.
   The side has **one eye with skin before the outline, something that breaks the outline in front, the near arm over the chest and what hangs behind**.
   The back has **one mark in the middle that says who it is**.
4. Compare the columns of film.png: as tall in all of them, and you can say where each one looks in black.

## Plain people

`char_rig` gives four views that match. Its good size is 32x32, the maximum; at 16x16 it only changes hair, hat and clothes colors.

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
