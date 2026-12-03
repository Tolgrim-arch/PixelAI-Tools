"""Tests for leaf_flicker max_y canopy bound and generate_leaf_flicker_frames helper."""

from __future__ import annotations

from pixelai.canvas import Canvas
from pixelai.scene_ops import draw_leaf_flicker, generate_leaf_flicker_frames


def test_leaf_flicker_max_y_protects_trunk_pixels() -> None:
    still = Canvas(16, 16)
    moved = Canvas(16, 16)

    # Canopy (y = 0..7): differs between still and moved
    for y in range(0, 8):
        for x in range(2, 14):
            still.set_pixel(x, y, (40, 140, 60, 255))
            moved.set_pixel(x, y, (70, 180, 80, 255))

    # Trunk (y = 8..15): also differs in moved, but should be protected by max_y=7
    for y in range(8, 16):
        for x in range(6, 10):
            still.set_pixel(x, y, (100, 70, 40, 255))
            moved.set_pixel(x, y, (200, 50, 50, 255))

    frames = generate_leaf_flicker_frames(still, moved, frames=6, density=0.6, max_y=7, seed=42)
    assert len(frames) == 6

    canopy_changed = False
    for f in frames:
        # Trunk pixels (y >= 8) must remain 100% identical to still
        for y in range(8, 16):
            for x in range(6, 10):
                assert f.get_pixel(x, y) == (100, 70, 40, 255)
        # Canopy pixels (y <= 7) should show some moved pixels
        for y in range(0, 8):
            for x in range(2, 14):
                if f.get_pixel(x, y) == (70, 180, 80, 255):
                    canopy_changed = True
    assert canopy_changed


def test_draw_leaf_flicker_spec_respects_max_y() -> None:
    still = Canvas(12, 12)
    moved = Canvas(12, 12)
    still.set_pixel(4, 2, (30, 120, 50, 255))
    moved.set_pixel(4, 2, (90, 200, 90, 255))
    still.set_pixel(4, 10, (90, 60, 30, 255))
    moved.set_pixel(4, 10, (255, 0, 0, 255))

    out = Canvas(12, 12)
    draw_leaf_flicker(
        out,
        {"still": "a", "moved": "b", "density": 1.0, "max_y": 5, "seed": 1},
        defs={"a": still, "b": moved},
        frame_idx=0,
        total_frames=4,
    )
    assert out.get_pixel(4, 2) == (90, 200, 90, 255)
    assert out.get_pixel(4, 10) == (90, 60, 30, 255)
