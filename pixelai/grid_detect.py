"""Multi-detector consensus engine for recovering native pixel grids.

Recovers the true underlying pseudo-pixel lattice (step_x, step_y, cols, rows,
phase offsets) from upscaled, blurry, bilinearly resampled, JPEG-compressed,
or non-integer-scaled pixel art images using pure Python + Pillow.

Architecture:
  Stage 1 (Fast Path): Three independent, phase-invariant detectors per axis:
    1. Banded autocorrelation on 2nd-difference + quantized 1st-difference maps
       with comb-minus-anti-comb scoring and peak-train least-squares refinement.
    2. Multi-lag boundary run-length combs.
    3. Shift self-similarity periodicity scoring.
  Stage 2 (Arbitration): When Stage 1 detectors disagree (octave/harmonic traps,
    heavy blur/mush, JPEG 8x8 block interference, or non-square aspect ratios),
    evaluates a candidate pool using within-cell variance contrast and
    round-trip distillability (downscale + nearest-upscale fidelity).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Sequence

from PIL import Image


@dataclass(frozen=True)
class GridDetectionResult:
    """Detected native pixel grid geometry and diagnostic metadata."""

    step_x: float
    step_y: float
    cols: int
    rows: int
    offset_x: float
    offset_y: float
    consensus: str
    confidence: str
    detectors: dict[str, dict[str, float]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return {
            "step_x": round(self.step_x, 4),
            "step_y": round(self.step_y, 4),
            "cols": self.cols,
            "rows": self.rows,
            "offset_x": round(self.offset_x, 3),
            "offset_y": round(self.offset_y, 3),
            "consensus": self.consensus,
            "confidence": self.confidence,
            "detectors": self.detectors,
        }


# ---------------------------------------------------------------------------
# Luminance & Feature Extraction
# ---------------------------------------------------------------------------

def _extract_luminance(img: Image.Image) -> tuple[list[list[float]], int, int]:
    """Return 2D luminance array [y][x] in [0.0, 255.0] and (w, h)."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    raw = rgb.tobytes()
    lum: list[list[float]] = []
    stride = w * 3
    for y in range(h):
        base = y * stride
        row = [0.0] * w
        for x in range(w):
            i = base + x * 3
            row[x] = 0.299 * raw[i] + 0.587 * raw[i + 1] + 0.114 * raw[i + 2]
        lum.append(row)
    return lum, w, h


def _band_feature_profiles(
    lum: list[list[float]],
    axis: str,
    band_sizes: Sequence[int] = (12, 24, 0),
) -> list[list[float]]:
    """Build multi-scale 1D boundary feature profiles along an axis.

    Combines |2nd difference| (survives bilinear/bicubic blur where 1st diff
    flattens) with 0.7 * |1st difference| of 12-level quantized luminance
    (crisp nearest-neighbor boundaries). Projecting over row/column bands
    amplifies shared lattice boundaries while remaining invariant to per-region
    phase shifts on sprite sheets.
    """
    h = len(lum)
    w = len(lum[0]) if h else 0
    if axis == "x":
        length = w
        ortho = h
    else:
        length = h
        ortho = w

    if length < 8 or ortho < 2:
        return []

    # Stride orthogonal sampling if very large to keep pure-Python fast
    ortho_step = max(1, ortho // 192)
    sampled_lines: list[list[float]] = []
    for o in range(0, ortho, ortho_step):
        if axis == "x":
            line = lum[o]
        else:
            line = [lum[y][o] for y in range(h)]

        feat = [0.0] * length
        # 2nd difference spikes at cell knots in bilinear/bicubic/blurred images
        # AND at step edges in crisp nearest-neighbor upscales.
        for i in range(1, length - 1):
            d2 = abs(line[i + 1] - 2.0 * line[i] + line[i - 1])
            feat[i] = d2
        sampled_lines.append(feat)

    n_lines = len(sampled_lines)
    profiles: list[list[float]] = []
    for bsize in band_sizes:
        if bsize <= 0 or bsize >= n_lines:
            acc = [0.0] * length
            for line in sampled_lines:
                for i in range(length):
                    acc[i] += line[i]
            profiles.append(acc)
        else:
            step = max(1, bsize // 2)
            for start in range(0, n_lines, step):
                end = min(n_lines, start + bsize)
                if end - start < max(2, bsize // 3):
                    continue
                acc = [0.0] * length
                for idx in range(start, end):
                    line = sampled_lines[idx]
                    for i in range(length):
                        acc[i] += line[i]
                profiles.append(acc)
    return profiles


# ---------------------------------------------------------------------------
# Detector 1: Banded Autocorrelation + Comb-Minus-Anti-Comb + Peak-Train LS
# ---------------------------------------------------------------------------

def _banded_acf(profiles: list[list[float]], max_lag: int) -> list[float]:
    """Compute power-normalized, unbiased average autocorrelation across bands."""
    if not profiles:
        return [0.0] * (max_lag + 1)
    n = len(profiles[0])
    max_lag = min(max_lag, n - 2)
    acf_sum = [0.0] * (max_lag + 1)
    valid_bands = 0

    for prof in profiles:
        # Remove low-frequency silhouette envelope (sprite vs empty margins)
        # using a fast prefix-sum moving average of radius 10
        prefix = [0.0] * (n + 1)
        for i, v in enumerate(prof):
            prefix[i + 1] = prefix[i] + v
        rad = 10
        centered = [0.0] * n
        for i in range(n):
            lo = max(0, i - rad)
            hi = min(n, i + rad + 1)
            local_mean = (prefix[hi] - prefix[lo]) / (hi - lo)
            centered[i] = prof[i] - local_mean
        var = sum(v * v for v in centered)
        if var <= 1e-9:
            continue
        inv_var = 1.0 / var
        valid_bands += 1
        acf_sum[0] += 1.0
        for lag in range(1, max_lag + 1):
            # Unbiased normalization by (n / (n - lag))
            dot = 0.0
            limit = n - lag
            for i in range(limit):
                dot += centered[i] * centered[i + lag]
            acf_sum[lag] += (dot * inv_var) * (n / limit)

    if valid_bands == 0:
        return [0.0] * (max_lag + 1)
    inv_b = 1.0 / valid_bands
    return [v * inv_b for v in acf_sum]


def _interp_1d(arr: Sequence[float], pos: float) -> float:
    n = len(arr)
    if pos <= 0.0:
        return arr[0]
    if pos >= n - 1:
        return arr[n - 1]
    lo = int(math.floor(pos))
    frac = pos - lo
    return arr[lo] * (1.0 - frac) + arr[lo + 1] * frac


def _comb_score(acf: Sequence[float], step: float) -> float:
    """Comb-minus-anti-comb score rewarding multiples k*s and penalizing (k+0.5)*s."""
    max_lag = len(acf) - 1
    if step < 1.8 or step * 2.0 > max_lag:
        return -1e9
    num = 0.0
    den = 0.0
    k = 1
    while k * step <= max_lag - 1:
        w = math.exp(-k / 12.0)
        pos_val = _interp_1d(acf, k * step)
        anti_lo = _interp_1d(acf, (k - 0.5) * step) if k >= 1 else 0.0
        anti_hi = _interp_1d(acf, (k + 0.5) * step) if (k + 0.5) * step <= max_lag - 1 else anti_lo
        anti_val = 0.5 * (anti_lo + anti_hi)
        num += w * (pos_val - anti_val)
        den += w
        k += 1
    if den <= 1e-9 or k < 3:
        return -1e9
    return num / den


def _refine_step_peak_train(acf: Sequence[float], step0: float) -> tuple[float, float]:
    """Refine step estimate via parabolic peak-train least-squares through origin.

    Returns (refined_step, train_quality).
    """
    max_lag = len(acf) - 1
    if step0 < 1.8 or step0 * 2.0 > max_lag:
        return step0, 0.0

    radius = max(1, int(round(step0 * 0.25)))
    ks: list[int] = []
    peaks: list[float] = []
    weights: list[float] = []

    k = 1
    while k * step0 <= max_lag - 2:
        center = int(round(k * step0))
        lo = max(1, center - radius)
        hi = min(max_lag - 1, center + radius)
        best_i = lo
        best_v = acf[lo]
        for i in range(lo + 1, hi + 1):
            if acf[i] > best_v:
                best_v = acf[i]
                best_i = i
        if best_v > 0.02:
            # Parabolic sub-pixel interpolation
            y_m = acf[best_i - 1]
            y_0 = acf[best_i]
            y_p = acf[best_i + 1]
            denom = 2.0 * (y_m - 2.0 * y_0 + y_p)
            delta = (y_m - y_p) / denom if abs(denom) > 1e-9 else 0.0
            delta = max(-0.5, min(0.5, delta))
            peak_pos = best_i + delta
            w = max(0.01, best_v) * math.exp(-k / 14.0)
            ks.append(k)
            peaks.append(peak_pos)
            weights.append(w)
        k += 1

    if len(ks) < 2:
        return step0, 0.0

    # Weighted least squares through origin: step = sum(w * k * peak) / sum(w * k^2)
    num = sum(w * ki * pi for w, ki, pi in zip(weights, ks, peaks))
    den = sum(w * ki * ki for w, ki in zip(weights, ks))
    refined = num / den if den > 1e-9 else step0

    # Compute RMS residual quality
    w_sum = sum(weights)
    rms_sq = sum(w * ((pi - ki * refined) ** 2) for w, ki, pi in zip(weights, ks, peaks)) / max(w_sum, 1e-9)
    rms = math.sqrt(rms_sq)
    coverage = len(ks) / max(1, k - 1)
    quality = coverage * math.exp(-4.0 * rms / max(refined, 1.0))
    return refined, quality


def _pick_best_comb_step(
    curve: Sequence[float],
    min_step: float,
    eff_max: float,
) -> tuple[float, float]:
    """Scan candidate steps in 0.25px increments with subharmonic suppression."""
    raw_scores: dict[float, float] = {}
    s = min_step
    while s <= eff_max + 1e-6:
        raw_scores[round(s, 2)] = _comb_score(curve, s)
        s += 0.25

    if not raw_scores:
        return 1.0, 0.0

    best_s = min_step
    best_adj = -1e9
    for cand_s, sc in raw_scores.items():
        sub_max = 0.0
        for div in (2, 3, 4, 5):
            sub = round((cand_s / div) * 4.0) / 4.0
            if sub in raw_scores and raw_scores[sub] > sub_max:
                sub_max = raw_scores[sub]
        adj = sc - 0.55 * max(0.0, sub_max)
        if adj > best_adj:
            best_adj = adj
            best_s = cand_s
    return best_s, max(0.0, best_adj)


def detect_autocorr_axis(
    profiles: list[list[float]],
    min_step: float = 2.0,
    max_step: float = 32.0,
) -> tuple[float, float, list[float]]:
    """Run banded autocorrelation detector on one axis.

    Returns (best_step, score, acf_curve).
    """
    if not profiles:
        return 1.0, 0.0, []
    n = len(profiles[0])
    max_lag = min(n - 2, max(24, int(math.ceil(max_step * 6))))
    acf = _banded_acf(profiles, max_lag)

    eff_max = min(max_step, (max_lag - 2) / 2.2)
    if eff_max < min_step:
        return 1.0, 0.0, acf

    best_s, best_adj = _pick_best_comb_step(acf, min_step, eff_max)
    refined, qual = _refine_step_peak_train(acf, best_s)
    if refined < min_step * 0.9 or refined > max_step * 1.05:
        refined = best_s
    return refined, best_adj * (0.5 + 0.5 * qual), acf


# ---------------------------------------------------------------------------
# Detector 2: Multi-Lag Boundary Run-Length Combs
# ---------------------------------------------------------------------------

def detect_runlengths_axis(
    profiles: list[list[float]],
    min_step: float = 2.0,
    max_step: float = 32.0,
) -> tuple[float, float]:
    """Detect grid step from inter-peak boundary distances (phase-invariant)."""
    if not profiles:
        return 1.0, 0.0
    n = len(profiles[0])
    max_lag = min(n - 2, max(24, int(math.ceil(max_step * 4))))
    hist = [0.0] * (max_lag + 1)

    for prof in profiles:
        mean = sum(prof) / n
        if mean <= 1e-6:
            continue
        thresh = mean * 1.15
        peaks: list[int] = []
        for i in range(1, n - 1):
            v = prof[i]
            if v >= thresh and v >= prof[i - 1] and v >= prof[i + 1]:
                peaks.append(i)
        # Accumulate distances between nearby peaks (up to 6 hops)
        m = len(peaks)
        for i in range(m):
            p0 = peaks[i]
            for j in range(i + 1, min(m, i + 7)):
                d = peaks[j] - p0
                if 2 <= d <= max_lag:
                    hist[d] += 1.0

    total = sum(hist)
    if total < 8.0:
        return 1.0, 0.0

    # Normalize histogram
    inv_t = 1.0 / total
    norm_hist = [v * inv_t for v in hist]

    eff_max = min(max_step, (max_lag - 1) / 2.2)
    if eff_max < min_step:
        return 1.0, 0.0

    best_s, best_sc = _pick_best_comb_step(norm_hist, min_step, eff_max)
    refined, _ = _refine_step_peak_train(norm_hist, best_s)
    if refined < min_step * 0.9 or refined > max_step * 1.05:
        refined = best_s
    return refined, best_sc


# ---------------------------------------------------------------------------
# Detector 3: Shift Self-Similarity
# ---------------------------------------------------------------------------

def detect_selfsim_axis(
    lum: list[list[float]],
    axis: str,
    min_step: float = 2.0,
    max_step: float = 32.0,
) -> tuple[float, float]:
    """Detect grid step from periodic dips in shift dissimilarity."""
    h = len(lum)
    w = len(lum[0]) if h else 0
    length = w if axis == "x" else h
    ortho = h if axis == "x" else w
    if length < 12 or ortho < 2:
        return 1.0, 0.0

    max_lag = min(length // 2, int(math.ceil(max_step * 4)))
    if max_lag < 6:
        return 1.0, 0.0

    ortho_step = max(1, ortho // 64)
    diff_curve = [0.0] * (max_lag + 1)

    for lag in range(1, max_lag + 1):
        acc = 0.0
        cnt = 0
        limit = length - lag
        # Stride along the axis too for speed
        pos_step = max(1, limit // 128)
        if axis == "x":
            for y in range(0, h, ortho_step):
                row = lum[y]
                for x in range(0, limit, pos_step):
                    acc += abs(row[x] - row[x + lag])
                    cnt += 1
        else:
            for x in range(0, w, ortho_step):
                for y in range(0, limit, pos_step):
                    acc += abs(lum[y][x] - lum[y + lag][x])
                    cnt += 1
        diff_curve[lag] = acc / max(cnt, 1)

    # Local detrending: true grid lags have a local dip in dissimilarity
    # Invert so dips become positive peaks for comb scoring
    sim = [0.0] * (max_lag + 1)
    for lag in range(2, max_lag - 1):
        local_avg = 0.5 * (diff_curve[lag - 1] + diff_curve[lag + 1])
        sim[lag] = max(0.0, local_avg - diff_curve[lag])

    peak_max = max(sim) if sim else 0.0
    if peak_max <= 1e-6:
        return 1.0, 0.0
    inv_m = 1.0 / peak_max
    sim = [v * inv_m for v in sim]

    eff_max = min(max_step, (max_lag - 1) / 2.2)
    if eff_max < min_step:
        return 1.0, 0.0

    return _pick_best_comb_step(sim, min_step, eff_max)


# ---------------------------------------------------------------------------
# Stage 2 Arbitration: Within-Cell Variance Contrast & Round-Trip Distillability
# ---------------------------------------------------------------------------

def _estimate_comb_phase(profiles: list[list[float]], step: float) -> tuple[float, float]:
    """Return (phase, strength) maximizing boundary energy in [0, step).

    Strength is peak/mean of the phase response; high values indicate crisp
    grid boundaries while low values indicate heavy blur or anti-aliasing.
    """
    if not profiles or step < 1.5:
        return 0.0, 0.0
    prof = profiles[-1]
    n = len(prof)
    n_steps = max(8, min(24, int(round(step * 4))))
    resp: list[float] = []

    for idx in range(n_steps):
        off = (idx / n_steps) * step
        pos = off
        acc = 0.0
        cnt = 0
        while pos < n - 1:
            acc += _interp_1d(prof, pos)
            cnt += 1
            pos += step
        resp.append(acc / cnt if cnt > 0 else 0.0)

    best_idx = max(range(n_steps), key=lambda i: resp[i])
    mean_val = sum(resp) / n_steps
    strength = resp[best_idx] / (mean_val + 1e-9)

    # Cyclic parabolic sub-bin refinement
    lo = resp[(best_idx - 1) % n_steps]
    mid = resp[best_idx]
    hi = resp[(best_idx + 1) % n_steps]
    denom = lo - 2.0 * mid + hi
    delta = 0.5 * (lo - hi) / denom if abs(denom) > 1e-12 else 0.0
    delta = max(-1.0, min(1.0, delta))
    phase = ((best_idx + delta) / n_steps) * step
    return phase % step, strength


def _variance_minimizing_phase_1d(
    lum: list[list[float]],
    step: float,
    axis: str,
) -> float:
    """Find grid phase in [0, step) minimizing within-cell luminance variance."""
    h = len(lum)
    w = len(lum[0]) if h else 0
    dim = w if axis == "x" else h
    other = h if axis == "x" else w
    if dim < 4 or other < 1 or step < 1.5:
        return 0.0

    # Sample up to 24 evenly spaced scanlines along the perpendicular axis
    line_step = max(1, other // 24)
    lines = list(range(0, other, line_step))
    n_phases = max(6, min(12, int(round(step * 2))))
    best_off = 0.0
    best_var = float("inf")

    for p_idx in range(n_phases):
        off = (p_idx / n_phases) * step
        n_cells = max(1, int(math.floor((dim - off) / step)))
        if n_cells < 2:
            continue
        cell_step = max(1, n_cells // 24)
        var_sum = 0.0
        var_cnt = 0

        for c in range(0, n_cells, cell_step):
            c0 = max(0, int(math.floor(off + c * step)))
            c1 = min(dim, int(math.ceil(off + (c + 1) * step)))
            if c1 - c0 < 2:
                continue
            for ln in lines:
                if axis == "x":
                    row = lum[ln]
                    vals = [row[x] for x in range(c0, c1)]
                else:
                    vals = [lum[y][ln] for y in range(c0, c1)]
                m = sum(vals) / len(vals)
                var_sum += sum((v - m) ** 2 for v in vals) / len(vals)
                var_cnt += 1

        if var_cnt > 0:
            avg_var = var_sum / var_cnt
            if avg_var < best_var:
                best_var = avg_var
                best_off = off
    return best_off


def _estimate_phase_offset(
    profiles: list[list[float]],
    step: float,
    lum: list[list[float]] | None = None,
    axis: str | None = None,
) -> float:
    """Find optimal sub-pixel grid phase offset in [0, step).

    Trusts the gradient comb phase when boundary peaks are strong; falls back
    to within-cell variance minimization on heavily blurred or mushy images.
    """
    phase, strength = _estimate_comb_phase(profiles, step)
    if strength >= 1.35 or lum is None or axis not in ("x", "y"):
        return phase
    return _variance_minimizing_phase_1d(lum, step, axis)


def _within_cell_variance_contrast(
    lum: list[list[float]],
    step_x: float,
    step_y: float,
    off_x: float,
    off_y: float,
) -> float:
    """Measure ratio of between-cell variance to within-cell variance (higher = cleaner grid)."""
    h = len(lum)
    w = len(lum[0]) if h else 0
    cols = max(1, int(round((w - off_x) / step_x)))
    rows = max(1, int(round((h - off_y) / step_y)))
    if cols < 2 or rows < 2:
        return 0.0

    # Sample up to 32x32 cells evenly across the image for speed
    gx_step = max(1, cols // 32)
    gy_step = max(1, rows // 32)

    cell_means: list[float] = []
    within_vars: list[float] = []

    for gy in range(0, rows, gy_step):
        y0 = max(0, int(math.floor(off_y + gy * step_y + step_y * 0.15)))
        y1 = min(h, int(math.ceil(off_y + (gy + 1) * step_y - step_y * 0.15)))
        if y1 <= y0:
            continue
        for gx in range(0, cols, gx_step):
            x0 = max(0, int(math.floor(off_x + gx * step_x + step_x * 0.15)))
            x1 = min(w, int(math.ceil(off_x + (gx + 1) * step_x - step_x * 0.15)))
            if x1 <= x0:
                continue
            vals = [lum[y][x] for y in range(y0, y1) for x in range(x0, x1)]
            if not vals:
                continue
            m = sum(vals) / len(vals)
            v = sum((u - m) ** 2 for u in vals) / len(vals)
            cell_means.append(m)
            within_vars.append(v)

    if len(cell_means) < 4:
        return 0.0
    global_mean = sum(cell_means) / len(cell_means)
    between_var = sum((m - global_mean) ** 2 for m in cell_means) / len(cell_means)
    within_var = sum(within_vars) / len(within_vars)
    return between_var / (within_var + 4.0)


def _round_trip_distillability(
    img_small: Image.Image,
    cols: int,
    rows: int,
) -> float:
    """Score how faithfully (cols x rows) reconstructs the image (higher = better).

    Downscales to (cols, rows) using BOX/MEDIAN approximation and nearest-upscales
    back to img_small.size, computing 1 / (mean_L1_error + 1.0) with a gentle
    parsimony penalty so trivially fine grids (1:1) don't always win.
    """
    w, h = img_small.size
    if cols < 2 or rows < 2 or cols > w or rows > h:
        return 0.0
    down = img_small.resize((cols, rows), Image.Resampling.BOX)
    up = down.resize((w, h), Image.Resampling.NEAREST)
    b1 = img_small.tobytes()
    b2 = up.tobytes()
    n = len(b1)
    if n == 0:
        return 0.0
    # Stride by 3*2 for speed
    err = 0
    cnt = 0
    for i in range(0, n, 6):
        err += abs(b1[i] - b2[i]) + abs(b1[i + 1] - b2[i + 1]) + abs(b1[i + 2] - b2[i + 2])
        cnt += 3
    mean_err = err / max(cnt, 1)
    # Parsimony: prefer coarser grid when reconstruction error is nearly identical
    compression = (w * h) / max(1, cols * rows)
    parsimony = math.log(max(1.2, compression)) ** 0.25
    return parsimony / (mean_err + 2.0)


def _counts_agree(c1: int, c2: int) -> bool:
    tol = max(1, int(round(0.02 * max(c1, c2))))
    return abs(c1 - c2) <= tol


def _aspect_sane(cols: int, rows: int, w: int, h: int) -> bool:
    if cols <= 0 or rows <= 0 or w <= 0 or h <= 0:
        return False
    ratio = (cols / rows) / (w / h)
    return abs(math.log(max(ratio, 1e-6))) < 0.35


# ---------------------------------------------------------------------------
# Public Entry Point
# ---------------------------------------------------------------------------

def detect_grid(
    img: Image.Image,
    *,
    mode: str = "full",
    force_step: float | None = None,
    square: bool = False,
    min_step: float = 2.0,
    max_step: float = 32.0,
) -> GridDetectionResult:
    """Detect native pixel grid (step_x, step_y, cols, rows, offsets) for an image.

    Args:
        img: Source PIL Image.
        mode: "full" (Stage 1 consensus + Stage 2 arbitration) or "fast" (Stage 1 only).
        force_step: Optional manual cell size override (skips detection).
        square: If True, enforce step_x == step_y.
        min_step: Minimum candidate cell size in pixels (default: 2.0).
        max_step: Maximum candidate cell size in pixels (default: 32.0).
    """
    w, h = img.size
    if force_step is not None and force_step > 0:
        sx = float(force_step)
        sy = float(force_step)
        cols = max(1, int(round(w / sx)))
        rows = max(1, int(round(h / sy)))
        return GridDetectionResult(
            step_x=sx,
            step_y=sy,
            cols=cols,
            rows=rows,
            offset_x=0.0,
            offset_y=0.0,
            consensus="forced",
            confidence="manual",
            detectors={},
        )

    # Already small native sprite
    if w <= 48 and h <= 48:
        return GridDetectionResult(
            step_x=1.0,
            step_y=1.0,
            cols=w,
            rows=h,
            offset_x=0.0,
            offset_y=0.0,
            consensus="native_small",
            confidence="high",
            detectors={},
        )

    eff_max_x = min(max_step, w / 8.0)
    eff_max_y = min(max_step, h / 8.0)
    if eff_max_x < min_step or eff_max_y < min_step:
        return GridDetectionResult(
            step_x=1.0,
            step_y=1.0,
            cols=w,
            rows=h,
            offset_x=0.0,
            offset_y=0.0,
            consensus="native_bounds",
            confidence="medium",
            detectors={},
        )

    lum, _, _ = _extract_luminance(img)
    prof_x = _band_feature_profiles(lum, "x")
    prof_y = _band_feature_profiles(lum, "y")

    # Stage 1: Three independent phase-invariant detectors
    ac_x, ac_sx, acf_x = detect_autocorr_axis(prof_x, min_step, eff_max_x)
    ac_y, ac_sy, acf_y = detect_autocorr_axis(prof_y, min_step, eff_max_y)

    rl_x, rl_sx = detect_runlengths_axis(prof_x, min_step, eff_max_x)
    rl_y, rl_sy = detect_runlengths_axis(prof_y, min_step, eff_max_y)

    ss_x, ss_sx = detect_selfsim_axis(lum, "x", min_step, eff_max_x)
    ss_y, ss_sy = detect_selfsim_axis(lum, "y", min_step, eff_max_y)

    det_info = {
        "autocorr": {"step_x": round(ac_x, 3), "step_y": round(ac_y, 3), "score_x": round(ac_sx, 4), "score_y": round(ac_sy, 4)},
        "runlengths": {"step_x": round(rl_x, 3), "step_y": round(rl_y, 3), "score_x": round(rl_sx, 4), "score_y": round(rl_sy, 4)},
        "selfsim": {"step_x": round(ss_x, 3), "step_y": round(ss_y, 3), "score_x": round(ss_sx, 4), "score_y": round(ss_sy, 4)},
    }

    # Check Stage 1 consensus
    est_x = [("autocorr", ac_x, ac_sx), ("runlengths", rl_x, rl_sx), ("selfsim", ss_x, ss_sx)]
    est_y = [("autocorr", ac_y, ac_sy), ("runlengths", rl_y, rl_sy), ("selfsim", ss_y, ss_sy)]

    def _find_consensus(ests: list[tuple[str, float, float]], dim: int) -> tuple[float | None, list[str]]:
        valid = [(name, s, sc) for name, s, sc in ests if s >= min_step and sc > 0.01]
        if len(valid) < 2:
            return None, []
        # Check all pairs/triples
        for i in range(len(valid)):
            group = [valid[i]]
            c_i = max(1, int(round(dim / valid[i][1])))
            for j in range(len(valid)):
                if i == j:
                    continue
                c_j = max(1, int(round(dim / valid[j][1])))
                if _counts_agree(c_i, c_j):
                    group.append(valid[j])
            if len(group) >= 2:
                # Prefer autocorr's refined step if in group, else median
                names = [g[0] for g in group]
                for g in group:
                    if g[0] == "autocorr":
                        return g[1], names
                steps = sorted(g[1] for g in group)
                return steps[len(steps) // 2], names
        return None, []

    cons_x, names_x = _find_consensus(est_x, w)
    cons_y, names_y = _find_consensus(est_y, h)

    if cons_x is not None and cons_y is not None:
        if square:
            avg_s = 0.5 * (cons_x + cons_y)
            cons_x = cons_y = avg_s
        cols = max(1, int(round(w / cons_x)))
        rows = max(1, int(round(h / cons_y)))
        if _aspect_sane(cols, rows, w, h):
            off_x = _estimate_phase_offset(prof_x, cons_x, lum=lum, axis="x")
            off_y = _estimate_phase_offset(prof_y, cons_y, lum=lum, axis="y")
            tag = "fast:" + "+".join(sorted(set(names_x) & set(names_y)) or names_x)
            return GridDetectionResult(
                step_x=cons_x,
                step_y=cons_y,
                cols=cols,
                rows=rows,
                offset_x=off_x,
                offset_y=off_y,
                consensus=tag,
                confidence="high",
                detectors=det_info,
            )

    # Fast mode: pick strongest detector without Stage 2 arbitration
    if mode == "fast":
        best_x = max(est_x, key=lambda t: t[2])
        best_y = max(est_y, key=lambda t: t[2])
        sx, sy = best_x[1], best_y[1]
        if square:
            sx = sy = 0.5 * (sx + sy)
        cols = max(1, int(round(w / max(sx, 1.0))))
        rows = max(1, int(round(h / max(sy, 1.0))))
        off_x = _estimate_phase_offset(prof_x, sx, lum=lum, axis="x")
        off_y = _estimate_phase_offset(prof_y, sy, lum=lum, axis="y")
        return GridDetectionResult(
            step_x=sx,
            step_y=sy,
            cols=cols,
            rows=rows,
            offset_x=off_x,
            offset_y=off_y,
            consensus=f"fastmode:{best_x[0]}+{best_y[0]}",
            confidence="medium",
            detectors=det_info,
        )

    # Stage 2: Principled Arbitration (variance contrast + round-trip distillability
    # + detector agreement + JPEG 8x8 lattice guard + smallest-qualified-peak rule)
    cand_x_set: set[float] = set()
    cand_y_set: set[float] = set()
    for _, s, _ in est_x:
        if min_step <= s <= eff_max_x:
            cand_x_set.add(round(s, 3))
            if s * 0.5 >= min_step:
                cand_x_set.add(round(s * 0.5, 3))
            if s / 3.0 >= min_step:
                cand_x_set.add(round(s / 3.0, 3))
            if s * 2.0 <= eff_max_x:
                cand_x_set.add(round(s * 2.0, 3))
    for _, s, _ in est_y:
        if min_step <= s <= eff_max_y:
            cand_y_set.add(round(s, 3))
            if s * 0.5 >= min_step:
                cand_y_set.add(round(s * 0.5, 3))
            if s / 3.0 >= min_step:
                cand_y_set.add(round(s / 3.0, 3))
            if s * 2.0 <= eff_max_y:
                cand_y_set.add(round(s * 2.0, 3))

    # Cross-axis sharing helps rescue single-axis octave traps
    all_cands = sorted(cand_x_set | cand_y_set)
    if not all_cands:
        return GridDetectionResult(
            step_x=1.0,
            step_y=1.0,
            cols=w,
            rows=h,
            offset_x=0.0,
            offset_y=0.0,
            consensus="fallback_native",
            confidence="low",
            detectors=det_info,
        )

    # Prepare downscaled RGB proxy (max 256px side) for fast round-trip distillability
    scale_proxy = min(1.0, 256.0 / max(w, h))
    pw = max(16, int(round(w * scale_proxy)))
    ph = max(16, int(round(h * scale_proxy)))
    img_proxy = img.convert("RGB").resize((pw, ph), Image.Resampling.BILINEAR) if scale_proxy < 1.0 else img.convert("RGB")

    # Evaluate square pairs + independent detector pairs
    pairs: list[tuple[float, float]] = [(s, s) for s in all_cands if s <= eff_max_x and s <= eff_max_y]
    if not square:
        for sx in sorted(cand_x_set):
            for sy in sorted(cand_y_set):
                if abs(sx - sy) > 0.15:
                    cols_t = max(1, int(round(w / sx)))
                    rows_t = max(1, int(round(h / sy)))
                    if _aspect_sane(cols_t, rows_t, w, h):
                        pairs.append((sx, sy))

    scored_pairs: list[tuple[float, float, float]] = []

    for sx, sy in pairs:
        cols = max(1, int(round(w / sx)))
        rows = max(1, int(round(h / sy)))
        if cols < 4 or rows < 4:
            continue
        off_x = _estimate_phase_offset(prof_x, sx, lum=lum, axis="x")
        off_y = _estimate_phase_offset(prof_y, sy, lum=lum, axis="y")
        var_c = _within_cell_variance_contrast(lum, sx, sy, off_x, off_y)
        distill = _round_trip_distillability(img_proxy, min(cols, pw), min(rows, ph))
        comb_bonus = 0.5 * (max(0.0, _comb_score(acf_x, sx)) + max(0.0, _comb_score(acf_y, sy)))

        # JPEG 8x8 DCT block lattice guard: dampen phase-0 8px comb spikes slightly
        # so a true non-8 grid with better variance contrast & distillability wins.
        if abs(sx - 8.0) < 0.15 and abs(sy - 8.0) < 0.15:
            near_zero_x = min(off_x, sx - off_x) < 0.6
            near_zero_y = min(off_y, sy - off_y) < 0.6
            if near_zero_x and near_zero_y:
                comb_bonus *= 0.82

        # Reward candidates supported by multiple Stage 1 detectors
        n_agree_x = sum(1 for _, ds, _ in est_x if ds > 0 and _counts_agree(cols, max(1, int(round(w / ds)))))
        n_agree_y = sum(1 for _, ds, _ in est_y if ds > 0 and _counts_agree(rows, max(1, int(round(h / ds)))))
        agree_bonus = 1.0 + 0.125 * max(0, (n_agree_x + n_agree_y) - 2)

        # Mild square preference when aspect is close
        sq_bonus = 1.05 if abs(sx - sy) < 0.05 else 1.0
        # Multiplicative fusion: sub-divisors (s/2, s/3) have near-zero comb_bonus,
        # while 2x harmonics have high within-cell variance and poor distillability.
        total = (comb_bonus * 10.0 + 0.05) * (1.0 + 0.35 * math.log1p(var_c) + 1.2 * distill) * sq_bonus * agree_bonus
        scored_pairs.append((total, sx, sy))

    if scored_pairs:
        best_total = max(t[0] for t in scored_pairs)
        # Smallest-qualified-peak rule (>= 78% of best score) prevents 2x octave traps
        qualified = [t for t in scored_pairs if t[0] >= 0.78 * best_total]
        _, win_x, win_y = min(qualified, key=lambda t: (t[1] + t[2], -t[0]))
    else:
        best_total = 0.0
        win_x, win_y = all_cands[0], all_cands[0]

    # Refine winning steps with peak-train LS
    ref_x, qx = _refine_step_peak_train(acf_x, win_x)
    ref_y, qy = _refine_step_peak_train(acf_y, win_y)
    if qx > 0.25 and abs(ref_x - win_x) < win_x * 0.12:
        win_x = ref_x
    if qy > 0.25 and abs(ref_y - win_y) < win_y * 0.12:
        win_y = ref_y
    if square:
        win_x = win_y = 0.5 * (win_x + win_y)

    cols = max(1, int(round(w / win_x)))
    rows = max(1, int(round(h / win_y)))
    off_x = _estimate_phase_offset(prof_x, win_x, lum=lum, axis="x")
    off_y = _estimate_phase_offset(prof_y, win_y, lum=lum, axis="y")

    return GridDetectionResult(
        step_x=win_x,
        step_y=win_y,
        cols=cols,
        rows=rows,
        offset_x=off_x,
        offset_y=off_y,
        consensus="arbitrated",
        confidence="medium" if best_total > 0.5 else "low",
        detectors=det_info,
    )
