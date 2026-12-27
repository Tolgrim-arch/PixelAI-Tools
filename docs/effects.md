# Effects: fire, magic, hits and smoke

Read this before you draw or edit an effect. An effect is judged in time: a perfect drawing with a bad rhythm is a bad effect.
The rules come from artists who explain their own work. Take the technique, never their pictures: our art is sold.

```sh
pixelai effects                                     # every recipe, its words and the elements that color it
pixelai new "explosión de hielo" -o blast/          # spec.json, sprite.gif and film.png: every drawing in order, with its millisecond
pixelai check blast/spec.json                       # after each edit; critique measures the rhythm
pixelai effects -o board.gif                        # all of them playing together
pixelai effects --only fireball,explosion --theme fire,ice --size 16 -o pack/   # strips, times and Godot files
```

`new` understands "bola de fuego azul", "ice spell", "wall of fire" or "efecto de espada". Without the word *efecto*, a "fire sword" is a sword
that burns: see [enchanted items](enchanted-items.md).
A GIF tells you nothing, because you only see its first picture. **Open the film.**

## Decide in this order

1. **The verb.** It hits, burns, heals, appears, warns. One primary shape says it; everything else is secondary and quieter.
2. **The element.** One ramp for the energy, one for the smoke it leaves, one small accent. That is all the color it needs.
3. **The beats.** Something gathers, something peaks, something is left. Give each one its own marks.
4. **The peak drawing.** It must stand as a still, with a silhouette. If it does not, no timing will save it.
5. **The size.** 16 for a hit or a pickup, 32 for a blast around a 16px character. For more, put several effects in one spec with `start`, `x` and `y`.

## Rhythm

| Kind | Beats, in milliseconds | Total |
| --- | --- | --- |
| Hit, slash, shot | flash 40, opens 50 to 70, specks 90 | 200 to 400 |
| Explosion | one dark drawing 40, white flash 50 to 60, fire 70 to 80, smoke 90 to 120 | 600 to 900 |
| Spell, cure, curse | gathers in 4 drawings of 60, one dark beat of 50, bursts at 60, fades at 80 to 110 | 700 to 900 |
| Loop: fire, aura, poison | 6 to 10 drawings of 70 to 110 | 400 to 1100 |
| Projectile | 4 to 6 drawings of 50 to 70, in a loop | the game moves it |

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| Flash, blast, fire and smoke are separate layers with their own time. The fire fades fast, the smoke slowly | [Pedro Medeiros](https://saint11.art/blog/pixel-art-tutorials/), Celeste | One mark for each layer, with its own `born` and `life` |
| A dark drawing before the flash makes the flash brighter | Pedro Medeiros | A `disc` with `heat` 1 for one frame. Keep the white for the drawing that hits |
| "Linear movement looks dull and uninteresting" | Pedro Medeiros | `go`, `spread` and `reach` leave fast and stop slowly. `pace` near 1 is only for smoke and bubbles |
| The first drawing of a cut covers the whole swing. Then the smear shrinks toward its tip | Pedro Medeiros; [Raymond Schlitter](https://www.slynyrd.com/blog/2018/9/8/pixelblog-9-melee-attacks), Slynyrd | An `arc` whose `from` runs after its `to` |
| Anticipation, impact, dissipation, with the peak in the first quarter and a short end | [Riot Games](https://www.vfxapprentice.com/blog/10-league-of-legends-vfx-design-tips), League of Legends | `late_peak` warns when the strongest drawing comes after the middle |
| Anticipation 100 to 250 ms, flash 30 to 100, burst 100 to 300, dissipation 300 to 1000 | [ParticleFX](https://particlefx.studio/guides/2d-vfx-timing) | Never the same duration for every drawing: `even_time` |
| Effects start from one good drawing, and the design holds in every frame | Jason Keyser and Chris Graf, Riot Games ([talk](https://media.gdcvault.com/gdc2017/Presentations/Chamberlin_Keyser_ArtisticPrinciplesVFX.pdf)) | Read the film drawing by drawing. Fix the ugliest one |
| Lightning is fast, takes another shape each time and alternates with empty drawings | Pedro Medeiros | `bolt`, and one frame with nothing in it |
| In a loop "the last frame also works as a frame that would come before the first". Marks of different lengths overlap, and never all start together | Pedro Medeiros | Spread `born`. A `life` longer than the file draws overlapping copies |

## Shape

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| Fire flows: one wave at a time, in an S. The base keeps its volume, the tip ends in a point, pieces let go | Pedro Medeiros | `flame`: three `tongues` that take turns. Do not add noise |
| An explosion is bubbles with a hot middle. They hollow into crescents, drift, break into specks and leave nothing | Pedro Medeiros | `cloud` with `hollow`, 0.3 for fire and up to 0.6 for smoke |
| Circles thin into rings as they grow | [Raymond Schlitter](https://www.slynyrd.com/blog/2020/12/14/pixelblog-31-shmup-sprite-design) | `ring` with `width` from 4 to 1, and `gaps` at the end |
| Break a shape too much "or it will look like noise". No loose pixels except in the last drawings | Pedro Medeiros | Three long sparks beat ten dots: `specks` |
| Smoke is big shapes, one puff after another | Pedro Medeiros; [Pixel Art School](https://pixelart.school/learn/pixel-art-smoke) | Two births in a cycle are enough. `lit: "top"` keeps the lumps apart |
| Dark magic is sharp and joined, in spirals, with an opposite hue. Light magic is round, bright, with few sparks and no smoke | Pedro Medeiros | Compare `pixelai new "magia oscura"` with `"curación"` |
| Water drops start wide and get thin. Blood starts pointed and stays joined as long as it can. Both fall | Pedro Medeiros | `spikes` first, `sparks` with `gravity` after |
| Wind is a pile of discs that always turn the same way, dark behind and light in front | Pedro Medeiros | `disc` and `arc` for a tornado, `trail` for a gust |

## Color

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| One dominant color and a small accent. The brightest value is saved for the impact; no pure black or white | [Riot Games](https://www.vfxapprentice.com/blog/10-league-of-legends-vfx-design-tips) | `heat` 5 for one or two drawings, then down: `[5, 3, 2]` |
| Bullets: core warmer and brighter, edge cooler and darker. Bright and saturated, because the player must see them first | Pedro Medeiros; [Raymond Schlitter](https://www.slynyrd.com/blog/2020/12/14/pixelblog-31-shmup-sprite-design) | `disc` with `core: true`. Bigger than it would be in reality |
| 4 to 8 colors and 4 to 8 drawings, with no transparency and no gradients | [rng-vfx](https://rengi.dev/vfx/pixel) | The marks are flat and opaque. Do not add glow or blur on top |
| The same effect in several elements makes a set | [unTied Games](https://untiedgames.itch.io/super-pixel-effects-gigapack) | `--theme fire,ice,poison`. `pixelai new "fuego azul"` builds ramps around any color |

An effect plays over dark caves, over grass and over snow, so the film shows it on night, grass and paper. If it vanishes on paper,
its outer tone is too light: lower the `heat` of the outside by one, so a darker rim holds it.

## Repair one mark at a time

| It looks | Change |
| --- | --- |
| Weak | One dark drawing before the flash. A peak that comes earlier and is twice as big as what follows |
| Like a balloon | Points before bubbles: a `star` for one or two frames, then the `cloud`. Bubbles of three sizes |
| Like noise | Half the `count`, twice the `length`. `hollow` later |
| Like a stamp that repeats | Two births instead of one, a `life` longer than the file, another `seed` for the second |
| Cut at the border | Less `r` and `spread`, or `at` nearer to `[16, 16]` |
| As if it were switched off | `hollow`, `gaps` or `hole`, and two more frames |
| Generic | One mark that only this spell has: typed `rows` with a skull, a leaf or a rune, or an accent `ramp` of its own |

Fields of every mark: `pixelai guide --op effect`. A recipe is a start, not a product: before you sell it, change its marks until it belongs to its game.

## In the game

- A strip with its times: `pixelai render spec.json -o strip.png --sheet --meta strip.json --godot strip.tres`.
- Keep the effect in its own file. The game puts it on the hand, the target or the ground, and mirrors or turns it.
- Freeze the game for one drawing only when the blow is exaggerated. A shake of the screen says more than a bigger explosion ([Vlambeer](https://blog.chosenconcept.dev/posts/2022/11/0012-the-art-of-screenshake/)).
- A finished sprite that shines, glints, floats or flashes white needs no recipe: `pixelai fx sprite.png -e sheen_sweep -o shine.gif`, or `-e hit_flash` when it takes a blow. Many files at once share the same time.
- To preview it on a character, put both ops in one spec: `{"op": "effect", "name": "impact", "size": 16, "x": 22, "y": 12, "start": 3}`.
