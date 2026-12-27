"""Acts of the rigs that already know their poses (farm animals, plain people), in the directions a map needs.

``acting.py`` poses a drawn figure part by part. A rig brings its own drawings of a walk or
a nap; what it lacked is what a game asks for: one row per act and direction, uneven
times, and the frame where a tool lands.
"""

from __future__ import annotations

from typing import NamedTuple

MAP = ("down", "left", "right", "up")  # the row order that most RPG engines expect
SIDES = ("left", "right")
ISO = {"down": "se", "left": "sw", "right": "ne", "up": "nw"}  # where the same rows look on diamond tiles


class RigAct(NamedTuple):
    pose: str  # name of the drawings inside the rig
    times: tuple[int, ...]
    views: tuple[str, ...] = MAP
    loop: bool = True
    hit: int | None = None
    words: str = ""  # besides the ones shared by every figure (library/acts)


_CALM, _STEP, _FAST = (420, 110, 320, 110), (130,) * 4, (80, 90, 80, 90)  # the same rhythm as the figures
_MOOD = ("right",)
ANIMALS = {
    "idle": RigAct("idle", _CALM), "walk": RigAct("walk", _STEP), "run": RigAct("run", _FAST),
    "eat": RigAct("graze", (260, 90, 170, 90, 170, 120), SIDES, words="eat eating graze grazing peck pecking comer come comiendo picotear picotea picoteando pastar pasta pastando"),
    "sleep": RigAct("sleep", (560, 200, 480, 200), SIDES, words="sleep sleeping asleep dormir duerme durmiendo dormido dormida"),
    "rest": RigAct("lie", (560, 160, 480, 160), SIDES, words="rest resting lying nesting echado echada acostado acostada tumbado tumbada descansando nido empollando"),
    "happy": RigAct("happy", (110, 120, 110, 120), _MOOD, words="happy feliz contento contenta alegre"),
    "angry": RigAct("angry", (130, 90, 130, 90), _MOOD, words="angry enojado enojada furioso furiosa molesto molesta"),
    "sad": RigAct("sad", (460, 140, 420, 140), _MOOD, words="sad triste"),
    "surprised": RigAct("surprised", (90, 160, 110, 420), ("down",), False, words="surprised scared startled sorprendido sorprendida asustado asustada"),
    "sick": RigAct("sick", (420, 180, 420, 180), _MOOD, words="sick ill enfermo enferma"),
}
PEOPLE = {
    "idle": RigAct("idle", _CALM), "walk": RigAct("walk", _STEP), "run": RigAct("run", _FAST),
    "attack": RigAct("work", (120, 40, 130, 80), MAP, False, 2, "work working chopping mining farming trabajar trabaja trabajando talando picando arando"),
}
RIGS = {"animal_rig": ANIMALS, "char_rig": PEOPLE}
BASICS = ("idle", "walk", "run", "attack", "eat", "sleep")  # what a set brings when nobody chooses; moods are asked for
PACE = {"chicken": .8, "duck": .9, "rabbit": .8, "sheep": 1.1, "cow": 1.3}  # a small animal lives faster
SMALL = ("chicken", "duck", "rabbit")  # they peck and nest where the big ones graze and lie
_SMALL_POSES = {"graze": "peck", "lie": "nest"}
VIEW_WORDS = {word: view for view, words in {
    "down": "down front frente abajo", "left": "left izquierda", "right": "right derecha", "up": "up back espalda espaldas arriba"}.items() for word in words.split()}
EVERY_VIEW = set("directions direcciones views vistas lados".split())
WORDS = {word for table in RIGS.values() for act in table.values() for word in act.words.split()} | set(VIEW_WORDS) | EVERY_VIEW


def native(op):
    """Side of the square a rig draws in."""
    if op["op"] == "char_rig":
        return max(16, int(op.get("size", 16)))
    return 24 if op.get("species", "chicken") in SMALL else 32


def drawn(op, act):
    """Name of the drawings of an act inside this rig: a hen pecks and a cow grazes."""
    pose = RIGS[op["op"]][act].pose
    return _SMALL_POSES.get(pose, pose) if op["op"] == "animal_rig" and op.get("species", "chicken") in SMALL else pose


def times(op, act):
    """Milliseconds of every drawing of an act. ``acting.poses`` changes them, as it does for a figure."""
    pace = PACE.get(op.get("species", "chicken"), 1) if op["op"] == "animal_rig" else 1
    held = [10 * round(ms * pace / 10) for ms in RIGS[op["op"]][act].times]
    for index, change in op.get("acting", {}).get("poses", {}).get(act, {}).items():
        if set(change) != {"ms"} or not str(index).isdigit() or int(index) >= len(held):
            raise ValueError(f"The poses of {op['op']} are fixed drawings: acting.poses.{act} only takes {{\"0\": {{\"ms\": 200}}}} for frames 0 to {len(held) - 1}")
        held[int(index)] = change["ms"]
    return held


def named(words, table, shared):
    """Acts and views that a request names. ``shared`` holds the words of the acts every figure has."""
    own = {word: name for name, act in table.items() for word in act.words.split()}
    acts = [own.get(word) or shared.get(word) for word in words]
    return (list(dict.fromkeys(act for act in acts if act in table)), list(dict.fromkeys(VIEW_WORDS[word] for word in words if word in VIEW_WORDS)))


def _views(op, act):
    """Directions of an act: the ones asked for, or all that make sense for the camera."""
    asked, camera = op.get("views"), op.get("perspective")
    known = tuple(ISO.values()) if camera == "iso" else MAP
    if asked is None:
        if act.views == MAP:
            return SIDES if camera == "platformer" else known
        return {MAP[1:3]: ("sw", "se")}.get(act.views, ("se",)) if camera == "iso" else act.views
    asked = [asked] if isinstance(asked, str) else list(asked)
    if not asked or len(set(asked)) != len(asked) or not set(asked) <= set(known):
        raise ValueError(f"'views' is a list of different directions among {', '.join(known)}")
    return asked


def timeline(op):
    """Every frame of a rig that acts: (clip, index inside it, what the rig needs to draw it)."""
    table = RIGS[op["op"]]
    names = [op["act"]] if isinstance(op["act"], str) else list(op["act"])
    unknown = [name for name in names if name not in table]
    if unknown or not names or len(set(names)) != len(names):
        raise ValueError((f"{op['op']} has no act {unknown[0]!r}. " if unknown else "'act' is a name or a list of different names. ") + f"Choose from {', '.join(table)}")
    return [(f"{name}_{view}", index, {"pose": drawn(op, name), "dir": view, "frame": index, "ms": ms, **({"hit": True} if index == table[name].hit else {})})
            for name in names for view in _views(op, table[name]) for index, ms in enumerate(times(op, name))]


def split_view(clip):
    """("walk", "down") for walk_down, and (name, None) for a clip that says no direction."""
    act, _, view = str(clip).rpartition("_")
    return (act, view) if act and view in (*MAP, *ISO.values()) else (str(clip), None)


def loops(op, clip):
    return RIGS[op["op"]][clip.rpartition("_")[0]].loop


def posed(op, frame):
    """The op as the rig understands it: with the pose, the direction and the drawing of this frame."""
    if not op.get("act"):
        return op
    shots = timeline(op)
    pose = shots[int(op.get("frame", frame)) % len(shots)][2]
    return {**op, **{key: pose[key] for key in ("pose", "dir", "frame")}}
