"""Export this layered sprite as an indexed PNG and native Aseprite file.

Run from a PixelBot checkout with the package installed, or set PYTHONPATH
to the checkout root. See Aseprite's docs/ase-file-specs.md for the container.
"""

import argparse
import json
from pathlib import Path
from struct import pack
from zlib import compress

from PIL import Image

from pixelai.palettes import resolve_palette
from pixelai.runner import run_frames, run_layers


def chunk(kind, data):
    return pack("<IH", len(data) + 6, kind) + data


def aseprite_bytes(width, height, colors, layers):
    """One indexed frame, one compressed cel per visible editable layer."""
    palette = pack("<III8x", len(colors), 0, len(colors) - 1)
    palette += b"".join(pack("<HBBBB", 0, *color) for color in colors)
    chunks = [chunk(0x2019, palette)]
    for i, (name, indices) in enumerate(layers):
        name = name.encode("utf-8")
        chunks.append(chunk(0x2004, pack("<6HB3xH", 3, 0, 0, 0, 0, 0, 255, len(name)) + name))
        header = pack("<HhhBHh5xHH", i, 0, 0, 255, 2, 0, width, height)
        chunks.append(chunk(0x2005, header + compress(indices, 9)))
    data = b"".join(chunks)
    frame = pack("<IHHH2xI", len(data) + 16, 0xF1FA, len(chunks), 100, 0) + data
    header = pack("<I5HIH8xB3xHBBhhHH84x", len(frame) + 128, 0xA5E0, 1,
                  width, height, 8, 1, 100, 0, len(colors), 1, 1, 0, 0, 2, 2)
    return header + frame


def export(spec, output):
    output.mkdir(parents=True, exist_ok=True)
    frame, = run_frames(spec)[0]
    palette = resolve_palette(spec["palette"], spec.get("palette_ext"))
    colors = [(0, 0, 0, 0), *dict.fromkeys(palette.values())]
    if len(colors) > 256 or any(c[3] != 255 for c in colors[1:]):
        raise ValueError("Indexed export needs at most 255 opaque swatches")
    lookup = {rgba: i for i, rgba in enumerate(colors)}

    def indices(pixels):
        # No quantization or extra dither: out-of-palette colors are errors.
        result = bytearray()
        for px in pixels:
            if px[3] and px not in lookup:
                raise ValueError(f"Out-of-palette visible pixel: {px}")
            result.append(lookup[px] if px[3] else 0)
        return bytes(result)

    layers = [(name, indices(canvas.pixels)) for name, canvas in run_layers(spec)]
    flat = indices(frame.pixels)
    composite = bytearray(len(flat))
    for _, pixels in layers:
        for i, px in enumerate(pixels):
            if px:
                composite[i] = px
    if composite != flat:
        raise ValueError("Indexed layer composition differs from the PixelBot render")
    im = Image.frombytes("P", (frame.width, frame.height), flat)
    im.putpalette(bytes(n for r, g, b, _ in colors for n in (r, g, b)))
    im.save(output / "caballero-indexado.png", transparency=0, bits=8)
    native = aseprite_bytes(frame.width, frame.height, colors, layers)
    (output / "caballero-indexado.aseprite").write_bytes(native)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="directory for the indexed exports")
    args = parser.parse_args()
    source = Path(__file__).with_name("caballero-indexado.json")
    export(json.loads(source.read_text(encoding="utf-8")), args.output)
