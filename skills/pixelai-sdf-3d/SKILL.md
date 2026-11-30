---
name: pixelai-sdf-3d
description: Use this skill when creating complex organic sprites, 8-direction or 16-direction top-down turnarounds, or multi-direction animated creatures/props (idle, fly, swim, hover) with 100% volume and lighting consistency via `pixelai sdf`.
---

# PixelAI 3D SDF Multi-Direction & Animation Skill

## Why Use 3D SDF (`pixelai sdf`)
Drawing 8 or 16 directions of an organic creature by hand with 2D primitives or ASCII grids causes severe silhouette and volume drift. Instead, define **one** 3D Signed Distance Field (SDF) JSON model and let `pixelai sdf` project, shade (with discrete hue-shifted pixel-art ramps + 1px `ext_outline`), and animate all 4, 8, or 16 directions automatically.

## Standard Workflow
1. **Model in 3D (`specs/<name>_sdf.json`):**
   - `+z` = forward (facing camera at `yaw=0`), `-z` = tail/back, `+y` = up, `±x` = left/right.
   - Combine tapered `capsule` (`a`, `b`, `r0`, `r1`), `ellipsoid` (`center`, `radii`, `rot`), and `box` (`center`, `half_size`, `round`) using `op: "smooth_union"` (`k: 0.05..0.15`).
   - Use `"mirror_x": true` for symmetric wings, fins, limbs, and eyes.
   - Use `"op": "paint"` for surface markings (belly, eyes, specular glints) without changing the silhouette.
2. **Add Procedural Animation (`animate`):**
   - Add `"animate": {"offset": [dx, dy, dz], "offset_b": [dx, dy, dz], "rot": [rx, ry, rz], "phase": 0.0}` to moving parts (wing flaps, idle breathing/bobbing, tail undulation).
3. **Render & Inspect:**
   - **8-direction animated sheet + showcase GIF:**
     ```bash
     pixelai sdf specs/<name>_sdf.json --directions 8 --frames 6 --all-dirs \
       -o out/<name>_8x6.png --gif out/<name>_8dir_anim.gif --fps 8 --contact-scale 3
     ```
   - **16-direction animated sheet (including idles/turnarounds):**
     ```bash
     pixelai sdf specs/<name>_sdf.json --directions 16 --frames 6 --all-dirs \
       -o out/<name>_16x6.png --gif out/<name>_16dir_anim.gif --fps 8 --contact-scale 2
     ```
   - **Zero-vision-token animation QA:**
     ```bash
     pixelai inspect out/<name>_8dir_anim.gif --onion-ascii --onion-frame 1
     ```
