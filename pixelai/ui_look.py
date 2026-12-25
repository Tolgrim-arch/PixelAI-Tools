"""Materials and chrome styles of an interface: one look dresses every part the same way."""

from __future__ import annotations

from dataclasses import dataclass, replace

from pixelai.color import RGBA, lerp_rgba, parse_color
from pixelai.tone_ramp import texture_ramp, to_oklch

# ink, dark, mid, light, white
FRAMES = {
    "silver": ("#1c1a27", "#5b6375", "#8d97a8", "#cfd5dd", "#ffffff"),
    "iron": ("#15151e", "#363b4b", "#59617a", "#8c97ad", "#d5e0ee"),
    "gold": ("#28141f", "#8c4722", "#cf8a2b", "#f6cd57", "#fff8cc"),
    "bronze": ("#22131b", "#6a3829", "#a8633a", "#dd9b60", "#ffe5bb"),
    "wood": ("#2a1718", "#5e3626", "#8f5836", "#bd8550", "#e6bb82"),
    "bone": ("#2b1d2b", "#8a7080", "#bba7a6", "#e6d9cc", "#fffaf0"),
    "amethyst": ("#251b3d", "#6f3fa6", "#a06be0", "#a99bff", "#dccbff"),
    "navy": ("#232c5c", "#c98a4a", "#f7c65a", "#fdf3df", "#ffffff"),
    "ink": ("#17131c", "#4a3f52", "#8a7a8e", "#d8cbd6", "#ffffff"),
}


@dataclass(frozen=True)
class Style:
    """``rings`` run from the outside in: ink, rail, line, well or trim."""

    frame: str
    content: str
    accent: str
    rings: tuple[str, ...]
    button_rings: tuple[str, ...]
    corner: int
    lip: int
    plates: bool
    pattern: str  # behind button labels
    panel_pattern: str
    inlay: bool  # a quiet line that follows the inside of a panel
    ornament: str  # small mark at both ends of a button
    volume: str  # glass, soft or flat: how a fill is modeled
    about: str


STYLES = {
    "metal": Style("silver", "#3a3444", "#b3202c", ("ink", "rail", "rail", "well"), ("ink", "rail", "well"),
                   2, 2, True, "none", "none", True, "stud", "glass",
                   "Beveled metal rails, corner plates with a stone, glassy fills. Fantasy, action RPG, gothic."),
    "arcane": Style("amethyst", "#5b4590", "#5f4a9c", ("ink", "line"), ("ink", "line"),
                    0, 2, False, "clouds", "stars", False, "star", "glass",
                    "A bright line on a dark border, a thick colored lower edge and drifting shapes. Magic, night, dream."),
    "cozy": Style("navy", "#fbf3e4", "#fbc95c", ("ink", "line"), ("ink", "white"),
                  2, 1, False, "none", "none", True, "none", "soft",
                  "Colored border, cream line, flat warm faces. Farming, puzzle, mobile, tools."),
    "retro": Style("ink", "#4d4150", "#dcc6a0", ("white", "rail", "trim", "well"), ("ink",),
                   1, 0, False, "none", "plaid", False, "pointer", "flat",
                   "White outer line, stitched trim and flat buttons that invert when selected. Classic turn-based RPG."),
}
VOLUMES = ("glass", "soft", "flat")
PATTERNS = ("none", "clouds", "stars", "plaid", "lattice")


@dataclass(frozen=True)
class Look:
    style: Style
    frame: tuple[RGBA, ...]
    content: RGBA
    accent: RGBA
    pattern: str
    panel_pattern: str

    def with_accent(self, color: RGBA) -> "Look":
        return replace(self, accent=color)


def _frame_ramp(value, palette) -> tuple[RGBA, ...]:
    if isinstance(value, str) and value in FRAMES:
        return tuple(parse_color(c) for c in FRAMES[value])
    try:
        ramp = texture_ramp(_opaque(parse_color(value, palette)))
    except ValueError as error:
        raise ValueError(f"Unknown frame {value!r}: use {', '.join(FRAMES)} or a color. {error}") from None
    return (deepest(ramp), ramp[1], ramp[3], ramp[5], ramp[6])


def _opaque(color: RGBA) -> RGBA:
    return (*color[:3], 255)


def deepest(ramp) -> RGBA:
    """Border ink of a colored part: darker than any tone inside it."""
    return lerp_rgba(ramp[0], (12, 6, 18, 255), 0.45)


def make_look(style="metal", frame=None, content=None, accent=None, pattern=None, palette=None) -> Look:
    if style not in STYLES:
        raise ValueError(f"Unknown interface style {style!r}. Choose from {', '.join(STYLES)}")
    if pattern is not None and pattern not in PATTERNS:
        raise ValueError(f"Unknown pattern {pattern!r}. Choose from {', '.join(PATTERNS)}")
    base = STYLES[style]
    return Look(base, _frame_ramp(frame or base.frame, palette), _opaque(parse_color(content or base.content, palette)),
                _opaque(parse_color(accent or base.accent, palette)), pattern or base.pattern, pattern or base.panel_pattern)


def ramp(color: RGBA) -> tuple[RGBA, ...]:
    """Seven tones: 0 deepest, 3 the color itself, 6 glint."""
    tones = texture_ramp(color)
    if 235 < to_oklch(color)[2] < 285 and to_oklch(color)[1] > 0.06:
        # Blue is already the cool end: turning its shadows further makes an empty mana bar violet.
        return (*texture_ramp(color, "neutral")[:3], *tones[3:])
    return tones


def text_colors(face: RGBA, ink: RGBA) -> tuple[RGBA, RGBA | None]:
    """Readable label color for a face, and its one-pixel shadow when the label is light."""
    if to_oklch(face)[0] < 0.68:
        return (255, 252, 244, 255), lerp_rgba(face, ink, 0.8)
    return lerp_rgba(ink, face, 0.08), None


def faded(color: RGBA, toward: RGBA, amount: float = 0.45) -> RGBA:
    """Disabled version: less color and closer to the panel, never just darker."""
    gray = round(0.3 * color[0] + 0.59 * color[1] + 0.11 * color[2])
    return lerp_rgba(lerp_rgba(color, (gray, gray, gray, 255), 0.55), toward, amount)
