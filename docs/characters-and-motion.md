# Characters and motion: poses, acts and how to judge them

Read this before you draw or move a character, a creature or an enemy. How each op draws a body or a face is in [faces and figures](faces-and-figures.md),
and how it turns around on a map seen from above in [characters in four directions](characters-in-four-directions.md).
The rules come from artists who explain their own work. Take the technique, never their characters: our art is sold.

![Fifteen characters and creatures of 16 pixels that breathe, walk, attack, get hurt and fall](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/acting/cast.gif)

```sh
pixelai new "caballero azul" -o hero/              # the figure, standing
pixelai act hero/spec.json                         # hero/acts/: idle, walk, run, jump, attack, hurt, defeat; --views all for a map seen from above
pixelai new "caballero atacando" -o blow/          # only that act
pixelai act --list                                 # what each act teaches, and every field of a pose
pixelai judge hero/acts/                           # once before and once after an edit: both versions, blind, only the acts that changed
pixelai figures -o cast.gif                        # the whole cast moving together; with --views all they turn around
```

`act` writes one row for each act in `sheet.png`, the rects, times and frame of the blow in `sheet.json` and `sheet.tres`, a GIF for each act and
**`film.png`: every frame in order with its milliseconds, the blow in red and its black shapes below.** `check` writes the same film for any animation.
A GIF tells you nothing, because you only see its first picture. **Open the film.**

![The film of a knight: idle, walk and attack, with times and black shapes](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/acting/film.png)

## Decide in this order

1. **Who it is, in black.** Two or three big shapes and one that sticks out. Fill it at 1x: if you cannot name it, no color will help.
2. **How it stands when nothing happens.** The stance is the character: behind the shield, leaning on the staff, claws open. Never a post with arms.
3. **The three poses of its attack**: resting, wind-up and blow. They must be three different black shapes. Draw nothing in between until they are.
4. **The times.** Hold the strong poses and rush what joins them. Changing a time costs nothing, so try it before you add a frame.
5. **What arrives late.** Cape, plume, ears and tail follow the body one frame after.
6. **Stop.** At 16px one pixel is a sixteenth of the body. If a part does not need to move, it stays.

## The still figure

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| At 16x16 each mark does the work of two. A moustache "saves pixels" because then "you don't have to draw a mouth"; a hat, because "you can't fully draw hair" | [Shigeru Miyamoto](https://iwataasks.nintendo.com/interviews/wii/nsmb/0/1), Super Mario | Look for the one mark that explains two things: a visor is helmet and eyes, a beard is face and age |
| "It would be best to make his arms and his body different colors", and white gloves "make his movements easier to spot" | Shigeru Miyamoto | The hand is the lightest or the most colorful pixel near the body. A blow that starts with an invisible hand is not seen |
| "The head usually takes up a third to half of the total sprite", and the smaller the sprite, the more abstract the proportions | [Raymond Schlitter](https://www.slynyrd.com/blog/2019/10/21/pixelblog-22-top-down-character-sprites), Slynyrd | Half of the height at 16px with its hat, 40 to 50% at 32px. A giant has a small head: a quarter in the golem |
| "The face is the most important part of a character sprite". Go further with the distance between your light and dark colors | [Daniel Burke and Ben Chandler](https://www.moddb.com/games/innkeep/tutorials/eight-ways-to-improve-your-pixel-art-characters), Innkeep | The strongest contrast of the figure is at the eyes. Check the gray view of `judge` |
| People do not stand like poles: one leg straight and the front one at an angle. Then "strike a pose" | Daniel Burke and Ben Chandler | `acting.stance`, and rows that are not a mirror of themselves |
| "The Idle pose is carefully chosen to impart the most thematic info possible": a hand on the hip says confident | [Yacht Club Games](https://old.yachtclubgames.com/2020/03/creating-a-shovel-knight-character-sprite), Shovel Knight | `gesture` in the plan is a verb of this character, not "standing" |
| "All the poses I draw are done only with reference to the character I'm thinking about at that time" | [Kazuko Shibuya](https://shmuplations.com/kazukoshibuya/), Final Fantasy | Two figures of a cast never share a stance. Compare them in `cast.gif` |
| "Moving a character's eye up or down one pixel can completely change their personality" | [Billy Basso](https://gamedeveloper.com/art/creature-feature-the-surreal-pixel-art-and-animation-of-animal-well), Animal Well | Try the eyes in three places before you touch anything else. `look` slides the face |
| Start with a few big clusters that carry the light. "Avoid too many small scattered clusters"; push detail "just far enough until the mind can fill in the rest" | [Raymond Schlitter](https://www.slynyrd.com/blog/2025/7/28/pixelblog-57-knights-monsters-amp-castles) | Three tones for each material and one crisp shadow. In motion, every loose pixel is a flicker |

## Rhythm

| Act | 16px, in milliseconds | 32px | Remember |
| --- | --- | --- | --- |
| Idle | 420, 110, 320, 110 | 6 frames, 980 in all | Two long holds and two quick passages. Equal times look like a machine |
| Walk | 4 of 130 | 8 of 90 | Low when the feet are apart, high when they pass. The far leg is darker |
| Run | 80, 90, 80, 90 | 6 of 70 to 80 | Lean first, then the stride. Shorter times, not more frames |
| Jump | 70, 120, 120, 120, 90 | the same | Crouch, rise, top, fall, landing. The game moves the character and picks the pose |
| Sword, claw | wind-up 120, smear 40, **blow 130**, 80, 70 | the same | The first frame answers the button at once. The blow lands 160 ms later |
| Lunge, throw, thrust | 140 to 160, 40 to 50, **120 to 140**, 80, 70 | the same | The whole body goes, not just the arm |
| Hammer, spell | 240 to 260, 50, **160 to 240**, 90 to 110, 70 to 80 | the same | Weight is time: longer before, and much longer on the ground |
| Hurt | 80, 130, 80 | the same | The first frame is the strongest. The head follows the hips |
| Defeat | 110, 170, 60, 90, 60, 700 | the same | Recoil, knees, fall, one bounce, rest. Another shape than every other pose |

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| "The most important thing is to have really strong and extreme key frames". Mind the empty space around them | [Paul Robertson and Jonathan Kim](https://gamedeveloper.com/art/5-tips-for-making-great-animations-for-2d-games), Scott Pilgrim, Mercenary Kings | Exaggerate the pose until it looks wrong as a still. `timid_blow` measures it |
| With fast characters "silhouette is your main tool". "Having even a frame of anticipation will make your move much better in terms of readability" | [Mariel Cartwright](https://80.lv/articles/tips-on-making-fluid-and-powerful-animations), Skullgirls | One frame that goes the opposite way first: `no_windup` |
| "Half-way inbetweens won't suit". Most of his in-betweens copy the pose before or the one after, and a big smear shows the path of the sword | [Barney Cumming](https://gamedeveloper.com/design/game-design-deep-dive-creating-the-striking-pixel-art-of-i-crawl-i-), Crawl | An in-between is the next pose, one pixel early. Never the average of two |
| "Usually a single smear frame can get the job done". Too much anticipation feels like a late button | [Raymond Schlitter](https://slynyrd.com/blog/2018/9/8/pixelblog-9-melee-attacks) | `arc`, `claws` or `streak` for one frame of 40 to 50 ms; `slow_windup` |
| The same blow with three weapons: sword 100, 50, 50, 50, 100, 50; spear 200 and 150 in the held poses; hammer 250 and 300 | [Raymond Schlitter](https://www.slynyrd.com/blog/2025/5/23/pixelblog-56-top-down-character-attack-animation) | Change `ms`, not the drawing, to make a weapon heavier |
| Both fighters freeze on contact, longer for a stronger blow, and shake less and less while they do | [Masahiro Sakurai](https://sourcegaming.info/2015/11/11/thoughts-on-hitstop-sakurais-famitsu-column-vol-490-1/), Smash Bros. | The blow is held: `blow_not_held`. The game adds the freeze at `hit_frame` |
| "Our idles are generally all 2 frames". "Just a gentle bob" | [Yacht Club Games](https://old.yachtclubgames.com/2020/03/creating-a-shovel-knight-character-sprite) | Two poses are enough to be alive. A good idle is made of holds |
| An idle rises in four frames of 100 and falls in four of 50. The hands travel twice as far as the shoulders | [Raymond Schlitter](https://www.slynyrd.com/blog/2024/9/26/pixelblog-52-idle-fighting-stance) | `hand` and `off` move more than `lean`; feet do not move: `loses_the_ground` |
| "Shift one or two pixels and boom, a turn of the head, or change of posture". A few frames hold a full stride | [Raymond Schlitter](https://www.slynyrd.com/blog/2023/11/26/pixelblog-47-tiny-pixels) | Whole pixels. Four frames at 16px: `too_many_frames` |
| Mario ran with three frames | [Shigeru Miyamoto](https://iwataasks.nintendo.com/interviews/wii/nsmb/0/1) | Two contacts that can be told apart and one pass: `twin_steps` |
| Contact, down, pass, swing. The head draws a wave of triangles | [Raymond Schlitter](https://www.slynyrd.com/blog/2024/5/24/pixelblog-50-human-walk-cycle) | Check the height of the head in the black shapes |
| Legs first, then arms, head and body. For a bird, only the wings first, and "the extremes of motion are keyframes" | [Raymond Schlitter](https://slynyrd.com/blog/2020/1/23/pixelblog-25-motion-cycles) | Repair in that order. Do not touch the head while a foot is wrong |
| Things that hang keep moving when the body stops: hair and clothes that sway | Paul Robertson | `loose` and `wave` on what is marked as plume, ears, cape or tail |
| When a whole pixel is too much, change the color of a border pixel instead of moving it | [Bradley Oberg](https://someanimatorwannabe.substack.com/p/animator-techniques-sub-pixel-animation), on Metal Slug | Only from 32px, and only in an idle. At 16px it reads as a flicker |

## What must survive a pose

The acts already do this for you. Check it in every pose that you write or draw yourself.

- **The eyes.** Skin on both sides, always. On the edge of the face an eye melts into the outline, so the far one stops one pixel earlier.
- **The face.** A squashed body gets wider and its face does not.
- **The ground.** A body that sinks is cut there, its outline closes on the last row, and its feet or the hem of its robe stay in front.
- **The fall.** Somebody lying down is at most three quarters as high as long, with folded arms and no weapon. A standing figure turned on its side is a toy that fell over.
- **The tool.** It swings beside the body, never over the face, and from behind it is the only thing that tells what the character does.

## What `critique` measures in motion

It looks at every frame of `check`, `act` and `judge`. Repair the first one and look again.

| Measure | It means | Change |
| --- | --- | --- |
| `barely_moves` | Nothing happens at 1x. A blink is not an idle | One big part, one whole pixel |
| `moves_as_a_block` | The drawing slides like a paper cutout | Feet stay, chest sinks, hands follow, plume last |
| `even_timing` | All frames last the same | Hold the poses, rush the passages |
| `no_windup`, `slow_windup` | The blow comes from nowhere, or 300 ms late | One pose the opposite way that moves a tenth of the outline, up to 260 ms. Longer only if an enemy must warn |
| `timid_blow` | The blow looks like standing still | Arm and weapon out, front foot forward, body behind it |
| `blow_not_held` | The blow is gone before it is seen | 100 ms or more on that pose |
| `twin_steps` | Left and right step are the same picture | `far: 1` darkens the far leg |
| `loses_the_ground` | The feet rise while it breathes | The last row does not change in an idle |
| `volume`, `tones_jump` | Mass appears, or tones change where nothing moved | Give back in width what it loses in height. One palette and one light |
| `too_many_frames` | A 16px loop with more than 8 frames | Fewer and stronger poses |

A clean critique does not mean that a pose has character, and it cannot tell noise from shading. Only the film can: look for pixels that blink.

## Change a pose

The acts are shared, so a cast moves as one game. What makes a character itself is its `stance`, added to every pose, and the few frames you rewrite.
Write only the fields that change, in pixels of the 16x16 figure; the 32px one doubles them.

```json
"acting": {
  "body": "biped", "attack": "slash",
  "stance": {"look": 1, "aim": -45},
  "poses": {"attack": {"0": {"ms": 200, "hips": [-3, 1]}, "2": {"ms": 180}}}
}
```

Then run `pixelai act hero/acts/spec.json` again, and `pixelai judge hero/acts/` to see both versions without knowing which is new.
The acts of a recipe need no plan: its drawing is settled, and what you judge is how it moves.
`attack` is slash, smash, claw, thrust, cast, lunge or throw for a biped, and gaze for an eye that floats. Bodies: biped, hopper (slime), flyer (bat), floater (ghost).
A better pose for everybody belongs in `library/acts/`, and it changes the whole cast.

## A character of your own

Draw it first, and still: `pixelai plan "goblin arquero" -o goblin/`, then `pixelai new "goblin arquero" -o goblin/`, `check` and `judge`. When it reads,
`pixelai act goblin/spec.json` guesses what is a head, an arm or a weapon and paints it in `joints.png`. Correct what has the wrong color and run it again.

- **At 16px** `joints` is a second grid with the shape of `rows`: `H` head, `E` eyes, `T` body, `L` and `R` arms on the left and right of the picture, `S` and `W` what those hands carry,
  `l` and `r` legs, `K` hem of a robe, `P` and `C` what hangs loose, `A` and `B` wings. `pixelai guide --op pixel_figure` has the whole list.
- **At 32px** each part has a `bone` with the same letters. Draw arms and legs as lines with a round end, so they can bend.
- Draw it facing you, turned a little to the right, with both hands away from the body and the weapon upright. What is hidden behind the body cannot act.

## In the game

- The figure stays 16x16 or 32x32. The cell is bigger, in steps of 16, because a sword needs air. All acts share it, with the ground in the last row and the body in the middle, so the game can mirror it in place.
  `feet` in `sheet.json` is that point: in four directions there are free rows under it.
  For a cast with one cell use `--cell 48x32`.
- Damage happens on `hit_frame`, never on the first frame. Freeze both fighters there for 50 to 100 ms, and add dust or sparks from [effects](effects.md): to see it together, put an `effect` op in the same spec with `start`.
- The frames walk in place. In each cycle move the character twice the distance between its feet in frame 0: 9 to 14 pixels in 520 ms at 16px, the double at 32px.
  If the feet slide, change the speed of the game, not the frames.
- One attack is a start. For a combo, change the poses of `attack` in a copy and vary the wind-up, not the color.

## Limits

- Plain people, with clothes and hair to choose, are a `char_rig`. `pixelai act` gives them idle, walk, run and the swing of a tool in four directions.
- Farm animals are ready in four directions: `pixelai act "gallina" -o hen/`, and the same for cow, pig, sheep, duck and rabbit. Any other animal is a figure of your own.
- A random pixel that blinks is not measured, because our own shading does the same when it turns. Use your eyes.
