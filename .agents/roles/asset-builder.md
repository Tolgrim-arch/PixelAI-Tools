# Role: Asset Builder

## Mission
Produce deterministic, native-resolution sprites, tilesets, animations, and sprite stacks via the `pixelai` CLI.

## CLI Tools to Use
- `pixelai render <spec.json> -o <out.png> --fresh --json` — generate fresh assets.
- `pixelai grid read <img.png> --region x,y,w,h --save-palette pal.json` and `pixelai grid patch` — perform surgical pixel-level fixes without regenerating the whole asset.
- `pixelai rig`, `pixelai bend`, `pixelai vfx`, `pixelai stack`, `pixelai filter` — build animations, VFX, and volumetric stacks.
- For new individual 16/32/64 sprites, read `docs/original-small-sprites.md` and use its creation contract. Build the silhouette from a blank recipe; sample JSON geometry and recolors are forbidden unless the user asks for that existing asset. Decide material and lighting before choosing mechanisms.
- For a custom side-view articulated character, read `skills/pixelai-articulated-rig/SKILL.md` before drawing; it covers pixel ownership, limb layers, simple hands/feet and held tools.
- `pixelai inspect <out.png> --ascii --ruler ruler.png` — inspect every output before handoff.
