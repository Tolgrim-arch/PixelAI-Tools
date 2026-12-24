"""Evidence for visual review. No aggregate grade or pass threshold."""

from collections import Counter
import json
from PIL import Image, ImageChops


def inspect(scene, n):
    """Four-connected singleton colors and exact repeated non-flat windows."""
    w, h = scene.size
    px = scene.load()
    spots = Image.new("L", scene.size)
    mask = spots.load()
    count = 0
    examples = []
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            a = px[x, y]
            if a not in (px[x - 1, y], px[x + 1, y], px[x, y - 1], px[x, y + 1]):
                count += 1
                mask[x, y] = 255
                if len(examples) < 12:
                    examples.append([x, y])
    windows = Counter()
    for y in range(0, h - n + 1, n):
        for x in range(0, w - n + 1, n):
            tile = scene.crop((x, y, x + n, y + n))
            if tile.getcolors(1) is None:
                windows[tile.tobytes()] += 1
    return (
        dict(
            singletons=count,
            examples=examples,
            nonflat_windows=sum(windows.values()),
            duplicate_windows=sum(windows.values()) - len(windows),
            palette=len(scene.getcolors(w * h)),
            value_range=list(scene.convert("L").getextrema()),
        ),
        spots,
    )


def review(out, scenes, n, actor):
    scene = scenes[0][0].convert("RGB")
    data, spots = inspect(scene, n)
    diff = Image.new("L", scene.size)
    for im, _ in scenes[1:]:
        for band in ImageChops.difference(scene, im.convert("RGB")).split():
            diff = ImageChops.lighter(diff, band)
    data["animated_pixels"] = scene.width * scene.height - diff.histogram()[0]
    # Rank dominant swatches by area. Keep the exact input RGB values.
    colors = scene.getcolors(scene.width * scene.height)
    data["dominant_colors"] = [
        {"rgb": "#%02x%02x%02x" % rgb, "pixels": count}
        for count, rgb in sorted(colors, reverse=True)[:16]
    ]
    overlay = scene.copy()
    overlay.paste("#ff3181", (0, 0, *scene.size), spots)
    board = Image.new("RGB", (2 * scene.width, 2 * scene.height))
    board.paste(scene)
    board.paste(scene.convert("L"), (scene.width, 0))
    board.paste(overlay, (0, scene.height))
    board.paste(diff, (scene.width, scene.height))
    board.save(out / "review.png")
    w, h = actor.rows[0][0].size
    strip = Image.new("RGB", (w * len(actor.timing), h * len(actor.rows)), "#272538")
    issues = []
    for j, row in enumerate(actor.rows):
        for i, im in enumerate(row):
            alpha = im.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
            strip.paste("#fff3cf", (w * i, h * j, w * (i + 1), h * (j + 1)), alpha)
            box = alpha.getbbox()
            if not box or min(box[:2]) == 0 or box[2] == w or box[3] == h:
                issues.append([j, i])
    strip.save(out / "silhouettes.png")
    data["empty_or_touching_frame"] = issues
    (out / "review.json").write_text(json.dumps(data, indent=2), encoding="utf8")


def consolidate(image):
    """Merge isolated low-contrast fragments. Preserve diagonals and opacity."""
    result = image.copy()
    px = image.load()
    for y in range(1, image.height - 1):
        for x in range(1, image.width - 1):
            a = px[x, y]
            if len(a) == 4 and a[3] != 255:
                continue
            cross = [px[x - 1, y], px[x + 1, y], px[x, y - 1], px[x, y + 1]]
            if a in cross:
                continue
            corners = [
                px[x - 1, y - 1],
                px[x + 1, y - 1],
                px[x - 1, y + 1],
                px[x + 1, y + 1],
            ]
            if corners.count(a) >= 2:
                continue
            b, k = Counter(cross + corners).most_common(1)[0]
            if (
                k >= 4
                and b in cross
                and a[3:] == b[3:]
                and max(abs(u - v) for u, v in zip(a, b)) <= 47
            ):
                result.putpixel((x, y), b)
    return result
