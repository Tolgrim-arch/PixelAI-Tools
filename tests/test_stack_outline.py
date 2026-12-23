import json
from pathlib import Path

from PIL import Image
from pixelai.cli import main
from pixelai.stack_render import _apply_external_outline


def test_local_color_and_silhouette():
    source = Image.new("RGBA", (7, 5))
    source.putpixel((2, 2), (240, 240, 240, 255))
    source.putpixel((4, 2), (140, 140, 140, 255))
    mask = _apply_external_outline(source).getchannel("A").tobytes()
    for tone in ("neutral", "warm", "cool"):
        result = _apply_external_outline(source, tone=tone)
        assert result.getchannel("A").tobytes() == mask
        assert result.getpixel((2, 2)) == source.getpixel((2, 2))
        assert result.getpixel((4, 2)) == source.getpixel((4, 2))
        assert result.getpixel((3, 2)) == result.getpixel((5, 2))
        r, g, b, a = result.getpixel((1, 2))
        assert a == 255 and result.getpixel((5, 2))[0] < r < 240
        assert {"warm": r > g > b, "cool": r < g < b, "neutral": r == g == b}[tone]


def test_compact_override_is_export_only(tmp_path):
    args = ["stack", "animate", "--frames", "1", "-o", str(tmp_path)]
    main(args + ["--preset", "compact"])
    manifest = tmp_path / "rig.json"
    original = manifest.read_bytes()
    assert json.loads(original)["outline"] == "neutral"
    for tone in ("warm", "cool", "classic"):
        main(args + ["--from-manifest", str(manifest), "--outline", tone])
        assert json.loads((tmp_path / "animation.json").read_bytes())["outline"] == tone
        assert manifest.read_bytes() == original


def test_carve_and_bake_share_tone_without_painting_strips(tmp_path):
    def file(name):
        return str(tmp_path / name)

    main(
        [
            "stack",
            "ortho",
            "car",
            "-o",
            file("views.png"),
            "--width",
            "16",
            "--depth",
            "24",
            "--height",
            "12",
            "--scale",
            "2",
        ]
    )
    for tone in ("warm", "cool", "neutral"):
        strip = file(tone + ".png")
        opts = [
            "--slices",
            "12",
            "--directions",
            "4",
            "--outline",
            tone,
            "--gif-frames",
            "4",
        ]
        main(
            [
                "stack",
                "carve",
                file("views.png"),
                "-o",
                strip,
                "--dark-thresh",
                "0",
                "--bake",
                file("carved.png"),
                "--gif",
                file("carved.gif"),
                "--preview",
                file("preview-" + tone + ".png"),
                *opts,
            ]
        )
        main(
            [
                "stack",
                "bake",
                strip,
                "-o",
                file("baked-" + tone + ".png"),
                "--meta",
                file("meta.json"),
                "--gif",
                file("baked-" + tone + ".gif"),
                *opts,
            ]
        )
        assert json.loads((tmp_path / "meta.json").read_text())["outline"] == tone
        for ext in ("png", "gif"):
            assert (tmp_path / ("carved." + ext)).read_bytes() == (
                tmp_path / ("baked-" + tone + "." + ext)
            ).read_bytes()
    assert (
        len(
            {
                (tmp_path / (tone + ".png")).read_bytes()
                for tone in ("warm", "cool", "neutral")
            }
        )
        == 1
    )
    for pattern in ("preview-*.png", "baked-*.png", "baked-*.gif"):
        assert len({p.read_bytes() for p in tmp_path.glob(pattern)}) == 3


def test_rig_persists_tone_and_override_is_temporary(tmp_path):
    rig = tmp_path / "rig.json"
    main(["stack", "rig", "chest", "-o", str(tmp_path), "--outline", "cool"])
    for tone in ("warm", "cool"):
        main(
            [
                "stack",
                "rig",
                "--from-manifest",
                str(rig),
                "--bake",
                str(tmp_path / (tone + ".png")),
                "--gif",
                str(tmp_path / (tone + ".gif")),
                "--gif-frames",
                "4",
                *(["--outline", tone] if tone == "warm" else []),
            ]
        )
    assert json.loads(rig.read_text())["outline"] == "cool"
    for ext in ("png", "gif"):
        assert (tmp_path / ("warm." + ext)).read_bytes() != (
            tmp_path / ("cool." + ext)
        ).read_bytes()
