"""What a one-line request is about, in the two languages people ask in."""

import pytest

from pixelai import sprite_cli
from pixelai.character_request import figures_by_word
from pixelai.greenery_request import WORDS as PLANTS
from pixelai.item_library import names_by_word, recipes
from pixelai.subject import match_subject, read_subject

THINGS = {**figures_by_word(), **names_by_word(), **{plant: plant for plant in PLANTS}}


def subject(text):
    word = match_subject(text, THINGS)
    return THINGS.get(word)


@pytest.mark.parametrize("text, name", (
    # The noun leads in Spanish and ends the name in English; what describes it can come from both sides.
    ("a red potion", "potion"), ("poción roja", "potion"), ("rusty old sword", "sword"), ("gran espada de hierro", "sword"), ("pequeño cofre de madera", "chest"),
    ("a big iron sword with a ruby", "sword"), ("cofre abierto", "chest"), ("knight helmet", "helmet"), ("casco de caballero", "helmet"), ("skeleton key", "key"),
    # Two things in one name.
    ("frog hat", "hat"), ("sombrero rana", "hat"), ("dragon shield", "shield"), ("escudo dragón", "shield"), ("heart necklace", "amulet"), ("collar corazón", "amulet"),
    ("mushroom house", "house"), ("casa hongo", "house"), ("a dragon sword", "sword"), ("una espada dragón", "sword"), ("espada y escudo", "sword"),
    # Names of several words.
    ("barra de pan", "loaf"), ("loaf of bread", "loaf"), ("barra de oro", "ingot"), ("crystal ball", "orb"), ("bola de cristal", "orb"), ("wizard hat", "hat"),
    ("first aid kit", "medkit"), ("frasco de miel", "honey"), ("frasco de poción", "potion"), ("huevo de dragón", "dragon_egg"), ("dragon egg", "dragon_egg"),
    ("chicken egg", "egg"), ("pata de pollo", "meat"), ("sombrero de mago", "hat"), ("hierba venenosa", "herb"), ("poison herb", "herb"),
    ("planta medicinal", "herb"), ("pozo de los deseos", "well"), ("the wishing well", "well"),
    # Words that present, count or hold the thing.
    ("icon of a sword", "sword"), ("dibuja una espada", "sword"), ("set de pociones", "potion"), ("un par de botas", "boots"), ("slice of bread", "bread"),
    ("botella de poción", "potion"), ("potion bottle", "potion"), ("pile of coins", "coin"), ("icono para un videojuego de una llave", "key"),
    # A substance is the subject only when nothing else is.
    ("piedra gris", "rock"), ("mossy rock", "rock"), ("roca musgosa", "rock"), ("gran roca", "rock"), ("iron ore", "ore"), ("cristal rojo", "crystal"),
    ("tile de hierba", "hierba"), ("grass edge", "edge"), ("golem de piedra", "golem"), ("stone golem", "golem"), ("diamond pickaxe", "pickaxe"), ("stone altar", None), ("altar de piedra", None), ("ice cream", None),
))
def test_the_noun_that_names_the_thing(text, name):
    assert subject(text) == name


@pytest.mark.parametrize("text", (
    "garra de dragón", "dragon claw", "escama de dragón", "dragon scale", "piel de oso", "wolf pelt", "pata de oso", "tarta de manzana", "apple pie",
    "sopa de pescado", "fish soup", "telaraña", "spider web", "estatua de un caballero", "knight statue", "bear trap", "cat food", "honey cake", "pantalones",
))
def test_a_thing_without_a_recipe_is_not_its_owner(text):
    assert subject(text) is None


def test_the_reading_says_which_words_it_used():
    assert read_subject("barra de pan dorada", THINGS).said == ("barra", "de", "pan")
    assert read_subject("dos pociones azules", THINGS).said == ("pociones",)
    assert read_subject("piel de oso", THINGS).group == ("piel",)


@pytest.mark.parametrize("name", sorted(recipes()))
def test_every_word_of_a_recipe_asks_for_it(name, tmp_path, monkeypatch):
    monkeypatch.setattr(sprite_cli, "check_sprite", lambda path: {})  # who draws it matters here, and not the picture
    for word in recipes()[name]["aliases"]:
        result = sprite_cli.new_sprite(word.replace("_", " "), tmp_path / word)
        assert result.get("recipe") == name and "warnings" not in result, word
