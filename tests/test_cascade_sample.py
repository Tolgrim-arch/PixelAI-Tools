"""Exercise the waterfall recipe through the public delivery command."""
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageSequence

from pixelai.animation_qa import analyze


SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "cascada"


def test_native_waterfall_sample_is_reproducible_and_loops_cleanly(tmp_path):
    exported = tmp_path / "cascada.gif"
    run = subprocess.run(
        [sys.executable, "-m", "pixelai", "render", str(SAMPLE / "cascada.json"),
         "--qa-strict", "-o", str(exported)],
        capture_output=True, text=True, check=False,
    )
    assert run.returncode == 0, run.stderr
    report, clips, _ = analyze(exported, profile="vfx", strict=True)
    assert report["gate_passed"] and not report["issues"]
    clip, = clips
    assert clip.loop
    frames = [frame.image for frame in clip.frames]
    assert [frame.duration for frame in clip.frames] == [90] * 8
    assert {f.size for f in frames} == {(32, 36)}
    assert len({f.tobytes() for f in frames}) == 8
    # Pin the still lip independently of the moving face and spray.
    assert len({f.crop((5, 2, 29, 9)).tobytes() for f in frames}) == 1
    assert len({f.crop((11, 10, 19, 24)).tobytes() for f in frames}) == 8
    with Image.open(SAMPLE / "cascada.gif") as reference:
        assert [f.tobytes() for f in frames] == [
            f.convert("RGBA").tobytes() for f in ImageSequence.Iterator(reference)
        ]


def test_gallery_scale_keeps_native_qa_and_exact_exported_pixels(tmp_path):
    def render(output, sheet, *extra):
        r = subprocess.run(
            [sys.executable, "-m", "pixelai", "render", str(SAMPLE / "cascada.json"),
             "--qa-strict", "--json", "--qa-sheet", str(sheet), "-o", str(output), *extra],
            capture_output=True, text=True,
        )
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout)

    native, enlarged = tmp_path / "native.gif", tmp_path / "enlarged.gif"
    qa1, qa4 = tmp_path / "qa1.png", tmp_path / "qa4.png"
    report1 = render(native, qa1)
    report4 = render(enlarged, qa4, "--gif-scale", "4")
    assert "gif_preview" not in report1
    assert (report4["width"], report4["height"]) == (32, 36)
    assert report4["gif_preview"] == {"scale": 4, "width": 128, "height": 144}
    assert report4["animation_qa"] == report1["animation_qa"]
    assert qa1.read_bytes() == qa4.read_bytes()

    with Image.open(native) as base, Image.open(enlarged) as zoomed:
        assert base.info["loop"] == zoomed.info["loop"] == 0
        for original, enlarged_frame in zip(ImageSequence.Iterator(base), ImageSequence.Iterator(zoomed), strict=True):
            assert original.info["duration"] == enlarged_frame.info["duration"] == 90
            expected = original.convert("RGBA").resize((128, 144), Image.Resampling.NEAREST)
            assert enlarged_frame.convert("RGBA").tobytes() == expected.tobytes()
