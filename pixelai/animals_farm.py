"""Four-direction farm animals: pig and sheep (32x32 native), duck and rabbit (24x24)."""

from __future__ import annotations

from typing import Any, NamedTuple

from pixelai.canvas import Canvas
from pixelai.color import RGBA, brighten, darken, ground_shadow_color, parse_color

_PIG_PALETTES: dict[str, dict[str, str]] = {
    "pink": {
        "body": "#f2a2a8", "body_l": "#ffc7cb", "body_d": "#c96f7b",
        "snout": "#e88492", "snout_l": "#ffb3bd", "snout_d": "#a84c5c",
        "hoof": "#5e3e44", "eye": "#24171d", "spot": "#c46c78",
    },
    "spotted": {
        "body": "#f5b8b8", "body_l": "#ffd9d9", "body_d": "#c9858c",
        "snout": "#e88b96", "snout_l": "#ffb8c0", "snout_d": "#a85362",
        "hoof": "#4a3338", "eye": "#24171d", "spot": "#6e4e54",
    },
    "boar": {
        "body": "#7d5545", "body_l": "#a6755d", "body_d": "#54362d",
        "snout": "#9e6b5e", "snout_l": "#c28e7e", "snout_d": "#6e443d",
        "hoof": "#362524", "eye": "#1f1417", "spot": "#4f322a",
    },
    "golden": {
        "body": "#f2be4b", "body_l": "#ffe680", "body_d": "#bd7d24",
        "snout": "#e39d34", "snout_l": "#ffd466", "snout_d": "#965817",
        "hoof": "#6e4016", "eye": "#24171d", "spot": "#d48e2a",
    },
}

_SHEEP_PALETTES: dict[str, dict[str, str]] = {
    "white": {
        "wool": "#f2ede4", "wool_l": "#ffffff", "wool_d": "#c2bdd1",
        "face": "#473b42", "face_l": "#695a63", "face_d": "#2e242b",
        "hoof": "#33282e", "eye": "#1a1217", "ear_in": "#d4989e",
    },
    "cream": {
        "wool": "#f0dfc2", "wool_l": "#fff5e0", "wool_d": "#bfa688",
        "face": "#59433b", "face_l": "#7d6156", "face_d": "#3b2a25",
        "hoof": "#3b2a25", "eye": "#1a1217", "ear_in": "#d99b96",
    },
    "black": {
        "wool": "#5b5478", "wool_l": "#8f86ab", "wool_d": "#3a3450",
        "face": "#c0a591", "face_l": "#dcc6b2", "face_d": "#8f7467",
        "hoof": "#3b2f38", "eye": "#1a1217", "ear_in": "#d4989e",
    },
    "golden": {
        "wool": "#f5c851", "wool_l": "#fff099", "wool_d": "#c48a25",
        "face": "#5c3b28", "face_l": "#855a3e", "face_d": "#3b2318",
        "hoof": "#402618", "eye": "#1a1217", "ear_in": "#e8a866",
    },
}


def _resolve_pal(table: dict[str, dict[str, str]], variant: str) -> dict[str, RGBA]:
    key = variant.strip().lower()
    raw = table.get(key, next(iter(table.values())))
    return {k: parse_color(v) for k, v in raw.items()}


class Beat(NamedTuple):
    """Where the parts of an animal are in one frame, in pixels from its rest (up is negative).

    Feet have a place of their own and the body moves over them. Moving everything at once is a cutout that slides.
    """

    body: int = 0
    head: int = 0
    left: int = 0  # foot on the left of the picture; in profile, the pair of legs that swings first
    right: int = 0
    stride: int = 0  # in profile, how far that pair reaches
    late: int = 0  # tail and ears, one frame behind the body
    graze: int = 0  # how far the head goes toward the ground


ASLEEP = ("sleep", "lie", "nest")
EATING = ("graze", "peck", "eat")
_EMOTES = {"happy": "heart", "angry": "angry", "sad": "sweat", "sick": "sick", "surprised": "exclamation", "sleep": "zzz"}


def _beat(pose: str, frame: int, low: int) -> Beat:
    """``low`` is how much a sleeping body sinks onto its folded legs."""
    f = frame % 4
    if pose in ("walk", "run"):  # low when the feet are apart, high when they pass; one foot of each pair stays
        fast = 2 if pose == "run" else 1
        rise = (0, -fast, 0, -fast)[f]
        return Beat(rise, rise, (0, -1, 0, 0)[f], (0, 0, 0, -1)[f], (-fast, 0, fast, 0)[f], (1, 0, 1, 0)[f])
    if pose in ASLEEP:
        return Beat(low, low + 1, late=(0, 0, 1, 1)[f])  # late: the back rises with each breath and the belly stays on the ground
    if pose in ("happy", "jump"):
        jump = (0, -2, 0, -2)[f]
        return Beat(jump or 1, jump or f // 2, jump, jump, late=(1, 0, 1, 0)[f])
    if pose == "surprised":
        jump = (0, -2, -1, 0)[f]
        return Beat(jump, (-1, -2, -1, 0)[f], jump, jump, late=-(f == 1))  # the head knows first
    if pose in EATING:
        return Beat(graze=(0, 2, 3, 2)[f], late=(0, 1, 0, 1)[f])
    tired = 1 if pose in ("sad", "sick") else 0
    return Beat((0, 1, 1, 0)[f], (0, 0, 1, 1)[f] + tired, late=(0, 0, 1, 0)[f] + tired)  # the chest sinks, the head follows


def _belly(local: Canvas, cx: int, cy: int, rx: int, ry: int, beat: Beat, asleep: bool, color: RGBA) -> None:
    """The dark lower volume of the body. It rises with a step, but a breath only lowers its top: the feet must not sink into it."""
    sunk = 0 if asleep else max(0, beat.body)
    local.draw_ellipse(cx, cy + beat.body, rx, ry - sunk, color, filled=True)


def _feeling(canvas: Canvas, op: dict[str, Any], direction: str, pose: str, frame: int, palette: dict[str, RGBA], x: int, y: int, side: int) -> None:
    """The balloon of a reaction, in the free corner over the head of a cell of ``side`` pixels."""
    if pose in _EMOTES and op.get("emotes", True) and (pose != "surprised" or frame % 4):
        from pixelai.creatures import draw_emote

        off = side // 4 - (2 if pose == "surprised" and side < 32 else 0)
        draw_emote(canvas, x + (3 if direction == "left" else side - off), y + (4 if pose == "sleep" else 1 + side // 32), _EMOTES[pose], frame % 4, palette, outline=False)


def _leg(local: Canvas, x: int, top: int, foot: int, width: int, color: RGBA, hoof: RGBA, sole: int = 2) -> None:
    """A leg from a body that moves down to a foot that has its own place."""
    local.draw_rect(x, top, width, max(1, foot - top), color, filled=True)
    local.draw_rect(x, foot, width, sole, hoof, filled=True)


def _draw_shadow(local: Canvas, cx: int, cy: int, rx: int, ry: int, palette: dict[str, RGBA]) -> None:
    old_sh, old_no = local.mark_shadow, local.mark_no_outline
    local.mark_shadow = local.mark_no_outline = True
    sh_col = ground_shadow_color(palette.get("shadow", (48, 36, 56, 64)))
    local.draw_ellipse(cx, cy, rx, ry, sh_col, filled=True)
    local.mark_shadow, local.mark_no_outline = old_sh, old_no


def draw_pig(
    canvas: Canvas,
    x: int,
    y: int,
    palette: dict[str, RGBA],
    direction: str,
    pose: str,
    frame: int,
    op: dict[str, Any],
) -> None:
    """Render a 32x32 4-direction cozy pig with snout, flopping ears, curly tail, and walk/graze/sleep poses."""
    local = Canvas(32, 32)
    pal = _resolve_pal(_PIG_PALETTES, str(op.get("variant", "pink")))
    body, body_l, body_d = pal["body"], pal["body_l"], pal["body_d"]
    snout, snout_l, snout_d = pal["snout"], pal["snout_l"], pal["snout_d"]
    hoof, eye, spot = pal["hoof"], pal["eye"], pal["spot"]
    is_spotted = str(op.get("variant", "pink")).lower() == "spotted"

    sleeping, beat = pose in ASLEEP, _beat(pose, frame, 3)
    bob, breath = beat.body, beat.late if sleeping else 0

    if op.get("shadow", True):
        sh_rx = 9 if direction in ("left", "right") else 7
        _draw_shadow(local, 16, 26, sh_rx, 2, palette)

    if direction in ("down", "up"):
        if not sleeping:
            _leg(local, 11, 20 + bob, 24 + beat.left, 3, body_d, hoof)
            _leg(local, 18, 20 + bob, 24 + beat.right, 3, body_d, hoof)

        # Plump rounded torso
        _belly(local, 16, 17 - sleeping, 7, 6, beat, sleeping, body_d)
        local.draw_ellipse(16, 16 + bob - breath, 7, 5, body, filled=True)
        local.draw_ellipse(15, 13 + bob - breath, 5, 2, body_l, filled=True)
        if is_spotted:
            local.draw_ellipse(19, 15 + bob, 2, 2, spot, filled=True)

        if direction == "up":
            # Ears peeking at top + curly tail on rump
            top = beat.head - breath
            local.draw_polygon([(10, 12 + top), (12, 9 + top), (14, 12 + top)], body_d, filled=True)
            local.draw_polygon([(18, 12 + top), (20, 9 + top), (22, 12 + top)], body_d, filled=True)
            tx = 16 + (0 if sleeping else beat.late)
            local.set_pixel(tx, 18 + bob, snout_d)
            local.set_pixel(tx + 1, 17 + bob, snout)
            local.set_pixel(tx + 1, 16 + bob, snout_l)
            local.set_pixel(tx, 16 + bob, snout)
        else:
            # Front head + flopping ears + oval snout
            hy = 16 + beat.head + beat.graze
            local.draw_ellipse(16, hy, 6, 5, body, filled=True)
            local.draw_ellipse(15, hy - 3, 4, 2, body_l, filled=True)
            # Flopping ears: their tips fall one frame after the head
            tip = 0 if sleeping else beat.late
            local.draw_polygon([(9, hy - 2 + tip), (11, hy - 6), (13, hy - 3)], body, filled=True)
            local.set_pixel(11, hy - 4, snout)
            local.draw_polygon([(23, hy - 2 + tip), (21, hy - 6), (19, hy - 3)], body, filled=True)
            local.set_pixel(21, hy - 4, snout)
            # Eyes (closed when sleeping)
            if sleeping:
                local.draw_line(12, hy - 1, 13, hy - 1, eye)
                local.draw_line(19, hy - 1, 20, hy - 1, eye)
            else:
                local.set_pixel(13, hy - 1, eye)
                local.set_pixel(19, hy - 1, eye)
                local.set_pixel(13, hy - 2, (255, 255, 255, 255))
                local.set_pixel(19, hy - 2, (255, 255, 255, 255))
            # Oval pig snout with 2 nostrils
            local.draw_ellipse(16, hy + 2, 3, 2, snout, filled=True)
            local.draw_line(15, hy + 1, 17, hy + 1, snout_l)
            local.set_pixel(15, hy + 2, snout_d)
            local.set_pixel(17, hy + 2, snout_d)
    else:
        # Side view (drawn facing right, flipped if left). Legs of one diagonal swing together, as in every trot.
        if not sleeping:
            _leg(local, 10 - beat.stride, 21 + bob, 24 + beat.right, 2, body_d, hoof)
            _leg(local, 19 + beat.stride, 21 + bob, 24 + beat.left, 2, body_d, hoof)

        # Plump side torso
        _belly(local, 15, 17, 8, 5, beat, sleeping, body_d)
        local.draw_ellipse(15, 16 + bob - breath, 8, 4, body, filled=True)
        local.draw_ellipse(14, 13 + bob - breath, 5, 2, body_l, filled=True)
        if is_spotted:
            local.draw_ellipse(13, 15 + bob, 3, 2, spot, filled=True)

        # Curly tail on left rump
        ty = 15 + bob + beat.late
        local.set_pixel(6, ty, snout)
        local.set_pixel(5, ty - 1, snout_l)
        local.set_pixel(6, ty - 2, snout)
        local.set_pixel(7, ty - 1, snout_d)

        if not sleeping:
            _leg(local, 12 + beat.stride, 21 + bob, 24 + beat.left, 2, body, hoof)
            _leg(local, 17 - beat.stride, 21 + bob, 24 + beat.right, 2, body, hoof)

        # Head + snout facing right
        hy = 15 + beat.head + beat.graze
        hx = 21 + (1 if beat.graze else 0)
        local.draw_ellipse(hx, hy, 4, 4, body, filled=True)
        local.draw_ellipse(hx - 1, hy - 2, 3, 1, body_l, filled=True)
        # Flopping ear
        local.draw_polygon([(hx - 3, hy - 2 + (0 if sleeping else beat.late)), (hx - 1, hy - 5), (hx + 1, hy - 3)], body, filled=True)
        local.set_pixel(hx - 1, hy - 3, snout)
        # Protruding flat snout
        local.draw_rect(hx + 3, hy, 3, 3, snout, filled=True)
        local.draw_line(hx + 3, hy, hx + 5, hy, snout_l)
        local.set_pixel(hx + 5, hy + 1, snout_d)
        # Eye
        if sleeping:
            local.draw_line(hx + 1, hy - 1, hx + 2, hy - 1, eye)
        else:
            local.set_pixel(hx + 2, hy - 1, eye)
            local.set_pixel(hx + 2, hy - 2, (255, 255, 255, 255))

    canvas.blit(local, x, y, flip_x=(direction == "left"))
    _feeling(canvas, op, direction, pose, frame, palette, x, y, 32)


def draw_sheep(
    canvas: Canvas,
    x: int,
    y: int,
    palette: dict[str, RGBA],
    direction: str,
    pose: str,
    frame: int,
    op: dict[str, Any],
) -> None:
    """Render a 32x32 4-direction fluffy sheep with layered cloud-wool clusters and dark face/hooves."""
    local = Canvas(32, 32)
    pal = _resolve_pal(_SHEEP_PALETTES, str(op.get("variant", "white")))
    wool, wool_l, wool_d = pal["wool"], pal["wool_l"], pal["wool_d"]
    face, face_l, face_d = pal["face"], pal["face_l"], pal["face_d"]
    hoof, eye, ear_in = pal["hoof"], pal["eye"], pal["ear_in"]

    sleeping, beat = pose in ASLEEP, _beat(pose, frame, 2)
    bob, breath = beat.body, beat.late if sleeping else 0

    if op.get("shadow", True):
        sh_rx = 9 if direction in ("left", "right") else 7
        _draw_shadow(local, 16, 26, sh_rx, 2, palette)

    def _wool_puff(cx: int, cy: int, r: int) -> None:
        local.draw_circle(cx, cy + 1, r, wool_d, filled=True)
        local.draw_circle(cx, cy, r, wool, filled=True)
        if r >= 3:
            local.draw_circle(cx - 1, cy - 1, max(1, r - 2), wool_l, filled=True)

    if direction in ("down", "up"):
        # Layered fluffy wool clusters: the lower ones carry the feet, the upper ones breathe
        top, low = bob - breath, bob if sleeping else min(0, bob)
        _wool_puff(12, 15 + low, 4)
        _wool_puff(20, 15 + low, 4)
        _wool_puff(16, 17 + low, 5)
        _wool_puff(16, 12 + top, 5)
        _wool_puff(13, 11 + top, 3)
        _wool_puff(19, 11 + top, 3)

        if not sleeping:
            _leg(local, 12, 20 + bob, 24 + beat.left, 2, hoof, hoof)
            _leg(local, 18, 20 + bob, 24 + beat.right, 2, hoof, hoof)

        if direction == "up":
            # Fluffy stubby tail on back
            _wool_puff(16 + (0 if sleeping else beat.late), 18 + bob, 2)
        else:
            hy = 16 + beat.head + beat.graze
            # Drooping ears
            ear = hy - 1 + (0 if sleeping else beat.late)
            local.draw_ellipse(10, ear, 2, 1, face_d, filled=True)
            local.draw_ellipse(22, ear, 2, 1, face_d, filled=True)
            local.set_pixel(10, ear, ear_in)
            local.set_pixel(22, ear, ear_in)
            # Dark oval face
            local.draw_ellipse(16, hy + 1, 4, 4, face_d, filled=True)
            local.draw_ellipse(16, hy, 4, 3, face, filled=True)
            local.draw_line(14, hy - 1, 18, hy - 1, face_l)
            # Fluffy wool forelock tuft on top of head
            _wool_puff(16, hy - 4, 3)
            # Cute nose & expressive eyes
            local.set_pixel(16, hy + 2, ear_in)
            if sleeping:
                local.draw_line(13, hy, 14, hy, eye)
                local.draw_line(18, hy, 19, hy, eye)
            else:
                local.set_pixel(14, hy, (255, 255, 255, 255))
                local.set_pixel(18, hy, (255, 255, 255, 255))
                local.set_pixel(14, hy + 1, eye)
                local.set_pixel(18, hy + 1, eye)
    else:
        if not sleeping:
            _leg(local, 10 - beat.stride, 21 + bob, 24 + beat.right, 2, face_d, face_d)
            _leg(local, 19 + beat.stride, 21 + bob, 24 + beat.left, 2, face_d, face_d)

        # Layered side wool puffs (organic cloud silhouette)
        top, low = bob - breath, bob if sleeping else min(0, bob)
        _wool_puff(10, 16 + low, 4)
        _wool_puff(15, 17 + low, 5)
        _wool_puff(19, 16 + low, 4)
        _wool_puff(13, 13 + top, 4)
        _wool_puff(18, 13 + top, 4)
        # Fluffy tail on left
        _wool_puff(6, 16 + bob + beat.late, 2)

        if not sleeping:
            _leg(local, 12 + beat.stride, 21 + bob, 24 + beat.left, 2, hoof, hoof)
            _leg(local, 17 - beat.stride, 21 + bob, 24 + beat.right, 2, hoof, hoof)

        # Dark face peeking out on right
        hy = 15 + beat.head + beat.graze
        hx = 22 + (1 if beat.graze else 0)
        local.draw_ellipse(hx, hy, 3, 3, face_d, filled=True)
        local.draw_ellipse(hx, hy - 1, 3, 2, face, filled=True)
        local.set_pixel(hx + 1, hy - 2, face_l)
        # Wool tuft on forehead + drooping ear
        _wool_puff(hx - 2, hy - 3, 2)
        ear = hy + (0 if sleeping else beat.late)
        local.draw_ellipse(hx - 2, ear, 2, 1, face_d, filled=True)
        local.set_pixel(hx - 2, ear, ear_in)
        # Eye
        if sleeping:
            local.draw_line(hx + 1, hy - 1, hx + 2, hy - 1, eye)
        else:
            local.set_pixel(hx + 1, hy - 1, (255, 255, 255, 255))
            local.set_pixel(hx + 2, hy - 1, eye)

    canvas.blit(local, x, y, flip_x=(direction == "left"))
    _feeling(canvas, op, direction, pose, frame, palette, x, y, 32)


_DUCK_PALETTES: dict[str, dict[str, str]] = {
    "white": {
        "body": "#f5f0e6", "body_l": "#ffffff", "body_d": "#c7c2d4",
        "head": "#f5f0e6", "head_l": "#ffffff", "bill": "#f29d35",
        "bill_l": "#ffcf66", "foot": "#e07b28", "eye": "#1f1419",
    },
    "mallard": {
        "body": "#8f7563", "body_l": "#b89c86", "body_d": "#5e4a3d",
        "head": "#266b4c", "head_l": "#3ea36b", "bill": "#e8b935",
        "bill_l": "#ffe478", "foot": "#e07b28", "eye": "#1a1217",
    },
    "golden": {
        "body": "#f2be4b", "body_l": "#ffe680", "body_d": "#bd7d24",
        "head": "#f5c851", "head_l": "#fff099", "bill": "#e87a24",
        "bill_l": "#ffb35c", "foot": "#c45a16", "eye": "#1f1419",
    },
}

_RABBIT_PALETTES: dict[str, dict[str, str]] = {
    "white": {
        "body": "#f5efe6", "body_l": "#ffffff", "body_d": "#c4bdd1",
        "ear_in": "#f2a7b0", "nose": "#eb8a98", "eye": "#24171d",
    },
    "brown": {
        "body": "#a6704e", "body_l": "#cf9970", "body_d": "#704732",
        "ear_in": "#e39b96", "nose": "#d97a7e", "eye": "#1f1417",
    },
    "gray": {
        "body": "#8f96a6", "body_l": "#b8c0cf", "body_d": "#5d6475",
        "ear_in": "#e3a1ab", "nose": "#d98492", "eye": "#1f1417",
    },
    "golden": {
        "body": "#f2be4b", "body_l": "#ffe680", "body_d": "#bd7d24",
        "ear_in": "#ffd9a6", "nose": "#e88b5a", "eye": "#24171d",
    },
}


def draw_duck(
    canvas: Canvas,
    x: int,
    y: int,
    palette: dict[str, RGBA],
    direction: str,
    pose: str,
    frame: int,
    op: dict[str, Any],
) -> None:
    """Render a 24x24 4-direction cozy duck with flat bill, wing tuft, and webbed feet."""
    local = Canvas(24, 24)
    pal = _resolve_pal(_DUCK_PALETTES, str(op.get("variant", "white")))
    body, body_l, body_d = pal["body"], pal["body_l"], pal["body_d"]
    head, head_l = pal["head"], pal["head_l"]
    bill, bill_l, foot, eye = pal["bill"], pal["bill_l"], pal["foot"], pal["eye"]

    sleeping, beat = pose in ASLEEP, _beat(pose, frame, 1)
    bob, breath = beat.body, beat.late if sleeping else 0
    sway = beat.left - beat.right if pose in ("walk", "run") else 0  # a duck leans over the foot that stays

    if op.get("shadow", True):
        _draw_shadow(local, 12, 20, 6 if direction in ("left", "right") else 5, 2, palette)

    if direction in ("down", "up"):
        if not sleeping:
            local.draw_rect(9, 18 + beat.left, 2, 2, foot, filled=True)
            local.draw_rect(13, 18 + beat.right, 2, 2, foot, filled=True)
        cx = 12 - sway
        _belly(local, 12, 14, 5, 4, beat, sleeping, body_d)
        local.draw_ellipse(12, 13 + bob - breath, 5, 3, body, filled=True)
        local.draw_ellipse(cx, 9 + beat.head, 4, 3, head, filled=True)
        local.draw_ellipse(cx - 1, 7 + beat.head, 2, 1, head_l, filled=True)
        if direction == "up":
            tail = 12 + sway + (0 if sleeping else beat.late)
            local.draw_polygon([(tail - 2, 15 + bob), (tail, 12 + bob), (tail + 2, 15 + bob)], body_l, filled=True)
        else:
            hy = 9 + beat.head + beat.graze
            if sleeping:
                local.draw_line(9, hy, 10, hy, eye)
                local.draw_line(14, hy, 15, hy, eye)
            else:
                local.set_pixel(cx - 2, hy, eye)
                local.set_pixel(cx + 2, hy, eye)
            local.draw_ellipse(cx, hy + 2, 3, 1, bill, filled=True)
            local.draw_line(cx - 1, hy + 1, cx + 1, hy + 1, bill_l)
    else:
        if not sleeping:
            local.draw_rect(9 + beat.stride, 18 + beat.left, 2, 2, foot, filled=True)
            local.draw_rect(13 - beat.stride, 18 + beat.right, 2, 2, darken(foot, 0.78), filled=True)
        _belly(local, 11, 14, 5, 4, beat, sleeping, body_d)
        local.draw_ellipse(11, 13 + bob - breath, 5, 3, body, filled=True)
        local.draw_ellipse(10, 12 + bob - breath, 3, 2, body_l, filled=True)
        # Tail feather tip
        tail = bob + (0 if sleeping else beat.late)
        local.draw_polygon([(6, 13 + bob), (4, 11 + tail), (7, 11 + bob)], body, filled=True)
        # Head + flat duck bill facing right. It goes forward when the body rises, and the body catches up.
        hy = 8 + beat.head + beat.graze
        hx = 15 + (1 if beat.graze or sway else 0)
        local.draw_ellipse(hx, hy, 3, 3, head, filled=True)
        local.draw_line(hx - 1, hy - 2, hx + 1, hy - 2, head_l)
        local.draw_rect(hx + 2, hy, 3, 2, bill, filled=True)
        local.draw_line(hx + 2, hy, hx + 4, hy, bill_l)
        if sleeping:
            local.draw_line(hx + 1, hy - 1, hx + 2, hy - 1, eye)
        else:
            local.set_pixel(hx + 1, hy - 1, eye)
            local.set_pixel(hx + 1, hy - 2, (255, 255, 255, 255))

    canvas.blit(local, x, y, flip_x=(direction == "left"))
    _feeling(canvas, op, direction, pose, frame, palette, x, y, 24)


def draw_rabbit(
    canvas: Canvas,
    x: int,
    y: int,
    palette: dict[str, RGBA],
    direction: str,
    pose: str,
    frame: int,
    op: dict[str, Any],
) -> None:
    """Render a 24x24 4-direction cozy rabbit with tall ears, cotton tail, and hopping walk."""
    local = Canvas(24, 24)
    pal = _resolve_pal(_RABBIT_PALETTES, str(op.get("variant", "white")))
    body, body_l, body_d = pal["body"], pal["body_l"], pal["body_d"]
    ear_in, nose, eye = pal["ear_in"], pal["nose"], pal["eye"]

    sleeping, hops = pose in ASLEEP, pose in ("walk", "run")
    # a hop: sits, pushes with the hind feet, flies with the ears back, lands on the front ones
    beat = Beat(*((0, 0, 0, 0), (-1, -2, 0, -1), (-2, -2, -2, -2), (0, 1, -1, 0))[frame % 4]) if hops else _beat(pose, frame, 1)
    bob, breath = beat.body, beat.late if sleeping else 0
    back = sleeping or hops and frame % 4 in (1, 2)

    if op.get("shadow", True):
        _draw_shadow(local, 12, 20, 4 if beat.left < 0 and beat.right < 0 else 5, 2, palette)

    if direction in ("down", "up"):
        # Hind feet
        if not sleeping:
            local.draw_ellipse(9, 19 + min(beat.left, beat.right) if hops else 19 + beat.left, 2, 1, body_d, filled=True)
            local.draw_ellipse(15, 19 + min(beat.left, beat.right) if hops else 19 + beat.right, 2, 1, body_d, filled=True)
        # Tall rabbit ears, behind the head when the wind or sleep lays them down
        hy, tall = 11 + beat.head + beat.graze, 3 if back else 6
        wide = 1 if back else 0
        local.draw_rect(9 - wide, hy - 2 - tall, 2, tall, body, filled=True)
        local.draw_rect(13 + wide, hy - 2 - tall, 2, tall, body, filled=True)
        # Round body & head
        _belly(local, 12, 15, 5, 4, beat, sleeping, body_d)
        local.draw_ellipse(12, 14 + bob - breath, 5, 3, body, filled=True)
        local.draw_ellipse(12, hy, 4, 3, body, filled=True)
        local.draw_ellipse(11, hy - 2, 2, 1, body_l, filled=True)
        if direction == "up":
            local.draw_circle(12, 16 + bob - (beat.late if not sleeping else 0), 2, body_l, filled=True)
        else:
            local.draw_line(10 - wide, hy - 1 - tall, 10 - wide, hy - 4, ear_in)
            local.draw_line(14 + wide, hy - 1 - tall, 14 + wide, hy - 4, ear_in)
            local.set_pixel(12, hy + 1, nose)
            if sleeping:
                local.draw_line(9, hy, 10, hy, eye)
                local.draw_line(14, hy, 15, hy, eye)
            else:
                local.set_pixel(10, hy, eye)
                local.set_pixel(14, hy, eye)
    else:
        if not sleeping:
            reach = 1 if hops and frame % 4 == 2 else 0
            local.draw_ellipse(9 - reach, 19 + beat.left, 2, 1, body_d, filled=True)
            local.draw_ellipse(15 + reach, 19 + beat.right, 2, 1, body, filled=True)
        _belly(local, 11, 15, 5, 4, beat, sleeping, body_d)
        local.draw_ellipse(11, 14 + bob - breath, 5, 3, body, filled=True)
        local.draw_ellipse(10, 12 + bob - breath, 3, 2, body_l, filled=True)
        # Cotton puff tail on left
        local.draw_circle(6, 15 + bob + (0 if sleeping else beat.late), 2, body_l, filled=True)
        # Head + tall ear + nose facing right
        hy = 11 + beat.head + beat.graze
        hx = 15 + (1 if beat.graze else 0)
        local.draw_ellipse(hx, hy, 3, 3, body, filled=True)
        if back:
            local.draw_rect(hx - 6, hy - 4, 6, 2, body, filled=True)
            local.draw_line(hx - 5, hy - 3, hx - 2, hy - 3, ear_in)
        else:
            tip = 0 if sleeping else beat.late
            local.draw_rect(hx - 2, hy - 8 + tip, 2, 6 - tip, body, filled=True)
            local.draw_line(hx - 2, hy - 7 + tip, hx - 2, hy - 4, ear_in)
        local.set_pixel(hx + 3, hy + 1, nose)
        if sleeping:
            local.draw_line(hx + 1, hy - 1, hx + 2, hy - 1, eye)
        else:
            local.set_pixel(hx + 1, hy - 1, eye)
            local.set_pixel(hx + 1, hy - 2, (255, 255, 255, 255))

    canvas.blit(local, x, y, flip_x=(direction == "left"))
    _feeling(canvas, op, direction, pose, frame, palette, x, y, 24)
