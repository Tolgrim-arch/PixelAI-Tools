"""Round-trip visible paint, registration, playback and game files."""

import json

from PIL import Image, features
import pytest

from pixelai.animation_qa import analyze
from pixelai.atlas_reader import Atlas
from pixelai.cli import main
from pixelai.manifest import load_manifest
from pixelai.sprite_document import Sprite
from pixelai.sprite_output import export_sprite, proof
from pixelai.sprite_source import load_source


def moving():
    images = []
    for x in (1, 3):
        image = Image.new("RGBA", (8, 8))
        image.paste("gold", (x, 2, x + 3, 6))
        images.append(image)
    records = [{"pivot": [4, 7], "duration_ms": 93, "sockets": {"hand": [3, 3]}, "contacts": ["hand"]},
               {"pivot": [3, 7], "duration_ms": 117, "events": ["release"], "sockets": {"hand": [5, 3]}}]
    return Sprite.from_atlas(Atlas(images, records, {"lift": {"frames": [0, 1], "loop": False}}), "lift")


def test_shared_paint_and_exact_boundary(tmp_path):
    sprite = moving()
    assert len(sprite.images) == 1
    assert sprite.sample("lift", 92)[0] == 0
    assert sprite.sample("lift", 93)[0] == 1
    assert sprite.sample("lift", 700)[0] == 1
    sprite.clips["lift"]["loop"] = True
    assert sprite.sample("lift", 210)[0] == 0
    first = sprite.save(tmp_path / "source")
    moved = tmp_path / "moved"
    first.parent.rename(moved)
    read = Sprite.load(moved)
    assert read.flatten(0).getbbox() == (1, 2, 4, 6)
    assert read.flatten(1).getbbox() == (3, 2, 6, 6)
    assert read.summary()["unique_images"] == 1
    with pytest.raises(ValueError, match="already exists"):
        read.save(moved)


def test_anchors_repeat_and_clip_order_survive_both_exports(tmp_path):
    sprite = moving()
    sprite.clips["lift"]["frames"].append(0)
    result = export_sprite(sprite, tmp_path / "game")
    assert result["verified"]
    sheet, report = load_source(tmp_path / "game/sheet.json")
    data, _ = load_manifest(tmp_path / "game/runtime.json")
    assert data["clips"]["lift"]["frames"] == ["0", "1", "0"]
    assert report["pivots"] == [[4, 7], [3, 7]]
    assert sheet.records[0]["sockets"] == {"hand": [3, 3]}
    assert sheet.records[0]["contacts"] == ["hand"]
    assert data["frames"][1]["events"] == ["release"]
    assert analyze(tmp_path / "game/sheet.json")[0]["clips"][0]["duration_ms"] == 303
    assert all(not any(key in frame for key in ("layers", "image")) for frame in data["frames"])
    assert 'path="sheet.png"' in (tmp_path / "game/sheet.tres").read_text()


def test_no_publish_on_invalid_frame_or_bad_source_ref(tmp_path):
    sprite = moving()
    path = sprite.save(tmp_path / "art")
    sprite.frames[0]["layers"][0]["at"] = [-1, 0]
    with pytest.raises(ValueError, match="clipped"):
        export_sprite(sprite, tmp_path / "broken")
    assert not (tmp_path / "broken").exists()
    sprite.frames[0]["layers"][0]["image"] = "../outside.png"
    path.write_text(json.dumps(sprite.data))
    with pytest.raises(ValueError, match="ink folder"):
        Sprite.load(path)


@pytest.mark.parametrize("suffix", ["webp", "apng", "gif"])
def test_real_animation_proof(tmp_path, suffix):
    if suffix == "webp" and not features.check("webp"):
        pytest.skip("Pillow without WebP support")
    path = tmp_path / f"test.{suffix}"
    result = proof(moving(), path)
    assert not result["approved"]
    _, clips, _ = analyze(path)
    clip = clips[0]
    assert not clip.loop
    assert [frame.duration for frame in clip.frames] == ([90, 120] if suffix == "gif" else [93, 117])
    assert clip.frames[1].image.getbbox() == (3, 2, 6, 6)


def test_empty_vfx_exposure_never_disappears(tmp_path):
    sprite = moving()
    sprite.frames[1]["layers"][0]["visible"] = False
    result = export_sprite(sprite, tmp_path / "export", godot=False)
    assert result["warnings"] and not (tmp_path / "export/runtime.json").exists()
    assert len(load_source(tmp_path / "export/sheet.json")[0].images) == 2
    assert not (tmp_path / "export/sheet.tres").exists()


def test_import_layered_clip_and_read_proof(tmp_path, capsys):
    source, layer = tmp_path / "body.png", tmp_path / "hat.png"
    base = Image.new("RGBA", (16, 8), "blue")
    base.save(source)
    hat = Image.new("RGBA", (8, 8))
    hat.putpixel((2, 4), (200, 0, 90, 255))
    hat.save(layer)
    dest = tmp_path / "actor"
    assert main(["sprite", "import", str(source), "--cell", "8", "8", "--ms", "75", "--clip", "hop",
                 "--layer", f"hat={layer}", "-o", str(dest), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["unique_images"] == 2 and report["layer_uses"] == 4
    assert main(["sprite", "info", str(dest), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["layers"] == ["hat", "paint"]
    output = tmp_path / "held.png"
    assert main(["sprite", "proof", str(dest), "--at-ms", "75", "-o", str(output), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["frame"] == 1
    with Image.open(output) as held:
        assert held.getpixel((2, 4)) == (200, 0, 90, 255)
    assert main(["sprite", "export", str(dest), "--columns", "1", "-o", str(tmp_path / "game")]) == 0
    with Image.open(tmp_path / "game/sheet.png") as sheet:
        assert sheet.size == (8, 16)
    assert main(["sprite", "proof", str(dest), "-o", str(tmp_path / "film.png")]) == 0
