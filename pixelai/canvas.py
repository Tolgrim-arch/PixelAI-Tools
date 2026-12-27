"""Core pixel canvas, per-pixel Z-buffer, and deterministic drawing primitives."""

from collections import deque
import math
import random
from pixelai.color import RGBA, TRANSPARENT, bayer2_threshold, bayer_threshold, brighten, darken, dither_band_index
from pixelai.tone_ramp import in_shade
from pixelai.lineart import bezier_samples, line_points, stable_path, stroke_points, thin_corners


class Canvas:
    """2D RGBA pixel grid with optional per-pixel Z-buffer and deterministic primitives."""

    def __init__(self, width: int, height: int, fill: RGBA = TRANSPARENT) -> None:
        if width <= 0 or height <= 0:
            raise ValueError(f"Canvas dimensions must be positive, got {width}x{height}")
        self.width = width
        self.height = height
        self.pixels: list[RGBA] = [fill] * (width * height)
        self.z_buffer: list[float] = [float("-inf")] * (width * height)
        self.no_outline: set[int] = set()
        self.shadow_pixels: set[int] = set()
        self.mark_no_outline: bool = False
        self.mark_shadow: bool = False
        self.clip_to_opaque: bool = False
        self.current_z: float | None = None
        self.last_iso_box: tuple[int, int, int, int, int] | None = None
        self.last_chimney: tuple[int, int] | None = None
        self.clipped_pixels: int = 0
        self.warnings: list[str] = []
        self.attachments: list[dict] = []
        self.hour: str | None = None  # the mood of the spec: it decides where shadows fall and which windows are lit
        self.shaded: set[int] = set()  # painted ground that already lies in a cast shadow
        # pixel index -> (painted color, color the adaptive border should darken)
        self.outline_sources: dict[int, tuple[RGBA, RGBA]] = {}

    def copy(self) -> "Canvas":
        out = Canvas(self.width, self.height)
        out.pixels = self.pixels.copy()
        out.z_buffer = self.z_buffer.copy()
        out.no_outline = self.no_outline.copy()
        out.shadow_pixels = self.shadow_pixels.copy()
        out.mark_no_outline = self.mark_no_outline
        out.mark_shadow = self.mark_shadow
        out.clip_to_opaque = self.clip_to_opaque
        out.current_z = self.current_z
        out.last_iso_box = self.last_iso_box
        out.last_chimney = self.last_chimney
        out.clipped_pixels = self.clipped_pixels
        out.warnings = self.warnings.copy()
        out.hour = self.hour
        out.shaded = self.shaded.copy()
        from copy import deepcopy
        out.attachments = deepcopy(self.attachments)
        out.outline_sources = dict(self.outline_sources)
        return out

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def is_outline_source(self, x: int, y: int) -> bool:
        """Return True if pixel (x, y) is opaque and eligible to cast an external outline."""
        if not self.in_bounds(x, y):
            return False
        idx = y * self.width + x
        return self.pixels[idx][3] > 0 and idx not in self.no_outline

    def touches_border(self) -> bool:
        """Return True if any outline-eligible opaque pixel sits on the outer 1px border."""
        for x in range(self.width):
            if self.is_outline_source(x, 0) or self.is_outline_source(x, self.height - 1):
                return True
        for y in range(self.height):
            if self.is_outline_source(0, y) or self.is_outline_source(self.width - 1, y):
                return True
        return False

    def get_pixel(self, x: int, y: int) -> RGBA:
        if not self.in_bounds(x, y):
            return TRANSPARENT
        return self.pixels[y * self.width + x]

    def is_plain(self) -> bool:
        """Whether a pixel is written as it comes: no depth, no clipping and no shadow being painted."""
        return self.current_z is None and not self.clip_to_opaque and not self.mark_shadow

    def _can_write(self, idx, alpha, z):
        if self.clip_to_opaque and (not self.pixels[idx][3] or idx in self.no_outline):
            return False
        return z is None or not alpha or not z < self.z_buffer[idx]

    def set_pixel(self, x: int, y: int, color: RGBA, z: float | None = None) -> None:
        if self.in_bounds(x, y):
            idx = y * self.width + x
            eff_z = z if z is not None else self.current_z
            if not self._can_write(idx, color[3], eff_z):
                return
            if eff_z is not None and color[3] > 0:
                self.z_buffer[idx] = eff_z
            under = self.pixels[idx]
            if self.mark_shadow and 0 < color[3] < 255 and under[3] == 255:
                # A shadow falls on painted ground: it darkens it and the ground stays what it was.
                self.pixels[idx] = (*(round(u + (c - u) * color[3] / 255) for u, c in zip(under[:3], color)), 255)
                return
            self.pixels[idx] = color
            self.shaded.discard(idx)
            if color[3] == 0:
                self.no_outline.discard(idx)
                self.shadow_pixels.discard(idx)
            else:
                if self.mark_no_outline or self.mark_shadow:
                    self.no_outline.add(idx)
                else:
                    self.no_outline.discard(idx)
                if self.mark_shadow:
                    self.shadow_pixels.add(idx)
                else:
                    self.shadow_pixels.discard(idx)
        elif color[3] > 0 and not self.clip_to_opaque:
            self.clipped_pixels += 1

    def cast_shadow(self, x: int, y: int, loose: RGBA) -> None:
        """Darken one pixel of painted ground, and only once: two shadows on one spot are still one shadow.

        Where nothing is painted yet, the shadow is the translucent color ``loose``.
        """
        if not self.in_bounds(x, y):
            return
        idx = y * self.width + x
        if self.pixels[idx][3] < 255:
            before, self.mark_shadow = self.mark_shadow, True
            self.set_pixel(x, y, loose)
            self.mark_shadow = before
        elif idx not in self.shaded:
            self.pixels[idx] = in_shade(self.pixels[idx])
            self.shaded.add(idx)

    def draw_line(
        self, x0: int, y0: int, x1: int, y1: int, color: RGBA, width: int = 1
    ) -> None:
        """Draw a line using Bresenham's algorithm with optional pixel thickness ``width``."""
        w = max(1, int(width))
        r = (w - 1) / 2.0
        r2 = r * r + 0.25 if w > 1 else 0.0
        span = int(w // 2)
        for x, y in line_points(x0, y0, x1, y1):
            if w == 1:
                self.set_pixel(x, y, color)
            else:
                for oy in range(-span, span + 1):
                    for ox in range(-span, span + 1):
                        if ox * ox + oy * oy <= r2:
                            self.set_pixel(x + ox, y + oy, color)

    def draw_stroke(self, points, color, *, closed=False, keep=(), pixel_perfect=True, stable=False, observe=None):
        """Draw a native one-pixel path, thinning only pixels in this new stroke."""
        if stable:
            points = stable_path(points, closed=closed)
        trace = stroke_points(points, closed=closed)
        def drawable(x, y):
            return self.in_bounds(x, y) and self._can_write(y * self.width + x, color[3], self.current_z)

        def connected(x, y):
            # Keep the original corner guard stricter for unordered Z values.
            return drawable(x, y) and (self.current_z is None or not color[3]
                                       or self.current_z >= self.z_buffer[y * self.width + x])

        if pixel_perfect:
            trace = thin_corners(trace, closed=closed, keep=keep, drawable=connected)
        visible = [] if observe is not None and color[3] else None
        for x, y in trace:
            if visible is not None:
                visible.append((x, y) if drawable(x, y) else None)
            self.set_pixel(x, y, color)
        if observe is not None:
            observe(visible or (), keep, closed, color)

    def draw_rect(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        color: RGBA,
        filled: bool = True,
        bevel: bool = False,
        recessed: bool = False,
    ) -> None:
        """Draw a filled or outlined rectangle with optional lineless bevel or recessed lip."""
        if w <= 0 or h <= 0:
            return
        if filled:
            for py in range(y, y + h):
                for px in range(x, x + w):
                    self.set_pixel(px, py, color)
            if recessed and w >= 2 and h >= 2:
                rec_col = darken(color, 0.72)
                self.draw_line(x, y, x + w - 1, y, rec_col)
                self.draw_line(x, y, x, y + h - 1, rec_col)
            elif bevel and w >= 2 and h >= 2:
                hl_col = brighten(color, 1.15)
                sh_col = darken(color, 0.80)
                self.draw_line(x, y, x + w - 1, y, hl_col)
                self.draw_line(x, y, x, y + h - 1, hl_col)
                if h >= 3:
                    self.draw_line(x, y + h - 1, x + w - 1, y + h - 1, sh_col)
                if w >= 3:
                    self.draw_line(x + w - 1, y + 1, x + w - 1, y + h - 1, sh_col)
        else:
            x2, y2 = x + w - 1, y + h - 1
            self.draw_line(x, y, x2, y, color)
            self.draw_line(x, y2, x2, y2, color)
            self.draw_line(x, y, x, y2, color)
            self.draw_line(x2, y, x2, y2, color)

    def draw_circle(
        self, cx: int, cy: int, r: int, color: RGBA, filled: bool = False
    ) -> None:
        """Draw a pixel-perfect circle using the midpoint algorithm."""
        if r < 0:
            return
        if r == 0:
            self.set_pixel(cx, cy, color)
            return

        x, y, err = r, 0, 1 - r
        while x >= y:
            if filled:
                self.draw_line(cx - x, cy + y, cx + x, cy + y, color)
                self.draw_line(cx - x, cy - y, cx + x, cy - y, color)
                self.draw_line(cx - y, cy + x, cx + y, cy + x, color)
                self.draw_line(cx - y, cy - x, cx + y, cy - x, color)
            else:
                for px, py in (
                    (cx + x, cy + y), (cx - x, cy + y),
                    (cx + x, cy - y), (cx - x, cy - y),
                    (cx + y, cy + x), (cx - y, cy + x),
                    (cx + y, cy - x), (cx - y, cy - x),
                ):
                    self.set_pixel(px, py, color)
            y += 1
            if err < 0:
                err += 2 * y + 1
            else:
                x -= 1
                err += 2 * (y - x) + 1

    def draw_ellipse(
        self, cx: int, cy: int, rx: int, ry: int, color: RGBA, filled: bool = True
    ) -> None:
        """Draw a filled or outlined pixel-art ellipse centered at (cx, cy)."""
        if rx < 0 or ry < 0:
            return
        if rx == 0 and ry == 0:
            self.set_pixel(cx, cy, color)
            return
        if ry == 0:
            self.draw_line(cx - rx, cy, cx + rx, cy, color)
            return
        if rx == 0:
            self.draw_line(cx, cy - ry, cx, cy + ry, color)
            return

        if filled:
            eff_ry = ry + 0.45
            for dy in range(-ry, ry + 1):
                span = int(round(rx * math.sqrt(max(0.0, 1.0 - (dy / eff_ry) ** 2))))
                self.draw_line(cx - span, cy + dy, cx + span, cy + dy, color)
        else:
            steps = max(16, int((rx + ry) * 4))
            prev: tuple[int, int] | None = None
            for i in range(steps + 1):
                theta = (2.0 * math.pi * i) / steps
                px = cx + int(round(rx * math.cos(theta)))
                py = cy + int(round(ry * math.sin(theta)))
                if prev is not None:
                    self.draw_line(prev[0], prev[1], px, py, color)
                prev = (px, py)

    def draw_blob(
        self, cx: int, cy: int, r: float, color: RGBA, softness: float = 0.5
    ) -> None:
        """Draw a soft Bayer-dithered circular blob centered at (cx, cy) with radius r."""
        if r <= 0:
            return
        from pixelai.color import bayer_threshold

        r_int = int(math.ceil(r))
        soft = max(0.05, min(1.0, float(softness)))
        for py in range(cy - r_int, cy + r_int + 1):
            for px in range(cx - r_int, cx + r_int + 1):
                d = math.hypot(px - cx, py - cy) / r
                if d >= 1.0:
                    continue
                if d <= 1.0 - soft:
                    self.set_pixel(px, py, color)
                else:
                    falloff = (1.0 - d) / soft
                    if falloff > bayer_threshold(px, py):
                        self.set_pixel(px, py, color)

    def draw_ring(
        self, cx: int, cy: int, r_outer: float, r_inner: float, color: RGBA
    ) -> None:
        """Draw a hollow pixel-art ring (annulus) between r_inner and r_outer."""
        if r_outer <= 0 or r_outer <= r_inner:
            return
        r_int = int(math.ceil(r_outer))
        ro2 = r_outer * r_outer
        ri2 = max(0.0, r_inner) ** 2
        for py in range(cy - r_int, cy + r_int + 1):
            dy = py - cy
            for px in range(cx - r_int, cx + r_int + 1):
                dx = px - cx
                d2 = dx * dx + dy * dy
                if ri2 <= d2 <= ro2:
                    self.set_pixel(px, py, color)

    def draw_bezier(
        self, points: list[tuple[int, int]], color: RGBA, thickness: int = 1, *, pixel_perfect: bool = False, stable: bool = False, observe=None
    ) -> None:
        """Draw a Bézier curve using de Casteljau subdivision."""
        if len(points) < 2:
            return
        if stable:
            points = stable_path(points)
        samples = bezier_samples(points, bounded=pixel_perfect or stable)
        if pixel_perfect or stable:
            if thickness != 1:
                raise ValueError("Bezier pixel_perfect and stable paths require thickness 1")
            self.draw_stroke(list(samples), color, pixel_perfect=pixel_perfect, observe=observe)
            return
        prev = next(samples)
        for px, py in samples:
            self.draw_line(*prev, px, py, color)
            if thickness > 1:
                self.draw_circle(px, py, thickness // 2, color, filled=True)
            prev = (px, py)

    def draw_polygon(
        self, points: list[tuple[int, int]], color: RGBA, filled: bool = True
    ) -> None:
        """Draw a filled or outlined polygon from a list of (x, y) vertices."""
        n = len(points)
        if n == 0:
            return
        if n == 1:
            self.set_pixel(points[0][0], points[0][1], color)
            return

        if filled and n >= 3:
            min_y = max(0, min(p[1] for p in points))
            max_y = min(self.height - 1, max(p[1] for p in points))
            for y in range(min_y, max_y + 1):
                xs: list[float] = []
                for i in range(n):
                    x0, y0 = points[i]
                    x1, y1 = points[(i + 1) % n]
                    if y0 == y1:
                        continue
                    if min(y0, y1) <= y < max(y0, y1):
                        x_int = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
                        xs.append(x_int)
                xs.sort()
                for i in range(0, len(xs) - 1, 2):
                    # Half-to-even rounding changes fill coverage after odd-pixel
                    # translations. A fixed half-up rule preserves raster shape.
                    self.draw_line(math.floor(xs[i] + .5), y, math.floor(xs[i + 1] + .5), y, color)

        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            self.draw_line(x0, y0, x1, y1, color)

    def flood_fill(self, x: int, y: int, color: RGBA) -> None:
        """4-way flood fill starting at (x, y)."""
        if not self.in_bounds(x, y):
            return
        target = self.get_pixel(x, y)
        if target == color:
            return
        queue = deque([(x, y)])
        while queue:
            px, py = queue.popleft()
            if not self.in_bounds(px, py) or self.get_pixel(px, py) != target:
                continue
            self.set_pixel(px, py, color)
            queue.extend(((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)))

    def mirror_x(self) -> None:
        """Mirror left half onto right half."""
        half = self.width // 2
        for y in range(self.height):
            for x in range(half):
                c = self.get_pixel(x, y)
                if c[3] > 0:
                    self.set_pixel(self.width - 1 - x, y, c)

    def mirror_y(self) -> None:
        """Mirror top half onto bottom half."""
        half = self.height // 2
        for y in range(half):
            for x in range(self.width):
                c = self.get_pixel(x, y)
                if c[3] > 0:
                    self.set_pixel(x, self.height - 1 - y, c)

    def draw_grid(
        self, x: int, y: int, rows: list[str], color_map: dict[str, RGBA]
    ) -> None:
        """Draw pixels from an ASCII grid; '.' and ' ' are skipped (transparent)."""
        for dy, row in enumerate(rows):
            for dx, ch in enumerate(row):
                if ch in (".", " "):
                    continue
                if ch not in color_map:
                    raise ValueError(f"Grid symbol {ch!r} not found in palette/colors")
                self.set_pixel(x + dx, y + dy, color_map[ch])

    def draw_dither_rect(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        color_a: RGBA,
        color_b: RGBA,
        mode: str = "checker",
        ratio: float = 0.5,
    ) -> None:
        """Fill a rectangle with a checkerboard or a canvas-anchored Bayer pattern."""
        if w <= 0 or h <= 0:
            return
        modes = {"bayer": bayer_threshold, "bayer4": bayer_threshold, "bayer_4x4": bayer_threshold,
                 "bayer2": bayer2_threshold, "bayer2x2": bayer2_threshold, "bayer_2x2": bayer2_threshold}
        threshold = modes.get(mode.lower())
        t = max(0.0, min(1.0, float(ratio)))
        for py in range(y, y + h):
            for px in range(x, x + w):
                if threshold is not None:
                    col = color_b if threshold(px, py) < t else color_a
                else:
                    col = color_a if (px + py) % 2 == 0 else color_b
                self.set_pixel(px, py, col)

    def draw_band_gradient(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        ramp: list[RGBA],
        direction: str = "vertical",
        strip: float = 1.0 / 3.0,
    ) -> None:
        """Fill a rectangle with flat color bands and Bayer 4x4 dithering only at band transitions."""
        if w <= 0 or h <= 0 or not ramp:
            return
        n = len(ramp)
        mode = direction.lower()
        cx = x + (w - 1) * 0.5
        cy = y + (h - 1) * 0.5
        max_r = max(1.0, math.hypot(w * 0.5, h * 0.5))
        for py in range(y, y + h):
            for px in range(x, x + w):
                if mode == "horizontal":
                    v = (px - x) / max(1, w - 1)
                elif mode == "diagonal":
                    v = ((px - x) / max(1, w - 1) + (py - y) / max(1, h - 1)) * 0.5
                elif mode == "radial":
                    v = 1.0 - min(1.0, math.hypot(px - cx, py - cy) / max_r)
                else:
                    v = (py - y) / max(1, h - 1)
                idx = dither_band_index(v, n, px, py, strip=strip)
                self.set_pixel(px, py, ramp[idx])

    def draw_bitmap_text(
        self, x: int, y: int, text: str, color: RGBA, scale: int = 1
    ) -> int:
        """Render crisp 3x5 pixel bitmap text and return total advance width in pixels."""
        s = max(1, int(scale))
        cx = x
        for ch in str(text).upper():
            glyph = BITMAP_FONT_3X5.get(ch)
            if glyph:
                for row in range(5):
                    for col in range(3):
                        if glyph[row * 3 + col] == "1":
                            self.draw_rect(cx + col * s, y + row * s, s, s, color, filled=True)
            cx += 4 * s
        return cx - x

    def blit(
        self,
        other: "Canvas",
        x: int,
        y: int,
        flip_x: bool = False,
        flip_y: bool = False,
        remap: dict[RGBA, RGBA] | None = None,
        angle: float = 0.0,
        pivot: tuple[float, float] | None = None,
        *,
        wrap: str | None = None,
    ) -> None:
        """Stamp another Canvas with optional flip, remap, rotation, or grid-axis wrapping."""
        if wrap is not None:
            if wrap not in ("x", "y", "xy"):
                raise ValueError("stamp.wrap must be 'x', 'y', or 'xy'")
            if abs(angle) >= 1e-6:
                raise ValueError("stamp.wrap requires an unrotated stamp; rotate the motif in its definition")
            if (("x" in wrap and other.width > self.width) or
                    ("y" in wrap and other.height > self.height)):
                raise ValueError("A wrapped stamp cannot exceed the canvas on a wrapped axis")
        wrap_x = wrap in ("x", "xy")
        wrap_y = wrap in ("y", "xy")
        if abs(angle) < 1e-6:
            prev_no, prev_sh = self.mark_no_outline, self.mark_shadow
            for sy in range(other.height):
                for sx in range(other.width):
                    src_x = (other.width - 1 - sx) if flip_x else sx
                    src_y = (other.height - 1 - sy) if flip_y else sy
                    c = other.get_pixel(src_x, src_y)
                    if c[3] == 0:
                        continue
                    if remap and c in remap:
                        c = remap[c]
                    src_idx = src_y * other.width + src_x
                    self.mark_no_outline = prev_no or (src_idx in other.no_outline)
                    self.mark_shadow = prev_sh or (src_idx in other.shadow_pixels)
                    dx = (x + sx) % self.width if wrap_x else x + sx
                    dy = (y + sy) % self.height if wrap_y else y + sy
                    self.set_pixel(dx, dy, c)
            self.mark_no_outline, self.mark_shadow = prev_no, prev_sh
            return

        px, py = pivot if pivot is not None else ((other.width - 1) / 2.0, (other.height - 1) / 2.0)
        rad = math.radians(angle)
        cos_a, sin_a = math.cos(rad), math.sin(rad)
        radius = int(math.ceil(math.hypot(other.width, other.height)))
        cx_dst, cy_dst = x + px, y + py

        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                sx_f = px + dx * cos_a + dy * sin_a
                sy_f = py - dx * sin_a + dy * cos_a
                sx, sy = int(round(sx_f)), int(round(sy_f))
                if not other.in_bounds(sx, sy):
                    continue
                src_x = (other.width - 1 - sx) if flip_x else sx
                src_y = (other.height - 1 - sy) if flip_y else sy
                c = other.get_pixel(src_x, src_y)
                if c[3] == 0:
                    continue
                if remap and c in remap:
                    c = remap[c]
                self.set_pixel(int(round(cx_dst + dx)), int(round(cy_dst + dy)), c)

    def scatter(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        color: RGBA,
        density: float = 0.15,
        seed: int = 42,
        target_color: RGBA | None = None,
        pattern: str = "noise",
    ) -> None:
        """Apply a deterministic procedural texture within (x, y, w, h)."""
        from pixelai.materials import PATTERNS, material_accent

        if pattern not in PATTERNS | {"noise", "brick", "shingle", "cobble", "wood", "grass"}:
            raise ValueError(f"Unknown material pattern: {pattern!r}")
        if not 0 <= density <= 1:
            raise ValueError("scatter density must be between 0 and 1")
        rng = random.Random(seed)
        for py in range(y, y + h):
            for px in range(x, x + w):
                if not self.in_bounds(px, py):
                    continue
                if target_color is not None and self.get_pixel(px, py) != target_color:
                    continue
                if pattern in PATTERNS:
                    if material_accent(pattern, px - x, py - y, seed, density):
                        self.set_pixel(px, py, color)
                elif pattern == "brick":
                    row = (py - y) // 3
                    offset = 3 if row % 2 == 1 else 0
                    col = (px - x + offset) // 6
                    cell_hash = ((row * 73856093) ^ (col * 19349663) ^ seed) & 0xFFFF
                    if density >= 1.0 or (cell_hash / 65535.0) <= density:
                        is_h_mortar = (py - y) % 3 == 2 and (px - x + offset) % 6 != 0
                        is_v_mortar = (px - x + offset) % 6 == 0 and (py - y) % 3 != 2
                        if is_h_mortar or is_v_mortar:
                            self.set_pixel(px, py, color)
                elif pattern == "shingle":
                    row = (py - y) // 4
                    offset = 3 if row % 2 == 1 else 0
                    col = (px - x + offset) // 6
                    tx = (px - x + offset) % 6
                    ty = (py - y) % 4
                    cell_hash = ((row * 83492791) ^ (col * 2971215073) ^ seed) & 0xFFFF
                    if density >= 1.0 or (cell_hash / 65535.0) <= min(1.0, density * 1.8):
                        if (ty == 3 and 1 <= tx <= 4) or (ty == 2 and tx in (0, 5)):
                            self.set_pixel(px, py, color)
                elif pattern == "cobble":
                    row = (py - y) // 4
                    offset = 4 if row % 2 == 1 else 0
                    col = (px - x + offset) // 8
                    tx = (px - x + offset) % 8
                    ty = (py - y) % 4
                    cell_hash = ((row * 49979693) ^ (col * 86028121) ^ seed) & 0xFFFF
                    if density >= 1.0 or (cell_hash / 65535.0) <= density:
                        if (ty == 3 and 2 <= tx <= 6) or (ty in (1, 2) and tx == 1):
                            self.set_pixel(px, py, color)
                elif pattern == "wood":
                    if rng.random() < density and ((px - x) % 3 == 0 or (py - y + (px - x) * 2) % 7 == 0):
                        self.set_pixel(px, py, color)
                elif pattern == "grass":
                    if rng.random() < density:
                        self.set_pixel(px, py, color)
                        if (
                            py - 1 >= y
                            and (target_color is None or self.get_pixel(px, py - 1) == target_color)
                        ):
                            self.set_pixel(px, py - 1, color)
                else:
                    if rng.random() < density:
                        self.set_pixel(px, py, color)

    def draw_particles(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        count: int,
        color: RGBA,
        frame: int = 0,
        total_frames: int = 4,
        mode: str = "smoke",
        size: int = 1,
        seed: int = 42,
    ) -> None:
        """Render a deterministic looping particle system (smoke, leaves, rain, sparks)."""
        if w <= 0 or h <= 0 or count <= 0:
            return
        rng = random.Random(seed)
        phase = (frame % max(1, total_frames)) / max(1, total_frames)

        for i in range(count):
            base_x = rng.random()
            base_y = rng.random()
            p_phase = (base_y + phase) % 1.0

            if mode == "smoke":
                # Rises upward and drifts sideways in a sine wave
                py = y + int((1.0 - p_phase) * (h - 1))
                sway = math.sin((p_phase + i * 0.3) * math.pi * 2.0) * (w * 0.25)
                px = x + int(w * 0.5 + sway)
                r = max(1, int(size + p_phase * 1.5))
                self.draw_circle(px, py, r - 1, color, filled=True)
            elif mode == "leaves":
                # Drifts down and right with flutter
                py = y + int(p_phase * (h - 1))
                sway = math.sin((p_phase + i * 0.5) * math.pi * 2.0) * 3.0
                px = x + int(((base_x * w) + p_phase * (w * 0.4) + sway) % w)
                self.draw_rect(px, py, size, size, color)
            elif mode == "rain":
                py = y + int(p_phase * (h - 1))
                px = x + int((base_x * w) % w)
                self.draw_line(px, py, px - 1, py + max(1, size), color)
            else:  # "sparks"
                angle = base_x * math.pi * 2.0
                dist = p_phase * min(w, h) * 0.5
                px = x + w // 2 + int(math.cos(angle) * dist)
                py = y + h // 2 + int(math.sin(angle) * dist)
                self.draw_rect(px, py, size, size, color)


BITMAP_FONT_3X5: dict[str, str] = {
    "A": "010101111101101", "B": "110101110101110", "C": "011100100100011",
    "D": "110101101101110", "E": "111100110100111", "F": "111100110100100",
    "G": "011100101101011", "H": "101101111101101", "I": "111010010010111",
    "J": "001001001101010", "K": "101101110101101", "L": "100100100100111",
    "M": "101111111101101", "N": "110101101101101", "O": "010101101101010",
    "P": "110101110100100", "Q": "010101101110011", "R": "110101110101101",
    "S": "011100010001110", "T": "111010010010010", "U": "101101101101111",
    "V": "101101101101010", "W": "101101111111101", "X": "101101010101101",
    "Y": "101101010010010", "Z": "111001010100111", "0": "111101101101111",
    "1": "010110010010111", "2": "110001010100111", "3": "110001010001110",
    "4": "101101111001001", "5": "111100110001110", "6": "011100111101111",
    "7": "111001010010010", "8": "111101111101111", "9": "111101111001110",
    "-": "000000111000000", ".": "000000000000010", ":": "000010000010000",
    "/": "001001010100100", "+": "000010111010000", "(": "010100100100010",
    ")": "010001001001010", "#": "101111101111101", "_": "000000000000111",
}


def bitmap_text_width(text: str, scale: int = 1) -> int:
    """Return pixel width of `text` rendered with BITMAP_FONT_3X5 at `scale`."""
    s = max(1, int(scale))
    n = len(str(text))
    return max(0, n * 4 - 1) * s


class WrapCanvas(Canvas):
    """Canvas variant whose horizontal coordinates wrap modulo ``width``.

    Ideal for painting seamless panoramic skies, parallax terrain layers,
    clouds, and tiling horizontal strips without clipping at the left/right edges.
    """

    def get_pixel(self, x: int, y: int) -> RGBA:
        if self.width <= 0 or y < 0 or y >= self.height:
            return TRANSPARENT
        return super().get_pixel(x % self.width, y)

    def set_pixel(self, x: int, y: int, color: RGBA, z: float | None = None) -> None:
        if self.width <= 0:
            return
        if 0 <= y < self.height:
            super().set_pixel(x % self.width, y, color, z=z)
        elif color[3] > 0 and not self.clip_to_opaque:
            self.clipped_pixels += 1


