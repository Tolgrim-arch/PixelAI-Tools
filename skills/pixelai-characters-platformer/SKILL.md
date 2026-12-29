---
name: pixelai-characters-platformer
description: Use when the user asks for characters or enemies of a side-scroller, platformer, metroidvania, run-and-gun or beat 'em up, facing left or right, with run, jump, fall, landing, attack, hurt or death frames. Not for maps seen from above (pixelai-characters-topdown) or isometric ones (pixelai-characters-iso).
---

# Side-scroller characters

They are the figures of [characters and enemies](../pixelai-characters-enemies/SKILL.md): they look to the right and the game mirrors them.
Read that skill first, and [characters and motion](../../docs/characters-and-motion.md) for the times.

```sh
pixelai plan "explorer with a pickaxe" -o hero/    # only when no recipe of `pixelai figures` fits
pixelai new "knight" -o hero/                      # 16x16; --size 32 is the maximum
pixelai check hero/spec.json
pixelai act hero/spec.json                         # idle, walk, run, jump, attack, hurt, defeat; open film.png
pixelai judge hero/acts/                           # now, and again after each change
```

## What a side-scroller needs

- **The jump is five poses, not a loop**: 0 crouch, 1 rise, 2 top, 3 fall, 4 landing. The game picks 1, 2 or 3 by the vertical speed, and shows 4 for 90 ms when it lands.
  The frames stay in place, because the game moves the character.
- **The first frame answers the button.** An attack starts with its wind-up at once and hits at 160 ms. If the player waits longer, shorten `poses.attack.0.ms`, do not remove the pose.
- **Damage happens on `hit_frame`** of `sheet.json`. Freeze both fighters there for 50 to 100 ms.
- **The ground is the last row** of the cell and there is no painted shadow, so nothing floats in the air.
- **Read it in motion on the real background.** `pixelai landscape "bosque" -o wood/` gives one. The character must have the strongest contrast of the screen.
- Feet slide when the speed of the game is wrong: in one cycle the character advances twice the distance between its feet in frame 0.

## Strict profile

A figure looks a little to the right, so that the player sees its face. For a game where everybody is seen exactly from the side:

```sh
pixelai act hero/spec.json --views right -o hero/side     # every act in profile; the game mirrors it
```

A recipe has its side drawn. For somebody you drew it is a guess, and you correct it: [characters in four directions](../../docs/characters-in-four-directions.md).

A plain person in profile with changeable clothes comes from `char_rig` with `"perspective": "platformer"`, `"dir": "right"`, `"shadow": false` and
`"pose"`: idle, walk, run, jump, fall or attack (`pixelai guide --op char_rig`). It has no design of its own: use it for extras, never for the hero.
For a body with its own proportions made of separate pieces see the [articulated rig](../pixelai-articulated-rig/SKILL.md).
