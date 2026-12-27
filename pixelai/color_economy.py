"""One short palette for a sprite, or for a whole pack.

The artists in docs/criterion.md drew each sprite with 15 or 16 colors because the
console asked for it, and kept doing it because it ties a drawing together: light
and darkness have their own color, so every material ends in the same few tones.
Ramps built material by material do the opposite and leave twenty near duplicates.
"""

from __future__ import annotations

from collections import Counter
import json
import math
from pathlib import Path

from PIL import Image

from pixelai.color import RGBA
from pixelai.finished import gather, names_of
from pixelai.palette_files import write_palette
from pixelai.tone_ramp import shared_colors, to_oklch

SPRITE_COLORS = 16
PACK_COLORS = 64
DARK_HUE = 0.7  # how much hue counts in the darkest tones; lower, and the shadows of steel turn brown
LOOK_ALIKE = 0.01, 0.02  # OKLab distance under which two tones are one, over a large area and for a detail
_CROWD = 160  # colors from which looser look-alikes join too, to keep the search short


def _spot(color):
    """OKLab, with less weight on hue in the dark, where the eye barely sees it: that is what lets materials share shadows."""
    light, chroma, hue = to_oklch(color)
    seen = chroma * min(1.0, max(DARK_HUE, (light - 0.1) / 0.4))
    return light, seen * math.cos(math.radians(hue)), seen * math.sin(math.radians(hue))


def touching(grids):
    """How many pixels of one color touch pixels of another."""
    found = Counter()
    for pixels, width in grids:
        for k, color in enumerate(pixels):
            if color[3] != 255:
                continue
            for other in ((pixels[k + 1] if (k + 1) % width else None), (pixels[k + width] if k + width < len(pixels) else None)):
                if other and other[3] == 255 and other != color:
                    found[frozenset((color, other))] += 1
    return found


def share_colors(grids, limit) -> dict[RGBA, RGBA]:
    """Map the opaque colors of ``grids``, a list of (pixels, width), to ``limit`` of them at most.

    Copies that the eye cannot tell apart join even under the limit, so a short palette is never spent on them.
    Then the cheapest pair joins first: near in color, rare, and seldom side by side,
    because joining two neighbors erases the edge between them. The survivor is
    always a color that was already there, so no muddy average appears.
    """
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 2:
        raise ValueError(f"color_limit must be a whole number of 2 or more, not {limit!r}")
    counts = Counter(color for pixels, _ in grids for color in pixels if color[3] == 255)
    near = shared_colors(counts, 0.03) if len(counts) > _CROWD else shared_colors(counts, *LOOK_ALIKE)
    same = {color: near.get(color, color) for color in counts}
    if near:
        grids = [([same.get(color, color) for color in pixels], width) for pixels, width in grids]
        counts = Counter(color for pixels, _ in grids for color in pixels if color[3] == 255)
    if len(counts) <= limit:
        return same
    spots = {color: _spot(color) for color in counts}
    touch = touching(grids)

    members = {color: [color] for color in counts}

    def cost(one, other):
        if (counts[one], one) < (counts[other], other):
            one, other = other, one
        rare = counts[other]
        edge = min(1.0, touch[frozenset((one, other))] / rare / 2)
        far = max(math.dist(spots[one], spots[member]) for member in members[other])  # from where they began, or joins drift
        return far ** 2 * (1 + edge) * rare ** 0.35

    names = sorted(counts)
    costs = {(a, b): cost(a, b) for k, a in enumerate(names) for b in names[k + 1:]}
    while len(counts) > limit:
        one, other = min(costs, key=lambda pair: (costs[pair], pair))
        if (counts[one], one) < (counts[other], other):
            one, other = other, one
        counts[one] += counts.pop(other)
        members[one] += members.pop(other)
        for pair in [pair for pair in touch if other in pair]:
            weight = touch.pop(pair)
            (third,) = pair - {other}
            if third != one:
                touch[frozenset((one, third))] += weight
        for color, now in same.items():
            if now == other:
                same[color] = one
        for pair in [pair for pair in costs if other in pair]:
            del costs[pair]
        for color in counts:
            if color != one:
                costs[tuple(sorted((one, color)))] = cost(one, color)
    return same


def limit_frames(frames, limit) -> None:
    """Recolor the frames of one sprite in place, all with the same palette so that nothing flickers."""
    same = share_colors([(frame.pixels, frame.width) for frame in frames], limit)
    for frame in frames:
        frame.pixels = [same.get(color, color) for color in frame.pixels]


def share_pack(sources, output_dir, limit=PACK_COLORS, palette=None) -> dict:
    """Write copies of finished PNG sprites that use one palette, plus the palette for other programs.

    The palette comes from the sprites themselves, or is ``palette``: then all of them are repainted with one table.
    """
    from pixelai.palettes import get_palette
    from pixelai.repaint import ERASED, erased_edges, repaint_map

    paints = list(get_palette(palette).values()) if palette else None
    paths = gather(sources)
    folder = Path(output_dir)
    if any(path.resolve().parent == folder.resolve() for path in paths):
        raise ValueError("Choose another folder with -o: the originals are never overwritten")
    images = [Image.open(path).convert("RGBA") for path in paths]
    names = [f"{name}.png" for name in names_of(paths)]
    grids = [([image.getpixel((x, y)) for y in range(image.height) for x in range(image.width)], image.width) for image in images]
    before = {color for pixels, _ in grids for color in pixels if color[3] == 255}
    same = repaint_map(grids, paints) if paints else share_colors(grids, limit)
    folder.mkdir(parents=True, exist_ok=True)
    used = Counter()
    for name, image, (pixels, _) in zip(names, images, grids):
        out = [same.get(color, color) for color in pixels]
        used.update(color for color in out if color[3] == 255)
        image.putdata(out)
        image.save(folder / name)
    colors = write_palette(used, folder)
    moved = sorted(((math.dist(_spot(old), _spot(new)), old, new) for old, new in same.items() if old != new), reverse=True)[:3]
    result = {"ok": True, "schema_version": 1, "command": "palette share", "sprites": len(paths), "colors_before": len(before), "colors": len(colors),
              "output": str(folder.resolve()), "palette": [str((folder / f"palette.{kind}").resolve()) for kind in ("hex", "gpl")],
              "largest_changes": [{"from": "#%02x%02x%02x" % old[:3], "to": "#%02x%02x%02x" % new[:3]} for _, old, new in moved],
              "next": "Open the copies next to the originals. " + ("If two materials became one, use a palette with more tones between them." if paints else
                                                                   "If a material lost its color, raise --colors.")}
    clear = sum(any(0 < color[3] < 255 for color in pixels) for pixels, _ in grids)
    if clear and not paints:
        result["warnings"] = [f"{clear} images have translucent pixels; those kept their own color."]
    flat = [name for name, grid in zip(names, grids) if erased_edges(grid, same) > ERASED] if paints else []
    if flat:
        result["warnings"] = [f"The palette has too few tones for {', '.join(flat[:8])}{' and others' if len(flat) > 8 else ''}: their shapes melt. Use a longer one or one with hues closer to them."]
    return result


def register(palette_commands) -> None:
    parser = palette_commands.add_parser("share", help="Give a pack of finished sprites one palette, as a studio would.",
                                         description="Write copies of PNG sprites that share one palette, and the palette as .hex (Lospec) and "
                                                     ".gpl (GIMP, Aseprite, Krita). Colors join only when they look alike. With --palette the whole "
                                                     "pack is repainted with the colors you name.")
    parser.add_argument("input", nargs="+", help="Finished PNG sprites or sheets, or the folder that holds them.")
    parser.add_argument("-o", "--output", required=True, help="Folder for the copies. The originals stay as they are.")
    parser.add_argument("--colors", type=int, default=PACK_COLORS, help=f"Most colors for the whole pack (default {PACK_COLORS}).")
    parser.add_argument("--palette", metavar="NAME|FILE", help="Repaint the pack with this palette instead of making one from its colors.")
    parser.add_argument("--json", action="store_true", help="Accepted for consistency; the output is always JSON.")
    parser.set_defaults(func=_run)


def _run(args) -> int:
    print(json.dumps(share_pack(args.input, args.output, args.colors, args.palette), ensure_ascii=False))
    return 0
