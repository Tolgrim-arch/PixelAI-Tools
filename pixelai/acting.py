"""Acting: which poses a figure strikes, how long each one is held, and when the blow lands.

The scores live in ``library/acts/*.json`` and are shared by both figure sizes. A pose
is written in pixels of the 16x16 figure (``cel_parts`` doubles them) and moves parts,
never the whole drawing. Times are uneven on purpose: strong poses are held and the
fast ones last one short frame.

A score is written from the side. On a map seen from above the same act also has to come
down the screen and go up it: ``biped/slash@down`` is its own score for that, ``@map``
serves both ways, and an act with neither is turned by ``_toward``.
"""

from __future__ import annotations

from functools import lru_cache
import json

from pixelai import rig_acts
from pixelai.resources import library_root

ACTORS = ("pixel_figure", "cel_parts")
ORDER = ("idle", "walk", "run", "jump", "attack", "hurt", "defeat")  # rows of a sheet; new acts follow
BODIES = {"biped": "stands on two legs or on the hem of a robe", "hopper": "no legs worth moving: squashes, stretches and hops (slime, mushroom)",
          "flyer": "flaps wings (bat, moth, bird in flight)", "floater": "hangs in the air without wings (ghost, eye)"}
POSE = {
    "hips": "[dx, dy] the body over feet that stay", "lean": "[dx, dy] shoulders over the hips", "head": "[dx, dy] head over the shoulders",
    "look": "pixels the face slides toward the side it looks at", "eyes": "shut", "mouth": "open",
    "hand": "[dx, dy] right hand from its resting place, or [\"over\", dx, dy] above the head", "off": "the same for the left hand",
    "aim": "where the weapon points: 0 up, 45 up and back, -45 up and forward, -90 forward; in steps of 45 at 16x16",
    "front": "[dx, dy] right foot from where it stands", "back": "[dx, dy] left foot",
    "stride": "[right, left] where the feet land: 1 and -1 is how a figure stands, 1.7 and -1.7 is a step",
    "hem": "[dx, dy] hem of a robe", "far": "tones the far leg darkens", "loose": "[dx, dy] how late plumes, ears, capes and tails arrive",
    "wave": "pixels loose parts sway", "phase": "0 to 1, the moment of that sway", "wings": "3 up to -3 down", "squash": "rows lost (or gained, if negative) and given back as width",
    "air": "pixels above the ground", "slide": "pixels the whole figure advances", "lie": "true: on the ground, without what it carried", "fade": "0 to 1, dissolves from the feet up",
    "arc": "[from, to, thickness] smear of a swing, in degrees", "claws": "[from, to] three thin smears", "streak": "speed lines of a straight attack",
    "burst": "1 gathers, 3 releases, 2 spreads: light at the tip of a staff", "impact": "2 or 1: dust where the blow meets the ground", "ball": "[dx, dy] something thrown, from the hand",
    "glare": "3 to 1: ray from the eye", "hit": "true on the frame where the attack connects",
    "view": "down, left, right or up: where the figure looks on a map seen from above. An act takes it from 'views'",
}
_OWN = {"eyes", "mouth", "lie", "hit", "aim", "stride"}  # an act that states these replaces the stance; the others add to it
FACING = {"down": 1, "up": -1}  # views where the way of the figure is not a side of the picture
EVERY = set("animations animaciones acts acciones actions movimientos moves moveset".split())
ALIVE = set("animated animado animada animation animacion alive".split())
MOTION_WORDS = EVERY | ALIVE


@lru_cache(maxsize=1)
def library():
    acts = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((library_root() / "acts").glob("*.json"))]
    return {act["name"]: act for act in sorted(acts, key=lambda act: ORDER.index(act["name"]) if act["name"] in ORDER else len(ORDER))}


def act_words():
    return {word: name for name, act in library().items() for word in act["aliases"]}


def acts_in(words):
    """Acts that a request names: "caballero atacando" is one, "knight animations" is every one (an empty list is none)."""
    words = list(words)
    if EVERY & set(words):
        return list(library())
    known = act_words()
    named = list(dict.fromkeys(known[word] for word in words if word in known))
    return named or (["idle"] if ALIVE & set(words) else [])


def _toward(beat, way):
    """A pose written from the side, seen on a map: what trailed or advanced along the ground now goes up or down the screen.

    ``way`` is 1 for somebody who comes and -1 for somebody who leaves. ``slide`` stays: the figure advances wherever it looks.
    """
    out = {key: value for key, value in beat.items() if key not in ("look", "stride", "far")}
    for key in ("hips", "lean", "head", "hem", "front", "back", "hand", "off"):
        if key in out and out[key][0] != "over":
            out[key] = [0, out[key][1]]
    if "loose" in out:
        out["loose"] = [0, max(-1, min(1, out["loose"][1] + way * out["loose"][0]))]  # ears and antennae that fold more than this cut the head
    return out


def read_key(key):
    """("biped", "slash", "down") for "biped/slash@down". What a key does not say is empty."""
    who, _, view = key.partition("@")
    body, _, kind = who.partition("/")
    return body, kind, view


def _score(name, acting, fine=False, view=None):
    """The beats of an act for a body. ``fine`` prefers the ones written for 32x32, where half steps exist."""
    act = library().get(name)
    if not act:
        raise ValueError(f"Unknown act {name!r}. Choose from {', '.join(library())}")
    body = acting.get("body", "biped")
    if body not in BODIES:
        raise ValueError(f"Unknown body {body!r}. Choose from " + "; ".join(f"{key}: {text}" for key, text in BODIES.items()))
    kind = acting.get("attack") if name == "attack" else acting.get("attack") if f"{body}/{acting.get('attack')}" in act["scores"] else None
    kinds = list(dict.fromkeys(kind for one, kind, _ in map(read_key, act["scores"]) if one == body and kind))

    def written(key):
        return act.get("fine", {}).get(key, act["scores"].get(key)) if fine else act["scores"].get(key)

    for key in (f"{body}/{kind}", body, *(f"{body}/{one}" for one in kinds)):
        if key in act["scores"]:
            if name == "attack" and kind and key != f"{body}/{kind}" and kind != body:
                raise ValueError(f"A {body} has no attack {kind!r}. Choose from {', '.join(kinds) or body}")
            if view not in FACING:
                return written(key)
            return written(f"{key}@{view}") or written(f"{key}@map") or [_toward(beat, FACING[view]) for beat in written(key)]
    return None


def can(name, acting):
    """A slime has no run: acts without a score for a body are left out of its set."""
    return _score(name, acting or {}) is not None


def _add(rest, value):
    if isinstance(value, list) and value and value[0] == "over":
        return value
    if isinstance(value, list):
        return [a + b for a, b in zip(rest, value)] + value[len(rest):]
    return rest + value


def beats(name, acting=None, fine=False, view=None):
    """Beats of one act for one figure: its stance is added to every pose and its own changes replace the shared ones."""
    acting = acting or {}
    score = _score(name, acting, fine, view)
    if score is None:
        raise ValueError(f"A {acting.get('body', 'biped')} cannot {name}. It can: {', '.join(one for one in library() if can(one, acting))}")
    stance, own, out = acting.get("stance", {}), acting.get("poses", {}).get(name, {}), []
    here = acting.get("poses", {}).get(f"{name}_{view}", {}) if view else {}
    if view in FACING:
        stance = {key: value for key, value in stance.items() if key != "look"}
        own = {index: _toward(change, FACING[view]) for index, change in own.items()}
    for index, beat in enumerate(score):
        pose = {**beat, **own.get(str(index), {}), **here.get(str(index), {})}
        unknown = set(pose) | set(stance)
        unknown -= set(POSE) | {"ms"}
        if unknown:
            raise ValueError(f"Unknown pose field {sorted(unknown)[0]!r}. Fields: {', '.join(POSE)}")
        for key, rest in stance.items():
            pose[key] = _add(rest, pose[key]) if key in pose and key not in _OWN else pose.get(key, rest)
        out.append({**pose, "view": view} if view else pose)
    return out


def views_of(op, name):
    """Directions of an act. None is the drawing of one side, which the game mirrors. Somebody who falls does it once."""
    asked = op.get("views")
    if not asked:
        return (None,)
    asked = [asked] if isinstance(asked, str) else list(asked)
    if len(set(asked)) != len(asked) or not set(asked) <= set(rig_acts.MAP):
        raise ValueError(f"'views' is a list of different directions among {', '.join(rig_acts.MAP)}")
    only = library().get(name, {}).get("views", asked)
    return [view for view in asked if view in only] or asked[:1]


def advance(pose):
    """(columns, rows) that ``slide`` moves the whole figure. A map is seen at an angle, so a step up or down the screen looks shorter."""
    slide, way = pose.get("slide", 0), FACING.get(pose.get("view"), 0)
    return (0, .75 * slide * way) if way else (slide, 0)


def clip_name(name, view=None):
    return f"{name}_{view}" if view else name


def timeline(op):
    """Every frame of an op with ``act``: (clip, index inside it, pose)."""
    if op.get("op") in rig_acts.RIGS:
        return rig_acts.timeline(op)
    wanted = op["act"]
    names = [wanted] if isinstance(wanted, str) else list(wanted)
    if not names or len(set(names)) != len(names):
        raise ValueError("'act' is a name or a list of different names, such as [\"idle\", \"walk\", \"attack\"]")
    return [(clip_name(name, view), index, pose) for name in names for view in views_of(op, name)
            for index, pose in enumerate(beats(name, op.get("acting"), op.get("op") == "cel_parts", view))]


def expand(spec):
    """Give a spec whose figure or rig acts its frames, times and named clips, unless it already states them."""
    if not isinstance(spec, dict) or spec.get("frames") or "keyframes" in spec:
        return spec
    ops = [op for op in spec.get("ops", []) if isinstance(op, dict) and op.get("op") in (*ACTORS, *rig_acts.RIGS) and op.get("act")]
    if not ops:
        return spec
    lead = max(ops, key=lambda op: len(timeline(op)))
    shots, clips = timeline(lead), {}
    for number, (name, _, pose) in enumerate(shots):
        clip = clips.setdefault(name, {"frames": [], "loop": rig_acts.loops(lead, name) if lead["op"] in rig_acts.RIGS else library()[rig_acts.split_view(name)[0]]["loop"]})
        clip["frames"].append(number)
        if pose.get("hit"):
            clip["hit_frame"] = len(clip["frames"]) - 1
    return {"durations_ms": [pose["ms"] for _, _, pose in shots], "clips": clips, **spec,
            "frames": [{"name": f"{name}_{index}", "ops": []} for name, index, _ in shots]}


def pose_at(op, frame):
    shots = timeline(op)
    return shots[frame % len(shots)][2]
