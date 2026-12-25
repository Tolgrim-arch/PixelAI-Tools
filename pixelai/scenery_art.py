"""Small map props placed pixel by pixel. Letters are tones of a few shared ramps, so every prop belongs to the same world.

Wood: K darkest, D dark, B base, L lit, C cut wood, R ring of the cut. Stone: 1 darkest to 5 lightest. Leaves: v deep, s shade,
m middle, g base, y sun. Clay: q dark, c base, h lit. Petals: p shade, f base, w light. A dot is transparent.
"""

from __future__ import annotations

# A trunk is 4 px wide under a 32 px crown and opens into roots. The stump is the same trunk after the axe.
TRUNK = (
    "..KKKK..",
    "..KDDK..",
    "..BBDK..",
    "..LBDK..",
    "..LBDK..",
    "..BBDK..",
    "..LBDK..",
    ".LBBDDK.",
    "LB.BD.DK",
)
SLIM_TRUNK = (".KKK.", ".KDK.", ".BDK.", ".LDK.", "LBDDK")

STUMP = (
    "...CCC...",
    "..CRCCC..",
    "..CCRCL..",
    "..BLLBK..",
    "..LBBDK..",
    "..BBDDK..",
    ".LBBDDDK.",
    "LB..BD.DK",
)
STUMP_SPROUT = (
    "..CCC.y..",
    ".CRCCCgy.",
    ".CCRCLs..",
    ".BLLBKm..",
    ".LBBDK...",
    ".BBDDK...",
    "LBBDDDK..",
    "B..BD.DK.",
)

ROCKS = ((
    "....555.....",
    "..5554443...",
    ".555444433..",
    ".554444333..",
    "5544443332..",
    "4444433332..",
    "44443333222.",
    ".33332222221",
    "..2222111.1.",
), (
    ".....55.....",
    "....5554....",
    "...555443...",
    "...554443...",
    "...544433...",
    "..5444332.5.",
    "..444433255.",
    "..3333222442",
    "...222211.1.",
), (
    "..555.......",
    ".55444......",
    ".5444335554.",
    ".4443355443.",
    ".3333254432.",
    "..222244322.",
    "....112221..",
))

POT = (
    "..hhccccqq..",
    "..hccccccq..",
    "...qqqqqq...",
    "...hccccq...",
    "...hccccq...",
    "...cccqqq...",
    "....qqqq....",
)
POT_PLANTS = ((  # round blossoms over dark leaves
    "....ww......",
    "...wffp.ww..",
    ".ww.fp.wffp.",
    "wffpgywwfp..",
    ".fpgswffpgy.",
    ".gmsgyfpgms.",
    "..smmsgsms..",
), (  # tall leaves
    ".....y......",
    "..y..gy..y..",
    "..gy.gy.yg..",
    "y..gygsyg..y",
    ".gy.gmsm.yg.",
    "..gmsgmsgm..",
    "...smsmsm...",
))

FERNS = ((
    "....yg......",
    ".y..ygs..yg.",
    ".yg.ygs.ygs.",
    "..ygsgs.ygs.",
    "y.ygsygsgs.y",
    "gy.gsygsgsyg",
    ".ggsgygsggs.",
    "..ggsgsggs..",
    "...vsssvv...",
), (
    "...y....y...",
    "...yg..ygs..",
    ".y.ygs.ygs.y",
    ".gy.gsygs.yg",
    "..gsgsygsggs",
    ".y.gsygsgs..",
    "gggsgsgsggg.",
    "..vssssssv..",
))

FLOWERS = ((
    "...y.......",
    ".w..g..w...",
    "wfwgs.wfw..",
    ".pg..w.p.y.",
    ".gs.wfwg.g.",
    "y.sg.p.gsg.",
    ".gsgsgsgs..",
), (
    "..w........",
    ".wfw..w..y.",
    "..p..wfw.g.",
    "y.g.y.p.gs.",
    ".gs.g.gg...",
    "..gsgsgs...",
), (
    ".......w...",
    "..w...wfw..",
    ".wfwy..p...",
    "..p.gs.g.w.",
    "..gs.gg.wfw",
    ".y.gsgs..p.",
    "..gsgsgsg..",
))

BUSHES = ((
    "....gygy......",
    "..gyyygggs....",
    ".gyygyyggmgs..",
    ".gyggggmgyggs.",
    "ggggmsggyygggs",
    "gmggssgggggmms",
    "msmmsggmgmmssv",
    "smssvsmmmssmsv",
    ".vsmssvsssvsv.",
    "..vvsvvvvsvv..",
), (
    "........ggs...",
    "...gyg.gyygs..",
    "..gyyygyyggms.",
    ".gyyggggggmms.",
    "ggyggmsgmgmssv",
    "ggmgmssgggmssv",
    "mmsmsvmgmmssv.",
    ".vssvvsmsssvv.",
    "...vv.vvvvv...",
))

# One cell of fence: a post in the middle and rails that reach the sides where another fence follows.
POST = ("CLL", "LBD", "LBD", "LBD", "LBD", "LBD", "LBD", "LBD", "LBD", "BDK", "BDK", "DKK")
