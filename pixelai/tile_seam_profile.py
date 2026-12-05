"""Read-only local contrast profiles of a single repeating tile."""

from PIL import Image, ImageDraw


_MARGIN = 4
_MAX_SPANS = 8


def edge_delta(first, second):
    """Average jump in premultiplied RGBA; hidden RGB cannot score."""
    def rgba(color):
        return [color[channel] * color[3] / 255 for channel in range(3)] + [color[3]]

    return sum(abs(a - b) for a, b in zip(rgba(first), rgba(second), strict=True)) / 4


def _spans(flags, *, periodic=True):
    """Contiguous runs in a periodic row or column, using native coordinates."""
    n = len(flags)
    if all(flags):
        return [{"start": 0, "length": n, "wraps": False}]
    origin = flags.index(False) if periodic else -1
    order = (((origin + step) % n for step in range(1, n + 1))
             if periodic else range(n))
    spans, length = [], 0
    for i in order:
        if flags[i]:
            if not length:
                start = i
            length += 1
        elif length:
            spans.append({"start": start, "length": length, "wraps": start + length > n})
            length = 0
    if length:
        spans.append({"start": start, "length": length, "wraps": False})
    return sorted(spans, key=lambda span: (-span["length"], span["start"]))


def _axis_flags(first_tile, second_tile, horizontal):
    across, along = first_tile.size if horizontal else first_tile.size[::-1]
    if across < 3:
        return None
    left, right = first_tile.load(), second_tile.load()

    def pixel(pixels, x, offset):
        return pixels[x, offset] if horizontal else pixels[offset, x]

    flags = []
    for offset in range(along):
        first, second = pixel(left, across - 1, offset), pixel(right, 0, offset)
        border = edge_delta(first, second)
        nearby = max(edge_delta(first, pixel(left, across - 2, offset)), edge_delta(second, pixel(right, 1, offset)))
        flags.append(border > nearby + _MARGIN)
    return flags


def _axis_report(flags, *, periodic=True):
    if flags is None:
        return {"available": False, "reason": "needs at least three pixels across the seam"}
    spans = _spans(flags, periodic=periodic)
    return {
        "available": True, "flagged_offsets": sum(flags), "offset_count": len(flags),
        "longest_span": spans[0]["length"] if spans else 0, "span_count": len(spans),
        "spans": spans[:_MAX_SPANS],
    }


def pair_span_profile(first, second, *, horizontal, periodic=False):
    """Compare an aligned pair without assuming another tile above or below it."""
    return _axis_report(_axis_flags(first, second, horizontal), periodic=periodic)


def save_seam_profile(texture, shifted, offset, destination):
    """Show contrast spans in margins, leaving the shifted art unobstructed."""
    horizontal, vertical = (_axis_flags(texture, texture, axis) for axis in (True, False))
    axes = {"horizontal": _axis_report(horizontal), "vertical": _axis_report(vertical)}
    zoom, left, top = 4, 16, 56
    w, h = shifted.width * zoom, shifted.height * zoom
    size = max(235, left * 2 + w), top + h + 20
    if size[0] * size[1] > 16_000_000:
        raise ValueError("Seam profile too large; use a smaller source tile")
    sheet = Image.new("RGBA", size, "#22242e")
    sheet.alpha_composite(shifted.resize((w, h), Image.Resampling.NEAREST), dest=(left, top))
    draw = ImageDraw.Draw(sheet)
    draw.text((left, 7), "Longest jump vs. adjacent texture", fill="#ede9df")
    for i, (label, axis, color) in enumerate((
        ("Left/right", "horizontal", "#66dff2"), ("Top/bottom", "vertical", "#f6d46c"),
    )):
        info = axes[axis]
        summary = f"{info['longest_span']}/{info['offset_count']} px" if info["available"] else "n/a"
        draw.text((left, 24 + 13 * i), f"{label}: {summary}", fill=color)
    for y, flag in enumerate(horizontal or ()):
        if flag:
            pos = top + (y + offset[1]) % shifted.height * zoom
            draw.line((left - 5, pos, left - 5, pos + zoom - 1), fill="#66dff2", width=2)
    for x, flag in enumerate(vertical or ()):
        if flag:
            pos = left + (x + offset[0]) % shifted.width * zoom
            draw.line((pos, top + h + 5, pos + zoom - 1, top + h + 5), fill="#f6d46c", width=2)
    sheet.save(destination)
    return {
        "image": destination.name, "zoom": zoom, "minimum_excess_over_nearby": _MARGIN,
        "artwork_rect": [left, top, w, h], "axes": axes,
    }
