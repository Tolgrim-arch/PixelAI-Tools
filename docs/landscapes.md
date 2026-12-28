# Side-view landscapes and parallax

![Mountains, forest, coast, desert and hills at several hours and seasons](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/landscapes/sheet.png)

For platform games, battle grounds, menus and title screens. A map seen from above is something else: see [terrain](terrain.md).

## Ask for it

| You want | Command |
| --- | --- |
| A background in planes | `pixelai landscape "montañas nevadas al atardecer" -o sierra/` |
| The ground of a battle | `pixelai landscape "fondo de combate en el bosque" -o duel/` (the ground takes 36% of the picture) |
| Only the distance, because the game draws its own ground | `pixelai landscape "costa de noche" --floor 0 -o sea/` |
| Another place of the same kind | the same command with `--seed 2` |
| The colors of your game | the same command with `--palette pal/palette.json` ([one palette for a game](color-and-light.md#one-palette-for-a-game)) |
| Everything it knows | `pixelai landscape --list` |

`pixelai new "paisaje de bosque al amanecer" -o wood/` gets to the same place. Places: mountains, forest, hills, desert, coast. Seasons: summer, autumn, winter.
Hours and weathers: dawn, noon, sunset, dusk, night, overcast, fog. Sizes from 128x72 to 640x360; the default 320x180 fills 1080p at 6x.

## What you get

| File | Use |
| --- | --- |
| `landscape.png` | The whole picture, with 36 colors at most and no two that look the same |
| `review.png` | What to look at before anybody else does. See below |
| `layers/01-sky.png` ... | One PNG for each plane, back to front. Each one closes from left to right |
| `layers.json` | The speed of each plane: draw it at `-camera_x * speed`, modulo its width |
| `landscape.tscn` | Godot 4.3 or later: one `Parallax2D` per plane. Copy it with the `layers` folder, add it to the level, and it follows the `Camera2D` |
| `preview.gif` | The camera going and coming back |
| `spec.json` | To edit and render again: `pixelai guide --op landscape` |

Delete the plane you do not need. In a platform game that is usually `ground`, because the tiles of the level replace it, and `front` if it hides an enemy.

## Judge it

Plan a picture of your own before you ask for it: three sketches of masses, what the eye sees first and why ([composition](composition.md)).
Open `review.png`: the picture, its values in gray with two actors on the ground, and the three masses that are left when you half close your eyes.
After an edit, `pixelai check sierra/spec.json` draws it again, and `pixelai judge sierra/` compares it blind with the one before. Then answer:

1. **Squint.** From back to front, each plane has more contrast than the one behind it. If a far plane jumps forward, the hour is too clear: try `fog` or `overcast`.
2. **Put the character on it**, in the middle and at native size. The strongest contrast of the screen must be the character.
3. **Find the one thing the eye sees first.** The high peak, the clearing, the tall rock, the path of the sun on the sea. If there are two, change the seed.
4. **Play the preview.** Two planes that move almost the same look glued: skip one of them (`"skip": ["far_trees"]`).

## Why it looks right

The lessons and their authors are in [color and light](color-and-light.md). This is how the engine applies them.

- **One number is the distance.** `far` goes from 1 (sky) to 0 (the ground of the game). It sets how much haze a plane takes and how slowly it scrolls, so
  the still picture and the moving one tell the same story.
- **The haze is the low sky.** Distance mixes every tone toward the color of the horizon, so far things lose contrast and melt into it. The weather only changes how soon.
- **The sky is six flat bands with frayed borders.** The glow of the sun is the next bands coming closer, and far clouds are painted with bands of the sky. None of that costs a color.
- **Detail shrinks with distance.** Blades of grass in front, crowns of two pixels on the hills, nothing on the peaks but light, shade and snow.
- **A shape has one lit side.** The sun is at the upper left for everything: ridges, trunks, leaves, rocks, roofs.
- **Different sizes, uneven gaps.** One big peak off center and lower ones that lean on it; trees in groups with clearings; tufts together and empty ground between them.
- **The front is a frame.** Dark plants close to the eye at both ends, and the middle free for the play.
- **Colors are shared at the end.** Each plane first joins its own near tones, then all of them share one short palette.

## For whoever extends the engine

| File | Role |
| --- | --- |
| `pixelai/landscape_biomes.py` | The places. A new one is a function that asks for planes and one line in `BIOMES` with its words |
| `pixelai/landscape_view.py` | Materials, seasons, planes, haze and fog |
| `pixelai/landscape_sky.py` | The colors of each hour, sun, stars and clouds |
| `pixelai/landscape_art.py`, `pixelai/landscape_plants.py` | Shapes: peaks, rocks, dunes, water, ground, trees |
| `pixelai/landscape.py`, `pixelai/landscape_cli.py` | The op, and the export |

Paint only through `Plane` (`put`, `span`, `disc`, `mass`): it wraps the x of every pixel, and that is what makes a plane close.
Every random choice comes from `plane.luck(number, salt)`, so the same seed always gives the same picture.
