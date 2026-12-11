"""Unit tests for multi-detector consensus pixel-grid detection."""

from __future__ import annotations

import io
import random
import unittest

from PIL import Image, ImageFilter

from pixelai.grid_detect import detect_grid


def _make_synthetic_pixel_art(w: int = 24, h: int = 24, seed: int = 42) -> Image.Image:
    """Create a synthetic pixel-art sprite with crisp shapes, shading, and outline."""
    rng = random.Random(seed)
    palette = [
        (24, 20, 37),    # dark outline
        (62, 137, 72),   # mid green
        (99, 199, 77),   # light green
        (38, 92, 66),    # shadow green
        (228, 59, 68),   # red accent
        (254, 231, 97),  # gold highlight
        (240, 240, 245), # light background
    ]
    img = Image.new("RGB", (w, h), palette[-1])
    px = img.load()
    # Draw varied pixel-art blocks and details so there's rich non-periodic content
    for y in range(2, h - 2):
        for x in range(2, w - 2):
            dx = x - w / 2.0
            dy = y - h / 2.0
            dist = (dx * dx + dy * dy) ** 0.5
            if dist < min(w, h) * 0.38:
                if dist > min(w, h) * 0.32:
                    px[x, y] = palette[0]
                elif dx + dy < -2:
                    px[x, y] = palette[2]
                elif dx + dy > 3:
                    px[x, y] = palette[3]
                else:
                    px[x, y] = palette[1]
            elif rng.random() < 0.12:
                px[x, y] = palette[rng.randint(0, 5)]
    # Add 1px highlight & accent
    px[w // 2 - 2, h // 2 - 2] = palette[5]
    px[w // 2 + 2, h // 2 - 1] = palette[4]
    return img


class TestGridDetect(unittest.TestCase):
    def test_clean_integer_upscale(self) -> None:
        native = _make_synthetic_pixel_art(24, 24, seed=1)
        up = native.resize((24 * 6, 24 * 6), Image.Resampling.NEAREST)
        res = detect_grid(up)
        self.assertAlmostEqual(res.step_x, 6.0, delta=0.2)
        self.assertAlmostEqual(res.step_y, 6.0, delta=0.2)
        self.assertEqual(res.cols, 24)
        self.assertEqual(res.rows, 24)
        self.assertEqual(res.confidence, "high")

    def test_fractional_bilinear_upscale(self) -> None:
        native = _make_synthetic_pixel_art(32, 32, seed=2)
        # 32 * 6.375 = 204
        up = native.resize((204, 204), Image.Resampling.BILINEAR)
        res = detect_grid(up)
        self.assertAlmostEqual(res.step_x, 6.375, delta=0.35)
        self.assertAlmostEqual(res.step_y, 6.375, delta=0.35)
        self.assertLessEqual(abs(res.cols - 32), 1)
        self.assertLessEqual(abs(res.rows - 32), 1)

    def test_blurred_upscale(self) -> None:
        native = _make_synthetic_pixel_art(28, 28, seed=3)
        up = native.resize((28 * 8, 28 * 8), Image.Resampling.BILINEAR)
        up = up.filter(ImageFilter.GaussianBlur(radius=1.0))
        res = detect_grid(up)
        self.assertAlmostEqual(res.step_x, 8.0, delta=0.5)
        self.assertAlmostEqual(res.step_y, 8.0, delta=0.5)
        self.assertLessEqual(abs(res.cols - 28), 1)
        self.assertLessEqual(abs(res.rows - 28), 1)

    def test_jpeg_compressed_upscale(self) -> None:
        native = _make_synthetic_pixel_art(30, 30, seed=4)
        up = native.resize((30 * 5, 30 * 5), Image.Resampling.NEAREST)
        buf = io.BytesIO()
        up.save(buf, format="JPEG", quality=60)
        buf.seek(0)
        jpg = Image.open(buf)
        res = detect_grid(jpg)
        self.assertAlmostEqual(res.step_x, 5.0, delta=0.3)
        self.assertAlmostEqual(res.step_y, 5.0, delta=0.3)
        self.assertLessEqual(abs(res.cols - 30), 1)
        self.assertLessEqual(abs(res.rows - 30), 1)

    def test_force_step_and_fast_mode(self) -> None:
        native = _make_synthetic_pixel_art(20, 20, seed=5)
        up = native.resize((120, 120), Image.Resampling.NEAREST)
        forced = detect_grid(up, force_step=6.0)
        self.assertEqual(forced.cols, 20)
        self.assertEqual(forced.rows, 20)
        self.assertEqual(forced.consensus, "forced")
        self.assertEqual(forced.confidence, "manual")

        fast = detect_grid(up, mode="fast")
        self.assertEqual(fast.cols, 20)
        self.assertEqual(fast.rows, 20)

    def test_variance_minimizing_phase_fallback_recovers_shifted_grid(self) -> None:
        from pixelai.grid_detect import _estimate_phase_offset, _extract_luminance

        # Create a 6px-cell checkerboard shifted by +3px along X, then feed a flat
        # gradient profile so comb strength is ~1.0 and variance fallback triggers.
        w, h = 72, 36
        img = Image.new("RGB", (w, h))
        px = img.load()
        for y in range(h):
            for x in range(w):
                cell_x = (x - 3) // 6
                cell_y = y // 6
                val = 230 if (cell_x + cell_y) % 2 == 0 else 25
                px[x, y] = (val, val, val)
        lum, _, _ = _extract_luminance(img)
        flat_prof = [[1.0] * (w - 1)]
        off = _estimate_phase_offset(flat_prof, 6.0, lum=lum, axis="x")
        # Optimal phase should land near 3.0 (modulo 6.0)
        dist = min(abs(off - 3.0), 6.0 - abs(off - 3.0))
        self.assertLessEqual(dist, 0.75)

    def test_heavy_jpeg_6x_resists_8x8_block_lattice(self) -> None:
        native = _make_synthetic_pixel_art(24, 24, seed=9)
        up = native.resize((24 * 6, 24 * 6), Image.Resampling.NEAREST)
        buf = io.BytesIO()
        up.save(buf, format="JPEG", quality=35)
        buf.seek(0)
        jpg = Image.open(buf)
        res = detect_grid(jpg)
        self.assertAlmostEqual(res.step_x, 6.0, delta=0.4)
        self.assertAlmostEqual(res.step_y, 6.0, delta=0.4)
        self.assertLessEqual(abs(res.cols - 24), 1)
        self.assertLessEqual(abs(res.rows - 24), 1)


if __name__ == "__main__":
    unittest.main()
