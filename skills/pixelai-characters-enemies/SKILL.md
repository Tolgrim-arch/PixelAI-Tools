---
name: pixelai-characters-enemies
description: Generate pixel art battle characters, enemies, monsters, bosses and mascots (witch, knight, mage, jester, slime, wolf, golem, ghost, skeleton, bat and more) in color or as black silhouettes with glowing eyes. Use whenever the user asks for an enemy, monster, boss, RPG battle sprite, front-facing character or mascot. DO NOT trigger for dialogue faces (use pixelai-portraits) or 4-direction walking sprites (use pixelai-characters-topdown).
---

# pixelai-characters-enemies

```sh
pixelai figures                               # recipes and the words that select them
pixelai new "enemigo lobo oscuro" -o lobo/    # 64x64; --size 48, 96 or 128
pixelai check lobo/spec.json                  # after every edit; open review.png
```

- A color word recolors the main material. `shadow`, `dark`, `oscuro` or `silueta` gives `style: "ink"`.
- `"idle": true` in `ops[0]` animates it (4 frames). `accent` sets the glow color.
- No recipe for the subject: copy the closest file of `library/figures/` into the spec and replace its parts.
  Read `pixelai guide --op cel_parts` and the [technique](../../docs/faces-and-figures.md) first.

## Designing a new figure

1. Three big parts for the silhouette. Check it before anything else.
2. One feature that breaks the outline: horns, tail, hat, weapon. Hold weapons away from the body.
3. Limbs with `limb`; repeat them with `mirror: true`, then break the symmetry with one prop.
4. Eyes as a `stamp` with `burn: true`, at least 3 px wide. They are the first thing people see.
5. One accent color. If two parts compete, darken one with `dark: 1`.

Do not draw shadows or outlines as parts: the op adds both. Judge at 1x on a light
and a dark background, and in both styles when it is an enemy.
