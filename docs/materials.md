# Materials: what makes metal metal and bread bread

Give every part a `material`. The engine then knows how that surface answers the
light, and you only decide shape and color.

```json
{"shape": "ellipse", "cx": 16, "cy": 18, "rx": 11, "ry": 11, "color": "#cf2a34", "material": "fruit"}
```

![Every material on a round, a faceted and a prism solid](https://raw.githubusercontent.com/Tolgrim-arch/PixelAI-Tools/master/samples/materials/materials.png)

`pixelai items --materials -o sheet.png` draws this sheet and returns a color that suits each one.

This page is for 32x32. Items at 16x16 are typed by tones: see [small items](small-items.md).

## Choose the material

| `material` | Use it for | What the engine does |
| --- | --- | --- |
| `metal` | Steel, gold, copper; the color decides which | Alternates light and dark bands like a mirror, bright worn edges, reflected light below |
| `glass` | Bottles, jars, lenses | Pale body, bright rim, small window glint |
| `liquid` | Potion, honey, water inside a glass | Bright surface line, dark top, glow at the bottom, bubbles |
| `gem` | Orbs, pearls, cabochons, cut stones | Dark under the glint and glowing on the far side, where the light comes out |
| `crystal` | Shards, ice, magic blades | Three hard planes, a bright edge and a tip full of light |
| `wood` | Handles, crates, bows, planks | Grain lines along the part, each with a lit neighbor |
| `stone` | Rocks, ore, ruins | Flat planes that meet in worn edges, chips |
| `leather` | Boots, book covers, straps, painted cases | Soft uneven tones, worn edge, scuffs |
| `cloth` | Hats, flags, capes, leaves | Low contrast, colored shadows, folds along the part |
| `paper` | Pages, maps, labels | Almost flat, peach shadows |
| `fruit` | Apples, mushroom caps, vegetables | Saturated shadow, reflected light, wet glint |
| `baked` | Bread, cheese, cork, cake | Pores, crusty tone edges, orange shadows |
| `meat` | Steak, ham, tongue | Mottled, one wet glint |
| `bone` | Bone, horn, ivory, foam, cream | Bright, few tones, warm shadows |

Common names such as `steel`, `gold`, `ruby`, `ice`, `bread` and `rock` also work.
Skin, eyes, flames and emblems take no material: use `finish`, or `form: flat`.
Walls, roofs, wicker, scales and fur use a [`texture`](shading.md#textures) instead.
A part has a material or a texture, never both.

## Choose the form

| Form | For |
| --- | --- |
| `round` (default) | Any volume |
| `cylinder` | Handles, cans, barrels |
| `ridge` | Blades: a lit plane, a dark plane and a bright cutting edge |
| `facets` (default of `stone`) | Rocks, nuggets, rough gems. `facets: 0.6-1.6` sizes the planes |
| `shard` (default of `crystal`) | Crystals. `axis: [foot, tip]` |
| `face` | One flat plane of a solid, such as a label or a book spine |
| `"shape": "prism"` | Anything with corners in 3/4 view |

```json
{"shape": "prism", "id": "bar", "points": [[7, 12], [18.6, 15], [22.6, 28], [1.6, 22.6]], "depth": [8.4, -7.6], "color": "#e0a030", "material": "metal"}
```

- `points` draw the near face and `depth` pushes it back. Top, front and side get their own light and a bright line where they meet.
- Round things in 3/4 are a `drum`, not a rectangle with an ellipse on top:

```json
{"shape": "drum", "id": "can", "foot": [15, 28], "top": [15, 11], "r": 10, "color": "tin", "material": "metal"},
{"shape": "ring", "of": "can", "at": 0.42, "width": 10, "color": "label", "material": "paper"}
```

  `top` is the end the viewer sees, so a barrel on its side has it at the lower left. `belly` swells the middle,
  `hollow: true` opens the end, `cap` gives it another color. A `ring` follows the curve; `span: [-0.6, 0.2]` keeps a part of it.
- Rope, braids, wrapped grips and candy stripes are a line and its `wrap`, never seams typed one by one: those drift and pile up on the curves, and read as noise.

```json
{"shape": "loop", "id": "coil", "cx": 15, "cy": 14, "rx": 10, "ry": 6, "width": 6, "color": "rope", "material": "cloth", "form": "flat"},
{"shape": "wrap", "of": "coil", "step": 6, "tone": -2},
{"shape": "loop", "cx": 15, "cy": 14, "rx": 8.5, "ry": 5.4, "arc": [195, 300], "width": 1.6, "tone": 1, "on": "coil"}
```

  A `loop` is a stroke around an ellipse: a hoop, a handle, a chain link, a coil. `arc` keeps a stretch of it, from 0 at the right to 90 at the bottom.
  A `wrap` goes over an earlier `stroke` or `loop`; with a `color` it paints stripes. The third line is the light of the coil: a thin loop on its upper left.
- Ribs and lobes (pumpkin, melon, shell, tent): one round body, seams with `tone: -2` from pole to pole, and a short `tone: 1` stroke on the lit
  side of each lobe. One ellipse per lobe melts into a single ball.
- Little things that overlap (grains, scales, petals) have no room for light of their own. Draw each one as a stroke of the dark color and a narrower one
  over it, from the far ones to the near ones, all with `"form": "flat", "cast": false`.
- Equal little marks (rivets, pips, studs, eyes) are ellipses. Under 6 pixels an ellipse takes a whole number of pixels, so they come out equal wherever they fall.
- A flat plate (a gear, a sign) takes its light from two polygons drawn on it: `tone: 1` over the upper left corner and `tone: -1` over the lower right one.
  Without them the critique reports `value_range`.
- A part 1 or 2 pixels wide (a post, a hoop, a handle) has no room for grain or glints: a `material` there breaks it
  into loose pixels. Give it `finish: "matte"` or `form: "flat"` and keep the material for the big parts.
- `facing: "top"` when the points draw the top, as in a book or a plank seen from above; `depth` then goes down.
- `taper` scales the far face: 0.85 for a cork or a lid, 0.45 for a wedge of cheese.
- Draw on one side with `"on": "bar.front"` (`front`, `top`, `bottom`, `left`, `right`; `side` is the shaded one).
- `vein: "#ff7a1c"` lights the cracks of a faceted stone: lava, runes, magic ore.
- `seed` gives another layout of planes and grain. Change it when an edge falls in a bad place.

## Common objects

| Object | Parts, back to front |
| --- | --- |
| Potion | `glass` polygon; `inset` of it in `liquid` with `below`; two `tone: 2` marks on the shoulder; `baked` cork; `glass` lip |
| Ingot, crate, radio | One `prism`, then marks `on` its faces |
| Closed book | `prism` cover, `paper` prism, `prism` cover, all with `facing: "top"`; the spine as a `face` |
| Crystal cluster | Four or five `crystal` polygons with different `axis`; a low `stone` in front of their feet |
| Rock or coal | Three overlapping `stone` polygons with different `seed` |
| Ore | The rock, then small `metal` or `gem` polygons with `form: facets` |
| Sword | `ridge` blade in `metal`; a wide guard; `leather` grip with two `tone: -1` wraps |
| Can, jar, barrel, tower | One `drum`, then a `ring` for each hoop or label |
| Coil of rope | From the lowest turn up: a `loop`, its `wrap`, a dark line under it; a loose end, so that it is not a basket |

`pixelai new "potion" -o p/` and the other recipes are these constructions, ready to read.

## Why it works

Smooth shading in another color is what makes a sprite look like plastic. These
are the differences found in professional icon sheets after recovering their real
pixel grid:

1. **The order of tones names the material.** Bread rises once from dark to light. Metal goes light, dark, light. A gem is dark where a ball is bright.
2. **Planes beat gradients.** An ingot is three flat values and one bright line. The line does more work than any gradient.
3. **Tone edges are broken by grain.** Along the wood, across the cloth, in pores on bread. Never one clean curve.
4. **Shadows change hue and keep their color.** Gold goes through orange to brown, red to wine, blue to violet. Graying them looks dirty.
5. **Edges are worn in runs.** Bright for a few pixels, then nothing. A complete outline of light looks like a sticker.
6. **Dark things reflect.** One or two pixels of light on the far edge separate the form from the border.
7. **Glints are compact and rare.** One spot and one spark, only on wet, polished or clear surfaces.

### What artists say about surfaces

| Surface | Lesson | Who says it | What you do with it |
| --- | --- | --- | --- |
| Metal | Its light is colder and less saturated than the metal, its dark is warmer. The highlight is narrow and sits next to a dark tone | [Pedro Medeiros](https://saint11.art/blog/pixel-art-tutorials/), Celeste | Never a wide soft highlight: that is satin or plastic. One bright line against a dark one |
| Gem | Facet by facet | Pedro Medeiros | One flat tone for each, and two neighbors never share it. Add glints only when the facets read |
| Wood | Big shapes first, and no strong highlight | Pedro Medeiros | Boards, then a few lines of grain. A shine never crosses it |
| Rock | Large clean areas, few colors in the details, no loose pixels | Pedro Medeiros | Three planes and two chips. If it looks sandy, delete marks |
| Ice | A glow inside, cracks and light from behind | Pedro Medeiros | `crystal`. Keep the light tones inside the body and one bright edge at the back; two cracks, no more |
| Slime, jelly | One small hard highlight and no sharp corners | Pedro Medeiros | `liquid` or `gem` in one or two big round parts |
| Food | The same few colors for all of it, and an outline. With too many colors it looks like "down scaled photos" | [Raymond Schlitter](https://www.slynyrd.com/blog/2020/9/30/pixelblog-30-food), Slynyrd | One ramp for crust, one for meat and one for cream in the whole menu. "If you're not getting hungry", redraw it |
| Anything polished, in motion | The shine is a slanted band with hard edges: thin, wide and thin again | Pedro Medeiros | `pixelai fx sprite.png -e sheen_sweep -o shine.gif`. It borrows the tones of the sprite and skips wood and leather |

If a result still looks flat, check the design before the material: one big part
with nothing on it, a front view, or neighbors with the same value.

## Changing the engine

`pixelai/material_shading.py` holds one `Material` per row of the first table:
`body` and `plane` list (tone, share of area) from the far side to the lit one. To add
a material, add its row and a sample color in `item_library.MATERIAL_SAMPLES`; the
tests then cover it. Render `pixelai items` before and after, because every recipe
uses these values.
