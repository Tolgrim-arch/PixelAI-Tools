# Changelog

## Unreleased

<!-- Write a new line right under the heading of its area. Pull requests of different areas then never touch the same place. -->

### Items, weapons and effects

- Thirteen crops and farm tools at 16 and 32px, with their names in Spanish: tomato, strawberry, corn, potato, onion, grapes, watermelon, banana, lemon, cherries, watering can, hoe and sickle. "Con semillas negras" and "pulpa verde" name the parts of a fruit.
- Yellow stays yellow in the light. A banana and a yellow key, dragon or crystal turned to cream, because near white only the yellow of the sun has room for a strong color. Under the light, gold throws back orange and no longer the pink of skin.
- `pixelai items --ideas`: more than 300 things that games ask for and nobody has drawn, with 1,200 names in Spanish and English. `pixelai new "jabón"` starts from the closest recipe in the colors of soap and `names_it` says what a player has to see. `check` answers `still_the_start` while it is an ingot in other colors, `plan` repeats the feature and `items save` takes the drawing off the list. An empty canvas used to answer eight of ten common requests.
- `"Llave inglesa"` is no door key, `"hot dog"` no dog, `"watering can"` no tin and `"speech bubble"` no bubble effect. "Barco pirata" is a ship, "lime potion" a potion, "star crystal" a crystal, and a color only names a thing when it stands alone: "naranja" is the fruit and "libélula naranja" is not.
- Requests are read 25 times faster: each one copied the whole library.
- `pixelai items save anchor anchor16/ anchor32/ --words ancla` keeps an approved icon as a recipe, so that `new` draws it in every session after this one. Nothing is written while a name leads elsewhere, a color has no word, the critique complains, no pixel shows a color or the item looks like another one: the answer lists every repair. Its sheet shows the item in use, beside those that look most like it. A recipe used to be a file written by hand.
- Twenty more items at 16 and 32px, with their names in Spanish: katana, mace, scythe, trident, candle, rope, hourglass, bone, bell, lock, gear, trophy, compass, letter, bucket, map, dice, fishing rod, wheat and pumpkin.
- Equal little marks are drawn equal. Rivets, pips, gems and eyes of `shaded_parts` differed by a pixel, by where each one fell on the grid. Circles are fitted to whole pixels at any angle.
- The side of the canvas no longer cuts the flames of a 16px item into a red block.
- `shaded_parts` draws rope, braids, wrapped grips, hoops and handles: `loop` is a stroke around an ellipse and `wrap` lays slanted seams over a stroke or a loop at equal steps.
- What is drawn on a part that a small sprite skips (`detail`) is skipped with it. It used to stop the drawing with "missing or unknown field".
- A lantern takes an element and a colored light: `"farol con luz azul"`, `"ice lantern"`. A flame painted in another color still glows.

### Characters and motion

- `sprite gaps` highlights small enclosed holes that open away from existing gaps, groups identical arrangements and ranks nearby layer coordinates. A budget failure still produces the review.
- `sprite motion` builds loops, one-shots and both directions of wind from integer layer offsets with independent timing, registered sockets, moving regions and shared ink.
- `sprite draw` builds layered poses from grids or PNG parts. `sprite layer` separates connected colors around moving sockets with a pixel-exact check and adjusts order, visibility and offsets.
- `sprite assemble` aligns actions by pivot, shifts gameplay geometry with the paint and reports socket coverage per clip. Applied retouches survive in the derivative and the source retains its undo history.
- `act` registers animated hands, weapon tips, foot contacts and hits on 16 and 32 pixel figures. `sprite paths` checks these against the painted frame and measures sliding at a supplied or fitted speed, including the loop seam.
- `sprite trace` locates a visible pixel and its shared uses. `sprite retouch` previews reversible corrections across a frame, matching arrangements, shared paint or a specific overlap. Local guards flag stale edits after a redraw.

- `pixelai sprite import` keeps layer positions separate from shared paint. `sprite proof` shows the film, a timed pose or transparent playback. `sprite export` verifies pixels and registration in a portable game sheet and writes Godot resources.

- `pixelai animation-check hero/sheet.json` reads the clips, pivots and holds written by `act` and `render`. Aseprite sheets recover trimmed cells and tag order. Animated WebP and APNG keep their timing.

### Places, light and color

- `pixelai tileset "mazmorra" -o crypt/` writes a dungeon in tiles: every joint of its walls, a floor that repeats every 8 cells, water, lava and a pit with their kerbs, its props in files of their own and a level that opens in Tiled and in Godot 4.3 with collisions, lights and motion. `"pared de ladrillo"`, `"castillo azul"`, `"mazmorra con lava y suelo de madera"` and `"muro sobre hierba"` change what it is made of. "Muro de piedra" used to give a cloud of dust.
- `--plan plan.txt` lays your own level from letters, and `--plan spec.json` turns a finished map into one with its props. In Godot the level follows its plan in the inspector or while the game runs, and `autotile.json` with its `README.txt` do the same in any other engine.
- Walls have moss, cracks and stones that fell out, and the kerb of a floor lies on the water and not on the floor, so what is drawn as floor can be walked.
- Gray stone takes the color it is asked for. The light of red bricks was cyan and the joints of green stones purple, because a gray has no hue to turn (`shift_family`).
- `"mazmorra con foso"` has a pit in the place of its canal. `pixelai release` packs a dungeon with its level.

### Packs, commands and guides

- `pixelai sprite catalog` lists local images, duplicate files and possible terms in folders and ZIPs. `sprite info` reads the original timing, pivots and clips from a matching sheet JSON, .ase or .aseprite file. Ambiguous matches ask for an exact ID.

- Install the skill in one game with `pixelai install antigravity --project .`. All supported agents can preview upgrades, keep local edits and verify their installed guides with `doctor --agent NAME --project .`.

- `--out` means `--output` in every command. In the ones with an `--outline` it was an error.
- This list has a heading for each area. Two pull requests used to write in the same place, and the second one had to be merged and tested again.

### Earlier in this version

- `pixelai new "mazmorra" -o dungeon/` and `"cueva"` open a finished map under a roof (dungeon, cripta, catacumbas, templo; caverna, gruta, mina). `"mazmorra con lava"` and `"cueva de hielo"` change what fills their canals and lakes.
- `terrain` maps have walls: `#` for a wall that people built and `%` for rock. They show their front over the floor and are dark inside. New grounds: `k` flagstones, with a kerb where they end at water, and `o` pit.
- Sixteen props for dungeons and caves: door (closed, open, barred or with steps), stairs, chest, torch, brazier, candles, banner, rug, pillar, statue, bones, urn, rubble, stalagmite, crystal and web. `build` picks the version of any prop.
- Lamps have a color: fire is warm, crystals are cool and lava is red. Lava keeps its light at any hour and with any palette; it used to go out at night.
- `check` finds props that stand inside a wall (`in_the_wall`) and torches or doors that hang from nothing (`hangs_from_nothing`).
- `docs/dungeons.md` (`pixelai knowledge get dungeons`): walls, lights as the composition, and what the masters do, with sources.
- A map reports the ground that a request names and it cannot draw ("pueblo con lava").
- Characters turn around: `pixelai act "caballero" -o hero/ --views all` writes every act from the front, from behind and to both sides, at 16 and at 32px. The 15 recipes have their back drawn; the back of a figure of your own is guessed from its front and stays in the spec to be corrected. The left side is lit again instead of mirrored, and the weapon stays in the same hand.
- `pixelai new` understands where somebody looks: `"caballero en cuatro direcciones"`, `"mago de espaldas"`, `"knight walking up"`, `"top-down slime"`. "In the left hand" or "with the sword up" are not directions.
- A set in four directions is judged on a board: a row per act and a column per direction at the same moment, with a film of each direction beside it. Films choose their enlargement so that they always fit a screen; the ones of 32px used to be 3000 pixels tall.
- `feet` in the spec, in `sheet.json` and in packs is the point of the cell where a character stands. `pixelai release` also writes it as the `pivot` of each frame, which Phaser takes as the origin.
- `docs/characters-in-four-directions.md` (`pixelai knowledge get characters-in-four-directions`): how to draw a back that reads, how to compare the sides and what the game needs, with sources.
- `no_windup` says how much of the outline the wind-up moves, so one that nobody sees is reported too. Bats, moths, ghosts and claws have attacks of their own toward the viewer and away.
- A mistake that repeats in every frame of an animation is told once, with the number of frames.
- `pixelai new "espada estilo Game Boy" -o sword/`: a request can name a built-in palette ("pico-8", "sweetie 16"), also in `tileset` and `landscape`.
- Skills of tilesets, palettes, plants and houses: shorter, with the plan, the blind judge and what the user has rejected. The long guide of `tilecheck` is now `docs/tile-seams.md`.
- `pixelai new "cabaña de troncos para mapa" -o cabin/` builds its walls with logs, and `"casa de piedra"` with stones.
- A palette that hides the trees of a map in its grass says so (from 28% of the edges lost; it was 35%).
- `pixelai plan "aldea de pescadores al atardecer" -o fishing/` plans a place: three sketches of masses in three values, its heart, the way in, the story, the light and the colors. `pixelai judge` compares whole maps and landscapes blind, with causes of their own. Both only knew sprites.
- `docs/composition.md` (`pixelai knowledge get composition`): how a place is decided, built and judged, with sources.
- `"Aldea de pescadores"`, `"bosque encantado"` and `"haunted forest"` open their map. A word that the tool does not know used to end in an empty 16x16 canvas.
- The commercial review measures a map as a map: no empty margin, 64 colors, and a rejected map no longer blocks every other one of its size.
- A request paints the part that it names: `"espada con empuñadura roja"`, `"silver crown with blue gems"`, `"escudo azul con borde dorado"`, `"red and gold sword"`, `"dark blue potion with a golden cork"`. The color used to fall on the whole item: a red grip gave a red blade. A part that the drawing does not have is reported and paints nothing.
- Nine new items at 16 and 32px: crown, skull, egg, dragon egg, feather, medicinal herb, gloves, shovel and crossbow. Forty more names for the old ones, such as wizard hat, longsword, war hammer, treasure chest or "pata de pollo".
- Plurals ("botas rojas", "guantes azules") and dark or light colors ("azul oscuro", "light green") are read, and 13 more color names (crimson, teal, navy, lilac, "granate", "marfil"...). `"Casa azul"`, `"blue helmet"` and `"golden staff"` color the walls, the steel and the shaft instead of a detail.
- `pixelai palette design "castillo embrujado" -o pal/`: a palette for a game. 19 places in Spanish and English or your own materials, 8 to 48 colors, saved for specs, Lospec, GIMP and Aseprite, with a sheet that paints a pack, a map and a landscape.
- `pixelai palette critique` measures any palette (a name, a file or a PNG) against those of known artists and names the colors to add or change.
- `--palette NAME|FILE` repaints anything: every recipe of `new`, `tileset`, `landscape`, effects and a finished pack (`palette share --palette`). It used to change nothing in most recipes, and farm animals ended in an error. Drawings keep their volume, their edges and one table for all frames. In a spec: `"repaint"`.
- Palettes are painted before the hour, so a village at night keeps its trees, houses and lit windows with any palette.
- `palette swap --palette` keeps the steps between tones. It used to take the nearest color, and three greens became one.
- Palettes can be files: `.json`, `.hex`, `.gpl`, `.pal` or a PNG strip, next to the spec that names them.
- A misspelled field of a spec ("repant") is reported instead of ignored.
- `pixelai release` packs a character as one piece: a row per act, a name for each frame, the frame of the blow, its real size on the page (16x16, not the 48x32 of its cell) and the strongest pose of each act on the screenshots. It used to be one row of 31 frames sold as "1 animation of 48x32". `preview` also writes a GIF, because motion cannot be approved from a still.
- Items hold an element: `pixelai new "espada de fuego"`, `"poisoned dagger"`, `"escudo de hielo"` or `"blue fire axe"` put one of 14 elements on 36 items, at 16 and 32px, as a still or as a loop of 8 drawings (`"animada"`). Flames climb and let go, venom drips, lightning jumps, frost grows. `"Poción de maná"` and other powers color what a vessel holds. These words used to be ignored.
- `pixelai fx sprite.png -e enchant:element=fire` does the same on finished sprites of any origin, or on a whole folder. It finds the part that holds the element, keeps wood, leather and gold, and adds the air that the flames need. `matter` names another part by its color.
- `docs/enchanted-items.md` (`pixelai knowledge get enchanted-items`): what each element does, rules with sources, and repairs.
- `"Explosion staff"`, `"tornado sword"` and `"spell book of fire"` are items, no longer effects. `"Libro de hechizos"`, `"báculo"`, `"zafiro"`, `"piedra preciosa"` and `"roca de lava"` have a drawing.
- An item with `"animada"` in its request moves: a shine if it has no element.
- `margin` in `shaded_parts` sets the empty pixels around a design. `check` judges a sprite with `fx` by the drawing under them.
- `pixelai act "caballero" -o knight/`: characters, enemies and creatures act. The 15 figure recipes breathe, walk, run, jump, attack, get hurt and fall, at 16 and at 32px. It writes one sheet with a row per act, uneven times, the frame where the blow lands, Godot frames, a GIF of each act and `film.png`. The cell grows only as much as the weapon needs and the feet stay on its last row.
- A figure that you drew acts too: the tool guesses its arms, legs and weapon and paints them in `joints.png`, so a wrong guess can be corrected. `acting.poses` changes one pose of one act without touching the shared ones.
- `pixelai new` understands what somebody does: `"caballero atacando"`, `"mage casting fire"`, `"slime saltando"`, `"golem de hielo"`. They used to come out still, or as an effect or an item. Someone without a recipe (`"pirata corriendo"`) starts from a plain body to draw on.
- `check`, `act` and `judge` look at every frame. The film shows each clip with its times, its black shapes and what never moves. `critique` finds twelve faults of motion, such as a drawing that slides like a cutout, two equal steps, frames of equal length, a blow without wind-up or gone too soon, and feet that leave the ground. `judge` compares two animations blind, shows only the clips that changed and asks for the clip and frame of each defect.
- The six farm animals breathe and take steps; they used to be frozen or to slide. They act in four directions: `"gallina picoteando"`, `"vaca marrón pastando hacia la derecha"`. Every pose and direction stands on the same row. `pixelai pack` writes 23 animations with their times and clips.
- `char_rig` walks without losing its outline in a 16x16 cell, keeps its feet on the ground while it breathes, and takes `act` and `views` like the animals. Its tool swings beside the body and inside the cell: from behind it could not be seen, and from the side it was cut. Isometric feet no longer slide.
- Poses keep a figure readable: the defeated lie lower than they are long, the outline closes on the ground when a body sinks, feet and hem stay in sight, a squashed face keeps its shape and no eye touches the contour.
- `docs/characters-and-motion.md` (`pixelai knowledge get characters-and-motion`): stance, black shapes, times of every act and repairs, learned from artists and animators who explain their own work, with sources.
- The seven skills of characters, creatures, rigs and portraits follow `plan`, `check`, `act` and `judge` and the 32px limit. A test checks that every command, recipe and file they name exists.
- `pixelai inspect` no longer reads a pose that is held as repeated frames.
- An animated map without transparent pixels is saved whole. Older versions of Pillow made its first color transparent, and every version did it to a loop that mixes full and transparent frames.
- `pixelai check` understands maps and landscapes. The review shows the picture, its values in gray with two actors in the light of the place, the three masses that half closed eyes see, every fault boxed with its number, and what moves in a loop. It used to be a strip of 2620 pixels with two equal copies.
- `critique` finds the faults of a map and names the ops to change: feet in the water, wrong paint order, rows of copies, mixed shadows, paths of one cell, no room to walk, and props that melt with each other or with the ground. It also measures any opaque picture: value range, pure color, gray shadows, calm area, lone pixels and colors that look the same.
- `color_limit` and `palette share` join copies that the eye cannot tell apart even when a sprite is already under the limit. 40 of the 105 landscapes held pairs such as #4d75a5 and #4e75a4.
- Three of the finished places had such faults (a log in the pond, two trees that melted, snow on snow) and are repaired. A test keeps all of them clean in every season.
- `pixelai critique *.png --set icons` finds what makes an inventory hard to scan: two items that look the same at a glance (`same_look`), an icon that is too small in its tile (`mixed_scale`) and a set with a palette for each sprite (`many_colors`). It found that our loaf was a brown ingot and our crate a chest: both are drawn again, and a test keeps every item of the library apart from the others.
- `pixelai fx` takes a whole set: `pixelai fx */sprite.png -e sheen_sweep -o pack/` writes strips, times, GIFs, Godot files and one film, with the same frame size and nothing cut. Fields go in the same line: `-e aura_glow:color=#66aaff,radius=2`.
- `fx` light follows the surface: the shine is a hard band that runs from the hilt to the tip, uses tones that the sprite already has, skips wood and leather, and then rests. The old one lit the whole blade at once, washed the colors and crossed the wood. Flash, aura and glints are flat too.
- `pixelai showcase` makes the picture of a pack: stills in a grid (they used to make one long column), every animation at its real speed, one pixel density, `--fit 630x500` for the cover of itch.io and `--ground` for the color behind. A folder counts each sprite once; before, a film in the folder used up all the memory. `pixelai effects -o board.gif` uses it too.
- `critique`, `judge`, `palette share`, `fx` and `showcase` take a folder, and every command takes patterns such as `*/sprite.png` in PowerShell, in cmd and without a shell. They call a sprite by its folder when the file is `sprite.png`: the checks of a set used to blame `sprite.png` for everything.
- `critique --set` no longer reports thin diagonal items such as a bow for their border, or a coin for having fewer tones than a house.
- What artists say about metal, gems, wood, rock, ice and food (`docs/materials.md`), about sets of icons (`docs/small-items.md`) and about interfaces (`docs/interfaces.md`), with sources. The skills for items and interfaces now ask for a plan, a blind judgment and a check of the set.
- `shaded_parts` lists the faces that a box has when a mark names another one, and refuses `color` together with `tone` instead of ignoring one of them. A mark with an `id` can hold later marks.
- `pixelai release`: packs approved sprites for itch.io. `preview` draws a numbered sheet, `approve` freezes what the user accepted with their words, and `build` writes a ZIP (sheets, Aseprite-style JSON, Godot 4, palette, readme, license), a 630x500 cover, screenshots and the page text. It refuses anything not approved or edited later, and strips the recipe that renders embed in their PNG. Guide: `docs/release.md`.
- The interface font leaves a gap under the tilde of ñ; it used to close the letter.
- Maps seen from above are drawn again. `pixelai new "pueblo de noche"`, `"bosque en otoño"`, `"campamento"`, `"oasis"`, `"pantano nevado"`: six places composed by hand at 320x192, each with one focal point, framed by groups of trees, in 64 colors.
- New map props: palm, willow, bare tree, log, barrel, crate, sign, mushrooms, reeds, lily, campfire, lamp, well, tent, boat, and a house built from cells with walls of plaster, logs or stone. `"casa para mapa"` or `"palm tree"` ask for one; `"árbol"` and `"arbusto"` give the map prop instead of a flat icon.
- `"shadow": "cast"` on a prop lays its shadow on the ground, to the side that belongs to the hour of `mood`. It has the color of that ground and never darkens it twice. Windows, lamps and campfires light up after sunset, and `"animate": true` moves the fire.
- Grounds: grass without plus-shaped sparkles or hard steps between two kinds of grass, dirt with worn tones and pebbles, ponds with depth and short ripples. Flowers are no longer cut in half at the side of a map.
- Snow lies over the outline of a prop, so a crate or a fence keeps its shape on white ground.
- Under a colored light, a surface of the opposite hue loses part of its color: sand at night is slate blue, no longer gray.

- Effects: `pixelai new "explosión de hielo"`, `"bola de fuego azul 16x16"`, `"ice spell"` or `"efecto de espada"` start from 39 editable recipes in 14 elements or any color, at 16 or 32px. They used to come out as an empty icon or as blurred 64px noise.
- `effect` op: an effect is a timeline of flat marks (clouds, stars, rings, sparks, flames, bolts, arcs, trails and more), each with its birth, life and heat. See `pixelai guide --op effect`.
- `pixelai check` writes `film.png` for an animated effect, with every drawing in order on three grounds, and `critique` measures its rhythm: a late peak, an end that is switched off, drawings of equal length, one single beat, loose pixels, cuts at the border.
- `pixelai effects`: lists recipes and elements, draws a sheet or a board where all of them play, and exports a pack with strips, times and Godot files.
- `docs/effects.md` (`pixelai knowledge get effects`): rhythm in milliseconds, shape, color and repairs, learned from artists who explain their own work, with sources. The effects skill is rewritten around it.
- `pixelai vfx hellfire` fills the picture instead of drawing one corner, and `vfx smoke` no longer cuts the plume.

- `color_limit` in a spec keeps the finished sprite (all frames) under a number of colors by making materials share tones. New items use 16, like the console sprites of the artists studied; they had up to 44.
- `pixelai palette share *.png -o out/ --colors 64` gives a finished pack one palette, saved as `.hex` and `.gpl`.
- Eleven one-color items (axe, pickaxe, bow, boots, key, lute, drumstick, loaf, rock, coal, plank) get one small accent in an opposite hue. `plan` warns when every material has the same hue.
- `docs/criterion.md` adds eleven artists: iLKke, Jinn, Syosa, Gas13, Adarias, a3um, Vierbit, Yacht Club Games, Yuuta Toyoi, Susan Kare and Cyangmou.
- 21 items redrawn at 32x32 (barrel, can, honey, lantern, orb, basket, crate, amulet, armor, shield, gem, heart, book, bag, bear, magma, cheese, loaf, house, tower, well): turned to 3/4 or given a gesture and one surprise. All 65 pass `critique` at 32px.
- New shapes for `shaded_parts`: `drum` (cans, jars, barrels, towers in 3/4) and `ring` (hoops and labels that follow a drum).
- The criterion now comes from artists explaining their own work (Shibuya, Nieborg, Derek Yu, Medeiros, Arne and others), with sources in `docs/criterion.md`, and describes the style the user wants. Limits taken from volunteer packs are gone.
- `critique` no longer asks for more tones or more shapes: those limits came from compressed pictures. New measures: `near_tones` (tones that cannot be told apart) and `idle_pixels` (single pixels that do no work).
- Pale materials (bread, horn, paper, cheese) get lights that can be seen: every ramp keeps a minimum step above its base color.
- `pixelai plan` asks for the solid under each main part. `pixelai judge` shows the mirror image and asks for one detail to remove.
- `pixelai calibrate`: measures a pack by another artist (files, folders or zip, single icons or sheets) against the `critique` limits. It stores no picture, and says when the pictures were compressed and cannot be compared.
- The 16x16 coin bag redrawn through `plan` and `judge`.
- `pixelai plan`: a sprite is decided before it is drawn. It asks for three black thumbnails, the feature that names the subject, what it could be mistaken for and materials with different values, and lists what is missing.
- `pixelai judge`: rejects by default. It compares the new version blind with the best one, asks for three defects with place and repair, and calls a sprite a candidate only after two challengers lose. With several PNG files it ranks a set with the names hidden.
- `critique` finds mirrored outlines and pillow shading, with limits from 120 professional icons.
- `docs/criterion.md` (`pixelai knowledge get criterion`): research on what separates excellent pixel art, why agents overrate their own work, and the verdicts of the user.
- Horn, backpack, axe, arrow, steak and magma redrawn at 16x16 because they could be mistaken for something else. The 32x32 frog has a gesture instead of a mirrored outline.

- `pixelai landscape "montañas nevadas al atardecer" -o sierra/`: side views in planes for parallax, battles and title screens. Five places, three seasons, seven hours or weathers. It exports the picture, one PNG per plane that closes from left to right, the speed of each one, a moving preview and a Godot scene. In specs it is the `landscape` op, and `pixelai new "paisaje de bosque"` or `"fondo de montañas"` go there. Guide: `docs/landscapes.md`.
- `pixelai new "bosque con dragón"` draws the scene and says that the dragon is missing, instead of returning a blank spec.
- Hours and weather: `pixelai new "pueblo al atardecer"`, `pixelai tileset "hierba y agua de noche"`, `"mood": "night"` in any spec, and `pixelai mood` for any finished PNG or GIF. Every color moves together, so nothing is drawn again, sets still match and the number of colors never grows. Lamps open stepped pools of warm light.
- GIF files keep the exact colors of the sprite. The exporter used to merge near tones: a scene of 58 colors came out with 46.
- `docs/color-and-light.md` (`pixelai knowledge get color-and-light`): how to choose values, palette, ramps, light, hour of the day, depth, quiet ground and dithering, learned from artists who explain their own work, with sources.
- `pixelai knowledge get materials` returns the guide of materials again. An older topic with the same name was hiding it.

- Grass redrawn for 16px cells. Terrain turf (grass, forest, autumn) is made of small tufts in close tones, its patches thin out tuft by tuft instead of ending in blobs, and its front edge hangs in blades over paths and water. Snow has smooth soft drifts. The base tile is no longer bare.
- `pixelai new "hierba"` returns that same turf. The `greenery` weave tile has closer tones, and tufts have fewer, broader blades that read at 16px.
- Sprites are 16x16 by default and 32x32 at most. `new`, `items`, `figures`, `tileset` and the recipes use those sizes, `check` refuses a larger subject (`--allow-large` to insist) and `validate` and `render` warn. Existing specs of single sprites still render.
- `pixelai new "iron sword 32x32"` takes the size from the request.
- `pixelai critique *.png --set icons|world` compares sprites that go together: canvas size, enlarged pixels, border, level of detail, relative heights, and stumps wider than every trunk. `check` compares the props of a scene.
- `critique` judges 16x16 sprites, with a limit of tones for that size.
- Characters, creatures and enemies are now 16x16 by default and 32x32 at most: the 64x64 versions looked deformed and plastic. New `pixel_figure` op (rows of letters with automatic shading ramps, outline, silhouette style and idle) and all 15 recipes redrawn by hand at 16x16 and at 32x32. `cel_parts` uses 32x32 coordinates and refuses bigger canvases.
- `critique` reports `dark_mass`: a sprite whose parts are nearly all dark and grayish, so they melt together. Silhouettes (`style: ink`) are exempt. The moth was redrawn with light wings.
- `face` portraits are 32x32, with eyes, mouths and marks redrawn for that grid. Bigger `face` and `cel_parts` specs now fail with a message that says what to use.
- `tone_rows` op: items at 16x16 are typed pixel by pixel, one letter per tone of a material. All 65 item recipes have their own 16x16 drawing instead of a reduced 32px one, and `pixelai new` starts unlisted items the same way. Guide: `pixelai knowledge get small-items`.
- At 32px and below, materials in `shaded_parts` join crumbs of grain into the area around them. Boots, coin, grimoire and helmet have simpler 32px designs.
- Map props are redrawn pixel by pixel at 16x16 (trees 32x32) with one shared wood: new trunks, a stump as wide as a trunk, slimmer fences, flower pots, rocks and a `bridge` made of boards. `scenery` no longer takes `w` and `h`, except for `bridge`.
- Scenes and tilesets use 16x16 cells, 32x32 at most. Sand has wind ripples and shells; foam and wet sand keep their width on small cells.
- `pixelai tileset "arena y mar" -o shore/`: all border tiles between two of 16 grounds, four versions of each full ground, a preview built only from those tiles, and files for Tiled and Godot 4. `--animate` loops the water.
- `terrain`, `scenery` and `backdrop` ops: painted ground with uneven borders, map props without outline (with optional snow) and quiet battle backgrounds. See `docs/terrain.md`.
- `pixelai new "bosque nevado"`, `"playa"`, `"camino de piedra"`, `"valla de madera"` or `"fondo de combate azul"` start from them.
- `pixelai check` on large or long animated scenes builds a smaller review sheet instead of failing with "Preview too large".
- `pixelai ui "sentence"`: a matching interface set (panels, buttons with five states, bars, liquid orbs, hearts, slots, tabs, banner, cursor) with editable `kit.json`, atlas, slice margins and a preview screen. `pixelai new` sends interface requests there; "barra de vida" no longer returns a heart.
- Interface polish: engraved line inside panels, stars behind arcane panels, studs and a selection arrow on buttons, stitched banners, `"on": "panel"` text and `stars` pattern. Orbs in a kit are 32px.
- `ui_part` op with four styles (metal, arcane, cozy, retro), nine frame materials and mixed-case lettering with Spanish accents. `docs/interfaces.md` explains the technique. `ui_rig` is unchanged.
- `material` on parts and on `form_shade` colors: metal, glass, liquid, gem, crystal, wood, stone, leather, cloth, paper, fruit, baked, meat and bone. Each one has its own order of tones, worn edges, reflected light, glints and grain, instead of one smooth shading in another color.
- A `prism` with a material gets its reflections, grain and worn corners, and accepts `taper` and `facing: top`. New forms `facets`, `shard` and `face`, and glowing cracks with `vein`.
- 18 new item recipes (ingot, crystal, rock, ore, magma, coal, crate, plank, orb, hat, pistol, flashlight, medkit, can, honey, beer, steak, loaf...) and the rest redrawn with materials: 65 in total.
- Material words change the surface as well as the color ("wooden shield"); `pixelai items --materials` lists and previews them. "stone golem" no longer matches the rock.
- `face` op and `pixelai expressions`: tilted three-quarter faces with lock-by-lock hair, 26 expressions on one 32x32 character, outfits, gear and color variants. `pixelai new "retrato de ..."` reads hair, eyes, role and mood from the request.
- `cel_parts` op and `pixelai figures`: 15 editable characters and enemies, in color or as black silhouettes with glowing eyes, with an optional idle loop. `pixelai new "wolf enemy"` starts from them.
- `prism` shape in `shaded_parts`: draw a front face, set `depth` and get lit top, front and side planes with a bright edge.
- `ink` outline: near-black, tinted, open on lit edges. It is the default of `pixelai new` for items and drawn subjects and of `pixelai items`; existing specs keep theirs.
- `pixelai critique` and the `critique` field of `pixelai check`: measured weaknesses with their place and fix, limits taken from 154 professional icons.
- `docs/art-direction.md` (`pixelai knowledge get art-direction`) and a `brief` in the `draw` route of `pixelai new`. `SKILL.md` is now a short entry point; the long reference moved to `docs/capabilities.md`.
- New recipes: anvil, backpack, frog and grimoire. Lone gaps between touching parts no longer turn into ink dots.
- New shading engine for any subject (`form_shading.py`): tones follow the silhouette, the local color dominates, shadows are muted.
- `shaded_parts` op: describe a character, creature, plant or object as parts and the engine lights it. `pixelai new` starts there when nothing else matches.
- `form_shade` post op: lights a drawing made of flat colors with any other ops.
- `texture` on parts and on `form_shade` colors: brick, stone, planks, shingles, weave, bark, scales, fur and leaves, drawn block by block, wrapped around the form and lit whole. Small sprites show only patches of the surface, and no lone pixels remain.
- Look-alike colors in a `shaded_parts` sprite are merged, so a sprite keeps a short palette.
- `detail` accepts the smallest size that shows a part.
- 43 editable recipes and `pixelai items`, with house, tower, well, dragon, barrel, basket, bear and log at 32x32 and 64x64.
- `greenery` op: grass and leaves drawn blade by blade (seamless tile, fade, hanging edge, island, bush, topiary ball, tuft), with `pixelai new "hierba"` and other plant words in English and Spanish.
- `leaves` and the new `grass` texture use the same blades; `nature_rig` broadleaf trees, bushes and grass were redrawn with them.
- `pixelai check` writes `tiled.png` for seamless greenery.
- Ground shadows darken painted ground instead of replacing it.
- Neutral, warm and cool external outlines for every sprite (`"outline"`, `render --outline`), shared with sprite stacks.
- `pixelai new` uses recipes instead of `item_rig` for items, and lists the request words it did not draw.
- `pixelai new` and `pixelai check`: one route from a sprite request to a reviewable image.
- Every command accepts `--json`.
- Color errors suggest a fix; common color names work; `fill: true` is read as `filled`.
- Guides no longer ask preset sprites for the `creation` contract.

All notable changes to `pixelai-tools` are documented in this file.

## [0.8.0] - 2026-11-14
### Added
- **Direct Package CLI Execution (`pixelai/__main__.py`):** `python -m pixelai` now executes the CLI directly (`render`, `pack`, `showcase`, `inspect`, `extract`, `guide`).
- **Cozy Farm Creature & Emote Engine (`creatures.py`):** Added `"op": "animal_rig"` (`species: "chicken"`, `variant: "white|brown|golden|dark"`, `dir: "down|up|left|right"`, `pose: "walk|peck|nest|sleep|surprised|happy|sad|angry|sick"`) and `"op": "emote"` (`heart`, `angry`, `sweat`, `zzz`, `exclamation`, `sick`).
- **Itch.io Pack & Showcase CLI (`pixelai pack`, `pixelai showcase`):** Single-command generation of complete 13-animation creature packs, spritesheets, contact sheets (`.png`), and animated showcase banners (`.gif`).
- **Universal Silhouette Clipping & Outline Exclusion:** Added `"inside": true` (clips internal shading/wings strictly inside existing opaque pixels) and `"outline": false` (excludes floating emotes/particles/ground shadows from receiving dark external outlines).
- **Multi-Frame GIF Inspector & Island Detector (`inspect_tool.py`):** `pixelai inspect <file.gif> --all-frames` now analyzes every frame of a GIF and counts 8-connected pixel islands (`islands` / `max_islands`) to detect detached anatomy.

### Fixed
- **Ellipse Polar Spike Bug (`canvas.py`):** Fixed `draw_ellipse` midpoint sampling (`eff_ry = ry + 0.45`) so top and bottom caps never collapse into 1px needles (`span = 0`).
- **Ground Shadow Outline Bleed (`filters.py`):** Ground shadows (`shadow_pixels`) no longer trigger a 1px external outline around themselves while allowing the character's 1px silhouette outline to render cleanly over the shadow.

## [0.7.1] - 2026-11-14
### Fixed
- **Isometric Auto-Snapping (`iso.py`):** Roofs, doors, windows, and chimneys automatically snap to their parent box/roof geometry, preventing floating roofs or misplaced openings.
- **Shadow Layer Ordering (`runner.py`):** Keyframe/frame shadow ellipses merge into the background layer so foreground structures are never buried.

## [0.7.0] - 2026-11-14
### Added
- **Hue-Shifted Color Ramps (`color.py`):** Consolidated `darken()` (shifts shadows toward cool indigo/violet) and `brighten()` (shifts highlights toward warm golden sunlight) + `nearest_palette_color()`, eliminating duplicate color math across modules (DRY).
- **Per-Pixel Z-Buffer (`canvas.py`, `iso.py`):** Added `z_buffer` to `Canvas` and per-pixel depth emission in `iso_tile`, `iso_box`, and `iso_structure` (`use_zbuffer: true`), solving Painter's Algorithm sorting artifacts on intersecting L-shaped walls and bridges.
- **Organic Primitives (`ellipse`, `bezier`):** Added midpoint ellipse rasterization (`rx`, `ry`) and de Casteljau Bezier curves (`points`, `thickness`) for shadows, arches, vines, and cables.
- **Keyframe Tweening & Deterministic Particles:** Added automatic keyframe interpolation (`"keyframes": [{"steps": N, "ops": [...]}]`) and seamlessly looping particle emitters (`"op": "particles"`, modes: `smoke`, `leaves`, `rain`, `sparks`).
- **Multi-Layer Rendering & Export (`layers`, `--layers-dir`):** Specs can define `"layers": [{"name": "bg", ...}, {"name": "fg", ...}]` to composite automatically or export separate transparent PNG layers via `--layers-dir`.

## [0.6.0] - 2026-11-14
### Added
- **PNG Spec Embedding & Extraction:** Every rendered `.png` embeds its source JSON spec in `tEXt` metadata (`pixelai_spec`). Added `pixelai extract <image.png>` to recover specs from any generated PNG.
- **Spec Inheritance (`extends`) & `load_png`:** Child specs can inherit `palette`, `defs`, and `ops` from an existing `.png` or `.json` file, or composite cropped regions from external PNGs.
- **Rotated Stamps:** `stamp` now supports `angle` (inverse nearest-neighbor rotation) and `pivot: [px, py]`.
- **Multi-Resolution `char_rig`:** Supports native `size` (16, 32, 64, 128+) with proportional detail and direction-coherent `work` animations (`down`, `up`, `left`, `right`).

### Fixed
- **Clean Transparent GIFs:** `export_gif` now quantizes frames to indexed `P` mode with index `0` reserved for transparency (`transparency=0, disposal=2`).

## [0.5.0] - 2026-11-14
### Added
- **16-Tile Wang Autotiler (`op: "autotile"`):** Generates seamless 4×4 bitmask transition atlases.
- **4-Direction Character Rig (`op: "char_rig"`):** Parametric character generator (`down`, `up`, `left`, `right`; `idle`, `walk`, `work`).
- **Isometric Tilemaps:** `tilemap` now supports `mode: "iso"` with automatic back-to-front projection.
- **Godot 4 Export (`--godot <file.tres>`):** Generates `SpriteFrames` `.tres` resources directly.
- **Terminal Inspector (`pixelai inspect <img.png> --ascii`):** Outputs bounding box, margins, color count, and ASCII preview.
- **`SKILL.md` & `.gitignore`:** Plug-and-play agent integration.

## [0.4.0] - 2026-11-14
### Changed
- **Mandatory Aesthetic Standard:** `ext_outline` (Lineless Interior + 1px External Outline) is now the default style; `--lineless` / `"style": "lineless"` renders Pure Lineless. Internal dark outlines (`edge`/`ridge`) are permanently disabled.
### Added
- Specular bevels (`bevel: true`), ground contact shadows (`ground_shadow`), recessed wall openings (`recessed: true`), and `drop_shadow` filter.

## [0.3.0] - 2026-11-14
### Added
- **`iso_structure`:** Automatic 3D depth-sorted (`gx + gy, gz`) isometric composition.
- **Roof Eave Shadows (`eave_shadow`)** and **Arched/Framed Walls (`arch: true`)**.
- **Selective Outlining (`selout: true`)**, `auto_pad`, and CLI border-clipping `[WARN]` diagnostics.

## [0.2.0] - 2026-11-14
### Added
- Built-in curated palettes (`pico8`, `gameboy`, `sweetie16`, `endesga32`, `cozy24`) + `palette_ext`.
- `grid` (2D ASCII pixel maps), `dither`, `scatter` (`noise`, `brick`, `wood`, `grass`), `stamp`, `iso_box`, `iso_roof`, `iso_wall_rect`.
- Multi-frame `.gif` and spritesheet (`.png` + `.json`) export, plus `pixelai guide`.

## [0.1.0] - 2026-11-13
### Added
- Initial CLI MVP (`pixelai render`) with `Canvas` primitives (`pixel`, `line`, `rect`, `circle`, `fill`, `mirror_x`, `mirror_y`), `outline`, `scale`, and PNG export.
