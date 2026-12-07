# Original sprites at 16, 32 and 64 pixels

For a new individual sprite, start with a blank recipe. Never search sample,
output, or rejected JSON files for a substitute subject. Do not copy their
geometry, recolor their palette, or change their seed and call it original.
Read command help and operation documentation for syntax. Reuse an existing
asset only when the user explicitly requests editing that asset.

Before drawing, write the requested subject, camera, distinguishing silhouette,
material, and focal feature. Keep these concrete: an orc needs a heavy jaw,
tusks and muscular proportions; green skin alone does not establish identity.
If the requested design is outside a preset's anatomy, draw it with primitives.

Use the `creation` contract in every new individual 16/32/64 sprite recipe:

```json
{
  "width": 32, "height": 32,
  "fresh": true, "style": "lineless", "auto_pad": false,
  "creation": {
    "subject": "floating ghost with a curled tail and two hollow eyes",
    "appearance": "ethereal", "lighting": "none", "grounded": false
  },
  "ops": []
}
```

This empty template is a starting contract, not a finished image. Validate and
render with `--fresh`. The renderer rejects inherited recipes, imported images,
procedural subject presets, automatic post-processing and implicit surface
effects. Internal definitions and stamps may organize newly drawn parts of the
same recipe. They must not hide copied geometry.

## Resolution decisions

| Native size | Construction priority | Stop and revise when |
| --- | --- | --- |
| 16x16 | One recognizable silhouette, one identifying cue, 3–6 useful colors as a starting budget. Hands can be single clusters. | Eyes, fingers, texture or ornaments compete with the subject. |
| 32x32 | Silhouette and pose first; distinguish major material planes with roughly 6–12 useful colors before extra detail. | Detail disguises unclear anatomy or all surfaces have the same contrast. |
| 64x64 | Plan large masses, medium form clusters and sparse accents; start with roughly 8–16 useful colors. | The asset is merely a doubled 32px drawing or filled with uniform noise. |

These color counts are design starting points, not automatic quantization or
proof of quality. Draw each size on its own native grid. Do not shrink or enlarge
another version and claim a separately designed size.

## Choose mechanisms from the subject

| Mechanism | Use when | Avoid when |
| --- | --- | --- |
| Directional light clusters | An opaque solid needs volume and a specific light direction is chosen. | Flat icons, spectral bodies and self-lit forms have no requested external light. |
| Contact shadow | A grounded solid visibly contacts a surface and the scene needs the cue. Draw it deliberately. | Floating ghosts, UI icons, sprites delivered without a scene, or when no shadow was requested. |
| Bevel/specular highlight | Metal or cut stone has an actual edge/plane that catches light. Draw the cluster manually in strict creation. | Skin, mist, cloth, ghosts, or every border indiscriminately. |
| Dithering | A deliberately designed material transition survives inspection at 1x. | Smooth faces, small silhouettes, or filling blank areas with noise. |
| Outline | The game's background requires edge separation; draw selective native pixels. | Adding it thickens tiny features, closes gaps or duplicates an existing contour. |
| Rig | An animation is requested and independently drawn parts and hinges have been reviewed. | A static sprite request, or anatomy that needs redrawing between poses. |
| Preset generators | The user requests the actual supported preset or a variation of an accepted asset. Use the separate preset workflow. | Original subjects that merely resemble the preset after a recolor. |
| Normalize/pixelate | Repairing an explicitly supplied reference. | Claiming new native artwork was created by reducing a larger existing image. |

For ghosts, decide whether they are flat, spectral, self-lit, or solid cloth
costumes. Do not infer cast shadows or shiny spherical shading from a rounded
shape. `grounded:false` records the absence of ground contact; strict creation
does not generate shadows in any case. Intentional glow or translucency must be
drawn deliberately and reviewed against the intended background.

## Required production sequence

1. Draw a silhouette in a new recipe. Inspect the actual pixels at 1x and integer
   zoom. Identify the subject without a label. Reject a generic shape even when
   it is technically valid.
2. Add the focal cue and major color clusters. Inspect again. Correct proportions
   and negative space before adding texture or accessories.
3. Add only details that explain the subject, material or expression. Inspect
   light and dark backgrounds. Remove effects without a visual purpose.
4. Compare against the user's brief, not merely the previous failed version.
   Check dimensions, clipped pixels, transparency and color budget with inspect.
   A passing command or a newer revision is never visual approval.
5. On failure, record the location and visible defect, change its construction,
   and rerender. Two failed cosmetic revisions require a new silhouette/pose.
   Do not deliver rejected work as a completed asset.

The engine cannot determine whether manually pasted JSON was copied, whether a
subject is recognizable, or whether lighting is aesthetically appropriate. The
contract blocks identifiable mechanical shortcuts; the agent must still review
the image and follow the originality rules.
