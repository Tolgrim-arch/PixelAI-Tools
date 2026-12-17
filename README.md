<div align="center">

<img src="samples/showcase/pixelai-tools-banner.gif" width="100%" alt="PixelAI-Tools — rotating sprite-stacked car, flying winged dolphin, and rigged walking monster, with the GitHub icon" />

# PixelAI-Tools

### Make game assets from reproducible commands

**A deterministic Python toolkit for game developers and AI coding agents.** Create sprites, sprite sheets, isometric buildings, voxel sprite stacks, procedural VFX and animation from reproducible commands and JSON recipes.

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/) [![CLI](https://img.shields.io/badge/Interface-CLI-18181B?style=flat-square)](#quickstart) [![MIT](https://img.shields.io/badge/License-MIT-16A34A?style=flat-square)](LICENSE)

[**Portfolio**](PORTFOLIO.md) · [**Get started**](#quickstart) · [**Browse commands**](#explore-the-toolkit) · [**Use with AI agents**](#built-for-ai-coding-agents)

</div>

## Selected work

| Volumetric sprite stack | Sailboat sprite stack | Animated character | Isometric architecture |
| :---: | :---: | :---: | :---: |
| <img src="samples/showcase/stack_car_turntable.gif" width="160" alt="Rotating voxel sprite stack of a car" /> | <img src="output/sailboat/sailboat-spin.gif" width="150" alt="Pixel-art sailboat rotating through 16 directions" /> | <img src="samples/monster_walk_v2.gif" width="130" alt="Pixel art monster walk cycle" /> | <img src="samples/showcase/stack_house_turntable.gif" width="160" alt="Rotating isometric house sprite stack" /> |
| `pixelai stack carve` | `pixelai stack ortho` → `carve` → `bake` | `pixelai render` | `pixelai stack ortho` |

| Procedural VFX | Multi-direction animation | Seamless terrain | Red apple sprite stack |
| :---: | :---: | :---: | :---: |
| <img src="samples/showcase/vfx_gem.gif" width="150" alt="Animated faceted pixel art gem" /> | <img src="samples/showcase/sdf_dolphin_8dir_animated.gif" width="250" alt="Eight-direction animated pixel art creature" /> | <img src="samples/water_grass_autotile.png" width="170" alt="Water and grass pixel art autotile" /> | <img src="samples/manzana-stack/giro.gif" width="120" alt="Red apple rotating 360 degrees with a palette-matched outline and Bayer-dithered shadows" /> |
| `pixelai vfx` | `pixelai sdf` | `pixelai tilecheck` | [22-layer stack · 2×2 Bayer dithering](samples/manzana-stack) |

## Quickstart

Requires **Python 3.11+**.

```bash
git clone https://github.com/Tolgrim-arch/PixelAI-Tools.git
cd PixelAI-Tools
python -m pip install -e .
pixelai --help
pixelai vfx gem -o gem.gif --frames 16 --scale 4
```

Explore the [CLI toolkit](#explore-the-toolkit), [agent integration](#built-for-ai-coding-agents), and [visual portfolio](PORTFOLIO.md).

## Why PixelAI-Tools?

| Create | Animate | Inspect |
| :--- | :--- | :--- |
| Sprites, isometric buildings, tiles and voxel stacks | Character cycles, procedural VFX and multi-direction sheets | Pixel-level differences, palette quality and tile seams |

**Built for repeatability.** JSON recipes and CLI commands make generated output reproducible. Agents can discover commands through structured JSON instead of guessing flags.

**Made for game workflows.** Export PNG sprite sheets, animated GIFs, metadata and preview assets from the same toolchain.

> [Portfolio](PORTFOLIO.md) · [Full command reference](docs/SHOWCASE.md#cli-toolkit-overview) · [Agent guide](docs/cli-para-agentes.md)

## Explore the toolkit

| Workflow | Start here | Result |
| --- | --- | --- |
| Sprite rendering | `pixelai render` | PNGs, sprite sheets and GIFs from JSON recipes |
| Animation | `pixelai rig`, `pixelai pack` | Character cycles and animation packs |
| 3D inspired assets | `pixelai stack`, `pixelai sdf` | Rotating sprite stacks and multi-direction sheets |
| Finishing | `pixelai vfx`, `pixelai palette` | Procedural effects and color variants |
| Quality checks | `pixelai inspect`, `pixelai tilecheck` | Pixel diagnostics and tile seam checks |

## Built for AI coding agents

Discover available commands with `pixelai commands --json`. Inspect arguments with `pixelai commands workflow preview --json`. The [agent CLI guide](docs/cli-para-agentes.md) documents structured output; [`skills/`](skills/) contains task-specific instructions.

## More to explore

- [Visual portfolio](PORTFOLIO.md)
- [Complete showcase and command reference](docs/SHOWCASE.md)
- [Pixel art creation workflow](docs/pixel-art-workflow.md)
- [Benchmarks](benchmarks/README.md)

## Current limits

Integrated creature pack presets currently cover cow and chicken. Custom character poses and complex multi-frame recipes may need manual work. See the [detailed strengths and limitations](docs/SHOWCASE.md#strengths--limitations-analysis).

## License

MIT — see [LICENSE](LICENSE).

---
