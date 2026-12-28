# Color, light and depth

Read this before choosing colors, lighting anything, or drawing what stands behind the actors. [Criterion](criterion.md)
says how to reject a drawing; this page says how to give it color. The rules come from artists who explain their own work.
Take the technique, never their pictures or their exact palettes: our art is sold.

## Decide in this order

1. **Values.** In gray, can you still tell the actor, the ground it walks on and the backdrop apart? Color never repairs that.
2. **One light.** Its color, the side it comes from and the hour. The shadow takes the opposite temperature.
3. **One dominant color**, a second one, and one accent that covers 10 to 20%.
4. **Ramps** whose darkest and lightest tones are shared by several materials.
5. **Depth.** What is far loses color and contrast, and takes the color of the sky.
6. **Where the detail goes.** One focal point. The rest is quiet on purpose.

## Values and contrast

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| Take the color away and check that what you can stand on still reads. The edge of a walkable surface is the lightest line, and the background beside it the darkest | [Adam Saltsman](https://gamedeveloper.com/art/sexy-tiles-sidescrollers), Canabalt | Look at the gray view. Turf, ledges and floors get a light rim |
| Characters must "stand out distinctly from the background" | [Jesús Campos](https://blog.playstation.com/2025/07/24/a-behind-the-scenes-look-at-ninja-gaiden-ragebounds-art-direction/), Ninja Gaiden: Ragebound | Actors own the strongest contrast. A backdrop that competes is lowered, not the actor |
| Background and collision contrast strongly. What can hurt you has the most saturation, contrast and light on screen | [Gwenaël Massé](https://gamedeveloper.com/production/art-design-deep-dive-giving-back-colors-to-cryptic-worlds-in-i-dead-cells-i-), Dead Cells | Keep the purest color for enemies, projectiles and pickups |
| Much can be done with three values | [Arne Niklas Jansson](https://www.androidarts.com/pixtut/pixelart.htm) | Block a scene in three grays before any hue |
| A material goes from light to shadow in about five of ten steps of gray. Haze narrows it | [Pixel Parmesan](https://pixelparmesan.com/color-theory-for-pixel-artists-its-all-relative/) | Full range only near the viewer |

## Palette

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| "The biggest mistake" is high saturation together with high brightness | [Raymond Schlitter](https://www.slynyrd.com/blog/2018/1/10/pixelblog-1-color-palettes), Slynyrd | Light tones are pale, pure tones are middle or dark. Neon only for things that emit light |
| Large areas low in saturation, small details high | [Pedro Medeiros](https://medium.com/pixel-grimoire/how-to-start-making-pixel-art-6-a74f562a4056), Celeste | Mute grass, walls and sky first. Then the flag can be red |
| One dominant color, a secondary and an accent. Grays tie them together | [Pixel Parmesan](https://pixelparmesan.com/color-theory-for-pixel-artists-its-all-relative/) | Name the three before you draw |
| About 15 colors hold a whole landscape, because the planes reuse them. About 32 hold a detailed animated scene | [Slynyrd](https://www.slynyrd.com/blog/2026/5/27/pixelblog-62-landscape-backgrounds), [Yuuta Toyoi](https://www.pixivision.net/en/a/2686) (1041uuu) | Before adding a color, try one you already have |
| Cover the whole range of brightness. Darks are blue and violet; lower middles green and brown; upper middles sky, sand and skin | [DawnBringer](https://pixeljoint.com/forum/forum_posts.asp?TID=12795), author of DB16 and DB32 | A black that is not gray, a white that is not white |
| Each place is "a base and a highlight" color, and neighboring places must differ | [Chevy Ray Johnston](https://gamedeveloper.com/design/the-art-visual-language-of-ikenfell) (Ikenfell), [Gwenaël Massé](https://gamedeveloper.com/production/art-design-deep-dive-giving-back-colors-to-cryptic-worlds-in-i-dead-cells-i-) | One pair of colors for each biome, written down before its tiles |
| Neighboring hues outdoors, opposite hues indoors | [Gwenaël Massé](https://gamedeveloper.com/production/art-design-deep-dive-giving-back-colors-to-cryptic-worlds-in-i-dead-cells-i-) | Forest: greens to teal. Dungeon: blue stone and orange torch |
| The brightest and the darkest tones of all ramps are so alike "that they can be fused to one color each", and neutral tones "act as hubs or cross-roads" | [DawnBringer](https://pixeljoint.com/forum/printer_friendly_posts.asp?TID=16540) | One ink and one cream for everything. Two or three calm tones that stand beside any other |
| "The bigger the palette is, the harder it is to tweak it and still maintain coherency" | [DawnBringer](https://pixeljoint.com/forum/forum_posts.asp?TID=16247) on DB32 | Start with 16 to 24 colors. Ask for more only when two materials became one |
| Dark colors for backgrounds "that don't interfere with the foreground characters", cold and warm ones. Little purple and no neon. If you dither a lot, a color is missing | [Arne Niklas Jansson](https://www.androidarts.com/palette/16pal.htm) | Two families of darks, one for what is lit and one for what is not |
| His lights go to yellow and his darks to purple, and grays bind "disparate colors together" | Clint Bellanger and Redshrike [on DawnBringer's palettes](https://opengameart.org/node/20643) | Every ramp leans the same way, or a set looks like cuttings from several games |

### One palette for a game

A game is recognized by its colors before its shapes. Decide them once, before the first sprite, and give the same file to every drawing:

![The same village and the same mountains with twelve palettes](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/palettes/sheet.png)

```sh
pixelai palette design "castillo embrujado" -o pal/                         # a place, in Spanish or English. --list shows the 19 that it knows
pixelai palette design "granja" --colors 16 --color roof=#3f7fc0 -o blue/   # fewer colors, and blue roofs
pixelai palette design --color metal=#7d8bab --color cloth=#3f5288 --color gold=#ff9440 -o ship/   # your own: main, second, accent
pixelai palette critique pal/palette.json -o pal/sheet.png                  # any palette: a name, a .json, .hex, .gpl or .pal file, a PNG
```

`palette.json` gives names to the colors (`stone_d`, `stone`, `stone_l`), `.hex` is for Lospec and `.gpl` for GIMP, Aseprite and Krita. **Open `review.png`**: the ramps, how light
they are, and a pack, a map and a landscape painted with them. Reject the palette if two materials of the map became one, if you cannot name the place at a glance, or if two colors fight to rule.

Then every command takes it, and one file serves all hours:

```sh
pixelai new "espada" --palette pal/palette.json -o sword/                   # also characters, plants, maps, effects
pixelai new "pueblo de noche" --palette pal/palette.json -o village/        # painted by day, then moved to the night with its lamps lit
pixelai tileset "hierba y agua" --palette pal/palette.json -o lake/         # and landscape, with the same option
pixelai palette share items/ --palette pal/palette.json -o pack/            # finished sprites, all with one table
```

In a spec it is `"repaint": "../pal/palette.json"`. A drawing takes another palette as a painter copies a picture with other paints: what was lighter stays lighter, what stood apart stays
apart, one material keeps one hue, and when the palette lacks a hue the value decides. A night goes a little outside the palette, because each of its colors moves with the hour. If your
game allows no other color, finish with `pixelai palette swap village/sprite.png --palette pal/palette.json -o strict.png`.

`critique` compares a palette with those of known artists (PICO-8, DB16, Sweetie 16, Endesga 32, Resurrect 64, SLSO8, Oil 6 and others) and with careless ones, and names the colors to add or change:

| Measure | What it asks | Limit |
| --- | --- | --- |
| `value_range` | Is there a real dark and a real light? | At least 0.55 of lightness (0.4 with 6 colors or fewer) |
| `value_gap` | Can a ramp climb without a jump? | No hole over 0.26 between two neighbors in lightness |
| `twin_colors` | Is every color needed? | At most 34% have a twin that the eye cannot tell apart |
| `loud_colors` | Does something stay quiet? | At most 15% are pure and bright at once |
| `calm_colors` | What can cover a large area? | At least 7% are nearly gray |
| `lone_tones` | Can each color be shaded? | At most 38% of the partners, one darker and one lighter for each, are missing |

## Ramps

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| Turn the hue up to 20 degrees for each step. Saturation peaks in the middle and never reaches 0 or 100. Steps shrink near white | [Slynyrd](https://www.slynyrd.com/blog/2018/1/10/pixelblog-1-color-palettes) | The engine does it for `material`. For typed colors, copy the shape of its ramps |
| Yellow is purest when light, blue when dark | [Pixel Parmesan](https://pixelparmesan.com/color-theory-for-pixel-artists-its-all-relative/) | Yellow darkens through orange to red brown. Never through olive |
| No long ramps of fully saturated color | [Arne Niklas Jansson](https://www.androidarts.com/pixtut/pixelart.htm) | Three to five tones, one of them pure |
| Light and shadow have opposite temperature | [Pedro Medeiros](https://saint11.art/pixel_art_articles/article6/) | `"light": "warm"` gives violet shadows, `"cool"` gives brown ones |

## Light and the hour

One light for a set, from the upper left. Fix its color and hour before the first sprite.

The engine has these hours. The same drawing takes another one without being drawn again:

```sh
pixelai new "pueblo al atardecer" -o village/                      # the hour goes in the request
pixelai tileset "hierba y agua de noche" -o lake/                  # a whole set, still seamless
pixelai mood village.png -o hours/                                 # five hours of any finished PNG or GIF, and a sheet to compare them
pixelai mood village.png --hour night --lamp 120,84,40 -o night.png  # a pool of warm light around a lantern
pixelai mood village.png --cycle -o day.gif                        # a whole day
```

In a spec: `"mood": "night"`, or `{"hour": "night", "strength": 0.8, "lamps": [{"x": 120, "y": 84, "r": 40}], "keep": ["#ffd36b"]}`.
Draw in daylight and choose the hour at the end. Draw flames and lit windows with `#fff3c4`, `#ffd36b` and `#ff9a3d`: those three give light and never go dark.

| Hour or weather | Light | Shadow | What changes |
| --- | --- | --- | --- |
| `noon` | near white | blue, short, crisp | widest range of values |
| `dawn` | peach and pink, low | pale violet | haze: darks lift, contrast drops |
| `sunset` | gold to orange | violet | warm colors get richer, cool ones go gray |
| `dusk` | the last pink of the sky | blue violet | lamps start to matter |
| `night` | dim blue green | navy, never black | values sink to the lower half, color fades, only lamps stay warm |
| `overcast`, rain | pale gray blue | soft, almost none | less color everywhere |
| `fog` | the color of the fog | none | far things melt first, feet before tops |
| `cave` | none but the torch | violet brown | focal points are the pools of light |
| `hearth`, indoors | amber | plum | everything near the fire belongs together |
| `deep`, under water | pale aqua | deep blue | reds and oranges almost vanish |

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| Hours and weather are "all the same piece of art 'shifted' to different palettes" | [Mark Ferrari](https://www.effectgames.com/effect/article-Q_A_with_Mark_J_Ferrari.html), LucasArts | Draw once. Change the palette, not the drawing |
| Ten color tables for the times of the day, and light sources that change with them. Fog covers feet more than tops | [Graveyard Keeper](https://www.gamedeveloper.com/programming/graveyard-keeper-how-the-graphics-effects-are-made), Lazy Bear Games | Move every color together, so the set stays a set |
| Set the light first. Haze softens shadows, clear air makes them dark and crisp | [Slynyrd](https://www.slynyrd.com/blog/2018/6/15/pixelblog-6-light-and-shadow) | The weather decides the edge of a shadow |
| Cast shadows "should not exceed a tile in length", and keep that length for everything | [Slynyrd](https://www.slynyrd.com/blog/2023/3/26/pixelblog-43-top-down-tiles-part-2) | A tower and a bush cast the same length in a top-down map |
| Fog and sun beams tell dawn from dusk, and different heights make a place feel dense | [Pixpil](https://www.gamedeveloper.com/art/eastward-s-creators-share-insights-on-making-pixel-art-adventures), Eastward | Two pale bands of light do more than ten props |
| Light sets a rhythm that leads the eye, and complex screens use few colors | [Yongcheng Liu](https://www.gamedeveloper.com/game-platforms/how-to-make-a-game-graphics-more-dramatic-take-pixel-games-as-example) | Alternate lit and dark areas. The brightest one is where the player must go |

## Depth

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| "The further the object, the more it takes on the color of atmospheric haze" | [Slynyrd](https://slynyrd.com/blog/2018/11/16/pixelblog-11-landscape-pixeling) | Each plane moves toward the color of the horizon: lighter, grayer, less contrast |
| Begin with flat horizontal bars that fix the horizon. The near plane has blades of grass, the next one clusters of one or two pixels, the far ones no texture. A band of haze at the feet of the mountains | [Slynyrd](https://www.slynyrd.com/blog/2026/5/27/pixelblog-62-landscape-backgrounds) | Detail shrinks with distance. Never draw leaves on the far forest |
| Several simple layers beat one or two detailed ones | [Slynyrd](https://www.slynyrd.com/blog/2020/5/21/pixelblog-28-side-view-tiles) | Four to six planes, each with one job |
| Warm comes forward, cool goes back | [Adam Saltsman](https://gamedeveloper.com/art/sexy-tiles-sidescrollers) | If a far plane jumps forward, cool it before you darken it |
| Saturated things are focal points, and the foreground comes last, without hiding the play | [Thomas Goubier](https://80.lv/articles/interview-castlevania-belmont-s-curse-built-its-2d-look-with-layers-of-3d-depth), Belmont's Curse | A dark foreground frames the borders and leaves the middle free |
| Sculpt silhouettes first, color after | [Alex Kubodera](https://www.superjumpmagazine.com/the-art-of-the-pixel/) | Every plane must read as a black shape |

`pixelai landscape "bosque al amanecer" -o wood/` applies this table by itself ([landscapes](landscapes.md)). Read its planes before you build your own.

## Quiet ground and texture

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| "Grass is flat in games and shouldn't interfere with the characters treading upon it" | [Arne Niklas Jansson](https://www.androidarts.com/pixtut/pixelart.htm) | One tone rules a ground; two neighbors describe it |
| Even visual weight. Strong clusters do not touch. No two busy textures side by side | [Slynyrd](https://www.slynyrd.com/blog/2019/8/27/pixelblog-20-top-down-tiles) | If the path is cobbled, the grass beside it is calm |
| Detail in chosen areas, the rest empty | [Slynyrd](https://www.slynyrd.com/blog/2018/2/15/pixelblog-2-texture) | At least a third of a scene has almost nothing in it |
| Taking things away is what made the scenes harmonious | [Thomas van den Berg](https://80.lv/articles/kingdom-developer-on-creating-pixel-environments/), Kingdom | In each round remove one prop before you add one |

## Dithering

Decide without it first. Most art of this tool has none.

- It is "rarely" necessary, and never helps small or animated sprites ([Pixel Parmesan](https://pixelparmesan.com/dithering-for-pixel-artists)).
- Use it where you need a gradient and a texture at once ([Arne](https://www.androidarts.com/pixtut/pixelart.htm)): old stone, dust, a painted sky.
- "The greater the contrast between the two colors you are blending, the more dithering steps you will need" (Pixel Parmesan). Two near tones need one step.
- Mixing two colors in a pattern is "kind of like mixing paint" ([Mark Ferrari](https://www.cgmagonline.com/articles/an-interview-with-pixel-artist-extraordinaire-mark-ferrari)). It saves a color; it does not add quality.
- One pattern in a picture. Extra dithering is noise.

## Before you deliver

Answer in this order and stop at the first no.

1. In gray, do the actor, the ground and the backdrop separate?
2. Does every shadow lean to one hue, away from the hue of the light?
3. Is the purest color on the smallest area, and is it where the player must look?
4. Does each plane have less contrast than the one in front of it?
5. Is there a third of the picture where nothing happens?
6. Could a color be replaced by one that is already there?

For a map, a landscape or any opaque PNG of 72px or more on each side, `pixelai check` and `pixelai critique` measure part of this list. The limits lie between our
finished scenes and the same scenes ruined on purpose, so they catch what is broken, not what is dull:

| Measure | Question | Limit |
| --- | --- | --- |
| `value_range` | 1 | At least 0.22 of lightness from the darkest to the lightest 1%. Fog and battle backgrounds are exempt |
| `gray_shadow` | 2 | At most half of the darkest fifth has no hue. Fog is exempt |
| `loud_area` | 3 | At most 20% is pure and bright at once |
| `quiet_area` | 5 | At least 15% of the 16px cells are almost flat |
| `twin_colors` | 6 | At most 12% of the colors could be another one of the picture unseen. The answer says which `color_limit` is enough |
| `lone_pixels` | | At most 5% of the pixels touch none of their color |
