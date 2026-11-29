"""Tests for `pixelai sheet`, `pixelai pack-frames`, and `pixelai gif` CLI commands."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.exporter import export_png


def _make_sample_frames(tmp_path: Path, count: int = 3) -> list[Path]:
    paths: list[Path] = []
    colors = [(220, 60, 60, 255), (60, 200, 90, 255), (70, 130, 240, 255)]
    for i in range(count):
        c = Canvas(16, 16)
        c.draw_rect(4 + i, 4, 6, 6, colors[i % len(colors)], filled=True)
        p = tmp_path / f"f{i}.png"
        export_png(c, p)
        paths.append(p)
    return paths


def test_cli_sheet_creates_labeled_preview(tmp_path: Path, capsys) -> None:
    frames = _make_sample_frames(tmp_path, 3)
    out = tmp_path / "preview.png"
    rc = main([
        "sheet",
        *[str(p) for p in frames],
        "-o", str(out),
        "--labels", "IDLE,WALK,JUMP",
        "--cols", "3",
        "--scale", "2",
        "--json",
    ])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True
    assert data["count"] == 3
    assert out.exists()
    with Image.open(out) as img:
        assert img.size == (data["width"], data["height"])
        assert img.width > 3 * 32


def test_cli_pack_frames_transparent_grid_and_meta(tmp_path: Path, capsys) -> None:
    frames = _make_sample_frames(tmp_path, 4)
    out = tmp_path / "packed.png"
    meta_path = tmp_path / "packed.json"
    rc = main([
        "pack-frames",
        *[str(p) for p in frames],
        "-o", str(out),
        "--cols", "2",
        "--pad", "2",
        "--meta", str(meta_path),
        "--json",
    ])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True
    assert data["cols"] == 2
    assert data["rows"] == 2
    assert data["sheet_w"] == 34
    assert data["sheet_h"] == 34
    assert meta_path.exists()
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert meta["count"] == 4
    with Image.open(out) as img:
        assert img.size == (34, 34)
        # Padding pixel between cells must remain transparent
        assert img.convert("RGBA").getpixel((16, 16))[3] == 0


def test_cli_gif_assembles_animated_gif(tmp_path: Path, capsys) -> None:
    frames = _make_sample_frames(tmp_path, 3)
    out = tmp_path / "anim.gif"
    rc = main([
        "gif",
        *[str(p) for p in frames],
        "-o", str(out),
        "--delay", "80",
        "--scale", "2",
        "--json",
    ])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True
    assert data["frames"] == 3
    assert data["width"] == 32
    assert data["height"] == 32
    assert out.exists()
    with Image.open(out) as img:
        assert getattr(img, "n_frames", 1) == 3


def test_cli_gif_delays_ping_pong_and_loop(tmp_path: Path, capsys) -> None:
    frames = _make_sample_frames(tmp_path, 4)
    out = tmp_path / "bounce.gif"
    rc = main([
        "gif",
        *[str(p) for p in frames],
        "-o", str(out),
        "--delays", "60,80,100,200",
        "--ping-pong",
        "--loop", "2",
        "--json",
    ])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True
    assert data["frames"] == 6
    assert data["durations_ms"] == [60, 80, 100, 200, 100, 80]
    assert data["ping_pong"] is True
    assert data["loop"] == 2
    with Image.open(out) as img:
        assert getattr(img, "n_frames", 1) == 6
        assert img.info.get("loop") == 2

