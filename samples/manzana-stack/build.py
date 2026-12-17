"""Author a red apple as a horizontal strip of bottom-to-top voxel slices."""
from math import hypot
from pathlib import Path

from pixelai.canvas import Canvas
from pixelai.exporter import export_png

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
                idx = sum(light > t for t in (-.76, -.49, -.20, .17, .55, .91))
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


if __name__ == "__main__":
    build()
