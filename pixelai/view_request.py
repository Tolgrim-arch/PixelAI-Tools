"""The directions that a request names: "mago de espaldas", "knight facing left", "slime en cuatro direcciones".

A direction is a phrase and not a word: the left hand of a knight, the cape on its back or a sword
held up say nothing about where it looks.
"""

from __future__ import annotations

import re

from pixelai.acting import act_words
from pixelai.rig_acts import MAP

TURNS = ("down", "right", "up")  # "three directions" are the drawn ones: the game mirrors the side
_WAYS = {word: view for view, words in {
    "down": "down downward downwards abajo frente", "left": "left leftward leftwards izquierda", "right": "right rightward rightwards derecha",
    "up": "up upward upwards arriba"}.items() for word in words.split()}
_DIRECTIONS = r"(?:direcciones|directions|direction|vistas|views|lados|sides|way|ways)"
_LEAD = r"(?:(?:en|in|with|con|from|desde|las|sus|its|the|a|una|un|visto|vista|seen|viewed) )*"
_SEEN = r"(?:(?:visto|vista|seen|viewed|mirando|a|una|en|in) )*"
# what a phrase says, and the views it asks for
_PHRASES = [(re.compile(rf"\b(?:{pattern})\b"), views) for pattern, views in (
    (rf"{_LEAD}(?:3|tres|three) {_DIRECTIONS}", TURNS),
    (rf"{_LEAD}(?:4|cuatro|four|all|todas|all four)(?: las| the)? {_DIRECTIONS}", MAP),
    (rf"{_LEAD}(?:top down|overhead|birds eye)(?: view)?|{_SEEN}(?:desde arriba|from above)|(?:en |con )?(?:una )?vista (?:superior|aerea|cenital|de arriba)", MAP),
    (rf"{_SEEN}(?:de espaldas?|desde atras|por detras|(?:from )?behind|from the (?:back|rear)|(?:back|rear) view|(?:trasera|posterior|de atras))", ("up",)),
    (r"(?:facing|looking|turned|walking|mirando|dando(?:me|nos)?)(?: (?:away|backwards?|la espalda))", ("up",)),
    (rf"{_SEEN}(?:de frente|frontal|from the front|front view|front facing)", ("down",)),
    (r"(?:facing|looking|mirando)(?: (?:at|to|towards?|the|al|a|la|hacia|el))* (?:front|forwards?|camera|viewer|player|us|camara|frente|jugador|espectador)", ("down",)),
    (rf"{_SEEN}(?:de (?:lado|perfil|costado)|lateral|side view|from the side|in profile|profile view)", ("right",)),
)]
_DIAGONALS = re.compile(rf"\b{_LEAD}((?:8|ocho|eight) {_DIRECTIONS})\b")  # not drawn: the words stay in the request, which reports them
_FILL = r"(?:hacia|a|al|to|towards?|the|la|el|lo|y|and|e|o|or)"
_LIMBS = r"(?:hand|arm|leg|foot|eye|side|mano|brazo|pierna|pie|ojo)"
_LOOKS = "facing looking turned mirando mira girado girada orientado orientada".split()
_HOLDS = {"con", "with", "holding", "raising", "levantando", "sosteniendo"}  # "con la espada hacia arriba" is about the sword


def _cued():
    """A verb and one or more directions: "walking left", "corriendo hacia arriba", "facing down and up"."""
    known = act_words()
    acts = [word for word, act in known.items() if act in ("idle", "walk", "run", "attack")]  # "jumping up" is only a jump
    ways, cues = "|".join(_WAYS), "|".join(sorted((*_LOOKS, *acts), key=len, reverse=True))
    return re.compile(rf"\b({cues}|hacia)(?: {_FILL})* ((?:{ways})(?:(?: {_FILL})* (?:{ways}))*)\b(?! {_LIMBS}\b)"), set(_LOOKS)


def views_in(words):
    """(directions that a request names in the order of a map, the rest of its words)."""
    text, eight = _DIAGONALS.subn(r"\1", " ".join(words))
    found = [*MAP] if eight else []
    for pattern, views in _PHRASES:
        text, count = pattern.subn(" ", text)
        found += views if count else ()
    pattern, looks = _cued()

    def take(match):
        cue = match.group(1)
        if cue == "hacia" and _HOLDS & set(match.string[:match.start()].split()):
            return match.group(0)
        found.extend(_WAYS[word] for word in match.group(2).split() if word in _WAYS)
        return " " if cue in looks or cue == "hacia" else cue  # an act stays in the request

    text = pattern.sub(take, " ".join(text.split()))
    return [view for view in MAP if view in found], text.split()
