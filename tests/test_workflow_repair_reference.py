import json
from pathlib import Path
import subprocess
import sys

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]


def _run(source, output, *flags):
    return subprocess.run([sys.executable, "-m", "pixelai", "workflow", "repair-reference",
                           str(source), "-o", str(output), *map(str, flags), "--json"],
                          cwd=ROOT, capture_output=True, text=True, timeout=20)


def test_repair_reference_rejects_uncertain_scale_before_writing(tmp_path):
    src, output = tmp_path / "unclear.jpg", tmp_path / "unresolved"
    Image.new("RGB", (75, 50), "#796650").save(src)
    original = src.read_bytes()
    result = _run(src, output)
    assert result.returncode != 0
    assert "no smaller grid was reconstructed" in result.stderr
    assert not output.exists()
    assert src.read_bytes() == original


def test_repair_reference_recovers_known_still_grid_and_transparency(tmp_path):
    src, output = tmp_path / "scaled.png", tmp_path / "repaired"
    sprite = Image.new("RGB", (12, 10), "#70abc5")
    sprite.paste("#cf723a", (3, 2, 9, 8))
    sprite.resize((48, 40), Image.Resampling.BILINEAR).save(src)
    result = _run(src, output, "--native-size", 12, 10)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "review_manual_grid"
    assert report["normalize"]["output_size"] == [12, 10]
    assert report["artistic_approval"] is False
    assert report["files"]["sprite_proposal"] == "sprite.png"
    with Image.open(output / "sprite.png") as cleaned:
        assert cleaned.size == sprite.size
        assert cleaned.getpixel((0, 0))[3] == 0
        assert cleaned.getpixel((5, 5))[3] == 255


def test_repair_reference_never_flattens_gif_or_accepts_source_size(tmp_path):
    src, regions, output = (tmp_path / n for n in ("sheet.gif", "regions.json", "repaired"))
    a = Image.new("RGB", (12, 10), "#70abc5")
    a.paste("#cf723a", (3, 2, 9, 8))
    b = a.copy()
    b.putpixel((6, 4), (196, 108, 48))
    a = a.resize((36, 30), Image.Resampling.NEAREST)
    b = b.resize((36, 30), Image.Resampling.NEAREST)
    a.save(src, save_all=True, append_images=[b], duration=[60, 80], loop=0)
    without_selection = _run(src, output)
    assert without_selection.returncode != 0 and "choose --frame and --regions" in without_selection.stderr
    regions.write_text(json.dumps({"piece": [0, 0, 36, 30]}))
    result = _run(src, output, "--frame", 0, "--regions", regions)
    assert result.returncode != 0 and "smaller reconstructed grid" in result.stderr
    assert not output.exists()
    regions.write_text(json.dumps({"piece": {"crop": [0, 0, 36, 30], "native_size": [12, 10]}}))
    result = _run(src, output, "--frame", 1, "--regions", regions)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["source_frame"] == 1
    assert report["outputs"]["piece"]["cleanup"]["output_size"] == [12, 10]
    with Image.open(output / "piece.png") as cleaned:
        assert cleaned.n_frames == 1 and cleaned.getpixel((0, 0))[3] == 0
