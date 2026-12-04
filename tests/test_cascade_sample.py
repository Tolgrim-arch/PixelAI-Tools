"""Exercise the waterfall recipe through the public delivery command."""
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
