# AI-tools icon studies

Native square PNGs with transparent backgrounds and editable PixelAI recipes. The Capsule style uses a midnight-blue plate and a detached corner pixel across the family.

## Selected Capsule set

| Tool | Native icon (64 × 64) | Recipe |
| --- | :---: | --- |
| PixelAI-Tools | <img src="selected/pixelai-robot-v2.png" width="64" height="64" alt="Mint pixel robot in a blue capsule"> | [Robot](selected/pixelai-robot-v2.json) |
| SfxAI-Tools | <img src="selected/sfx-capsule-64.png" width="64" height="64" alt="Amber waveform in a blue capsule"> | [Waveform](selected/sfx-capsule-64.json) |
| VectorAI-Tools | <img src="selected/vector-capsule-64.png" width="64" height="64" alt="Purple Bézier curve and handles in a blue capsule"> | [Bézier curve](selected/vector-capsule-64.json) |

[Compare the three icons on light and dark backgrounds](previews/AI-tools-capsula-robot.png).

## Design archive

- [Initial PixelAI concepts](concepts/): isometric cube, terminal and layers at 16 × 16 and 32 × 32. [Preview](previews/PixelAI-Tools-propuestas-logo.png)
- [Family studies](family-studies/): Capsule (`a-`) and Grid (`b-`) at 16 × 16 and 32 × 32. [Preview](previews/AI-tools-familia-propuestas.png)
- [64 px Capsule study](capsule-studies/): original PixelAI cube before the switch to a flat sprite. [Preview](previews/AI-tools-capsula-64-comparativa.png)
- [PixelAI variants](pixelai-variants/): a pixel-tile P, the first creature, a slime, a ghost, a fox, and the first robot. [Flat marks](previews/PixelAI-capsula-simbolos-planos.png) · [Sprite variants](previews/PixelAI-cuatro-sprites-capsula.png)

## Rebuild

From the repository root:

```sh
pixelai render icons-pixelai-generated/selected/pixelai-robot-v2.json --fresh -o pixelai-robot.png
```

Each icon has its recipe alongside it. Use nearest-neighbor scaling to keep enlarged previews crisp.
