"""Tests for blob, ring, grass, branch_tree ops, loop_noise, and mask part balancing."""

from __future__ import annotations

import math

from pixelai.canvas import Canvas
from pixelai.filters import balance_parts, part_areas
from pixelai.runner import run_spec
from pixelai.scene_ops import loop_noise


def test_blob_and_ring_primitives() -> None:
    canvas = Canvas(32, 32)
    canvas.draw_blob(16, 16, 8.0, (120, 200, 255, 255), softness=0.5)
    # Center must be opaque, far corner transparent
    assert canvas.get_pixel(16, 16)[3] == 255
    assert canvas.get_pixel(0, 0)[3] == 0

    ring_canvas = Canvas(32, 32)
    ring_canvas.draw_ring(16, 16, 10.0, 7.0, (255, 210, 80, 255))
    # Center of hollow ring must be transparent, annulus must be opaque
    assert ring_canvas.get_pixel(16, 16)[3] == 0
    assert ring_canvas.get_pixel(25, 16)[3] == 255


def test_loop_noise_is_seamless() -> None:
    for x, y in [(0.5, 1.2), (3.7, -2.1), (10.0, 4.5)]:
        v0 = loop_noise(x, y, t=0.0, period=12.0, speed=1.5, octaves=3, seed=5)
        v1 = loop_noise(x, y, t=12.0, period=12.0, speed=1.5, octaves=3, seed=5)
        assert abs(v0 - v1) < 1e-6


def test_part_areas_and_balance_parts() -> None:
    # Two overlapping horizontal bars in a 20x10 grid; part 1 overlaps part 0
    w, h = 20, 10

    def make(scales: list[float]) -> list[list[int]]:
        masks: list[list[int]] = []
        for idx, s in enumerate(scales):
            m = [0] * (w * h)
            width = max(1, min(w, int(round(8 * s))))
            x0 = 2 if idx == 0 else 6
            for y in range(2, 8):
                for x in range(x0, min(w, x0 + width)):
                    m[y * w + x] = 1
            masks.append(m)
        return masks

    initial_areas = part_areas(make([1.0, 1.0]))
    assert initial_areas[0] < initial_areas[1]

    res = balance_parts(make, 2, iters=10)
    # After balancing, part 0's scale increases to compensate for overlap
    assert res["scales"][0] > res["scales"][1]


def test_declarative_spec_renders_blob_ring_grass_and_branch_tree() -> None:
    spec = {
        "width": 64,
        "height": 64,
        "style": "lineless",
        "ops": [
            {"op": "branch_tree", "x": 32, "base": 58, "trunk": 16, "depth": 3, "spread": 0.55, "hang": 4},
            {"op": "grass", "x0": 0, "x1": 64, "ground": 60, "count": 20, "sway": 2.0},
            {"op": "blob", "cx": 14, "cy": 14, "r": 6, "color": "#88d4ff"},
            {"op": "ring", "cx": 50, "cy": 14, "r_outer": 6, "r_inner": 4, "color": "#ffd24a"},
        ],
    }
    canvas = run_spec(spec)
    opaque = sum(1 for p in canvas.pixels if p[3] > 0)
    assert opaque > 200
    assert canvas.get_pixel(50, 14)[3] == 0
    assert canvas.get_pixel(55, 14)[3] == 255
