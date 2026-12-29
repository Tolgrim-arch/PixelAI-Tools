"""Things without a drawing: a request starts them from the closest recipe, and check asks for the feature that names them.

The list gets shorter with every item that somebody draws, so these tests name no idea that has to stay on it.
"""

import json

import pytest

from pixelai import item_ideas, item_library, item_recipe, sprite_cli
from pixelai.cli import main
from pixelai.criterion import blank_plan, plain_words
from pixelai.item_ideas import SAME_DRAWING, format_ideas, idea_in, ideas, still_the_start
from pixelai.item_library import item_spec, names_by_word, recipe_at, recipes

FILE = item_library.library_root() / "ideas.json"
SHELF = json.loads(FILE.read_text(encoding="utf-8"))
IDEAS = {name: idea for group in SHELF.values() for name, idea in group.items()}
TWO = {"crops": {"moonfruit": {"words": ["luna_dulce", "sweet_moon_pie"], "start": "apple", "colors": {"skin": "#8899dd"}, "tell": "A ball with a crescent cut into its left side."}},
       "tools": {"wind_catcher": {"words": ["cazavientos"], "tell": "Three paper cones on a cross, each one with its dark mouth to the left."}}}


@pytest.fixture
def unseen(monkeypatch):
    """``new`` without its review images: only what answers a request."""
    monkeypatch.setattr(sprite_cli, "check_sprite", lambda *args, **kwargs: {})


@pytest.fixture
def shelf(tmp_path, monkeypatch):
    """A list with two ideas of its own, which nobody will draw."""
    (tmp_path / "library").mkdir()
    (tmp_path / "library" / "ideas.json").write_text(format_ideas(TWO), encoding="utf-8")
    monkeypatch.setattr(item_ideas, "library_root", lambda: tmp_path / "library")
    item_ideas._shelf.cache_clear()
    yield tmp_path
    item_ideas._shelf.cache_clear()


def _new(tmp_path, request, *options):
    made = sprite_cli.new_sprite(request, tmp_path / "it", *options)
    return made, json.loads((tmp_path / "it" / "spec.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("kind", SHELF)
def test_every_word_of_an_idea_asks_for_it(kind, unseen, tmp_path):
    lost = {}
    for name, idea in SHELF[kind].items():
        for word in (name, *idea["words"]):
            made = sprite_cli.new_sprite(word.replace("_", " "), tmp_path / f"{name}-{word}")
            if made.get("idea") != name or "warnings" in made:
                lost[word] = made.get("recipe") or made.get("idea") or made["route"]
    assert not lost, f"These words draw something already. Take them, or the whole idea, out of library/ideas.json: {lost}"


def test_nothing_on_the_list_has_a_drawing():
    drawn = sorted(set(IDEAS) & set(names_by_word()))
    assert not drawn, f"The library has {drawn}: delete them from library/ideas.json (pixelai items save does it by itself)"


@pytest.mark.parametrize("name", IDEAS)
def test_an_idea_can_be_started_and_says_what_to_draw(name):
    idea, praise = IDEAS[name], {"nice", "beautiful", "detailed", "realistic", "typical", "recognizable", "iconic"}
    assert set(idea) <= {"words", "start", "colors", "tell"} and ("start" in idea or "colors" not in idea)
    if "start" in idea:
        assert idea["start"] in recipes(), f"{idea['start']} is no recipe"
        colors = {color for size in (16, 32) for color in recipe_at(idea["start"], size)["colors"]}
        assert set(idea.get("colors", {})) <= colors, f"the colors of {idea['start']} are {sorted(colors)}"
    assert 8 <= len(idea["tell"].split()) <= 48, "one or two sentences"
    assert not plain_words(idea["tell"]) & praise, "say what to draw, not how good it is"


def test_the_file_has_one_idea_per_line():
    assert FILE.read_text(encoding="utf-8") == format_ideas(SHELF)


@pytest.mark.parametrize("request_, name", [
    ("tomate verde", "tomato"), ("caja de herramientas azul", "toolbox"), ("llave inglesa", "wrench"), ("hot dog", "hot_dog"), ("speech bubble", "speech_bubble"),
    ("pine cone", "pinecone"), ("throwing star", "shuriken"), ("thumbs up", "thumbs_up"), ("gingerbread man", "gingerbread_man"), ("barco pirata", "ship"),
    ("naranja", "orange"), ("rosa azul", "rose"), ("café", "coffee"), ("dibuja un ícono de una fresa para mi juego", "strawberry"),
    # what the library had before the list still wins
    ("lime potion", "potion"), ("espada rosa", "sword"), ("hook sword", "sword"), ("trash bag", "bag"), ("star crystal", "crystal"), ("piedra luna", "rock"),
    ("honey pot", "honey"), ("escudo con estrella", "shield"), ("casco vikingo", "helmet"), ("candle", "candle"),
])
def test_a_request_finds_what_it_names(request_, name, unseen, tmp_path):
    made = sprite_cli.new_sprite(request_, tmp_path / "it")
    assert (made.get("recipe") or made.get("idea")) == name


@pytest.mark.parametrize("request_", ["orange dragonfly", "libélula naranja", "mueble café", "moonfruit enemy", "enemigo luna dulce"])
def test_a_color_or_an_enemy_is_no_idea(request_, unseen, shelf, tmp_path):
    made = sprite_cli.new_sprite(request_, tmp_path / "it")
    assert "idea" not in made and "recipe" not in made


def test_a_start_is_no_drawing(shelf, tmp_path):
    made, spec = _new(tmp_path, "luna dulce verde")
    assert spec["subject"] == "moonfruit" and spec["ops"][0]["rows"] == recipe_at("apple", 16)["rows"]
    assert made["route"] == "draw" and made["names_it"] == TWO["crops"]["moonfruit"]["tell"] == made["check"]["names_it"]
    assert made["check"]["critique"][0]["measure"] == "still_the_start" and "pixelai items save moonfruit" in made["next"]
    spec["ops"][0]["colors"]["skin"] = "#ffffff"
    assert still_the_start(spec), "other colors do not make another thing"


@pytest.mark.parametrize("size", [16, 32])
def test_a_drawing_of_its_own_is_let_through(size, shelf, unseen, tmp_path):
    _, spec = _new(tmp_path, "moonfruit", size)
    assert spec["ops"][0]["colors"]["skin"] == "#8899dd" and still_the_start(spec)
    other = recipe_at("pumpkin", size)
    spec["ops"][0].update({"rows": other["rows"]} if size == 16 else {"parts": other["parts"]})
    assert still_the_start(spec) is None and 0.6 < SAME_DRAWING < 0.9


def test_an_idea_that_looks_like_nothing_else_starts_empty(shelf, tmp_path):
    made, spec = _new(tmp_path, "cazavientos")
    assert made["idea"] == "wind_catcher" and "check" not in made and made["names_it"] == TWO["tools"]["wind_catcher"]["tell"] and made["brief"]["letters"]
    assert not any(row.strip(".") for row in spec["ops"][0]["rows"])


def test_a_plan_says_what_names_the_thing(shelf):
    assert TWO["crops"]["moonfruit"]["tell"] in blank_plan("old sweet moon pie", 16)["help"]["names_it"]
    assert "What names this one" not in blank_plan("llave de hierro", 16)["help"]["names_it"] and idea_in("espada de fuego") is None


def test_the_list_is_read_by_kind(shelf, capsys):
    assert main(["items", "--ideas"]) == 0
    assert json.loads(capsys.readouterr().out)["ideas"] == {"crops": "moonfruit", "tools": "wind_catcher"}
    assert main(["items", "--ideas", "crops"]) == 0
    assert json.loads(capsys.readouterr().out)["ideas"] == TWO["crops"]
    assert main(["items", "--ideas", "ships"]) == 1
    assert "choose from crops, tools" in capsys.readouterr().err


def test_what_is_saved_leaves_the_list_and_keeps_its_names(shelf, unseen, monkeypatch, capsys):
    for size in (16, 32):
        (shelf / f"s{size}").mkdir()
        (shelf / f"s{size}" / "spec.json").write_text(json.dumps({**item_spec("shovel", [], size)[0], "subject": "moonfruit"}), encoding="utf-8")
    monkeypatch.setattr(item_recipe, "library_root", lambda: shelf / "library")
    monkeypatch.delitem(item_library._library(), "shovel")
    assert main(["items", "save", "luna dulce", str(shelf / "s16"), str(shelf / "s32"), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["words"] == ["luna_dulce", "moonfruit", "sweet_moon_pie"]
    assert json.loads((shelf / "library" / "ideas.json").read_text(encoding="utf-8")) == {"tools": TWO["tools"]} and list(ideas()) == ["wind_catcher"]
    item_ideas.take_off("sword")  # what was never on the list changes nothing
    assert list(ideas()) == ["wind_catcher"]
