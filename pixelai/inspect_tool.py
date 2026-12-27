"""Canvas, PNG, and multi-frame GIF inspection & QA linting utilities for AI agents."""

from collections import deque
from pathlib import Path
from typing import Any
from PIL import Image, ImageSequence
from pixelai.canvas import Canvas, bitmap_text_width
from pixelai.color import RGBA, lerp_rgba


def edge_check(canvas: Canvas) -> dict[str, list[list[int]]]:
    """Detect silhouette edge artifacts: 1px nubs, 1px-thin strips, and 1px pinholes."""
    w, h = canvas.width, canvas.height

    def _solid(x: int, y: int) -> int:
        if x < 0 or y < 0 or x >= w or y >= h:
            return 0
        return 1 if canvas.pixels[y * w + x][3] > 0 else 0

    nubs: list[list[int]] = []
    strips: list[list[int]] = []
    holes: list[list[int]] = []
    for y in range(h):
        for x in range(w):
            l = _solid(x - 1, y)
            rt = _solid(x + 1, y)
            u = _solid(x, y - 1)
            d = _solid(x, y + 1)
            n = l + rt + u + d
            if _solid(x, y):
                if n <= 1:
                    nubs.append([x, y])
                elif n == 2 and ((l and rt) or (u and d)):
                    strips.append([x, y])
            elif 0 < x < w - 1 and 0 < y < h - 1 and n >= 3:
                holes.append([x, y])
    return {"nubs": nubs, "strips": strips, "holes": holes}


def render_ruler(
    canvas: Canvas,
    scale: int = 4,
    step: int = 8,
    bg: RGBA = (22, 22, 26, 255),
    ink: RGBA = (235, 235, 235, 255),
    line: RGBA = (255, 90, 160, 255),
) -> Canvas:
    """Render an upscaled diagnostic canvas with numbered pixel-coordinate gridlines."""
    s = max(1, int(scale))
    grid_step = max(1, int(step))
    ml = bitmap_text_width(str(max(canvas.width, canvas.height)), scale=1) + 4
    mt = 9
    out_w = canvas.width * s + ml + 1
    out_h = canvas.height * s + mt + 1
    out = Canvas(out_w, out_h, fill=bg)
    k1: RGBA = (44, 44, 50, 255)
    k2: RGBA = (36, 36, 42, 255)

    for j in range(canvas.height * s):
        sy = j // s
        for i in range(canvas.width * s):
            sx = i // s
            px = canvas.get_pixel(sx, sy)
            col = px if px[3] > 0 else (k1 if ((i >> 3) ^ (j >> 3)) & 1 else k2)
            out.pixels[(mt + j) * out_w + ml + i] = col

    def _tint(x: int, y: int) -> None:
        if out.in_bounds(x, y):
            idx = y * out_w + x
            out.pixels[idx] = lerp_rgba(out.pixels[idx], line, 0.55)

    for gx in range(0, canvas.width + 1, grid_step):
        lx = ml + gx * s
        for y in range(max(0, mt - 2), out_h):
            _tint(lx, y)
        out.draw_bitmap_text(lx + 2, 1, str(gx), ink, scale=1)

    for gy in range(0, canvas.height + 1, grid_step):
        ly = mt + gy * s
        for x in range(max(0, ml - 2), out_w):
            _tint(x, ly)
        out.draw_bitmap_text(1, ly + 2, str(gy), ink, scale=1)

    return out


def count_connected_components(canvas: Canvas) -> int:
    """Count 8-connected opaque pixel islands on a Canvas (detects detached limbs/orphans)."""
    visited: set[tuple[int, int]] = set()
    islands = 0
    for y in range(canvas.height):
        for x in range(canvas.width):
            if canvas.get_pixel(x, y)[3] > 0 and (x, y) not in visited:
                islands += 1
                queue = deque([(x, y)])
                visited.add((x, y))
                while queue:
                    cx, cy = queue.popleft()
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            if dx == 0 and dy == 0:
                                continue
                            nx, ny = cx + dx, cy + dy
                            if (
                                canvas.in_bounds(nx, ny)
                                and (nx, ny) not in visited
                                and canvas.get_pixel(nx, ny)[3] > 0
                            ):
                                visited.add((nx, ny))
                                queue.append((nx, ny))
    return islands


def analyze_canvas(canvas: Canvas) -> dict[str, Any]:
    """Compute bounding box, margins, opaque pixel count, unique colors, islands, and edge quality."""
    min_x, min_y = canvas.width, canvas.height
    max_x, max_y = -1, -1
    opaque = 0
    colors: set[tuple[int, int, int, int]] = set()

    for y in range(canvas.height):
        for x in range(canvas.width):
            c = canvas.get_pixel(x, y)
            if c[3] > 0:
                opaque += 1
                colors.add(c)
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y

    if opaque == 0:
        return {
            "width": canvas.width,
            "height": canvas.height,
            "opaque_pixels": 0,
            "unique_colors": 0,
            "islands": 0,
            "isolated_single_pixels": 0,
            "edge_quality": {"nubs": 0, "strips": 0, "holes": 0},
            "bbox": None,
            "margins": {"top": canvas.height, "right": canvas.width, "bottom": canvas.height, "left": canvas.width},
        }

    isolated_singles = 0
    for y in range(canvas.height):
        for x in range(canvas.width):
            if canvas.get_pixel(x, y)[3] > 0:
                has_neighbor = any(
                    canvas.in_bounds(x + dx, y + dy) and canvas.get_pixel(x + dx, y + dy)[3] > 0
                    for dy in (-1, 0, 1)
                    for dx in (-1, 0, 1)
                    if not (dx == 0 and dy == 0)
                )
                if not has_neighbor:
                    isolated_singles += 1

    edges = edge_check(canvas)
    return {
        "width": canvas.width,
        "height": canvas.height,
        "opaque_pixels": opaque,
        "unique_colors": len(colors),
        "color_histogram": color_histogram(canvas, top_n=12),
        "islands": count_connected_components(canvas),
        "isolated_single_pixels": isolated_singles,
        "edge_quality": {
            "nubs": len(edges["nubs"]),
            "strips": len(edges["strips"]),
            "holes": len(edges["holes"]),
        },
        "bbox": {"x": min_x, "y": min_y, "w": max_x - min_x + 1, "h": max_y - min_y + 1},
        "margins": {
            "top": min_y,
            "right": canvas.width - 1 - max_x,
            "bottom": canvas.height - 1 - max_y,
            "left": min_x,
        },
    }


def color_histogram(canvas: Canvas, top_n: int = 12) -> list[dict[str, Any]]:
    """Return top-N opaque colors sorted by frequency with hex code, pixel count, and share."""
    counts: dict[RGBA, int] = {}
    total = 0
    for px in canvas.pixels:
        if px[3] > 0:
            counts[px] = counts.get(px, 0) + 1
            total += 1
    if total == 0:
        return []
    ranked = sorted(counts.items(), key=lambda item: item[1], reverse=True)[: max(1, top_n)]
    return [
        {
            "hex": f"#{c[0]:02x}{c[1]:02x}{c[2]:02x}" if c[3] == 255 else f"#{c[0]:02x}{c[1]:02x}{c[2]:02x}{c[3]:02x}",
            "count": n,
            "share": round(n / total, 4),
        }
        for c, n in ranked
    ]


def render_ascii(canvas: Canvas, max_width: int = 64) -> str:
    """Render a compact luminance ASCII preview of the canvas for terminal inspection."""
    step = max(1, canvas.width // max_width)
    ramp = " .:-=+*#%@"
    lines: list[str] = []
    for y in range(0, canvas.height, step):
        row_chars: list[str] = []
        for x in range(0, canvas.width, step):
            r, g, b, a = canvas.get_pixel(x, y)
            if a == 0:
                row_chars.append(".")
            else:
                lum = (r * 299 + g * 587 + b * 114) // 1000
                idx = min(len(ramp) - 1, max(1, int((1.0 - lum / 255.0) * (len(ramp) - 1))))
                row_chars.append(ramp[idx])
        lines.append("".join(row_chars))
    return "\n".join(lines)


def load_png_as_canvas(path: str | Path) -> Canvas:
    """Load an existing PNG (or first frame of GIF) into a Canvas for inspection."""
    with Image.open(path) as raw_img:
        img = raw_img.convert("RGBA")
        w, h = img.size
        canvas = Canvas(w, h)
        getter = getattr(img, "get_flattened_data", img.getdata)
        canvas.pixels = list(getter())
    return canvas


def load_frames_as_canvases(path: str | Path) -> list[Canvas]:
    """Every frame of a GIF, or the one of a PNG.

    Pillow joins equal neighbours into one longer frame when it saves a GIF. That is undone in a clip with one
    rhythm, where every time is a multiple of the shortest. With other times a long frame is a pose that is held.
    """
    raw_frames: list[tuple[Canvas, int]] = []
    with Image.open(path) as raw_img:
        for frame in ImageSequence.Iterator(raw_img):
            dur = int(frame.info.get("duration", 0) or 0)
            img = frame.convert("RGBA")
            w, h = img.size
            canvas = Canvas(w, h)
            getter = getattr(img, "get_flattened_data", img.getdata)
            canvas.pixels = list(getter())
            raw_frames.append((canvas, dur))

    valid_durs = [d for _, d in raw_frames if d > 0]
    min_dur = min(valid_durs) if valid_durs and all(d % min(valid_durs) == 0 for d in valid_durs) else 0
    frames: list[Canvas] = []
    for canvas, dur in raw_frames:
        repeats = max(1, int(round(dur / min_dur))) if (min_dur > 0 and dur > 0) else 1
        for _ in range(repeats):
            frames.append(canvas.copy() if len(frames) > 0 else canvas)
    return frames


def band_motion_metrics(
    frames: list[Canvas],
    bands: list[tuple[str, int, int]],
) -> list[dict[str, Any]]:
    """Measure frame-to-frame pixel change rates within horizontal row bands [y0, y1)."""
    if len(frames) < 2 or not bands:
        return []
    w, h = frames[0].width, frames[0].height
    results: list[dict[str, Any]] = []
    for name, raw_y0, raw_y1 in bands:
        y0 = max(0, min(h, int(raw_y0)))
        y1 = max(y0, min(h, int(raw_y1)))
        band_px = max(1, (y1 - y0) * w)
        start, end = y0 * w, y1 * w
        deltas = [
            round(
                sum(
                    1
                    for a, b in zip(frames[i - 1].pixels[start:end], frames[i].pixels[start:end])
                    if a != b
                )
                / band_px,
                4,
            )
            for i in range(1, len(frames))
        ]
        seam = round(
            sum(
                1
                for a, b in zip(frames[-1].pixels[start:end], frames[0].pixels[start:end])
                if a != b
            )
            / band_px,
            4,
        )
        avg_d = round(sum(deltas) / len(deltas), 4) if deltas else 0.0
        max_d = max(deltas) if deltas else 0.0
        results.append(
            {
                "name": name,
                "y0": y0,
                "y1": y1,
                "avg_delta": avg_d,
                "max_delta": max_d,
                "loop_seam_delta": seam,
                "boiling": avg_d > 0.20,
                "frame_deltas": deltas,
            }
        )
    return results


def analyze_image_file(
    path: str | Path,
    bands: list[tuple[str, int, int]] | None = None,
) -> tuple[dict[str, Any], list[Canvas]]:
    """Analyze a single-frame PNG or multi-frame GIF across all frames with QA warnings."""
    frames = load_frames_as_canvases(path)
    first_stats = analyze_canvas(frames[0])
    warnings: list[str] = []
    if len(frames) > 1:
        frame_stats = [analyze_canvas(f) for f in frames]
        first_stats["frame_count"] = len(frames)
        first_stats["max_islands"] = max(s["islands"] for s in frame_stats)
        min_margins = {
            side: min(s["margins"][side] for s in frame_stats)
            for side in ("top", "right", "bottom", "left")
        }
        first_stats["min_margins"] = min_margins
        dup_count = sum(
            1 for i in range(1, len(frames)) if frames[i].pixels == frames[i - 1].pixels
        )
        first_stats["duplicate_frames"] = dup_count
        total_px = max(1, frames[0].width * frames[0].height)
        deltas = [
            round(
                sum(1 for a, b in zip(frames[i - 1].pixels, frames[i].pixels) if a != b) / total_px,
                4,
            )
            for i in range(1, len(frames))
        ]
        avg_delta = round(sum(deltas) / len(deltas), 4) if deltas else 0.0
        max_delta = max(deltas) if deltas else 0.0
        loop_seam_delta = round(
            sum(1 for a, b in zip(frames[-1].pixels, frames[0].pixels) if a != b) / total_px,
            4,
        )
        first_stats["frame_deltas"] = deltas
        first_stats["avg_frame_delta"] = avg_delta
        first_stats["max_frame_delta"] = max_delta
        first_stats["loop_seam_delta"] = loop_seam_delta
        for side, val in min_margins.items():
            if val == 0:
                warnings.append(f"Frame touches '{side}' border (min_margins.{side}=0); risk of clipping.")
        if dup_count > 0:
            warnings.append(f"{dup_count} adjacent duplicate frame(s) detected; animation may stutter.")
        if avg_delta > 0.0 and loop_seam_delta > max(0.05, avg_delta * 2.0):
            warnings.append(
                f"Loop seam pop detected (last->first delta={loop_seam_delta} vs avg={avg_delta})."
            )
        if len(deltas) >= 3 and avg_delta > 0.0 and max_delta > max(0.05, avg_delta * 2.5):
            warnings.append(
                f"Single-frame motion spike detected (max_frame_delta={max_delta} vs avg={avg_delta})."
            )
        if bands:
            band_metrics = band_motion_metrics(frames, bands)
            first_stats["motion_bands"] = band_metrics
            for bm in band_metrics:
                if bm["boiling"]:
                    warnings.append(
                        f"Band '{bm['name']}' ({bm['y0']}:{bm['y1']}) changes {bm['avg_delta']*100:.1f}%/frame (>20%); motion may look like boiling."
                    )
    else:
        for side, val in first_stats["margins"].items():
            if val == 0:
                warnings.append(f"Sprite touches '{side}' border (margins.{side}=0).")
    if warnings:
        first_stats["warnings"] = warnings
    return first_stats, frames


def _blit_checker(dst: Canvas, src: Canvas, ox: int, oy: int, scale: int) -> None:
    k1: RGBA = (44, 44, 52, 255)
    k2: RGBA = (36, 36, 44, 255)
    sw, sh = src.width * scale, src.height * scale
    for j in range(sh):
        sy = j // scale
        for i in range(sw):
            sx = i // scale
            px = src.get_pixel(sx, sy)
            col = px if px[3] > 0 else (k1 if ((i >> 3) ^ (j >> 3)) & 1 else k2)
            dst.set_pixel(ox + i, oy + j, col)


def diff_canvases(before: Canvas, after: Canvas) -> tuple[dict[str, Any], Canvas]:
    """Compare two canvases pixel-by-pixel and return metrics plus a diff highlight canvas."""
    w = max(before.width, after.width)
    h = max(before.height, after.height)
    diff_c = Canvas(w, h)
    changed = 0
    min_x, min_y = w, h
    max_x, max_y = -1, -1

    for y in range(h):
        for x in range(w):
            a = before.get_pixel(x, y) if before.in_bounds(x, y) else (0, 0, 0, 0)
            b = after.get_pixel(x, y) if after.in_bounds(x, y) else (0, 0, 0, 0)
            if a != b:
                changed += 1
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y
                # Green = added, Red = removed, Magenta = modified
                if a[3] == 0 and b[3] > 0:
                    diff_c.set_pixel(x, y, (80, 235, 130, 255))
                elif a[3] > 0 and b[3] == 0:
                    diff_c.set_pixel(x, y, (240, 75, 85, 255))
                else:
                    diff_c.set_pixel(x, y, (255, 80, 200, 255))
            elif b[3] > 0:
                # Dim unchanged silhouette for spatial context
                diff_c.set_pixel(x, y, (b[0] // 3, b[1] // 3, b[2] // 3, 255))

    total = max(1, w * h)
    stats: dict[str, Any] = {
        "same_size": (before.width == after.width and before.height == after.height),
        "before_size": [before.width, before.height],
        "after_size": [after.width, after.height],
        "changed_pixels": changed,
        "total_pixels": w * h,
        "change_ratio": round(changed / total, 4),
        "change_bbox": (
            {"x": min_x, "y": min_y, "w": max_x - min_x + 1, "h": max_y - min_y + 1}
            if changed > 0
            else None
        ),
    }
    return stats, diff_c


def render_diff_sheet(before: Canvas, after: Canvas, scale: int = 4) -> tuple[dict[str, Any], Canvas]:
    """Render a BEFORE | AFTER | DIFF side-by-side comparison sheet with metrics."""
    s = max(1, int(scale))
    stats, diff_c = diff_canvases(before, after)
    pad = 6
    label_h = 10
    bw, bh = before.width * s, before.height * s
    aw, ah = after.width * s, after.height * s
    dw, dh = diff_c.width * s, diff_c.height * s
    out_w = pad * 4 + bw + aw + dw
    out_h = pad * 2 + label_h + max(bh, ah, dh)
    out = Canvas(out_w, out_h, fill=(22, 22, 28, 255))

    out.draw_bitmap_text(pad, pad, "BEFORE", (235, 235, 240, 255), scale=1)
    out.draw_bitmap_text(pad * 2 + bw, pad, "AFTER", (140, 235, 170, 255), scale=1)
    out.draw_bitmap_text(pad * 3 + bw + aw, pad, "DIFF", (255, 110, 210, 255), scale=1)

    oy = pad + label_h
    _blit_checker(out, before, pad, oy, s)
    _blit_checker(out, after, pad * 2 + bw, oy, s)
    _blit_checker(out, diff_c, pad * 3 + bw + aw, oy, s)
    return stats, out


def render_contact_sheet(
    frames: list[Canvas],
    names: list[str] | None = None,
    scale: int = 4,
    cols: int | None = None,
) -> Canvas:
    """Render all animation frames onto a labeled checkerboard contact sheet."""
    if not frames:
        raise ValueError("Cannot render contact sheet from empty frames list")
    s = max(1, int(scale))
    n = len(frames)
    c_count = max(1, min(cols if cols is not None else min(6, n), n))
    r_count = (n + c_count - 1) // c_count
    fw = max(f.width for f in frames) * s
    fh = max(f.height for f in frames) * s
    pad = 6
    label_h = 9
    cell_w = max(fw, 24)
    cell_h = fh + label_h
    out_w = pad + c_count * (cell_w + pad)
    out_h = pad + r_count * (cell_h + pad)
    out = Canvas(out_w, out_h, fill=(22, 22, 28, 255))

    for idx, frame in enumerate(frames):
        col = idx % c_count
        row = idx // c_count
        ox = pad + col * (cell_w + pad)
        oy = pad + row * (cell_h + pad)
        label = (names[idx] if names and idx < len(names) else f"F{idx}").upper()[:10]
        out.draw_bitmap_text(ox, oy, label, (235, 235, 240, 255), scale=1)
        _blit_checker(out, frame, ox, oy + label_h, s)
    return out


_GRID_GLYPHS = (
    "abcdefghijklmnopqrstuvwxyz"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "0123456789"
    "!@#$%^&*()-_=+[]{}|;:<>?/"
)


def _rgba_to_hex(px: RGBA) -> str:
    r, g, b, a = px
    if a == 255:
        return f"#{r:02x}{g:02x}{b:02x}"
    return f"#{r:02x}{g:02x}{b:02x}{a:02x}"


def export_palette_grid(
    canvas: Canvas,
    region: tuple[int, int, int, int] | None = None,
) -> dict[str, Any]:
    """Export a deterministic palette-indexed ASCII grid for exact agent read->edit->write loops.

    Transparent pixels map to '.'. Opaque/semi-transparent colors are assigned stable
    single-character glyphs sorted by RGBA value so regions of the same sprite share
    a consistent legend.
    """
    if region is not None:
        rx, ry, rw, rh = region
        x0 = max(0, min(canvas.width, int(rx)))
        y0 = max(0, min(canvas.height, int(ry)))
        x1 = max(x0, min(canvas.width, x0 + max(0, int(rw))))
        y1 = max(y0, min(canvas.height, y0 + max(0, int(rh))))
    else:
        x0, y0, x1, y1 = 0, 0, canvas.width, canvas.height

    # Collect unique non-transparent colors across the whole canvas for stable glyph assignment
    unique_colors = sorted({px for px in canvas.pixels if px[3] > 0})
    if len(unique_colors) > len(_GRID_GLYPHS):
        raise ValueError(
            f"Canvas has {len(unique_colors)} unique colors, exceeding max grid legend size ({len(_GRID_GLYPHS)})."
        )
    color_to_glyph: dict[RGBA, str] = {
        col: _GRID_GLYPHS[i] for i, col in enumerate(unique_colors)
    }

    rows: list[str] = []
    used_glyphs: set[str] = set()
    for y in range(y0, y1):
        chars: list[str] = []
        for x in range(x0, x1):
            px = canvas.get_pixel(x, y)
            if px[3] == 0:
                chars.append(".")
            else:
                g = color_to_glyph[px]
                used_glyphs.add(g)
                chars.append(g)
        rows.append("".join(chars))

    legend: dict[str, str | None] = {".": None}
    for col, g in color_to_glyph.items():
        if g in used_glyphs:
            legend[g] = _rgba_to_hex(col)

    return {
        "origin": [x0, y0],
        "width": x1 - x0,
        "height": y1 - y0,
        "legend": legend,
        "rows": rows,
    }


def _blend_pixel_over(bg: RGBA, fg: RGBA, opacity: float) -> RGBA:
    alpha = (fg[3] / 255.0) * max(0.0, min(1.0, opacity))
    if alpha <= 0.0:
        return bg
    inv = 1.0 - alpha
    return (
        int(round(fg[0] * alpha + bg[0] * inv)),
        int(round(fg[1] * alpha + bg[1] * inv)),
        int(round(fg[2] * alpha + bg[2] * inv)),
        255,
    )


def render_onion_skin(
    frames: list[Canvas],
    target_index: int = 0,
    before: int = 1,
    after: int = 1,
    ghost_opacity: float = 0.35,
    scale: int = 4,
) -> Canvas:
    """Composite a target animation frame at full opacity over tinted ghosted neighbor frames.

    Previous frames are tinted cool blue; following frames are tinted warm amber so
    agents can inspect limb length, arc continuity, and spacing in a single image.
    """
    if not frames:
        raise ValueError("Cannot render onion skin from empty frames list")
    idx = max(0, min(len(frames) - 1, int(target_index)))
    s = max(1, int(scale))
    target = frames[idx]
    w, h = target.width, target.height
    out = Canvas(w * s, h * s, fill=(36, 36, 42, 255))

    k1: RGBA = (44, 44, 50, 255)
    k2: RGBA = (36, 36, 42, 255)
    for j in range(h * s):
        for i in range(w * s):
            out.pixels[j * (w * s) + i] = k1 if ((i >> 3) ^ (j >> 3)) & 1 else k2

    # Build ordered ghost list: oldest before -> newest before -> farthest after -> nearest after
    ghosts: list[tuple[Canvas, RGBA, float]] = []
    for step in range(max(0, int(before)), 0, -1):
        gi = idx - step
        if 0 <= gi < len(frames):
            fade = ghost_opacity / step
            ghosts.append((frames[gi], (80, 150, 255, 255), fade))
    for step in range(max(0, int(after)), 0, -1):
        gi = idx + step
        if 0 <= gi < len(frames):
            fade = ghost_opacity / step
            ghosts.append((frames[gi], (255, 165, 70, 255), fade))

    for ghost_canvas, tint, opacity in ghosts:
        gw = min(w, ghost_canvas.width)
        gh = min(h, ghost_canvas.height)
        for y in range(gh):
            for x in range(gw):
                px = ghost_canvas.get_pixel(x, y)
                if px[3] == 0:
                    continue
                tinted = lerp_rgba(px, tint, 0.45)
                tinted = (tinted[0], tinted[1], tinted[2], px[3])
                for dy in range(s):
                    row_off = (y * s + dy) * (w * s) + x * s
                    for dx in range(s):
                        out.pixels[row_off + dx] = _blend_pixel_over(
                            out.pixels[row_off + dx], tinted, opacity
                        )

    # Target frame at full opacity on top
    for y in range(h):
        for x in range(w):
            px = target.get_pixel(x, y)
            if px[3] == 0:
                continue
            for dy in range(s):
                row_off = (y * s + dy) * (w * s) + x * s
                for dx in range(s):
                    out.pixels[row_off + dx] = _blend_pixel_over(
                        out.pixels[row_off + dx], px, 1.0
                    )
    return out


def render_onion_ascii(
    frames: list[Canvas],
    target_index: int = 0,
    before: int = 1,
    after: int = 1,
) -> dict[str, Any]:
    """Render an ASCII onion-skin map of target frame vs. neighboring frames for zero-vision-token QA.

    Legend:
      '#' = solid in target frame
      '<' = ghost from previous frame(s) only
      '>' = ghost from next frame(s) only
      '=' = ghost in both previous and next frames (not in target)
      '.' = empty in all compared frames
    """
    if not frames:
        raise ValueError("Cannot render ASCII onion skin from empty frames list")
    idx = max(0, min(len(frames) - 1, int(target_index)))
    target = frames[idx]
    w, h = target.width, target.height

    before_indices = [
        idx - step for step in range(1, max(0, int(before)) + 1) if 0 <= idx - step < len(frames)
    ]
    after_indices = [
        idx + step for step in range(1, max(0, int(after)) + 1) if 0 <= idx + step < len(frames)
    ]

    rows: list[str] = []
    for y in range(h):
        chars: list[str] = []
        for x in range(w):
            if target.get_pixel(x, y)[3] > 0:
                chars.append("#")
                continue
            in_before = any(
                frames[bi].in_bounds(x, y) and frames[bi].get_pixel(x, y)[3] > 0
                for bi in before_indices
            )
            in_after = any(
                frames[ai].in_bounds(x, y) and frames[ai].get_pixel(x, y)[3] > 0
                for ai in after_indices
            )
            if in_before and in_after:
                chars.append("=")
            elif in_before:
                chars.append("<")
            elif in_after:
                chars.append(">")
            else:
                chars.append(".")
        rows.append("".join(chars))

    return {
        "target_frame": idx,
        "before_frames": before_indices,
        "after_frames": after_indices,
        "width": w,
        "height": h,
        "legend": {
            "#": "target",
            "<": "before_ghost",
            ">": "after_ghost",
            "=": "before_and_after_ghost",
            ".": "empty",
        },
        "rows": rows,
    }


def diff_frames_ascii(frame_a: Canvas, frame_b: Canvas) -> dict[str, Any]:
    """Compute a pixel-level ASCII diff between two frames for fast agent animation QA.

    Legend: '.' unchanged, '-' erased (opaque -> transparent), '+' added (transparent -> opaque),
    '*' recolored (opaque -> different opaque).
    """
    w = max(frame_a.width, frame_b.width)
    h = max(frame_a.height, frame_b.height)
    rows: list[str] = []
    changed = 0
    min_x, min_y = w, h
    max_x, max_y = -1, -1

    for y in range(h):
        chars: list[str] = []
        for x in range(w):
            pa = frame_a.get_pixel(x, y) if frame_a.in_bounds(x, y) else (0, 0, 0, 0)
            pb = frame_b.get_pixel(x, y) if frame_b.in_bounds(x, y) else (0, 0, 0, 0)
            if pa == pb:
                chars.append(".")
            else:
                changed += 1
                if x < min_x:
                    min_x = x
                if y < min_y:
                    min_y = y
                if x > max_x:
                    max_x = x
                if y > max_y:
                    max_y = y
                if pa[3] > 0 and pb[3] == 0:
                    chars.append("-")
                elif pa[3] == 0 and pb[3] > 0:
                    chars.append("+")
                else:
                    chars.append("*")
        rows.append("".join(chars))

    total = max(1, w * h)
    bounds = [min_x, min_y, max_x, max_y] if changed > 0 else None
    return {
        "width": w,
        "height": h,
        "changed_pixels": changed,
        "total_pixels": w * h,
        "percent_changed": round((changed / total) * 100.0, 2),
        "changed_bounds": bounds,
        "legend": {
            ".": "unchanged",
            "-": "erased",
            "+": "added",
            "*": "recolored",
        },
        "rows": rows,
    }


