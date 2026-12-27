---
name: pixelai-vfx-animations
description: Use when the user asks for VFX, "efectos", or anything that plays over a scene or a character - explosion, fire, smoke, magic, spell, hit, slash, projectile, lightning, healing, aura, portal, status loop (stun, sleep, poison, buff), pickup sparkle - and for weather particles, emotes, keyframes and multi-layer animation. Not for walk cycles or attacks of the character itself.
---

# Effects and small animations

Read [effects](../../docs/effects.md) once (`pixelai knowledge get effects`): beats in milliseconds, shapes, color, and what to change when it looks weak.
The default verdict is **reject**, as for any sprite: [criterion](../../docs/criterion.md).
Fire on a sword or venom on a dagger belongs to the item: `pixelai new "espada de fuego animada"`, with the rules of [enchanted items](../../docs/enchanted-items.md).

## From a request to a finished effect

```sh
pixelai new "explosión morada" -o blast/      # also "bola de fuego", "ice spell", "efecto de espada"; add 16x16 for a small one
pixelai check blast/spec.json                 # film.png, sprite.gif and a critique of the rhythm
pixelai render blast/spec.json -o strip.png --sheet --meta strip.json --godot strip.tres
```

1. **Look first.** `pixelai effects -o sheet.png` shows the drawings of every recipe. Pick the nearest one, or say what you need to `new`.
2. **Open `film.png`, never the GIF**: you would only see its first picture. Name the effect from its third drawing alone.
3. **Edit one mark at a time** in `ops[0].marks`, back to front (`pixelai guide --op effect`). First the timing (`born`, `life`, `durations_ms`), then size (`r`, `spread`), then `heat`.
4. **Make it belong to its game.** A recipe is a start. Add the mark that only this spell has: typed `rows` with a rune or a skull, or an accent `ramp`.
5. **Fix every entry of `critique`** (`late_peak`, `does_not_end`, `even_time`, `one_beat`, `specks`, `cut`, `jump`, `still`), then compare at least three versions side by side in time.

A set of effects shares sizes, times and ramps. The same effect in several elements: `pixelai effects --only fireball --theme fire,ice,poison -o pack/`.

## Rules that never change

- 16x16 for hits and pickups, 32x32 at most. A bigger blast is several `effect` ops with `start`, `x` and `y`.
- Flat opaque tones, no outline, no transparency, no blur. Nothing after it: no `aura_glow`, no dither.
- The file contains only the effect. The game puts it over the character.
- One-shot effects end nearly empty. Loops spread their births.

## Weather, emotes, keyframes and layers

- **Weather and ambient loops**: `{"op": "particles", "w": 32, "h": 32, "count": 12, "color": "water_l", "mode": "rain|leaves|smoke|sparks", "seed": 42, "outline": false}`. Few and slow, below the actors in contrast.
- **Emotes over a head**: `{"op": "emote", "x": 8, "y": 4, "kind": "heart|angry|sweat|zzz|exclamation|sick", "outline": false}`.
- **Keyframes**: `"keyframes": [{"steps": 4, "ops": [...]}, {"steps": 4, "ops": [...]}]` moves numbers and colors between two states.
- **Layers**: `"layers": [{"name": "back", "ops": [...]}, {"name": "front", "ops": [...]}]` with `--layers-dir layers/` gives one file per layer, for an aura that passes behind and in front.
- **Noise simulations at 64px or more** (wall of fire, waterfall, spinning gem): `pixelai vfx --help`. They are not for 16 and 32px games.
