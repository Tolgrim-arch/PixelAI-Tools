"""JSON Schema, modular per-op documentation, and fuzzy field linting for AI agents."""

from __future__ import annotations

import difflib
from typing import Any

from pixelai.face import face_vocabulary
from pixelai.landscape_biomes import BIOMES
from pixelai.landscape_sky import AIRS
from pixelai.landscape_view import SEASONS
from pixelai.palette_files import FORMATS
from pixelai.palettes import list_palettes
from pixelai.tone_ramp import OUTLINE_MODES

UNIVERSAL_OP_FIELDS: frozenset[str] = frozenset({"op", "z", "inside", "clip", "outline", "shadow"})

OP_SPECS: dict[str, dict[str, Any]] = {
    "assembly": {
        "summary": "Render named parented native-pixel parts with stable ids, offsets and draw order.",
        "required": ["parts"], "optional": ["x", "y"],
        "example": {"op": "assembly", "parts": [{"id": "body", "width": 8, "height": 8, "offset": [4, 4], "ops": [{"op": "rect", "x": 0, "y": 0, "w": 8, "h": 8, "color": "#448855"}]}]},
    },
    "pixel_burst": {
        "summary": "Place a hand-drawn six-stage pixel burst: flash, opening smoke ring, and dissipation.",
        "required": ["x", "y"],
        "optional": ["age", "start", "scale", "colors"],
        "example": {"op": "pixel_burst", "x": 16, "y": 16, "start": 0,
                    "colors": {"smoke": "#605081", "lit_smoke": "#9676BF", "core": "#F5DFFF"}},
        "notes": [
            "Position x/y anchors the burst center on whole pixels. Use scale 1–8 (integer nearest neighbor).",
            "Add frame_count: 6 (or slot it into an existing animation). start defaults to frame 0.",
            "Instead of start, set age to choose a fixed stage (0–5). Outside the six stages nothing is drawn.",
            "Suggested durations_ms: [50, 70, 90, 110, 120, 130]. The animation controls timing.",
            "Override opaque colors by role: outline, shadow, smoke, lit_smoke, flash, core.",
            "Holes reveal existing artwork. External outlines are disabled for the burst unless outline: true.",
        ],
    },
    "pixel": {
        "summary": "Set a single pixel at (x, y).",
        "required": ["x", "y", "color"],
        "optional": [],
        "example": {"op": "pixel", "x": 4, "y": 4, "color": "ink"},
    },
    "line": {
        "summary": "Draw a Bresenham line from (x0, y0) to (x1, y1) with optional pixel thickness.",
        "required": ["x0", "y0", "x1", "y1", "color"],
        "optional": ["width"],
        "example": {"op": "line", "x0": 2, "y0": 2, "x1": 14, "y1": 10, "color": "wood", "width": 2},
    },
    "stroke": {
        "summary": "Draw an ordered one-pixel path; skip redundant L-turns before painting any pixels.",
        "required": ["points", "color"],
        "optional": ["pixel_perfect", "closed", "keep", "stable"],
        "example": {"op": "stroke", "points": [[2, 4], [7, 4], [7, 8], [12, 9]],
                    "color": "#3b465e", "keep": [1]},
        "notes": [
            "Pixel-perfect corner thinning is on by default. Set pixel_perfect: false for the raw path.",
            "Use closed: true to connect last to first. keep lists zero-based waypoint indices for intentional corners.",
            "Set stable: true for the same pixels when reversing an open path or rotating/reversing the waypoints of a closed path.",
            "Only points of this stroke are considered. Omitted pixels reveal what was already painted, not transparency.",
            "For a one-pixel Bezier curve, opt into its pixel_perfect flag. Keep normal line for straight or thick marks.",
        ],
    },
    "rect": {
        "summary": "Draw a filled or outlined rectangle with optional bevel or recessed lip.",
        "required": ["x", "y", "w", "h", "color"],
        "optional": ["filled", "bevel", "recessed"],
        "example": {"op": "rect", "x": 4, "y": 4, "w": 16, "h": 12, "color": "wood", "bevel": True},
    },
    "circle": {
        "summary": "Draw a midpoint pixel-art circle centered at (cx, cy) with radius r.",
        "required": ["cx", "cy", "r", "color"],
        "optional": ["filled"],
        "example": {"op": "circle", "cx": 16, "cy": 16, "r": 8, "color": "grass", "filled": True},
    },
    "ellipse": {
        "summary": "Draw a filled or outlined ellipse centered at (cx, cy) with radii (rx, ry).",
        "required": ["cx", "cy", "rx", "ry", "color"],
        "optional": ["filled"],
        "example": {"op": "ellipse", "cx": 16, "cy": 24, "rx": 10, "ry": 4, "color": "shadow"},
    },
    "bezier": {
        "summary": "Draw a quadratic or N-degree Bezier curve through control points.",
        "required": ["points", "color"],
        "optional": ["thickness", "pixel_perfect", "stable"],
        "notes": ["Set pixel_perfect: true only at thickness 1 to remove redundant L-turns before painting.",
                  "Set stable: true at thickness 1 so reversing control points renders the same pixels."],
        "example": {"op": "bezier", "points": [[2, 20], [16, 4], [30, 20]], "color": "wood", "thickness": 2},
    },
    "polygon": {
        "summary": "Draw a filled or outlined polygon from [x, y] vertices.",
        "required": ["points", "color"],
        "optional": ["filled"],
        "example": {"op": "polygon", "points": [[4, 16], [16, 4], [28, 16]], "color": "roof", "filled": True},
    },
    "fill": {
        "summary": "4-way flood fill starting at (x, y).",
        "required": ["x", "y", "color"],
        "optional": [],
        "example": {"op": "fill", "x": 8, "y": 8, "color": "water"},
    },
    "grid": {
        "summary": "Draw pixels from an ASCII art row grid ('.' and ' ' are transparent).",
        "required": ["rows"],
        "optional": ["x", "y", "colors"],
        "example": {"op": "grid", "x": 0, "y": 0, "rows": ["..oo..", ".oggo."]},
    },
    "dither": {
        "summary": "Fill a rectangle with checkerboard or ordered Bayer 2x2 / 4x4 dithering.",
        "required": ["x", "y", "w", "h", "color_a", "color_b"],
        "optional": ["mode", "ratio"],
        "example": {"op": "dither", "x": 0, "y": 0, "w": 16, "h": 16, "color_a": "grass", "color_b": "grass_d", "mode": "bayer2x2", "ratio": 0.5},
    },
    "band_gradient": {
        "summary": "Flat color bands with Bayer 4x4 dithering strictly along band edges.",
        "required": [],
        "optional": ["x", "y", "w", "h", "ramp", "hue_ramp", "color", "direction", "strip"],
        "example": {"op": "band_gradient", "x": 0, "y": 0, "w": 32, "h": 16, "hue_ramp": {"n": 5, "hue": 210}, "direction": "vertical", "strip": 0.33},
    },
    "solid": {
        "summary": "Smooth-min SDF metaball union of capsules/ellipsoids with normal-mapped lighting.",
        "required": ["primitives"],
        "optional": ["ramp", "hue_ramp", "color", "light", "k", "ambient", "dark", "gloss", "shine", "cut", "inflate", "inflate_mix", "dither_strip"],
        "example": {"op": "solid", "primitives": [{"type": "capsule", "ax": 16, "ay": 10, "bx": 16, "by": 24, "ra": 5, "rb": 7}], "hue_ramp": {"n": 5, "hue": 140}, "inflate": 3},
    },
    "flame": {
        "summary": "Deterministic FBM-driven animated pixel-art flame with rising embers.",
        "required": [],
        "optional": ["x", "y", "ground", "t", "height", "width", "ramp", "speed", "rough", "sway_amp", "dither_strip", "seed", "embers"],
        "example": {"op": "flame", "x": 16, "ground": 30, "height": 22, "width": 7, "embers": 4},
    },
    "smoke": {
        "summary": "Deterministic FBM-warped translucent pixel-art smoke plume.",
        "required": [],
        "optional": ["x", "y", "ground", "t", "height", "width", "ramp", "speed", "rough", "sway_amp", "warp", "dither_strip", "seed"],
        "example": {"op": "smoke", "x": 16, "ground": 28, "height": 32, "width": 2.5, "warp": 18},
    },
    "ik_limb": {
        "summary": "2-bone analytical inverse kinematics limb rendered with smooth SDF shading.",
        "required": ["start", "target", "l1", "l2"],
        "optional": ["color", "direction", "dir", "radius", "radius_a", "radius_b", "radius_c", "ramp", "colors", "cols", "hx", "hy", "fx", "fy", "w0", "w1"],
        "example": {"op": "ik_limb", "start": [10, 16], "target": [22, 26], "l1": 9, "l2": 9, "direction": 1, "color": "wood"},
    },
    "bend": {
        "summary": "Inverse-bilinear spine deformation of a named `def` via `pose` or auto-animated `wave`.",
        "required": ["def", "rest"],
        "optional": ["pose", "wave", "reach", "x", "y"],
        "example": {"op": "bend", "def": "tail", "rest": [[4, 16], [16, 16], [28, 16]], "wave": {"amp": 3.0, "wavelength": 16.0, "from": 0.1}},
    },
    "spine_rig": {
        "summary": "Full-body Spine + 2-bone IK animated biped creature with guaranteed forward gait, anatomical knee/elbow bends, depth-darkened far limbs, and strict back-to-front Z-order.",
        "required": [],
        "optional": ["cx", "ground_y", "facing", "dir", "action", "pose", "frame", "total_frames", "body_hue", "hue", "body_sat", "sat", "eye_color", "horns", "tail", "scale", "shadow"],
        "example": {"op": "spine_rig", "facing": "right", "action": "walk", "body_hue": 270, "horns": True, "tail": True},
    },
    "text": {
        "summary": "Render crisp 3x5 bitmap pixel text.",
        "required": ["text"],
        "optional": ["x", "y", "color", "scale"],
        "example": {"op": "text", "x": 2, "y": 2, "text": "LV 9", "color": "#ffffff", "scale": 1},
    },
    "particles": {
        "summary": "Looping procedural particles (smoke, leaves, rain, sparks).",
        "required": ["color"],
        "optional": ["x", "y", "w", "h", "count", "frame", "total_frames", "mode", "size", "seed", "attach_chimney"],
        "example": {"op": "particles", "x": 0, "y": 0, "w": 32, "h": 32, "count": 10, "color": "cream", "mode": "sparks"},
    },
    "scatter": {
        "summary": "Procedural surface texture accents clipped to target_color.",
        "required": ["color"],
        "optional": ["x", "y", "w", "h", "density", "seed", "target_color", "pattern"],
        "example": {"op": "scatter", "x": 0, "y": 0, "w": 32, "h": 32, "color": "grass_l", "target_color": "grass", "pattern": "grass"},
    },
    "stamp": {
        "summary": "Blit a reusable `def` canvas. With no rotation, wrap='x', 'y', or 'xy' continues a motif across tile edges.",
        "required": ["def"],
        "optional": ["x", "y", "flip_x", "flip_y", "remap", "angle", "pivot", "ramp_shift", "wrap"],
        "example": {"op": "stamp", "def": "leaf", "x": 15, "y": 4, "wrap": "xy"},
    },
    "load_png": {
        "summary": "Blit an external PNG file (forbidden in `--fresh` mode).",
        "required": ["path"],
        "optional": ["x", "y", "crop", "flip_x", "flip_y"],
        "example": {"op": "load_png", "path": "base.png", "x": 0, "y": 0},
    },
    "mirror_x": {"summary": "Mirror left half of canvas onto right half.", "required": [], "optional": [], "example": {"op": "mirror_x"}},
    "mirror_y": {"summary": "Mirror top half of canvas onto bottom half.", "required": [], "optional": [], "example": {"op": "mirror_y"}},
    "material": {"summary": "Structured native material plane (rock, cobble, soil, leaves, bark, grass, water, cloth, wood, roof).", "required": ["kind"], "optional": ["x", "y", "w", "h", "seed", "color", "colors"], "flexible": True, "example": {"op": "material", "kind": "rock", "x": 0, "y": 0, "w": 32, "h": 32}},
    "ui_part": {
        "summary": "Beveled interface piece at its final size: panel, button, slot, bar, gauge, banner, tab, checkbox, knob, crest, divider, cursor, label.",
        "required": ["part"],
        "optional": ["x", "y", "w", "h", "style", "frame", "content", "accent", "pattern", "state", "label", "icon", "level",
                     "segments", "layer", "shape", "ring", "fill", "curve", "corners", "color", "on"],
        "example": {"op": "ui_part", "part": "bar", "style": "metal", "frame": "silver", "accent": "#c8262c", "level": 0.6, "w": 72, "h": 14},
        "notes": [
            "For a whole matching set with states, slices and a preview use: pixelai ui \"gold fantasy interface\" -o kit/",
            "Set spec style to lineless: every part draws its own border.",
            "style: metal | arcane | cozy | retro. frame: silver, iron, gold, bronze, wood, bone, amethyst, navy, ink, or a color.",
            "content: color inside panels and slots. accent: color of buttons, stones, banners and of the fill of a bar or gauge.",
            "button state: normal, hover, pressed, focus, disabled; label or icon. slot state: normal, selected, disabled.",
            "tab state: active, inactive. checkbox state: on, off.",
            "bar: level 0..1, segments, layer all | under | progress | tip. Height 13 or more gets a two-pixel rail.",
            "gauge: shape heart | orb | gem | drop | shield, level 0..1, ring none | thin | thick, fill liquid | side. Size is w.",
            "label: on scene draws an outline for any background; on panel draws plain text for the content color.",
            "pattern: none, clouds, stars, plaid, lattice. It repeats every 32 pixels, so tile the center of a slice instead of stretching it.",
        ],
    },
    "greenery": {
        "summary": "Grass and leaves drawn blade by blade: seamless tiles, hanging edges, islands, bushes, topiary balls, tufts.",
        "required": ["kind"],
        "optional": ["x", "y", "w", "h", "color", "ramp", "leaf", "scale", "calm", "light", "seed", "sway", "frame", "shadow_color"],
        "example": {"op": "greenery", "kind": "bush", "color": "#66bb3c", "seed": 2},
        "notes": [
            "kind: tile (seamless on four sides) | fade (light to shade, seamless left-right) | edge (turf hanging over a ledge,",
            "  transparent below, seamless left-right; lay it over a dirt or stone tile) | island (floating or cliff-top mound)",
            "  | bush | ball (topiary) | tuft (standing blades). For a tree, a mossy rock or an ivy wall use shaded_parts with",
            "  \"texture\": \"leaves\" or \"grass\" on the part.",
            "Size: bush, island, ball and tuft fill the canvas and leave room for the outline: use a 16x16 or 32x32 canvas and omit w and h.",
            "  Tiles default to 32x32 and get no outline.",
            "color is the sunlit color of the plant; the engine grows the darker, cooler tones. Autumn #e8843a, blossom #e983b0, dry #c8b04a.",
            "  `ramp` sets the exact colors instead: four or five, dark to light.",
            "leaf: grass | leaves (bush defaults to leaves). scale 0.5-4 sizes the leaves. seed grows another plant of the same kind.",
            "calm 0-1 (tile only): 0 is a dense weave, 1 is open with patches. For a floor under characters use the terrain op instead:",
            "  {\"op\": \"terrain\", \"ground\": \"grass\", \"tile_size\": 16}.",
            "sway: true moves the tips in a 4-frame wind loop (render to .gif). Plants of one scene should share color and light.",
        ],
    },
    "terrain": {
        "summary": "Game ground with flat color masses and uneven borders: seamless tile, 16-tile Wang atlas, or a whole painted map.",
        "required": ["kind"],
        "optional": ["x", "y", "ground", "on", "tile_size", "mask", "variant", "rows", "legend", "seed", "colors", "animate", "frame"],
        "example": {"op": "terrain", "kind": "map", "tile_size": 16, "rows": ["gggg", "ggss", "ss~~"], "seed": 1},
        "notes": [
            "grounds: grass forest autumn snow sand dirt cobble pebbles slabs flagstones brick planks; liquids: water sea swamp lava ice; pit is a hole.",
            "kind tile: one seamless tile of `ground`; variant 0-3 are interchangeable, 0 is the quiet one. With `on`, `mask` picks a border tile.",
            "kind atlas: canvas 4 x tile_size square, row-major masks: 1 NW, 2 NE, 4 SE, 8 SW belong to the upper ground. `ground` and `on`",
            "  go in any order: the engine knows that grass lies over dirt and sand over sea. For a game use `pixelai tileset`, which exports it.",
            "kind map: rows of letters, one per cell: g grass, f forest, a autumn, n snow, s sand, d dirt, w water, ~ sea, m swamp, i ice, v lava,",
            "  c cobble, p pebbles, l slabs, k flagstones (a dungeon), b brick, = planks, o pit. `legend` adds letters. Painted in one piece, so nothing",
            "  repeats. Paths and rivers need two cells of width to keep their shape. Put `scenery` props on top, from back to front.",
            "walls, in maps: # is a wall that people built, % is rock. It shows its front, a cell and a half tall, in its own last rows, so leave two rows",
            "  of # or % over each room. Behind that it is dark. Flagstones that end at a liquid or a pit get a kerb and show their side.",
            "tile_size 16 (default), 24 or 32. As loose tiles, cobble and sea need 32 to show their stones and foam; in a map 16 is fine.",
            "colors recolors a ground or a wall as a family: {\"grass\": \"#c9a24a\", \"wall\": \"#8a6f5c\"}. animate: true loops the liquids in 8 frames",
            "  (render to .gif).",
        ],
    },
    "scenery": {
        "summary": "Map props that match terrain, seen from above: trees, plants, stones, fences, bridges, lamps, camps, wells, boats, houses and dungeons.",
        "required": ["kind"],
        "optional": ["x", "y", "w", "h", "color", "accent", "light", "seed", "build", "wall", "links", "along", "snow", "shadow", "shadow_color", "animate", "frame"],
        "example": {"op": "scenery", "kind": "pine", "x": 4, "y": 2, "seed": 1},
        "notes": [
            "32x32: tree pine palm willow bare well tent boat. 32x16: log. 16x32: lamp. House: 64x64. 16x16: bush rock pot fern flowers stump",
            "  barrel crate sign mushrooms reeds lily campfire fence. Each kind has one native size and its pixels are placed for it.",
            "  Do not scale a prop: use several, with different seeds.",
            "dungeons and caves: 32x32 door stairs; 16x32 torch banner pillar statue; 16x16 chest brazier candles bones urn rubble stalagmite crystal web.",
            "  door, torch and banner hang on the front of a wall: their y plus their height is the first row of the floor under it. A web goes higher.",
            "  rug takes w and h like a bridge (default 32x48) and lies under everything else. stairs is a hole with steps that go down.",
            "house takes w 48-112 and h 48-96 in steps of 16. color is the roof, accent the plaster. wall: plaster, logs or stone. The seed moves",
            "  the door and the chimney. bridge takes w and h (16-160, default 32x48): boards lie across the way you walk, along south or east.",
            "  Use it over water instead of planks, which are an indoor floor. Draw it before the other props.",
            "build picks a version. tree: round, tall, wide or young. door: closed, open, bars, or up (steps that rise). chest: closed, open. pillar: whole,",
            "  broken. bones: skull, skeleton, loose. urn: tall, round, broken. crystal: cluster, pair. banner: crown, sun, sword.",
            "  Without it doors, chests and pillars take the first one, and the seed picks for the rest (a tree is never young by chance).",
            "fence is a 16x16 cell: links adds 1 north, 2 east, 4 south, 8 west for each neighbor cell that is also fence.",
            "color is the main color (leaves, stone, clay, wood); accent the second one (trunk, petals, cut wood, bridge posts, stripe of a boat).",
            "  Wood is one family in trunks, stumps, fences and bridges. Recolor it in all of them or in none, or they stop matching.",
            "shadow: contact (default) stays inside the cell, for a loose sprite; cast lies on the ground of a map and follows the hour of `mood`;",
            "  false for none. Overlapping shadows never darken the ground twice.",
            "With a dark `mood` lamps, windows, campfires, torches, braziers, candles and open chests give a warm light, and crystals a cool one.",
            "  animate: true moves the flames (render to .gif).",
            "snow: true lays snow on the prop, for winter maps. Order props by the y of their feet, back to front.",
        ],
    },
    "backdrop": {
        "summary": "Battle or title background in one color family, quiet enough to stay behind characters; can loop.",
        "required": ["kind"],
        "optional": ["x", "y", "w", "h", "color", "contrast", "seed", "animate", "frame"],
        "example": {"op": "backdrop", "kind": "swirl", "color": "#6f4a66", "seed": 1},
        "notes": [
            "kind: flow (marbled ribbons: dread, fire, dream) | swirl (spiral: magic, dizziness) | rays (sunburst and rings: boss, duel)",
            "  | ridges (three flat silhouettes in one color). For a real place outdoors use the landscape op.",
            "contrast 0.2-1, default 0.6, is the lightness range. Keep it under 0.7 behind characters; the engine keeps bright veins off the stage.",
            "Choose a color far from the characters in lightness: dark fighters want a mid or light backdrop, light fighters a dark one.",
            "animate: true loops it in 8 frames (render to .gif). Typical canvases: 240x136, 256x144, 320x180.",
        ],
    },
    "landscape": {
        "summary": "Side view of a place in planes with air between them: parallax for platform games, battle grounds, title screens.",
        "required": [],
        "optional": ["biome", "hour", "season", "x", "y", "w", "h", "seed", "floor", "colors", "only", "skip", "pan", "animate", "frame"],
        "example": {"op": "landscape", "biome": "mountains", "hour": "sunset", "seed": 1},
        "notes": [
            *(f"{'biome: ' if k == 0 else '  | '}{name} ({biome.note})" for k, (name, biome) in enumerate(BIOMES.items())),
            f"hour: {' | '.join(AIRS)}. season: {' | '.join(SEASONS)}. The hour is painted by the op: do not add mood to the spec as well.",
            "Canvas from 128x72 to 640x360, wider than tall; 320x180 fills 1080p at 6x. seed gives another place of the same kind.",
            "floor (default 0.155) is the share of the picture that the ground takes: 0.36 for fighters standing on it, 0 when the game draws its own ground.",
            "only and skip choose planes by name. The planes, back to front, and the speed of each one: pixelai landscape --list.",
            "animate: true moves the camera pan pixels and back in 24 frames (render to .gif). Without animate, pan is a fixed camera position.",
            "pixelai landscape \"mountains at sunset\" -o DIR exports every plane as its own PNG, plus a Godot scene.",
        ],
    },
    "face": {
        "summary": "Expressive 32x32 dialogue face: traits plus one of 26 expressions.",
        "required": [], "optional": ["x", "y", "width", "height", "expression", "facing", "tilt", "drop", "head", "skin", "eyes", "eye_color",
                                     "eye_color_right", "iris", "gaze", "hair", "hair_tips", "hair_style", "hair_length", "outfit", "cloth", "trim", "accent",
                                     "gear", "hat_color", "horn_color", "glasses_color", "heavy_brows", "mouth", "blush", "shade", "outline"],
        "example": {"op": "face", "expression": "smile", "hair": "#3f7fc0", "hair_style": "sweep", "hair_length": "bob", "eyes": "round",
                    "eye_color": "#d08a2a", "outfit": "robe", "cloth": "#4b3f78", "gear": ["glasses"]},
        "notes": [
            "Start with: pixelai new \"retrato de maga de pelo azul\" -o maga/ ; make the whole set with: pixelai expressions maga/spec.json",
            "Use spec style lineless: the op draws its own ink, tinted by the material it borders. A portrait is always 32x32; in a bigger scene set x, y, width: 32, height: 32.",
            *face_vocabulary(),
            "head: soft | slim | square | round. facing: left | right | front. gaze: [dx, dy] in pixels. hair_tips colors the back of shoulder and long hair.",
            "mouth and blush (0-3) override the expression. trim colors collars and metal; accent colors gems, ribbons, scarves and bands.",
        ],
    },
    "pixel_figure": {
        "summary": "16x16 character, creature or enemy written as rows of letters; the op adds material ramps, tinted ink outline, silhouette style and idle.",
        "required": ["rows", "map"], "optional": ["x", "y", "dx", "dy", "colors", "style", "accent", "tint", "burn", "line", "outline", "idle", "idle_kind", "waist", "frame",
                                                  "joints", "act", "acting", "pose", "views", "profile", "back", "below", "auto"],
        "example": {"op": "pixel_figure", "colors": {"body": "#d08a4a", "cloth": "#4a69a8", "eye": "#1c2438"},
                    "map": {"l": "body+1", "b": "body", "d": "body-1", "C": "cloth+1", "c": "cloth", "e": "cloth-1", "K": "eye"}, "burn": "K",
                    "rows": ["...lbbbbb...", "..lbbbbbbd..", "..lbbbbbbd..", "..lbKbbKbd..", "..lbKbbKbd..", "..bbbbbbbd..", "...bbbbdd...",
                             "..Ccccccce..", ".bbccccceeb.", ".bdccccceed.", "..ccccccee..", "..bbb..bdd.."]},
        "notes": [
            "Leave a free pixel all around: rows hold at most 14x14 on a 16x16 canvas. The figure stands on the bottom edge, centered; the outline is automatic, so never write it.",
            "map gives each letter a color name plus an optional tone step: body, body+1 (lit), body-1 (shade), body-2 (deep). '.' is empty.",
            "Design order: silhouette in one letter, then the head at a third to half of the height, eyes 1x2 pixels, then one shade side and one accent. No texture, no single stray pixels.",
            "Name a color glow to keep it lit in style ink; letters in burn (the eyes) take accent there.",
            "Recipes to copy: pixelai figures. idle: true is the old 4-frame loop (idle_kind breathe or hover); to animate a figure use its acts:",
            "act: idle, walk, run, jump, attack, hurt, defeat, or a list of them. The spec becomes an animation with its own times and clips. `pixelai act spec.json`",
            "  writes them all with the smallest cell that holds them, a sheet, GIFs, Godot frames and film.png to judge.",
            "joints: a grid like rows that names the part of every pixel: H head and hat, E eyes, M mouth, F other face marks, P loose on the head (plume, ears), T body,",
            "  L and R arms on the left and right of the picture, S and W what each one carries, l and r legs, K hem of a robe, C loose on the body (cape, tail), A and B wings.",
            "  Without joints `pixelai act` guesses them and paints joints.png for you to correct.",
            "acting: {body: biped | hopper | flyer | floater, attack: slash | smash | claw | thrust | cast | lunge | throw | gaze, stance: a pose added to all of them,",
            "  poses: {act: {frame: changes}}}. pose: one pose, for a still. Every field of a pose: pixelai act --list. Craft: pixelai knowledge get characters-and-motion.",
            "views: [down, left, right, up] or some of them, for a map seen from above: one clip per act and direction, such as walk_up. `pixelai act spec.json --views all` writes them.",
            "  profile: {rows, joints, map} is the figure from the side, looking to the right: one eye with skin before the outline, the nose or the beak on the outline, the hair",
            "  behind, L (the near arm) over the body, l (the near leg) in front of r. Looking left it is turned over. back: the same from behind, typed as it is seen: what it holds",
            "  on the right of its front is on the left of its back. `pixelai act` starts both from the front for you to correct. poses.attack_down changes one direction.",
            "auto: prints of what `pixelai act` guessed. A guess follows rows when you change them; a drawing that you correct is yours and stays. Leave this field as it is.",
            "  below: rows of the cell under the ground. A still from another side: pose: {\"view\": \"right\"}.",
        ],
    },
    "cel_parts": {
        "summary": "Character, creature or enemy from flat shapes: one base tone, one shadow plane and dark tinted ink per part; style ink makes a black silhouette with glowing eyes.",
        "required": ["parts"], "optional": ["x", "y", "size", "style", "colors", "accent", "tint", "line", "shadow", "outline", "idle", "frame", "axis", "act", "acting", "pose", "views", "profile", "below", "auto"],
        "example": {"op": "cel_parts", "size": 32, "style": "cel", "colors": {"body": "#5a8f6a", "eye": "#20182c"}, "parts": [
            {"shape": "limb", "points": [[13.5, 24], [13, 29]], "width": 3, "color": "body", "mirror": True},
            {"id": "body", "shape": "polygon", "points": [[16, 9], [22.5, 13], [23.5, 22], [16, 26.5], [8.5, 22], [9.5, 13]], "smooth": True, "color": "body"},
            {"shape": "stamp", "at": [13, 16], "rows": ["KW", "KK", "KK"], "map": {"K": "eye", "W": "#ffffff"}, "mirror": True, "burn": True}]},
        "notes": [
            "32x32 is the largest figure: coordinates are pixels of that canvas (feet near y=29.5, axis x=16). At 16x16 use pixel_figure. List parts back to front.",
            "Keep it to 6-14 parts, limbs at least 3 wide, eyes 2x2 or 2x3 pixels as stamps. If a detail needs less than 2 pixels, leave it out.",
            "shape: polygon (points, smooth) | ellipse (cx cy rx ry angle) | limb (points, width, root, peak, tip: shares of the width) | stamp (at, rows, map: exact pixels, never scaled).",
            "mirror: true repeats the part on the other side of the axis. on: id keeps a marking inside an earlier part. line: false removes the ink around a part.",
            "shade 0-0.5 sizes the shadow plane, lit 0-2 the lit edge, dark 1-2 sends a part back. Do not draw shadows as parts.",
            "style ink: near-black figure tinted by tint; parts with glow keep their color and stamps with burn (the eyes) take accent.",
            "line: one ink color for the whole figure, e.g. navy on a white bird. shadow: true or a color adds a ground ellipse.",
            "Recipes: pixelai figures. idle: true is the old 4-frame loop, where move: [dx, dy] is how far a part swings; to animate a figure use its acts:",
            "act: idle, walk, run, jump, attack, hurt, defeat, or a list. `pixelai act spec.json` writes them all, with film.png to judge. Light and ink are computed again in every pose.",
            "bone on every part says what it follows: H head and hat, E eyes, M mouth, F other face marks, P loose on the head (plume, ears), T body, L and R arms on the left and",
            "  right of the picture, S and W what each one carries, l and r legs, K hem of a robe, C loose on the body (cape, tail), A and B wings. Arms and legs drawn as one limb",
            "  of three points bend at the middle one. Without bones `pixelai act` guesses them and paints joints.png. lid: the color an eye takes when it closes.",
            "acting, pose, views and below work as in pixel_figure (pixelai guide --op pixel_figure). side: front or back on a part keeps it for that side, such as a beard or the",
            "  hair on a nape; without it both show it. The face is always in front, and from behind the cape and the hair come forward.",
            "profile: a list of parts like parts, back to front, for the figure that looks to the right (and, turned over, to the left). L and S, the near arm, go last.",
            "auto: prints of what `pixelai act` guessed, as in pixel_figure. Leave this field as it is.",
        ],
    },
    "building": {"summary": "Top-down 3/4 cozy building generator.", "required": [], "optional": ["x", "y", "w", "h", "roof_style", "wall_color", "roof_color", "timber_frame", "chimney", "smoke", "shadow_opacity"], "flexible": True, "example": {"op": "building", "x": 8, "y": 10, "w": 64, "h": 64}},
    "tilemap": {"summary": "Ortho or 2:1 isometric tilemap composer.", "required": ["map", "rows"], "optional": ["mode", "tile_w", "tile_h", "x", "y"], "flexible": True, "example": {"op": "tilemap", "mode": "ortho", "tile_w": 16, "tile_h": 16, "map": {"G": "grass"}, "rows": ["GG", "GG"]}},
    "autotile": {"summary": "16-tile Wang bitmask autotile atlas.", "required": [], "optional": ["x", "y", "tile_size", "inner", "outer", "lip", "seed"], "flexible": True, "example": {"op": "autotile", "tile_size": 16, "inner": "water", "outer": "grass"}},
    "char_rig": {"summary": "4/8-direction humanoid character rig (16 or 32px).", "required": [], "optional": ["x", "y", "size", "dir", "pose", "perspective", "frame", "hat", "shirt", "pants"], "flexible": True, "example": {"op": "char_rig", "size": 32, "dir": "down", "pose": "idle"}},
    "portrait_rig": {"summary": "Bust / Fields-of-Mistria style character portrait generator.", "required": [], "optional": ["x", "y", "width", "height", "style", "preset", "face_dir"], "flexible": True, "example": {"op": "portrait_rig", "width": 64, "height": 80, "face_dir": "front"}},
    "animal_rig": {"summary": "Cozy farm animal rig (chicken, cow, pig, sheep, duck, rabbit).", "required": [], "optional": ["x", "y", "species", "variant", "dir", "pose", "perspective", "frame", "emotes"], "flexible": True, "example": {"op": "animal_rig", "species": "chicken", "dir": "right", "pose": "walk"}},
    "item_rig": {"summary": "Parametric RPG item generator (potion, sword, shield, gem, lantern, etc.).", "required": [], "optional": ["x", "y", "kind", "size", "orientation", "state", "shine"], "flexible": True, "example": {"op": "item_rig", "kind": "potion", "size": 24}},
    "tone_rows": {
        "summary": "Item or small object typed pixel by pixel at 16x16; each letter is a tone of a material, dark to light.",
        "required": ["rows", "colors"], "optional": ["x", "y", "tones", "light", "grip"],
        "example": {"op": "tone_rows", "colors": {"blade": "#8f9bb0", "guard": "#e0a030", "grip": "#8a4b34"}, "rows": [
            ".........445", "........4452", ".......44432", "......44432.", ".....44432..", ".dc.44432...",
            ".cdc4432....", "..cdc32.....", "..ycdc......", ".yxwcdc.....", "yxw..cb.....", "xw.........."]},
        "notes": [
            "Use it for every item at 16x16. Shapes scaled down to 16px round to lumps; typed pixels stay sharp.",
            "Each color owns five characters, from deep shadow to glint. Without `tones` they go in the order of `colors`:",
            "  1st 12345 | 2nd abcde | 3rd vwxyz | 4th ABCDE | 5th VWXYZ. The third character is the color itself.",
            "A color may be a list of five tones, dark to light, picked by hand: \"blade\": [\"#5a1f35\", \"#b5322f\", \"#ef7a2a\", \"#ffcc4d\", \"#fff6d6\"].",
            "'.' is empty and '#' is ink, for eyes and holes. Every row has the same length; the drawing is centered.",
            "Draw at most 14x14 on a 16x16 canvas: the engine adds the 1px border. Do not type the border yourself.",
            "",
            "Light comes from the upper left. Per material: 4 on the lit side, 3 in the middle, 2 on the far side and under",
            "  overlaps, 1 only in the deepest corner, 5 on one to three pixels. Tones form patches of 3 pixels or more.",
            "Read a recipe before typing your own: pixelai new \"sword\" -o x/ writes one. Craft rules: pixelai knowledge get small-items.",
        ],
    },
    "effect": {
        "summary": "Animated effect (explosion, fire, magic, hit, smoke...) at 16x16 or 32x32: a timeline of flat marks that are born, move fast, cool down and break up.",
        "required": [], "optional": ["name", "marks", "theme", "colors", "size", "frames", "loop", "start", "x", "y", "frame"],
        "example": {"op": "effect", "size": 32, "loop": False, "frames": 6, "theme": "fire", "marks": [
            {"mark": "disc", "born": 0, "life": 1, "r": 7, "heat": 1, "note": "one dark frame makes the flash look brighter"},
            {"mark": "star", "born": 1, "life": 1, "r": 13, "points": 7, "heat": 5},
            {"mark": "cloud", "born": 2, "life": 4, "count": 5, "spread": [5, 9], "r": [6, 5], "hollow": 0.35, "heat": [4, 3, 2]},
            {"mark": "sparks", "born": 2, "life": 4, "count": 7, "start": 10, "reach": 6, "length": 5, "heat": [4, 2]}]},
        "notes": [
            "Do not start from zero: pixelai new \"ice explosion\" -o x/ writes a finished one with its marks to edit, and pixelai effects lists every recipe.",
            "Give `marks`, or `name` for a recipe as it is. x, y put the center of the effect on the canvas (default: the middle) and start delays it, so a",
            "  character and two effects fit in one spec. frame shows a single still. Without frame_count the file lasts as long as the effect.",
            "Coordinates use a 32 grid on both sizes. Angles run clockwise on screen: 0 right, 90 down, 180 left, 270 up.",
            "colors: ramps from dark to light. glow is the energy (5 tones, the last one white hot) and smoke what it leaves (4). theme brings both: fire,",
            "  ice, poison, arcane, holy, shadow, electric, water, nature, blood, earth, wind, smoke, love. wood is there for torches and logs.",
            "",
            "Every mark: born and life in frames | at [x, y] | go [dx, dy], fast at first and then slower (pace 1 is steady) | ramp (glow) | heat, a step of",
            "  that ramp: 1 dark, 5 white hot | orbit [width, height, turns, start] turns around at | only 16 or 32, the size that shows it | mirror true adds its copy about x = 16 | note, for yourself.",
            "Most numbers accept a list that is read along the life of the mark: \"r\": [3, 7, 6] grows and settles, \"heat\": [5, 3, 2] cools down.",
            "  disc r squash core          | a ball; core true gives a bullet its hot middle",
            "  star r points inner uneven turn squash hole seed | the flash of a hit; hole [0, 0.7] opens it from the middle until only the points are left",
            "  cloud count spread r rise stagger turn fan hollow eat lit squash merge seed | bubbles of fire or smoke. hollow is the moment when each one starts",
            "        to be eaten (eat: center, below, above or an angle); lit \"top\" for smoke, \"core\" for fire",
            "  ring r width squash gaps    | a shock wave; squash 0.35 lays it on the ground",
            "  sparks count start reach length r fan turn gravity squash seed | chips and drops with a short trail; a negative reach gathers them",
            "  arc r width from to head squash tilt | a blade smear, or the arm of a whirl; head 0-1 is where it is thickest",
            "  bolt to bends sway width branches hold broken seed | lightning from at to to, another shape on each frame",
            "  glint r                     | a four-pointed star of light",
            "  spikes count length width base fan turn grow lit seed | ice, rock, thorns; lit \"core\" makes a burst of light",
            "  beam width length turn taper | a column of light or a laser",
            "  flame height width tongues sway turn seed | fire that loops; turn 180 makes the tail of a fireball",
            "  trail path long width       | a stroke that runs along path [[x, y], ...] and lets go of its start: wind, a whip, a ribbon of magic; long is the share seen at once",
            "  rows rows                   | typed pixels for what no shape says (a skull, a rune, a log): digits are steps of the ramp, \".\" is empty",
            "",
            "In a loop, births wrap around and a mark may live longer than the file: its copies overlap, which hides the repetition.",
            "Order is depth: the first mark is at the back. Craft rules, timing and sources: pixelai knowledge get effects.",
        ],
    },
    "shaded_parts": {
        "summary": "Any subject at 32px from described parts (shape, color, form, finish); the engine adds warm/cool shading. At 16px use tone_rows.",
        "required": ["parts"], "optional": ["x", "y", "size", "angle", "fit", "margin", "light", "colors", "grip"],
        "example": {"op": "shaded_parts", "size": 32, "light": "warm", "colors": {"body": "#a9713f"}, "parts": [
            {"id": "ball", "shape": "ellipse", "cx": 16, "cy": 16, "rx": 12, "ry": 12, "color": "body", "form": "round", "material": "wood"},
            {"shape": "stroke", "points": [[16, 7], [12, 16], [16, 25]], "width": 1.2, "smooth": True, "tone": -1, "on": "ball"}]},
        "notes": [
            "Author on a 32x32 grid whatever the output size; parts are painted from back to front, then the item is",
            "rotated by `angle` and fitted to the canvas (`fit: false` keeps the grid). Light comes from the upper left.",
            "`margin` is the empty border around it: 1 or 2 pixels, or 4 when flames, sparks or an aura need air.",
            "",
            "Shapes: polygon `points` | ellipse `cx cy rx ry` | rect `x y w h` | stroke `points width` (width may be [start, end])",
            "  | inset `of by` (a part's silhouette, shrunk by `by`). `smooth: true` curves points; `mirror: true` adds the copy about x=16.",
            "  An ellipse under 6 pixels is fitted to whole ones: equal rivets, pips and eyes come out equal wherever they fall.",
            "prism `points depth`: anything with corners seen in 3/4 (book, crate, ingot, anvil, coin). Draw the front face; depth [9, -7] pushes it",
            "  back to the right and up. The engine gives top, front and side their own light and a bright edge. Draw on a plane with",
            "  on: 'ID.top', 'ID.front' or 'ID.side'. `front` colors the front face apart. form is not used.",
            "drum `foot top r`: anything round and long seen in 3/4 (can, jar, barrel, tower, pot, well). `top` is the end that is seen; `r` may be [foot, top];",
            "  `belly` swells the middle, `open` 0-1 rounds the end (default 0.36), `cap` colors it, `hollow: true` opens it. Its planes are ID.body and ID.top.",
            "ring `of at width`: a hoop, label or seam that follows a drum; `at` 0 is the foot and 1 the seen end, `span: [-1, 0.2]` cuts it to a stretch.",
            "loop `cx cy rx ry width`: a stroke around an ellipse: hoops, handles, chain links, coils; `arc: [180, 360]` keeps its upper half (0 right, 90 bottom).",
            "wrap `of`: slanted seams across an earlier stroke or loop at equal steps, for ropes, braids, wrapped grips and candy stripes. Give it a `tone`, or a",
            "  `color` for stripes. `step` 4 apart, `lean` 0.6 (0 straight across, below 0 the other way), `width` 1, `span: [0, 0.4]` for a stretch of the line.",
            "form: round (any volume) | cylinder (handles, rods, bottles) | ridge (blades: one lit and one dark facet) | bevel (plates) | flat.",
            "  `axis: [[x, y], [x, y]]` sets the direction of a cylinder or ridge; the long axis is the default.",
            "material: metal | glass | liquid | gem | crystal | wood | stone | leather | cloth | paper | fruit | baked | meat | bone. Set it on every",
            "  part made of one: it brings its own reflections, worn edges, glints and grain. Preview: pixelai items --materials -o sheet.png",
            "  Extra forms that need a material: facets (rocks, nuggets, cut gems) | shard (crystals; axis runs from foot to tip) | face (a flat plane).",
            "  `facets: 0.6-1.6` sizes the planes, `vein: color` lights the cracks between them (lava, ore), `seed` changes the layout.",
            "  A prism with a material also takes `taper` (scale of the far face: lid, wedge) and `facing: \"top\"` when the points draw the top",
            "  (book, plank or crate from above). Its planes are ID.front, ID.top, ID.bottom, ID.left and ID.right; ID.side is the shaded one.",
            "finish: matte | satin | gloss | metal. Plain smooth shading for skin, or anything without a material.",
            "texture: brick | stone | planks | shingles (roofs) | weave (baskets) | bark | scales | fur | leaves | grass. Blocks shrink",
            "  toward the rim of round and cylinder forms, and small sprites show only patches of them. Options: {\"kind\": \"brick\", \"scale\": 0.5-4, \"angle\": degrees, \"seed\": n}. Ignored under 24px.",
            "  planks and bark run upright, and along the axis of a cylinder; use \"angle\": 90 for level boards on other forms.",
            "  leaves and grass are woven blade by blade and spill a pixel past the part; their color is the sunlit one.",
            "color: a key of `colors`, a palette key or #RRGGBB. Use a mid tone: the engine builds shadows and lights around it. In `colors`, a list of",
            "  five tones from dark to light is used as it is, for matter that glows or a ramp you picked by hand.",
            "",
            "Detail: `tone` -2..2 instead of `color` darkens or lightens what is already painted (seams, folds, glints, gem facets).",
            "`on: id` keeps a part inside an earlier part. `cut: true` makes a hole. `below: y` / `above: y` trims at a level (liquids).",
            "`cast: false` removes the contact shadow. `detail: true` skips the part under 24px, which includes 16x16 sprites. `grip: [x, y]` on the op reports the hand point.",
            "Any subject works the same way: a character is a robe, head, hat and hands; a creature is a body, wings and eyes. "
            "Worked specs: docs/shading.md.",
            "Work: silhouette first with 2 or 3 big parts, check, then trims, then tone marks of different lengths. Design rules: "
            "pixelai knowledge get art-direction.",
        ],
    },
    "nature_rig": {"summary": "Trees, bushes, rocks, flowers, and 4-stage crops.", "required": [], "optional": ["x", "y", "kind", "variant", "stage", "sway", "ground_base"], "flexible": True, "example": {"op": "nature_rig", "kind": "tree", "variant": "oak"}},
    "ui_rig": {"summary": "Native-dimension pixel UI (panel, bar, button, heart, slot).", "required": [], "optional": ["x", "y", "kind", "theme", "state", "fill", "w", "h"], "flexible": True, "example": {"op": "ui_rig", "kind": "panel", "theme": "wood", "w": 64, "h": 32}},
    "emote": {"summary": "Floating pixel emote bubble (heart, angry, sweat, zzz, exclamation, sick).", "required": [], "optional": ["x", "y", "kind", "frame"], "flexible": True, "example": {"op": "emote", "x": 16, "y": 2, "kind": "heart"}},
    "iso_tile": {"summary": "2:1 isometric diamond ground tile.", "required": ["cx", "cy", "rx", "ry", "color"], "optional": [], "flexible": True, "example": {"op": "iso_tile", "cx": 32, "cy": 32, "rx": 16, "ry": 8, "color": "grass"}},
    "iso_box": {"summary": "2:1 isometric extruded box with bevel and ground shadow.", "required": ["cx", "cy", "rx", "ry", "h"], "optional": ["top", "left", "right", "bevel", "ground_shadow"], "flexible": True, "example": {"op": "iso_box", "cx": 32, "cy": 32, "rx": 12, "ry": 6, "h": 10}},
    "iso_roof": {"summary": "2:1 isometric pyramid or gabled roof.", "required": ["cx", "cy", "rx", "ry", "h"], "optional": ["style", "left", "right", "gable", "eave_shadow", "bevel"], "flexible": True, "example": {"op": "iso_roof", "cx": 32, "cy": 32, "rx": 12, "ry": 6, "h": 8, "style": "pyramid"}},
    "iso_wall_rect": {"summary": "2:1 isometric wall opening (door/window) on left or right face.", "required": ["face", "x", "y"], "optional": ["w", "h", "color", "arch", "recessed", "role"], "flexible": True, "example": {"op": "iso_wall_rect", "face": "left", "x": 24, "y": 36, "w": 4, "h": 6}},
    "iso_structure": {"summary": "Depth-sorted multi-part 2:1 isometric structure with per-pixel Z-buffer.", "required": ["items"], "optional": ["origin_x", "origin_y", "step_x", "step_y", "bevel", "ground_shadow"], "flexible": True, "example": {"op": "iso_structure", "origin_x": 32, "origin_y": 30, "items": []}},
    "bone_rig": {"summary": "General-purpose 2D sprite bone rig with Voronoi binding, polygon paint overrides, joint overlap, and owner_map debugging.", "required": ["bones"], "optional": ["def", "src", "x", "y", "joint", "paint", "pose", "poses", "flip", "draw_bones", "debug_owners"], "example": {"op": "bone_rig", "def": "hero", "bones": [{"name": "body", "parent": None, "x": 16, "y": 24, "end_x": 16, "end_y": 12}]}},
    "gem": {"summary": "3D ray-traced faceted brilliant-cut gem with Fresnel reflection, internal refraction bounces, and Beer-Lambert absorption.", "required": [], "optional": ["x", "y", "size", "colors", "cols", "sigma", "ior", "tilt", "lean", "exposure", "ss", "angle"], "example": {"op": "gem", "size": 32, "tilt": 22}},
    "nova_smoke": {"summary": "Multi-phase smoke explosion (light column, shock rings, rising dome and billowing smoke clouds).", "required": [], "optional": ["x", "ground", "scale", "te", "colors", "cols", "seed"], "example": {"op": "nova_smoke", "x": 32, "ground": 60, "scale": 0.4}},
    "hellfire": {"summary": "Classic Doom-style rising wall-of-fire cellular heat-grid simulation.", "required": [], "optional": ["x", "w", "h", "ground", "colors", "cols", "power", "cool", "seed", "steps"], "example": {"op": "hellfire", "w": 32, "h": 32, "power": 1.0}},
    "fire_breath": {"summary": "Directional cone fire-breath effect from (hx, hy) between angle_a and angle_b.", "required": [], "optional": ["hx", "hy", "x", "y", "length", "angle_a", "angle_b", "open", "floor", "colors", "cols", "seed", "t"], "example": {"op": "fire_breath", "hx": 8, "hy": 24, "length": 40}},
    "beams": {"summary": "Blinking warning laser lines transitioning into bright beams with bloom and staggered volley scheduling.", "required": [], "optional": ["beams", "count", "width", "colors", "cols", "t", "t0", "gap", "warn_dur", "fire_dur", "origin_x", "origin_y", "target_x", "target_y", "spread", "seed"], "example": {"op": "beams", "count": 4, "width": 4, "gap": 0.1, "origin_x": 32, "origin_y": 4, "spread": 28}},
    "repeat_layer": {"summary": "Repeat a sprite across the canvas with animated scrolling for parallax backgrounds. Scroll by multiples of the sprite dimensions for seamless loops.", "required": ["def"], "optional": ["x", "y", "scroll_x", "scroll_y"], "example": {"op": "repeat_layer", "def": "background", "scroll_x": -32}},
    "sky": {"summary": "Banded horizon sky with optional band-edge Bayer 4x4 dithering.", "required": [], "optional": ["y0", "y1", "colors", "cols", "strip"], "example": {"op": "sky", "y0": 0, "y1": 40}},
    "clouds": {"summary": "Sun-lit flat-bottomed cumulus clouds.", "required": [], "optional": ["base", "h", "colors", "cols", "seed", "amount", "drift"], "example": {"op": "clouds", "base": 28, "h": 16}},
    "reflect": {"summary": "Animated rippled water reflection mirroring everything above y0.", "required": [], "optional": ["y0", "y1", "colors", "cols", "keep", "squash", "wob"], "example": {"op": "reflect", "y0": 32, "y1": 64}},
    "mist": {"summary": "Translucent animated mist/spray overlay.", "required": [], "optional": ["x", "y", "w", "h", "color", "col", "strength", "seed"], "example": {"op": "mist", "x": 0, "y": 24, "w": 64, "h": 16}},
    "rock_surface": {"summary": "Voronoi cracked-block rock heightfield with directional slope lighting and optional upward-facing moss.", "required": [], "optional": ["x", "y", "w", "h", "sx", "sy", "seed", "crack", "colors", "cols", "moss"], "example": {"op": "rock_surface", "w": 48, "h": 32}},
    "leaf_flicker": {"summary": "Subtle edge-only leaf-pixel wind flicker between still and moved defs.", "required": ["still"], "optional": ["moved", "x", "y", "density", "max_y", "seed"], "example": {"op": "leaf_flicker", "still": "tree_a", "moved": "tree_b", "max_y": 40}},
    "blob": {"summary": "Soft Bayer-dithered circular blob for glows, puffs, and organic accents.", "required": ["cx", "cy", "r", "color"], "optional": ["softness"], "example": {"op": "blob", "cx": 16, "cy": 16, "r": 8, "color": "#88d4ff", "softness": 0.6}},
    "ring": {"summary": "Hollow pixel-art ring (annulus) between r_inner and r_outer.", "required": ["cx", "cy", "r_outer", "r_inner", "color"], "optional": [], "example": {"op": "ring", "cx": 16, "cy": 16, "r_outer": 10, "r_inner": 7, "color": "#ffd24a"}},
    "grass": {"summary": "Animated swaying grass blades along a ground line with seamless loop support.", "required": [], "optional": ["x0", "x1", "ground", "count", "hmin", "hmax", "sway", "freq", "colors", "cols", "seed"], "example": {"op": "grass", "x0": 0, "x1": 64, "ground": 60, "count": 24, "sway": 2.0}},
    "branch_tree": {"summary": "Procedural recursive branching tree (oak, poplar, willow) with leaf clumps and wind.", "required": [], "optional": ["x", "base", "trunk", "width", "depth", "spread", "decay", "up", "clump_r", "hang", "wind", "bark", "colors", "cols", "seed"], "example": {"op": "branch_tree", "x": 32, "base": 60, "trunk": 18, "depth": 4, "spread": 0.55}},
    "conifer": {"summary": "Parametric pine/conifer tree with tiered boughs, bark trunk, wind sway, and optional distance haze.", "required": [], "optional": ["x", "base", "height", "h", "rx", "tiers", "wind", "haze", "haze_col", "bark", "colors", "cols", "seed"], "example": {"op": "conifer", "x": 32, "base": 60, "height": 44, "rx": 14}},
    "flow": {"summary": "General-purpose animated procedural flow effect (waterfall, steam, aura, geyser) with translucent alpha bands.", "required": [], "optional": ["preset", "x", "ground", "y", "height", "width", "speed", "warp", "calm", "sway", "direction", "alpha", "colors", "cols", "seed"], "example": {"op": "flow", "preset": "waterfall", "x": 32, "ground": 60, "height": 48, "width": 14}},
    "field": {"summary": "Evaluate a procedural scalar field (radial, linear, wave, rings, fbm, voronoi) with band-edge Bayer 4x4 dithering.", "required": [], "optional": ["mode", "x0", "y0", "x1", "y1", "x", "y", "w", "h", "cx", "cy", "radius", "freq", "speed", "band_width", "strip", "colors", "cols", "seed"], "example": {"op": "field", "mode": "radial", "colors": ["#182040", "#305694", "#68a8d6", "#ceeefc"]}},
    "parallax_blit": {"summary": "Horizontally wrapped parallax layer blit with optional integer scaling and smooth fractional sub-pixel scrolling.", "required": ["def"], "optional": ["shift_x", "speed_x", "scale", "y"], "example": {"op": "parallax_blit", "def": "hills", "speed_x": 0.5, "scale": 2, "y": 16}},
    "foliage": {"summary": "Older dithered canopy (prefer greenery, or shaded_parts with texture leaves). Multi-cluster organic foliage canopy with directional lighting, depth shading, wind sway, and band-edge Bayer 4x4 dithering.", "required": [], "optional": ["clusters", "cx", "cy", "radius", "count", "colors", "cols", "light_dir", "strip", "wind", "seed"], "example": {"op": "foliage", "cx": 32, "cy": 28, "radius": 18, "count": 7}},
    "surface": {"summary": "General procedural heightfield surface (fbm, voronoi, ridges, dunes, water, terrace, rock) with finite-difference slope lighting, optional ambient occlusion, banded dithering, and top-surface accents.", "required": [], "optional": ["mode", "x0", "y0", "x1", "y1", "x", "y", "w", "h", "scale", "relief", "steps", "speed", "strip", "light_dir", "colors", "cols", "top_colors", "top_threshold", "sx", "sy", "crack", "tilt", "warp", "sub", "ao", "seed"], "example": {"op": "surface", "mode": "ridges", "scale": 0.08, "relief": 2.4}},
    "limb": {"summary": "Tapered organic limb, branch, or trunk segment with cylindrical directional shading and band-edge Bayer 4x4 dithering.", "required": ["x0", "y0", "x1", "y1"], "optional": ["w0", "w1", "width0", "width1", "colors", "cols", "bark", "light_dir", "light", "strip", "dither_strip"], "example": {"op": "limb", "x0": 32, "y0": 56, "x1": 24, "y1": 20, "w0": 4.5, "w1": 1.8}},
}

# Generator fields are explicit so ignored agent inventions cannot masquerade
# as supported anatomy/material controls. This registry also drives help/lint.
_GENERATOR_FIELDS = {
    "material": "x y w h seed color colors kind",
    "building": "x y w h roof_style variant seed shadow_color wall_color roof_color trim_color foundation_color depth roof_h foundation_h ground_shadow shadow_opacity shadow_dx shadow_dy windows timber_frame door dormer chimney smoke name architecture massing_only",
    "char_rig": "x y size dir pose perspective frame act views acting auto skin hair eye shirt pants shoes hat tool handle shadow_color hair_style outfit trim morphology posture layers emit_anchors",
    "portrait_rig": "x y width height style preset face_dir dir expression gesture hat scar beard hair_style headband cheek_marks fill_background skin skin_l skin_d hair hair_l hair_d shirt shirt_d garment garment_d accent eye_color hat_color hat_light hat_dark ink beard_color headband_color headband_plate headband_emblem background cheek_mark_color",
    "animal_rig": "x y species variant dir pose frame act views acting auto total_frames perspective body shade deep_shade nest_prop ground_prop emotes shadow_color",
    "item_rig": "x y kind item orientation size shine frame shadow_color color secondary_color glass_color cork_color fill_level state flame_color",
    "nature_rig": "x y kind variant stage sway ground_base frame w h seed color trunk_color accent_color shadow_color foliage_color bark_ramp band_colors ramp fruit bush_ramp shape layout r style growth trunk_only fracture fracture_only deposit",
    "ui_rig": "x y kind component theme state selected color count w h frame_width inner_fill fill value fill_color segmented filled composition",
    "tilemap": "x y tile_w tile_h mode map rows step_x step_y variants variant_seed variant_weights",
    "autotile": "x y tile_size inner outer lip seed shore_fragments",
    "emote": "x y kind frame",
    "iso_tile": "cx cy rx ry color border",
    "iso_box": "cx cy rx ry h top left right bevel ground_shadow door windows window roof",
    "iso_roof": "cx cy rx ry h left right style gable eave_shadow bevel chimney",
    "iso_wall_rect": "face x y w h color arch recessed role",
    "iso_structure": "origin_x origin_y items step_x step_y bevel ground_shadow",
}
for _name, _fields in _GENERATOR_FIELDS.items():
    OP_SPECS[_name]["optional"] = sorted((set(OP_SPECS[_name]["optional"]) | set(_fields.split())) - set(OP_SPECS[_name]["required"]))
    OP_SPECS[_name].pop("flexible", None)

OP_SPECS["nature_rig"]["notes"] = [
    "Optional fracture for kind:rock, native w>=32,h>=32: profile = slab|spire|wedge|block|shard|twin; cuts integer [1,5], angle [-75,75] degrees. Seed controls geometric cuts rather than pixel noise. Inactive legacy controls fail explicitly.",
    "Fracture variants: boulder (bare), ore and mossy (upper-facet exposure). fracture_only:true hides deposits. Ore deposit pattern = vein|network|junction, width [0.03,0.12], seams integer [1,3] <=cuts; junction requires a real >=3-facet intersection and cuts>=2, without seams. Moss deposit coverage [0.1,0.5], slope [-0.5,0.5]. Material controls cannot substitute for mass variety.",
    "Optional growth graph for oak/fruit/sakura: growth.profile = upright|forked|multi_stem|gnarled|leaning|windswept.",
    "growth.lean [-1,1], spread [0.6,1.25], thickness [0.6,1.8], root_span [0.6,1.5]; unknown growth fields are errors.",
    "Growth trees require native w>=32, h>=40. trunk_only:true requires growth and reveals the complete trunk/root structure for review.",
    "The same graph drives trunk geometry and canopy supports. Inspect trunk-only and full renders; profile differences do not certify artistic quality.",
]
_RIG_ACTS = ("The spec becomes an animation with one clip per act and direction (walk_down, walk_left...), its own times and the frame of the blow. "
             "views: any of down, left, right, up (default: the ones the act has). Rhythm: \"acting\": {\"poses\": {\"walk\": {\"0\": {\"ms\": 160}}}}. "
             "`pixelai act spec.json` writes the whole set with sheet, GIFs, Godot frames and film.png to judge.")
OP_SPECS["animal_rig"]["notes"] = [
    "act: idle, walk, run, eat, sleep, rest, happy, angry, sad, surprised, sick, or a list of them. " + _RIG_ACTS,
    "variant: chicken white|brown|golden|dark; duck white|mallard|golden; rabbit white|brown|gray|golden; cow holstein|brown|cream|dark; pig pink|spotted|boar|golden; sheep white|cream|black|golden.",
    "shadow, emotes and nest_prop take true or false; ground_prop auto|grass|seeds|none. Leave out what the map already draws. Any other animal is an error: draw it as a pixel_figure.",
]
OP_SPECS["char_rig"]["notes"] = [
    "act: idle, walk, run, attack (a tool swing), or a list of them. " + _RIG_ACTS,
    "Optional morphology for top-down native size>=32 only: body_plan = balanced|stocky|slender|compact|long_legged|broad_shouldered|heavy.",
    "Morphology independently controls head_width, head_height, shoulder_width, waist_width, pelvis_width, torso_length and leg_length. Unknown keys and proportions exceeding headroom fail.",
    "Head_height and torso_length accept [0.7,1.2], leg_length [0.65,1.3], widths [0.65,1.5]. All four views share the same body proportions and ground anchor.",
    "Equipment is moved rigidly and its grip fitted to the pose; it is not stretched by body proportions. Equipment fitting is recorded in anatomy graph metadata.",
    "Optional posture uses lean [-0.15,0.15] and crouch [0,1.5] in canonical 32px coordinates; requires top-down native size>=32 and defaults to balanced morphology when omitted. Feet on the ground line remain fixed; head mass translates rigidly. Set distinct posture values per authored frame for body anticipation and recovery.",
    "Modular paper-doll templates (top-down native size>=32): outfit='base' renders a clean anatomical body base; hair_style='none' renders a clean bald head; layers accepts any subset of shadow|legs|arms_far|torso|arms_near|head|face|hair|hat (plus aliases body, arms); emit_anchors=true records exact per-frame pixel anchors in canvas attachments.",
    "Inspect all required directions/actions. Body-plan variety does not certify natural anatomy, acting or commercial finish.",
]
OP_SPECS["autotile"]["notes"] = [
    "Optional shore_fragments scatters detached 2-3 px clusters on the inner material near the transition. Give color and optionally shadow, reach (2..8 px, default 5), and density (0..100, default 45). Use palette colors and tiles at least 8x8.",
    "The effect preserves the outer 2px of every tile and does not paint the main lip or add texture to solid tiles. Inspect the rendered neighborhood, not just the atlas.",
]

OP_SPECS["tilemap"]["notes"] = [
    "Optional ortho variants: variants maps existing tokens to alternate def names, e.g. {'G':['sparse','dense']}. The mapped base def is included automatically.",
    "Each participating def must match tile_w x tile_h (at least 5x5); the outer two pixels on each side must match the mapped base, ignoring hidden RGB. Validate before export and inspect the mixed scene at 1x.",
    "Optional variant_weights sets relative frequency per token and participating def (1..1000; omitted weights default to 1). A weight is not a per-map quota.",
    "variant_seed (signed 64-bit integer, default 0) picks reproducibly per local row, column, and token. Changes elsewhere in the map do not shuffle unchanged cells.",
]

OP_SPECS["building"]["notes"] = [
    "Optional architecture mode requires native w>=64,h>=64: profile = longhouse|l_wing|t_plan|courtyard|stepped|tower.",
    "architecture.rotation = 0|90|180|270; wall_height [0.8,1.2], roof_pitch [0.7,1.3]. Unknown or inactive legacy controls fail explicitly.",
    "massing_only:true requires architecture and removes doors/windows. Compare projected footprint corners, roof ridges and connected masses independently of palette and ornament.",
    "Architecture uses a fixed oblique projection and depth-tested faces; this is not a navigable interior, collision proof or commercial-quality certification.",
]
OP_SPECS["ui_rig"]["notes"] = [
    "Optional composition for panel/button/slot: profile = quiet|brackets|header|sidebar|footer|tab; native w>=32,h>=24 subject to content/cap clearance.",
    "Composition border integer [2,6], padding [2,8], motif = facet|stud|chevron (inactive for quiet), ornament_budget [0,4], content_min positive [width,height]. Unsupported legacy controls fail.",
    "All six states are explicit: normal|hover|pressed|selected|disabled|focus. Protected content remains clear; sparse motifs stay inside fixed corner caps for nine-slice resizing.",
    "Universal manifests export a source-bound UI contract for a single composition per frame. Use uicheck on actual exported pixels; preserved caps do not prove text fit, focus behavior or artistic quality.",
]


POST_OP_SPECS: dict[str, dict[str, Any]] = {
    "dither_pairs": {
        "required": ["pairs", "color", "source_colors"], "optional": ["axis"],
        "notes": ["Places pairs at author-chosen [x, y] anchors along an interior color transition.",
                  "Use axis x (default) for horizontal pairs or y for vertical pairs.",
                  "Targets must have four opaque neighbors and match one of source_colors.",
                  "The opaque bridge color must have luminance between the darkest and lightest source colors."],
        "example": {"op": "dither_pairs", "pairs": [[21, 18], [19, 20]],
                    "color": "transition", "source_colors": ["rojo", "carmin", "berry"]},
    },
    "outline": {"required": ["color"], "optional": ["selout", "selout_amount", "auto_pad", "directional_selout", "clean_jaggies", "selout_lit", "selout_shade", "light_dir", "exterior_only", "tone"]},
    "form_shade": {"required": [], "optional": ["light", "form", "finish", "min_area", "colors"],
        "example": {"op": "form_shade", "light": "warm", "finish": "matte", "colors": {"stone": {"texture": "stone"}, "ink": {"form": "flat"}}},
        "notes": [
            "Lights a drawing made of flat colors with any ops: each connected area of one color becomes a solid with warm/cool tones.",
            "Draw only silhouettes and flat areas; do not draw shadows or highlights yourself. Runs before the outline.",
            "form and finish as in shaded_parts; the default form, auto, makes rectangles plates and the rest round. `colors` sets them per color; {\"form\": \"flat\"} keeps a color as drawn, {\"texture\": \"brick\"} adds a surface (kinds: guide --op shaded_parts).",
            "Give joined volumes (head and body, two rocks) slightly different colors so each one gets its own light.",
            "Areas under min_area pixels (default 12), such as eyes, stay as drawn.",
        ]},
    "recolor_material": {"required": ["material"], "optional": ["target_colors", "reflectance", "recolor_outline"]},
    "drop_shadow": {"required": [], "optional": ["dx", "dy", "color"]},
    "pad": {"required": [], "optional": ["size"]},
    "shade": {"required": [], "optional": ["amount", "hue_shift"]},
    "cleanup": {"required": [], "optional": ["tol", "keep_lone"]},
    "pixel_perfect": {"required": [], "optional": []},
    "rim_light": {"required": [], "optional": ["ramp", "dir", "direction", "steps"]},
    "remove_bg": {"required": [], "optional": ["tol", "color", "flood", "erode"]},
    "erode": {"required": [], "optional": ["n"]},
    "trim": {"required": [], "optional": ["pad"]},
    "crop": {"required": ["x", "y", "width", "height"], "optional": []},
    "quantize": {"required": [], "optional": ["n", "colors", "palette", "dither"]},
    "smooth_edge": {"required": [], "optional": ["fill"]},
    "scale": {"required": ["factor"], "optional": []},
}


def lint_spec_fields(spec: dict[str, Any]) -> list[str]:
    """Return warnings for top-level fields that look like a typo. Notes of the author, such as "title", pass."""
    known = {*build_json_schema()["properties"], "background", "columns", "inherit_ops", "style_ref"}
    close = {key: difflib.get_close_matches(key, sorted(known), n=1, cutoff=0.75) for key in spec if key not in known}
    return [f"Unknown field {key!r} in the spec; did you mean {match[0]!r}?" for key, match in close.items() if match]


def lint_op_fields(op: dict[str, Any]) -> list[str]:
    """Return actionable warnings for unknown/misspelled fields on a drawing op."""
    kind = op.get("op")
    spec = OP_SPECS.get(str(kind))
    if not spec or spec.get("flexible"):
        return []
    allowed = UNIVERSAL_OP_FIELDS | set(spec["required"]) | set(spec["optional"])
    if "filled" in allowed and isinstance(op.get("fill"), bool):
        allowed = allowed | {"fill"}
    warnings: list[str] = []
    for key in op:
        if key not in allowed:
            match = difflib.get_close_matches(key, sorted(allowed), n=1, cutoff=0.55)
            hint = f"; did you mean {match[0]!r}?" if match else ""
            warnings.append(f"Unknown field {key!r} in op {kind!r}{hint}")
    return warnings


def lint_post_fields(post: dict[str, Any]) -> list[str]:
    """Return actionable warnings for unknown/misspelled fields on a post-processing op."""
    kind = post.get("op")
    spec = POST_OP_SPECS.get(str(kind))
    if not spec:
        return []
    allowed = {"op"} | set(spec["required"]) | set(spec["optional"])
    warnings: list[str] = []
    for key in post:
        if key not in allowed:
            match = difflib.get_close_matches(key, sorted(allowed), n=1, cutoff=0.55)
            hint = f"; did you mean {match[0]!r}?" if match else ""
            warnings.append(f"Unknown field {key!r} in post op {kind!r}{hint}")
    return warnings


def validate_managed_fields(spec: dict[str, Any]) -> None:
    """Reject unknown operation fields throughout a managed source spec."""
    def visit(value, path):
        if isinstance(value, dict):
            for key, child in value.items():
                if key in ("palette", "palette_ext", "colors", "map", "runtime", "clips"):
                    continue
                if key == "defs" and isinstance(child, dict):
                    for name, definition in child.items():
                        visit(definition, f"{path}.defs[{name}]")
                    continue
                if key in ("ops", "post"):
                    if not isinstance(child, list):
                        raise ValueError(f"{path}.{key} must be an array")
                    for index, operation in enumerate(child):
                        if not isinstance(operation, dict):
                            raise ValueError(f"{path}.{key}[{index}] must be an operation object")
                        registry = POST_OP_SPECS if key == "post" else OP_SPECS
                        if operation.get("op") not in registry:
                            raise ValueError(f"{path}.{key}[{index}]: unknown operation")
                        warnings = lint_post_fields(operation) if key == "post" else lint_op_fields(operation)
                        if warnings:
                            raise ValueError(f"{path}.{key}[{index}]: {'; '.join(warnings)}")
                visit(child, f"{path}.{key}")
        elif isinstance(value, list):
            for index, child in enumerate(value):
                visit(child, f"{path}[{index}]")
    visit(spec, "spec")


def format_op_list() -> str:
    """Return a compact, token-efficient list of all ops, post ops, and palettes."""
    lines = ["# pixelai-tools — Ops & Post-Processing Index", "", "## Drawing Ops (`ops`)"]
    for name, meta in OP_SPECS.items():
        lines.append(f"- `{name}`: {meta['summary']}")
    lines.append("")
    lines.append("## Post-Processing Ops (`post`)")
    lines.append("- " + ", ".join(f"`{k}`" for k in POST_OP_SPECS))
    lines.append("")
    lines.append("## Palettes")
    lines.append("- " + ", ".join(f"`{k}`" for k in list_palettes()))
    lines.append("")
    lines.append("Run `pixelai guide --op <name>` for detailed fields and an example.")
    return "\n".join(lines)


def format_op_guide(op_name: str) -> str:
    """Return focused documentation for a single drawing op or post-processing op."""
    import json

    key = op_name.strip().lower()
    if key in OP_SPECS:
        meta = OP_SPECS[key]
        lines = [
            f"# op: `{key}`",
            meta["summary"],
            f"- Required fields: {', '.join(meta['required']) or 'none'}",
            f"- Optional fields: {', '.join(meta['optional']) or 'none'}",
            f"- Universal flags: {', '.join(sorted(UNIVERSAL_OP_FIELDS - {'op'}))}",
            "",
            "Example:",
            json.dumps(meta["example"], indent=2),
        ]
        lines.extend(["", *meta.get("notes", [])])
        return "\n".join(lines)
    if key in POST_OP_SPECS:
        meta = POST_OP_SPECS[key]
        return "\n".join([
            f"# post op: `{key}`",
            f"- Required fields: {', '.join(meta['required']) or 'none'}",
            f"- Optional fields: {', '.join(meta['optional']) or 'none'}",
            *meta.get("notes", []),
            *(["", "Example:", json.dumps(meta["example"], indent=2)] if "example" in meta else []),
        ])
    all_names = sorted(set(OP_SPECS) | set(POST_OP_SPECS))
    match = difflib.get_close_matches(key, all_names, n=3, cutoff=0.5)
    hint = f" Did you mean: {', '.join(match)}?" if match else ""
    raise ValueError(f"Unknown op {op_name!r}.{hint}")


def build_json_schema() -> dict[str, Any]:
    """Build a JSON Schema (draft-07) for PixelAI-Tools declarative JSON specs."""
    from pixelai.creation import SCHEMA as CREATION_SCHEMA
    op_names = sorted(OP_SPECS)
    post_names = sorted(POST_OP_SPECS)
    a_palette = [{"type": "string", "enum": sorted(list_palettes())}, {"type": "string", "pattern": f"\\.({'|'.join(kind[1:] for kind in FORMATS)})$"}, {"type": "object"}]
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "PixelAI-Tools Spec",
        "type": "object",
        "required": ["width", "height"],
        "properties": {
            "width": {"type": "integer", "minimum": 1},
            "height": {"type": "integer", "minimum": 1},
            "creation": CREATION_SCHEMA,
            "subject": {"type": "string", "minLength": 1, "description": "What the drawing is: the recipe a figure comes from, whose acts pixelai judge wants to be read as this, or an idea of pixelai items --ideas, "
                                                                       "so that pixelai check knows what has to be seen in it."},
            "asset_id": {"type": "string", "minLength": 1},
            "runtime": {"type": "object", "properties": {"regions_from_structure": {"const": "footprints"}},
                        "dependentRequired": {"regions_from_structure": ["derive"]},
                        "anyOf": [{"required": ["pivot", "ground_anchor", "sort_origin"]}, {"required": ["derive"], "properties": {"derive": {"const": "structure"}}}]},
            "palette": {"description": "Names for the colors of ops: a built-in palette, a file, or an object.", "oneOf": a_palette},
            "repaint": {"description": "Palette for the finished picture, whatever its ops used. Volume and edges stay. A built-in name, a file (.json, .hex, .gpl, .pal, .png), an object or a list.",
                        "oneOf": [*a_palette, {"type": "array", "minItems": 2, "items": {"type": "string"}}]},
            "palette_ext": {"type": "object", "additionalProperties": {"type": "string"}},
            "style": {"type": "string", "enum": ["ext_outline", "lineless"]},
            "style_profile": {"type": "string", "enum": ["cozy_modern", "16bit_cluster", "crisp_retro", "enchanted_hd", "pixelbot_craft"]},
            "craft": {"type": "object", "additionalProperties": False, "properties": {
                "max_colors": {"type": "integer", "minimum": 1},
                "pixel_perfect": {"type": "boolean", "default": True},
                "lock_canvas_size": {"type": "boolean", "default": False},
                "lock_silhouette": {"type": "boolean"},
                "subpixel_budget": {"type": "integer", "minimum": 0},
            }},
            "animation_qa": {"type": "object", "additionalProperties": False, "properties": {
                "profile": {"enum": ["sprite", "vfx"], "default": "sprite"},
                "strict": {"type": "boolean", "default": False},
                "ignore": {"type": "array", "items": {"type": "string"}},
            }},
            "outline_color": {"type": "string"},
            "outline": {"type": "string", "enum": list(OUTLINE_MODES)},
            "auto_pad": {"type": "boolean"},
            "color_limit": {"type": "integer", "minimum": 2, "description": "Most opaque colors in the finished sprite, all frames together. Materials end up sharing tones."},
            "mood": {"description": "Hour or weather of the finished picture: every color moves together. A name (dawn, sunset, dusk, night, overcast, fog, cave, hearth, deep) or an object.",
                     "oneOf": [{"type": "string"}, {"type": "object", "additionalProperties": False, "required": ["hour"], "properties": {
                         "hour": {"type": "string"}, "strength": {"type": "number", "minimum": 0, "maximum": 1},
                         "keep": {"type": "array", "items": {"type": "string"}}, "flat": {"type": "number", "minimum": 0.3, "maximum": 1},
                         "lamps": {"type": "array", "items": {"type": "object", "required": ["x", "y", "r"], "properties": {
                             "x": {"type": "number"}, "y": {"type": "number"}, "r": {"type": "number", "minimum": 4}}}}}}]},
            "fresh": {"type": "boolean"},
            "material": {"type": "string"},
            "fps": {"type": "integer", "minimum": 1},
            "durations_ms": {"type": "array", "items": {"type": "integer", "minimum": 1}},
            "transitions": {"type": "array", "items": {"type": "object", "required": ["from", "to"], "properties": {"from": {"type": "string"}, "to": {"type": "string"}}}},
            "clips": {"type": "object", "additionalProperties": {"type": "object", "required": ["frames", "loop"], "properties": {
                "frames": {"type": "array", "minItems": 1, "items": {"type": "integer", "minimum": 0}},
                "loop": {"type": "boolean"}, "interruptible": {"type": "boolean"},
                "score": {"type": "object", "additionalProperties": False, "required": ["schema_version", "intent", "beats"], "properties": {
                    "schema_version": {"const": 1}, "intent": {"type": "string", "minLength": 1},
                    "beats": {"type": "array", "minItems": 1, "items": {"type": "object", "additionalProperties": False,
                        "required": ["name", "purpose", "start", "end"], "properties": {
                            "name": {"type": "string", "minLength": 1}, "purpose": {"type": "string", "minLength": 1},
                            "start": {"type": "integer", "minimum": 0}, "end": {"type": "integer", "minimum": 1}}}},
                    "events": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                        "required": ["id", "name", "at_ms"], "properties": {
                            "id": {"type": "string", "minLength": 1}, "name": {"type": "string", "minLength": 1},
                            "at_ms": {"type": "integer", "minimum": 0}, "socket": {"type": "string", "minLength": 1}}}}
                }}
            }}},
            "feet": {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": "integer", "minimum": 0},
                     "description": "Point [x, y] of the canvas where a character stands. pixelai act writes it; the data of a sheet repeats it for the game."},
            "frame_count": {"type": "integer", "minimum": 1},
            "extends": {"type": "string"},
            "imports": {"type": "array", "items": {"type": "string"}},
            "defs": {"type": "object"},
            "ops": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["op"],
                    "properties": {"op": {"type": "string", "enum": op_names}},
                    "if": {"properties": {"op": {"const": "pixel_burst"}}},
                    "then": {
                        "required": ["x", "y"],
                        "not": {"required": ["age", "start"]},
                        "properties": {
                            "x": {"type": "integer"},
                            "y": {"type": "integer"},
                            "age": {"type": "integer", "minimum": 0},
                            "start": {"type": "integer", "minimum": 0},
                            "scale": {"type": "integer", "minimum": 1, "maximum": 8},
                            "colors": {"type": "object", "additionalProperties": False,
                                       "properties": {k: {} for k in
                                                      ("outline", "shadow", "smoke", "lit_smoke", "flash", "core")}},
                        },
                    },
                },
            },
            "post": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["op"],
                    "properties": {"op": {"type": "string", "enum": post_names}},
                    "if": {"properties": {"op": {"const": "dither_pairs"}}},
                    "then": {
                        "required": ["pairs", "color", "source_colors"],
                        "properties": {
                            "axis": {"enum": ["x", "y"]},
                            "pairs": {"type": "array", "minItems": 1, "items": {
                                "type": "array", "minItems": 2, "maxItems": 2,
                                "items": {"type": "integer"}
                            }},
                            "color": {},
                            "source_colors": {"type": "array", "minItems": 2}
                        }
                    },
                },
            },
            "fx": {"type": "array", "items": {"type": "object"}},
            "frames": {"type": "array", "items": {"type": "object"}},
            "keyframes": {"type": "array", "items": {"type": "object"}},
            "layers": {"type": "array", "items": {"type": "object"}},
        },
    }
