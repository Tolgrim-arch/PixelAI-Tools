import json

from PIL import Image
import pytest

from pixelai.character_request import face_op, face_spec, figure_spec, figures
from pixelai.cli import main
from pixelai.face_parts import BROWS, EXPRESSIONS, EYES, IRISES, MARKS, MOUTHS
from pixelai.runner import run_frames
from pixelai.sizing import oversized


def pixels(op, size=32, **spec):
    return run_frames({"width": size, "height": size, "style": "lineless", "ops": [op], **spec})[0]


def run(capsys, *argv):
    code = main(list(argv))
    out = capsys.readouterr()
    return code, json.loads(out.out or out.err)


def test_expression_tables_only_name_things_that_exist():
    for name, mood in EXPRESSIONS.items():
        eyes = mood.get("eyes")
        for shape in eyes if isinstance(eyes, tuple) else (eyes,):
            assert shape is None or shape in EYES, name
        for brow in mood["brow"] if isinstance(mood["brow"], tuple) else (mood["brow"],):
            assert brow in BROWS, name
        assert mood["mouth"] in MOUTHS and mood.get("iris", "normal") in IRISES, name
        assert all(mark in MARKS or mark == "stream" for mark in mood.get("marks", ())), name


def test_expressions_differ_and_leave_the_character_alone():
    base = pixels({"op": "face", "expression": "neutral"})[0].pixels
    seen = {tuple(base)}
    for name in EXPRESSIONS:
        frame = pixels({"op": "face", "expression": name})[0].pixels
        seen.add(tuple(frame))
        changed = sum(a != b for a, b in zip(base, frame))
        assert changed < 32 * 32 * 0.2, name
    assert len(seen) == len(EXPRESSIONS)


@pytest.mark.parametrize("op", [
    {"op": "face"}, {"op": "face", "width": 48, "height": 48}, figure_spec("slime", [], 32)[0]["ops"][0] | {"size": 64},
    {"op": "pixel_figure", "map": {"a": "red"}, "rows": ["a" * 40]}])
def test_nothing_in_this_family_can_be_larger_than_32(op):
    with pytest.raises(ValueError, match="32x32"):
        pixels(op, 64)


def test_only_the_drawn_size_counts_in_a_scene():
    scene = {"width": 96, "height": 64, "ops": [{"op": "face", "width": 32, "height": 32}, figure_spec("bat", [])[0]["ops"][0]]}
    assert oversized(scene) is None and oversized({"width": 64, "height": 64, "ops": [{"op": "face"}]})


def test_a_portrait_can_sit_in_a_bigger_scene():
    alone = pixels({"op": "face"})[0]
    scene = pixels({"op": "face", "x": 20, "y": 10, "width": 32, "height": 32}, 64)[0]
    assert [scene.pixels[(y + 10) * 64 + x + 20] for y in range(32) for x in range(32)] == alone.pixels


@pytest.mark.parametrize("request_text, expected", [
    ("maga pelo azul largo ojos verdes enojada", {"hair": "#3f7fc0", "eye_color": "#2f9a62", "hair_length": "long", "expression": "angry", "outfit": "robe"}),
    ("sad elf girl with short pink hair", {"hair": "#ee7fae", "hair_length": "short", "expression": "sad"}),
    ("vampiro", {"hair_length": "short", "eye_color": "#d8344a"}),
])
def test_request_words_become_traits(request_text, expected):
    op, ignored = face_op(request_text.split())
    assert {key: op[key] for key in expected} == expected
    assert not [word for word in ignored if word != "with"]


def test_unknown_words_are_reported_and_unknown_traits_fail():
    assert "dragonfly" in face_op(["woman", "dragonfly"])[1]
    with pytest.raises(ValueError, match="hair_style"):
        pixels({"op": "face", "hair_style": "mohawk"})


@pytest.mark.parametrize("name", sorted(figures()))
def test_recipes_draw_in_both_styles_and_fit_the_canvas(name):
    for size in (16, 32):
        for style in ("cel", "ink"):
            frame = run_frames(figure_spec(name, [], size, style=style)[0])[0][0]
            solid = [i for i, p in enumerate(frame.pixels) if p[3]]
            assert all(frame.pixels[i][3] == 255 for i in solid)
            assert size * size * .12 < len(solid) < size * size * .8
            if style == "ink":  # near-black body, lit eyes or gem
                bright = [p for p in (frame.pixels[i] for i in solid) if max(p[:3]) - min(p[:3]) > 90]
                dark = [p for p in (frame.pixels[i] for i in solid) if max(p[:3]) < 90]
                assert 0 < len(bright) < len(solid) * .2 and len(dark) > len(solid) * .5


def test_idle_loops_and_parts_are_checked():
    spec, _ = figure_spec("moth", [], 32)
    spec["ops"][0]["idle"] = True
    frames = run_frames(spec)[0]
    assert len(frames) == 4 and frames[1].pixels != frames[3].pixels
    with pytest.raises(ValueError, match="unknown field 'colour'"):
        pixels({"op": "cel_parts", "parts": [{"shape": "ellipse", "cx": 9, "cy": 9, "rx": 4, "color": "red", "colour": "red"}]})


@pytest.mark.parametrize("name", sorted(figures()))
def test_tiny_figures_leave_room_for_the_outline_and_stay_on_the_ground(name):
    spec, _ = figure_spec(name, [], 16)
    op = spec["ops"][0]
    assert op["op"] == "pixel_figure" and len(op["rows"]) <= 14 and len(op["rows"][0]) <= 14
    op["idle"] = True
    frames = run_frames(spec)[0]
    assert len(frames) == 4 and frames[0].pixels != frames[2].pixels
    if op.get("idle_kind") != "hover":
        assert frames[0].pixels[-32:] == frames[2].pixels[-32:]  # the feet do not slide


@pytest.mark.parametrize("change, message", [
    ({"rows": ["aa", "a"]}, "row 1 has 1"), ({"rows": ["ab"]}, "'b'"), ({"idle_kind": "spin"}, "breathe"), ({"style": "neon"}, "cel")])
def test_pixel_figure_mistakes_are_explained(change, message):
    with pytest.raises(ValueError, match=message):
        pixels({"op": "pixel_figure", "map": {"a": "red"}, "rows": ["aa", "aa"], **change}, 16)


def test_recolor_follows_related_colors():
    colors = figure_spec("slime", ["red", "slime"], 32)[0]["ops"][0]["colors"]
    red, green, _ = (int(colors["core"][i:i + 2], 16) for i in (1, 3, 5))
    assert red > green


@pytest.mark.parametrize("text, route, style", [
    ("retrato de una bruja", "portrait", None), ("knight portrait", "portrait", None), ("bruja", "figure", "cel"),
    ("enemigo lobo oscuro", "figure", "ink"), ("shadow golem boss", "figure", "ink"), ("mushroom enemy", "figure", "cel"),
    ("mushroom", "item", None), ("zorro mago", "draw", None)])
def test_new_routes_characters(tmp_path, capsys, text, route, style):
    code, result = run(capsys, "new", text, "-o", str(tmp_path / "x"))
    assert code == 0 and result["route"] == route
    if style:
        assert json.loads((tmp_path / "x/spec.json").read_text())["ops"][0]["style"] == style


@pytest.mark.parametrize("text, size, says", [("slime enemy 64x64", None, "16"), ("retrato de maga 64x64", None, "32x32"), ("retrato de maga", "16", "32x32")])
def test_size_that_does_not_fit_is_explained(tmp_path, capsys, text, size, says):
    code, result = run(capsys, "new", text, "-o", str(tmp_path / "x"), *(["--size", size] if size else []), "--json")
    assert code != 0 and says in json.dumps(result)


def test_creature_without_recipe_starts_as_a_small_figure(tmp_path, capsys):
    for size, op in (("16", "pixel_figure"), ("32", "cel_parts")):
        code, result = run(capsys, "new", "zorro mago", "-o", str(tmp_path / size), "--size", size)
        assert code == 0 and result["route"] == "draw" and op in result["next"]
        assert run(capsys, "check", str(tmp_path / size / "spec.json"))[0] == 0
    assert run(capsys, "new", "zorro mago 64x64", "-o", str(tmp_path / "x"), "--json")[0] != 0


def test_characters_start_at_16_and_portraits_at_32(tmp_path, capsys):
    for text, size, op in (("bruja", 16, "pixel_figure"), ("retrato de bruja", 32, "face")):
        assert run(capsys, "new", text, "-o", str(tmp_path / op))[0] == 0
        spec = json.loads((tmp_path / op / "spec.json").read_text())
        assert (spec["width"], spec["ops"][0]["op"]) == (size, op)


def test_expression_set_command(tmp_path, capsys):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(face_spec(["maga"])[0]))
    code, result = run(capsys, "expressions", str(spec), "--only", "smile,angry,sad", "--variant", "night:hair=#3d3752")
    assert code == 0 and [sheet["variant"] for sheet in result["sheets"]] == ["base", "night"]
    folder = tmp_path / "expressions"
    assert Image.open(folder / "sheet.png").size == (96, 32)
    assert (folder / "smile.png").is_file() and (folder / "night/smile.png").is_file()
    cells = json.loads((folder / "expressions.json").read_text())["sheets"][0]["cells"]
    assert cells["angry"] == [32, 0, 32, 32]
    code, result = run(capsys, "expressions", str(spec), "--variant", "x:hairs=#fff", "--json")
    assert code != 0 and "hairs" in json.dumps(result)


def test_flat_figures_are_not_told_to_add_icon_detail(tmp_path, capsys):
    code, result = run(capsys, "new", "shadow slime", "-o", str(tmp_path / "x"))
    assert code == 0 and {one["measure"] for one in result["check"]["critique"]} <= {"lone_pixels", "light_offset"}


def test_dark_parts_that_melt_together_are_reported_but_silhouettes_are_not(tmp_path):
    from pixelai.sprite_cli import check_sprite

    # The first 16x16 moth: wings, fur and body in three close grayish darks.
    rows = ["....a....a....", ".www.a..a.www.", "wwwwwffffwwwww", "wowwGGffGGwwow", "wwwwGKffKGwwww", "wwwwwffffwwwww",
            ".wwwvaaaavwww.", "..wvvffffvvw..", ".wwwvaffavwww.", ".wow.ffff.wow.", ".www..ff..www.", "..w...cc...w.."]
    op = {"op": "pixel_figure", "rows": rows, "colors": {"fur": "#4c3f4f", "wing": "#6d5566", "spot": "#c89a5a", "glow": "#ff4468", "claw": "#2b2230"},
          "map": {"a": "wing+1", "w": "wing", "v": "wing-1", "o": "spot", "f": "fur", "G": "glow", "K": "#1a0a14", "c": "claw"}}

    def found(op):
        (tmp_path / "spec.json").write_text(json.dumps({"width": 16, "height": 16, "style": "lineless", "ops": [op]}))
        return {one["measure"] for one in check_sprite(tmp_path / "spec.json")["critique"]}

    assert "dark_mass" in found(op)
    assert "dark_mass" not in found({**op, "style": "ink"})
    assert "dark_mass" not in found(figure_spec("moth", [])[0]["ops"][0])
