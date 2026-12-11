import hashlib
from pathlib import Path
import subprocess
import sys

import pytest
from PIL import Image

from pixelai.canvas import Canvas
from pixelai.filters import dither_pairs

DARK = (100, 20, 40, 255)
LIGHT = (220, 100, 80, 255)
BRIDGE = (171, 62, 65, 255)


@pytest.mark.parametrize(("axis", "neighbor"), [("x", (3, 2)), ("y", (2, 3))])
def test_pairs_recolor_only_authored_opaque_targets(axis, neighbor):
    frame = Canvas(7, 7, fill=DARK)
    frame.set_pixel(*neighbor, LIGHT, z=2)
    frame.no_outline.add(2 + 2 * frame.width)
    original = frame.pixels.copy()
    out = dither_pairs(frame, [[2, 2]], BRIDGE, [DARK, LIGHT], axis)
    assert frame.pixels == original
    assert out.no_outline == frame.no_outline
    assert out.z_buffer == frame.z_buffer
    assert all(a[3] == b[3] for a, b in zip(frame.pixels, out.pixels))
    assert {(i % out.width, i // out.width) for i, (a, b)
            in enumerate(zip(frame.pixels, out.pixels)) if a != b} == {(2, 2), neighbor}


@pytest.mark.parametrize(("anchors", "bridge", "message"), [
    ([[0, 1]], BRIDGE, "inside an opaque region"),
    ([[1, 1], [2, 1]], BRIDGE, "overlapping target"),
    ([[1, 1]], (255, 255, 255, 255), "intermediate luminance"),
    ([[True, 2]], BRIDGE, "two integers"),
])
def test_dither_pairs_rejects_malformed_or_noisy_pairs(anchors, bridge, message):
    frame = Canvas(6, 6, fill=DARK)
    with pytest.raises(ValueError, match=message):
        dither_pairs(frame, anchors, bridge, [DARK, LIGHT])


def test_dither_pairs_rejects_an_unrelated_source_color():
    frame = Canvas(6, 6, fill=DARK)
    frame.set_pixel(2, 2, (5, 8, 12, 255))
    with pytest.raises(ValueError, match="not one of source_colors"):
        dither_pairs(frame, [[1, 2]], BRIDGE, [DARK, LIGHT])


def test_apple_v5_preserves_approved_rgba(tmp_path):
    spec = Path(__file__).resolve().parents[1] / "samples" / "manzana" / "manzana-v5.json"
    out = tmp_path / "apple.png"
    result = subprocess.run(
        [sys.executable, "-m", "pixelai", "render", str(spec), "-o", str(out), "--fresh", "--json"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    with Image.open(out) as im:
        assert im.size == (32, 32) and im.mode == "RGBA"
        assert hashlib.sha256(im.tobytes()).hexdigest() == (
            "6d6261dd9ea68276ff1adde16f18ab8265d64f0191204efc0f408250ebcc7199"
        )
