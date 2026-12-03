"""Tests for beams volley scheduling helper and declarative beams op options."""

from __future__ import annotations

from pixelai.runner import run_frames, run_spec
from pixelai.vfx_gem import volley_beams


def test_volley_beams_staggered_schedule() -> None:
    sched = volley_beams(
        64,
        64,
        count=4,
        t0=0.05,
        gap=0.1,
        beam_width=5.0,
        origin_x=32.0,
        origin_y=4.0,
        spread=32.0,
    )
    assert len(sched) == 4
    assert [round(b["t0"], 4) for b in sched] == [0.05, 0.15, 0.25, 0.35]
    assert all(b["x0"] == 32.0 and b["y0"] == 4.0 for b in sched)
    # Spread should fan endpoints horizontally
    xs = [b["x1"] for b in sched]
    assert max(xs) - min(xs) > 12.0


def test_beams_op_with_volley_fields_has_no_warnings() -> None:
    frames, _ = run_frames(
        {
            "width": 48,
            "height": 48,
            "frame_count": 6,
            "ops": [
                {
                    "op": "beams",
                    "count": 3,
                    "t0": 0.0,
                    "gap": 0.08,
                    "warn_dur": 0.2,
                    "fire_dur": 0.4,
                    "origin_x": 24,
                    "origin_y": 2,
                    "spread": 24,
                    "width": 4,
                }
            ],
        }
    )
    assert len(frames) == 6
    assert all(not f.warnings for f in frames)
    # At least one firing frame should draw bright core pixels
    core_counts = [
        sum(1 for px in f.pixels if px == (255, 255, 255, 255))
        for f in frames
    ]
    assert max(core_counts) > 20
