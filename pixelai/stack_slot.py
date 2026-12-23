"""Fit a complete motion to one grid before tracing the native outline."""

from PIL import Image
from pixelai.stack_render import _apply_external_outline


def fit(
    frames,
    anchor,
    size,
    tone,
    poses,
    deferred=None,
    *,
    layers=None,
    period=None,
    head=None,
):
    boxes = [im.getbbox() for im in frames if im.getbbox()]
    if not boxes:
        raise ValueError("Cannot fit empty animation")
    x, y = anchor
    radius = max(max(x - l, r - x) for l, t, r, b in boxes)
    top = min(b[1] for b in boxes)
    bottom = max(b[3] for b in boxes)
    if layers:
        # The most elevated crown and closest toe can occur in other views.
        # Keep the same two-pixel headroom and four-pixel ground allowance
        # even when exporting only one of the compact idle directions.
        top = min(top, 3)
        bottom = max(bottom, y + 4)
    span = bottom - top
    scale = (size - 2) / max(radius * 2, span)
    width = max(1, round(2 * radius * scale))
    height = max(1, round(span * scale))
    left = (size - width) // 2
    base = size - 1 - height
    if layers:
        from pixelai.stack_reduce import reduce_cycle

        reduced = reduce_cycle(
            layers,
            frames[0].width,
            period,
            head,
            deferred,
            size,
            tone,
            x,
            bottom,
            scale,
        )
        if reduced:
            return reduced, [size // 2, round(size - 1 + (y - bottom) * scale)]
    result = []
    for index, im in enumerate(frames):
        crop = im.crop((x - radius, top, x + radius, bottom))
        reduced = crop.resize((width, height), Image.Resampling.NEAREST)
        out = Image.new("RGBA", (size, size))
        out.paste(reduced, (left, base))
        if deferred:
            from pixelai.stack_face import draw

            mask, front, lateral, face = deferred[index]
            visible = Image.new("L", out.size)
            visible.paste(
                mask.crop((x - radius, top, x + radius, bottom)).resize(
                    (width, height), Image.Resampling.NEAREST
                ),
                (left, base),
            )
            if size == 16 and poses:
                out = miniature(poses[index], visible)
            draw(out, visible, front, lateral, face)
        elif poses:
            if size == 16:
                out = miniature(poses[index])
            else:
                restore_smile(out, im, top, base, height / span)
        result.append(_apply_external_outline(out, tone=tone))
    return result, [size // 2, round(base + (y - top) * height / span)]


def miniature(pose, visible=None):
    """One-pixel breathing extremes for the stock compact rig at 16px."""
    from PIL import ImageColor

    palette = {
        str(i): ImageColor.getcolor("#" + c, "RGBA")
        for i, c in enumerate(
            ("433e48", "a39faf", "c5bfca", "e1dbdc", "f5f0ed", "fffdfa")
        )
    }
    out = Image.new("RGBA", (16, 16))

    def row(y, line):
        for x, value in enumerate(line, (16 - len(line)) // 2):
            if value != ".":
                out.putpixel((x, y), palette[value])

    lift = int(pose["breath"] >= 0.75)
    turn = int(pose["neck"] > 2)
    head = ("55444", "5554432", "5044402", "5444432", "4304032", "23032")
    if visible is not None:
        visible.paste(0, (0, 0, 16, 16))
        head = (
            "555443",
            "55544432",
            "55544432",
            "55444432",
            "54444332",
            "54444332",
            "443332",
        )
    for y, line in enumerate(head, 2 - lift):
        if turn:
            line = "." + line
        row(y, line)
        if visible is not None:
            for x in range(16):
                visible.putpixel((x, y), out.getpixel((x, y))[3])
    if visible is None:
        row(8 - lift, "454432")
    row(9 - lift, "45444332" if pose["breath"] < 1.2 else "45444432")
    row(10 - lift, "4.4432.2")
    if lift:
        row(10, "4.4432.2")
    row(11, "4332" if lift else "4.4332.2")
    for y in range(12, 15):
        row(y, "43..32")
    return out


def restore_smile(im, source, top, base, scale):
    """Retain the two eyes and smile as discrete clusters on the output grid."""
    ink = (67, 62, 72, 255)
    marks = [
        (x, y)
        for y in range(source.height)
        for x in range(source.width)
        if source.getpixel((x, y)) == ink
    ]
    if not marks:
        return
    for y in range(im.height):
        for x in range(im.width):
            if im.getpixel((x, y)) == ink:
                im.putpixel((x, y), (245, 240, 237, 255))
    eye_y = min(y for x, y in marks)
    mid = (min(x for x, y in marks) + max(x for x, y in marks)) / 2
    cx = round(im.width / 2 + (mid + 0.5 - source.width / 2) * scale - 0.5)
    cy = base + round((eye_y - top) * scale)
    for side in (-1, 1):
        if im.width == 32:
            im.putpixel((cx + side * 2, cy), ink)
            im.putpixel((cx + side, cy + 2), ink)
        else:
            for dx in (3, 4):
                for dy in (0, 1):
                    im.putpixel((cx + side * dx, cy + dy), ink)
            im.putpixel((cx + side * 2, cy + 4), ink)
    for dx in ([0] if im.width == 32 else [-1, 0, 1]):
        im.putpixel((cx + dx, cy + (3 if im.width == 32 else 5)), ink)


def indexed_preview(frames):
    """Preserve close shades and reserve palette index zero for transparency."""
    colors = {(0, 0, 0, 0): 0}
    for frame in frames:
        entries = frame.getcolors(256)
        if entries is None:
            return frames
        for _, rgba in sorted(entries):
            if rgba[3] not in (0, 255):
                return frames
            colors.setdefault(rgba, len(colors))
        if len(colors) > 256:
            return frames
    palette = [v for rgba in colors for v in rgba[:3]]
    result = []
    for frame in frames:
        indexed = Image.new("P", frame.size)
        indexed.putpalette(palette)
        indexed.putdata(
            [
                colors[frame.getpixel((x, y))]
                for y in range(frame.height)
                for x in range(frame.width)
            ]
        )
        indexed.info["transparency"] = 0
        result.append(indexed)
    return result
