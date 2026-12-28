# Composition: decide, build and judge a place

For maps seen from above, landscapes, battle grounds and title screens. [Criterion](criterion.md) does this for one sprite.
A place fails in another way: every prop is good and the picture says nothing, because nobody decided what the eye must see first.

## 1. Plan it: three sketches of masses

```sh
pixelai plan "aldea de pescadores al atardecer" -o fishing/   # writes plan.json. --place if the tool does not know the place
pixelai plan -o fishing/                                      # checks it and draws plan.png
```

Half close your eyes. What is left of a good picture is three values: a dark mass, a middle one and a light one. Draw that first, one letter for each cell of the map:

```text
####################      '#' dark     here: woods and sea
####++######++######      '+' middle   sand
###++++####++++#####      '.' light    the pool of light of a fire
##++++++##++++++####
#++++++++++++++++###
++++++++++++++++++##
++++++++++...++++++#      <- the heart: the only light mass, on the right third
+++++++++.....++++++
#+++++++++...+++++##
##+++++++++++++#####
####+++++++#########
####################
```

The plan refuses to be ready until it has:

- **Three sketches that move the masses**, not the props: another horizon, another point of view, the water on another side.
- **One value in charge.** It covers 40% or more. Seen as such a sketch, 29 of 33 finished maps and landscapes of this tool do, and those that do not are the weakest.
- **A heart**: the one thing seen first. It does not have the value in charge, or it melts into it, and it does not touch the border.
- **A way in** that leads there, a **story** told by things, an **hour** that belongs to it, three **colors** with their shares, and a quiet part.

Then start from the nearest finished place and move its ground and props to your sketch: `pixelai new "pueblo de noche" -o fishing/`, `pixelai check fishing/spec.json`.

## 2. What the masters do

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| Begin with "hand drawn thumbnail sketches", then pixel sketches "to form a better game plan for the composition, colors, and appropriate resolution". He threw away the cliffs and buildings of his first idea and kept one airship "as the focal point" | [Raymond Schlitter](https://www.slynyrd.com/blog/2025/4/25/pixel-diary-sky-pit), Slynyrd | Three sketches. Then remove until one thing is left to look at |
| "It starts with feeling out the space, slowly sculpting silhouettes". Colors and planes come afterwards. "Angled architecture is great for pushing the depth of a scene" | [Alex Kubodera](https://www.superjumpmagazine.com/the-art-of-the-pixel/) | Masses first, in gray. One diagonal: a path, a pier, a river |
| "Contrast and mood are very important and strongly shape first impressions", and above all "being easy to see and comfortable" (translated) | [Alx Preston](https://automaton-media.com/articles/interviewsjp/20170525-47328/), Hyper Light Drifter | Where one walks has one value, and what stops the walk has another |
| "I hope people can find at least one special part of each character and environment." The world decays but "people are still living there" | [Hong Moran](https://gamedeveloper.com/business/road-to-the-igf-pixpil-s-i-eastward-i-), Eastward | `only_here` in the plan, and traces of use in every place |
| "Everything looks miserable for this family, but the girl still manages to instill some hope" | [Octavi Navarro](https://dribbble.com/stories/2016/05/03/timeout-with-octavi-navarro), Thimbleweed Park | A story is one contrast: a lit window in a dark street, flowers on one grave |
| Large grassy fields are avoided: maps are filled with cliffs and trees. Grass must not "drown out more important things like houses, trees, and characters" | [A world of tiles](https://opengameart.org/content/chapter-8-a-world-of-tiles), OpenGameArt | Close a map with woods, water or height, and keep the floor quiet |
| Light sets a rhythm that leads the eye | [Yongcheng Liu](https://www.gamedeveloper.com/game-platforms/how-to-make-a-game-graphics-more-dramatic-take-pixel-games-as-example) | Alternate lit and dark areas. The brightest one is where the player must go |
| Different heights make a place feel dense | [Pixpil](https://www.gamedeveloper.com/art/eastward-s-creators-share-insights-on-making-pixel-art-adventures), Eastward | A bush in front of a barrel in front of a wall |
| Taking things away is what made the scenes harmonious | [Thomas van den Berg](https://80.lv/articles/kingdom-developer-on-creating-pixel-environments/), Kingdom | `remove` in every round |

Color, light and depth have their own page with their sources: [color and light](color-and-light.md). Under a roof the lights are the composition: [dungeons](dungeons.md).

## 3. Build it, from big to small

1. **The ground**: the letters of the sketch. Paths and water of two cells or more.
2. **The big masses**: groups of trees, houses, a cliff. Three sizes of thing in each group, and they overlap.
3. **The heart**, with the strongest contrast. Then take contrast away from whatever competes with it.
4. **The way in**: something that repeats and leads there, such as lamps, stones or a fence that opens.
5. **The trace of the story**, next to the heart: what somebody was doing a minute ago.
6. **The hour**, at the end: `"mood"`.
7. **Take away** one thing for each one you added since step 4.

## 4. Judge it blind

```sh
pixelai check fishing/spec.json                                       # faults of the layout and of the colors, on a sheet
pixelai judge fishing/                                                # A and B without saying which is new
pixelai judge fishing/ --answers fishing/judge/answers.json
```

The sheet shows the picture, its values, its three masses, its mirror image and how it looks from afar. **Look at the small ones first.** The verdict is reject until two attempts to
beat the best version fail. These are the causes that only a place has:

| Cause | You see | Repair |
| --- | --- | --- |
| `no_heart` | Nothing calls first, or two things fight | Strongest contrast on one thing, less on its rivals |
| `scattered` | Things alone at even distances, like stickers | Groups of a big, a middle and a small thing that overlap |
| `flat_space` | One distance, one height | Tall things hide others, shadows fall, far things lose contrast |
| `lost_way` | Where does one walk? | A path, lamps or a band of light, and closed sides |
| `touching` | Two outlines kiss, or the border cuts a thing by a few pixels | Overlap or separate |
| `lifeless` | New, clean, closed | An open door, a tool, smoke, footprints |
