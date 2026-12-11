import json
from pathlib import Path
import subprocess
import sys

import pytest
from PIL import Image

from pixelai.tileqa import diagnose_tiles

ROOT = Path(__file__).resolve().parents[1]
RECIPE = ROOT / "samples/orilla-de-pizarra/shore.json"


def _cli(*args):
    return subprocess.run([sys.executable, "-m", "pixelai", *map(str, args)],
                          cwd=ROOT, capture_output=True, text=True, timeout=20)


def _draft(tmp_path, name, spec):
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return path


def _render(path, destination):
    ran = _cli("render", path, "--fresh", "-o", destination)
    assert ran.returncode == 0, ran.stderr
    with Image.open(destination) as decoded:
        return decoded.convert("RGBA")


def test_shore_fragments_preserve_every_join_and_mixed_tile_rim(tmp_path):
    spec = json.loads(RECIPE.read_text(encoding="utf-8"))
    settings = spec["ops"][0].pop("shore_fragments")
    off_file, on_file = tmp_path / "off.png", tmp_path / "on.png"
    baseline = _render(_draft(tmp_path, "base", spec), off_file)
    sample = _render(RECIPE, on_file)
    assert _render(RECIPE, tmp_path / "same.png").tobytes() == sample.tobytes()
    spec["ops"][0]["shore_fragments"] = {**settings, "density": 0}
    assert _render(_draft(tmp_path, "zero", spec), tmp_path / "zero.png").tobytes() == baseline.tobytes()
    changes = 0
    for mask in range(16):
        ox, oy = mask % 4 * 24, mask // 4 * 24
        points = set()
        for py in range(24):
            for px in range(24):
                before, after = (im.getpixel((ox+px, oy+py)) for im in (baseline, sample))
                if before != after:
                    assert mask not in (0, 15) and min(px, py, 23-px, 23-py) >= 2
                    assert before == (153, 121, 100, 255)
                    points.add((px, py))
        changes += len(points)
        while points:
            stack, count = [points.pop()], 0
            while stack:
                x, y = stack.pop()
                count += 1
                for q in ((x-1, y), (x+1, y), (x, y-1), (x, y+1)):
                    if q in points:
                        points.remove(q)
                        stack.append(q)
            assert count in (2, 3)
    assert changes > 0
    off = diagnose_tiles(off_file, tmp_path / "off", "wang16", 24)
    on = diagnose_tiles(on_file, tmp_path / "on", "wang16", 24)
    assert len(on["legal_seams"]) == 128 and on["legal_seams"] == off["legal_seams"]


@pytest.mark.parametrize("settings, reason", [
    ({"color":"chip","reach":1}, "reach must be an integer"),
    ({"color":"chip","density":True}, "density must be an integer"),
    ({"color":"#ab443322"}, "colors must be opaque"),
    ({"color":"chip","noise":12}, "unknown autotile.shore_fragments field"),
])
def test_shore_fragments_reject_bad_settings(tmp_path, settings, reason):
    spec = json.loads(RECIPE.read_text(encoding="utf-8"))
    spec["ops"][0]["shore_fragments"] = settings
    result = _cli("validate", _draft(tmp_path, "bad", spec), "--fresh")
    assert result.returncode != 0
    assert reason in result.stderr + result.stdout
