---
name: pixelai-characters-enemies
description: Generate pixel art battle characters, enemies, monsters, bosses and mascots (witch, knight, mage, jester, slime, wolf, golem, ghost, skeleton, bat and more) in color or as black silhouettes with glowing eyes. Use whenever the user asks for an enemy, monster, boss, RPG battle sprite, front-facing character or mascot. DO NOT trigger for dialogue faces (use pixelai-portraits) or 4-direction walking sprites (use pixelai-characters-topdown).
---

# pixelai-characters-enemies

```sh
pixelai figures                               # recipes and the words that select them
pixelai new "enemigo lobo oscuro" -o lobo/    # 16x16; --size 32 is the maximum
pixelai check lobo/spec.json                  # after every edit; open review.png
```

- A color word recolors the main material. `shadow`, `dark`, `oscuro` or `silueta` gives `style: "ink"`.
- `"idle": true` in `ops[0]` animates it (4 frames). `accent` sets the glow color.
- Work at 16x16. Use 32x32 only for a boss or when the user asks. Never go above: bigger figures look deformed and plastic.
  To show one larger, enlarge the PNG by a whole number.
- No recipe for the subject: copy the closest file of `library/figures/` into the spec. At 16 rewrite its `rows`
  (`pixelai guide --op pixel_figure`); at 32 replace its `parts` (`pixelai guide --op cel_parts`).
  Read the [technique](../../docs/faces-and-figures.md) first.

## Designing a new figure at 16x16

1. Write the silhouette with one letter in 14 columns and up to 14 rows. If it is not recognizable, change it now.
2. Head: a third to half of the height. Eyes: 1 wide and 2 tall, two or more pixels apart, high contrast.
3. One lit side (`+1`, upper left) and one shaded side (`-1`, lower right), as whole clusters.
4. One accent: a gem, a scarf or a belt. No texture and no single stray pixels.
5. Run `pixelai check` and look at 1x, not only at the enlarged view.

## Designing a new figure at 32x32

1. Three big parts for the silhouette. Check it before anything else.
2. One feature that breaks the outline: horns, tail, hat, weapon. Hold weapons away from the body.
3. Limbs with `limb`; repeat them with `mirror: true`, then break the symmetry with one prop.
4. Eyes as a `stamp` with `burn: true`, 2x2 or 2x3 px, clear of dark lines. They are the first thing people see.
5. One accent color. If two parts compete, darken one with `dark: 1`.

Do not draw shadows or outlines as parts: the op adds what is needed. Judge at 1x on a light
and a dark background, and in both styles when it is an enemy.
