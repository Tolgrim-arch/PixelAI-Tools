"""The four directions of a figure on a map seen from above: what is mirrored, what is lit again and what is seen from behind.

A figure is drawn once from the front and once from behind. The face slides toward the
side it looks at, and the left side is the right one mirrored with its light put back:
a plain mirror would move the sun. Whatever a hand holds stays in that hand.
"""

from __future__ import annotations

from collections import Counter

from pixelai.pixel_actor import INK

BEHIND = "up"  # the only view that needs a drawing of its own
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
