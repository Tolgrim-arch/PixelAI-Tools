# Test terrain at game scale

![A compact character crossing two bridges in a river meadow](../samples/tileplay/meadow.gif)

Run from the repository root. Give each run a new output directory. Open play.html offline, move with WASD, arrow keys or a held pointer, and toggle grid, collision overlay, bare terrain or follow camera. The red mask tests a single ground anchor. Use walk.gif for the automated loop.

```sh
pixelai tileplay -o meadow
pixelai tileplay --overview --scale 2 -o overview
pixelai tileplay samples/orilla-de-pizarra/shore.json --grid -o slate
pixelai tileplay samples/tiles-wrap/grass.json --mode repeat -o grass
pixelai tileplay samples/tiles-variants/grass-variants.json --mode variants --tile-size 24 --token G -o mix
```

## Inputs

Use a PNG or a single-frame PixelAI JSON recipe. The built-in meadow generates two independent 16 px Wang atlases for water and paths. External tiles use the same 24×17 course with the decorative meadow removed. Test new art with the same seed, camera and actor, then change the seed to check variation.

- **wang16** expects a 4×4 atlas with NW, NE, SE and SW corner bits 1, 2, 4 and 8. The river uses all 16 masks. The inner material acts as a barrier with two walkable bridges. Collisions approximate the interpolated corner field and can differ from a custom artist's shoreline.
- **repeat** tests one square tile on open ground. Inspect the shifted seam views in qa/.
- **variants** expects a tightly packed sheet of up to 64 interchangeable square cells. Specify `--tile-size`. For orthogonal recipes, `--token G` extracts the base and alternatives from the first matching tilemap. The stress test samples uniformly regardless of production weights. pairs.json contains both axes of the ordered pair table.

Tiles can be 8–64 px. Use `--actor @humanoid`, `--actor @mannequin` or a stack animation.json to replace the compact mannequin. Use `--slot` for preset character size. GIFs use 60 ms ticks. Adjust `--frames` to change the lap duration and `--scale` for integer zoom. The grid option applies to the GIF. The viewer has independent controls.

## Review and reuse

1. Read `--json` or map.json for coverage and QA. Each Wang atlas tests 128 legal edge pairs and 512 corner arrangements. Different edge colors can be intentional. Watch for visible lines and repeated motifs even when the edge checks are clean.
2. Compare terrain.png with map.png at 1×. Check corners, depth cues, sprite contrast and the crossing points on both bridges. Use the qa/ and road-qa/ images to locate tile defects. For the sample, atlas.png and road.png can each be tested again as standalone Wang sheets.
3. Import level.tmj into Tiled alongside its PNGs. Ground and optional road layers use editable tile IDs. Props are a separate image layer. blocked.png is a standalone pixel mask with white for blocked and black for open. Update it separately after map edits. The exported level contains no engine-specific movement code.

## Projected and themed courses

```sh
pixelai tileplay --mode blob47 --frames 160 --overview --scale 2 -o islands
pixelai tileplay --mode iso --frames 96 --overview --scale 2 -o terraces
pixelai tileplay --mode hex --frames 128 --overview --scale 2 -o lagoon
pixelai tileplay --mode city --frames 160 --overview --scale 2 -o crossing
pixelai tileplay --mode interior --frames 160 --overview --scale 2 -o workshop
pixelai tileplay --mode dungeon --frames 160 --overview --scale 2 -o vault
pixelai tileplay terraces/atlas.png --mode iso --tile-size 16 --grid -o imported
```

Run without an input first to get the template PNGs. New courses use cells of 8–48 px in multiples of four. Supply a tightly packed row-major atlas, single-frame or animated PixelAI recipe, GIF, APNG or animated WebP. Up to 32 complete atlas frames share the same layout. Set `--hold 4` for four 60 ms ticks per atlas frame. File delays are overridden. Choose a lap length divisible by the total animation period. Use `--replace 2` with a single animated water tile to test just that slot against a static template. The built-in scenery adds props on top of the tiles. External inputs omit those accents so the supplied pixels can be inspected.

- **blob47** uses clockwise bits N=1, NE=2, E=4 through NW=128. Each diagonal requires both incident cardinal neighbors. The 47 normalized masks are sorted numerically. See `order` in map.json. ID 47 is the background, optional for a 47-cell sheet. Every non-water token connects. neighborhoods.png shows every center tile with its eight neighbors. The report checks 338 ordered, oriented pairs of connected tiles per frame, including combinations absent from the route.
- **iso** uses transparent 2:1 diamonds, 32×16 by default. **hex** uses point-up cells within a square, 24×24 by default, with odd rows shifted right by half a cell. Horizontal and diagonal neighbors form a six-way graph. The alpha diagnostic reports holes and spills against the expected footprint before clipping. Edge comparisons use touching pixels on the unraised lattice.
- **city**, **interior** and **dungeon** use square cells. They share the projected courses' zero-based IDs in this order: floor, path, water, wall, lamp, foliage, doorway, furniture, accent, pillar. The corresponding tokens are `.=~#*+DB:O`. Water, walls, lamps, foliage, furniture and pillars block movement. Open doors connect rooms. Raised surfaces and high obstacles use depth ordering.

To replace the plan, supply `--layout plan.json` with rectangular `rows`, zero-based `stops` and optional `heights` from 0 to 5. The example below has an open doorway, a short ramp and a pillar. Steps above one level are impassable. The GIF follows shortest paths between stops and returns to the first one.

```json
{"rows":[".....","..D..",".O..."],"stops":[[0,0],[4,2]],"heights":[[0,1,1,1,0],[0,0,1,0,0],[0,0,0,0,0]]}
```

Open play.html locally to select destinations, use WASD or display the navigation graph. These courses export map.json with the grid and actual path, inspection.json with edge differences, footprint mismatches, horizontal four-tile runs and tile changes including the loop seam, and walk.gif. A color change at a doorway or a repeated road cell can be intentional. Compare the atlas and actual scene before editing. The original meadow's TMJ and pixel collision mask are specific to its orthogonal workflow.

| Coast | Terraces | Lagoon |
|---|---|---|
| ![Blob47](../samples/tileplay/courses/blob47.gif) | ![Isometric](../samples/tileplay/courses/iso.gif) | ![Hex](../samples/tileplay/courses/hex.gif) |
| ![Street](../samples/tileplay/courses/city.gif) | ![Rooms](../samples/tileplay/courses/interior.gif) | ![Dungeon](../samples/tileplay/courses/dungeon.gif) |

## Side-view platform course

![Automatic jump and slope test](../samples/tileplay/courses/platform.gif)

```sh
pixelai tileplay --mode platform --frames 176 --overview --scale 2 -o hills
pixelai tileplay --mode platform --frames 176 --slot 32 -o chase
pixelai tileplay hills/atlas.png --mode platform --tile-size 16 --grid -o contact
```

Use A/D or the arrow keys and Space in play.html. On touchscreens hold a direction and tap the jump button. Falling resets the player. Toggle the collision profile to inspect the ground. The automatic return trip records jumps and landings using 12 integration steps per 60 ms simulation tick. The default course takes 176 simulation ticks. Changing the GIF frame count resamples that trajectory.

Supply a row-major atlas with square cells of 8–32 px. Use IDs 0–5 for solid turf, rising slope, falling slope, earth, animated waterline and underwater fill. Optional cells 6 and 7 vary the earth texture. Use `--replace 1` to inspect a single rising slope. Mismatches between tile alpha and the intended contact profile are listed in map.json. The controller tests a single foot anchor against a heightfield. It does not simulate ceilings, moving platforms or other actors.

For a custom `--layout`, use a JSON object such as `{"row":8,"profile":"..../...~~...\\...."}`. Each dot is flat, slash rises by one cell, backslash descends and tilde is a gap. Keep the surface within rows 4–9 and leave at least two flat cells at both ends. The automatic run rejects gaps it cannot land across. Review the events and poses in map.json before adjusting the map.

### Dusk valley
The built-in platform course paints rock formations and roots across cell boundaries.
For each animation frame t, read the zero-based rows in `terrain.json` (frames[t]),
crop IDs from `terrain-{t}.png` (16 columns), and alpha composite over `sky.png`.
The six collision roles in atlas.png remain a separate authoring template. Supplying
a custom source disables the valley terrain pass so imported pixels stay visible.

With the default platform controller, @compact and @mannequin use an additional eight-pose
articulated jump clip. The scripted run anticipates known takeoffs. The live
controller reacts immediately to input and picks airborne poses by vertical speed.
The GIF records pose indices in map.json under jump_frames. Other actors keep
playing their own animation. Use stack animate --preset compact --clip jump
to inspect the rig independently.

### Contextual course art
The native hex, isometric and Blob47 fixtures shade water by shoreline distance
after assembly, with waves in world coordinates. Grass patches cross tile borders.
Use --grid to expose cell boundaries. The native city, interior and dungeon share
quantized light falloff around fixtures and use different furniture and masonry.
Imported atlases bypass this styling. Inspect map.png for the assembled finish
and atlas.png for the underlying connection tests.

The platform mannequins automatically use a running stride on flat ground plus ascent and descent clips generated by a
two-bone solver in the sagittal plane. The controller selects these on 1:1 slopes
and advances them by horizontal distance. The visual contact pass samples the
opaque bottom of each sprite column against the collision profile. This keeps
the rendered silhouette out of the ground without changing the simulated path.
Joint limits may shorten a stride. Custom sprites retain their original clips.
The native follow GIF moves the sky at 42% of camera travel. Overview and imported terrain remain fixed.

### Art review for agents
Every course above (including platform) emits review.png. Clockwise from
the upper left it shows the assembled first frame, luminance, maximum channel
change from frame zero and isolated colors in pink. Inspect at 1x, then zoom
with nearest-neighbor. Check silhouettes.png for merged limbs and clipped edges.
review.json reports exact duplicates among non-flat n-by-n windows on a fixed
grid, not semantic tile duplicates. Compare only identical layouts and sizes.
A singleton lacks a matching four-connected neighbor. Check diagonals, lights,
flowers and eyes by hand before removing anything. The detector excludes the
one-pixel outer border. Counts are signals for review, never scores. Valley
generation consolidates low-contrast fragments before packing the terrain,
preserving transparency and diagonal runs. External art is never filtered.

### Shared color direction
On the seven themed modes, use --light native (default), honey, moonlight or
frost. Each option maps luminance through an eight-stop ramp mixed with the
original RGB and shares the result across environment and actor clips.
Honey retains extra cyan to separate water from paths. light.json records
the ramp before blending. This is a palette treatment. Geometry, depth masks,
collision, source files and the ungraded connectivity atlas remain unchanged.

### The Ember Stag · medieval tavern

![Tavern walkthrough](../samples/tileplay/courses/tavern.gif)

Use the interior preset with a 16 px grid. The original rooms remain available
when omitting --tavern. Use a fresh directory for each render.

```sh
python -m pixelai tileplay --mode interior --tavern --actor @traveler --slot 32 --overview --scale 2 --frames 256 -o inn
python -m pixelai tileplay --mode interior --tavern --actor @traveler --slot 32 --layout inn/furniture.json --frames 256 --scale 3 -o visit
```

Edit items in furniture.json to move furniture. Each entry is [name,x,y] with
zero-based coordinates for the leftmost cell of the footprint. Choose names
from rects. Set stops to a list of reachable [x,y] cells. The 21×13 room
accepts objects in columns 1–19 and rows 1–11. Each footprint spans one row
and sprite width divided by 16 columns. Navigation and occlusion are rebuilt.
The renderer rejects overlaps and impossible routes. This preset uses its own
atlas and does not accept --replace or an external source.

* atlas.png holds ten floor tiles in five columns. ids gives the base tile indices.
* room.png includes the empty room, wall trim and rug borders.
* furniture-0.png through furniture-3.png share rects in [left,top,width,height]
  pixels. Draw from back to front at (16x,16y) over room.png, which already
  includes 32 px of top padding. objects/ holds individual frame-zero cutouts.
* map.png also includes shadows and light. play.html supports clicking walkable
  cells or using WASD. map.json marks furniture cells with B.

The tavern-only `--actor @traveler` option dresses a fresh compact rig in wool
and leather and exports it under traveler/. Omit it for the porcelain mannequin.
The default layout groups storage, dining, music and service around an open
hearth rug. When a chair sits beside a single table, card table or feast,
its back automatically faces away from that surface. The exported items record
the resolved chair or chair_left sprite, including for older layouts.

### Reviewing a furnished room
Compare the whole room at 1× with the extracted furniture on a neutral ground.
Repeatable props should not contain unique landmarks such as a moon. Check
seats against the direction and height of their tables, keep visible supports
under freestanding objects and use the same edge, bevel and metal ramps.
Check the contact row through every animation phase. Compare the decoded GIF
with map.png away from the actor, especially tiny accents such as the leaves,
bottles and clothing. A palette dominated by floor colors can hide those details.
