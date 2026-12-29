"""Props of a farm, placed pixel by pixel with the letters of ``scenery_art``.

Straw is the gold ramp: o dark, O base, e light. Sackcloth: p base, q shade. Paint and cloth: t shade, u base, n light.
"""

from __future__ import annotations

SCARECROW = (
    "......eOo.......",
    ".....eOOOo......",
    ".....eOOOo......",
    ".....tuuut......",
    "..eeOOOOOOOoo...",
    "...oqpppppqo....",
    "....pKppKpq.....",
    "....pppppqq.....",
    "....qpKKKpq.....",
    ".....qqqqq......",
    "...nuuuuuuut....",
    "LBnuuuuuuuuutLBD",
    "eenuuuuuuuuuttOe",
    "O.ennuuuuutt.e.O",
    "....nuuuuut.....",
    "....nuCCuut.....",
    "....nuCLuut.....",
    "....nuuuutt.....",
    "....ttutttt.....",
    "....OeOoOeo.....",
    ".....O.LB.O.....",
    ".......LB.......",
    ".......LD.......",
    ".......LB.......",
    ".......LD.......",
    "......gLBg......",
    ".....vsBDKv.....",
)

HAY = ((  # tied with two ropes, and rolled up
    ".eeeeLeeeLeee.",
    "eeOeeLeeeLeeOe",
    "eOeeeBeeeBeeee",
    "OOOOOBOOOBOOOO",
    "OoOOOBOoOBOOoo",
    "oOOoODOOODoOOo",
    "OOoOOBOOoBOOoo",
    "OoOOoDoOODOoOo",
    "oOOoOBOOOBOOoo",
    "OooOODOoODoooo",
    "ooDooKoooKooDo",
), (
    "....eeeeeee.....",
    "..eeOOOOOOeeO...",
    ".eOOoooooOOeOO..",
    ".eOoOOOOOoOOeOo.",
    "eOoOOoooOOoOOOoo",
    "eOoOoOOOoOoOOOoo",
    "eOoOoOooOOoOOOoo",
    "eOoOOoOOOoOOOooo",
    "eOOoOOOooOOOOooo",
    ".OOOoooOOOOOOoo.",
    ".oOOOOOOOOOOooo.",
    "..ooOOOOOOoooo..",
    "....oDoooDoo....",
))

WHEEL = (
    "...CLLLC...",
    "..LBDDDBL..",
    ".LD.KLK.DL.",
    "CB..KLK..BC",
    "LDKKBLBKKDB",
    "LDLLLCLLLDB",
    "LDKKBLBKKDB",
    "CB..KLK..BD",
    ".LD.KLK.DB.",
    "..LBDDDBD..",
    "...BDDDD...",
)

HIVE = (
    "..CCCCCCCCCC..",
    ".CLLLLLLLLLLB.",
    ".DDDDDDDDDDDD.",
    "..nnnnnnnnnt..",
    "..nuuuuuuuut..",
    "..nuutKKtuut..",
    "..nuuuuuuuut..",
    "..tttttttttt..",
    "..nnnnnnnnnt..",
    "..nuuuuuuuut..",
    "..nuKKKKKKut..",
    "..tuuuuuuutt..",
    "..LBBBBBBBBD..",
    "..LD......BD..",
)

TROUGH = (
    ".CCCCCCCCCCCCCCCCCCCCCCCCCCCC.",
    "CLWWnnnnnnnnnnnnnnnnnnnnnnnnLB",
    "CLnnnnnnnnnnnnnnnWWWnnnnnnnnLB",
    "CLuuuuuuuuuuuuuuuuuuuuuuuuuuLB",
    "LLLLLLLLLLLLLLLLLLLLLLLLLLLLLB",
    "LBBBBBBBBBDBBBBBBBBBBBBDBBBBBD",
    "BDDDDDDDDDDDDDDDDDDDDDDDDDDDDK",
    "LBBBBBDBBBBBBBBBBDBBBBBBBBBBBD",
    "DDDDDDDDDDDDDDDDDDDDDDDDDDDDDK",
    ".LBD......................LBD.",
    ".LDK......................BDK.",
)
