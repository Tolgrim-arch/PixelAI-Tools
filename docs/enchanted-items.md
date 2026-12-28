# Enchanted items: fire, venom and magic on a sword

Read this when an item burns, freezes, drips or holds magic. An effect that plays alone, such as a blast, is in [effects](effects.md).
The item stays an item: the element changes the tones of one of its parts, and a few marks leave that part the way the element moves.

```sh
pixelai new "espada de fuego" -o sword/                 # also "poisoned dagger", "escudo de hielo", "blue fire axe"
pixelai new "espada de fuego 32x32 animada" -o loop/    # a loop of 8 drawings instead of a still
pixelai new "poción de maná" -o mana/                   # a power gives a vessel its color: health, mana, stamina, speed, luck...
pixelai fx pack/ -e enchant:element=ice -o ice/         # finished sprites of any origin, a whole set at once
```

"Fire sword" is a sword that burns, and "efecto de fuego" is fire alone. An element needs its own word: "red sword" is only red.
`new` says which `element` it read. The result is a still, because a menu needs no loop: add "animada" to the request to get it.

![Twenty-four items, each with an element](../samples/items/enchanted.gif)

## What leaves the item

| Element | Marks |
| --- | --- |
| `fire`, `shadow` | Tongues that climb from the upper edge, wave and let go. Those of shadow are dark inside |
| `ice` | Crystals that lean to the tip, icicles below and two glints. They stand still |
| `poison`, `water`, `blood` | A drip that gathers, stretches and falls. Venom also lets go of bubbles, and water shines |
| `electric` | Three arcs beside the contour, one after the other, each in a new place |
| `arcane`, `nature`, `love`, `smoke` | Motes, leaves, hearts or puffs that float up and get smaller |
| `holy` | Stars that open on the metal, and a few motes |
| `earth` | Stones that hover around it |
| `wind` | Streaks that slide along the item to its tip |

A bottle keeps its element inside, so a potion boils. At 16 there is little air: the border itself burns, and a band of light runs through the part.

## In the spec

```json
"colors": {"blade": ["#5a1f35", "#b5322f", "#ef7a2a", "#ffcc4d", "#fff6d6"], "grip": "#8a4b34"},
"fx": [{"type": "enchant", "element": "fire"}], "frame_count": 1
```

| You want | Change |
| --- | --- |
| The loop | Delete `frame_count` |
| The marks in other places | `"seed": 3` in the fx |
| Fire of another color | `"color": "#4da6ff"` in the fx and in the part, or ask for "fuego azul" |
| Another part to hold it | `"matter": "#8a9bb0"`, a color of that part. On finished files: `-e "enchant:element=fire,matter=#8a9bb0"` |
| Only the tones, without marks | Delete `fx` and keep `colors` |
| More air at 32 | `margin` in the `shaded_parts` op. `pixelai fx` adds the air that a finished sprite lacks |

## Rules

| Lesson | Who says it | What you do with it |
| --- | --- | --- |
| A flaming sword needs "more form or less form": a well-drawn sword with flames on it, or flames in the shape of a sword. In between it is a smear | [Hugues Ross](https://itch.io/post/14985267), reviewing one | Judge the item without its fx first. If the black shape does not name it, no flame will |
| The flames are "clusters of same-colored pixels". Dither like a spice, or it "will start look grainy" | Hugues Ross | Flat marks of two or three tones. Nothing after them: no `aura_glow`, no dither |
| "Hard contrast between the two sides" makes a blade look sharp | Hugues Ross | The element keeps the light side and the dark side. Do not paint one flat orange |
| The handle is "made of some other, less flaming material" | [Hugues Ross](https://itch.io/post/14980072) | One part burns. Wood, leather and gold stay as they were, and they make the rest look hot |
| Embers suit an icon. Around a weapon in a hand they are particles that the game adds | Hugues Ross | For the hand: `colors` without `fx`. For the inventory: with `fx` |
| Electricity: "a little fewer branches", larger, and thick enough "to have their brightness taper off" | [eishiya](https://community.aseprite.org/t/enchanting-energizing-weapons/7998) | Three arcs, white in the middle and darker at both ends. Not a net of hairs |
| "Fire expires from the bottom upwards": it goes up one or two pixels in each drawing, and the object does not move | [rhyging5](https://wiki.wesnoth.org/Fire_Animation), Battle for Wesnoth | 100 ms for each drawing. The item stands still and only its tongues move |
| "Overusing effects can also reduce clarity", and the frame can tell the rarity | [Pixune](https://pixune.com/blog/how-to-design-game-icons/) | One element for each item, and only on the special ones. Rarity is the color of the slot |

What we learned by drawing them:

- One mark or three, never two: two flames on a shield are horns. The one in the middle is the tallest.
- The still is the richest drawing of the loop, and the loop starts there, because shops and engines show the first one.
- At 16 a crystal is one pixel wide. With a border it becomes a tube.
- Lightning needs one direction. Points that lean to both sides look like hair.

## When it fails

| You see | Cause | Fix |
| --- | --- | --- |
| The wrong part burns, on a finished file | The command takes the largest part with the most color | `matter` with a color of the right one |
| Horns, a crown, a comb | The marks fell on the points of the shape | Another `seed` |
| An orange stick | The part had one flat tone, so its element has one too | Draw its light side and its dark side first |
| All the inventory flickers | Every item has marks | Stills in the bag; the loop only for the item that is selected |
| `near_tones` in the critique | Two steps of the ramp are almost equal beside another part | Move one of the five tones of the part |

## Adding to the engine

- Which part holds an element: `pixelai items save NAME --replace --charge KEY`. Its sheet shows the item on fire and frozen: a part that has those colors already hides the element.
  `--vessel closed` is for a bottle or a lantern, where the element stays inside, and `open` for a stone or an orb. Both take the powers. In the file, `element` says that the item is one already, such as lava.
- How an element moves: `clings` in `library/effects/themes.json`, with its size, gap and typed `shapes`. The ways are in `pixelai/enchant.py`.
- After a change, draw the same element on a long item, a round one and a bottle, at 16 and at 32, and look at them together.
