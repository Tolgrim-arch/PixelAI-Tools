"""Volumetric voxel carving and slice-strip engine for PixelAI-Tools.

Provides pure-Python + Pillow primitives for:
- 3D VoxelVolume sculpting (boxes, rounded prisms, cylinders, spheres,
  engraving, 3-axis outer corner beveling, material and emissive channels).
- 4-view orthographic sheet extraction (background removal, connected-component
  segmentation, outline stripping, proportion-based or reading-order matching).
- Visual-hull carving from 4 orthographic views (top, side, front, back) with
  shared palette quantization, optional elliptical slice rounding, and shading.
- Slice-strip export (albedo strip, smoothed 3D normal-map strip, and emissive
  accent mask strip).
- Deterministic 4-view orthographic sheet generation for common asset presets.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw

RGBA = Tuple[int, int, int, int]

MAT_MATTE = 0
MAT_SATIN = 1
MAT_CHROME = 2
MAT_GLASS = 3

MATERIAL_NAMES = {
    MAT_MATTE: "matte",
    MAT_SATIN: "satin",
    MAT_CHROME: "chrome",
    MAT_GLASS: "glass",
}

MATERIAL_LUT = {
    MAT_MATTE: (0, 235, 0),
    MAT_SATIN: (85, 120, 170),
    MAT_CHROME: (170, 24, 255),
    MAT_GLASS: (255, 16, 40),
}


def _clamp_u8(val: float) -> int:
    if val <= 0:
        return 0
    if val >= 255:
        return 255
    return int(round(val))


def _shade_rgba(color: RGBA, factor: float) -> RGBA:
    r, g, b, a = color
    if a == 0:
        return (0, 0, 0, 0)
    return (
        _clamp_u8(r * factor),
        _clamp_u8(g * factor),
        _clamp_u8(b * factor),
        a,
    )


def _is_luminous_accent(color: RGBA) -> bool:
    """Detect bright, saturated accent colors suitable for emissive masks."""
    r, g, b, a = color
    if a < 128:
        return False
    mx = max(r, g, b)
    mn = min(r, g, b)
    if mx < 210:
        return False
    sat = (mx - mn) / float(mx) if mx > 0 else 0.0
    # Warm/cool bright accents (headlights, lamps, neon, screens) or near-white glow
    return sat >= 0.45 or (mx >= 245 and mn >= 225)


class VoxelVolume:
    """3D voxel grid storing RGBA albedo, material ID, and emissive flags.

    Coordinate convention:
    - x in [0, width): left -> right
    - y in [0, depth): back -> front (top-view vertical axis, nose pointing down)
    - z in [0, height): bottom (ground, z=0) -> top (roof, z=height-1)
    """

    def __init__(self, width: int, depth: int, height: int) -> None:
        if width <= 0 or depth <= 0 or height <= 0:
            raise ValueError("VoxelVolume dimensions must be positive integers.")
        self.width = int(width)
        self.depth = int(depth)
        self.height = int(height)
        total = self.width * self.depth * self.height
        self._colors: List[Optional[RGBA]] = [None] * total
        self._materials: bytearray = bytearray(total)
        self._emissive: bytearray = bytearray(total)

    def _idx(self, x: int, y: int, z: int) -> int:
        return (z * self.depth + y) * self.width + x

    def in_bounds(self, x: int, y: int, z: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.depth and 0 <= z < self.height

    def get(self, x: int, y: int, z: int) -> Optional[RGBA]:
        if not self.in_bounds(x, y, z):
            return None
        return self._colors[self._idx(x, y, z)]

    def set(
        self,
        x: int,
        y: int,
        z: int,
        color: Optional[RGBA],
        material: int = MAT_MATTE,
        emissive: bool = False,
    ) -> None:
        if not self.in_bounds(x, y, z):
            return
        idx = self._idx(x, y, z)
        if color is None or color[3] == 0:
            self._colors[idx] = None
            self._materials[idx] = MAT_MATTE
            self._emissive[idx] = 0
        else:
            self._colors[idx] = (int(color[0]), int(color[1]), int(color[2]), int(color[3]))
            self._materials[idx] = int(material) & 0xFF
            self._emissive[idx] = 1 if emissive else 0

    def is_solid(self, x: int, y: int, z: int) -> bool:
        if not self.in_bounds(x, y, z):
            return False
        return self._colors[self._idx(x, y, z)] is not None

    def solid_count(self) -> int:
        return sum(1 for c in self._colors if c is not None)

    def fill_box(
        self,
        x0: int,
        y0: int,
        z0: int,
        x1: int,
        y1: int,
        z1: int,
        color: Optional[RGBA],
        material: int = MAT_MATTE,
        emissive: bool = False,
    ) -> None:
        """Fill an axis-aligned box [x0, x1) x [y0, y1) x [z0, z1)."""
        for z in range(max(0, z0), min(self.height, z1)):
            for y in range(max(0, y0), min(self.depth, y1)):
                for x in range(max(0, x0), min(self.width, x1)):
                    self.set(x, y, z, color, material=material, emissive=emissive)

    def rrect_prism(
        self,
        x0: int,
        y0: int,
        z0: int,
        x1: int,
        y1: int,
        z1: int,
        radius: float,
        color: RGBA,
        material: int = MAT_MATTE,
        emissive: bool = False,
    ) -> None:
        """Fill a vertical prism with rounded XY corners."""
        r = max(0.0, float(radius))
        for z in range(max(0, z0), min(self.height, z1)):
            for y in range(max(0, y0), min(self.depth, y1)):
                for x in range(max(0, x0), min(self.width, x1)):
                    dx = 0.0
                    dy = 0.0
                    if x < x0 + r:
                        dx = (x0 + r) - x
                    elif x > x1 - 1 - r:
                        dx = x - (x1 - 1 - r)
                    if y < y0 + r:
                        dy = (y0 + r) - y
                    elif y > y1 - 1 - r:
                        dy = y - (y1 - 1 - r)
                    if dx * dx + dy * dy <= r * r + 1e-6:
                        self.set(x, y, z, color, material=material, emissive=emissive)

    def cylinder(
        self,
        cx: float,
        cy: float,
        z0: int,
        z1: int,
        rx: float,
        ry: Optional[float],
        color: RGBA,
        material: int = MAT_MATTE,
        emissive: bool = False,
    ) -> None:
        """Fill a vertical elliptical cylinder."""
        ry_val = rx if ry is None else ry
        if rx <= 0 or ry_val <= 0:
            return
        for z in range(max(0, z0), min(self.height, z1)):
            for y in range(self.depth):
                ny = (y - cy) / ry_val
                for x in range(self.width):
                    nx = (x - cx) / rx
                    if nx * nx + ny * ny <= 1.0:
                        self.set(x, y, z, color, material=material, emissive=emissive)

    def sphere(
        self,
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        color: RGBA,
        material: int = MAT_MATTE,
        emissive: bool = False,
    ) -> None:
        """Fill an ellipsoid centered at (cx, cy, cz)."""
        if rx <= 0 or ry <= 0 or rz <= 0:
            return
        for z in range(self.height):
            nz = (z - cz) / rz
            for y in range(self.depth):
                ny = (y - cy) / ry
                for x in range(self.width):
                    nx = (x - cx) / rx
                    if nx * nx + ny * ny + nz * nz <= 1.0:
                        self.set(x, y, z, color, material=material, emissive=emissive)

    def sphere_compensated(
        self,
        cx: float,
        cy: float,
        cz: float,
        r_xy: float,
        color: RGBA,
        squash: float = 0.5,
        spacing: float = 1.0,
        material: int = MAT_MATTE,
        emissive: bool = False,
    ) -> float:
        """Fill a sphere whose Z radius is compensated for pitch squash and slice spacing.

        Uses the projection factor ``r_z = r_xy * sqrt(1 - squash^2) / spacing`` so
        spheres/domes read as circular rather than vertically stretched eggs.
        Returns the computed ``r_z``.
        """
        sq = max(0.05, min(0.99, float(squash)))
        sp = max(0.1, float(spacing))
        r_z = max(1.0, float(r_xy) * math.sqrt(max(0.01, 1.0 - sq * sq)) / sp)
        self.sphere(cx, cy, cz, r_xy, r_xy, r_z, color, material=material, emissive=emissive)
        return r_z

    @classmethod
    def from_slice_strip(cls, strip: Image.Image, slice_count: int) -> "VoxelVolume":
        """Reconstruct a VoxelVolume from a horizontal slice-strip RGBA image."""
        if slice_count <= 0:
            raise ValueError("slice_count must be positive.")
        rgba = strip.convert("RGBA")
        if rgba.width % slice_count != 0:
            raise ValueError(
                f"Slice strip width ({rgba.width}) is not divisible by slice_count ({slice_count})."
            )
        sw = rgba.width // slice_count
        sd = rgba.height
        vol = cls(sw, sd, slice_count)
        px = rgba.load()
        for z in range(slice_count):
            x_off = z * sw
            for y in range(sd):
                for x in range(sw):
                    r, g, b, a = px[x_off + x, y]
                    if a >= 128:
                        vol.set(x, y, z, (r, g, b, a))
        return vol


    def engrave(self, x0: int, y0: int, z0: int, x1: int, y1: int, z1: int) -> None:
        """Carve out (clear) a rectangular recess for vents, seams, or windows."""
        self.fill_box(x0, y0, z0, x1, y1, z1, None)

    def bevel_edges(self, passes: int = 1) -> int:
        """Chamfer harsh 3-axis outer box corners without eroding flat walls or thin fins.

        A voxel is removed only when it is exposed on all three orthogonal axes
        (at least one empty neighbor along X, Y, and Z) and has solid interior support
        on the opposite sides, preserving thin 1-2px antennas/fins.
        """
        removed_total = 0
        for _ in range(max(0, int(passes))):
            to_remove: List[Tuple[int, int, int]] = []
            for z in range(self.height):
                for y in range(self.depth):
                    for x in range(self.width):
                        if not self.is_solid(x, y, z):
                            continue
                        xm = self.is_solid(x - 1, y, z)
                        xp = self.is_solid(x + 1, y, z)
                        ym = self.is_solid(x, y - 1, z)
                        yp = self.is_solid(x, y + 1, z)
                        zm = self.is_solid(x, y, z - 1)
                        zp = self.is_solid(x, y, z + 1)
                        # Exposed on one side and supported on the opposite side on all 3 axes
                        if (xm ^ xp) and (ym ^ yp) and (zm ^ zp):
                            to_remove.append((x, y, z))
            for x, y, z in to_remove:
                self.set(x, y, z, None)
            removed_total += len(to_remove)
            if not to_remove:
                break
        return removed_total

    def to_slice_strip(self) -> Image.Image:
        """Export a horizontal PNG slice strip (z=0 on left -> z=height-1 on right)."""
        strip = Image.new("RGBA", (self.width * self.height, self.depth), (0, 0, 0, 0))
        px = strip.load()
        for z in range(self.height):
            x_off = z * self.width
            for y in range(self.depth):
                for x in range(self.width):
                    col = self._colors[self._idx(x, y, z)]
                    if col is not None:
                        px[x_off + x, y] = col
        return strip

    def compute_normal_strip(self) -> Image.Image:
        """Compute smoothed 3D surface normals packed as an RGB tangent-space slice strip."""
        strip = Image.new("RGBA", (self.width * self.height, self.depth), (0, 0, 0, 0))
        px = strip.load()
        for z in range(self.height):
            x_off = z * self.width
            for y in range(self.depth):
                for x in range(self.width):
                    if not self.is_solid(x, y, z):
                        continue
                    # Smoothed 3x3x3 occupancy gradient pointing outward
                    gx = 0.0
                    gy = 0.0
                    gz = 0.0
                    for dz in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            for dx in (-1, 0, 1):
                                if dx == 0 and dy == 0 and dz == 0:
                                    continue
                                if not self.is_solid(x + dx, y + dy, z + dz):
                                    w = 1.0 / math.sqrt(dx * dx + dy * dy + dz * dz)
                                    gx += dx * w
                                    gy += dy * w
                                    gz += dz * w
                    mag = math.sqrt(gx * gx + gy * gy + gz * gz)
                    if mag < 1e-6:
                        nx, ny, nz = 0.0, 0.0, 1.0
                    else:
                        nx, ny, nz = gx / mag, gy / mag, gz / mag
                    r = _clamp_u8((nx * 0.5 + 0.5) * 255.0)
                    g = _clamp_u8((ny * 0.5 + 0.5) * 255.0)
                    b = _clamp_u8((nz * 0.5 + 0.5) * 255.0)
                    px[x_off + x, y] = (r, g, b, 255)
        return strip

    def compute_emissive_strip(self, auto_detect: bool = True) -> Image.Image:
        """Export an emissive accent mask slice strip (explicit flags + optional auto-detect)."""
        strip = Image.new("RGBA", (self.width * self.height, self.depth), (0, 0, 0, 0))
        px = strip.load()
        for z in range(self.height):
            x_off = z * self.width
            for y in range(self.depth):
                for x in range(self.width):
                    idx = self._idx(x, y, z)
                    col = self._colors[idx]
                    if col is None:
                        continue
                    if self._emissive[idx] or (auto_detect and _is_luminous_accent(col)):
                        px[x_off + x, y] = col
        return strip

    def compute_material_strip(self) -> Image.Image:
        """Export a PBR material slice strip (R=id*85, G=roughness, B=metallic, A=255)."""
        strip = Image.new("RGBA", (self.width * self.height, self.depth), (0, 0, 0, 0))
        px = strip.load()
        for z in range(self.height):
            x_off = z * self.width
            for y in range(self.depth):
                for x in range(self.width):
                    idx = self._idx(x, y, z)
                    if self._colors[idx] is None:
                        continue
                    mat_id = self._materials[idx] & 3
                    r, g, b = MATERIAL_LUT.get(mat_id, MATERIAL_LUT[MAT_MATTE])
                    px[x_off + x, y] = (r, g, b, 255)
        return strip

    def tube(
        self,
        p0: Tuple[float, float, float],
        p1: Tuple[float, float, float],
        radius: float,
        color: RGBA,
        material: int = MAT_MATTE,
        emissive: bool = False,
    ) -> None:
        """Rasterize a 3D capsule/rod between p0 and p1 with given radius."""
        x0, y0, z0 = p0
        x1, y1, z1 = p1
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        seg_len_sq = dx * dx + dy * dy + dz * dz
        r_sq = radius * radius
        xa = max(0, int(math.floor(min(x0, x1) - radius)))
        xb = min(self.width - 1, int(math.ceil(max(x0, x1) + radius)))
        ya = max(0, int(math.floor(min(y0, y1) - radius)))
        yb = min(self.depth - 1, int(math.ceil(max(y0, y1) + radius)))
        za = max(0, int(math.floor(min(z0, z1) - radius)))
        zb = min(self.height - 1, int(math.ceil(max(z0, z1) + radius)))
        for z in range(za, zb + 1):
            for y in range(ya, yb + 1):
                for x in range(xa, xb + 1):
                    if seg_len_sq <= 1e-9:
                        px, py, pz = x0, y0, z0
                    else:
                        t = ((x - x0) * dx + (y - y0) * dy + (z - z0) * dz) / seg_len_sq
                        t = max(0.0, min(1.0, t))
                        px, py, pz = x0 + t * dx, y0 + t * dy, z0 + t * dz
                    dist_sq = (x - px) ** 2 + (y - py) ** 2 + (z - pz) ** 2
                    if dist_sq <= r_sq:
                        self.set(x, y, z, color, material=material, emissive=emissive)

    def shade_surface(
        self,
        warm_top: float = 1.12,
        cool_shadow: float = 0.78,
        z_ao_min: float = 0.86,
    ) -> None:
        """Apply directional warm-top / cool-shadow shading and Z-height AO to non-emissive voxels."""
        inv_h = 1.0 / max(1, self.height - 1)
        for z in range(self.height):
            z_ao = z_ao_min + (1.0 - z_ao_min) * (z * inv_h)
            for y in range(self.depth):
                for x in range(self.width):
                    idx = self._idx(x, y, z)
                    col = self._colors[idx]
                    if col is None or self._emissive[idx]:
                        continue
                    top_exposed = not self.is_solid(x, y, z + 1)
                    if top_exposed:
                        r = _clamp_u8(col[0] * warm_top * z_ao)
                        g = _clamp_u8(col[1] * (warm_top * 0.99) * z_ao)
                        b = _clamp_u8(col[2] * (warm_top * 0.96) * z_ao)
                    else:
                        r = _clamp_u8(col[0] * (cool_shadow * 0.97) * z_ao)
                        g = _clamp_u8(col[1] * (cool_shadow * 0.99) * z_ao)
                        b = _clamp_u8(col[2] * (cool_shadow * 1.04) * z_ao)
                    self._colors[idx] = (r, g, b, col[3])

    def foliage_tuft(
        self,
        cx: float,
        cy: float,
        cz: float,
        rx: float,
        ry: float,
        rz: float,
        base_color: RGBA,
        highlight_color: Optional[RGBA] = None,
        shadow_color: Optional[RGBA] = None,
        seed: int = 0,
        material: int = MAT_MATTE,
    ) -> None:
        """Sculpt an organic foliage/moss/canopy clump with deterministic lobe modulation."""
        if rx <= 0 or ry <= 0 or rz <= 0:
            return
        hi = highlight_color or (
            _clamp_u8(base_color[0] * 1.18 + 8),
            _clamp_u8(base_color[1] * 1.14 + 6),
            _clamp_u8(base_color[2] * 0.96),
            base_color[3],
        )
        sh = shadow_color or (
            _clamp_u8(base_color[0] * 0.72),
            _clamp_u8(base_color[1] * 0.78),
            _clamp_u8(base_color[2] * 0.88 + 6),
            base_color[3],
        )
        xa = max(0, int(math.floor(cx - rx - 1)))
        xb = min(self.width - 1, int(math.ceil(cx + rx + 1)))
        ya = max(0, int(math.floor(cy - ry - 1)))
        yb = min(self.depth - 1, int(math.ceil(cy + ry + 1)))
        za = max(0, int(math.floor(cz - rz - 1)))
        zb = min(self.height - 1, int(math.ceil(cz + rz + 1)))
        phase = seed * 1.6180339
        for z in range(za, zb + 1):
            nz = (z - cz) / rz
            for y in range(ya, yb + 1):
                ny = (y - cy) / ry
                for x in range(xa, xb + 1):
                    nx = (x - cx) / rx
                    d2 = nx * nx + ny * ny + nz * nz
                    lobe = (
                        0.18 * math.sin(nx * 3.1 + phase) * math.cos(ny * 2.7 - phase * 0.5)
                        + 0.14 * math.cos(nz * 3.3 + nx * 1.9 + phase)
                    )
                    if d2 <= 1.0 + lobe:
                        if nz > 0.35:
                            col = hi
                        elif nz < -0.25:
                            col = sh
                        else:
                            col = base_color
                        self.set(x, y, z, col, material=material)

    def apply_patina(
        self,
        strength: float = 0.12,
        edge_wear: float = 0.08,
        seed: int = 0,
    ) -> None:
        """Apply smooth low-frequency weathering and subtle outer-edge wear to non-emissive voxels."""
        if strength <= 0.0 and edge_wear <= 0.0:
            return
        phase = seed * 2.39996
        for z in range(self.height):
            for y in range(self.depth):
                for x in range(self.width):
                    idx = self._idx(x, y, z)
                    col = self._colors[idx]
                    if col is None or self._emissive[idx]:
                        continue
                    # Smooth multi-frequency wave avoids noisy single-pixel speckles
                    wave = (
                        0.55 * math.sin(x * 0.45 + y * 0.35 + phase)
                        + 0.45 * math.cos(z * 0.50 - x * 0.25 + phase * 0.7)
                    )
                    factor = 1.0 + wave * strength
                    # Subtle lightening on exposed outer corners/ridges
                    if edge_wear > 0.0:
                        air_neighbors = sum(
                            1
                            for dx, dy, dz in (
                                (1, 0, 0),
                                (-1, 0, 0),
                                (0, 1, 0),
                                (0, -1, 0),
                                (0, 0, 1),
                            )
                            if not self.is_solid(x + dx, y + dy, z + dz)
                        )
                        if air_neighbors >= 3:
                            factor += edge_wear
                    self._colors[idx] = (
                        _clamp_u8(col[0] * factor),
                        _clamp_u8(col[1] * factor),
                        _clamp_u8(col[2] * factor),
                        col[3],
                    )


@dataclass
class ExtractedViews:
    """Four isolated orthographic views cropped tightly to their silhouettes."""

    top: Image.Image
    side: Image.Image
    front: Image.Image
    back: Image.Image


def remove_background_flood(img: Image.Image, bg_tol: int = 28) -> Image.Image:
    """Remove flat solid background via 4-connected border flood fill (or keep alpha)."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()

    # If border already has transparent pixels, trust existing transparency
    border_transparent = 0
    border_samples: List[Tuple[int, int, int]] = []
    for x in range(w):
        for y in (0, h - 1):
            r, g, b, a = px[x, y]
            if a < 16:
                border_transparent += 1
            else:
                border_samples.append((r, g, b))
    for y in range(1, h - 1):
        for x in (0, w - 1):
            r, g, b, a = px[x, y]
            if a < 16:
                border_transparent += 1
            else:
                border_samples.append((r, g, b))

    if border_transparent > (w + h) // 2 or not border_samples:
        return rgba

    # Estimate background color as median of border samples
    rs = sorted(c[0] for c in border_samples)
    gs = sorted(c[1] for c in border_samples)
    bs = sorted(c[2] for c in border_samples)
    mid = len(border_samples) // 2
    bg_r, bg_g, bg_b = rs[mid], gs[mid], bs[mid]
    tol_sq = bg_tol * bg_tol * 3

    def _is_bg(x: int, y: int) -> bool:
        r, g, b, a = px[x, y]
        if a < 16:
            return True
        dr = r - bg_r
        dg = g - bg_g
        db = b - bg_b
        return (dr * dr + dg * dg + db * db) <= tol_sq

    out = rgba.copy()
    opx = out.load()
    visited = bytearray(w * h)
    q: deque[Tuple[int, int]] = deque()

    for x in range(w):
        for y in (0, h - 1):
            if _is_bg(x, y):
                visited[y * w + x] = 1
                q.append((x, y))
    for y in range(1, h - 1):
        for x in (0, w - 1):
            if _is_bg(x, y):
                visited[y * w + x] = 1
                q.append((x, y))

    while q:
        cx, cy = q.popleft()
        opx[cx, cy] = (0, 0, 0, 0)
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < w and 0 <= ny < h:
                idx = ny * w + nx
                if not visited[idx] and _is_bg(nx, ny):
                    visited[idx] = 1
                    q.append((nx, ny))

    return out


def _strip_dark_outline(img: Image.Image, dark_thresh: int) -> Image.Image:
    """Strip 1px dark exterior silhouette outline pixels from a view."""
    if dark_thresh <= 0:
        return img
    w, h = img.size
    out = img.copy()
    px = img.load()
    opx = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 128:
                continue
            if max(r, g, b) > dark_thresh:
                continue
            # Only strip if on the exterior boundary
            on_edge = False
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if nx < 0 or nx >= w or ny < 0 or ny >= h or px[nx, ny][3] < 128:
                    on_edge = True
                    break
            if on_edge:
                opx[x, y] = (0, 0, 0, 0)
    bbox = out.getbbox()
    return out.crop(bbox) if bbox else out


def _find_view_bboxes(img: Image.Image, min_pixels: int = 16) -> List[Tuple[int, int, int, int]]:
    """Find bounding boxes of connected opaque regions, sorted in reading order."""
    w, h = img.size
    px = img.load()
    visited = bytearray(w * h)
    regions: List[Tuple[int, Tuple[int, int, int, int]]] = []

    for y in range(h):
        for x in range(w):
            idx = y * w + x
            if visited[idx] or px[x, y][3] < 128:
                continue
            visited[idx] = 1
            q: deque[Tuple[int, int]] = deque([(x, y)])
            min_x = max_x = x
            min_y = max_y = y
            count = 0
            while q:
                cx, cy = q.popleft()
                count += 1
                if cx < min_x:
                    min_x = cx
                if cx > max_x:
                    max_x = cx
                if cy < min_y:
                    min_y = cy
                if cy > max_y:
                    max_y = cy
                for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                    if 0 <= nx < w and 0 <= ny < h:
                        nidx = ny * w + nx
                        if not visited[nidx] and px[nx, ny][3] >= 128:
                            visited[nidx] = 1
                            q.append((nx, ny))
            if count >= min_pixels:
                regions.append((count, (min_x, min_y, max_x + 1, max_y + 1)))

    # Keep the 4 largest regions
    regions.sort(key=lambda item: item[0], reverse=True)
    top4 = [bbox for _, bbox in regions[:4]]

    # Sort in reading order (rows top-to-bottom, columns left-to-right)
    if len(top4) == 4:
        avg_h = sum(b[3] - b[1] for b in top4) / 4.0
        top4.sort(key=lambda b: (int((b[1] + b[3]) / (2.0 * max(1.0, avg_h * 0.6))), b[0]))
    return top4


def extract_four_views(
    img: Image.Image,
    bg_tol: int = 28,
    dark_thresh: int = 70,
    order: str = "auto",
) -> ExtractedViews:
    """Extract TOP, SIDE, FRONT, BACK views from a 4-view orthographic sheet."""
    cleaned = remove_background_flood(img, bg_tol=bg_tol)
    bboxes = _find_view_bboxes(cleaned)
    if len(bboxes) < 4:
        raise ValueError(
            f"Expected 4 orthographic views on the sheet, found {len(bboxes)}. "
            "Ensure generous empty space between views on a flat or transparent background."
        )

    crops = [_strip_dark_outline(cleaned.crop(b), dark_thresh=dark_thresh) for b in bboxes]

    if order == "reading":
        return ExtractedViews(top=crops[0], side=crops[1], front=crops[2], back=crops[3])

    # Auto-match proportions:
    # TOP: (W, D), SIDE: (D, H), FRONT: (W, H), BACK: (W, H)
    # Reading order (0, 1, 2, 3) wins ties.
    best_perm = (0, 1, 2, 3)
    best_err = float("inf")
    perms = [
        (t, s, f, b)
        for t in range(4)
        for s in range(4)
        if s != t
        for f in range(4)
        if f not in (t, s)
        for b in range(4)
        if b not in (t, s, f)
    ]
    for perm in perms:
        t_w, t_d = crops[perm[0]].size
        s_d, s_h = crops[perm[1]].size
        f_w, f_h = crops[perm[2]].size
        b_w, b_h = crops[perm[3]].size
        err = (
            abs(t_d - s_d) / max(1.0, float(t_d + s_d))
            + abs(t_w - f_w) / max(1.0, float(t_w + f_w))
            + abs(t_w - b_w) / max(1.0, float(t_w + b_w))
            + abs(s_h - f_h) / max(1.0, float(s_h + f_h))
            + abs(s_h - b_h) / max(1.0, float(s_h + b_h))
        )
        # Small tie-breaker favoring reading order (0, 1, 2, 3)
        if perm == (0, 1, 2, 3):
            err -= 1e-4
        if err < best_err:
            best_err = err
            best_perm = perm

    return ExtractedViews(
        top=crops[best_perm[0]],
        side=crops[best_perm[1]],
        front=crops[best_perm[2]],
        back=crops[best_perm[3]],
    )


def quantize_views_shared_palette(views: ExtractedViews, colors: int = 24) -> ExtractedViews:
    """Quantize all four views to a single shared color palette."""
    if colors <= 0:
        return views

    imgs = [views.top, views.side, views.front, views.back]
    total_w = sum(im.width for im in imgs)
    max_h = max(im.height for im in imgs)
    atlas = Image.new("RGBA", (total_w, max_h), (0, 0, 0, 0))
    x_off = 0
    for im in imgs:
        atlas.paste(im, (x_off, 0))
        x_off += im.width

    # Quantize RGB pixels via Pillow MEDIANCUT while preserving exact alpha
    rgb = atlas.convert("RGB")
    quant = rgb.quantize(colors=max(2, min(256, colors)), method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    quant_rgb = quant.convert("RGB")

    # Re-apply original alpha
    q_rgba = Image.new("RGBA", atlas.size, (0, 0, 0, 0))
    apx = atlas.load()
    qpx = quant_rgb.load()
    opx = q_rgba.load()
    for y in range(max_h):
        for x in range(total_w):
            a = apx[x, y][3]
            if a >= 128:
                r, g, b = qpx[x, y]
                opx[x, y] = (r, g, b, 255)

    out: List[Image.Image] = []
    x_off = 0
    for im in imgs:
        out.append(q_rgba.crop((x_off, 0, x_off + im.width, im.height)))
        x_off += im.width

    return ExtractedViews(top=out[0], side=out[1], front=out[2], back=out[3])


def detect_top_nose(top_img: Image.Image, side_img: Image.Image) -> str:
    """Heuristically match TOP view nose direction ('down' or 'up') against SIDE view.

    Assumes side_img has already been normalized so its nose faces left (x=0).
    Compares average RGB along the TOP view's top-to-bottom depth profile against
    the SIDE view's roof color profile (left=front -> right=back).
    """
    depth = max(4, min(32, side_img.width))
    t_small = top_img.resize((max(4, min(32, top_img.width)), depth), Image.Resampling.NEAREST)
    s_small = side_img.resize((depth, max(4, min(32, side_img.height))), Image.Resampling.NEAREST)
    tpx = t_small.load()
    spx = s_small.load()

    # Extract top-most opaque color at each x in side_img (x=0 is front/nose)
    side_roof: List[Optional[Tuple[int, int, int]]] = []
    for sx in range(depth):
        found = None
        for sy in range(s_small.height):
            r, g, b, a = spx[sx, sy]
            if a >= 128:
                found = (r, g, b)
                break
        side_roof.append(found)

    # Extract mean opaque color at each row y in top_img
    top_rows: List[Optional[Tuple[int, int, int]]] = []
    for ty in range(depth):
        rs = gs = bs = cnt = 0
        for tx in range(t_small.width):
            r, g, b, a = tpx[tx, ty]
            if a >= 128:
                rs += r
                gs += g
                bs += b
                cnt += 1
        top_rows.append((rs // cnt, gs // cnt, bs // cnt) if cnt else None)

    def _err(nose_down: bool) -> float:
        total = 0.0
        n = 0
        for y in range(depth):
            # If nose_down: y=depth-1 is front -> side_x=0; y=0 is back -> side_x=depth-1
            sx = (depth - 1 - y) if nose_down else y
            tc = top_rows[y]
            sc = side_roof[sx]
            if tc is not None and sc is not None:
                total += abs(tc[0] - sc[0]) + abs(tc[1] - sc[1]) + abs(tc[2] - sc[2])
                n += 1
        return total / max(1, n)

    return "up" if _err(False) + 1e-6 < _err(True) else "down"


def detect_thin_runs(vol: VoxelVolume, min_run: int = 3) -> List[Tuple[int, int]]:
    """Detect vertical runs of 1px-thin features that may blink during rotation.

    Returns a list of (z_start, z_end) inclusive slice ranges where at least
    `min_run` consecutive slices have a maximum contiguous solid span of 1 px
    along X or Y.
    """
    thin_z: List[int] = []
    for z in range(vol.height):
        has_solid = False
        max_span_x = 0
        max_span_y = 0
        for y in range(vol.depth):
            run = 0
            for x in range(vol.width):
                if vol.is_solid(x, y, z):
                    has_solid = True
                    run += 1
                    if run > max_span_x:
                        max_span_x = run
                else:
                    run = 0
        for x in range(vol.width):
            run = 0
            for y in range(vol.depth):
                if vol.is_solid(x, y, z):
                    run += 1
                    if run > max_span_y:
                        max_span_y = run
                else:
                    run = 0
        if has_solid and (max_span_x <= 1 or max_span_y <= 1):
            thin_z.append(z)

    runs: List[Tuple[int, int]] = []
    if not thin_z:
        return runs
    start = prev = thin_z[0]
    for z in thin_z[1:]:
        if z == prev + 1:
            prev = z
        else:
            if prev - start + 1 >= min_run:
                runs.append((start, prev))
            start = prev = z
    if prev - start + 1 >= min_run:
        runs.append((start, prev))
    return runs


def carve_views_to_voxels(
    views: ExtractedViews,
    slices: Optional[int] = None,
    round_slices: bool = False,
    bevel: int = 0,
    side_nose: str = "left",
    top_nose: str = "down",
    shade: float = 0.2,
    colors: int = 24,
) -> VoxelVolume:
    """Carve a 3D VoxelVolume from 4 orthographic views via visual-hull intersection."""
    top_img = views.top
    side_img = views.side
    front_img = views.front
    back_img = views.back

    if side_nose == "right":
        side_img = side_img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    resolved_top_nose = detect_top_nose(top_img, side_img) if top_nose == "auto" else top_nose
    if resolved_top_nose == "up":
        top_img = top_img.rotate(180, resample=Image.Resampling.NEAREST)

    norm_views = quantize_views_shared_palette(
        ExtractedViews(top=top_img, side=side_img, front=front_img, back=back_img),
        colors=colors,
    )

    # Determine target voxel dimensions (W, D, H)
    raw_h = max(1, norm_views.side.height)
    if slices is None:
        target_h = 36 if raw_h > 64 else raw_h
    elif slices <= 0:
        target_h = raw_h
    else:
        target_h = max(2, int(slices))

    scale = target_h / float(raw_h)
    target_d = max(2, int(round(norm_views.side.width * scale)))
    target_w = max(2, int(round(norm_views.front.width * scale)))

    top_r = norm_views.top.resize((target_w, target_d), Image.Resampling.NEAREST)
    side_r = norm_views.side.resize((target_d, target_h), Image.Resampling.NEAREST)
    front_r = norm_views.front.resize((target_w, target_h), Image.Resampling.NEAREST)
    back_r = norm_views.back.resize((target_w, target_h), Image.Resampling.NEAREST)

    t_px = top_r.load()
    s_px = side_r.load()
    f_px = front_r.load()
    b_px = back_r.load()

    vol = VoxelVolume(target_w, target_d, target_h)

    # Precompute per-z spans for optional elliptical rounding
    for z in range(target_h):
        # Image y=0 is top (roof), z=0 is bottom (ground)
        img_y = target_h - 1 - z

        # Find SIDE y-span and FRONT x-span at this slice height
        y_min, y_max = target_d, -1
        for y in range(target_d):
            # SIDE view has nose pointing left -> side_x = target_d - 1 - y
            sx = target_d - 1 - y
            if s_px[sx, img_y][3] >= 128:
                if y < y_min:
                    y_min = y
                if y > y_max:
                    y_max = y

        x_min, x_max = target_w, -1
        for x in range(target_w):
            if f_px[x, img_y][3] >= 128 or b_px[target_w - 1 - x, img_y][3] >= 128:
                if x < x_min:
                    x_min = x
                if x > x_max:
                    x_max = x

        if x_max < x_min or y_max < y_min:
            continue

        cx = (x_min + x_max) * 0.5
        cy = (y_min + y_max) * 0.5
        rx = max(0.5, (x_max - x_min + 1) * 0.5)
        ry = max(0.5, (y_max - y_min + 1) * 0.5)

        for y in range(y_min, y_max + 1):
            sx = target_d - 1 - y
            sc = s_px[sx, img_y]
            if sc[3] < 128:
                continue
            for x in range(x_min, x_max + 1):
                tc = t_px[x, y]
                if tc[3] < 128:
                    continue
                fc = f_px[x, img_y]
                bc = b_px[target_w - 1 - x, img_y]
                if fc[3] < 128 and bc[3] < 128:
                    continue

                if round_slices:
                    nx = (x - cx) / rx
                    ny = (y - cy) / ry
                    if nx * nx + ny * ny > 1.0:
                        continue

                # Choose surface color from nearest visible orthographic view
                d_top = (target_h - 1) - z
                d_front = (target_d - 1) - y
                d_back = y
                d_side = min(x, (target_w - 1) - x)

                candidates: List[Tuple[int, RGBA]] = [
                    (d_top, tc),
                    (d_side, sc),
                ]
                if fc[3] >= 128:
                    candidates.append((d_front, fc))
                if bc[3] >= 128:
                    candidates.append((d_back, bc))
                candidates.sort(key=lambda item: item[0])
                chosen = candidates[0][1]

                # Subtle height-based shading (cooler/darker at base, brighter near top)
                if shade > 0.0 and target_h > 1:
                    t = z / float(target_h - 1)
                    factor = (1.0 - shade * 0.65) + t * (shade * 0.85)
                    chosen = _shade_rgba(chosen, factor)

                vol.set(x, y, z, chosen)

    if bevel > 0:
        vol.bevel_edges(passes=bevel)

    return vol


def generate_ortho_sheet(
    preset: str = "crate",
    width: int = 16,
    depth: int = 16,
    height: int = 16,
    scale: int = 4,
    padding: int = 8,
) -> Image.Image:
    """Generate a clean 1x4 orthographic model sheet (TOP, SIDE, FRONT, BACK).

    Presets: crate, barrel, car, house, tree, pillar, sailboat.
    """
    preset = preset.lower().strip()
    valid = {"crate", "barrel", "car", "house", "tree", "pillar", "sailboat"}
    if preset not in valid:
        raise ValueError(f"Unknown ortho preset '{preset}'. Choose from: {', '.join(sorted(valid))}")

    w = max(8, int(width))
    d = max(8, int(depth))
    h = max(8, int(height))

    vol = VoxelVolume(w, d, h)

    if preset == "crate":
        wood_base = (168, 112, 62, 255)
        wood_trim = (118, 74, 40, 255)
        wood_hi = (204, 146, 86, 255)
        vol.fill_box(0, 0, 0, w, d, h, wood_base)
        # Frame trim along edges
        for z in range(h):
            for y in range(d):
                for x in range(w):
                    edge_count = int(x in (0, w - 1)) + int(y in (0, d - 1)) + int(z in (0, h - 1))
                    if edge_count >= 2:
                        vol.set(x, y, z, wood_hi if z == h - 1 else wood_trim)
    elif preset == "barrel":
        wood = (156, 98, 54, 255)
        iron = (88, 96, 110, 255)
        top_c = (188, 132, 78, 255)
        cx, cy = (w - 1) * 0.5, (d - 1) * 0.5
        for z in range(h):
            bulge = 1.0 - 0.16 * ((z - (h - 1) * 0.5) / max(1.0, h * 0.5)) ** 2
            rx = (w * 0.46) * bulge
            ry = (d * 0.46) * bulge
            is_band = z in (max(1, h // 4), min(h - 2, (3 * h) // 4))
            col = iron if is_band else (top_c if z == h - 1 else wood)
            vol.cylinder(cx, cy, z, z + 1, rx, ry, col)
    elif preset == "car":
        body = (212, 64, 58, 255)
        cabin = (232, 92, 78, 255)
        glass = (138, 214, 245, 255)
        wheel = (42, 42, 50, 255)
        headlight = (255, 242, 168, 255)
        taillight = (255, 72, 72, 255)
        # Lower chassis
        z_body = max(3, h // 2)
        vol.rrect_prism(1, 0, 1, w - 1, d, z_body, radius=2.0, color=body)
        # Cabin
        vol.rrect_prism(2, d // 4, z_body, w - 2, (3 * d) // 4, h, radius=1.5, color=cabin)
        # Glass windshield & rear window
        vol.fill_box(3, d // 4, z_body + 1, w - 3, (3 * d) // 4, h - 1, glass, material=MAT_GLASS)
        # Wheels
        vol.fill_box(0, 2, 0, 2, 5, 3, wheel)
        vol.fill_box(w - 2, 2, 0, w, 5, 3, wheel)
        vol.fill_box(0, d - 5, 0, 2, d - 2, 3, wheel)
        vol.fill_box(w - 2, d - 5, 0, w, d - 2, 3, wheel)
        # Headlights (front = y=d-1) & taillights (back = y=0)
        vol.fill_box(2, d - 1, 2, 4, d, 4, headlight, emissive=True)
        vol.fill_box(w - 4, d - 1, 2, w - 2, d, 4, headlight, emissive=True)
        vol.fill_box(2, 0, 2, 4, 1, 4, taillight, emissive=True)
        vol.fill_box(w - 4, 0, 2, w - 2, 1, 4, taillight, emissive=True)
    elif preset == "sailboat":
        cx = w // 2
        hull_height = max(3, min(5, h // 4))
        hull_colors = (
            (75, 43, 48, 255),
            (112, 55, 52, 255),
            (164, 73, 57, 255),
            (198, 102, 69, 255),
            (221, 175, 112, 255),
        )
        for y in range(1, d - 1):
            position = (y - 1) / max(1, d - 3)
            beam = max(1, int(round(max(2, w * 0.32) * math.sin(math.pi * position) ** 0.55)))
            for z in range(hull_height):
                inset = 2 if z == 0 else 1 if z == 1 else 0
                half = max(1, beam - inset)
                x0 = max(0, cx - half)
                x1 = min(w, cx + half + 1)
                color = hull_colors[min(z, len(hull_colors) - 1)]
                vol.fill_box(x0, y, z, x1, y + 1, z + 1, color)

        mast_y = max(2, min(d - 3, int(round(d * 0.43))))
        mast_top = h - 2
        sail_bottom = max(hull_height + 1, mast_top - max(4, h // 2))
        aft_y = max(1, mast_y - max(3, d // 3))
        bow_y = min(d - 2, mast_y + max(3, d // 3))
        sail_main = (240, 233, 203, 255)
        sail_jib = (221, 230, 211, 255)
        sail_accent = (180, 211, 205, 255)

        for z in range(sail_bottom, mast_top + 1):
            progress = (z - sail_bottom) / max(1, mast_top - sail_bottom)
            main_start = int(round(aft_y + (mast_y - aft_y) * progress))
            jib_end = int(round(bow_y - (bow_y - mast_y) * progress))
            for x in range(max(0, cx - 1), min(w, cx + 1)):
                for y in range(main_start, mast_y + 1):
                    color = sail_accent if y == main_start and z < mast_top else sail_main
                    vol.set(x, y, z, color)
                for y in range(mast_y, jib_end + 1):
                    color = sail_accent if y == jib_end and z < mast_top else sail_jib
                    vol.set(x, y, z, color)

        mast = (91, 61, 43, 255)
        vol.fill_box(cx - 1, mast_y, hull_height, cx + 1, mast_y + 2, mast_top + 1, mast)
        cockpit = (71, 74, 77, 255)
        vol.fill_box(cx - 1, max(1, mast_y - 4), hull_height, cx + 2, mast_y - 1, hull_height + 1, cockpit)
        if mast_top < h - 1:
            vol.set(cx, mast_y, mast_top + 1, (226, 116, 59, 255))
    elif preset == "house":
        wall = (224, 212, 188, 255)
        roof = (176, 68, 56, 255)
        door = (124, 78, 44, 255)
        window = (255, 232, 140, 255)
        wall_h = max(4, (h * 3) // 5)
        vol.fill_box(1, 1, 0, w - 1, d - 1, wall_h, wall)
        # Pitched roof
        roof_h = max(2, h - wall_h)
        for rz in range(roof_h):
            inset = int((rz / float(roof_h)) * (w // 2 - 1))
            vol.fill_box(inset, 0, wall_h + rz, w - inset, d, wall_h + rz + 1, roof)
        # Door & glowing window on front (y=d-1)
        vol.fill_box(w // 2 - 2, d - 1, 0, w // 2 + 2, d, min(wall_h - 1, 5), door)
        vol.fill_box(2, d - 1, 2, 5, d, min(wall_h - 1, 5), window, emissive=True)
    elif preset == "tree":
        trunk = (122, 80, 48, 255)
        leaf_d = (56, 132, 68, 255)
        leaf_l = (96, 178, 84, 255)
        cx, cy = (w - 1) * 0.5, (d - 1) * 0.5
        trunk_h = max(3, h // 3)
        vol.cylinder(cx, cy, 0, trunk_h + 2, max(1.5, w * 0.14), max(1.5, d * 0.14), trunk)
        vol.sphere(cx, cy, trunk_h + (h - trunk_h) * 0.45, w * 0.45, d * 0.45, (h - trunk_h) * 0.48, leaf_d)
        vol.sphere(cx, cy, trunk_h + (h - trunk_h) * 0.65, w * 0.36, d * 0.36, (h - trunk_h) * 0.34, leaf_l)
    elif preset == "pillar":
        stone = (156, 162, 172, 255)
        stone_l = (196, 202, 212, 255)
        cx, cy = (w - 1) * 0.5, (d - 1) * 0.5
        vol.fill_box(0, 0, 0, w, d, 2, stone_l)
        vol.cylinder(cx, cy, 2, h - 2, w * 0.36, d * 0.36, stone)
        vol.fill_box(0, 0, h - 2, w, d, h, stone_l)

    # Project 4 orthographic views from the volume
    top_v = Image.new("RGBA", (w, d), (0, 0, 0, 0))
    tpx = top_v.load()
    for y in range(d):
        for x in range(w):
            for z in range(h - 1, -1, -1):
                c = vol.get(x, y, z)
                if c is not None:
                    tpx[x, y] = c
                    break

    side_v = Image.new("RGBA", (d, h), (0, 0, 0, 0))
    spx = side_v.load()
    for z in range(h):
        img_y = h - 1 - z
        for y in range(d):
            sx = d - 1 - y  # nose pointing left
            for x in range(w):
                c = vol.get(x, y, z)
                if c is not None:
                    spx[sx, img_y] = c
                    break

    front_v = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fpx = front_v.load()
    for z in range(h):
        img_y = h - 1 - z
        for x in range(w):
            for y in range(d - 1, -1, -1):
                c = vol.get(x, y, z)
                if c is not None:
                    fpx[x, img_y] = c
                    break

    back_v = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bpx = back_v.load()
    for z in range(h):
        img_y = h - 1 - z
        for x in range(w):
            for y in range(d):
                c = vol.get(w - 1 - x, y, z)
                if c is not None:
                    bpx[x, img_y] = c
                    break

    views = [top_v, side_v, front_v, back_v]
    s = max(1, int(scale))
    scaled = [v.resize((v.width * s, v.height * s), Image.Resampling.NEAREST) for v in views]

    pad = max(4, int(padding)) * s
    sheet_w = sum(v.width for v in scaled) + pad * 5
    sheet_h = max(v.height for v in scaled) + pad * 2
    sheet = Image.new("RGBA", (sheet_w, sheet_h), (255, 255, 255, 255))
    x_cur = pad
    for v in scaled:
        y_cur = (sheet_h - v.height) // 2
        sheet.paste(v, (x_cur, y_cur), v)
        x_cur += v.width + pad

    return sheet


def validate_slice_strip(
    strip: Image.Image,
    slice_count: int,
    max_centroid_offset: float = 1.5,
) -> Dict[str, object]:
    """Audit a horizontal slice-strip PNG for common sprite-stacking defects.

    Checks:
    - Width divisibility by ``slice_count``
    - Empty slices (completely transparent layers)
    - Off-axis XY centroid drift (causes visible wobble during 360-degree rotation)
    - 1px-thin vertical runs that blink in and out while rotating
    - Palette size and solid voxel count
    """
    issues: List[str] = []
    warnings: List[str] = []

    rgba = strip.convert("RGBA")
    if slice_count <= 0:
        return {
            "ok": False,
            "issues": ["slice_count must be a positive integer."],
            "warnings": [],
        }

    if rgba.width % slice_count != 0:
        issues.append(
            f"Strip width ({rgba.width}) is not divisible by slice_count ({slice_count}); "
            "slices will shear mid-frame."
        )
        return {
            "ok": False,
            "strip_width": rgba.width,
            "strip_height": rgba.height,
            "slices": slice_count,
            "issues": issues,
            "warnings": warnings,
        }

    vol = VoxelVolume.from_slice_strip(rgba, slice_count)
    sw, sd, sh = vol.width, vol.depth, vol.height

    empty_slices: List[int] = []
    unique_colors = set()
    sum_x = 0.0
    sum_y = 0.0
    solid_total = 0

    for z in range(sh):
        slice_solid = 0
        for y in range(sd):
            for x in range(sw):
                c = vol.get(x, y, z)
                if c is not None:
                    slice_solid += 1
                    solid_total += 1
                    sum_x += x
                    sum_y += y
                    unique_colors.add((c[0], c[1], c[2]))
        if slice_solid == 0:
            empty_slices.append(z)

    if solid_total == 0:
        issues.append("Slice strip contains zero opaque pixels.")
        centroid_dx = 0.0
        centroid_dy = 0.0
    else:
        cx_center = (sw - 1) * 0.5
        cy_center = (sd - 1) * 0.5
        centroid_dx = round((sum_x / solid_total) - cx_center, 3)
        centroid_dy = round((sum_y / solid_total) - cy_center, 3)
        offset_dist = math.hypot(centroid_dx, centroid_dy)
        if offset_dist > max_centroid_offset:
            warnings.append(
                f"Off-axis centroid drift ({centroid_dx:+.2f}, {centroid_dy:+.2f} px; "
                f"dist={offset_dist:.2f}px > {max_centroid_offset:.2f}px) may cause wobble during rotation; "
                "re-center the object in its views."
            )

    if empty_slices:
        warnings.append(
            f"{len(empty_slices)} empty slice(s) detected (indices: {empty_slices[:8]}"
            f"{'...' if len(empty_slices) > 8 else ''})."
        )

    thin_runs = detect_thin_runs(vol)
    for z0, z1 in thin_runs:
        warnings.append(
            f"Slices {z0}..{z1} contain 1px-thin geometry that may blink during rotation; widen to >=2px."
        )

    return {
        "ok": len(issues) == 0,
        "strip_width": rgba.width,
        "strip_height": rgba.height,
        "slice_width": sw,
        "slice_depth": sd,
        "slices": sh,
        "solid_voxels": solid_total,
        "unique_colors": len(unique_colors),
        "empty_slices": empty_slices,
        "centroid_offset": {"dx": centroid_dx, "dy": centroid_dy},
        "thin_runs": [[z0, z1] for z0, z1 in thin_runs],
        "issues": issues,
        "warnings": warnings,
    }

