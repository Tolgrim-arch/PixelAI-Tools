"""On-demand pixel-art craft knowledge base queryable by AI agents via CLI.

Provides concise, actionable rules, size budgets, and checklists so agents can
look up only the craft guidance relevant to the current asset without bloating
their base prompt.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List


def _shared_doc(name: str) -> str:
    """Read a guide that people also read on GitHub, so its advice lives in one place."""
    package = Path(__file__).resolve().parent
    for root in (package.parent, package / "agent_assets"):
        if (root / "docs" / name).is_file():
            return (root / "docs" / name).read_text(encoding="utf-8")
    return f"The guide docs/{name} is missing from this installation. Reinstall pixelai-tools."


KNOWLEDGE_TOPICS: Dict[str, dict] = {
    "criterion": {
        "title": "Criterion: How to Decide, Judge and Reject a Sprite",
        "category": "craft",
        "tags": ["judge", "plan", "reject", "review", "quality", "critique", "blind", "readability", "silhouette", "pillow", "banding", "noise"],
        "summary": "Read once per session before drawing: why agents overrate their sprites, the plan, the blind judge and what the user has rejected.",
        "body": _shared_doc("criterion.md"),
    },
    "color-and-light": {
        "title": "Color, Light and Depth",
        "category": "color",
        "tags": ["color", "light", "mood", "night", "sunset", "depth", "parallax", "atmosphere", "values", "accent", "saturation", "dithering", "composition"],
        "summary": "Read before choosing colors or lighting anything: values, palette, ramps, hours of the day, depth, quiet ground and dithering, with sources.",
        "body": _shared_doc("color-and-light.md"),
    },
    "composition": {
        "title": "Composition: Decide, Build and Judge a Place",
        "category": "craft",
        "tags": ["composition", "scene", "map", "landscape", "level", "focal", "thumbnail", "masses", "story", "plan", "judge", "layout"],
        "summary": "Read before any map, landscape or battle ground: three sketches of masses, a heart, a way in, the order to build it and how to judge it blind, with sources.",
        "body": _shared_doc("composition.md"),
    },
    "dungeons": {
        "title": "Dungeons, Caves and Crypts",
        "category": "craft",
        "tags": ["dungeon", "cave", "crypt", "wall", "rock", "torch", "door", "lava", "pit", "light", "map", "roguelike"],
        "summary": "Read before a map under a roof: walls, rock, canals and pits, what hangs on a wall, and lights as the composition, with sources.",
        "body": _shared_doc("dungeons.md"),
    },
    "effects": {
        "title": "Effects: Fire, Magic, Hits and Smoke",
        "category": "animation",
        "tags": ["vfx", "explosion", "fire", "smoke", "magic", "impact", "slash", "projectile", "timing", "loop", "particles"],
        "summary": "Read before drawing or editing an effect: beats and milliseconds, shapes, color, and what to change when it looks weak or noisy, with sources.",
        "body": _shared_doc("effects.md"),
    },
    "characters-and-motion": {
        "title": "Characters and Motion: Poses, Acts and How to Judge Them",
        "category": "animation",
        "tags": ["animation", "character", "creature", "enemy", "pose", "act", "walk", "idle", "run", "jump", "attack", "hurt", "defeat", "frames", "subpixel", "anticipation", "smear", "hitstop"],
        "summary": "Read before drawing or moving a character, creature or enemy: stance, black shapes, milliseconds of every act and what to change when it looks stiff, with sources.",
        "body": _shared_doc("characters-and-motion.md"),
    },
    "characters-in-four-directions": {
        "title": "Characters in Four Directions",
        "category": "animation",
        "tags": ["character", "enemy", "directions", "views", "topdown", "top-down", "rpg", "back", "behind", "facing", "mirror", "left", "right", "up", "down", "feet", "pivot"],
        "summary": "Read when a character turns around on a map seen from above: front, back and sides, the light of the mirrored side, how to draw a back and where the feet are.",
        "body": _shared_doc("characters-in-four-directions.md"),
    },
    "sprite-motion": {
        "title": "Layer motion, wind and gameplay anchors",
        "category": "animation",
        "tags": ["sprite", "motion", "wind", "layer", "phases", "sockets", "leaves", "sway", "offsets", "gaps", "holes"],
        "summary": "Animate intact parts, register contacts and check loops at their actual holds.",
        "body": _shared_doc("sprite-motion.md"),
    },
    "sprite-files": {
        "title": "Existing sprites and animation packs",
        "category": "animation",
        "tags": ["aseprite", "sheet", "atlas", "zip", "timing", "import", "pivot", "catalog", "holds"],
        "summary": "Find the right image and its terms, preserve authored timing and restore trimmed frames.",
        "body": _shared_doc("sprite-files.md"),
    },
    "release": {
        "title": "Releasing a Pack on itch.io",
        "category": "qa",
        "tags": ["itch.io", "itch", "zip", "sell", "license", "cover", "publish", "approval", "commercial", "ai-disclosure"],
        "summary": "Read before packing sprites for sale: approval by the user, the ZIP, cover, license, page text and the rules of itch.io.",
        "body": _shared_doc("release.md"),
    },
    "art-direction": {
        "title": "Art Direction: From a Request to a Sprite Worth Selling",
        "category": "craft",
        "tags": ["plastic", "planes", "reference", "commercial", "critique", "design"],
        "summary": "Read first for any new sprite: measured traits of professional icons, how to design, which construction to pick, passes.",
        "body": _shared_doc("art-direction.md"),
    },
    "terrain": {
        "title": "Terrain, Scenes and Battle Backgrounds",
        "category": "craft",
        "tags": ["tileset", "tiles", "map", "grass", "water", "sea", "sand", "stone", "tree", "backdrop", "godot", "tiled"],
        "summary": "Tilesets, whole maps, props and battle backgrounds from one sentence, and why professional ground looks right.",
        "body": _shared_doc("terrain.md"),
    },
    "landscapes": {
        "title": "Side-View Landscapes and Parallax",
        "category": "craft",
        "tags": ["landscape", "parallax", "background", "platformer", "battle", "mountains", "forest", "sky", "clouds", "haze", "layers", "godot"],
        "summary": "Places in planes with air between them, their speeds, how to use them in an engine, how to judge them and how to add one.",
        "body": _shared_doc("landscapes.md"),
    },
    "interfaces": {
        "title": "Interfaces: How Professional Game UI Is Built",
        "category": "craft",
        "tags": ["ui", "hud", "button", "bar", "panel", "slice", "bevel", "states"],
        "summary": "Read before adding or judging interface parts: metal rings, fills, states, slices that repeat without seams.",
        "body": _shared_doc("interfaces.md"),
    },
    "small-items": {
        "title": "Small Items: Drawing at 16x16",
        "category": "craft",
        "tags": ["16x16", "icon", "inventory", "tone_rows", "item", "small", "plastic", "readability"],
        "summary": "Read before drawing any item: how to type a 16x16 icon by tones, templates by type of object, and what makes it fail.",
        "body": _shared_doc("small-items.md"),
    },
    "enchanted-items": {
        "title": "Enchanted Items: Fire, Venom and Magic on a Sword",
        "category": "craft",
        "tags": ["fire", "ice", "poison", "magic", "element", "enchant", "sword", "potion", "items", "loop"],
        "summary": "Read when an item burns, freezes, drips or holds magic: what each element does to it, how to edit it and what makes it fail.",
        "body": _shared_doc("enchanted-items.md"),
    },
    "materials": {
        "title": "Materials: What Makes Metal Metal and Bread Bread",
        "category": "craft",
        "tags": ["metal", "glass", "gem", "wood", "stone", "food", "plastic", "prism", "items"],
        "summary": "Which material and form to give each part, how to build common objects, and why professional icons look alive.",
        "body": _shared_doc("materials.md"),
    },
    "core": {
        "title": "Core Pixel Art Principles",
        "category": "craft",
        "tags": ["silhouette", "clusters", "readability", "workflow", "ext_outline"],
        "summary": "Silhouette first, readable color clusters, lineless interior + 1px external outline.",
        "body": """# Core Pixel Art Principles

## Mandatory Workflow
1. Establish silhouette at 1x native resolution before adding internal detail.
2. Block major color planes using 3-5 value steps per material ramp.
3. Keep internal surfaces lineless (pure color planes, bevels, and recessed shadows); wrap only the outer silhouette in a 1px dark outline (`style: "ext_outline"`).
4. Inspect at both 1x native scale and 4x integer zoom (`pixelai inspect --ascii --ruler`).

## Cluster Discipline
- Group pixels into intentional shapes (clusters) rather than scattered 1px noise.
- Remove stray orphan pixels (`cleanup` post-op) except deliberate eye highlights or specular glints.
- Eliminate 1px L-step jaggies on curves (`pixel_perfect` post-op).
""",
    },
    "palette": {
        "title": "Color, Hue-Shifting & Limited Palettes",
        "category": "color",
        "tags": ["hue-shift", "ramps", "contrast", "saturation", "palettes"],
        "summary": "Hue-shift shadows toward cool/purple and highlights toward warm/yellow; keep value steps distinct.",
        "body": """# Color, Hue-Shifting & Limited Palettes

## Hue-Shifting Ramps
- Under a warm light, shadows turn toward blue and purple and highlights toward yellow and cream. Under a cool light, the reverse.
- Saturation peaks in the middle tones. The lightest and the darkest tone have less color.
- Turn the hue 20 degrees per step at most. Yellow darkens through orange and red brown, never through olive.
- `pixelai palette design "mazmorra" -o pal/` mixes a whole palette for a place, and `--palette pal/palette.json` gives it to every drawing.
- `pixelai palette critique NAME|FILE|PNG` finds holes in the values, twins, loud colors and tones that cannot be shaded.
- Use `pixelai palette ramp --hue <deg> -n 5` to generate balanced 5-step ramps.
- The whole criterion, with its sources: `pixelai knowledge get color-and-light`.

## Contrast & Value Separation
- Adjacent material planes must separate in luminance, not only in hue.
- Reserve the darkest value for the 1px external silhouette outline and deep recessed cavities.
- Limit a single sprite to 8-16 colors and a cohesive asset pack to 16-32 shared colors.
""",
    },
    "shading": {
        "title": "Shading, Light Direction & Specular Bevels",
        "category": "craft",
        "tags": ["light", "bevel", "pillow-shading", "rim-light", "dither"],
        "summary": "Pick one consistent top-left light source; avoid pillow shading; use band-edge Bayer dithering sparingly.",
        "body": """# Shading, Light Direction & Specular Bevels

## Light Source Consistency
- Default pack light direction: top-left (approx. 10-11 o'clock).
- Top-facing planes receive the lightest value; right/bottom planes receive shadow values.
- Never pillow-shade (darkening uniformly around the entire perimeter regardless of light angle).

## Dithering & Rim Light
- Use `band_gradient` with 4x4 Bayer dithering strictly along narrow band transitions, never across entire flat planes.
- Apply `rim_light` before `outline` to separate silhouettes from dark backgrounds.
""",
    },
    "proportions": {
        "title": "Character Proportions by Sprite Size",
        "category": "characters",
        "tags": ["anatomy", "16x16", "32x32", "chibi", "heads", "hands"],
        "summary": "Size budgets for characters of 16 and 32 pixels: head, body, legs, eyes and hands.",
        "body": """# Character Proportions by Sprite Size

## Size Budgets
- **16x16:** head with its hat 7-9px of 14, body 3-5px, legs 1-3px. Eyes are 1x2px with a free pixel between them; a mouth only if it names the character. A hand is one pixel, lighter than the body.
- **32x32:** head with its hat 12-14px of 28, body 8-10px, legs 4-9px. Eyes are 2x3px, arms 3px thick with a round hand, feet two blobs that can be told apart.
- **Nothing bigger is drawn.** For a boss on screen enlarge the finished PNG by a whole number.
- The share of the head says who it is: half of the height is a hero or a child, a quarter is a giant (a golem).

## Four Directions
- Look at `down`, `left`, `right` and `up` side by side: as tall in all of them, with the weapon in the same hand and the light from the same side.
- A mirrored side needs its light put back, and a back is a drawing of its own, not a front without a face: `pixelai knowledge get characters-in-four-directions`.

How they stand and move: `pixelai knowledge get characters-and-motion`.
""",
    },
    "tiles-and-iso": {
        "title": "Seamless Autotiles & 2:1 Isometric Projection",
        "category": "environments",
        "tags": ["autotile", "wang", "isometric", "tileset", "seams"],
        "summary": "16-tile Wang bitmask rules, seam verification, and 2:1 isometric slope discipline.",
        "body": """# Seamless Autotiles & 2:1 Isometric Projection

## Seamless Tiles
- Keep tile interiors low-contrast so characters and props read clearly on top.
- Avoid repeating high-contrast landmarks near tile edges that create visible grid tiling.
- Always run `pixelai tilecheck` on autotiles to verify edge continuity.

## 2:1 Isometric Geometry
- Standard isometric diagonals step 2 pixels horizontally for every 1 pixel vertically (`2:1`).
- Use `iso_structure` for automatic per-pixel Z-buffering and depth sorting (`gx + gy, gz`).
""",
    },
    "ui-and-fonts": {
        "title": "Pixel UI Panels, Icons & Bitmap Fonts",
        "category": "ui",
        "tags": ["ui", "icons", "fonts", "nine-slice", "banners", "itch"],
        "summary": "Render UI at native target resolution, preserve border thickness, and use crisp bitmap fonts.",
        "body": """# Pixel UI Panels, Icons & Bitmap Fonts

- Render every UI panel, button, and bar directly at its final native `w` x `h` — never stretch a small panel.
- Keep 9-slice corner borders crisp (3-8px frame width) with inner highlight bevels.
- Use `pixelai text` with integer scaling (`--scale 1|2|3`) and 1px outline or drop shadow for HUD labels and itch.io showcase banners.
""",
    },
    "generated-tells": {
        "title": "Common Generated-Art Tells & How to Fix Them",
        "category": "qa",
        "tags": ["qa", "defects", "jaggies", "mixels", "noise", "review"],
        "summary": "Checklist of defects that make pixel art look amateur or AI-generated: mixels, pillow shading, orphan noise, and muddy silhouettes.",
        "body": """# Common Generated-Art Tells & How to Fix Them

## Red Flags to Catch Before Shipping
1. **Mixels (mixed pixel sizes):** Every element in a sprite or pack must share the same 1x pixel grid.
2. **Dark internal outlines:** Breaks modern readability; keep interiors lineless (`ext_outline` or `lineless`).
3. **Orphan pixel noise:** Random scattered pixels pretending to be texture; run `cleanup` and use structured `material` or `scatter` patterns.
4. **Pillow shading:** Uniform dark ring around every shape instead of directional light.
5. **Unreadable 1x silhouette:** If you fill the sprite solid black and cannot tell what it is, fix the silhouette before shading.
6. **Regression during edits:** Use `pixelai ab compare <old.png> <new.png> -o ab.png --blind` then `pixelai ab reveal ab.ab_key.json --pick A|B` to verify an edit actually improved the sprite.
""",
    },
    "cold-read-review": {
        "title": "Cold-Read Critique & Blind A/B Verification Loop",
        "category": "qa",
        "tags": ["review", "cold-read", "critic", "onion", "diff", "ab", "blind"],
        "summary": "Review sprites with fresh eyes: cold-read before brief, inspect onion-skin and frame diffs, and keep edits only if they win a blind A/B.",
        "body": """# Cold-Read Critique & Blind A/B Verification Loop

## 1. Cold Read First (Before Reading the Brief)
- Inspect the rendered PNG/GIF at native 1x and 4x zoom without assuming what it is supposed to be.
- State in one sentence what the image reads as to a stranger, and the top three focal points.
- If the cold read misses the subject or a central prop, treat it as a **BLOCKING read failure** regardless of mechanical metrics.

## 2. Mechanical & Animation Inspection
- Run `pixelai inspect sprite.png --ruler ruler.png --grid-json` to verify bounding box, margins, islands, and exact pixel placement.
- For animations, inspect spacing and limb-length consistency with `pixelai inspect anim.gif --onion onion.png --onion-frame 1` and pixel-level frame deltas with `pixelai inspect anim.gif --diff-frames 0:1`.

## 3. One Fix at a Time + Blind A/B Gate
- Snapshot the baseline before editing.
- Fix only the highest-value blocking defect per round.
- Compare with `pixelai ab compare baseline.png candidate.png -o ab.png --blind --key ab.key.json`.
- Pick the winner blind (`A` or `B`), then run `pixelai ab reveal ab.key.json --pick A|B`. Keep the edit only if the candidate wins.
""",
    },
    "sdf-3d-multidir": {
        "title": "3D SDF Modeling & Procedural Animation for 4/8/16-Direction Sprites",
        "category": "craft",
        "tags": ["sdf", "3d", "8dir", "16dir", "multidir", "turnaround"],
        "summary": "Build ONE smooth-blended 3D SDF model to guarantee 100% silhouette, volume, and lighting consistency across 4, 8, or 16 directions plus looping procedural animations.",
        "body": """# 3D SDF Modeling & Procedural Animation (4 / 8 / 16 Directions)

## When to Use `pixelai sdf` First
- **Always prefer `pixelai sdf`** over hand-authored 2D polygons or large ASCII grids whenever you need:
  - **8-direction or 16-direction** top-down sprites (creatures, flying units, mounts, vehicles, props).
  - **Complex organic silhouettes** (wings, fins, tails, curved torsos) that must preserve volume across angles.
  - **Consistent multi-direction animations** (idle breathing/hovering, wing flapping, tail undulation, walk bobs).

## Modeling Workflow
1. **Coordinate system:** `+z` = forward (facing camera at `yaw=0` = `down`), `-z` = back/tail, `+y` = up, `±x` = left/right.
2. **Smooth-blended body:** Use tapered `capsule` (`a`, `b`, `r0`, `r1`) and `ellipsoid` (`center`, `radii`, `rot`) combined with `op: "smooth_union"` (`k: 0.05..0.15`).
3. **Symmetry:** Set `"mirror_x": true` on wings, limbs, eyes, and tail flukes so left/right sides are mathematically symmetric.
4. **Surface markings (`op: "paint"`):** Recolor belly, eyes, specular glints, or armor trim without altering the 3D silhouette.
5. **Hue-shifted ramps:** Define 3-4 step discrete color ramps in `materials` (darkest -> brightest) and keep `style: "ext_outline"` for crisp 1px external outlines with zero dark internal lines.

## Procedural Animation (`animate` blocks)
Add `"animate": {"offset": [dx, dy, dz], "offset_b": [dx, dy, dz], "rot": [rx, ry, rz], "phase": 0.0}` to any part:
- **Idle / hover:** subtle `offset: [0, 0.04, 0]` on body parts (`phase: 0.25`).
- **Wing flap:** `rot: [0, 0, 22..32]` + `offset: [0, 0.09..0.22, 0]` on mirrored wing segments with staggered `phase` (`0.0`, `0.05`, `0.08`).
- **Tail wave:** `offset_b: [0, -0.10, 0]` on the tail capsule and `rot: [14, 0, 0]` on tail flukes.

## CLI Commands
- 8- or 16-direction static turnaround:
  `pixelai sdf model.json --directions 8 -o sheet.png --contact-sheet contact.png`
  `pixelai sdf model.json --directions 16 -o sheet16.png --contact-sheet contact16.png`
- Full 8- or 16-direction **animated** spritesheet + multi-dir showcase GIF:
  `pixelai sdf model.json --directions 8 --frames 6 --all-dirs -o anim_8x6.png --gif anim_8dir.gif --fps 8`
  `pixelai sdf model.json --directions 16 --frames 6 --all-dirs -o anim_16x6.png --gif anim_16dir.gif --fps 8`
""",
    },
}


def list_topics(category: str | None = None) -> List[dict]:
    items = []
    for key, info in KNOWLEDGE_TOPICS.items():
        if category and info["category"] != category:
            continue
        items.append({
            "topic": key,
            "title": info["title"],
            "category": info["category"],
            "tags": info["tags"],
            "summary": info["summary"],
        })
    return items


def search_topics(query: str) -> List[dict]:
    q = query.strip().lower()
    if not q:
        return list_topics()
    matches = []
    for key, info in KNOWLEDGE_TOPICS.items():
        haystack = " ".join([
            key,
            info["title"],
            info["category"],
            " ".join(info["tags"]),
            info["summary"],
            info["body"],
        ]).lower()
        if q in haystack:
            matches.append({
                "topic": key,
                "title": info["title"],
                "category": info["category"],
                "tags": info["tags"],
                "summary": info["summary"],
            })
    return matches


def get_topic(topic: str) -> dict:
    key = topic.strip().lower()
    if key in KNOWLEDGE_TOPICS:
        info = KNOWLEDGE_TOPICS[key]
        return {"topic": key, **info}
    # Allow partial/tag match if unique
    candidates = [
        k for k, v in KNOWLEDGE_TOPICS.items()
        if key in k or key in v["tags"]
    ]
    if len(candidates) == 1:
        k = candidates[0]
        return {"topic": k, **KNOWLEDGE_TOPICS[k]}
    available = ", ".join(sorted(KNOWLEDGE_TOPICS.keys()))
    raise KeyError(f"Unknown knowledge topic {topic!r}. Available topics: {available}")


def _cmd_knowledge_list(args: argparse.Namespace) -> int:
    items = list_topics(category=args.category)
    if args.json:
        print(json.dumps({"topics": items}, indent=2))
    else:
        for item in items:
            print(f"- {item['topic']} [{item['category']}]: {item['summary']}")
    return 0


def _cmd_knowledge_get(args: argparse.Namespace) -> int:
    data = get_topic(args.topic)
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        print(data["body"].strip())
    return 0


def _cmd_knowledge_search(args: argparse.Namespace) -> int:
    items = search_topics(args.query)
    if args.json:
        print(json.dumps({"query": args.query, "matches": items}, indent=2))
    else:
        if not items:
            print(f"No knowledge topics matched {args.query!r}.")
        for item in items:
            print(f"- {item['topic']} [{item['category']}]: {item['summary']}")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register `pixelai knowledge` subcommands."""
    kn_p = subparsers.add_parser(
        "knowledge",
        help="Query built-in pixel-art craft rules, size budgets, and QA checklists.",
    )
    kn_sub = kn_p.add_subparsers(dest="knowledge_command", required=True)

    list_p = kn_sub.add_parser("list", help="List available pixel-art craft knowledge topics.")
    list_p.add_argument("--category", default=None, help="Filter by category (craft, color, characters, animation, environments, ui, qa).")
    list_p.add_argument("--json", action="store_true", help="Output as JSON.")
    list_p.set_defaults(func=_cmd_knowledge_list)

    get_p = kn_sub.add_parser("get", help="Print the full craft guide for a topic.")
    get_p.add_argument("topic", help="Topic name or tag (e.g. core, palette, proportions, animation, generated-tells).")
    get_p.add_argument("--json", action="store_true", help="Output as JSON.")
    get_p.set_defaults(func=_cmd_knowledge_get)

    search_p = kn_sub.add_parser("search", help="Search knowledge topics by keyword.")
    search_p.add_argument("query", help="Search keyword (e.g. 'dither', '16x16', 'mixels', 'walk').")
    search_p.add_argument("--json", action="store_true", help="Output as JSON.")
    search_p.set_defaults(func=_cmd_knowledge_search)
