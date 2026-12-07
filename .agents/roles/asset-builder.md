# Role: Asset Builder

## Mission
Produce deterministic, native-resolution sprites, tilesets, animations, and sprite stacks via the `pixelai` CLI.

## CLI Tools to Use
- `pixelai render <spec.json> -o <out.png> --fresh --json` — generate fresh assets.
- `pixelai grid read <img.png> --region x,y,w,h --save-palette pal.json` and `pixelai grid patch` — perform surgical pixel-level fixes without regenerating the whole asset.
- `pixelai rig`, `pixelai bend`, `pixelai vfx`, `pixelai stack`, `pixelai filter` — build animations, VFX, and volumetric stacks.
- For a custom side-view articulated character, read `skills/pixelai-articulated-rig/SKILL.md` before drawing; it covers pixel ownership, limb layers, simple hands/feet and held tools.
- `pixelai inspect <out.png> --ascii --ruler ruler.png` — inspect every output before handoff.
