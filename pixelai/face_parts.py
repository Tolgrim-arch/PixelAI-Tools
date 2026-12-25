"""Small hand-placed stamps for the ``face`` op: eyes, mouths, brows and emotion marks.

On a 32 pixel portrait an eye is five pixels wide, so its shape is pixel lettering,
not geometry. Eye stamps are drawn for the eye on the right (outer corner on the
right) and mirrored for the other one; the iris is a separate layer so both eyes
look the same way.
"""

from __future__ import annotations

# K lash, k soft lash end, o inside of the eye, s eyelid shade on the skin.
EYES = {
    "round": [".KKKK", "KoooK", ".ooo.", ".ooo."],
    "sharp": ["...KK", ".KKKK", "KoooK", ".ooo."],
    "soft": [".KKK.", "KKKKK", ".oooK", ".ooo."],
    "narrow": [".....", "KKKKK", ".oook", "....."],
    "half": ["sssss", "KKKKK", ".ooo.", "....."],
    "angry": ["....K", "KKKKK", ".ooo.", ".ooo."],
    "wide": [".KKK.", "KoooK", "KoooK", ".ooo.", ".kkk."],
    "worry": [".KK..", "KKKKK", ".oooK", ".ooo."],
    "closed": [".....", ".....", "K...K", ".KKK."],
    "happy": [".....", ".KKK.", "K...K", "....."],
    "squeeze": ["KK...", "..KK.", "KK...", "....."],
    "blank": [".KKK.", "KoooK", "KoooK", "KoooK", ".KKK."],
}
# Row of each stamp that sits on the eye line (the middle of the iris).
EYE_ROW = 2
SHUT = {"closed", "happy", "squeeze"}

# P pupil, D dark iris under the lid, I iris, L light iris, G catchlight.
IRISES = {
    "normal": ["PP", "GI", "IL"],
    "large": ["PPP", "GIP", "ILI"],
    "small": ["P", "P"],
    "dot": ["P"],
}

# m lip line, M inside of the mouth, T tongue, W teeth.
MOUTHS = {
    "neutral": ["mmm"],
    "smile": ["m...m", ".mmm."],
    "smirk": ["....m", "mmmm."],
    "frown": [".mmm.", "m...m"],
    "pout": [".mm.", "m..m"],
    "wavy": ["mm..m", "..mm."],
    "talk": ["mmmm", ".TT."],
    "open": ["mWWWm", "mMTMm", ".mmm."],
    "laugh": ["mWWWWWm", "mMMMMMm", ".mTTTm.", "..mmm.."],
    "grin": ["mWWWWm", ".mWWm."],
    "grit": ["mmmmm", "WmWmW", "mmmmm"],
    "shout": [".mmmm.", "mWWWWm", "mMMMMm", "mMTTMm", ".mmmm."],
    "wail": [".mmm.", "mMMMm", "mMMMm", "mTTTm"],
    "gasp": [".mm.", "mMMm", "mMMm", ".mm."],
    "small": ["MM"],
    "yuck": ["mm.mm", ".mTT.", "..TT."],
}

# Each brow is (inner, bend, outer) relative to the eye on the right; y grows downward.
BROWS = {
    "calm": ((-4, -7), (1, -8), (5, -7)),
    "raised": ((-4, -10), (1, -12), (6, -10)),
    "angry": ((-5, -5), (0, -7), (6, -10)),
    "stern": ((-5, -6), (0, -7), (6, -8)),
    "sad": ((-4, -11), (1, -9), (6, -6)),
    "worry": ((-4, -10), (0, -10), (6, -7)),
}

# Emotion marks. B bright water, b water, d water shade, R red, r soft red, W white, k ink, y yellow.
MARKS = {
    "drop": [".k.", "kBk", "Bbb", "kdk"],
    "tear": ["B", "b"],
    "vein": ["R.R.", ".RRR", "RRR.", ".R.R"],
    "bubble": [".kk.", "kWbk", "kbbk", ".kk."],
    "heart": ["RR.RR", "RWRRR", ".RRR.", "..R.."],
    "question": ["WWW", "..W", ".W.", "...", ".W."],
    "shock": ["W.W.W", "W.W.W"],
}

# eyes: shape for both, or (screen left, screen right). ``None`` keeps the character's own eye.
EXPRESSIONS = {
    "neutral": {"brow": "calm", "mouth": "neutral"},
    "smile": {"brow": "calm", "mouth": "smile"},
    "happy": {"eyes": "happy", "brow": "raised", "mouth": "laugh", "blush": 1},
    "grin": {"brow": "raised", "mouth": "grin"},
    "wink": {"eyes": (None, "happy"), "brow": ("calm", "raised"), "mouth": "open", "blush": 1},
    "smug": {"eyes": "half", "brow": ("stern", "raised"), "mouth": "smirk"},
    "determined": {"brow": "stern", "mouth": "smirk"},
    "talk": {"brow": "calm", "mouth": "talk"},
    "angry": {"eyes": "angry", "brow": "angry", "mouth": "frown"},
    "furious": {"eyes": "angry", "iris": "small", "brow": "angry", "mouth": "grit", "marks": ["vein"]},
    "shout": {"eyes": "angry", "brow": "angry", "mouth": "shout"},
    "sad": {"eyes": "worry", "brow": "sad", "mouth": "frown", "gaze": (-1, 1)},
    "cry": {"eyes": "worry", "brow": "sad", "mouth": "wavy", "blush": 1, "marks": ["tear"]},
    "sob": {"eyes": "closed", "brow": "sad", "mouth": "wail", "blush": 2, "marks": ["stream"]},
    "worried": {"eyes": "worry", "brow": "worry", "mouth": "wavy", "marks": ["drop"]},
    "scared": {"eyes": "wide", "iris": "small", "brow": "sad", "mouth": "wail", "marks": ["drop"]},
    "surprised": {"eyes": "wide", "brow": "raised", "mouth": "gasp"},
    "shocked": {"eyes": "blank", "iris": "dot", "brow": "raised", "mouth": "small", "marks": ["shock"]},
    "embarrassed": {"eyes": "worry", "brow": "worry", "mouth": "wavy", "blush": 3, "gaze": (1, 0)},
    "pain": {"eyes": "squeeze", "brow": "sad", "mouth": "grit"},
    "disgusted": {"eyes": "half", "brow": ("angry", "stern"), "mouth": "yuck", "gaze": (1, 0)},
    "confused": {"brow": ("stern", "raised"), "mouth": "pout", "marks": ["question"]},
    "asleep": {"eyes": "closed", "brow": "calm", "mouth": "small", "marks": ["bubble"]},
    "tired": {"eyes": "half", "brow": "sad", "mouth": "neutral"},
    "love": {"eyes": "happy", "brow": "raised", "mouth": "smile", "blush": 3, "marks": ["heart"]},
    "menacing": {"eyes": "angry", "brow": "angry", "mouth": "smirk", "shade": True},
}
