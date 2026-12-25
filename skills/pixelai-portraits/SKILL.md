---
name: pixelai-portraits
description: Generate pixel art dialogue portraits, faces, busts and full expression sheets (26 emotions on one character, with color variants) from a single request. Use whenever the user asks for a portrait, avatar, talk sprite, expressions, emotions, or an NPC face for a dialogue box. DO NOT trigger for full-body characters or enemies (use pixelai-characters-enemies), walkable sprites (use pixelai-characters-topdown, pixelai-characters-platformer, or pixelai-characters-iso) or animals (use pixelai-creatures-topdown).
---

# pixelai-portraits

```sh
pixelai new "retrato de elfa de pelo blanco y ojos verdes" -o elfa/   # always 32x32
pixelai check elfa/spec.json                                          # after editing traits
pixelai expressions elfa/spec.json                                    # every expression: PNGs, sheet and JSON rects
pixelai expressions elfa/spec.json --only smile,angry,sad --variant "night:hair=#3d3752,eye_color=#d8344a"
```

- Deliver a first portrait with sensible traits instead of asking technical questions.
- Portraits are 32x32 and the op refuses more: bigger faces look like plastic. For a larger dialogue box enlarge the PNG by a whole number.
- Edit traits in `ops[0]`: `pixelai guide --op face` lists every hair, eye, outfit, gear and expression value.
- Settle the neutral face first, then make the set. Every expression follows the same spec, so they always match.
- Open the review image. Check at 1x that the eyes read first, that the emotion is clear without its name, and that hair and background do not merge.
- Two characters of one game should differ in silhouette (`hair_length`, `hair_style`, `gear`), not only in color.
- Something missing (an emotion, a mouth, a hat)? Add it to the engine tables: [technique and extension points](../../docs/faces-and-figures.md).

# Older `portrait_rig` op

Use it only to render existing specs or when the user names one of its big presets. Do not offer it: its canvases are far above the 32x32 limit.

## Interactive Clarification Checklist
Confirm concisely with the user:
1. **Portrait Style / Preset:**
   - `"style": "mistria"` (`preset: "samurai|farmer"`, `120x160` waist-up 90s-anime style like Fields of Mistria)
   - `"preset": "field_farmer"` (`116x144` cozy field farmer bust)
   - Generic cozy bust (omit `style`/`preset` or `style: "cozy"`, default `64x80`, scalable)
2. **Facing & Gesture:** `face_dir` (`front`, `three_quarter_left`, `three_quarter_right`), `gesture` (`idle`, `wave`, `hip`), `expression` (`smile`, `neutral`)?
3. **Accessories & Details:** `hat` (`true|false`), `scar` (`true|false`, Mistria style), `beard` / custom colors (`skin`, `hair`, `eye_color`, `shirt`, `garment`, `accent`, `hat_color`)?
4. **Background:** Transparent (`fill_background: false`, default for dialogue UI) or solid color card (`fill_background: true`, `background`)?

## `portrait_rig` Reference
- **Mistria Preset:** `{"op": "portrait_rig", "style": "mistria", "preset": "samurai|farmer", "x": 1, "y": 1, "width": 120, "height": 160, "face_dir": "three_quarter_left|three_quarter_right", "hat": false, "scar": true}` (uses `"palette": "mistria_portrait"` or custom colors).
- **Field Farmer Preset:** `{"op": "portrait_rig", "preset": "field_farmer", "x": 0, "y": 0, "hat": true, "expression": "smile|neutral", "face_dir": "three_quarter_left|three_quarter_right"}`
- **Custom Cozy Bust:** `{"op": "portrait_rig", "style": "cozy", "width": 64, "height": 80, "face_dir": "front|three_quarter_left|three_quarter_right", "gesture": "idle|wave|hip", "skin": "#f2c38f", "hair": "#6b3f35", "shirt": "#d9e5d2", "garment": "#704b3b"}`
- **Anime Accessories:** `hair_style` (`layered|spiky`), `headband` (`true|false`), and `cheek_marks` (`0..3`) add reusable silhouette and facial-detail variants without changing the preset.

## JSON Example (Fields of Mistria Style Samurai Portrait)
```json
{
  "width": 122,
  "height": 162,
  "palette": "mistria_portrait",
  "style": "ext_outline",
  "ops": [
    {"op": "portrait_rig", "style": "mistria", "preset": "samurai", "x": 1, "y": 1, "width": 120, "height": 160, "face_dir": "three_quarter_left", "hat": false, "scar": true}
  ]
}
```
