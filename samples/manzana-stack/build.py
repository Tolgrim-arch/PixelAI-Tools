"""Author a red apple as a horizontal strip of bottom-to-top voxel slices."""
import json
from math import hypot
from pathlib import Path

from PIL import Image, ImageDraw

from pixelai.canvas import Canvas
from pixelai.color import bayer2_threshold
from pixelai.exporter import export_png
from pixelai.stack_render import render_stack_angle

CELL = 22
RADII = (4.5, 6.1, 7.2, 8.0, 8.5, 8.9, 9.3, 9.65, 9.95,
         10.1, 10.2, 10.25, 10.1, 9.85, 9.5, 8.95, 8.15, 6.6)
RED = ("60263b", "862943", "ab3147", "ce394b", "e94c52", "f56c64", "ff9a86")
STEM = ("623836", "945338", "c08651")
LEAF = ("2d5440", "407557", "619450", "8fb961")
DEPTH = len(RADII) + 4


def color(hex_rgb):
    return (*bytes.fromhex(hex_rgb), 255)


def build():
    strip = Canvas(CELL * DEPTH, CELL)
    for z, radius in enumerate(RADII):
        for y in range(CELL):
            for x in range(CELL):
                dx, dy = x - 10.5, y - 10.5
                r = hypot(dx, dy * 1.04)
                # The shoulders close around a shallow stem well, not a flat cap.
                if r > radius + 0.28 * dx / 10 or (z >= 15 and r < (z - 14) * 1.22):
                    continue
                normal_z = max(-.95, min(.95, (z - 8.5) / 8.8))
                normal_xy = (1 - normal_z**2)**.5
                light = (normal_xy * (-.52 * dx - .54 * dy) / max(1, r)
                         + .71 * normal_z)
                if z >= 14 and r < 5:
                    light -= .28
                bands = (-.76, -.49, -.20, .17, .55, .91)
                idx = sum(light > t for t in bands)
                # Bayer is tied to the volume, not the screen or frame number.
                # Feather only the two shadow transitions; leave highlights clean.
                for step, edge in ((1, bands[1]), (2, bands[2])):
                    width = .15
                    if abs(light - edge) < width:
                        mix = (light - edge + width) / (2 * width)
                        idx = step + (mix > bayer2_threshold(x, y + z))
                        break
                strip.set_pixel(CELL*z + x, y, color(RED[idx]))
    for z, sx in enumerate((10, 10, 11, 11, 12, 12, 12, 12), 14):
        strip.set_pixel(CELL*z + sx, 10, color(STEM[0]))
        strip.set_pixel(CELL*z + sx, 11, color(STEM[2] if z > 17 else STEM[1]))
        if z < 21:
            strip.set_pixel(CELL*z + sx + 1, 11, color(STEM[1]))
    # One small curved leaf, in two thin planes with a distinct tip.
    leaf = {19: [(12, 11), (13, 11), (14, 11)],
            20: [(13, 11), (14, 11), (14, 12), (15, 10), (15, 11), (15, 12),
                 (15, 13), (16, 10), (16, 11), (16, 12), (17, 11), (17, 12)],
            21: [(15, 11), (16, 11), (16, 12), (17, 11), (17, 12), (18, 12)]}
    for z, pixels in leaf.items():
        for x, y in pixels:
            idx = 0 if z == 19 else (2 if y == 11 else 1) if z == 20 else (3 if y == 11 else 2)
            strip.set_pixel(CELL*z + x, y, color(LEAF[idx]))
    return export_png(strip, Path(__file__).with_name("capas.png"))

# Matched inks for each ramp keep the bright-to-dark outline transition gradual.
INK = {
    **dict(zip(map(color, RED), map(color, (
        "452035", "532138", "62233b", "742940", "872f45", "9c3b4d", "ad4854"
    )))),
    **dict(zip(map(color, STEM), map(color, ("463032", "573735", "694338")))),
    **dict(zip(map(color, LEAF), map(color, ("233c36", "2c4839", "36563a", "466741")))),
}


def finish(frame):
    """Add a one-pixel colored border without replacing any interior pixel."""
    outlined = frame.copy()
    for y in range(frame.height):
        for x in range(frame.width):
            if frame.getpixel((x, y))[3]:
                continue
            adjacent = [frame.getpixel((u, v))
                        for u, v in ((x-1, y), (x+1, y), (x, y-1), (x, y+1))
                        if 0 <= u < frame.width and 0 <= v < frame.height]
            inks = [INK[p] for p in adjacent if p[3]]
            if inks:
                # For shared edges, choose a real ink midway among local values.
                inks.sort(key=lambda p: 3*p[0] + 6*p[1] + p[2])
                outlined.putpixel((x, y), inks[(len(inks)-1)//2])
    return outlined


def write_outputs():
    root = Path(__file__).parent
    with Image.open(build()) as strip:
        frames = [finish(render_stack_angle(strip, DEPTH, i * 360 / 32, style="lineless"))
                  for i in range(32)]
    w, h = frames[0].size
    sheet = Image.new("RGBA", (w*4, h*4))
    for i, frame in enumerate(frames[::2]):
        sheet.paste(frame, (i % 4 * w, i // 4 * h))
    sheet.save(root / "16-angulos.png")
    meta = {
        "directions": 16, "cols": 4, "rows": 4, "frame_width": w, "frame_height": h,
        "slice_width": CELL, "slice_depth": CELL, "slices": DEPTH,
        "squash": 0.5, "spacing": 1.0, "scale": 1, "style": "palette_outline",
        "angles_deg": [i * 22.5 for i in range(16)],
    }
    (root / "16-angulos.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    # Share an exact palette across frames. Generic GIF quantization can
    # merge nearby inks even when there are fewer than 256 colors.
    transparent = (0, 0, 0, 0)
    palette = [transparent, *sorted({p for frame in frames
                                    for p in getattr(frame, "get_flattened_data", frame.getdata)() if p[3]})]
    indices = {p: i for i, p in enumerate(palette)}
    gif_frames = []
    for frame in frames:
        indexed = Image.new("P", (w, h))
        indexed.putpalette([v for rgb in palette for v in rgb[:3]])
        indexed.putdata([indices[p] for p in getattr(frame, "get_flattened_data", frame.getdata)()])
        gif_frames.append(indexed.resize((w*2, h*2), Image.Resampling.NEAREST))
    gif_frames[0].save(root / "giro.gif", save_all=True, append_images=gif_frames[1:],
                       duration=80, loop=0, transparency=0, disposal=2, optimize=False)

    preview = Image.new("RGB", (480, 302), "#22212c")
    draw = ImageDraw.Draw(preview)
    draw.text((6, 5), "MANZANA ROJA  /  3x", fill="white")
    draw.text((370, 5), "1x", fill="white")
    for y, bg in ((22, "#e5dac8"), (166, "#252438")):
        for j, i in enumerate((2, 8, 16)):
            panel = Image.new("RGBA", (w, h), bg)
            panel.alpha_composite(frames[i])
            preview.paste(panel.resize((w*3, h*3), Image.Resampling.NEAREST), (j*120, y))
            preview.paste(panel, (362+j*39, y+36))
    preview.save(root / "vista.png")


if __name__ == "__main__":
    write_outputs()
