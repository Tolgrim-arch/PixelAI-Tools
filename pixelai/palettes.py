"""Built-in curated pixel art palettes."""

import os
from pathlib import Path
import re
from typing import Any
from pixelai.color import RGBA, parse_color
from pixelai.craft import profile as craft_profile
from pixelai.palette_files import FORMATS, is_palette_file, read_palette

_RAW_PALETTES: dict[str, dict[str, str]] = {
    "pico8": {
        "0": "#000000", "1": "#1d2b53", "2": "#7e2553", "3": "#008751",
        "4": "#ab5236", "5": "#5f574f", "6": "#c2c3c7", "7": "#fff1e8",
        "8": "#ff004d", "9": "#ffa300", "a": "#ffec27", "b": "#00e436",
        "c": "#29adff", "d": "#83769c", "e": "#ff77a8", "f": "#ffccaa",
    },
    "gameboy": {
        "0": "#0f380f", "1": "#306230", "2": "#8bac0f", "3": "#9bbc0f",
    },
    "sweetie16": {
        "0": "#1a1c2c", "1": "#5d275d", "2": "#b13e53", "3": "#ef7d57",
        "4": "#ffcd75", "5": "#a7f070", "6": "#38b764", "7": "#257179",
        "8": "#29366f", "9": "#3b5dc9", "a": "#41a6f6", "b": "#73eff7",
        "c": "#f4f4f4", "d": "#94b0c2", "e": "#566c86", "f": "#333c57",
    },
    "endesga32": {
        "0": "#be4a2f", "1": "#d77643", "2": "#ead4aa", "3": "#e4a672",
        "4": "#b86f50", "5": "#733e39", "6": "#3e2731", "7": "#a22633",
        "8": "#e43b44", "9": "#f77622", "a": "#feae34", "b": "#fee761",
        "c": "#63c74d", "d": "#3e8948", "e": "#265c42", "f": "#193c3e",
        "g": "#124e89", "h": "#0099db", "i": "#2ce8f5", "j": "#ffffff",
        "k": "#c0cbdc", "l": "#8b9bb4", "m": "#5a6988", "n": "#3a4466",
        "o": "#262b44", "p": "#181425", "q": "#ff0044", "r": "#68386c",
        "s": "#b55088", "t": "#f6757a", "u": "#e8b796", "v": "#c28569",
    },
    "cozy24": {
        "ink": "#21181b", "shadow": "#3b2d38",
        "soil_d": "#5c3c28", "soil": "#825438", "soil_l": "#a8734f",
        "wood_d": "#6e422c", "wood": "#9c603c", "wood_l": "#c98b5b",
        "grass_d": "#336840", "grass": "#589c4c", "grass_l": "#8cd660",
        "wheat_d": "#d48e3b", "wheat": "#f2bf52", "wheat_l": "#ffe680",
        "roof_d": "#8c3232", "roof": "#c24b38", "roof_l": "#e87858",
        "stone_d": "#596070", "stone": "#828c9e", "stone_l": "#b5bfd1",
        "water_d": "#326496", "water": "#4fa4c4", "water_l": "#8be0f0",
        "cream": "#fff5e4",
    },
    "mistria_portrait": {
        # Portrait-focused swatches calibrated from the supplied character
        # portrait references: warm skin, plum ink, muted workwear and straw.
        "ink": "#2b1b2b", "shadow": "#4a2d36",
        "skin": "#f2c38f", "skin_l": "#ffe0aa", "skin_d": "#b96d5c",
        "hair": "#6b3f35", "hair_l": "#925442", "hair_d": "#402538",
        "shirt": "#d9e5d2", "shirt_d": "#afc3b4",
        "garment": "#704b3b", "garment_d": "#4b302e",
        "accent": "#d69b4b", "gold": "#d69b4b", "soil": "#9a613b",
        "hat_color": "#d69b4b", "hat_light": "#fff0c9", "hat_dark": "#9a613b",
        "cream": "#fff0c9",
    },
    "retro_rpg24": {
        # Representative interior swatches sampled from a supplied JPEG
        # sheet. Excludes checkerboard and compression fringes; ink is
        # intentionally normalized to black for hard, four-color sprites.
        "ink": "#000000",
        "white": "#fdfcfd",
        "gray": "#9d9e9e",
        "steel": "#657486",
        "cream": "#fce59e",
        "yellow": "#fcef04",
        "ochre": "#fb9546",
        "orange": "#f77e03",
        "vermilion": "#fa3b03",
        "coral": "#fb7565",
        "lime": "#a3cd2a",
        "leaf": "#5ba51e",
        "moss": "#4a8106",
        "emerald": "#0ec176",
        "teal": "#1e7192",
        "ice": "#aae0fd",
        "sky": "#29adfd",
        "blue": "#0379fb",
        "violet": "#6b47fc",
        "electric_purple": "#9804fb",
        "orchid": "#fb7ffc",
        "magenta": "#de03ce",
        "berry": "#b6165a",
        "plum": "#5e0256",
    },
    "dawnbringer16": {
        "0": "#140c1c", "1": "#442434", "2": "#30346d", "3": "#4e4a4e",
        "4": "#854c30", "5": "#346524", "6": "#d04648", "7": "#757161",
        "8": "#597dce", "9": "#d27d2c", "a": "#8595a1", "b": "#6daa2c",
        "c": "#d2aa99", "d": "#6dc2ca", "e": "#dad45e", "f": "#deeed6",
    },
    "slso8": {
        "0": "#0d2b45", "1": "#203c56", "2": "#544e68", "3": "#8d697a",
        "4": "#d08159", "5": "#ffaa5e", "6": "#ffd4a3", "7": "#ffecd6",
    },
    "oil6": {
        "0": "#fbf5ef", "1": "#f2d3ab", "2": "#c69fa5",
        "3": "#8b6d9c", "4": "#494d7e", "5": "#272744",
    },
    "nyx8": {
        "0": "#08141e", "1": "#0f2a3f", "2": "#20394f", "3": "#f6d6bd",
        "4": "#c3a38a", "5": "#997577", "6": "#816271", "7": "#4e495f",
    },
    "dungeon16": {
        "0": "#141013", "1": "#261c24", "2": "#3b2c38", "3": "#574652",
        "4": "#7a6874", "5": "#a899a2", "6": "#d9cfc8", "7": "#fff6e8",
        "8": "#6e222b", "9": "#b53636", "a": "#e07a3b", "b": "#f5c259",
        "c": "#2e4d3e", "d": "#518259", "e": "#35537a", "f": "#6ba2c9",
    },
    "cyberpunk16": {
        "0": "#0b0a14", "1": "#19152b", "2": "#2c2247", "3": "#4c326e",
        "4": "#7d3c8a", "5": "#c44594", "6": "#ff5ca8", "7": "#ffb8dc",
        "8": "#10324a", "9": "#185d7d", "a": "#23a3bd", "b": "#5cf2e6",
        "c": "#e0f7ff", "d": "#ff9e3d", "e": "#ffe65c", "f": "#7aff7a",
    },
    "autumn16": {
        "0": "#1f1414", "1": "#3d221c", "2": "#663624", "3": "#994f2b",
        "4": "#cc7633", "5": "#eba84b", "6": "#fae08c", "7": "#fff7d6",
        "8": "#423926", "9": "#6e6138", "a": "#9c8c4b", "b": "#c4b668",
        "c": "#3b4d47", "d": "#5f7a6c", "e": "#8fa899", "f": "#c7d6cc",
    },
    "resurrect64": {
        "0": "#2e222f", "1": "#3e3546", "2": "#625565", "3": "#966c6c",
        "4": "#ab947a", "5": "#694f62", "6": "#7f708a", "7": "#9babb2",
        "8": "#c7dcd0", "9": "#ffffff", "a": "#6e2727", "b": "#b33831",
        "c": "#ea4f36", "d": "#f57d4a", "e": "#ae2334", "f": "#e83b3b",
        "g": "#fb6b1d", "h": "#f79617", "i": "#f9c22b", "j": "#7a3045",
        "k": "#9e4539", "l": "#cd683d", "m": "#e6904e", "n": "#fbb954",
        "o": "#4c3e24", "p": "#676633", "q": "#a2a947", "r": "#d5e04b",
        "s": "#fbff86", "t": "#165a4c", "u": "#239063", "v": "#1ebc73",
        "w": "#91db69", "x": "#cddf6c", "y": "#313638", "z": "#374e4a",
        "A": "#547e64", "B": "#92a984", "C": "#b2ba90", "D": "#0b5e65",
        "E": "#0b8a8f", "F": "#0eaf9b", "G": "#30e1b9", "H": "#8ff8e2",
        "I": "#323353", "J": "#484a77", "K": "#4d65b4", "L": "#4d9be6",
        "M": "#8fd3ff", "N": "#45293f", "O": "#6b3e75", "P": "#905ea9",
        "Q": "#a884f3", "R": "#eaaded", "S": "#753c54", "T": "#a24b6f",
        "U": "#cf657f", "V": "#ed8099", "W": "#831c5d", "X": "#c32454",
        "Y": "#f04f78", "Z": "#f68181", "!": "#fca790", "@": "#fdcbb0",
    },
}

_PALETTE_TAGS: dict[str, list[str]] = {
    "pico8": ["retro", "console", "16-color", "vibrant"],
    "gameboy": ["retro", "handheld", "4-color", "monochrome", "green"],
    "sweetie16": ["indie", "16-color", "versatile", "vibrant"],
    "endesga32": ["indie", "32-color", "rpg", "versatile"],
    "cozy24": ["cozy", "farm", "24-color", "warm", "rpg"],
    "mistria_portrait": ["portrait", "cozy", "warm", "character"],
    "retro_rpg24": ["retro", "rpg", "24-color", "character", "vibrant"],
    "dawnbringer16": ["classic", "16-color", "rpg", "fantasy"],
    "slso8": ["8-color", "sunset", "warm", "minimal"],
    "oil6": ["6-color", "pastel", "cozy", "minimal"],
    "nyx8": ["8-color", "night", "moody", "minimal"],
    "dungeon16": ["16-color", "dungeon", "dark", "rpg", "fantasy"],
    "cyberpunk16": ["16-color", "neon", "scifi", "cyberpunk"],
    "autumn16": ["16-color", "autumn", "warm", "nature", "cozy"],
    "resurrect64": ["64-color", "indie", "rich", "versatile"],
}


_CRAFT = craft_profile()
_RAW_PALETTES[_CRAFT["palette_name"]] = _CRAFT["palette"]
_PALETTE_TAGS[_CRAFT["palette_name"]] = ["pixelbot", "13-color", "hue-shifted", "shared-ramps"]

def list_palettes() -> dict[str, dict[str, str]]:
    """Return all built-in palette definitions."""
    return _RAW_PALETTES


def _spoken(name: str) -> str:
    """The ways to write the name of a palette: "Game Boy", "pico-8", "sweetie 16"."""
    return r"game[ -]?boy" if name == "gameboy" else re.sub(r"_|(?<=\D)(?=\d+$)", "[ _-]?", name)


_BEFORE = r"(?:\b(?:con|with|in|en|de|del|la|las|los|the|a|al|estilo|style|paleta|palette|colores|colors|tipo|como)\s+)*"
_AFTER = r"(?:\s+(?:style|palette|cl[aá]sic[oa]|classic))*"


def palette_in(text: str) -> tuple[str | None, str]:
    """The built-in palette that a request names, and the request without it: "espada estilo Game Boy" is a sword in gameboy."""
    for name in _RAW_PALETTES:
        rest, found = re.subn(rf"{_BEFORE}\b{_spoken(name)}\b{_AFTER}", " ", text, count=1, flags=re.IGNORECASE)
        if found:
            return name, " ".join(rest.split()).strip(" ,.")
    return None, text


def search_palettes(query: str = "") -> list[dict[str, Any]]:
    """Search built-in palettes by name or tag."""
    q = palette_in(query)[0] or query.strip().lower()
    results = []
    for name in sorted(_RAW_PALETTES):
        colors = _RAW_PALETTES[name]
        tags = _PALETTE_TAGS.get(name, [])
        if not q or q in name.lower() or any(q in t for t in tags):
            results.append({
                "name": name,
                "count": len(colors),
                "tags": tags,
                "colors": list(colors.values()),
            })
    return results


def get_palette(name: str) -> dict[str, RGBA]:
    """Return a palette parsed into RGBA tuples: a built-in one by name, or the one in a .hex, .gpl, .pal, .json or .png file."""
    if is_palette_file(name):
        return read_palette(name)
    key = name.strip().lower()
    if key not in _RAW_PALETTES:
        available = ", ".join(sorted(_RAW_PALETTES))
        raise ValueError(f"Unknown palette {name!r}. Use a file ({', '.join(FORMATS)}) or one of: {available}")
    return {k: parse_color(v) for k, v in _RAW_PALETTES[key].items()}


def palette_for(name: str, folder: str | Path) -> str:
    """The same palette as a spec inside ``folder`` has to name it. Fails at once when it does not exist."""
    get_palette(name)
    if not is_palette_file(name):
        return name.strip().lower()
    try:
        return Path(os.path.relpath(name, folder)).as_posix()
    except ValueError:  # on another drive
        return Path(name).resolve().as_posix()


def resolve_palette(
    raw_palette: str | dict[str, Any] | list[str] | None,
    palette_ext: dict[str, Any] | None = None,
) -> dict[str, RGBA]:
    """Resolve base palette (name, file, dict or list) and merge optional palette_ext."""
    if not raw_palette:
        palette: dict[str, RGBA] = {}
    elif isinstance(raw_palette, str):
        palette = get_palette(raw_palette)
    elif isinstance(raw_palette, list):
        palette = {str(k): parse_color(v) for k, v in enumerate(raw_palette)}
    else:
        palette = {k: parse_color(v) for k, v in raw_palette.items()}

    if palette_ext:
        for k, v in palette_ext.items():
            palette[k] = parse_color(v, palette)
    return palette
