"""Shared value ramps for course backgrounds, terrain and stacked actors."""

from functools import lru_cache
from PIL import Image, ImageColor, ImageChops
import json

# Dark to light, including reflected color in the shadows.
RAMPS = {
    "moonlight": (
        "#090d26",
        "#151739",
        "#242550",
        "#344275",
        "#406395",
        "#548eb2",
        "#8dcacc",
        "#dcf8dd",
    ),
    "honey": (
        "#211539",
        "#442240",
        "#79324e",
        "#ad4b46",
        "#db7747",
        "#efa850",
        "#ffe18a",
        "#fff9df",
    ),
    "frost": (
        "#151935",
        "#233458",
        "#265278",
        "#347391",
        "#4c99a4",
        "#7ebcbb",
        "#bee2ce",
        "#fff7db",
    ),
}


@lru_cache(None)
def ramp(name):
    colors = [ImageColor.getrgb(c) for c in RAMPS[name]]
    table = []
    for i in range(256):
        p = i * (len(colors) - 1) / 255
        k = min(int(p), len(colors) - 2)
        table.append(
            tuple(
                round(a + (b - a) * (p - k)) for a, b in zip(colors[k], colors[k + 1])
            )
        )
    return tuple(table)


def grade(image, name):
    if name == "native":
        return image
    values = image.convert("L")
    table = ramp(name)
    toned = Image.merge(
        "RGB", tuple(values.point([p[i] for p in table]) for i in range(3))
    )
    out = Image.blend(
        image.convert("RGB"), toned, 0.78 if name == "moonlight" else 0.58
    )
    if name == "honey":
        # Retain enough native cyan for water and crystal highlights.
        rgb = image.convert("RGB")
        red, green, blue = rgb.split()
        cool = ImageChops.subtract(ImageChops.darker(green, blue), red)
        out = Image.composite(rgb, out, cool.point(lambda v: min(177, v * 2)))
    if image.mode == "RGBA":
        out.putalpha(image.getchannel("A"))
    return out


def actors(out, name, *clips):
    if name == "native":
        return
    for clip in clips:
        if clip is not None:
            clip.rows = [[grade(sprite, name) for sprite in row] for row in clip.rows]
    (out / "light.json").write_text(
        json.dumps(dict(name=name, stops=RAMPS[name], rgb=ramp(name)), indent=2),
        encoding="utf8",
    )
