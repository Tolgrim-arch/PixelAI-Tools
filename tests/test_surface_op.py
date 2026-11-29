"""Tests for the general-purpose procedural heightfield surface op."""

from __future__ import annotations

import pytest

from pixelai.runner import run_frames, run_spec


@pytest.mark.parametrize("mode", ["fbm", "voronoi", "ridges", "dunes", "water", "terrace"])
def test_surface_modes_render_cleanly(mode: str) -> None:
    canvas = run_spec(
        {
            "width": 32,
            "height": 32,
            "ops": [
                {
                    "op": "surface",
                    "mode": mode,
                    "scale": 0.1,
                    "relief": 2.4,
                    "seed": 42,
                }
            ],
        }
    )
    assert not canvas.warnings
    assert all(px[3] == 255 for px in canvas.pixels)
    assert len(set(canvas.pixels)) >= 2


def test_surface_top_colors_and_water_animation() -> None:
    frames, _ = run_frames(
        {
            "width": 32,
            "height": 24,
            "frame_count": 4,
            "ops": [
                {
                    "op": "surface",
                    "mode": "water",
                    "speed": 1.0,
                    "colors": ["#102048", "#1d4278", "#3472a8", "#6cb2d8"],
                    "top_colors": ["#d8f0ff", "#ffffff"],
                    "top_threshold": 0.65,
                }
            ],
        }
    )
    assert len(frames) == 4
    assert frames[0].pixels != frames[1].pixels
    # Top accent colors should appear on crests
    has_foam = any(px in ((0xD8, 0xF0, 0xFF, 255), (0xFF, 0xFF, 0xFF, 255)) for px in frames[0].pixels)
    assert has_foam
