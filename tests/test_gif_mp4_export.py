"""Tests for pixelai gif file_size_bytes reporting and --mp4 export."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from pixelai.canvas import Canvas
from pixelai.cli import main
from pixelai.exporter import export_png


def _make_frames(tmp_path: Path) -> list[str]:
    paths: list[str] = []
    for i, col in enumerate([(220, 60, 60, 255), (60, 180, 90, 255), (60, 110, 220, 255)]):
        c = Canvas(16, 16)
        c.draw_rect(3 + i, 3, 8, 8, col)
        p = tmp_path / f"f{i}.png"
        export_png(c, str(p))
        paths.append(str(p))
    return paths


def test_gif_reports_file_size_bytes(tmp_path: Path, capsys) -> None:
    frames = _make_frames(tmp_path)
    out_gif = tmp_path / "anim.gif"

    rc = main(["gif", *frames, "-o", str(out_gif), "--delay", "80", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["file_size_bytes"] == out_gif.stat().st_size
    assert payload["file_size_bytes"] > 0


def test_gif_mp4_missing_ffmpeg_raises_clear_error(tmp_path: Path, monkeypatch) -> None:
    frames = _make_frames(tmp_path)
    out_gif = tmp_path / "anim.gif"
    out_mp4 = tmp_path / "anim.mp4"

    monkeypatch.setattr(shutil, "which", lambda _name: None)
    with pytest.raises(RuntimeError, match="ffmpeg is required"):
        main(["gif", *frames, "-o", str(out_gif), "--mp4", str(out_mp4)])


@pytest.mark.parametrize("scale", [1, 4])
def test_gif_empty_beats_stay_in_one_stream(tmp_path: Path, scale: int) -> None:
    from PIL import Image
    from pixelai.exporter import export_gif

    red = Canvas(8, 8)
    red.set_pixel(1, 2, (255, 0, 0, 255))
    blue = Canvas(8, 8)
    blue.set_pixel(5, 6, (0, 0, 255, 255))
    blank = Canvas(8, 8)
    out = export_gif([red, blank, blue, blank], tmp_path / "beats.gif",
                     durations_ms=[60, 120, 90, 300], loop=2, scale=scale)
    assert out.read_bytes().count(b"GIF89a") == 1
    assert out.read_bytes().endswith(b";")
    with Image.open(out) as gif:
        assert gif.n_frames == 4
        assert gif.size == (8 * scale, 8 * scale)
        assert gif.info["loop"] == 2
        for idx, (duration, expected) in enumerate(
            zip([60, 120, 90, 300], [red, blank, blue, blank])
        ):
            gif.seek(idx)
            assert gif.info["duration"] == duration
            native = Image.new("RGBA", (8, 8))
            native.putdata(expected.pixels)
            scaled = native.resize(gif.size, Image.Resampling.NEAREST)
            assert gif.convert("RGBA").tobytes() == scaled.tobytes()
