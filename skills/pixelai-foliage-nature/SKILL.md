---
name: pixelai-foliage-nature
description: Generate pixel art trees (oak, pine, fruit), bushes, rocks (boulder, mossy, ore), flowers, and 4-stage farm crops (seed, sprout, growing, mature) using pixelai-tools nature_rig. Use whenever the user asks for trees, plants, bushes, boulders, ores, flowers, or farm crops. DO NOT trigger for terrain floor tilesets (use pixelai-tilesets), buildings (use pixelai-buildings-*), or animals (use pixelai-creatures-topdown).
---

# pixelai-foliage-nature

## Art direction checklist
Use the following design choices to interpret the brief. Use sensible defaults for choices the user leaves open so a single prompt can produce a first asset. Ask one plain-language question only if a missing choice would make the result unusable.
1. **Variante / Aspecto:**
   - Árboles: ¿frondoso (roble), pino o árbol con frutas?
   - Rocas: ¿piedra normal, con musgo o con veta de mineral/oro?
   - Cultivos: ¿quieres solo la planta madura o las **4 etapas de crecimiento** (semilla, brote, creciendo y lista para cosechar)?
2. **Suelo incluido o imaginario:** ¿Lo vas a colocar sobre un mapa que **ya tiene pasto/tierra dibujada** (`"ground_base": "none"`), o quieres que el sprite incluya su **propio parche de pasto o tierra**?
3. **Sombra:** ¿Incluimos la **sombra debajo** o el juego ya proyecta sombras propias?
4. **Movimiento:** ¿Estático o meciéndose suavemente con el **viento**?

## Aesthetic Standard & CLI (Self-Contained)
- **Default (`"style": "ext_outline"`):** Lineless Interior + 1px External Outline (no internal dark lines). Optional `--lineless`.
- **Render CLI:** `python -m pixelai render - -o tree.png` (or `.gif --fps 6` when `"sway": true`).

Sprites are 16x16, or 32x32 at most. A stump is never wider than the trunks of its set, and every plant keeps its height next to a person:
`pixelai critique tree.png stump.png hero.png --set world`.

## Props for a painted map: `scenery`
On `terrain` ground use `scenery`: tree, pine, bush, rock, pot, fern, flowers, stump, fence and bridge without an outline, at one native
size each (16x16, trees 32x32), with `snow: true` for winter (`pixelai new "pino" -o pine/`, `pixelai guide --op scenery`, [docs/terrain.md](../../docs/terrain.md)).

## Start with `greenery`
For grass, bushes, hedges, islands and trees run `pixelai new "arbusto rojo" -o bush/` and adjust `color` and `seed` in the spec
(`pixelai guide --op greenery`, [docs/greenery.md](../../docs/greenery.md)). Its leaves are drawn one by one and it fills a 16x16 or
32x32 canvas. Use `nature_rig` below for rocks, flowers, crops, pines and trees with `growth` profiles.

## `nature_rig` Reference
- `"op": "nature_rig"`
- `"kind"`: `"tree" | "bush" | "rock" | "flower" | "crop"`
- `"variant"`:
  - `tree`: `"oak" | "pine" | "fruit" | "sakura"`
  - `rock`: `"boulder" | "mossy" | "ore"`
  - `crop`: `"wheat" | "berry" | "carrot"`
- `"stage"`: `0 | 1 | 2 | 3` (for `crop`: `0`=seed, `1`=sprout, `2`=growing, `3`=mature)
- `"sway"`: `true | false` (default `false`; auto-generates 4 wind frames when animated)
- `"shadow"`: `true | false` (default `true`)
- `"ground_base"`: `"none" | "grass" | "soil"` (`"none"` = imaginary ground)

## JSON Example (Swaying Fruit Tree Without Ground Patch)
```json
{
  "width": 32,
  "height": 40,
  "palette": "cozy24",
  "style": "ext_outline",
  "fps": 6,
  "ops": [
    {"op": "nature_rig", "kind": "tree", "variant": "fruit", "sway": true, "shadow": true, "ground_base": "none"}
  ]
}
```


## Native generation quality protocol

- For structural broadleaf alternatives, use `growth` on oak, fruit or sakura
  trees. Available profiles are `upright`, `forked`, `multi_stem`, `gnarled`,
  `leaning` and `windswept`. Native sizes must be at least 32x40. Pine growth
  graphs are not implemented; do not claim that changing a pine seed provides
  the new graph capability.
- Render each growth candidate twice with the same seed and options: a full
  tree and `trunk_only:true, shadow:false`. Compare forks, bends, roots and
  canopy supports before discussing foliage color or details.
- Use `pixelai structure candidate.json --compare prior.json --json` to
  compare rendered graph topology and geometry. A different profile label,
  recolor, translated graph or rescaled graph is not structural novelty.
- `growth.lean` accepts [-1,1], `spread` [0.6,1.25], `thickness` [0.6,1.8] and
  `root_span` [0.6,1.5]. Explicit zero lean is respected. Unknown options fail.
  Keep seed and growth options fixed across wind frames.
- Growth profiles are an initial structural system, not proof of natural
  anatomy or commercial finish. Reject disconnected bead-like canopies,
  identical root language and unconvincing load-bearing branches after viewing
  actual pixels. Inspect the generated graph and revise the structure.

- Start from a new JSON spec. Do not use `extends` or `load_png` by default. Never present rejected assets as new designs; reuse only when explicitly requested.
- Set `w` and `h` to native asset dimensions when arranging several assets. Trees otherwise use canvas dimensions. Do not enlarge a 32px source into a nominal 128px asset.
- `seed` controls deterministic tree geometry and foliage. Compare two seeds per requested species; require silhouette differences, not only color/noise. Keep the seed fixed across wind frames.
- Tree and rock ground shadows have alpha capped at 64/255. `shadow_color: "#29343c30"` gives a lighter shadow; `shadow: false` disables it. Review transparency on a light background; no solid black ellipse or shadow outline.
- Fruit uses `accent_color`, e.g. `"#dc5146"`. At 16-32px a fruit is a cluster of 2-4 pixels with one light pixel. Reject red dots and overlapping fruit bodies.
- Inspect every variant at delivery size (16 or 32px) and nearest-neighbor enlargement. Oak requires unequal branch crowns and silhouette notches; pine requires irregular lateral boughs and stepped gaps. Reject circular canopies or continuous triangles covered in noise.
- Rocks require angular shade planes with restrained mineral grain; reject an oval and internal ink cracks.
- Rock `seed` varies the silhouette and facet junctions. Set `color` for stone, `foliage_color` for the moss cap, and `accent_color` for the ore vein.
- Broadleaf `color` supplies the crown's base tint. Explicit `band_colors` or a legacy `ramp` take precedence.

```json
{"width":32,"height":32,"style":"ext_outline","ops":[{"op":"nature_rig","kind":"tree","variant":"fruit","w":32,"h":32,"seed":23,"accent_color":"#dc5146","shadow_color":"#29343c30"}]}
```
