<div align="center">

# PixelAI-Tools

### Pixel art you can build, animate and inspect from the command line

**A deterministic Python toolkit for game developers and AI coding agents.** Create sprites, sprite sheets, isometric buildings, voxel sprite stacks, procedural VFX and animation from reproducible commands and JSON recipes.

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/) [![CLI](https://img.shields.io/badge/Interface-CLI-18181B?style=flat-square)](#quickstart) [![MIT](https://img.shields.io/badge/License-MIT-16A34A?style=flat-square)](LICENSE)

[**Explore the gallery**](#selected-work) · [**Get started**](#quickstart) · [**Browse commands**](#cli-toolkit-overview) · [**Use with AI agents**](#ai-agent-integration)

</div>

## Selected work

| Volumetric sprite stack | Animated character | Isometric architecture |
| :---: | :---: | :---: |
| <img src="samples/showcase/stack_car_turntable.gif" width="210" alt="Rotating voxel sprite stack of a car" /> | <img src="samples/monster_walk_v2.gif" width="160" alt="Pixel art monster walk cycle" /> | <img src="samples/showcase/stack_house_turntable.gif" width="210" alt="Rotating isometric house sprite stack" /> |
| `pixelai stack carve` | `pixelai render` | `pixelai stack ortho` |

| Procedural VFX | Multi-direction animation | Seamless terrain |
| :---: | :---: | :---: |
| <img src="samples/showcase/vfx_gem.gif" width="150" alt="Animated faceted pixel art gem" /> | <img src="samples/showcase/sdf_dolphin_8dir_animated.gif" width="250" alt="Eight-direction animated pixel art creature" /> | <img src="samples/water_grass_autotile.png" width="170" alt="Water and grass pixel art autotile" /> |
| `pixelai vfx` | `pixelai sdf` | `pixelai tilecheck` |

## Quickstart

Requires **Python 3.11+**.

```bash
git clone https://github.com/Tolgrim-arch/PixelAI-Tools.git
cd PixelAI-Tools
python -m pip install -e .
pixelai --help
pixelai vfx gem -o gem.gif --frames 16 --scale 4
```

Explore the [CLI toolkit](#cli-toolkit-overview), [agent integration](#ai-agent-integration), and the complete gallery below.

---

## Portfolio Showcase

Every asset below is generated **100% deterministically via CLI**—no external image-diffusion artifacts, no blurry upscaling, and strict adherence to crisp pixel-art readability (**Lineless Interior + 1px External Silhouette Outline** by default, or pure `--lineless` on demand).

### 1. Volumetric Sprite Stacking (Fake-3D & Articulated Rigs)
Carve 4-view orthographic sheets (`TOP`, `SIDE`, `FRONT`, `BACK`) into horizontal voxel slice strips with smoothed 3D normals, auto-detected emissive masks, PBR material channels, 16-direction baked spritesheets, turntable GIFs, and standalone HTML5 viewers.

<table>
  <tr>
    <td align="center" width="33%">
      <img src="samples/showcase/stack_car_turntable.gif" width="180" alt="Rotating Car Sprite Stack" /><br />
      <b>360° Turntable GIF</b><br />
      <sub>Beveled visual-hull carve + directional lighting</sub>
    </td>
    <td align="center" width="33%">
      <img src="samples/showcase/stack_car_16dir.png" width="220" alt="16-Direction Baked Spritesheet" /><br />
      <b>16-Direction Game Sheet</b><br />
      <sub>Engine-ready PNG + JSON metadata</sub>
    </td>
    <td align="center" width="33%">
      <img src="samples/showcase/stack_house_turntable.gif" width="180" alt="Rotating House Sprite Stack" /><br />
      <b>Isometric / Fake-3D Building</b><br />
      <sub>Auto-emissive windows & normal maps</sub>
    </td>
  </tr>
</table>

```bash
# Carve a 4-view sheet into slice strip + normals + emissive + materials + 16-dir sheet + HTML5 viewer
pixelai stack ortho car -o car_views.png --width 16 --depth 24 --height 14 --scale 4
pixelai stack carve car_views.png -o car_slices.png --slices 14 --bevel 1 --top-nose auto \
  --normals car_normals.png --emissive car_emissive.png --materials car_mat.png \
  --bake car_16dir.png --directions 16 --gif car_spin.gif --html car_viewer.html

# Export a multi-part articulated rig (tank turret, hinged chest, or rotorcraft)
pixelai stack rig tank -o out/tank_rig --html out/tank_rig/viewer.html
```

---

#### Discover commands programmatically

`pixelai commands --json` lists the installed command groups; `pixelai commands workflow preview --json` describes arguments, choices and optional flags without running the command. See the [agent CLI guide](docs/cli-para-agentes.md) for the JSON contract and a reproducible preview.


### 2. Multi-Animation Creature & Character Packs
Generate complete 13-animation creature packs (walk 4-dir, peck/graze, sleep, emotes, contact sheets, and animated showcase banners) in a single command.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="cow_gifs/itch_showcase_banner.gif" width="380" alt="Cow Pack Showcase Banner" /><br />
      <b>Complete Farm Cow Pack</b> (<code>pixelai pack</code>)
    </td>
    <td align="center" width="50%">
      <img src="chicken_gifs/itch_showcase_banner.gif" width="380" alt="Chicken Pack Showcase Banner" /><br />
      <b>Complete Farm Chicken Pack</b> (<code>pixelai pack</code>)
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="samples/farmer_walk.gif" width="120" alt="Farmer Walk" />
      <img src="samples/farmer_chop_64.gif" width="120" alt="Farmer Chop" />
      <img src="ronin_64x64.png" width="120" alt="Ronin 64x64" /><br />
      <sub><b>Characters & Action Cycles</b> (<code>farmer_walk</code>, <code>farmer_chop</code>, <code>ronin_64x64</code>)</sub>
    </td>
    <td align="center">
      <img src="samples/farmer_4dir_sheet.png" width="240" alt="Farmer 4-Direction Sheet" /><br />
      <sub><b>4-Direction Game Spritesheets</b></sub>
    </td>
  </tr>
</table>

#### Goblin salvaje · animaciones 2D

Sprites laterales de **32×32**, ampliados a **4× sin suavizado**. Cada GIF se reproduce por separado con todos sus cuadros y tiempos originales. Las vistas previas se repiten para facilitar la revisión; los bucles de juego se definen en los manifiestos.

| Animación | GIF independiente | Cuadros | Duración |
| --- | :---: | ---: | ---: |
| [Reposo](samples/goblin/animaciones/gifs/idle.gif) | ![Reposo del goblin](samples/goblin/animaciones/gifs/idle.gif) | 5 | 1,60 s |
| [Reposo agresivo](samples/goblin/animaciones/gifs/idle_agresivo.gif) | ![Reposo agresivo del goblin](samples/goblin/animaciones/gifs/idle_agresivo.gif) | 6 | 0,98 s |
| [Caminata](samples/goblin/animaciones/gifs/walk.gif) | ![Caminata del goblin](samples/goblin/animaciones/gifs/walk.gif) | 8 | 0,80 s |
| [Carrera agachada](samples/goblin/animaciones/gifs/run_crouched.gif) | ![Carrera agachada del goblin](samples/goblin/animaciones/gifs/run_crouched.gif) | 8 | 0,52 s |
| [Salto](samples/goblin/animaciones/gifs/jump.gif) | ![Salto del goblin](samples/goblin/animaciones/gifs/jump.gif) | 4 | 0,39 s |
| [Caída](samples/goblin/animaciones/gifs/fall.gif) | ![Caída del goblin](samples/goblin/animaciones/gifs/fall.gif) | 3 | 0,30 s |
| [Aterrizaje](samples/goblin/animaciones/gifs/land.gif) | ![Aterrizaje del goblin](samples/goblin/animaciones/gifs/land.gif) | 4 | 0,39 s |
| [Ataque con daga](samples/goblin/animaciones/gifs/attack.gif) | ![Ataque con daga del goblin](samples/goblin/animaciones/gifs/attack.gif) | 8 | 0,75 s |
| [Reacción a un golpe](samples/goblin/animaciones/gifs/hurt.gif) | ![Reacción a un golpe del goblin](samples/goblin/animaciones/gifs/hurt.gif) | 5 | 0,52 s |
| [Muerte](samples/goblin/animaciones/gifs/death.gif) | ![Muerte del goblin](samples/goblin/animaciones/gifs/death.gif) | 7 | 1,24 s |
| [Muerte por estallido](samples/goblin/animaciones/gifs/death_burst.gif) | ![Estallido de píxeles del goblin](samples/goblin/animaciones/gifs/death_burst.gif) | 9 | 1,32 s |

[Hojas de sprites, recetas y manifiestos](samples/goblin/animaciones/README.md). Revisa los apoyos, los agarres y los empalmes con [`pixelai motion-check`](docs/motion-check.md). El [detector de fallos `pixelai animation-check`](docs/animation-check.md) añade revisión automática de cuadros y un informe visual. Todo render de varios cuadros ejecuta el detector; usa `--qa-strict --qa-sheet revision.png` antes de entregar.

El estallido se puede reutilizar como `pixel_burst` en cualquier receta. Consulta `pixelai guide --op pixel_burst` o prueba el [cristal con una paleta propia](samples/pixel-burst/README.md).

---

### 3. Architecture, Isometric Buildings & Aesthetic Standard
PixelAI-Tools enforces a modern pixel-art aesthetic: **Lineless Interior + 1px External Silhouette Outline (`ext_outline`)** by default, with pure **`--lineless`** available for painterly styles.

<table>
  <tr>
    <td align="center" width="25%">
      <img src="farmhouse_128x128.png" width="180" alt="Farmhouse 128x128" /><br />
      <sub><b>Farmhouse (128×128)</b></sub>
    </td>
    <td align="center" width="25%">
      <img src="samples/cozy_barn_iso_v2.png" width="180" alt="Isometric Cozy Barn" /><br />
      <sub><b>Isometric Barn</b></sub>
    </td>
    <td align="center" width="25%">
      <img src="samples/castle_lineless_ext_outline.png" width="180" alt="Castle External Outline" /><br />
      <sub><b>Default: <code>ext_outline</code></b></sub>
    </td>
    <td align="center" width="25%">
      <img src="samples/castle_lineless.png" width="180" alt="Castle Pure Lineless" /><br />
      <sub><b>Optional: <code>--lineless</code></b></sub>
    </td>
  </tr>
</table>

---

### 4. Procedural Nature, Foliage & Seamless Autotiles
Organic canopy shading, fruit trees, undergrowth sheets, and Wang-16 seamless terrain autotiles with automated seam verification (`pixelai tilecheck`).

<table>
  <tr>
    <td align="center" width="25%">
      <img src="oak_128_preview.png" width="170" alt="Oak Tree 128" /><br />
      <sub><b>Oak Tree</b></sub>
    </td>
    <td align="center" width="25%">
      <img src="fruit_128_preview.png" width="170" alt="Fruit Tree 128" /><br />
      <sub><b>Orchard Tree</b></sub>
    </td>
    <td align="center" width="25%">
      <img src="nature_sheet.png" width="190" alt="Nature Props Sheet" /><br />
      <sub><b>Nature Pack Sheet</b></sub>
    </td>
    <td align="center" width="25%">
      <img src="samples/water_grass_autotile.png" width="170" alt="Water Grass Autotile" /><br />
      <sub><b>Seamless Autotile</b></sub>
    </td>
  </tr>
</table>

---

### 5. Procedural VFX, 2D Bone/IK Rigging & Post-Processing Filters
Generate animated VFX (`gem`, `hellfire`, `fire-breath`, `nova-smoke`, `beams`, `flame`, `smoke`, `flow`), deform any PNG with 2D bone/IK rigs (`pixelai rig`, `pixelai bend`), and polish sprites with composable pixel-art filters (`pixelai filter`).

<table>
  <tr>
    <td align="center" width="25%">
      <img src="samples/showcase/vfx_gem.gif" width="140" alt="Faceted Gem" /><br />
      <sub><b>Faceted Gem</b> (<code>vfx gem</code>)</sub>
    </td>
    <td align="center" width="25%">
      <img src="samples/showcase/vfx_hellfire.gif" width="140" alt="Hellfire VFX" /><br />
      <sub><b>Hellfire</b> (<code>vfx hellfire</code>)</sub>
    </td>
    <td align="center" width="25%">
      <img src="samples/demo_4_ik_bend.gif" width="140" alt="2D IK Bone Bend" /><br />
      <sub><b>2D IK & Spine Bend</b> (<code>rig</code>/<code>bend</code>)</sub>
    </td>
    <td align="center" width="25%">
      <img src="samples/demo_5_organic_fx.gif" width="140" alt="Organic FX" /><br />
      <sub><b>Organic FX</b> (<code>fx</code>)</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="samples/demo_1_cleanup.png" width="140" alt="Cleanup Filter" /><br />
      <sub><b>Orphan Cleanup</b></sub>
    </td>
    <td align="center">
      <img src="samples/demo_2_dither.png" width="140" alt="Bayer Dither" /><br />
      <sub><b>Bayer Dithering</b></sub>
    </td>
    <td align="center">
      <img src="samples/demo_3_rimlight.png" width="140" alt="Directional Rimlight" /><br />
      <sub><b>Rim Lighting</b></sub>
    </td>
    <td align="center">
      <img src="samples/demo_cli_diff.png" width="180" alt="Visual Diff QA" /><br />
      <sub><b>Pixel Diff QA</b> (<code>pixelai diff</code>)</sub>
    </td>
  </tr>
</table>


#### Caballero plateado: rig nativo 2D

<p align="center">
  <a href="samples/caballero-plateado/README.md"><img src="samples/caballero-plateado/ataque-4x.gif" width="128" height="128" alt="Caballero plateado atacando con espada" /></a>
  <a href="samples/caballero-plateado/README.md"><img src="samples/caballero-plateado/carrera-4x.gif" width="128" height="128" alt="Caballero plateado corriendo" /></a><br />
  <sub><b>32×32 px · 17 huesos · 8 clips</b> · Ataque y carrera a 4× sin suavizado</sub>
</p>

PixelBot articula casco, extremidades, espada y escudo con `bone_rig`. La [demostración reproducible](samples/caballero-plateado/README.md) incluye el daño y la caída, el rig editable y los comandos para exportar el atlas de 51 fotogramas.


#### Cascada animada

<p align="center">
  <a href="samples/cascada/cascada.gif"><img src="samples/cascada/cascada-preview-4x.gif" width="128" height="144" alt="Cascada pixel art: el agua cae y la espuma se dispersa en una poza" /></a><br />
  <sub><b>32×36 px · 8 cuadros · 720 ms por bucle</b> · Vista 4× sin suavizado</sub>
</p>

La roca queda fija mientras bajan los reflejos y se abre la espuma. [Receta editable](samples/cascada/cascada.json) · [Guía y comandos para reproducirla](samples/cascada/README.md).

---

### 6. Curated Palettes, Bitmap Typography & Blind A/B QA
Swap sprites across 14+ built-in palettes (`pixelai palette search|swap`), render crisp `3x5` / `5x7` bitmap typography for UI and itch.io banners (`pixelai text`), surgically patch pixels (`pixelai grid read|patch`), and prevent visual regressions with randomized blind A/B sheets (`pixelai ab compare|reveal`).

<table>
  <tr>
    <td align="center" width="50%">
      <img src="samples/showcase/palettes_test.png" width="320" alt="Curated Palette Swaps" /><br />
      <sub><b>Curated Palette Swaps</b> (<code>dungeon16</code>, <code>cyberpunk16</code>, <code>autumn16</code>, <code>slso8</code>)</sub>
    </td>
    <td align="center" width="50%">
      <img src="samples/showcase/ab.png" width="220" alt="Blind A/B QA Sheet" /><br />
      <sub><b>Blind A/B QA</b> (<code>pixelai ab compare</code>)</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="samples/showcase/text_cli.png" width="200" alt="Bitmap Text CLI" /><br />
      <sub><b>Bitmap Typography CLI</b> (<code>pixelai text</code>)</sub>
    </td>
    <td align="center">
      <img src="samples/showcase/text_op.png" width="200" alt="Bitmap Text JSON Op" /><br />
      <sub><b>In-Sprite UI Label</b> (<code>"op": "text"</code>)</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="samples/showcase/inspect_onion_chicken.png" width="160" alt="Animation Onion-Skinning" /><br />
      <sub><b>Onion-Skinning QA</b> (<code>pixelai inspect --onion</code>)</sub>
    </td>
    <td align="center">
      <img src="samples/showcase/text_banner_measure.png" width="240" alt="Measured Bitmap Banner" /><br />
      <sub><b>Pre-Measured Banner</b> (<code>pixelai text --measure-only</code>)</sub>
    </td>
  </tr>
</table>

---

### 7. 3D SDF Multi-Direction & Procedural Animation (`pixelai sdf`)
Model complex organic creatures and props **once** in 3D Signed Distance Fields (`capsule`, `ellipsoid`, `box`, `smooth_union`, `mirror_x`, `paint`) with per-part sinusoidal `animate` blocks, then automatically render **4-, 8-, or 16-direction** animated spritesheets with 100% silhouette, volume, and lighting consistency.

<p align="center">
  <img src="samples/showcase/sdf_dolphin_8dir_animated.gif" width="520" alt="8-Direction Simultaneously Animated 3D SDF Winged Dolphin" /><br />
  <sub><b>8-Direction Simultaneous Animation (8 dirs × 6 frames = 48 frames)</b> — <code>pixelai sdf specs/winged_dolphin_sdf.json --directions 8 --frames 6 --all-dirs</code></sub>
</p>

```bash
# Render an 8-direction (or 16-direction) animated spritesheet + simultaneous multi-dir showcase GIF
pixelai sdf specs/winged_dolphin_sdf.json --directions 8 --frames 6 --all-dirs \
  -o dolphin_8x6.png --gif dolphin_8dir_animated.gif --fps 8 --contact-scale 3
```

---

## CLI Toolkit Overview

Run `pixelai --help` or `pixelai <command> --help` for full built-in documentation.

| Category | Subcommands | What It Does |
| :--- | :--- | :--- |
| **Core Rendering** | `render`, `validate`, `schema`, `extract` | Render deterministic PNGs, spritesheets & GIFs from JSON specs; embed/extract specs inside PNG metadata. |
| **Volumetric 3D** | `stack ortho`, `stack carve`, `stack bake`, `stack view`, `stack rig` | 4-view orthographic voxel carving, slice strips, normals, emissive, PBR materials, 16-dir sheets, turntable GIFs, articulated rigs & HTML5 viewers. |
| **Animation & Rigging** | `rig`, `bend`, `gif`, `pack-frames`, `unpack`, `parallax`, `composite` | 2D bone/IK rigging, spine wave deformation, frame packing/unpacking, parallax scrolling, and multi-layer compositing. |
| **VFX & Polish** | `vfx`, `fx`, `filter`, `palette` | Procedural VFX/gems, reusable motion FX (`sheen_sweep`, `wind_sway`, `aura_glow`), pixel filters, and hue-shifted color ramps. |
| **Reference & Style DNA** | `style`, `pixelate`, `normalize` | Extract Style DNA from reference images, pixelate photos/art, and recover 1:1 native pixel grids from upscaled/AI images. |
| **Quality Assurance & Packs** | `pack`, `showcase`, `qa`, `inspect`, `diff`, `tilecheck`, `uicheck`, `sheet` | One-command animation packs, contact sheets, 11-point sprite QA, pixel-level diffing, Wang-16 tile seam checks, and 9-slice UI verification. |

---

## Quickstart

### Install
```bash
git clone https://github.com/Tolgrim-arch/PixelAI-Tools.git
cd PixelAI-Tools
python -m pip install -e .
```
*Requires Python 3.11+ and Pillow 10 or newer.*

To recover a reference image with a fixed palette directly from the CLI:

```bash
pixelai normalize input.png --reference --palette-colors "#0d2b45,#203c56,#ffecd6" -o clean.png
```

For enlarged artwork with small isolated color noise, `--color-mode majority`
selects a source color for each reconstructed cell instead of averaging colors.
It can help retain a deliberate checkerboard or dither pattern at native size.
For larger fixed palettes, `--palette-colors` and `--palette-file` accept up to
256 opaque colors; `--output-colors` can reduce to any limit from 2 to 256.
When reducing a reference image, PixelAI keeps distinct accent hues by default;
`--palette-method median` selects the older frequency-oriented reduction.
The manual grid override is available as either `--step N` or
`--pixel-size N`. If `normalize --reference` cannot verify the grid, its JSON report includes
unverified half, full and double-step options to inspect. A manual `--step`
is reported as `confidence: manual`; it is not evidence that the grid is correct.

PixelAI-Tools is the main working repository. Continue development on `master`.
The improvements developed in PixelBot have been integrated here.

For animated specs, `outline` with `auto_pad: true` adds the same one-pixel
transparent margin on all sides of every frame if any frame touches the border
at that outline stage. Runtime coordinates shift with the artwork.

### PixelBot Craft

For new PixelBot sprites, use `"style_profile": "pixelbot_craft"`. It selects
the shared `pixelbot13` palette unless you supply another, and draws
a light-directed, color-tinted one-pixel outline only on the outside of the
silhouette. Transparent holes stay open; automatic padding is shared across
frames. Use `"style": "lineless"` to keep hand-authored edges without adding
an outline pass.

```bash
pixelai guide --craft
pixelai validate samples/bistec/32-v2/crudo.json --fresh
pixelai render samples/bistec/32-v2/crudo.json -o crudo.png --fresh
```

Pixel-perfect output is the default: `craft.pixel_perfect` makes render and
validate reject partially transparent pixels in the final frames. Set it to
`false` only when the asset intentionally needs an effect such as smoke,
glow or translucent glass. For fixed-size assets, `craft.lock_canvas_size`
rejects any final frame whose size differs from the declared canvas, including
unintended outline padding. Leave a native margin or disable auto padding when
appropriate. The profile does not modify the pixels to pass these checks.

Build light and shadow as directional clusters, not rings. Lighten the
lit outline, deepen the shaded side, and use opaque bridge pixels only where
the interior shadow boundary or a curve needs them. Review at 1× first, then
use integer nearest-neighbor zoom. The [approved steak V2](samples/bistec/32-v2/README.md)
shows these techniques across four aligned 32×32 variants. Composition,
banding and material readability still require visual judgment.

Use `"craft": {"lock_silhouette": true, "subpixel_budget": 4}` for color-only
motions: every rendered frame must preserve the first frame's dimensions and
alpha mask, and may change up to four visible RGB pixels relative to it. This
is optional for walk and action cycles. The profile warns when the total
visible palette exceeds 24 colors; override with `craft.max_colors`. It never
quantizes, dithers, or blurs the art automatically. Compose light/shadow
clusters and place any intermediate colors intentionally.

For optical mixing or texture, compare a clean version and a subtly dithered one at native size. Keep smooth skin clean unless the texture is an intentional design choice.
Use `dither_pairs` for controlled two-pixel groups along a light/shadow boundary
when a checkerboard reads as noise. Supply a bridge color and its allowed
source colors. The filter rejects boundary pixels, overlapping pairs and
bridge luminance outside the source range. See
[the apple V5 recipe](samples/manzana/manzana-v5.json) and run
`pixelai guide --op dither_pairs`.


### Review the art before exporting

Use [the PixelBot creation workflow](docs/pixel-art-workflow.md) to compare a
recipe at native size, on light and dark backgrounds, and as a silhouette.
`pixelai workflow preview` builds the review sheet without a managed project;
`--against` compares a previous recipe and reports whether the occupied
silhouette changed. It does not approve the art or replace the export checks.
Use `--reference PNG` to see an inspiration image at native size on its own row;
see the [woodland mushroom study](samples/hongos-del-bosque/README.md).

### Run Your First Commands
```bash
# Discover all commands and op primitives
pixelai --help
pixelai guide --list

# Generate a rotating fake-3D car + 16-dir spritesheet + interactive viewer
pixelai stack ortho car -o car_views.png
pixelai stack carve car_views.png -o car_slices.png --bake car_16dir.png --gif car_spin.gif --html car_viewer.html

# Generate an animated procedural gem
pixelai vfx gem -o gem.gif --frames 16 --scale 4

# Inspect any sprite for bounding box, colors, islands, and edge quality
pixelai inspect farmhouse_128x128.png
```

---

## AI Agent Integration

`PixelAI-Tools` is built from the ground up for autonomous AI coding agents (**Claude Code**, **OpenAI Codex**, **Google Antigravity / Gemini CLI**).

- **Self-Documenting CLI:** Every command exposes `--help` and `--json` structured output so agents never need to guess flags or parse prose.
- **Original small sprites:** The [creation workflow](docs/original-small-sprites.md) defines a strict `creation` contract for native 16x16, 32x32 and 64x64 art. It rejects preset subject generators, imports, inherited recipes and automatic effects, and gives agents resolution-specific construction and material decisions. This is an opt-in renderer contract and the required agent workflow for new individual sprites; it cannot detect manually pasted geometry or certify artistic quality.
- **Built-in Agent Skills (`skills/`):** Dedicated domain skills cover core rendering, isometric/top-down buildings, characters, 2D articulated rigs (`skills/pixelai-articulated-rig/`), creatures, foliage, UI/HUD, tilesets, VFX, palettes, export QA, and volumetric sprite stacking (`skills/pixelai-sprite-stack/` with Godot 4, Unity, and Web Canvas 2D runtime recipes).
- **Live Guide:** Agents can query `pixelai guide --op <name>` or `pixelai schema` at any time to write valid specs on the first try.
- **Evaluation Benchmark:** `pixelai benchmark corpus --output benchmarks/corpus.json` exports 130 briefs across every managed category; `pixelai benchmark score` aggregates three-run results and reports gates by category. See [`benchmarks/README.md`](benchmarks/README.md). Targets are experimental until artifact evaluations are collected.

---

## Strengths & Limitations Analysis

Based on the codebase (`pixelai/`) and visual/QA results (`GENERATION_QUALITY.md`, `reports/commercial_catalog.json`), `PixelAI-Tools` has a clear profile of where it excels and where it struggles:

### Where It Excels (Strengths)
1. **Volumetric Sprite Stacking & Fake-3D Vehicles/Props (`stack_core.py`, `stack_render.py`, `stack_rig.py`)**
   - Carving 4-view orthographic sheets (`TOP`, `SIDE`, `FRONT`, `BACK`) into beveled voxel slice strips, 16-direction baked spritesheets, normal/emissive/PBR maps, and turntable GIFs produces crisp, consistent, engine-ready results.
2. **2:1 Isometric Architecture & Modular Buildings (`iso.py`, `building.py`, `architecture.py`)**
   - Deterministic bevels, eave shadows, gable/pyramid roofs, and runtime metadata (origin, y-sort, entrance, collision polygons) make buildings and cozy-RPG structures one of its strongest outputs.
3. **Parametric RPG Items, Gems & Procedural VFX (`items.py`, `vfx_gem.py`, `fx.py`)**
   - Faceted gems, potions, swords, shields, lanterns, and post-process motion FX (`sheen_sweep`, `sparkle_glint`, `aura_glow`, `wind_sway`) are clean, readable at 16×16/24×24/32×32, and loop seamlessly.
4. **Cozy-RPG Farm Creatures & Chibi Characters (`animals_farm.py`, `human.py`, `pack`)**
   - Integrated presets (`chicken`, `cow`, `human` 4-dir) can export 13-animation packs, emotes, and contact sheets in a single CLI command with strict silhouette control (`ext_outline` / `--lineless`).
5. **Deterministic QA, Grid Recovery & Style Normalization (`grid_detect.py`, `grid_reconstruct.py`, `pixelate.py`, `tileqa.py`)**
   - Strong tooling for recovering 1:1 native pixel grids from upscaled images, checking Wang-16 tile seams, and inspecting islands, jaggies, and loop-seam deltas.

### Where It Struggles (Limitations)
1. **Freeform / Non-Chibi Humanoid Anatomy & Dynamic Poses (`human.py`, `bone_rig.py`)**
   - Characters are tied to fixed chibi proportions and a single clothing family; 2D bone/IK rigging deforms flat pixel regions, which can introduce pixel tearing or silhouette artifacts on large rotations.
2. **Unsupported Creature Species (`animals_farm.py`)**
   - Only `cow` and `chicken` are fully integrated in the commercial pack pipeline; other species fail explicitly or require manual JSON spec authoring.
3. **Seamless Autotiles & Periodic Material Tiling (`materials.py`, `tileqa.py`)**
   - Bounded material samples (rock, soil, grass, water) use clustered motifs rather than true periodic/seamless edge synthesis, so arbitrary material patches are not automatically seamless autotiles.
4. **Complex Multi-Frame Character Animation via Raw JSON Specs**
   - Without a 3D skeletal/voxel rig, animating custom characters frame-by-frame in pure 2D JSON ops is verbose and harder to keep volumetrically consistent across angles.
5. **Complete UI Screens & Text Layout (`ui.py`, `nine_slice.py`)**
   - Generates individual 9-slice panels, buttons, slots, and bars, but does not provide a full UI layout engine or rich text rendering.
6. **GIF Alpha & Commercial Review Gate (`GENERATION_QUALITY.md`)**
   - PNGs preserve partial shadow alpha, whereas GIF exports are limited to binary transparency; several commercial sheets remain diagnostic fixtures rather than final approved deliverables.

---

## License

MIT — see [LICENSE](LICENSE).
