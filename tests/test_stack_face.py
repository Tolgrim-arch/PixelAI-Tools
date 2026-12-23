from PIL import Image
import pytest
from pixelai.cli import main

INK = (43, 32, 57, 255)
BLUE = {(35, 138, 255, 255), (16, 65, 120, 255), (134, 191, 255, 255)}


def pixels(tile, colors):
    return {
        (x, y)
        for y in range(tile.height)
        for x in range(tile.width)
        if tile.getpixel((x, y)) in colors
    }


def test_face_native_slots_and_blink(tmp_path):
    args = [
        "stack",
        "animate",
        "-o",
        str(tmp_path),
        "--clip",
        "idle",
        "--angle",
        "0",
        "--frames",
        "8",
        "--compact-detail",
    ]
    for size, width, height in ((16, 1, 1), (32, 1, 2), (64, 3, 4)):
        source = (
            ["--preset", "compact", "--face", "anime", "--blink"]
            if size == 16
            else ["--from-manifest", str(tmp_path / "rig.json")]
        )
        main(args + source + ["--slot", str(size)])
        with Image.open(tmp_path / "sheet.png") as sheet:
            for i in range(8):
                tile = sheet.crop((size * i, 0, size * (i + 1), size))
                pupils = pixels(tile, {(0, 0, 0, 255)})
                eyes = pixels(tile, BLUE) | pupils
                if i == 5:
                    assert not eyes
                    continue
                xs = sorted({x for x, y in eyes})
                top = min(y for x, y in eyes)
                assert len(xs) == 2 * width
                assert xs[width] > xs[width - 1] + 1
                assert eyes == {(x, y) for x in xs for y in range(top, top + height)}
                if size == 64:
                    assert pupils == {
                        (x, y) for x in (xs[1], xs[4]) for y in (top + 1, top + 2)
                    }
                else:
                    assert not pupils
                assert all(tile.getpixel((x, top - 1)) == INK for x in xs)


def test_view_occlusion_and_override(tmp_path):
    args = [
        "stack",
        "animate",
        "-o",
        str(tmp_path),
        "--clip",
        "idle",
        "--angle",
        "0",
        "--directions",
        "4",
        "--frames",
        "1",
    ]
    main(args + ["--preset", "compact", "--face", "anime"])
    rig = tmp_path / "rig.json"
    original = rig.read_bytes()
    with Image.open(tmp_path / "sheet.png") as sheet:
        assert len(pixels(sheet.crop((0, 0, 48, 64)), BLUE)) == 12
        assert not pixels(sheet.crop((0, 128, 48, 192)), BLUE)
    main(
        args
        + ["--from-manifest", str(rig), "--iris", "ff9933", "--expression", "serious"]
    )
    with Image.open(tmp_path / "sheet.png") as sheet:
        assert pixels(sheet, {(255, 153, 51, 255)})
        assert not pixels(sheet, BLUE)
    assert rig.read_bytes() == original
    with pytest.raises(SystemExit):
        main(args + ["--from-manifest", str(rig), "--iris", "wrong"])


def test_neutral_gaze_has_outer_whites_and_inner_irises(tmp_path):
    main(
        [
            "stack",
            "animate",
            "--preset",
            "compact",
            "--face",
            "anime",
            "--angle",
            "0",
            "--frames",
            "1",
            "-o",
            str(tmp_path),
        ]
    )
    with Image.open(tmp_path / "sheet.png") as sheet:
        eyes = pixels(sheet, BLUE)
        xs = sorted({x for x, y in eyes})
        y = min(y for x, y in eyes)
        white = (255, 255, 255, 255)
        for x, side in [(xs[0], -1), (xs[-1], 1)]:
            for step in (1, 2):
                assert sheet.getpixel((x + side * step, y + 1)) == white
                assert sheet.getpixel((x + side * step, y - 1)) == INK
        for x in range(xs[1] + 1, xs[2]):
            assert sheet.getpixel((x, y + 1)) not in BLUE | {white, INK}
