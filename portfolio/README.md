# PixelAI-Tools Portfolio

[Project README](../README.md) · [Complete asset catalog](CATALOG.md) · [Showcase and commands](../docs/SHOWCASE.md)

PixelAI-Tools creates reproducible pixel art through a deterministic CLI. This
portfolio highlights selected sprites, animations, sprite stacks, environments,
and visual effects generated with the project.

<p align="center">
  <img src="../samples/showcase/pixelai-tools-banner.gif" width="900" alt="PixelAI-Tools showcase banner with animated sprite-stack and character art" />
</p>

## Featured work

| Cobalt GT #07 assembly | Red apple sprite stack |
| :---: | :---: |
| <a href="../samples/blue-gt-stack/assembly.gif"><img src="../samples/blue-gt-stack/assembly.gif" width="320" alt="Eight Cobalt GT parts assemble into a blue race car before a full 360-degree turn" /></a> | <a href="../samples/manzana-stack/giro.gif"><img src="../samples/manzana-stack/giro.gif" width="210" alt="Rotating red apple with a colored outline and Bayer-dithered shadows" /></a> |
| [Build recipe and 16-direction sheet](../samples/blue-gt-stack/) | [22-layer stack and 2×2 Bayer dithering](../samples/manzana-stack/) |

| Winged dolphin | Sailboat sprite stack |
| :---: | :---: |
| <a href="../samples/showcase/sdf_dolphin_8dir_animated.gif"><img src="../samples/showcase/sdf_dolphin_8dir_animated.gif" width="320" alt="Winged dolphin animated in eight directions" /></a> | <a href="../output/sailboat/sailboat-spin.gif"><img src="../output/sailboat/sailboat-spin.gif" width="200" alt="Pixel-art sailboat completing a full turn" /></a> |
| [Source recipe](../specs/winged_dolphin_sdf.json) · [Rebuild command](../docs/SHOWCASE.md#7-3d-sdf-multi-direction--procedural-animation-pixelai-sdf) | [16-direction sheet](../output/sailboat/sailboat-16dir.png) · [Review sheet](../output/sailboat/sailboat-preview.png) |

### Red potion

<p align="center">
  <a href="../samples/red-potion-stack/turntable.gif"><img src="../samples/red-potion-stack/turntable.gif" width="130" alt="A red potion in a clear glass flask rotating on a fixed baseline" /></a><br />
  Clear glass, ruby liquid, and material-colored outlines · <a href="../samples/red-potion-stack/">Build recipe</a>
</p>

### Magenta crystal vein

<p align="center">
  <a href="../samples/magenta-crystal-vein/veta-magenta-capas-1x1.gif"><img src="../samples/magenta-crystal-vein/veta-magenta-capas-1x1.gif" width="300" alt="A natural magenta crystal vein assembles from 31 horizontal layers before rotating twice" /></a><br />
  31-layer vertical assembly · Two full turns · <a href="../samples/magenta-crystal-vein/">Editable stack and build recipe</a>
</p>

## Sprite stacks and turntables

| Rotating car stack | Isometric house stack |
| :---: | :---: |
| <img src="../samples/showcase/stack_car_turntable.gif" width="250" alt="Pixel-art car rotating in a sprite-stack turntable" /> | <img src="../samples/showcase/stack_house_turntable.gif" width="250" alt="Pixel-art house rotating in a sprite-stack turntable" /> |
| [16-direction car sheet](../samples/showcase/stack_car_16dir.png) | Built with `pixelai stack` |

## Characters and creatures

| Four-direction farmer | Knight attack animation |
| :---: | :---: |
| <img src="../samples/farmer_4dir_sheet.png" width="220" alt="Farmer character spritesheet facing four directions" /> | <img src="../samples/caballero-plateado/ataque-4x.gif" width="150" alt="Silver knight performing a pixel-art sword attack" /> |
| `pixelai render` | `pixelai rig` |

## Worlds and environments

| Farmhouse | Isometric barn | Castle styles |
| :---: | :---: | :---: |
| <img src="../farmhouse_128x128.png" width="190" alt="Detailed pixel-art farmhouse" /> | <img src="../samples/cozy_barn_iso_v2.png" width="190" alt="Cozy isometric pixel-art barn" /> | <img src="../samples/castle_lineless_ext_outline.png" width="170" alt="Pixel-art castle with an external silhouette outline" /> |

## Nature and tiles

| Oak tree | Orchard tree | Seamless water and grass tiles |
| :---: | :---: | :---: |
| <img src="../oak_128_preview.png" width="170" alt="Pixel-art oak tree" /> | <img src="../fruit_128_preview.png" width="170" alt="Pixel-art fruit tree" /> | <img src="../samples/water_grass_autotile.png" width="220" alt="Seamless pixel-art water and grass autotile atlas" /> |

## Effects, palettes, and visual QA

| Faceted gem effect | Hellfire effect | Palette variations | Blind A/B review |
| :---: | :---: | :---: | :---: |
| <img src="../samples/showcase/vfx_gem.gif" width="150" alt="Animated faceted pixel-art gem effect" /> | <img src="../samples/showcase/vfx_hellfire.gif" width="150" alt="Animated pixel-art hellfire effect" /> | <img src="../samples/showcase/palettes_test.png" width="220" alt="Pixel-art palette variations" /> | <img src="../samples/showcase/ab.png" width="220" alt="Blind A/B visual comparison sheet" /> |
| `pixelai vfx gem` | `pixelai vfx hellfire` | `pixelai palette swap` | `pixelai ab compare` |

## Explore more

- [Complete asset catalog](CATALOG.md)
- [Complete visual showcase and command reference](../docs/SHOWCASE.md)
- [Pixel-art creation workflow](../docs/pixel-art-workflow.md)
- [Agent CLI guide](../docs/cli-para-agentes.md)
