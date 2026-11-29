"""Two-stage pixel grid reconstruction and diagnostic grid overlay renderer.

Decouples structural placement from color fidelity:
  - Stage A (Structure): Adaptive color quantization assigns flat structural
    labels so each grid cell votes cleanly for its dominant region without
    smearing anti-aliased edges.
  - Stage B (Color): Each cell's final RGB is computed from the *original,
    un-quantized* pixels carrying the winning structural label, preserving
    rare highlights, subtle shading, and 1px accents without palette loss.
"""

from __future__ import annotations

import math
from collections import Counter

from PIL import Image

from pixelai.grid_detect import GridDetectionResult


def _median_int(values: list[int]) -> int:
    values.sort()
    n = len(values)
    mid = n // 2
    if n % 2 == 1:
        return values[mid]
    return (values[mid - 1] + values[mid]) // 2


def two_stage_reconstruct(
    img: Image.Image,
    grid: GridDetectionResult,
    *,
    k_colors: int = 0,
    palette_snap: bool = False,
    dark_stroke: bool = False,
) -> Image.Image:
    """Reconstruct crisp 1:1 native RGBA pixel art from a detected grid.

    Args:
        img: Source upscaled/blurry/compressed PIL Image.
        grid: GridDetectionResult from detect_grid().
        k_colors: Number of structural quantization clusters (0 = auto 24).
        palette_snap: If True, output the quantized palette color instead of
            recovering the original un-quantized pixel color.
        dark_stroke: If True, preserve thin dark outline strokes (>= 28% dark
            pixels in a cell) so 1px outlines survive fractional grids.
    """
    rgba = img.convert("RGBA")
    w, h = rgba.size
    cols = max(1, grid.cols)
    rows = max(1, grid.rows)

    if grid.step_x <= 1.05 and grid.step_y <= 1.05 and cols == w and rows == h:
        out = Image.new("RGBA", (w, h))
        src_px = rgba.load()
        dst_px = out.load()
        for y in range(h):
            for x in range(w):
                r, g, b, a = src_px[x, y]
                dst_px[x, y] = (r, g, b, 255 if a >= 128 else 0)
        return out

    # Stage A: Adaptive structural quantization (labels only)
    n_clusters = max(4, min(64, k_colors if k_colors > 0 else 24))
    rgb = rgba.convert("RGB")
    quantized = rgb.quantize(colors=n_clusters, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    q_palette_raw = quantized.getpalette() or []
    q_palette: list[tuple[int, int, int]] = []
    for i in range(0, min(len(q_palette_raw), n_clusters * 3), 3):
        q_palette.append((q_palette_raw[i], q_palette_raw[i + 1], q_palette_raw[i + 2]))

    q_px = quantized.load()
    src_px = rgba.load()

    out = Image.new("RGBA", (cols, rows), (0, 0, 0, 0))
    dst_px = out.load()

    step_x = grid.step_x
    step_y = grid.step_y
    off_x = grid.offset_x
    off_y = grid.offset_y

    for gy in range(rows):
        y0 = max(0, int(math.floor(off_y + gy * step_y)))
        y1 = min(h, int(math.ceil(off_y + (gy + 1) * step_y)))
        if y1 <= y0:
            yc = max(0, min(h - 1, int(round(off_y + (gy + 0.5) * step_y))))
            y0, y1 = yc, yc + 1

        for gx in range(cols):
            x0 = max(0, int(math.floor(off_x + gx * step_x)))
            x1 = min(w, int(math.ceil(off_x + (gx + 1) * step_x)))
            if x1 <= x0:
                xc = max(0, min(w - 1, int(round(off_x + (gx + 0.5) * step_x))))
                x0, x1 = xc, xc + 1

            total_px = 0
            opaque_px = 0
            label_counts: Counter[int] = Counter()
            dark_pixels: list[tuple[int, int, int]] = []
            by_label: dict[int, list[tuple[int, int, int]]] = {}

            for y in range(y0, y1):
                for x in range(x0, x1):
                    total_px += 1
                    r, g, b, a = src_px[x, y]
                    if a >= 128:
                        opaque_px += 1
                        lbl = int(q_px[x, y])
                        label_counts[lbl] += 1
                        by_label.setdefault(lbl, []).append((r, g, b))
                        if dark_stroke and (0.299 * r + 0.587 * g + 0.114 * b) < 75.0:
                            dark_pixels.append((r, g, b))

            # Crisp binary alpha
            if total_px == 0 or (opaque_px / total_px) < 0.5:
                dst_px[gx, gy] = (0, 0, 0, 0)
                continue

            # Optional dark-stroke preservation for thin 1px outlines
            if dark_stroke and len(dark_pixels) >= max(1, int(opaque_px * 0.18)):
                r_m = _median_int([c[0] for c in dark_pixels])
                g_m = _median_int([c[1] for c in dark_pixels])
                b_m = _median_int([c[2] for c in dark_pixels])
                dst_px[gx, gy] = (r_m, g_m, b_m, 255)
                continue

            win_lbl = label_counts.most_common(1)[0][0]
            if palette_snap and 0 <= win_lbl < len(q_palette):
                pr, pg, pb = q_palette[win_lbl]
                dst_px[gx, gy] = (pr, pg, pb, 255)
            else:
                # Stage B: Un-quantized color recovery from original pixels with winning label
                orig_samples = by_label[win_lbl]
                r_m = _median_int([c[0] for c in orig_samples])
                g_m = _median_int([c[1] for c in orig_samples])
                b_m = _median_int([c[2] for c in orig_samples])
                dst_px[gx, gy] = (r_m, g_m, b_m, 255)

    return out


def render_grid_overlay(
    img: Image.Image,
    grid: GridDetectionResult,
    *,
    line_color: tuple[int, int, int] = (255, 40, 220),
    alpha: float = 0.75,
) -> Image.Image:
    """Render a diagnostic RGB image with detected grid boundaries overlaid."""
    rgb = img.convert("RGB").copy()
    w, h = rgb.size
    px = rgb.load()
    lr, lg, lb = line_color
    inv_a = 1.0 - alpha

    # Vertical grid lines
    x_pos = grid.offset_x
    while x_pos < w:
        xi = max(0, min(w - 1, int(round(x_pos))))
        for y in range(h):
            r, g, b = px[xi, y]
            px[xi, y] = (
                int(alpha * lr + inv_a * r),
                int(alpha * lg + inv_a * g),
                int(alpha * lb + inv_a * b),
            )
        x_pos += max(1.0, grid.step_x)

    # Horizontal grid lines
    y_pos = grid.offset_y
    while y_pos < h:
        yi = max(0, min(h - 1, int(round(y_pos))))
        for x in range(w):
            r, g, b = px[x, yi]
            px[x, yi] = (
                int(alpha * lr + inv_a * r),
                int(alpha * lg + inv_a * g),
                int(alpha * lb + inv_a * b),
            )
        y_pos += max(1.0, grid.step_y)

    return rgb
