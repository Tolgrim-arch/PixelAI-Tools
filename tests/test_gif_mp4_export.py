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


def test_gif_keeps_every_color_of_the_png(tmp_path: Path) -> None:
    """A quantizer used to move near tones, so a GIF had fewer and other colors than its PNG."""
    from PIL import Image
    from pixelai.exporter import export_gif

    near = [(60 + k // 9, 120 + k % 9, 40 + k % 7, 255) for k in range(144)]
    frames = []
    for turn in range(3):
        frame = Canvas(12, 12)
        frame.pixels = near[turn:] + near[:turn]
        frame.pixels[5] = (0, 0, 0, 0)
        frames.append(frame)
    path = export_gif(frames, tmp_path / "near.gif")
    with Image.open(path) as image:
        for turn, frame in enumerate(frames):
            image.seek(turn)
            shown = image.convert("RGBA")
            assert [shown.getpixel((k % 12, k // 12)) for k in range(144)] == [p if p[3] else (*shown.getpixel((k % 12, k // 12))[:3], 0) for k, p in enumerate(frame.pixels)]


def test_gif_with_too_many_colors_is_still_reduced(tmp_path: Path) -> None:
    from PIL import Image
    from pixelai.exporter import export_gif

    frame = Canvas(20, 20)
    frame.pixels = [(k % 256, k // 2 % 256, 200, 255) for k in range(400)]
    with Image.open(export_gif([frame], tmp_path / "many.gif")) as image:
        assert 8 < len(image.convert("RGB").getcolors(1000)) <= 255


GRASS, FOAM, CLEAR = (111, 174, 75, 255), (240, 240, 230, 255), (0, 0, 0, 0)


@pytest.mark.parametrize("grounds", [(GRASS,) * 3, (GRASS, CLEAR, GRASS), (CLEAR, GRASS, CLEAR), (CLEAR,) * 3], ids=["opaque", "one clear", "one opaque", "clear"])
def test_gif_has_a_hole_only_where_the_frame_has_one(tmp_path: Path, grounds) -> None:
    """Pillow dropped the unused clear index and moved the rest, so the grass of a finished map became transparent."""
    from PIL import Image
    from pixelai.exporter import export_gif

    frames = []
    for k, ground in enumerate(grounds):
        frame = Canvas(16, 16)
        frame.pixels = [FOAM if x == 3 + 4 * k else ground for _ in range(16) for x in range(16)]
        frames.append(frame)
    with Image.open(export_gif(frames, tmp_path / "loop.gif")) as image:
        for k, frame in enumerate(frames):
            image.seek(k)
            shown = image.convert("RGBA")
            assert [pixel if pixel[3] else CLEAR for pixel in (shown.getpixel((i % 16, i // 16)) for i in range(256))] == frame.pixels
