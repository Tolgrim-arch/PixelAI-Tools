"""Post-reconstruction color cleanup that leaves alpha untouched."""

from functools import lru_cache
import json
from pathlib import Path

from PIL import Image

from pixelai.color import nearest_palette_color, parse_color


def read_palette(path):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("colors", payload.get("palette"))
    if not isinstance(payload, list) or not 1 <= len(payload) <= 64 or not all(isinstance(c, str) for c in payload):
        raise ValueError("--palette-file needs a JSON list of 1 to 64 opaque colors, or an object with that colors list")
    swatches = {}
    for token in payload:
        color = parse_color(token, {})
        if color[3] != 255:
            raise ValueError("--palette-file colors must be opaque; the source supplies alpha")
        swatches[token] = color
    return swatches


def clean_palette(image, limit, swatches):
    """Do not count hidden RGB as pigment or turn fractional alpha binary."""
    raw = bytearray(image.convert("RGBA").tobytes())
    visible = (i for i in range(0, len(raw), 4) if raw[i + 3])
    if swatches:
        @lru_cache(maxsize=65536)
        def snap(rgb):
            return bytes(nearest_palette_color((*rgb, 255), swatches)[:3])

        for i in visible:
            raw[i:i+3] = snap(tuple(raw[i:i+3]))
    else:
        visible_rgb = bytearray()
        for i in visible:
            visible_rgb.extend(raw[i:i+3])
        if visible_rgb:
            strip = Image.frombytes("RGB", (len(visible_rgb)//3, 1), bytes(visible_rgb))
            reduced = strip.quantize(colors=limit, method=Image.Quantize.MEDIANCUT,
                                     dither=Image.Dither.NONE).convert("RGB").tobytes()
            j = 0
            for i in range(0, len(raw), 4):
                if raw[i+3]:
                    raw[i:i+3] = reduced[j:j+3]
                    j += 3
    return Image.frombytes("RGBA", image.size, bytes(raw))


def visible_rgb_count(image):
    raw = image.convert("RGBA").tobytes()
    return len({raw[i:i+3] for i in range(0, len(raw), 4) if raw[i+3]})
