"""Post-reconstruction color cleanup that leaves alpha untouched."""

from functools import lru_cache
import json
import re
from pathlib import Path

from PIL import Image

from pixelai.color import nearest_palette_color, parse_color
from pixelai.grid_reconstruct import flat_background_mask


def read_palette(path):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("colors", payload.get("palette"))
    if not isinstance(payload, list) or not 1 <= len(payload) <= 256 or not all(isinstance(c, str) for c in payload):
        raise ValueError("--palette-file needs a JSON list of 1 to 256 opaque colors, or an object with that colors list")
    swatches = {}
    for token in payload:
        color = parse_color(token, {})
        if color[3] != 255:
            raise ValueError("--palette-file colors must be opaque; the source supplies alpha")
        swatches[token] = color
    return swatches


def parse_inline_palette(value):
    """Parse a comma-separated opaque RGB palette for the normalize CLI."""
    tokens = [token.strip() for token in value.split(",")]
    if not 1 <= len(tokens) <= 256 or any(not re.fullmatch(r"#?[0-9a-fA-F]{6}", token) for token in tokens):
        raise ValueError("--palette-colors needs 1 to 256 comma-separated six-digit hex colors")
    swatches = {}
    for token in tokens:
        color = parse_color(token)
        swatches[f"#{color[0]:02x}{color[1]:02x}{color[2]:02x}"] = color
    return swatches


def clean_palette(image, limit, swatches, *, reserved=None, method="median"):
    """Do not count hidden RGB as pigment or turn fractional alpha binary."""
    if method not in ("median", "coverage"):
        raise ValueError(f"Unsupported palette method: {method!r}")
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
        bg, mask = reserved if reserved is not None else (None, None)
        for i in visible:
            if mask is not None and mask[i // 4]:
                raw[i:i+3] = bg
            else:
                visible_rgb.extend(raw[i:i+3])
        if visible_rgb:
            strip = Image.frombytes("RGB", (len(visible_rgb)//3, 1), bytes(visible_rgb))
            quantizer = Image.Quantize.MAXCOVERAGE if method == "coverage" else Image.Quantize.MEDIANCUT
            reduced = strip.quantize(colors=limit - (bg is not None), method=quantizer,
                                     dither=Image.Dither.NONE).convert("RGB").tobytes()
            j = 0
            for i in range(0, len(raw), 4):
                if raw[i+3] and (mask is None or not mask[i // 4]):
                    raw[i:i+3] = reduced[j:j+3]
                    j += 3
    return Image.frombytes("RGBA", image.size, bytes(raw))


def clean_palette_reserving_background(image, limit, *, method="median"):
    """Use one swatch for a confident backdrop, and quantize the rest separately."""
    rgba = image.convert("RGBA")
    bg, mask = flat_background_mask(rgba, conservative=True)
    if bg is None:
        return clean_palette(rgba, limit, None, method=method), {"status": "uncertain_border"}, None
    background_pixels = mask.count(255)
    if background_pixels < 1 or not any(
        a and not hit for a, hit in zip(rgba.getchannel("A").tobytes(), mask, strict=True)
    ):
        return clean_palette(rgba, limit, None, method=method), {"status": "no_separate_subject"}, None
    metrics = {
        "status": "applied",
        "color": "#{:02x}{:02x}{:02x}".format(*bg),
        "pixels": background_pixels,
        "other_color_limit": limit - 1,
    }
    cleaned = clean_palette(rgba, limit, None, reserved=(bytes(bg), mask), method=method)
    return cleaned, metrics, Image.frombytes("L", rgba.size, bytes(mask))


def visible_rgb_count(image):
    raw = image.convert("RGBA").tobytes()
    return len({raw[i:i+3] for i in range(0, len(raw), 4) if raw[i+3]})
