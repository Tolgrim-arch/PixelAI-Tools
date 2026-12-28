"""What years do to stone, placed pixel by pixel: moss, cracks, a stone that fell out.

Each mark fits in one cell and stays clear of its sides, so a map can throw it anywhere and a tile can carry it.
Letters are tones: k joint, d dark, b base, l lit, v void. Moss is n dark, m middle, M light. Gravel and puddles have their own.
"""

from __future__ import annotations

from typing import NamedTuple

MOSS = {"n": "#4f6350", "m": "#6b8055", "M": "#8ea565"}
PUDDLE = {"a": "#8791a3", "A": "#a7b4c1", "W": "#dbe5e4"}


class Mark(NamedTuple):
    """A drawing on the front of a wall. It hangs from the crown, or it stands on the floor."""

    rows: tuple[str, ...]
    hangs: bool = False


WALL_MARKS = (
    Mark((  # moss that comes over the crown
        "..MMmMMMmMMm..",
        ".mMmmMmmmMmmn.",
        ".nmmmnmmmmnmn.",
        "..nmm.nmmn.m..",
        "...mn..mm..n..",
        "...m...mn.....",
        "...n...m......",
        ".......n......"), hangs=True),
    Mark((  # a crack that opens the crown
        "......kk......",
        "......kv......",
        ".....kk.......",
        ".....k........",
        "....kk........",
        "....k.kk......",
        "...kk...k.....",
        "...k....k....."), hangs=True),
    Mark((  # moss that climbs from a damp floor
        "....MM........",
        "...MmmM.......",
        "...mmmm...MM..",
        "..Mmmmn..Mmmm.",
        ".MmmnmmMMmmmn.",
        ".mmmmnmmmmnmm.",
        "nmnmmmnnmmmmnn")),
    Mark((  # a crack from the floor
        ".........k....",
        "........kk....",
        "........k.....",
        "......kkl.....",
        ".....kk.......",
        ".....kl.......",
        "......k.......",
        "...kkkk.......",
        "..kk..kk......",
        ".......k......")),
)

FLOOR_MARKS = (  # moss is not here: it follows the joints of each floor
    ("d........", ".d.......", ".dd......", "...d.....", "...dd....", "..d..d...", "......dd.", "........d"),
    (".l.....", "lbd....", ".dd..l.", "....lbd", ".....dd"),
    (".......d", ".....dd.", ".d..d...", "..ddd...", "....d...", "....dd..", "......d."),
    (".eeed.", "eeeeed", "eeeedl", ".ddll."),
    ("......d.", ".....d..", "...ddd..", "..d...d.", ".d.....d"),
    ("...aaaaaa...", ".aaaaAAWaaa.", "aaaAAAaaaaaa", "aaaaaaaAaaa.", ".aaaaaaaaa..", "...aaaa....."),
    ("d......", "dd.....", ".d.....", ".ddd...", "...dd..", ".....d."),
    (".lb..", "lbbd.", ".ddd.", "...l.", "..lbd"),
)
