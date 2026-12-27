---
name: pixelai-creatures-topdown
description: Use when the user asks for farm animals or pets seen from above in four directions - chicken, cow, pig, sheep, duck, rabbit - standing, walking, eating, sleeping or reacting, one sprite or a whole pack, for farming or cozy games. Also when they ask for another animal of that kind. Not for monsters (pixelai-characters-enemies), people (pixelai-characters-topdown) or dialogue faces (pixelai-portraits).
---

# Farm animals

Six species are ready, with four directions and thirteen acts each:

| Species | Cell | Variants |
| --- | --- | --- |
| `chicken` | 24 | `white`, `brown`, `golden`, `dark` |
| `duck` | 24 | `white`, `mallard`, `golden` |
| `rabbit` | 24 | `white`, `brown`, `gray`, `golden` |
| `cow` | 32 | `holstein`, `brown`, `cream`, `dark` |
| `pig` | 32 | `pink`, `spotted`, `boar`, `golden` |
| `sheep` | 32 | `white`, `cream`, `black`, `golden` |

```sh
pixelai new "gallina picoteando" -o hen/                          # one animal, one act
pixelai check hen/spec.json                                       # after every edit; open review.png and film.png
pixelai pack rabbit -o rabbit-pack/ --variant brown,gray --sheets # every act and direction, sheets with JSON and the showcase
```

```json
{
  "width": 24, "height": 24, "palette": "cozy24", "style": "ext_outline",
  "frame_count": 4, "durations_ms": [420, 110, 320, 110],
  "ops": [
    {"op": "animal_rig", "species": "duck", "variant": "mallard", "dir": "right", "pose": "idle", "shadow": false}
  ]
}
```

- **Poses**: `idle`, `walk`, `run`, `peck` or `graze` (6 frames), `nest`, `lie`, `sleep`, `surprised`, `happy`, `sad`, `angry`, `sick`.
- **What the map already draws, the sprite leaves out**: `shadow: false`, `ground_prop: "none"` (no grass under the beak), `nest_prop: false`, `emotes: false` (no balloon).
- **Times make the animal**: a hen moves in short jerks, a cow takes twice as long. Start from the [rhythm table](../../docs/characters-and-motion.md) and change `durations_ms`.

## Another animal

An unknown name is an error: never deliver a chicken as a turkey. Draw it as your own figure, then animate it:

```sh
pixelai plan "zorro" -o fox/             # what changes the outline: ears, tail, back
pixelai new "zorro" -o fox/
pixelai check fox/spec.json
pixelai judge fox/                       # until the still drawing wins
pixelai act fox/spec.json --acts idle,walk,run
```

The [technique for figures](../../docs/faces-and-figures.md) explains the rows. An animal reads by its outline: ears, tail, neck and the line of the back come before any fur.
For four directions draw three figures (front, side, back) with the same height and colors; the game mirrors the side.
