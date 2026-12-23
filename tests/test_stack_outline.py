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
