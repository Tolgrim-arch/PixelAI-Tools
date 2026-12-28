"""Terrain, scenery and backdrops: tiles must meet, requests must reach the right generator, exports must load."""

import json
import xml.etree.ElementTree as ET

from PIL import Image
import pytest

from pixelai.backdrop import KINDS as BACKDROPS
from pixelai.cli import main
from pixelai import scenery_art as art
from pixelai.color import parse_color
from pixelai.ground import GROUNDS, tones_of
from pixelai.ground_tiles import CORNERS, paint_map, paint_tile
from pixelai.runner import run_spec
from pixelai.scenery import KINDS as PROPS, OUTDOORS, WOOD
from pixelai.tone_ramp import to_oklch
from pixelai.world_request import pair_in, route_of, world_spec


def render(op, w, h):
    canvas = run_spec({"width": w, "height": h, "style": "lineless", "auto_pad": False, "ops": [op]})
    image = Image.new("RGBA", (w, h))
    image.putdata([tuple(canvas.get_pixel(x, y)) for y in range(h) for x in range(w)])
    return image


def ring(tile, n):
    return [tile[y * n + x] for y in range(n) for x in range(n) if min(x, y, n - 1 - x, n - 1 - y) == 0]


@pytest.mark.parametrize("ground", sorted(GROUNDS))
def test_versions_of_a_full_tile_share_their_border(ground):
    tiles = [paint_tile(ground, None, 16, variant=v, seed=3) for v in range(4)]
    assert all(ring(tile, 16) == ring(tiles[0], 16) for tile in tiles)
    assert tiles[0] == paint_tile(ground, None, 16, seed=3)


@pytest.mark.parametrize("upper,lower", [("grass", "water"), ("sand", "sea"), ("cobble", "dirt"), ("planks", "water"), ("snow", "ice"), ("slabs", "dirt"), ("brick", "sand")])
def test_joins_are_as_calm_as_the_inside_of_a_tile(upper, lower):
    """Mean color step across every legal left-right join, against the busiest column inside the tiles."""
    n = 16
    tiles = {mask: paint_tile(upper, lower, n, mask) for mask in range(16)}
    has = lambda mask, k: bool(mask & CORNERS[k][0])  # noqa: E731

    def step(a, b):
        return sum(abs(p - q) for p, q in zip(a[:3], b[:3]))
    across, inside = [], [0] * (n - 1)
    for a, left in tiles.items():
        for b, right in tiles.items():
            if has(a, 1) == has(b, 0) and has(a, 2) == has(b, 3):
                across += [step(left[y * n + n - 1], right[y * n]) for y in range(n)]
        for x in range(n - 1):
            inside[x] += sum(step(left[y * n + x], left[y * n + x + 1]) for y in range(n)) / (16 * n)
    assert sum(across) / len(across) <= 1.1 * max(inside)


def test_water_loops_and_dry_ground_stays():
    rows = [["grass", "grass", "water"], ["grass", "water", "water"]]
    first, w, h = paint_map(rows, 16)
    later, *_ = paint_map(rows, 16, phase=0.5)
    assert (w, h) == (48, 32) and first != later and first[:16] == later[:16]
    assert paint_map(rows, 16, phase=0.0)[0] == first


@pytest.mark.parametrize("kind", sorted(PROPS))
def test_scenery_has_one_small_size_and_catches_snow(kind):
    size = PROPS[kind][0]
    plain, snowy = (render({"op": "scenery", "kind": kind, **extra}, *size) for extra in ({}, {"snow": True}))
    assert plain.getbbox() and (plain.tobytes() != snowy.tobytes() or kind not in OUTDOORS)
    if kind not in ("bridge", "house", "rug"):  # those are built from cells
        assert max(size) <= 32
        with pytest.raises(ValueError, match="leave out w and h"):
            render({"op": "scenery", "kind": kind, "w": 64, "h": 64}, 64, 64)


def test_a_stump_is_the_trunk_of_the_same_forest():
    """Its body is as wide as a trunk, and both use the same wood."""
    def body(rows, y):
        return len(rows[y].strip("."))
    assert abs(body(art.STUMP, 5) - body(art.TRUNK, 6)) <= 1
    wood = {parse_color(tone) for tone in WOOD}

    def woods(kind):
        w, h = PROPS[kind][0]
        return {color for _, color in render({"op": "scenery", "kind": kind, "shadow": False}, w, h).getcolors(999)} & wood
    assert len(woods("tree") & woods("stump") & woods("fence")) >= 3


@pytest.mark.parametrize("n", [16, 32])
def test_foam_and_wet_sand_stay_on_the_shore(n):
    """Small cells once saturated the distance to the shore, and wet sand appeared far inland."""
    rows = [["sand"] * 6 for _ in range(6 * 32 // n)] + [["sea"] * 6 for _ in range(3)]
    pixels, w, _ = paint_map(rows, n)
    wet = tones_of("sand")["dark"]
    dry = pixels[: w * (len(rows) - 3) * n - 14 * w]
    assert dry.count(wet) == 0 and wet in pixels


@pytest.mark.parametrize("kind", sorted(BACKDROPS))
def test_backdrops_stay_behind_the_characters(kind):
    image = render({"op": "backdrop", "kind": kind}, 96, 64).convert("RGB")
    colors = image.getcolors(64)
    light = [to_oklch((*color, 255))[0] for _, color in colors]
    assert 3 <= len(colors) <= 6 and max(light) - min(light) < 0.35


ROUTES = {
    "tileset de playa": "tileset", "tileset hierba y agua": "tileset", "grass and dirt tileset": "tileset",
    "camino de piedra": "floor", "suelo de madera": "floor", "lava": "floor", "suelo de bosque": "floor",
    "bosque nevado": "scene", "snowy village": "scene", "bosque de pinos": "scene", "escena de playa": "scene",
    "aldea de pescadores": "scene", "fishing village": "scene", "bosque encantado": "scene", "haunted forest at night": "scene", "a town of thieves": "scene",
    "battle background blue swirl": "backdrop", "fondo de combate": "backdrop",
    "valla de madera": "prop", "puente de madera": "prop", "maceta con flores rosas": "prop", "pine": "prop",
    "ice sword": None, "stone golem": None, "golem de piedra": None, "village elder": None, "forest spirit": None, "beach ball": None,
    "espada de hielo": None, "caballero con capa roja": None,
}


@pytest.mark.parametrize("text", sorted(ROUTES))
def test_simple_requests_reach_the_right_generator(text):
    assert route_of(text.split()) == ROUTES[text]


def test_requests_keep_season_color_and_pair():
    ops = world_spec("scene", ["bosque", "nevado"], 32)[0]["ops"]
    assert any("n" in row for row in ops[0]["rows"]) and all(op["snow"] for op in ops[1:])
    spec, missed = world_spec("prop", "maceta con flores azules".split(), 32)
    assert "accent" in spec["ops"][0] and missed == []
    for text, wall in (("cabaña de troncos para mapa", "logs"), ("casa de piedra azul para mapa", "stone"), ("casa para mapa", None)):
        spec, missed = world_spec("prop", text.replace("ñ", "n").split(), 32)
        assert spec["ops"][0].get("wall") == wall and missed == [], text
    assert pair_in("tileset de playa".split()) == ("sand", "sea")


def test_tileset_command_writes_files_that_engines_read(tmp_path, capsys):
    folder = tmp_path / "shore"
    assert main(["tileset", "arena y mar", "-o", str(folder), "--tile-size", "16", "--animate", "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert (result["upper"], result["lower"], result["frames"]) == ("sand", "sea", 8)
    assert Image.open(folder / "tileset.png").size == (8 * 64, 96)
    root = ET.parse(folder / "tileset.tsx").getroot()
    ids = [int(tile.get("tileid")) for tile in root.iter("wangtile")]
    assert len(ids) == len(set(ids)) == 22 and max(ids) < int(root.get("tilecount"))
    assert all(set(tile.get("wangid").split(",")[1::2]) <= {"1", "2"} for tile in root.iter("wangtile"))
    godot = (folder / "tileset.tres").read_text()
    assert "terrain_set_0/mode = 1" in godot and godot.count("/terrain = ") == 22


@pytest.mark.parametrize("op,words", [
    ({"op": "terrain", "ground": "cheese"}, "grass"), ({"op": "terrain", "tile_size": 20}, "16, 24, 32"),
    ({"op": "terrain", "kind": "atlas"}, "second ground"), ({"op": "terrain", "kind": "map", "rows": ["gg", "g"]}, "same length"),
    ({"op": "scenery", "kind": "cloud"}, "pine"), ({"op": "backdrop", "kind": "cloud"}, "swirl"),
])
def test_errors_name_the_fix(op, words):
    with pytest.raises(ValueError, match=words):
        render(op, 64, 64)


def test_a_large_animated_scene_gets_a_review_sheet(tmp_path, capsys):
    path = tmp_path / "spec.json"
    path.write_text(json.dumps({"width": 384, "height": 256, "style": "lineless", "auto_pad": False,
                                "ops": [{"op": "backdrop", "kind": "ridges", "animate": True}]}))
    assert main(["check", str(path)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["frame_count"] == 8 and Image.open(result["review"]).width > 384


@pytest.mark.parametrize("ground", ("grass", "forest", "autumn"))
def test_turf_is_quiet_but_never_bare(ground):
    """Marks on every small tile, in tones close to the base, and no mass that repeats like a stain."""
    tones = {tone: name for name, tone in tones_of(ground).items()}
    light = {name: to_oklch(tone)[0] for tone, name in tones.items()}
    for variant in range(4):
        names = [tones[tone] for tone in paint_tile(ground, None, 16, variant=variant, seed=1)]
        assert 0.70 < names.count("base") / 256 < 0.96
        assert "dark" not in names and "deep" not in names
    assert abs(light["base"] - light["mid"]) < 0.07 and abs(light["base"] - light["lit"]) < 0.08
    assert light["base"] - light["deep"] > 0.15  # the strong step is kept for the front edge


def test_turf_shows_its_thickness_only_in_front():
    tones = tones_of("grass")
    rows = [["dirt"] * 4, ["grass"] * 4, ["grass"] * 4, ["dirt"] * 4]
    pixels, w, h = paint_map(rows, 16)
    upper, lower = pixels[:w * h // 2], pixels[w * h // 2:]
    assert lower.count(tones["deep"]) >= 0.75 * w and upper.count(tones["deep"]) <= 4


def test_patches_of_a_meadow_do_not_follow_the_cells():
    pixels, w, h = paint_map([["grass"] * 16] * 12, 16, seed=1)
    lit = tones_of("grass")["lit"]
    share = pixels.count(lit) / len(pixels)
    columns = [sum(pixels[y * w + x] == lit for y in range(h)) / h for x in range(w)]
    assert 0.03 < share < 0.4 and max(columns) < 0.85
