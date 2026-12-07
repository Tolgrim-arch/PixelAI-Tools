import json
from pathlib import Path
import subprocess
import sys

import pytest
from PIL import Image, ImageSequence

from pixelai.runner import run_frames
from pixelai.schema import build_json_schema


def cli(*args):
    return subprocess.run([sys.executable, "-m", "pixelai", *map(str, args)],
                          capture_output=True, text=True)


def rect(x, y, w, h, color="rojo"):
    return {"op": "rect", "x": x, "y": y, "w": w, "h": h, "color": color}


def spec(**kwargs):
    return {"width": 8, "height": 8, "style_profile": "pixelbot_craft", **kwargs}


def test_craft_outline_is_directional_and_keeps_holes_open():
    ops = [rect(2, 2, 4, 4), rect(3, 3, 2, 2, "transparent")]
    frame = run_frames(spec(ops=ops))[0][0]
    assert frame.get_pixel(3, 3)[3] == 0
    assert frame.get_pixel(3, 1)[3] == frame.get_pixel(3, 6)[3] == 255
    assert sum(frame.get_pixel(3, 1)[:3]) > sum(frame.get_pixel(3, 6)[:3])
    assert frame.get_pixel(2, 2) == (213, 80, 82, 255)
    legacy = run_frames({"width": 8, "height": 8, "style": "ext_outline",
                         "ops": [rect(2, 2, 4, 4, "#d55052"), ops[1]]})[0][0]
    assert legacy.get_pixel(3, 3)[3] == 255


def test_craft_auto_padding_is_shared_and_can_be_disabled():
    frames = [{"ops": [rect(2, 2, 3, 3)]}, {"ops": [rect(0, 2, 3, 3)]}]
    auto, _ = run_frames(spec(frames=frames))
    assert [(f.width, f.height) for f in auto] == [(10, 10), (10, 10)]
    fixed, _ = run_frames(spec(frames=frames, auto_pad=False))
    assert [(f.width, f.height) for f in fixed] == [(8, 8), (8, 8)]
    assert "clipped" in fixed[1].warnings[0]


def test_craft_color_budget_warns_without_modifying_pixels(tmp_path):
    s = spec(style="lineless", craft={"max_colors": 1},
             ops=[rect(2, 2, 4, 4), rect(3, 3, 1, 1, "coral")])
    p = tmp_path / "sprite.json"
    p.write_text(json.dumps(s), encoding="utf-8")
    out = tmp_path / "sprite.png"
    r = cli("render", p, "-o", out, "--json")
    assert r.returncode == 0, r.stderr
    assert "2 visible colors" in json.loads(r.stdout)["warnings"][0]
    with Image.open(out) as im:
        assert im.getpixel((3, 3)) == (239, 112, 86, 255)
        assert im.getpixel((2, 1))[3] == 0


@pytest.mark.parametrize(("ops", "reason"), [
    ([rect(3, 3, 1, 1, "coral"), rect(4, 3, 1, 1, "hoja")], "subpixel_budget=1"),
    ([rect(1, 3, 1, 1, "coral")], "alpha silhouette changed"),
])
def test_craft_rejects_mutations_before_export(tmp_path, ops, reason):
    s = spec(style="lineless", ops=[rect(2, 2, 4, 4)],
             frames=[{"name": "base"}, {"name": "mutated", "ops": ops}],
             craft={"subpixel_budget": 1})
    p = tmp_path / "bad.json"
    p.write_text(json.dumps(s), encoding="utf-8")
    out = tmp_path / "bad.gif"
    result = cli("render", p, "-o", out)
    assert result.returncode == 1
    assert reason in result.stderr and "mutated" in result.stderr
    assert not out.exists()


def test_craft_cli_guide_schema_and_apple(tmp_path):
    guide = cli("guide", "--craft").stdout
    for required in ("pixelbot13", "concentric rings", "inner shadow boundary", "smooth skin",
                     "1x first", "samples/bistec/32-v2/README.md", "dither_pairs",
                     "visual hierarchy", "detail budget", "check value separation in grayscale",
                     "can a viewer identify the subject"):
        assert required in guide
    props = build_json_schema()["properties"]
    assert "pixelbot_craft" in props["style_profile"]["enum"]
    assert "subpixel_budget" in props["craft"]["properties"]
    assert props["craft"]["properties"]["pixel_perfect"]["default"] is True
    assert props["craft"]["properties"]["lock_canvas_size"]["default"] is False
    source = Path(__file__).resolve().parents[1] / "samples" / "manzana"
    still, gif = tmp_path / "v3.png", tmp_path / "v3.gif"
    for specfile, out in [("manzana-v3.json", still), ("manzana-v3-brillo.json", gif)]:
        r = cli("render", source / specfile, "-o", out, "--json")
        assert r.returncode == 0, r.stderr
        assert json.loads(r.stdout)["warnings"] == []
    with Image.open(still) as original, Image.open(gif) as animated:
        frames = [im.convert("RGBA") for im in ImageSequence.Iterator(animated)]
        assert len(frames) == 4
        assert frames[0].tobytes() == original.tobytes()
        assert all(im.getchannel("A").tobytes() == original.getchannel("A").tobytes()
                   for im in frames)
        reference = original.tobytes()
        data = [im.tobytes() for im in frames]
        assert max(sum(raw[i:i + 4] != reference[i:i + 4]
                       for i in range(0, len(reference), 4)) for raw in data) == 3


@pytest.mark.parametrize("option", ["pixel_perfect", "lock_canvas_size"])
def test_craft_requires_real_booleans(option):
    with pytest.raises(ValueError, match=rf"craft\.{option} must be a boolean"):
        run_frames(spec(craft={option: "false"}))


@pytest.mark.parametrize("command", ["validate", "render"])
def test_pixel_perfect_checks_final_alpha_in_each_frame(tmp_path, command):
    s = spec(
        style="lineless",
        frames=[
            {"name": "solid", "ops": [rect(2, 3, 1, 1)]},
            {"name": "translucent", "ops": [rect(2, 3, 1, 1, "#ff663388")]},
        ],
    )
    p = tmp_path / "sprite.json"
    p.write_text(json.dumps(s), encoding="utf-8")
    out = tmp_path / "sprite.png"
    args = [command, p, *(["-o", out] if command == "render" else [])]
    result = cli(*args)
    assert result.returncode == 1
    assert "translucent" in result.stderr
    assert "alpha 0 or 255" in result.stderr
    assert "136 at (2, 3)" in result.stderr
    assert not out.exists()
    s["craft"] = {"pixel_perfect": False}
    p.write_text(json.dumps(s), encoding="utf-8")
    result = cli(*args)
    assert result.returncode == 0, result.stderr
    assert run_frames(s)[0][1].get_pixel(2, 3) == (255, 102, 51, 136)


def test_craft_rejects_partial_alpha_added_by_post_processing():
    s = spec(style="lineless", ops=[rect(2, 2, 3, 3, "#d55052")],
             post=[{"op": "drop_shadow", "dx": 1, "dy": 1, "color": "#30152680"}])
    with pytest.raises(ValueError, match="pixel-perfect output requires alpha"):
        run_frames(s)
    s.pop("style_profile")
    frame = run_frames(s)[0][0]
    assert any(0 < p[3] < 255 for p in frame.pixels)


def test_craft_can_lock_canvas_size_without_disabling_auto_pad_globally():
    s = spec(ops=[rect(0, 2, 3, 3)], craft={"lock_canvas_size": True})
    with pytest.raises(ValueError, match="craft.lock_canvas_size expects 8x8, got 10x10"):
        run_frames(s)
    s["ops"] = [rect(2, 2, 3, 3)]
    frame = run_frames(s)[0][0]
    assert (frame.width, frame.height) == (8, 8)


def test_approved_steak_v2_recipes_match_the_sheet_and_native_pngs(tmp_path):
    root = Path(__file__).resolve().parents[1] / "samples" / "bistec" / "32-v2"
    order = ["crudo", "jugoso", "a-punto", "bien-cocido"]
    alpha_masks = set()
    variants = set()
    with Image.open(root / "bistec-spritesheet.png") as sheet:
        assert sheet.size == (128, 32)
        for i, name in enumerate(order):
            recipe = root / f"{name}.json"
            data = json.loads(recipe.read_text(encoding="utf-8"))
            assert data["craft"]["pixel_perfect"] is True
            assert data["craft"]["lock_canvas_size"] is True
            out = tmp_path / f"{name}.png"
            result = cli("render", recipe, "-o", out, "--fresh", "--json")
            assert result.returncode == 0, result.stderr
            assert not json.loads(result.stdout)["warnings"]
            with Image.open(out) as rendered, Image.open(root / f"{name}.png") as approved:
                frame = rendered.convert("RGBA")
                assert frame.size == (32, 32)
                assert set(frame.getchannel("A").tobytes()) == {0, 255}
                assert frame.tobytes() == approved.convert("RGBA").tobytes()
                assert frame.tobytes() == sheet.crop((32 * i, 0, 32 * (i + 1), 32)).convert("RGBA").tobytes()
                alpha_masks.add(frame.getchannel("A").tobytes())
                variants.add(frame.tobytes())
    assert len(alpha_masks) == 1
    assert len(variants) == 4


def test_steak_selective_ink_only_shades_the_original_exposed_edge(tmp_path):
    root = Path(__file__).resolve().parents[1] / "samples" / "bistec"
    study = root / "estudio-borde"
    recipe = study / "jugoso.json"
    spec = json.loads(recipe.read_text(encoding="utf-8"))
    out = tmp_path / "jugoso.png"
    result = cli("render", recipe, "-o", out, "--fresh", "--json")
    assert result.returncode == 0, result.stderr
    assert not json.loads(result.stdout)["warnings"]

    with Image.open(out) as rendered, Image.open(study / "jugoso.png") as saved, Image.open(root / "32-v2" / "jugoso.png") as original:
        rgba = rendered.convert("RGBA")
        assert rgba.tobytes() == saved.convert("RGBA").tobytes()
        mask = rgba.getchannel("A")
        assert mask.size == (32, 32)
        assert mask.tobytes() == original.convert("RGBA").getchannel("A").tobytes()
        ink = bytes.fromhex(spec["palette"]["ink"][1:]) + b"\xff"
        occupied = {(x, y) for y in range(32) for x in range(32) if mask.getpixel((x, y))}
        perimeter = {(x, y) for x, y in occupied if
                     any(p not in occupied for p in ((x-1, y), (x+1, y), (x, y-1), (x, y+1)))}
        drawn = {(x, y) for x, y in occupied if bytes(rgba.getpixel((x, y))) == ink}
        assert drawn and drawn < perimeter
        assert all(y >= 18 for _, y in drawn)

        # The transition can recolor the exposed edge, not the fill or alpha.
        assert spec["layers"][-1]["name"] == "transicion_del_borde"
        before = run_frames({**spec, "layers": spec["layers"][:-1]})[0][0]
        changed = {(x, y) for y in range(32) for x in range(32)
                   if rgba.getpixel((x, y)) != before.get_pixel(x, y)}
        assert changed and changed <= perimeter
