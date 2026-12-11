"""Shared color key and exact pixel maps for visual review."""

from PIL import Image, ImageDraw


CHANGE_COLORS = {"removed": "#ff9574", "added": "#66dff2", "modified": "#f6d46c"}


def pixel_change_map(before, after, background="#22242e"):
    """Display exact changes without treating invisible RGB as artwork."""
    width, height = after.size
    mark = Image.new("RGB", after.size, background)
    draw = ImageDraw.Draw(mark)
    counts = dict.fromkeys(CHANGE_COLORS, 0)
    examples = {key: [] for key in counts}
    before_pixels = getattr(before, "get_flattened_data", before.getdata)
    after_pixels = getattr(after, "get_flattened_data", after.getdata)
    for i, (a, b) in enumerate(zip(before_pixels(), after_pixels(), strict=True)):
        if not (a[3] or b[3]):
            continue
        x, y = i % width, i // width
        if a == b:
            draw.point((x, y), fill="#626575")
            continue
        kind = "removed" if not b[3] else "added" if not a[3] else "modified"
        draw.point((x, y), fill=CHANGE_COLORS[kind])
        counts[kind] += 1
        if len(examples[kind]) < 24:
            examples[kind].append({"x": x, "y": y, "before": list(a), "after": list(b)})
    return mark, {"counts": counts, "examples": examples, "example_limit_per_kind": 24}
