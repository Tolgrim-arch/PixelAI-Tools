import json

from PIL import Image
import pytest

from pixelai.character_request import face_op, face_spec, figure_spec, figures
from pixelai.cli import main
from pixelai.face_parts import BROWS, EXPRESSIONS, EYES, IRISES, MARKS, MOUTHS
from pixelai.runner import run_frames


def pixels(op, size=64, **spec):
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
    base = pixels({"op": "face", "expression": "neutral"}, 48)[0].pixels
    seen = {tuple(base)}
    for name in EXPRESSIONS:
        frame = pixels({"op": "face", "expression": name}, 48)[0].pixels
        seen.add(tuple(frame))
        changed = sum(a != b for a, b in zip(base, frame))
        assert changed < 48 * 48 * 0.2, name
    assert len(seen) == len(EXPRESSIONS)


def test_canvas_crops_the_bust_without_rescaling_the_features():
    def whites(size):
        return sum(p == (255, 255, 255, 255) for p in pixels({"op": "face", "facing": "front", "hair": "#7a4a30"}, size)[0].pixels)

    assert whites(48) == whites(64) == whites(96) > 0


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
    for size in (48, 64):
        for style in ("cel", "ink"):
            frame = run_frames(figure_spec(name, [], size, style=style)[0])[0][0]
            solid = [i for i, p in enumerate(frame.pixels) if p[3]]
            assert all(frame.pixels[i][3] == 255 for i in solid)
            assert size * size * .12 < len(solid) < size * size * .8
            if style == "ink":  # near-black body, lit eyes or gem
                bright = [p for p in (frame.pixels[i] for i in solid) if max(p[:3]) - min(p[:3]) > 90]
                dark = [p for p in (frame.pixels[i] for i in solid) if max(p[:3]) < 90]
                assert 0 < len(bright) < len(solid) * .15 and len(dark) > len(solid) * .5


def test_idle_loops_and_parts_are_checked():
    spec, _ = figure_spec("moth", [], 64)
    spec["ops"][0]["idle"] = True
    frames = run_frames(spec)[0]
    assert len(frames) == 4 and frames[1].pixels != frames[3].pixels
    with pytest.raises(ValueError, match="unknown field 'colour'"):
        pixels({"op": "cel_parts", "parts": [{"shape": "ellipse", "cx": 9, "cy": 9, "rx": 4, "color": "red", "colour": "red"}]})


def test_recolor_follows_related_colors():
    colors = figure_spec("slime", ["red", "slime"])[0]["ops"][0]["colors"]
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


def test_size_that_does_not_fit_is_explained(tmp_path, capsys):
    code, result = run(capsys, "new", "slime", "-o", str(tmp_path / "x"), "--size", "16", "--json")
    assert code != 0 and "48" in json.dumps(result)


def test_expression_set_command(tmp_path, capsys):
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps(face_spec(["maga"], 48)[0]))
    code, result = run(capsys, "expressions", str(spec), "--only", "smile,angry,sad", "--variant", "night:hair=#3d3752")
    assert code == 0 and [sheet["variant"] for sheet in result["sheets"]] == ["base", "night"]
    folder = tmp_path / "expressions"
    assert Image.open(folder / "sheet.png").size == (144, 48)
    assert (folder / "smile.png").is_file() and (folder / "night/smile.png").is_file()
    cells = json.loads((folder / "expressions.json").read_text())["sheets"][0]["cells"]
    assert cells["angry"] == [48, 0, 48, 48]
    code, result = run(capsys, "expressions", str(spec), "--variant", "x:hairs=#fff", "--json")
    assert code != 0 and "hairs" in json.dumps(result)


def test_flat_figures_are_not_told_to_add_icon_detail(tmp_path, capsys):
    code, result = run(capsys, "new", "shadow slime", "-o", str(tmp_path / "x"))
    assert code == 0 and {one["measure"] for one in result["check"]["critique"]} <= {"lone_pixels", "light_offset"}
