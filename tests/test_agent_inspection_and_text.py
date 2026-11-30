"""Tests for palette-indexed grid export, onion-skinning, frame diffing, text measurement, and knowledge updates."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from pixelai.canvas import Canvas
from pixelai.exporter import export_gif, export_png
from pixelai.inspect_tool import (
    diff_frames_ascii,
    export_palette_grid,
    render_onion_ascii,
    render_onion_skin,
)
from pixelai.knowledge_cli import KNOWLEDGE_TOPICS
from pixelai.text_cli import measure_bitmap_text, render_bitmap_text


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "pixelai", *args],
        capture_output=True,
        text=True,
        check=True,
    )


def test_export_palette_grid_full_and_region_share_legend() -> None:
    c = Canvas(6, 4)
    red = (220, 40, 40, 255)
    blue = (40, 80, 220, 255)
    c.set_pixel(1, 1, red)
    c.set_pixel(4, 2, blue)

    full = export_palette_grid(c)
    assert full["origin"] == [0, 0]
    assert full["width"] == 6
    assert full["height"] == 4
    assert full["legend"]["."] is None
    assert len(full["rows"]) == 4
    assert all(len(r) == 6 for r in full["rows"])

    # Crop region around red pixel only; glyph must match the full-canvas legend
    crop = export_palette_grid(c, region=(1, 1, 2, 2))
    assert crop["origin"] == [1, 1]
    assert crop["width"] == 2
    assert crop["height"] == 2
    red_glyph_full = full["rows"][1][1]
    red_glyph_crop = crop["rows"][0][0]
    assert red_glyph_crop == red_glyph_full
    assert crop["legend"][red_glyph_crop] == "#dc2828"


def test_render_onion_skin_composites_neighbors() -> None:
    f0 = Canvas(8, 8)
    f1 = Canvas(8, 8)
    f2 = Canvas(8, 8)
    f0.set_pixel(1, 4, (200, 200, 200, 255))
    f1.set_pixel(3, 4, (255, 255, 255, 255))
    f2.set_pixel(5, 4, (200, 200, 200, 255))

    onion = render_onion_skin([f0, f1, f2], target_index=1, before=1, after=1, scale=2)
    assert onion.width == 16
    assert onion.height == 16
    # Target pixel at (3,4) -> (6,8) must be full white
    assert onion.get_pixel(6, 8) == (255, 255, 255, 255)
    # Previous ghost at (1,4) -> (2,8) should have higher blue channel than red
    prev_px = onion.get_pixel(2, 8)
    assert prev_px[2] > prev_px[0]
    # Next ghost at (5,4) -> (10,8) should have higher red channel than blue
    next_px = onion.get_pixel(10, 8)
    assert next_px[0] > next_px[2]


def test_diff_frames_ascii_detects_erase_add_recolor() -> None:
    fa = Canvas(4, 4)
    fb = Canvas(4, 4)
    fa.set_pixel(0, 0, (10, 10, 10, 255))  # unchanged
    fb.set_pixel(0, 0, (10, 10, 10, 255))
    fa.set_pixel(1, 1, (20, 20, 20, 255))  # erased in fb
    fb.set_pixel(2, 1, (30, 30, 30, 255))  # added in fb
    fa.set_pixel(3, 2, (40, 40, 40, 255))  # recolored in fb
    fb.set_pixel(3, 2, (90, 90, 90, 255))

    diff = diff_frames_ascii(fa, fb)
    assert diff["changed_pixels"] == 3
    assert diff["changed_bounds"] == [1, 1, 3, 2]
    assert diff["rows"][0][0] == "."
    assert diff["rows"][1][1] == "-"
    assert diff["rows"][1][2] == "+"
    assert diff["rows"][2][3] == "*"

    same = diff_frames_ascii(fa, fa)
    assert same["changed_pixels"] == 0
    assert same["changed_bounds"] is None


def test_inspect_cli_grid_onion_and_diff_frames(tmp_path: Path) -> None:
    f0 = Canvas(8, 8)
    f1 = Canvas(8, 8)
    f0.set_pixel(2, 2, (255, 0, 0, 255))
    f1.set_pixel(3, 2, (255, 0, 0, 255))
    gif_path = tmp_path / "anim.gif"
    export_gif([f0, f1], gif_path, fps=8)

    onion_path = tmp_path / "onion.png"
    proc = _run_cli(
        "inspect",
        str(gif_path),
        "--grid-json",
        "--region",
        "1,1,4,4",
        "--onion",
        str(onion_path),
        "--onion-frame",
        "1",
        "--diff-frames",
        "0:1",
    )
    data = json.loads(proc.stdout)
    assert onion_path.exists()
    assert data["onion"] == str(onion_path.resolve())
    assert data["grid"]["width"] == 4
    assert data["grid"]["height"] == 4
    assert data["frame_diff"]["changed_pixels"] == 2
    assert data["frame_diff"]["changed_bounds"] == [2, 2, 3, 2]


def test_text_measure_only_matches_rendered_dimensions() -> None:
    metrics = measure_bitmap_text(
        "HELLO\nWORLD",
        font="5x7",
        outline="#140c1c",
        shadow="#000000",
        scale=3,
        padding=2,
    )
    img = render_bitmap_text(
        "HELLO\nWORLD",
        font="5x7",
        outline="#140c1c",
        shadow="#000000",
        scale=3,
        padding=2,
    )
    assert metrics["width"] == img.width
    assert metrics["height"] == img.height
    assert metrics["line_count"] == 2
    assert metrics["ink_bounds"] is not None

    proc = _run_cli("text", "PLAY", "--measure-only", "--scale", "2", "--json")
    cli_data = json.loads(proc.stdout)
    assert cli_data["ok"] is True
    assert cli_data["scale"] == 2
    assert cli_data["width"] == cli_data["native_width"] * 2


def test_knowledge_has_cold_read_review_topic() -> None:
    assert "cold-read-review" in KNOWLEDGE_TOPICS
    assert "pixelai ab compare" in KNOWLEDGE_TOPICS["generated-tells"]["body"]


def test_render_onion_ascii_marks_before_target_after_and_both() -> None:
    f0 = Canvas(5, 3)
    f1 = Canvas(5, 3)
    f2 = Canvas(5, 3)
    f0.set_pixel(0, 1, (255, 255, 255, 255))  # before only -> '<'
    f1.set_pixel(1, 1, (255, 255, 255, 255))  # target -> '#'
    f2.set_pixel(2, 1, (255, 255, 255, 255))  # after only -> '>'
    f0.set_pixel(3, 1, (255, 255, 255, 255))  # before + after -> '='
    f2.set_pixel(3, 1, (255, 255, 255, 255))

    res = render_onion_ascii([f0, f1, f2], target_index=1, before=1, after=1)
    assert res["target_frame"] == 1
    assert res["before_frames"] == [0]
    assert res["after_frames"] == [2]
    assert res["rows"][1] == "<#>=."

