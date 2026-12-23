---
name: pixelai-sprite-stack
description: Volumetric sprite stacking (fake-3D) CLI workflow in PixelAI-Tools. Use when creating rotating pixel-art models, isometric/fake-3D vehicles, buildings, trees, or multi-directional sprite packs (e.g., 16-angle spritesheets for game engines or itch.io).
---

# PixelAI-Tools: Volumetric Sprite Stacking (`pixelai stack`)

Use `pixelai stack` whenever the user asks for:
- A rotating 3D-style pixel-art asset (vehicles, buildings, crates, barrels, trees, pillars, props).
- Multi-directional spritesheets (8, 16, or 32 angles) ready for game engines or commercial asset packs (e.g., itch.io).
- A voxel slice strip PNG + normal map + emissive mask + interactive HTML5 turntable viewer.

## Choosing a one-pixel outline for any stack

Use `--outline neutral` for local shading, `--outline warm` for a warmer edge, or `--outline cool` for cooler shadows. Each samples the darkest touching surface after projection and before integer zoom. Inspect the silhouette at 1× on light and dark backgrounds. Use `classic` for fixed dark ink. Choose one tone or use `--lineless` alone on carve, bake or rig.

```sh
pixelai stack ortho car -o views.png --width 16 --depth 24 --height 12 --scale 2
pixelai stack carve views.png -o layers.png --slices 12 --dark-thresh 0 --outline warm --preview check.png --bake warm.png
pixelai stack bake layers.png --slices 12 --outline cool -o cool.png --gif cool.gif --meta cool.json
pixelai stack rig chest -o chest --outline neutral --bake chest.png
pixelai stack rig --from-manifest chest/rig.json --outline warm --gif chest-warm.gif
pixelai stack animate --preset compact -o hero --outline cool
```

These options affect rendered PNGs, diagnostic rotations and GIFs. Raw strips, material maps and the separate HTML viewers stay unchanged. Pass the tone again when baking a raw strip. New rigs created with `stack rig` save the choice in rig.json. Overrides on existing rigs and animation exports apply to that export only. Without a choice the renderer uses the manifest setting or falls back to classic.

## End-to-End Agent Workflow

### 1. Obtain or Generate a 4-View Orthographic Sheet
The input sheet must contain **4 orthographic views** (`TOP`, `SIDE`, `FRONT`, `BACK`) in a clean `1x4` horizontal row or `2x2` grid on a flat solid or transparent background:
- **TOP:** looking straight down, front pointing DOWN (`--top-nose down`).
- **SIDE:** front pointing LEFT (`--side-nose left`, or pass `--side-nose right` if facing right).
- **FRONT & BACK:** matching height with SIDE and matching width with TOP.

To bootstrap a clean 4-view sheet from a built-in preset (`crate`, `barrel`,
`car`, `house`, `tree`, `pillar`, `sailboat`):
```bash
pixelai stack ortho car -o car_views.png --width 16 --depth 22 --height 14 --scale 4
```

### 2. Carve into Voxel Slice Strip (+ Normals, Emissive, QA Check Sheet & HTML Viewer)
```bash
pixelai stack carve car_views.png -o car_slices.png \
  --slices 14 --bevel 1 --shade 0.2 --colors 24 \
  --normals car_normals.png \
  --emissive car_emissive.png \
  --preview car_check.png \
  --html car_viewer.html
```

Key flags:
- `--slices N`: target vertical slice count (`15-20` chunky, `32-48` hi-bit, `0` keeps raw height).
- `--round`: clips each slice to the ellipse described by SIDE/FRONT spans (use for barrels, pots, towers, trees; leave off for boxy vehicles/crates).
- `--bevel N`: chamfers harsh 3-axis outer box corners without eroding flat walls or thin 1-2px details.
- `--colors N`: shared palette quantization across all 4 views (`0` keeps all colors).
- `--top-nose {auto,down,up}`: orientation of TOP view (`auto` matches TOP against SIDE automatically).
- `--materials PATH`: exports a PBR material-channel slice strip (`R=id*85`, `G=roughness`, `B=metallic`) for matte/satin/chrome/glass shaders.
- `--normals PATH`: exports smoothed 3D normal-map slice strip for directional lighting.
- `--emissive PATH`: exports auto-detected luminous accent mask (headlights, lamps, screens).
- `--lineless`: pure lineless output (default is PixelAI-Tools' mandatory `ext_outline`: lineless interior + 1px external silhouette outline).
- **Thin-feature QA:** `pixelai stack carve` automatically detects 1px-thin vertical runs (`thin_run_warnings` in `--json` / stderr warning) that would blink during rotation—widen poles, antennas, or ropes to `>= 2px`.

### 3. Bake Multi-Directional Spritesheets & Turntable GIFs
```bash
pixelai stack bake car_slices.png --slices 14 -o car_16dir.png \
  --directions 16 --cols 4 --squash 0.5 --spacing 1.0 --scale 2 \
  --normals car_normals.png --emissive car_emissive.png --materials car_materials.png \
  --meta car_16dir.json --gif car_spin.gif --html car_viewer.html
```

### 4. Multi-Part Articulated Rigs (`pixelai stack rig`)
For rotating turrets over hulls, hinged chests, or spinning rotors, export a multi-part rig (`rig.json` + per-part albedo/normal/emissive/material strips + optional 2D `DecalSpec` planes + interactive rig viewer), bake a depth-buffered multi-directional spritesheet, or render an animated 360° turntable GIF directly from a preset or custom `rig.json` manifest:
```bash
# Export preset + viewer + depth-buffered 16-direction spritesheet + animated GIF
pixelai stack rig tank -o out/tank_rig --html out/tank_rig/viewer.html \
  --bake out/tank_16dir.png --directions 16 \
  --gif out/tank_spin.gif --gif-frames 24 --animate-hinges

# View, bake, or animate any custom rig.json manifest
pixelai stack rig --from-manifest out/tank_rig/rig.json \
  --html out/tank_rig/viewer.html --bake out/tank_16dir.png \
  --gif out/tank_spin.gif --animate-hinges
```
Built-in presets: `tank`, `chest`, `rotorcraft`.
Python sculpting helpers in `pixelai.stack_core.VoxelVolume`: `fill_box`, `rrect_prism`, `cylinder`, `sphere`, `sphere_compensated` (pitch-squash compensated Z radius), `from_slice_strip`, `tube`, `foliage_tuft`, `engrave`, `bevel_edges`, `shade_surface`, and `apply_patina`.

### 5. Automated Strip QA (`pixelai stack qa`)
Before baking or packaging assets for sale, audit any horizontal slice strip for width divisibility, empty layers, off-axis XY centroid drift (which causes rotational wobble), and 1px-thin blinking runs:
```bash
pixelai stack qa car_slices.png --slices 14 --strict --json
```

### 6. Standalone Interactive Viewer & Engine Integration
```bash
pixelai stack view car_slices.png --slices 14 -o car_viewer.html --normals car_normals.png --emissive car_emissive.png --materials car_materials.png
```
The generated `.html` file is 100% self-contained (all PNGs inlined as base64) and includes:
- **Modes:** Turntable, Exploded, Slice Scan, **Wind** sway, **Shatter** & rebuild, **Play (Drive)** (WASD/Arrow keys on an infinite scrolling perspective grid with dust puffs), and **Scene** (multi-prop diorama with `+ Add Prop` PNG loading and unified Y-sorting).
- **Lighting & Weather:** Real-time normal-map + PBR material diffuse/specular shading, **Time of Day** (Day / Sunset / Night with emissive glow), draggable sun azimuth (`Shift+drag`) with projected ground shadow, and **Weather** (Rain streaks & ripples, Snow with `normZ` snow-cap accumulation).
- **Drop & Export:** Drag-and-drop any horizontal slice-strip PNG onto the canvas, one-click **Export 16-Dir PNG**, and **Record 360° WebM**.
- **QA Check Sheet (`--preview`):** Includes 4 extracted views, 8-angle 360° seam sweep, Exploded view, and **1:1 Light / Dark** delivery-size readability tiles.

For runtime integration into **Web Canvas 2D, React, Phaser 3, Godot 4, or Unity**, see `references/engines.md`.
