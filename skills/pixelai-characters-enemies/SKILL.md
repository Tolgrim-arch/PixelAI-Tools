---
name: pixelai-characters-enemies
description: Use when the user asks for a character, hero, NPC, enemy, monster, boss or mascot, still or moving - "caballero azul", "slime attack", "enemigo lobo oscuro", "knight animations" - in color or as a black silhouette with glowing eyes, or for idle, walk, run, jump, attack, hurt or death frames of one. Also when they turn in four directions - "caballero en cuatro direcciones", "mage from behind". Not for dialogue faces (pixelai-portraits), farm animals (pixelai-creatures-topdown) or plain villagers and farmers (pixelai-characters-topdown).
---

# Characters, enemies and how they move

Read [characters and motion](../../docs/characters-and-motion.md) once (`pixelai knowledge get characters-and-motion`): stance, black shapes, milliseconds and repairs, with sources.
The default verdict is **reject**, as for any sprite: [criterion](../../docs/criterion.md).

## The subject has a recipe

```sh
pixelai figures                               # recipes, the words that select them and what each one can do
pixelai new "caballero azul" -o hero/         # 16x16; --size 32 is the maximum
pixelai act hero/spec.json                    # hero/acts/: one row per act, times, Godot frames, GIFs and film.png
pixelai act hero/spec.json --views all        # the same to the four sides of a map seen from above
pixelai judge hero/acts/                      # now, and again after each change
```

- `new "caballero atacando"` goes straight to that act. A color or an element recolors the main material: "slime rojo", "golem de hielo".
- `shadow`, `dark`, `oscuro` or `silueta` gives `style: "ink"`: black with glowing eyes. `accent` sets the glow.
- For a map seen from above read [characters in four directions](../../docs/characters-in-four-directions.md): film.png is then a board to compare the front, the side and the back.
- Another weapon or no shield: change it in the front, and the side and the back of the recipe take it too.
- A recipe is a start, not a product. Before you sell it, change what makes it this character: its stance, its weapon, one color, one feature of the outline.

## No recipe: draw it still, then move it

```sh
pixelai plan "goblin arquero" -o goblin/      # three black shapes, a gesture, separated values
pixelai new "goblin arquero" -o goblin/       # a plain body to rewrite
pixelai check goblin/spec.json                # after every edit; open review.png
pixelai judge goblin/                         # until the still drawing wins
pixelai act goblin/spec.json                  # it guesses arms, legs and weapon: correct what joints.png paints wrong
```

**At 16x16** (`pixelai guide --op pixel_figure`):

1. Type the silhouette with one letter, 14 columns by 14 rows at most. If you cannot name it at 1x, change it now.
2. Head and hat take half of the height. Eyes are 1 wide and 2 tall with a free pixel between them.
3. One lit side (`+1`, upper left) and one shaded side (`-1`, lower right), in whole clusters.
4. The hand is lighter or more colorful than the body. The weapon points up and stays clear of the head.
5. One accent: a gem, a scarf, a belt. No texture, no single stray pixel.

**At 32x32** (`pixelai guide --op cel_parts`), only for a boss or when the user asks:

1. Three big parts for the silhouette, checked before anything else. One feature breaks the outline: horns, tail, hat.
2. Arms and legs with `limb`, so they can bend. Repeat them with `mirror: true`, then break the symmetry with one prop.
3. Eyes as a `stamp` with `burn: true`, 2x2 or 2x3, clear of dark lines. They are the first thing people see.
4. If two parts compete, darken one with `dark: 1`. No shadows or outlines as parts: the op adds them.

Start from the closest file of `library/figures/`: `tiny` holds the 16x16 rows and `parts` the 32x32 drawing. The [technique](../../docs/faces-and-figures.md) explains the choices.

After `act`, work on `goblin/acts/spec.json`, also to correct the front: what the tool guessed follows it and what you corrected stays.

## Look at the film, never at the GIF

A GIF only shows you its first picture. `film.png` has every frame with its time, the blow in red and the black shapes.

1. In the 1x column, say what it does. If you need the title, the pose is weak.
2. Resting, wind-up and blow are three different black shapes. If not, push the key pose further before you touch any other frame.
3. Repair `critique[0]` first, one act for each round, in `ops[0].acting.poses` (`pixelai act --list` explains every field).
4. The times are half of the acting. Try `ms` before you add a frame.

## Never

- Above 32x32: bigger figures look deformed and plastic. For a boss on screen enlarge the PNG by a whole number.
- The same stance for two characters of a cast, or a walk where both steps are the same picture.
- A character that already exists, even "inspired by" it: the user sells these sprites.
