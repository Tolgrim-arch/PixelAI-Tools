# Characters in four directions

Read this when a character turns around on a map seen from above: RPG, farm, adventure, action seen from a tilted camera.
How it stands, walks and attacks is in [characters and motion](characters-and-motion.md). This page is about being the same character from every side.

```sh
pixelai new "caballero en cuatro direcciones" -o hero/       # idle and walk to every side: walk_down, walk_left, walk_right, walk_up
pixelai act hero/spec.json --acts all                        # run, jump, attack, hurt and defeat too
pixelai act goblin/spec.json --views all                     # a figure you already have, every act to every side
pixelai act goblin/spec.json --views down,right,up           # three, when the game mirrors the right one
pixelai new "mago de espaldas" -o back/                      # one still from behind; also "facing left", "de frente", "de perfil"
pixelai judge hero/                                          # both versions, blind, before and after an edit
```

The words may be in Spanish or English, with or without an act: `"knight walking up"`, `"esqueleto atacando hacia abajo"`, `"top-down slime"`.
Every recipe of `pixelai figures` has its back drawn. Someone you drew gets a first guess of it, and `act` says so.

## Look at the board first

A set in four directions has too many frames for one picture, so `act`, `check` and `judge` write a **board** in `film.png`: a row for each act,
a column for each direction, and the same moment in all of them. Beside it, `film-down.png`, `film-right.png` and `film-up.png` have every frame with its time.

1. At 1x, say where each one looks. If you hesitate between two columns, their black shapes are too alike.
2. It is one character: as tall in every column, with the same colors and the same mass.
3. The weapon is always in the same hand. From behind it is on the other side of the picture.
4. The light comes from the upper left in every column, the left one too.
5. The blow goes where the character looks, and it is as clear from behind as from the side.

## What the artists say

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| "Our first goal is to create a character facing in 3 directions of the screen; up, down, and to the side", and "the side facing version can simply be reflected for right and left movement" | [Raymond Schlitter](https://www.slynyrd.com/blog/2019/10/21/pixelblog-22-top-down-character-sprites), Slynyrd | Two drawings to make, front and back. The tool turns the front to each side |
| A mirrored frame has its light on the wrong side: "This is obviously not good, so we just fix the shading up so it's coming from the same side" | [Tsugumo](https://web.cs.wpi.edu/~claypool/courses/frontiers-06/samples/pixel-artist/chapter8.htm), So You Want To Be A Pixel Artist? | `left` is lit again, not mirrored. Leave it out only to save memory |
| A highlight on the hair "looks odd if it stays in the same place in every orientation" | [Raymond Schlitter](https://slynyrd.com/blog/2025/3/24/pixelblog-55-top-down-character-animation) | Light the back as a shape of its own. Do not erase the face and call it a back |
| "The core expression of the motion comes from the bob of the head" | the same | Toward the viewer and away the legs hardly show. If the head does not go up and down, nobody walks |
| "The weapon always remains in the same hand", and the poses stay "consistent across all angles" | [Raymond Schlitter](https://www.slynyrd.com/blog/2025/5/23/pixelblog-56-top-down-character-attack-animation) | The same act, beat by beat, with the same times. Only the way it points changes |
| The blows vary "to keep the hitbox of the attack relatively balanced across all directions" | the same | Toward the viewer the blade passes in front of the feet, so it reaches as far as to the side |
| From above "the upper body parts overlap the lower ones, and everything is foreshortened" | [eishiya](https://pixeljoint.com/forum/printer_friendly_posts.asp?TID=26380), Pixel Joint | The head covers the neck and the chest covers the belt, from the front and from behind |
| On a 16x16 sprite, "all directions have only 3 unique frames, as one position is repeated in the cycle" | [Raymond Schlitter](https://www.slynyrd.com/blog/2026/11/27/pixelblog-65-gameboy-color-adventure) | Four frames are plenty at 16px |

## Draw a back that reads

A back is not a front without eyes. These are the mistakes we made with our own fifteen, seen at 1x:

- **Say what it is with one mark in the middle**: a braid, a hood, a spine, a cape, a shell, a ridge. A round creature without one looks like a ball, or like its own face asleep.
- **Hair ends in a straight cut with uneven strands.** One light point in the middle reads as a beard. Equal lines at equal distances read as a barrel.
- **No loose dark pixels on a plain head.** Two of them are eyes.
- **Two things of one color never touch.** Leave a row of another material between a plume and a cape, or make the nearest one a tone lighter: a tail in front of its own fur.
- **A band is straight and has a knot or its ends hanging.** In the shape of a V it reads as underwear.
- **What was behind is now in front**: cape, wings, tail, quiver, and the hair over the collar. What the hands hold is half hidden by the body.
- **Buckle, beard, white belly and necklace are gone.** A belt, a scarf and a collar go around.

## Correct the drawing

The guess is written in the spec. Change it there: the next `act` keeps what you wrote.

- **At 16px** `ops[0].back` has `rows` and `joints` like the front, **as they are seen from behind**: the weapon is on the left. It may add letters in its own `map`.
- **At 32px** a part with `"side": "back"` is only seen from behind, with `"front"` only from the front and the sides, and without it always. Write its coordinates as if you looked through the
  body from the front, so a sword stays at the same `x`. The face (`E`, `M`, `F`) never shows from behind.
- **A pose for one direction**: `"acting": {"poses": {"attack_up": {"0": {"hips": [0, 2]}}}}`. The shared scores of a direction are `"biped/slash@up"` in `library/acts/`.

`--views` also reads what is in the spec: after `"views": ["down", "right", "up"]` in `ops[0]` you only need `pixelai act hero/spec.json`.

## In the game

- **`feet`, in `sheet.json`, is the pixel of the cell where the character stands.** Put that pixel on its position in the map. Under it there are free rows, because a blow toward the viewer passes in front of the feet.
  In a pack of `pixelai release` it is also the `pivot` of every frame, which Phaser takes as the origin of the sprite.
- All directions of an act have the same number of frames and the same times, except where a blow needs its own. Changing direction in the middle of a step keeps the frame.
- `defeat` only exists as `defeat_down`: turn the character to the viewer when it falls.
- Draw first what is higher on the map, by the row of the feet, so characters pass behind and in front of each other.

## Limits

- Four directions, not eight. For the diagonals use the side, as most games of 16px do.
- People without a design of their own (villagers, farmers) and farm animals turn around too, with their own engines: [people](../skills/pixelai-characters-topdown/SKILL.md), [animals](../skills/pixelai-creatures-topdown/SKILL.md).
- `critique` measures each direction. It cannot tell whether a back looks like the back of that character: only the board can.
