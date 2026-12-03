"""Tests for thick line drawing (width > 1) and the standalone foliage op."""

from __future__ import annotations

from pixelai.runner import run_frames, run_spec


def test_line_width_draws_thicker_stroke() -> None:
    thin = run_spec(
        {
            "width": 24,
            "height": 24,
            "palette": {"ink": "#223344"},
            "ops": [{"op": "line", "x0": 2, "y0": 12, "x1": 21, "y1": 12, "color": "ink", "width": 1}],
        }
    )
    thick = run_spec(
        {
            "width": 24,
            "height": 24,
            "palette": {"ink": "#223344"},
            "ops": [{"op": "line", "x0": 2, "y0": 12, "x1": 21, "y1": 12, "color": "ink", "width": 3}],
        }
    )
    assert not thin.warnings
    assert not thick.warnings
    thin_px = sum(1 for px in thin.pixels if px[3] > 0)
    thick_px = sum(1 for px in thick.pixels if px[3] > 0)
    assert thick_px > thin_px * 2
    assert thick.get_pixel(10, 11)[3] == 255
    assert thick.get_pixel(10, 13)[3] == 255


def test_foliage_op_auto_and_explicit_clusters() -> None:
    auto = run_spec(
        {
            "width": 48,
            "height": 48,
            "ops": [
                {"op": "foliage", "cx": 24, "cy": 24, "radius": 14, "count": 6, "seed": 11},
            ],
        }
    )
    assert not auto.warnings
    opaque = sum(1 for px in auto.pixels if px[3] > 0)
    assert opaque > 200
    unique_cols = {px for px in auto.pixels if px[3] > 0}
    assert len(unique_cols) >= 3

    explicit, _ = run_frames(
        {
            "width": 48,
            "height": 48,
            "frame_count": 4,
            "ops": [
                {
                    "op": "foliage",
                    "clusters": [[18, 24, 8], [30, 24, 8], [24, 18, 9]],
                    "wind": 2.0,
                }
            ],
        }
    )
    assert len(explicit) == 4
    assert explicit[0].pixels != explicit[1].pixels
