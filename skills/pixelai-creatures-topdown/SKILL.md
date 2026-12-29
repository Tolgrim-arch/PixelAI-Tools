---
name: pixelai-creatures-topdown
description: Use when the user asks for farm animals or pets seen from above in four directions - chicken, cow, pig, sheep, duck, rabbit - standing, walking, eating, sleeping or in a mood, one sprite or a whole pack, for farming or cozy games. Also when they ask for another animal of that kind. Not for monsters (pixelai-characters-enemies), people (pixelai-characters-topdown) or dialogue faces (pixelai-portraits).
---

# Farm animals

Six species are ready, in four directions:

| Species | Coats |
| --- | --- |
| `chicken` | `white`, `brown`, `golden`, `dark` |
| `duck` | `white`, `mallard`, `golden` |
| `rabbit` | `white`, `brown`, `gray`, `golden` |
| `cow` | `holstein`, `brown`, `cream`, `dark` |
| `pig` | `pink`, `spotted`, `boar`, `golden` |
| `sheep` | `white`, `cream`, `black`, `golden` |

```sh
pixelai new "vaca marrón pastando hacia la derecha" -o cow/       # one act, one or all directions
pixelai act "gallina" -o hen/                                     # idle, walk, run, eat and sleep: one sheet, Godot frames, film.png
pixelai act hen/spec.json --acts happy,angry,sad,surprised,sick   # moods, with their balloon
pixelai check cow/spec.json                                       # after every edit
pixelai pack rabbit -o rabbit-pack/ --variant brown,gray --sheets # everything in separate files, with a showcase for the shop
```

- **What the map already draws, the sprite leaves out**: `"ground_prop": "none"` (no grass under the beak), `"nest_prop": false`, `"emotes": false` (no balloon), `"shadow": false`.
- **The pace is part of the species**: a hen moves in short jerks and a cow takes its time ([why times are uneven](../../docs/characters-and-motion.md)). Change one frame in `ops[0]`: `"acting": {"poses": {"eat": {"2": {"ms": 300}}}}`.
- A flock needs three coats, not three sizes. Start each animal at another frame, or the farm breathes in unison.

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
For four directions run `pixelai act fox/spec.json --views all`: it guesses the side and the back, and you correct them ([characters in four directions](../../docs/characters-in-four-directions.md)).
From the side an animal is its snout, one ear, one eye and the tail behind.
