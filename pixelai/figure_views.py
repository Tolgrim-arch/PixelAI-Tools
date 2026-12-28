"""The four directions of a figure on a map seen from above: which drawing each one shows, what is mirrored and what is lit again.

A figure is drawn from the front, in profile and from behind. Without a profile the face
of the front slides toward the side it looks at. The left side is the right one mirrored
with its light put back: a plain mirror would move the sun.
"""

from __future__ import annotations

from collections import Counter

from pixelai.pixel_actor import INK

BEHIND = "up"
DRAWN = {"left": "profile", "right": "profile", BEHIND: "back"}  # the field of a figure that has the drawing of a view; the others show its front
LIGHTS = {"shine", "gloss", "highlight", "brillo"}  # colors that are light on a surface: the sun does not turn with the figure
TURNED = ("left", BEHIND)  # posed with the weapon on the right of the picture, as every score is written, and turned over afterwards


def turned_over(cells, axis):
    """The same pixels on the other side of the axis of the body."""
    return {(round(2 * axis - x), y): value for (x, y), value in cells.items()}


def relit(cells, owner, material):
    """A mirrored drawing with its light back on its side: in each row, the tones of one material of one part trade places."""
    rows, out = {}, dict(cells)
    for (x, y), (letter, step) in cells.items():
        if step != INK and owner[x, y] not in "EMF":  # a seam is a shape, and the glint of an eye goes where it looks
            rows.setdefault((y, owner[x, y]), {})[x] = material(letter)
    for (y, _), row in rows.items():
        common = Counter(name for name in row.values() if name not in LIGHTS).most_common(1)
        groups = {}
        for x in sorted(row):
            groups.setdefault(common[0][0] if common and row[x] in LIGHTS else row[x], []).append(x)
        for xs in groups.values():
            out.update({(x, y): cells[other, y] for x, other in zip(xs, reversed(xs))})
    return out
