# AGENTS.md

## Overview & Primary Mission
`pixelai-tools` is a **CLI-only** tool currently under active development and intense polishing, built specifically so that AI coding agents (Claude, ChatGPT/Codex, Google Antigravity/Gemini) can generate high-grade pixel art (sprites, palettes, spritesheets, and animations) for the user from a **single prompt**.

**Your sole and absolute priority as the agent working on this repository is to elevate, refine, and perfect `pixelai-tools`.**

## Before Drawing Anything
Read [SKILL.md](SKILL.md), then [docs/art-direction.md](docs/art-direction.md). A sprite request is
`pixelai new "..." -o DIR`, then `pixelai check DIR/spec.json` until its `critique` is empty **and** the review
image looks worth selling. The PixelBot craft section below applies to hand-placed pixels (`--original`).

## Relentless Self-Correction & Tool Evolution Protocol
- **Brutally Meticulous Auditing:** Dig critically and exhaustively into the codebase and generated outputs. Identify every flaw, limitation, or missing primitive that prevents sprites and animations from looking aesthetically superior, and fix it immediately in the tool itself.
- **User Generation Requests = Live Diagnostics:** Whenever the user asks you to generate a sprite or animation during development, treat that request primarily as a **stress test for `pixelai-tools`**. Prioritize uncovering every error, aesthetic defect, or workflow friction encountered during generation, and immediately patch `pixelai-tools` at the root cause so that class of failure can never happen again.
- **Instant Historical Error Resolution:** Any mistake or aesthetic shortcoming made in previous sprite/animation requests must be analyzed and resolved directly in the engine with extreme precision (better bevels, cleaner silhouettes, smarter shading/anti-aliasing/sub-pixel animation helpers, stricter validation, etc.).
- **Zero Workarounds:** Never work around a limitation of `pixelai-tools` by writing ad-hoc one-off scripts. If the tool limits you or produces subpar art, upgrade the tool.

## Git & GitHub Workflow
- **Working repository:** https://github.com/Tolgrim-arch/PixelAI-Tools, based on `master`.
- **Commit attribution:** Include the following trailers in every commit:
  ```text
  Co-authored-by: Claude <noreply@anthropic.com>
  Co-authored-by: Codex <noreply@openai.com>
  ```
- **Changelog:** Write each line right under the heading of its area in `CHANGELOG.md`, never above the headings. Several agents push at the same time: two pull requests that write in the same place cannot both merge, and the second one waits for all its tests again.

## PixelBot Craft for New Art (Mandatory)
- **Sprites are 16x16, or 32x32 at most.** Bigger things are built from pieces on the same grid, and things seen together keep believable proportions. See "Size and scale" in [SKILL.md](SKILL.md), and [small items](docs/small-items.md) for drawing at 16x16.
- **Reject by default.** Plan a sprite before drawing it (`pixelai plan`) and judge it blind (`pixelai judge`). [Criterion](docs/criterion.md) explains why and lists what the user has rejected; add each new verdict there.
- **Always aim for pixel-perfect work.** Start at the intended native resolution with whole-pixel coordinates. Export and inspect at 1×; use integer nearest-neighbor zoom for close review. Use `"style_profile": "pixelbot_craft"` and run `pixelai guide --craft` before drawing. Keep the binary-alpha check on unless the material intentionally needs translucency, such as glass or smoke. Lock the canvas size for fixed-grid assets.
- **Draw form with clusters.** Establish a single light direction; block the silhouette and make connected groups for light, midtone, and shadow. Give the top, bevel and side different values. Do not shade in concentric rings or trace parallel bands around the form. Use hue-shifted ramps and share compatible colors.
- **Use selective edges.** Lighten the lit outline and deepen the shadow-facing outline with colored ink. Add a few **opaque** intermediate pixels on the inner shadow boundary or only where they help an important curve. Remove purposeless isolated pixels. If you draw the contour yourself, use `"style": "lineless"` to avoid a second outline pass.
- **Never jump abruptly from a lit outline to a dark outline.** Follow the turn of the form with a small group of opaque, palette-matched intermediate colors on the perimeter. Do not thicken, blur, or add a parallel band. Check at 1× on light and dark backgrounds; revise any harsh cutoff before delivery.
- **Use dithering only when it earns its pixels.** Use it locally for optical mixing or texture, not on smooth skin that should read cleanly. Compare with an untextured version at 1×. Prefer sparse, low-contrast `dither_pairs` when Bayer or a checkerboard reads as noise.
- **Review the shape before refining it.** Use `pixelai workflow preview` for native light/dark, integer zoom, and silhouette views. Compare against the previous recipe when fixing a structural defect. If two attempts repeat that defect, change the construction strategy rather than making another cosmetic revision. Follow the [general creation workflow](docs/pixel-art-workflow.md).
- **Verify the deliverable.** Run `pixelai validate` and `pixelai render`. Check readability and volume by eye at 1× and at integer zoom, ideally on the intended backgrounds. Keep dimensions, silhouette and anchors consistent for interchangeable sprites; use `craft.lock_silhouette` and a small `craft.subpixel_budget` for color-only idle/glints, not for intentional silhouette motion.
- **Animation delivery gate.** Render animations with `--qa-strict --qa-sheet review.png` and inspect both the report and actual playback at 1×. Use `"animation_qa":{"profile":"vfx"}` for intentional effect frames and document any ignored visual code. Before delivery of an atlas with anchors, run `pixelai animation-check <manifest> --rules <rules> --strict`. Do not equate a clean report with visual approval.
- **Reproduce the approved examples.** The [32×32 steak V2](samples/bistec/32-v2/README.md) shows form, relief and aligned cooking variants. The [apple V5](samples/manzana/NOTAS-V5.md) shows controlled tramado. Prefer the version that reads better at 1×, not the one with more effects.

## Repairing Reference Sprites (Mandatory)

- For enlarged or blurry references, use `pixelai workflow repair-reference`.
  Repair the pixel scale first. Background removal, palette cleanup and a
  successful read/write test do not fix the source grid.
- Verify the proposed grid against multiple edges and inspect the before/after
  at equal displayed size, 1× and integer zoom. Do not count a source-scale
  preview as a completed repair. If the grid cannot be supported, leave it
  unresolved and keep the original. Deliver one static PNG per motif; any
  animation is supplementary.

## Core Constraints
- **100% CLI:** Executed directly via CLI (Python). Do **not** build, bundle, or distribute `.exe` binaries.
- **Built-in Help:** Every command and subcommand must provide clear, concise `--help` documentation so agents and users can discover usage without reading source code.
- **GUI Rule (If Applicable):** This project is strictly CLI. If a graphical interface is ever added in the future, all icons must be **SVG**.
- **Aesthetic Standard (Mandatory):**
  - **Default (`style: "ext_outline"`):** **Lineless Interior + External Outline Only**. Internal surfaces must use pure color planes, specular bevels (`bevel: true`), eave/ground shadows, and recessed depth (`recessed: true`) with **zero internal dark outlines**, wrapped in a 1px external silhouette outline.
  - **Optional (`style: "lineless"` / `--lineless`):** **Pure Lineless** (zero internal or external outlines), used when requested by the user.
  - **Faces and figures (`face`, `pixel_figure`, `cel_parts`):** 16x16 characters by default, 32x32 at most, each size drawn on its own grid. These ops draw their own ink: a very dark tint of the material it borders, never flat black. See [faces and figures](docs/faces-and-figures.md).
  - **Forbidden elsewhere:** Internal + external dark outlines are permanently discarded for aesthetic reasons.

## Architecture & Engineering Standards
- **SOLID:**
  - **Single Responsibility:** Separate canvas/pixel operations, palette management, post-processing (outlines, scaling), I/O/exporting, and CLI argument parsing.
  - **Open/Closed:** Design drawing primitives, filters, and exporters so new ones can be added without modifying core engine logic.
  - **Liskov Substitution & Interface Segregation:** Keep exporter and filter interfaces small and interchangeable.
  - **Dependency Inversion:** Core drawing logic must not depend directly on CLI parsing or specific file-system details.
- **DRY:** Never duplicate pixel math, bounds checking, color parsing, or validation logic. Extract shared helpers.
- **KISS:** Keep functions small, deterministic, and easy to test.
