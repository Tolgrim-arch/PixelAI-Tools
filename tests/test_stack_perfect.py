"""Projection, loop and CLI safeguards for the stack cleanup pass."""

import json

import pytest
from PIL import Image

from pixelai.cli import main
from pixelai.stack_perfect import PixelPass

INK = (32, 57, 96, 255)
EMPTY = (0, 0, 0, 0)


def block():
    im = Image.new("RGBA", (12, 12))
    im.paste(INK, (3, 3, 9, 9))
    return im


def test_loop_wrap_and_protected_marks():
    clean = block()
    bad = clean.copy()
    bad.putpixel((5, 5), EMPTY)
    bad.putpixel((8, 6), (31, 54, 96, 255))
    bad.putpixel((2, 4), INK)
    bad.putpixel((10, 10), INK)
    bad.putpixel((7, 4), (255, 255, 255, 255))
    originals = [bad, clean, clean, clean, clean]
    policy = PixelPass("auto")
    repaired = policy.cycle(originals)
    assert policy.edits == {"edge_gap": 1, "shade_flash": 1, "edge_spike": 1}
    for xy in ((5, 5), (8, 6), (2, 4)):
        assert repaired[0].getpixel(xy) == clean.getpixel(xy)
    for xy in ((10, 10), (7, 4)):
        assert repaired[0].getpixel(xy) == bad.getpixel(xy)
    assert bad.getpixel((5, 5)) == EMPTY
    assert PixelPass("strict").cycle(originals)[0].getpixel((10, 10)) == EMPTY
    assert PixelPass("conservative").cycle(originals)[0].getpixel((2, 4)) == INK
    alternating = [bad, clean] * 3
    assert PixelPass("auto").cycle(alternating) == alternating


def test_permanent_hole_and_transparency():
    src = block()
    src.putpixel((5, 5), EMPTY)
    src.putpixel((5, 2), INK)
    assert PixelPass("auto").frame(src) == src
    diagnostic = PixelPass("diagnose")
    assert diagnostic.frame(src) == src
    assert not diagnostic.edits
    assert diagnostic.counts["pinhole"] == 1
    assert PixelPass("strict").frame(src) == block()
    src.putpixel((5, 4), (28, 30, 40, 128))
    assert PixelPass("strict").frame(src).getpixel((5, 5)) == EMPTY


def test_sample_backed_seams():
    im = block()
    im.putpixel((5, 5), EMPTY)
    im.putpixel((7, 7), EMPTY)
    mask = bytearray(144)
    PixelPass("auto").close_seams(im, {(5, 5): (1, INK, True)}, mask)
    assert mask[65] and im.getpixel((5, 5)) == INK
    assert im.getpixel((7, 7)) == EMPTY


def test_thin_line_and_no_invented_colors():
    src = Image.new("RGBA", (8, 4))
    src.paste(INK, (0, 0, 8, 1))
    for mode in ("off", "diagnose", "conservative"):
        assert not PixelPass(mode).resize(src, (8, 2)).getbbox()
    assert PixelPass("auto").resize(src, (8, 2)).getbbox() == (0, 0, 8, 1)
    assert {c for _, c in PixelPass("auto").resize(src, (8, 2)).getcolors()} == {
        EMPTY,
        INK,
    }


@pytest.mark.parametrize("size", [16, 32, 64])
def test_animated_exports(tmp_path, size):
    args = [
        "stack",
        "animate",
        "--clip",
        "walk",
        "--frames",
        "4",
        "--directions",
        "2",
        "--slot",
        str(size),
        "--scale",
        "1",
    ]
    base = tmp_path / "base"
    main(args + ["--preset", "compact", "--face", "anime", "-o", str(base)])
    for mode in ("diagnose", "auto"):
        out = tmp_path / mode
        main(
            args
            + [
                "--from-manifest",
                str(base / "rig.json"),
                "--pixel-perfect",
                mode,
                "-o",
                str(out),
            ]
        )
        info = json.loads((out / "animation.json").read_text())
        assert info["pixel_perfect"]["frames"] == 8
        if mode == "diagnose":
            assert not info["pixel_perfect"]["edits"]
            for file in ("sheet.png", "preview.gif"):
                assert (base / file).read_bytes() == (out / file).read_bytes()
        else:
            with Image.open(out / "sheet.png") as image:
                assert image.size == (4 * size, 2 * size)


def test_bake_and_rig(tmp_path):
    strip = tmp_path / "strip.png"
    src = Image.new("RGBA", (8, 4))
    src.paste(INK, (0, 0, 8, 1))
    src.save(strip)
    meta = tmp_path / "meta.json"
    main(
        [
            "stack",
            "bake",
            str(strip),
            "--slices",
            "1",
            "--directions",
            "1",
            "--scale",
            "1",
            "--pixel-perfect",
            "auto",
            "--meta",
            str(meta),
            "-o",
            str(tmp_path / "sheet.png"),
        ]
    )
    assert json.loads(meta.read_text())["pixel_perfect"]["edits"]["lost_coverage"] == 8
    main(
        [
            "stack",
            "rig",
            "tank",
            "-o",
            str(tmp_path / "rig"),
            "--directions",
            "4",
            "--bake",
            str(tmp_path / "tank.png"),
            "--pixel-perfect",
            "auto",
        ]
    )
    assert (tmp_path / "tank.png").exists()


@pytest.mark.parametrize("bump", [True, False])
def test_diagonal(bump):
    im = Image.new("RGBA", (11, 11))
    for x in range(11):
        for y in range(11):
            if x + y >= 10 + int(bump):
                im.putpixel((x, y), INK)
    bad = im.copy()
    bad.putpixel((5, 5), INK if bump else EMPTY)
    strict = PixelPass("strict")
    assert strict.frame(bad) == im
    assert strict.edits == {"diagonal": 1}
