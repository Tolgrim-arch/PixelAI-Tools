"""Reference-to-pixel-art conversion pipeline.

Provides deterministic background removal, alpha erosion, trimming, pixel-art
downscaling (area-average or mode/most-common-color), median-cut color
quantization with optional band-edge Bayer 4x4 dithering, silhouette edge
smoothing (removing 1px bumps, 1px strips, 2px nubs, filling 1px holes),
and hue-shifted ramp extraction from reference colors.
"""

from __future__ import annotations

import colorsys
import math
from collections import Counter, deque
from pathlib import Path
from typing import Iterable

from PIL import Image

from .canvas import Canvas, RGBA, TRANSPARENT
from .color import bayer_threshold, parse_color


def _rgba_to_hex(c: RGBA) -> str:
    return f"#{c[0]:02x}{c[1]:02x}{c[2]:02x}"


def _bbox(canvas: Canvas) -> tuple[int, int, int, int] | None:
    w, h = canvas.width, canvas.height
    x0, y0, x1, y1 = w, h, -1, -1
    for y in range(h):
        row_off = y * w
        for x in range(w):
            if canvas.pixels[row_off + x][3] > 0:
                if x < x0:
                    x0 = x
                if x > x1:
                    x1 = x
                if y < y0:
                    y0 = y
                if y > y1:
                    y1 = y
    return (x0, y0, x1, y1) if x1 >= 0 else None


def canvas_from_image(img: Image.Image) -> Canvas:
    """Convert a PIL Image into a pixelai Canvas."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    canvas = Canvas(w, h)
    pixels = rgba.load()
    for y in range(h):
        row_off = y * w
        for x in range(w):
            canvas.pixels[row_off + x] = pixels[x, y]
    return canvas


def load_image_canvas(path: str | Path) -> Canvas:
    """Load any PIL-supported image (PNG, JPG, WEBP, etc.) into a Canvas."""
    with Image.open(path) as img:
        return canvas_from_image(img)


def _rgb_dist2(a: RGBA, b: RGBA) -> int:
    dr = a[0] - b[0]
    dg = a[1] - b[1]
    db = a[2] - b[2]
    return dr * dr + dg * dg + db * db


def _rgb_dist_weighted2(a: tuple[int, int, int], b: tuple[int, int, int]) -> int:
    dr = a[0] - b[0]
    dg = a[1] - b[1]
    db = a[2] - b[2]
    return 2 * dr * dr + 4 * dg * dg + 3 * db * db


def erode_alpha(canvas: Canvas, n: int = 1) -> Canvas:
    """Erode outer opaque pixels by ``n`` passes to strip background halo/fringe."""
    n = max(0, int(n))
    cur = canvas.copy()
    w, h = cur.width, cur.height
    for _ in range(n):
        nxt = cur.copy()
        for y in range(h):
            row_off = y * w
            for x in range(w):
                idx = row_off + x
                if cur.pixels[idx][3] == 0:
                    continue
                if (
                    x == 0
                    or y == 0
                    or x == w - 1
                    or y == h - 1
                    or cur.pixels[idx - 1][3] == 0
                    or cur.pixels[idx + 1][3] == 0
                    or cur.pixels[idx - w][3] == 0
                    or cur.pixels[idx + w][3] == 0
                ):
                    nxt.pixels[idx] = TRANSPARENT
        cur = nxt
    return cur


def remove_bg(
    canvas: Canvas,
    tol: float = 48.0,
    color: RGBA | str | None = None,
    flood: bool = True,
    erode: int = 0,
    seeds: list[tuple[int, int]] | None = None,
) -> Canvas:
    """Remove a plain/solid background from a sprite Canvas."""
    w, h = canvas.width, canvas.height
    if w == 0 or h == 0:
        return canvas.copy()

    if isinstance(color, str):
        bg_colors: list[RGBA] = [parse_color(color, {})]
    elif color is not None:
        bg_colors = [color]
    else:
        border_counts: Counter[tuple[int, int, int]] = Counter()
        total_border = 0
        for x in range(w):
            for y in (0, h - 1):
                px = canvas.pixels[y * w + x]
                if px[3] > 0:
                    border_counts[(px[0], px[1], px[2])] += 1
                    total_border += 1
        for y in range(1, h - 1):
            for x in (0, w - 1):
                px = canvas.pixels[y * w + x]
                if px[3] > 0:
                    border_counts[(px[0], px[1], px[2])] += 1
                    total_border += 1
        if not border_counts:
            return canvas.copy()
        # Group border pixels into dominant clusters separated by tol to detect
        # both solid backgrounds (1 cluster) and 2-color checkerboards (2 clusters).
        tol2_detect = float(tol) * float(tol)
        clusters: list[tuple[tuple[int, int, int], int]] = []
        for rgb, cnt in border_counts.most_common():
            merged = False
            for idx, (c_rgb, c_cnt) in enumerate(clusters):
                if _rgb_dist2((rgb[0], rgb[1], rgb[2], 255), (c_rgb[0], c_rgb[1], c_rgb[2], 255)) <= tol2_detect:
                    clusters[idx] = (c_rgb, c_cnt + cnt)
                    merged = True
                    break
            if not merged:
                clusters.append((rgb, cnt))
        clusters.sort(key=lambda item: item[1], reverse=True)
        top1_rgb, top1_cnt = clusters[0]
        bg_colors = [(top1_rgb[0], top1_rgb[1], top1_rgb[2], 255)]
        if len(clusters) >= 2 and total_border > 0:
            top2_rgb, top2_cnt = clusters[1]
            # Two dominant border colors (each >= 20%, together >= 75%) => checkerboard bg
            if (top2_cnt / total_border) >= 0.20 and ((top1_cnt + top2_cnt) / total_border) >= 0.75:
                bg_colors.append((top2_rgb[0], top2_rgb[1], top2_rgb[2], 255))

    tol2 = float(tol) * float(tol)
    out = canvas.copy()

    def _is_bg(px: RGBA) -> bool:
        if px[3] == 0:
            return True
        return any(_rgb_dist2(px, bg_col) <= tol2 for bg_col in bg_colors)

    if not flood:
        for i, px in enumerate(out.pixels):
            if _is_bg(px):
                out.pixels[i] = TRANSPARENT
    else:
        visited = [False] * (w * h)
        q: deque[tuple[int, int]] = deque()
        for x in range(w):
            for y in (0, h - 1):
                idx = y * w + x
                if not visited[idx] and _is_bg(out.pixels[idx]):
                    visited[idx] = True
                    q.append((x, y))
        for y in range(1, h - 1):
            for x in (0, w - 1):
                idx = y * w + x
                if not visited[idx] and _is_bg(out.pixels[idx]):
                    visited[idx] = True
                    q.append((x, y))
        if seeds:
            for sx, sy in seeds:
                if 0 <= sx < w and 0 <= sy < h:
                    idx = sy * w + sx
                    if not visited[idx] and _is_bg(out.pixels[idx]):
                        visited[idx] = True
                        q.append((sx, sy))
        while q:
            cx, cy = q.popleft()
            out.pixels[cy * w + cx] = TRANSPARENT
            for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                if 0 <= nx < w and 0 <= ny < h:
                    nidx = ny * w + nx
                    if not visited[nidx] and _is_bg(out.pixels[nidx]):
                        visited[nidx] = True
                        q.append((nx, ny))

    if erode > 0:
        out = erode_alpha(out, erode)
    return out


def trim_canvas(canvas: Canvas, pad: int = 0) -> Canvas:
    """Trim transparent borders from ``canvas`` with optional ``pad`` pixels."""
    pad = max(0, int(pad))
    bbox = _bbox(canvas)
    if bbox is None:
        return canvas.copy()
    x0, y0, x1, y1 = bbox
    nw = (x1 - x0 + 1) + 2 * pad
    nh = (y1 - y0 + 1) + 2 * pad
    out = Canvas(nw, nh)
    sw = canvas.width
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            out.pixels[(y - y0 + pad) * nw + (x - x0 + pad)] = canvas.pixels[y * sw + x]
    return out


def resize_pixel(
    canvas: Canvas,
    w: int,
    h: int | None = None,
    mode: bool = False,
) -> Canvas:
    """Downscale/resize a Canvas for pixel art (area-average or mode/most-common-color)."""
    sw, sh = canvas.width, canvas.height
    w = max(1, int(w))
    if h is None:
        h = max(1, round(sh * (w / max(1, sw))))
    else:
        h = max(1, int(h))

    out = Canvas(w, h)
    for ty in range(h):
        y0 = int(math.floor(ty * sh / h))
        y1 = min(sh, max(y0 + 1, int(math.ceil((ty + 1) * sh / h))))
        for tx in range(w):
            x0 = int(math.floor(tx * sw / w))
            x1 = min(sw, max(x0 + 1, int(math.ceil((tx + 1) * sw / w))))
            total = (x1 - x0) * (y1 - y0)
            if total <= 0:
                continue
            if mode:
                counts: Counter[RGBA] = Counter()
                opaque = 0
                for sy in range(y0, y1):
                    row_off = sy * sw
                    for sx in range(x0, x1):
                        px = canvas.pixels[row_off + sx]
                        if px[3] >= 128:
                            opaque += 1
                            counts[(px[0], px[1], px[2], 255)] += 1
                if opaque * 2 >= total and counts:
                    out.pixels[ty * w + tx] = counts.most_common(1)[0][0]
            else:
                sr = sg = sb = opaque = 0
                for sy in range(y0, y1):
                    row_off = sy * sw
                    for sx in range(x0, x1):
                        px = canvas.pixels[row_off + sx]
                        if px[3] >= 128:
                            opaque += 1
                            sr += px[0]
                            sg += px[1]
                            sb += px[2]
                if opaque * 2 >= total and opaque > 0:
                    out.pixels[ty * w + tx] = (
                        round(sr / opaque),
                        round(sg / opaque),
                        round(sb / opaque),
                        255,
                    )
    return out


def _median_cut_palette(colors: list[tuple[int, int, int]], n: int) -> list[tuple[int, int, int]]:
    if not colors:
        return []
    unique = list(dict.fromkeys(colors))
    if len(unique) <= n:
        return unique

    boxes: list[list[tuple[int, int, int]]] = [list(colors)]
    while len(boxes) < n:
        best_idx = -1
        best_range = -1
        best_ch = 0
        for idx, box in enumerate(boxes):
            if len(box) <= 1:
                continue
            for ch in range(3):
                vals = [c[ch] for c in box]
                rng = max(vals) - min(vals)
                if rng > best_range:
                    best_range = rng
                    best_idx = idx
                    best_ch = ch
        if best_idx < 0 or best_range <= 0:
            break
        box = boxes.pop(best_idx)
        box.sort(key=lambda c: c[best_ch])
        mid = len(box) // 2
        boxes.append(box[:mid])
        boxes.append(box[mid:])

    palette: list[tuple[int, int, int]] = []
    for box in boxes:
        if not box:
            continue
        r = round(sum(c[0] for c in box) / len(box))
        g = round(sum(c[1] for c in box) / len(box))
        b = round(sum(c[2] for c in box) / len(box))
        palette.append((r, g, b))
    return palette


def quantize_canvas(
    canvas: Canvas,
    n: int = 16,
    palette: Iterable[RGBA | str] | None = None,
    dither: bool = True,
    dither_width: float = 0.40,
) -> tuple[Canvas, list[RGBA]]:
    """Quantize ``canvas`` to ``n`` colors or map to a given ``palette``."""
    w, h = canvas.width, canvas.height
    if palette is not None:
        pal_rgb: list[tuple[int, int, int]] = []
        for c in palette:
            rgba = parse_color(c, {}) if isinstance(c, str) else c
            if rgba[3] > 0:
                pal_rgb.append((rgba[0], rgba[1], rgba[2]))
    else:
        opaque_rgb = [(px[0], px[1], px[2]) for px in canvas.pixels if px[3] >= 128]
        pal_rgb = _median_cut_palette(opaque_rgb, max(1, int(n)))

    if not pal_rgb:
        return canvas.copy(), []

    dw = max(0.0, min(1.0, float(dither_width)))
    use_dither = bool(dither) and dw > 0.0 and len(pal_rgb) > 1
    low = max(0.0, 0.5 - dw * 0.5)
    span = max(1e-6, dw)

    pal_rgba: list[RGBA] = [(r, g, b, 255) for (r, g, b) in pal_rgb]
    out = Canvas(w, h)
    for y in range(h):
        row_off = y * w
        for x in range(w):
            px = canvas.pixels[row_off + x]
            if px[3] < 128:
                continue
            rgb = (px[0], px[1], px[2])
            if not use_dither:
                best = min(range(len(pal_rgb)), key=lambda i: _rgb_dist_weighted2(rgb, pal_rgb[i]))
                out.pixels[row_off + x] = pal_rgba[best]
            else:
                d1 = d2 = 10**18
                i1 = i2 = 0
                for idx, pc in enumerate(pal_rgb):
                    d = _rgb_dist_weighted2(rgb, pc)
                    if d < d1:
                        d2, i2 = d1, i1
                        d1, i1 = d, idx
                    elif d < d2:
                        d2, i2 = d, idx
                s1 = math.sqrt(d1)
                s2 = math.sqrt(d2)
                denom = s1 + s2
                t = (s1 / denom) if denom > 1e-6 else 0.0
                if t > low and bayer_threshold(x, y) < (t - low) / span:
                    out.pixels[row_off + x] = pal_rgba[i2]
                else:
                    out.pixels[row_off + x] = pal_rgba[i1]
    return out, pal_rgba


def smooth_mask(mask: list[list[int]], w: int, h: int, fill: bool = True) -> list[list[int]]:
    """Clean a 0/1 silhouette mask: remove 1px bumps, 1px strips, 2px nubs, and fill 1px holes."""
    m = [row[:] for row in mask]

    def _get(x: int, y: int) -> int:
        if 0 <= x < w and 0 <= y < h:
            return m[y][x]
        return 0

    for _ in range(2):
        remove: list[tuple[int, int]] = []
        for y in range(h):
            for x in range(w):
                if m[y][x] == 0:
                    continue
                u = _get(x, y - 1)
                d = _get(x, y + 1)
                l = _get(x - 1, y)
                r = _get(x + 1, y)
                cnt = u + d + l + r
                if cnt <= 1 or (u == 0 and d == 0) or (l == 0 and r == 0):
                    remove.append((x, y))
        for x, y in remove:
            m[y][x] = 0

        if fill:
            add: list[tuple[int, int]] = []
            for y in range(h):
                for x in range(w):
                    if m[y][x] == 1:
                        continue
                    cnt = _get(x, y - 1) + _get(x, y + 1) + _get(x - 1, y) + _get(x + 1, y)
                    if cnt >= 3:
                        add.append((x, y))
            for x, y in add:
                m[y][x] = 1

    return m


def smooth_edge(canvas: Canvas, fill: bool = True) -> Canvas:
    """Clean sprite silhouette: remove 1px bumps/strips/nubs and fill 1px holes/dents."""
    w, h = canvas.width, canvas.height
    mask = [[1 if canvas.pixels[y * w + x][3] > 0 else 0 for x in range(w)] for y in range(h)]
    cleaned = smooth_mask(mask, w, h, fill=fill)
    out = Canvas(w, h)
    for y in range(h):
        row_off = y * w
        for x in range(w):
            if cleaned[y][x] == 0:
                continue
            if mask[y][x] == 1:
                out.pixels[row_off + x] = canvas.pixels[row_off + x]
            else:
                neighbors = [
                    canvas.pixels[ny * w + nx]
                    for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
                    if 0 <= nx < w and 0 <= ny < h and canvas.pixels[ny * w + nx][3] > 0
                ]
                if neighbors:
                    out.pixels[row_off + x] = Counter(neighbors).most_common(1)[0][0]
    return out


def hue_ramp_from(
    colors: Iterable[RGBA | str],
    n: int = 5,
    shift: float = 60.0,
) -> list[str]:
    """Build a hue-shifted pixel-art ramp of ``n`` hex colors from reference colors."""
    n = max(2, int(n))
    hsls: list[tuple[float, float, float]] = []
    for c in colors:
        rgba = parse_color(c, {}) if isinstance(c, str) else c
        if rgba[3] == 0:
            continue
        h, l, s = colorsys.rgb_to_hls(rgba[0] / 255.0, rgba[1] / 255.0, rgba[2] / 255.0)
        hsls.append((h * 360.0, s, l))
    if not hsls:
        return ["#202030", "#606080", "#a0a0c0"][:n]

    sin_sum = sum(math.sin(math.radians(h)) * max(0.05, s) for h, s, _ in hsls)
    cos_sum = sum(math.cos(math.radians(h)) * max(0.05, s) for h, s, _ in hsls)
    base_hue = math.degrees(math.atan2(sin_sum, cos_sum)) % 360.0
    avg_sat = sum(s for _, s, _ in hsls) / len(hsls)
    l_min = max(0.10, min(l for _, _, l in hsls))
    l_max = min(0.92, max(l for _, _, l in hsls))
    if l_max - l_min < 0.25:
        mid_l = (l_min + l_max) * 0.5
        l_min = max(0.12, mid_l - 0.22)
        l_max = min(0.88, mid_l + 0.22)

    ramp: list[str] = []
    for i in range(n):
        t = i / (n - 1)
        target_h = 230.0 if t < 0.5 else 55.0
        strength = abs(t - 0.5) * 2.0
        diff = ((target_h - base_hue + 540.0) % 360.0) - 180.0
        max_step = min(abs(diff), shift * 0.5) * (1.0 if diff >= 0 else -1.0)
        h_deg = (base_hue + max_step * strength) % 360.0
        sat = max(0.05, min(1.0, avg_sat * (1.0 - 0.22 * strength)))
        light = l_min + (l_max - l_min) * t
        r, g, b = colorsys.hls_to_rgb(h_deg / 360.0, light, sat)
        ramp.append(_rgba_to_hex((round(r * 255), round(g * 255), round(b * 255), 255)))
    return ramp


def _pixelate_single(
    in_path: str | Path,
    out_path: str | Path,
    args,
    pal_rgba: list[RGBA] | None,
) -> tuple[dict[str, Any], list[RGBA]]:
    from . import exporter, filters

    canvas = load_image_canvas(in_path)

    if getattr(args, "crop", None):
        parts = [int(p.strip()) for p in str(args.crop).split(",")]
        if len(parts) != 4:
            raise ValueError("--crop must be 'X,Y,W,H' (4 comma-separated integers)")
        canvas = filters.crop(canvas, parts[0], parts[1], parts[2], parts[3])

    bg_seeds: list[tuple[int, int]] | None = None
    if getattr(args, "bg_seeds", None):
        bg_seeds = []
        for pair in str(args.bg_seeds).split(";"):
            pair = pair.strip()
            if not pair:
                continue
            xs, ys = pair.split(",")
            bg_seeds.append((int(xs.strip()), int(ys.strip())))

    if args.remove_bg or bg_seeds:
        canvas = remove_bg(
            canvas,
            tol=args.bg_tol,
            color=args.bg_color,
            flood=not args.no_flood,
            erode=args.erode,
            seeds=bg_seeds,
        )
    elif args.erode > 0:
        canvas = erode_alpha(canvas, args.erode)

    if args.trim:
        canvas = trim_canvas(canvas, pad=args.pad)

    dither_width = getattr(args, "dither_width", 0.40)

    # If mode=True and colors/palette requested, quantize before mode-resize
    extracted_pal: list[RGBA] = []
    if args.mode and (args.colors or pal_rgba):
        canvas, extracted_pal = quantize_canvas(
            canvas,
            n=args.colors or len(pal_rgba or []) or 16,
            palette=pal_rgba,
            dither=args.dither,
            dither_width=dither_width,
        )

    if args.width or args.height:
        w = args.width or max(1, round(canvas.width * (args.height / max(1, canvas.height))))
        canvas = resize_pixel(canvas, w=w, h=args.height, mode=args.mode)

    if not args.mode and (args.colors or pal_rgba):
        canvas, extracted_pal = quantize_canvas(
            canvas,
            n=args.colors or len(pal_rgba or []) or 16,
            palette=pal_rgba,
            dither=args.dither,
            dither_width=dither_width,
        )

    if args.cleanup:
        canvas = filters.cleanup(
            canvas,
            tol=args.cleanup_tol,
            keep_lone=getattr(args, "keep_lone", False),
        )

    if args.smooth_edge:
        canvas = smooth_edge(canvas)

    if getattr(args, "pixel_perfect", False):
        canvas = filters.pixel_perfect(canvas)

    light_dir = (-1, -1)
    if getattr(args, "light_dir", None):
        parts = [int(p.strip()) for p in str(args.light_dir).split(",")]
        if len(parts) == 2:
            light_dir = (parts[0], parts[1])

    pre_outline_canvas = canvas.copy() if getattr(args, "compare_outlines", None) else None

    if args.rim_light:
        canvas = filters.rim_light(canvas, direction=light_dir)

    if getattr(args, "selout_lit", None) and getattr(args, "selout_shade", None):
        lit_col = parse_color(args.selout_lit, {})
        shade_col = parse_color(args.selout_shade, {})
        canvas = filters.outline(
            canvas,
            shade_col,
            auto_pad=True,
            selout_lit=lit_col,
            selout_shade=shade_col,
            light_dir=light_dir,
        )
    elif args.outline:
        col = parse_color(args.outline, {})
        canvas = filters.outline(
            canvas,
            col,
            selout=args.selout,
            auto_pad=True,
            light_dir=light_dir,
        )

    if pre_outline_canvas is not None and getattr(args, "compare_outlines", None):
        from pixelai.compose import compose_sheet

        base_col = parse_color(args.outline or "#1c1a24", {})
        c_none = pre_outline_canvas
        c_selout = filters.outline(c_none, base_col, selout=True, auto_pad=True, light_dir=light_dir)
        c_rim_selout = filters.outline(
            filters.rim_light(c_none, direction=light_dir),
            base_col,
            selout=True,
            auto_pad=True,
            light_dir=light_dir,
        )
        cmp_sheet = compose_sheet(
            [(c_none, "NONE"), (c_selout, "SELOUT"), (c_rim_selout, "RIM+SELOUT")],
            cols=3,
            scale=max(4, args.scale),
        )
        exporter.export_png(cmp_sheet, args.compare_outlines)

    if args.scale > 1:
        canvas = filters.scale(canvas, args.scale)

    exporter.export_png(canvas, out_path)

    used_colors = list(dict.fromkeys(px for px in canvas.pixels if px[3] > 0))
    pal_used = extracted_pal or used_colors[:32]
    pal_hex = [_rgba_to_hex(c) for c in pal_used]
    report = {
        "ok": True,
        "input": str(in_path),
        "output": str(out_path),
        "width": canvas.width,
        "height": canvas.height,
        "unique_colors": len(used_colors),
        "palette": pal_hex,
        "hue_ramp_5": hue_ramp_from(pal_used, n=5),
    }
    if getattr(args, "compare_outlines", None):
        report["compare_outlines"] = str(args.compare_outlines)
    return report, pal_used


def _cmd_pixelate(args) -> int:
    import json
    from .palettes import get_palette

    pal_rgba: list[RGBA] | None = None
    if getattr(args, "palette_file", None):
        raw_pal = json.loads(Path(args.palette_file).read_text(encoding="utf-8"))
        hex_list = raw_pal.get("palette", raw_pal) if isinstance(raw_pal, dict) else raw_pal
        pal_rgba = [parse_color(c, {}) for c in hex_list]
        pal_rgba = [c for c in pal_rgba if c[3] > 0]
    elif args.palette:
        pal_dict = get_palette(args.palette)
        pal_rgba = [c for c in pal_dict.values() if c[3] > 0]

    inputs: list[str] = args.input if isinstance(args.input, list) else [args.input]
    batch_mode = len(inputs) > 1 or Path(args.output).is_dir()

    if batch_mode:
        out_dir = Path(args.output)
        out_dir.mkdir(parents=True, exist_ok=True)
        reports: list[dict[str, Any]] = []
        shared_pal = pal_rgba
        for idx, src in enumerate(inputs):
            out_file = out_dir / f"{Path(src).stem}.png"
            rep, extracted = _pixelate_single(src, out_file, args, shared_pal)
            reports.append(rep)
            if idx == 0 and shared_pal is None and extracted:
                shared_pal = extracted
        first_pal_hex = reports[0]["palette"] if reports else []
        first_ramp = reports[0]["hue_ramp_5"] if reports else []
        if getattr(args, "save_palette", None):
            out_pal = Path(args.save_palette)
            out_pal.parent.mkdir(parents=True, exist_ok=True)
            out_pal.write_text(
                json.dumps({"palette": first_pal_hex, "hue_ramp_5": first_ramp}, indent=2),
                encoding="utf-8",
            )
        if args.json:
            print(
                json.dumps(
                    {
                        "ok": True,
                        "batch": True,
                        "count": len(reports),
                        "output_dir": str(out_dir),
                        "palette": first_pal_hex,
                        "hue_ramp_5": first_ramp,
                        "items": reports,
                    },
                    indent=2,
                )
            )
        return 0

    report, _extracted = _pixelate_single(inputs[0], args.output, args, pal_rgba)
    if getattr(args, "save_palette", None):
        out_pal = Path(args.save_palette)
        out_pal.parent.mkdir(parents=True, exist_ok=True)
        out_pal.write_text(
            json.dumps({"palette": report["palette"], "hue_ramp_5": report["hue_ramp_5"]}, indent=2),
            encoding="utf-8",
        )
    if args.json:
        print(json.dumps(report, indent=2))
    return 0


def register(sub) -> None:
    """Register the ``pixelate`` CLI subcommand."""
    p = sub.add_parser(
        "pixelate",
        help="Convert a reference image (PNG/JPG/WEBP) into clean pixel art (remove-bg, trim, resize, quantize, smooth-edge, outline).",
    )
    p.add_argument("input", nargs="+", help="Path(s) to source reference image(s). Multiple inputs run in batch mode with a shared palette.")
    p.add_argument("-o", "--output", required=True, help="Output PNG path (or output directory when processing multiple inputs).")
    p.add_argument("--crop", default=None, help="Crop source region 'X,Y,W,H' before processing.")
    p.add_argument("--remove-bg", action="store_true", help="Remove plain/solid background.")
    p.add_argument("--bg-tol", type=float, default=48.0, help="Background color tolerance (default: 48).")
    p.add_argument("--bg-color", default=None, help="Explicit background hex color (auto-detected from borders if omitted).")
    p.add_argument("--bg-seeds", default=None, help="Explicit flood-fill seed coordinates 'x1,y1;x2,y2' to remove interior background holes.")
    p.add_argument("--no-flood", action="store_true", help="Remove matching background color everywhere (including interior holes).")
    p.add_argument("--erode", type=int, default=0, help="Erode outer opaque pixels by N passes to strip halo.")
    p.add_argument("--trim", action="store_true", help="Trim transparent borders.")
    p.add_argument("--pad", type=int, default=0, help="Padding pixels when trimming (default: 0).")
    p.add_argument("--width", type=int, default=None, help="Target pixel-art width.")
    p.add_argument("--height", type=int, default=None, help="Target pixel-art height.")
    p.add_argument("--mode", action="store_true", help="Use most-common-color per cell when resizing (preserves eyes/details).")
    p.add_argument("--colors", type=int, default=None, help="Quantize to N colors using median-cut.")
    p.add_argument("--palette", default=None, help="Map colors to a named palette (e.g. cozy24, sweetie16, endesga32).")
    p.add_argument("--palette-file", default=None, help="Load hex palette from a JSON file (for consistent multi-frame quantization).")
    p.add_argument("--save-palette", default=None, help="Save extracted hex palette to a JSON file for reuse on other frames.")
    p.add_argument("--dither", action="store_true", default=True, help="Enable band-edge Bayer 4x4 dithering (default: on).")
    p.add_argument("--no-dither", dest="dither", action="store_false", help="Disable dithering during quantization.")
    p.add_argument("--dither-width", type=float, default=0.40, help="Band-edge Bayer dither strip width in [0.0..1.0] (0=flat bands, default: 0.40).")
    p.add_argument("--cleanup", action="store_true", help="Remove stray/orphan pixels.")
    p.add_argument("--cleanup-tol", type=float, default=20.0, help="Cleanup color tolerance (default: 20).")
    p.add_argument("--keep-lone", action="store_true", help="Keep isolated single pixels (e.g. floating sparks) during --cleanup.")
    p.add_argument("--smooth-edge", action="store_true", help="Clean silhouette bumps, 1px strips, 2px nubs, and 1px holes.")
    p.add_argument("--pixel-perfect", action="store_true", help="Remove L-shaped double-pixel diagonal jaggies from the silhouette.")
    p.add_argument("--rim-light", action="store_true", help="Apply top-left rim light before outline.")
    p.add_argument("--outline", default=None, help="Add 1px external outline with hex color.")
    p.add_argument("--selout", action="store_true", help="Use selective outline (selout) when --outline is set.")
    p.add_argument("--selout-lit", default=None, help="Light-facing hex color for two-tone directional selective outline.")
    p.add_argument("--selout-shade", default=None, help="Shadow-facing hex color for two-tone directional selective outline.")
    p.add_argument("--light-dir", default="-1,-1", help="Light direction 'dx,dy' for rim-light and directional selout (default: -1,-1).")
    p.add_argument("--compare-outlines", default=None, help="Optional output PNG path for a 3-way NONE | SELOUT | RIM+SELOUT comparison sheet.")
    p.add_argument("--scale", type=int, default=1, help="Integer nearest-neighbor upscale factor (default: 1).")
    p.add_argument("--json", action="store_true", help="Print JSON summary with extracted palette and hue_ramp_5.")
    p.set_defaults(func=_cmd_pixelate)

