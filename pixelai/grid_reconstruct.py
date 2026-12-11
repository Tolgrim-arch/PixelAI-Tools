"""Two-stage pixel grid reconstruction and diagnostic grid overlay renderer.

Decouples structural placement from color fidelity:
  - Adaptive cut-snapping: snaps each interior grid boundary to the local
    luminance gradient maximum within +/-30% of the cell step (with sliver
    protection) so drifting or slightly warped pseudo-pixel grids lock cleanly
    onto real cell boundaries.
  - Stage A (Structure): Adaptive color quantization assigns flat structural
    labels so each grid cell votes cleanly for its dominant region using
    triangular center-weighting (suppressing border anti-aliasing, mush, and
    JPEG bleed).
  - Stage B (Color): Each cell's final RGB is computed from the *original,
    un-quantized* pixels carrying the winning structural label (supporting
    'median', 'mode', and detail-preserving 'center' modes), preserving rare
    highlights, subtle shading, and 1px accents without palette loss.
"""

from __future__ import annotations

import math
from collections import defaultdict, deque

from PIL import Image

from pixelai.grid_detect import GridDetectionResult


def _median_int(values: list[int]) -> int:
    values.sort()
    n = len(values)
    mid = n // 2
    if n % 2 == 1:
        return values[mid]
    return (values[mid - 1] + values[mid]) // 2


def _edge_strength(raw: bytes, first: int, second: int) -> float:
    """Measure visible color and coverage changes across adjacent pixels."""
    a = raw[first + 3] / 255.0
    b = raw[second + 3] / 255.0
    return (
        0.299 * abs(raw[first] * a - raw[second] * b)
        + 0.587 * abs(raw[first + 1] * a - raw[second + 1] * b)
        + 0.114 * abs(raw[first + 2] * a - raw[second + 2] * b)
        + 255.0 * abs(a - b)
    )


def _axis_gradient_profile(rgba: Image.Image, axis: str) -> list[float]:
    """Compute visible color and alpha edge energy along one axis.

    For axis == 'x', returns length (w - 1) where index i is the boundary energy
    between column i and column i + 1 (cut position i + 1).
    For axis == 'y', returns length (h - 1) where index i is the boundary energy
    between row i and row i + 1 (cut position i + 1).
    """
    w, h = rgba.size
    raw = rgba.tobytes()
    stride = w * 4

    if axis == "x":
        if w < 2:
            return []
        prof = [0.0] * (w - 1)
        y_step = max(1, h // 256)
        for y in range(0, h, y_step):
            base = y * stride
            for x in range(1, w):
                i = base + x * 4
                prof[x - 1] += _edge_strength(raw, i - 4, i)
        return prof

    if h < 2:
        return []
    prof = [0.0] * (h - 1)
    x_step = max(1, w // 256)
    for x in range(0, w, x_step):
        for y in range(1, h):
            i = y * stride + x * 4
            prof[y - 1] += _edge_strength(raw, i - stride, i)
    return prof


def _uniform_cuts(step: float, offset: float, extent: int, n_cells: int) -> list[int]:
    """Return n_cells + 1 uniform integer cut positions spanning [0, extent]."""
    if n_cells <= 1:
        return [0, extent]
    cuts = [0] * (n_cells + 1)
    cuts[0] = 0
    cuts[n_cells] = extent
    for k in range(1, n_cells):
        pos = int(round(offset + k * step))
        pos = max(cuts[k - 1] + 1, min(extent - (n_cells - k), pos))
        cuts[k] = pos
    return cuts


def compute_snapped_cuts(
    profile: list[float],
    step: float,
    offset: float,
    extent: int,
    n_cells: int,
    *,
    snap_ratio: float = 0.30,
) -> list[int]:
    """Return n_cells + 1 cut positions snapped to local gradient maxima.

    Each interior cut searches near the expected lattice position, carrying
    forward only shifts backed by a visible edge. This follows gradual drift
    while enforcing a minimum cell width so slivers cannot form.
    """
    if n_cells <= 1 or step < 2.0 or not profile:
        return _uniform_cuts(step, offset, extent, n_cells)

    cuts = [0] * (n_cells + 1)
    cuts[0] = 0
    cuts[n_cells] = extent

    rad = max(1, int(round(step * snap_ratio)))
    min_gap = max(1, int(math.floor(0.55 * step)))
    prof_mean = sum(profile) / len(profile)
    # Require a meaningful gradient peak before deviating from the uniform lattice
    min_peak = prof_mean * 0.65

    first = offset % step
    base = first if first >= 0.5 * step else first + step
    prev = 0
    drift = 0.0

    for k in range(1, n_cells):
        nominal = base + (k - 1) * step
        target = int(round(nominal + drift))
        remaining = n_cells - k
        lo = max(prev + min_gap, target - rad, 1)
        hi = min(extent - remaining, target + rad, extent - 1)
        if lo > hi:
            # Fallback if min_gap was too tight near the trailing edge
            lo = max(prev + 1, 1)
            hi = max(lo, min(extent - remaining, extent - 1))
            cuts[k] = max(lo, min(hi, target))
            prev = cuts[k]
            continue

        best_c = max(lo, min(hi, target))
        best_val = -1.0
        for c in range(lo, hi + 1):
            # profile[c - 1] is the gradient between pixel c - 1 and pixel c
            val = profile[c - 1]
            if val > best_val:
                best_val = val
                best_c = c

        if best_val >= min_peak:
            cuts[k] = best_c
            drift = best_c - nominal
        else:
            cuts[k] = max(lo, min(hi, target))
        prev = cuts[k]

    return cuts


def _triangular_weight(pos: int, start: int, end: int) -> float:
    """Triangular center weight in [0.25, 1.0] peaking at the cell midpoint."""
    span = end - start
    if span <= 2:
        return 1.0
    center = 0.5 * (start + end - 1)
    half = 0.5 * span
    dist = abs(pos - center) / max(half, 1e-6)
    return max(0.25, 1.0 - 0.75 * dist)


def two_stage_reconstruct(
    img: Image.Image,
    grid: GridDetectionResult,
    *,
    k_colors: int = 0,
    palette_snap: bool = False,
    dark_stroke: bool = False,
    snap_cuts: bool = True,
    center_weight: bool = True,
    color_mode: str = "median",
) -> Image.Image:
    """Reconstruct crisp 1:1 native RGBA pixel art from a detected grid.

    Args:
        img: Source upscaled/blurry/compressed PIL Image.
        grid: GridDetectionResult from detect_grid().
        k_colors: Number of structural quantization clusters (0 = auto 24).
        palette_snap: If True, output the quantized palette color instead of
            recovering the original un-quantized pixel color.
        dark_stroke: If True, preserve thin dark outline strokes (>= 18% dark
            pixels in a cell) so 1px outlines survive fractional grids.
        snap_cuts: If True, snap interior grid cuts to local gradient maxima
            within +/-30% of the cell step (with sliver protection).
        center_weight: If True, apply triangular center-weighting per cell so
            border anti-aliasing and JPEG bleed have reduced voting weight.
        color_mode: Color recovery strategy for Stage B:
            - 'median': un-quantized per-channel median of winning-label pixels.
            - 'mode': center-weighted mean of winning-label pixels.
            - 'center': prefers the crisp center pixel on high-variance detail
              cells, falling back to median on flat cells.
            - 'majority': selects the most frequent original color among pixels
              in the winning structural region, weighted toward the cell center.
    """
    if color_mode not in ("median", "mode", "center", "majority"):
        raise ValueError(f"Unsupported color_mode: {color_mode!r}")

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

    # Compute adaptive snapped cuts or uniform lattice cuts
    if snap_cuts and grid.step_x >= 2.0:
        prof_x = _axis_gradient_profile(rgba, "x")
        x_cuts = compute_snapped_cuts(prof_x, grid.step_x, grid.offset_x, w, cols)
    else:
        x_cuts = _uniform_cuts(grid.step_x, grid.offset_x, w, cols)

    if snap_cuts and grid.step_y >= 2.0:
        prof_y = _axis_gradient_profile(rgba, "y")
        y_cuts = compute_snapped_cuts(prof_y, grid.step_y, grid.offset_y, h, rows)
    else:
        y_cuts = _uniform_cuts(grid.step_y, grid.offset_y, h, rows)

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

    for gy in range(rows):
        y0, y1 = y_cuts[gy], y_cuts[gy + 1]
        if y1 <= y0:
            yc = max(0, min(h - 1, y0))
            y0, y1 = yc, yc + 1
        wy_list = [_triangular_weight(y, y0, y1) if center_weight else 1.0 for y in range(y0, y1)]
        cy = (y0 + y1 - 1) // 2

        for gx in range(cols):
            x0, x1 = x_cuts[gx], x_cuts[gx + 1]
            if x1 <= x0:
                xc = max(0, min(w - 1, x0))
                x0, x1 = xc, xc + 1
            wx_list = [_triangular_weight(x, x0, x1) if center_weight else 1.0 for x in range(x0, x1)]
            cx = (x0 + x1 - 1) // 2

            total_w = 0.0
            opaque_w = 0.0
            opaque_px = 0
            label_weights: dict[int, float] = defaultdict(float)
            dark_pixels: list[tuple[int, int, int]] = []
            by_label: dict[int, list[tuple[int, int, int, float]]] = {}
            rgb_sum = [0.0, 0.0, 0.0]
            rgb_sq_sum = 0.0

            for yi, y in enumerate(range(y0, y1)):
                wy = wy_list[yi]
                for xi, x in enumerate(range(x0, x1)):
                    wt = wy * wx_list[xi]
                    total_w += wt
                    r, g, b, a = src_px[x, y]
                    if a >= 128:
                        opaque_w += wt
                        opaque_px += 1
                        lbl = int(q_px[x, y])
                        label_weights[lbl] += wt
                        by_label.setdefault(lbl, []).append((r, g, b, wt))
                        rgb_sum[0] += r
                        rgb_sum[1] += g
                        rgb_sum[2] += b
                        rgb_sq_sum += r * r + g * g + b * b
                        if dark_stroke and (0.299 * r + 0.587 * g + 0.114 * b) < 75.0:
                            dark_pixels.append((r, g, b))

            # Crisp binary alpha
            if total_w <= 0.0 or (opaque_w / total_w) < 0.5:
                dst_px[gx, gy] = (0, 0, 0, 0)
                continue

            # Optional dark-stroke preservation for thin 1px outlines
            if dark_stroke and len(dark_pixels) >= max(1, int(opaque_px * 0.18)):
                r_m = _median_int([c[0] for c in dark_pixels])
                g_m = _median_int([c[1] for c in dark_pixels])
                b_m = _median_int([c[2] for c in dark_pixels])
                dst_px[gx, gy] = (r_m, g_m, b_m, 255)
                continue

            win_lbl = max(label_weights.items(), key=lambda kv: kv[1])[0]
            if palette_snap and 0 <= win_lbl < len(q_palette):
                pr, pg, pb = q_palette[win_lbl]
                dst_px[gx, gy] = (pr, pg, pb, 255)
                continue

            # Stage B: Un-quantized color recovery from original pixels
            orig_samples = by_label[win_lbl]
            if color_mode == "center":
                n_op = max(1, opaque_px)
                mr = rgb_sum[0] / n_op
                mg = rgb_sum[1] / n_op
                mb = rgb_sum[2] / n_op
                var_rgb = max(0.0, (rgb_sq_sum / n_op) - (mr * mr + mg * mg + mb * mb))
                cr, cg, cb, ca = src_px[cx, cy]
                if ca >= 128 and math.sqrt(var_rgb / 3.0) >= 18.0:
                    dst_px[gx, gy] = (cr, cg, cb, 255)
                    continue
                r_m = _median_int([c[0] for c in orig_samples])
                g_m = _median_int([c[1] for c in orig_samples])
                b_m = _median_int([c[2] for c in orig_samples])
                dst_px[gx, gy] = (r_m, g_m, b_m, 255)
            elif color_mode == "majority":
                color_weights: dict[tuple[int, int, int], float] = defaultdict(float)
                for r, g, b, weight in orig_samples:
                    color_weights[(r, g, b)] += weight
                winner = max(color_weights, key=lambda color: (color_weights[color], color))
                dst_px[gx, gy] = (*winner, 255)
            elif color_mode == "mode":
                w_tot = sum(c[3] for c in orig_samples)
                if w_tot > 0.0:
                    r_m = int(round(sum(c[0] * c[3] for c in orig_samples) / w_tot))
                    g_m = int(round(sum(c[1] * c[3] for c in orig_samples) / w_tot))
                    b_m = int(round(sum(c[2] * c[3] for c in orig_samples) / w_tot))
                    dst_px[gx, gy] = (
                        max(0, min(255, r_m)),
                        max(0, min(255, g_m)),
                        max(0, min(255, b_m)),
                        255,
                    )
                else:
                    dst_px[gx, gy] = (orig_samples[0][0], orig_samples[0][1], orig_samples[0][2], 255)
            else:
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
    snap_cuts: bool = True,
) -> Image.Image:
    """Render a diagnostic RGB image with detected grid boundaries overlaid."""
    rgba = img.convert("RGBA")
    rgb = img.convert("RGB").copy()
    w, h = rgb.size
    px = rgb.load()
    lr, lg, lb = line_color
    inv_a = 1.0 - alpha

    cols = max(1, grid.cols)
    rows = max(1, grid.rows)
    if snap_cuts and grid.step_x >= 2.0:
        x_cuts = compute_snapped_cuts(_axis_gradient_profile(rgba, "x"), grid.step_x, grid.offset_x, w, cols)
    else:
        x_cuts = _uniform_cuts(grid.step_x, grid.offset_x, w, cols)

    if snap_cuts and grid.step_y >= 2.0:
        y_cuts = compute_snapped_cuts(_axis_gradient_profile(rgba, "y"), grid.step_y, grid.offset_y, h, rows)
    else:
        y_cuts = _uniform_cuts(grid.step_y, grid.offset_y, h, rows)

    for xi in x_cuts:
        if 0 <= xi < w:
            for y in range(h):
                r, g, b = px[xi, y]
                px[xi, y] = (
                    int(alpha * lr + inv_a * r),
                    int(alpha * lg + inv_a * g),
                    int(alpha * lb + inv_a * b),
                )

    for yi in y_cuts:
        if 0 <= yi < h:
            for x in range(w):
                r, g, b = px[x, yi]
                px[x, yi] = (
                    int(alpha * lr + inv_a * r),
                    int(alpha * lg + inv_a * g),
                    int(alpha * lb + inv_a * b),
                )

    return rgb


def flat_background_mask(
    rgba: Image.Image,
    *,
    tolerance: float = 22.0,
    conservative: bool = False,
) -> tuple[tuple[int, int, int] | None, bytearray]:
    """Find an outer flat color and its four-connected pixels on an RGBA image.

    Conservative mode requires opaque agreement on every side, so a crop
    through a shaded scene is less likely to be mistaken for a backdrop.
    """
    w, h = rgba.size
    if w < 3 or h < 3 or tolerance <= 0.0:
        return None, bytearray()

    src_px = rgba.load()
    sides = (
        [(x, 0) for x in range(w)], [(x, h - 1) for x in range(w)],
        [(0, y) for y in range(1, h - 1)], [(w - 1, y) for y in range(1, h - 1)],
    )
    border = [xy for side in sides for xy in side]
    min_alpha = 255 if conservative else 128
    samples = [src_px[xy][:3] for xy in border if src_px[xy][3] >= min_alpha]
    if len(samples) < max(4, int(len(border) * .60)):
        return None, bytearray()
    r0, g0, b0 = bg = tuple(_median_int([c[i] for c in samples]) for i in range(3))

    def matches(pixel, limit):
        r, g, b, a = pixel
        return a >= min_alpha and (r - r0)**2 + (g - g0)**2 + (b - b0)**2 <= limit

    if conservative:
        if any(3 * sum(matches(src_px[xy], 144) for xy in side) < 2 * len(side) for side in sides):
            return None, bytearray()
    elif sum((r - r0)**2 + (g - g0)**2 + (b - b0)**2 <= 144
             for r, g, b in samples) < int(len(samples) * .60):
        return None, bytearray()

    tol_sq = tolerance * tolerance
    mask = bytearray(w * h)
    queue = deque()

    def enqueue(x, y):
        idx = y * w + x
        if not mask[idx] and matches(src_px[x, y], tol_sq):
            mask[idx] = 255
            queue.append((x, y))

    for x, y in border:
        enqueue(x, y)
    while queue:
        x, y = queue.popleft()
        if x:
            enqueue(x - 1, y)
        if x + 1 < w:
            enqueue(x + 1, y)
        if y:
            enqueue(x, y - 1)
        if y + 1 < h:
            enqueue(x, y + 1)
    return bg, mask


def clean_flat_background(
    img: Image.Image,
    *,
    tolerance: float = 22.0,
    remove_bg: bool = False,
) -> tuple[Image.Image, tuple[int, int, int] | None, int]:
    """Snap outer background and its halos, or make them fully transparent."""
    out = img.convert("RGBA")
    bg, mask = flat_background_mask(out, tolerance=tolerance)
    if bg is None:
        return out, None, 0
    replacement = (0, 0, 0, 0) if remove_bg else (*bg, 255)
    px = out.load()
    changed = 0
    for i, hit in enumerate(mask):
        if hit:
            xy = (i % out.width, i // out.width)
            if px[xy] != replacement:
                px[xy] = replacement
                changed += 1
    return out, bg, changed


def consolidate_near_colors(
    img: Image.Image,
    *,
    tolerance: float = 10.0,
) -> tuple[Image.Image, int]:
    """Merge rare near-duplicate noisy colors into nearby dominant palette colors.

    Iterates opaque colors in descending order of frequency. Any color within
    ``tolerance`` (RGB Euclidean distance) of an already-accepted more-frequent
    color is snapped to that dominant color, removing JPEG mosquito speckle on
    flat pixel-art planes while preserving distinct rare highlights/accents.

    Returns ``(denoised_image, merged_color_count)``.
    """
    rgba = img.convert("RGBA")
    if tolerance <= 0.0:
        return rgba, 0

    w, h = rgba.size
    src_px = rgba.load()
    counts: dict[tuple[int, int, int], int] = defaultdict(int)
    for y in range(h):
        for x in range(w):
            r, g, b, a = src_px[x, y]
            if a >= 128:
                counts[(r, g, b)] += 1

    if len(counts) <= 2:
        return rgba, 0

    tol_sq = tolerance * tolerance
    cell_size = max(1, int(math.ceil(tolerance)))
    sorted_colors = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)
    buckets: dict[tuple[int, int, int], list[tuple[int, int, int]]] = defaultdict(list)
    remap: dict[tuple[int, int, int], tuple[int, int, int]] = {}
    merged = 0

    for rgb, _cnt in sorted_colors:
        r, g, b = rgb
        br, bg_i, bb = r // cell_size, g // cell_size, b // cell_size
        best_target: tuple[int, int, int] | None = None
        best_d2 = tol_sq + 1.0
        for dr in (-1, 0, 1):
            for dg in (-1, 0, 1):
                for db in (-1, 0, 1):
                    cand_list = buckets.get((br + dr, bg_i + dg, bb + db))
                    if not cand_list:
                        continue
                    for kr, kg, kb in cand_list:
                        d2 = (r - kr) ** 2 + (g - kg) ** 2 + (b - kb) ** 2
                        if d2 <= tol_sq and d2 < best_d2:
                            best_d2 = d2
                            best_target = (kr, kg, kb)
        if best_target is not None:
            remap[rgb] = best_target
            merged += 1
        else:
            buckets[(br, bg_i, bb)].append(rgb)
            remap[rgb] = rgb

    if merged == 0:
        return rgba, 0

    out = rgba.copy()
    dst_px = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = src_px[x, y]
            if a >= 128:
                nr, ng, nb = remap[(r, g, b)]
                if (nr, ng, nb) != (r, g, b):
                    dst_px[x, y] = (nr, ng, nb, 255)
    return out, merged
