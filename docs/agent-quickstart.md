# Sprite quickstart for agents

One route for a request such as "make me a red potion sprite".

## 1. Start

```sh
pixelai new "red potion" -o potion/            # add --size 16 or 64 if asked
```

The JSON result has `route`, the `spec` path and the `palette`.

| `route` | Meaning | What you do |
| --- | --- | --- |
| `preset` | A built-in generator covers the subject. It is already rendered. | Open `check.review`. Adjust fields of `ops[0]` (`pixelai guide --op item_rig`). |
| `draw` | No generator covers it. The spec has an empty `ops` list. | Draw it yourself, silhouette first. Do not swap in a generator that looks similar. |

Use `--original` when a generator matched but the request needs something it cannot do.

## 2. Look, fix, repeat

```sh
pixelai check potion/spec.json
```

It validates, renders `sprite.png` (`sprite.gif` for animations) and writes
`review.png` next to the spec. **Open the review image.** Judge the sprite at
native size: can you tell what it is without its name? Edit the ops and check
again. A check that passes is not visual approval.

## Which rules apply

| | `preset` spec | `draw` spec |
| --- | --- | --- |
| `style` | `ext_outline` | `lineless`; draw any contour yourself |
| `creation` contract | not used | required, already written by `new` |
| Allowed ops | the generator | primitives: `pixel`, `line`, `stroke`, `rect`, `circle`, `ellipse`, `bezier`, `polygon`, `fill`, `grid`, `assembly`, `stamp` |

Drawing by hand: read [original small sprites](original-small-sprites.md) for
silhouette, color budget and review steps.

## Good to know

- Every command accepts `--json`; errors then arrive as JSON on stderr.
- Colors: `#RRGGBB`, a palette key, or `white`, `black`, `red`, `green`, `blue`,
  `yellow`, `orange`, `purple`, `pink`, `brown`, `gray`, `cyan`.
- Animations, tilesets, buildings and isometric art: use the specialized skills
  listed in `SKILL.md`.
