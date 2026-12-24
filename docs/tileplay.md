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
