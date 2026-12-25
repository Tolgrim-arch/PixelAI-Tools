import json
from pathlib import Path
from PIL import Image
import pytest
from pixelai.cli import main
from pixelai.tile_courses import Course, MASKS, MODES, normalize
from pixelai.tile_trials import split, diagnostics, render_field, legal_blob_pairs
from pixelai.tile_paint import atlas, shape


def test_blob47(tmp_path):
    assert len(MASKS) == 47
    assert normalize(170) == 0 and normalize(255) == 255
    assert len(legal_blob_pairs()) == 338
    c = Course("blob47", 16)
    tiles = split(atlas(c, 0), c)
    assert diagnostics(c, [tiles], tmp_path)["edge_alerts"] == 0
    tiles[46].putpixel((0, 8), (0, 0, 0, 0))
    qa = diagnostics(c, [tiles], tmp_path)
    assert qa["edge_alerts"] and qa["footprint_alerts"] == 1


@pytest.mark.parametrize("mode", MODES)
def test_linked_loop(mode):
    c = Course(mode, 16)
    assert c.pose(0) == c.pose(1)
    for i, p in enumerate(c.path):
        assert c.path[i - 1] in c.links[p]
    if mode == "iso":
        assert {c.z[p] for p in c.path} == {0, 1, 2}
    if mode == "hex":
        assert max(map(len, c.links.values())) == 6
    if mode in ("interior", "dungeon"):
        assert any(c.token(p) == "D" for p in c.path)
    image, depth = render_field(c, split(atlas(c, 0), c), 0, True, False)
    assert image.size == depth.size
    if mode == "dungeon":
        assert depth.getbbox()


@pytest.mark.parametrize("mode", ["iso", "hex"])
@pytest.mark.parametrize("n", [8, 12, 16, 24, 48])
def test_lattice(mode, n):
    c = Course(mode, n)
    mask = shape(c.tw, c.th, mode)
    counts = {}
    for p in c.cells:
        x, y = c.center(p)
        for v in range(c.th):
            for u in range(c.tw):
                if mask.getpixel((u, v)):
                    q = (x + u - c.tw // 2, y + v - c.th // 2)
                    counts[q] = counts.get(q, 0) + 1
    assert max(counts.values()) == 1
    x, y = c.center((5, 5))
    assert all(
        (i, j) in counts for i in range(x - n, x + n) for j in range(y - n, y + n)
    )


def test_cliff():
    with pytest.raises(ValueError, match="No walkable"):
        Course(
            "iso", 16, dict(rows=["..."], heights=[[0, 3, 0]], stops=[[0, 0], [2, 0]])
        )


def test_replacement_and_html(tmp_path):
    tile = tmp_path / "water.gif"
    a, b = [Image.new("RGB", (16, 16), color) for color in ("green", "blue")]
    a.save(tile, save_all=True, append_images=[b], duration=80)
    dest = tmp_path / "review"
    assert (
        main(
            [
                "tileplay",
                str(tile),
                "--mode",
                "blob47",
                "--replace",
                "47",
                "--actor",
                str(tile),
                "--frames",
                "16",
                "--scale",
                "1",
                "-o",
                str(dest),
            ]
        )
        == 0
    )
    report = json.loads((dest / "map.json").read_text())
    assert report["qa"]["changed_tiles"] == [1, 1]
    assert (dest / "play.html").is_file()
    with Image.open(dest / "walk.gif") as gif:
        assert gif.n_frames == 16


@pytest.mark.parametrize("mode", MODES)
def test_surface_pass_respects_imported_art(mode):
    c = Course(mode, 16)
    tiles = split(atlas(c, 0), c)
    before = [im.tobytes() for im in tiles]
    raw, _ = render_field(c, tiles, 0, False, False)
    painted, _ = render_field(c, tiles, 0, True, False)
    assert painted.tobytes() != raw.tobytes()
    assert render_field(c, tiles, 0, True, False)[0].tobytes() == painted.tobytes()
    assert render_field(c, tiles, 0, False, False)[0].tobytes() == raw.tobytes()
    assert before == [im.tobytes() for im in tiles]


def test_palette_preserves_small_color_accents():
    from pixelai.tile_trials import course_palette

    bank = Image.new("RGB", (128, 128))
    bank.putdata([(60 + i % 110, 25 + i % 59, 32 + i % 35) for i in range(128 * 128)])
    accents = [(33, 70, 65), (103, 126, 79), (32, 195, 134)]
    for x, c in enumerate(accents):
        bank.putpixel((x, 0), c)
    p = course_palette(bank)
    result = bank.quantize(palette=p, dither=Image.Dither.NONE).convert("RGB")
    for x, c in enumerate(accents):
        assert max(abs(a - b) for a, b in zip(result.getpixel((x, 0)), c)) <= 8
    assert p.getpalette() == course_palette(bank).getpalette()
