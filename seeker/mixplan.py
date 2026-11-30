"""What a mix gets, per genre: insert effects, reverb and echo buses, sidechains and
the master chain. Engine.mix applies it to whatever rack and mixer it finds.

Channels are sorted into kinds by name (the way Pattern Seeker names channels, and
the way hand-written pieces name theirs: "Violins", "Brass", "808"), so a plan
works for a generated beat and a hand-written instrumental alike.

Every value is on the plugin's own 0-1 scale, chosen from what the plugin showed
when it was set live (2026-11-29):
  Fruity Reeverb 2  Decay 0.05 ~ 1.1 s, 0.09 = 1.9 s, 0.12 = 2.5 s; Low cut 0.06 =
                    198 Hz; High cut 0.2 = 4.8 kHz, 0.25 = 5.9 kHz; Predelay 0.03 =
                    31 ms, 0.04 = 39 ms; Dry 0.8 = 100%.
  Fruity Delay 3    synced Time 0.187 = "3:0" (a dotted 8th), 0.25 = "4:1" (a beat).
  Fruity Fast Dist  Pre amp 0.4 = 60%.
  Fruity Limiter    Comp threshold 0.2 = -22 dB; ratio 0.8 = 4.6:1.
  CF-76 (1176)      Input / Output 0-1 = -48..0 dB, unity at -30 / -18, so Input +
                    Output kept at -48 dB keeps the level; Ratio 0 = 4:1, 0.25 =
                    8:1, 1 = All; Attack / Release 0-1 = 1..7 (7 fastest); Analog
                    0 = off (its default adds 60 Hz hum).
  CF-2A (LA-2A)     Peak Reduction 0-1 = 0-100 (30 ~ 3 dB, 40 ~ 5.6 dB of GR).
None of it was chosen by ear: the user listens and it gets tuned.
"""

import re

# ---- kinds of channel ----------------------------------------------------------------------
KINDS = [   # first match wins: orchestral plurals before "bass", fx before drums
    ("fx", r"crash|cymbal|riser|impact|sweep|reverse|uplift|downlift|\bfx\b|noise"),
    ("strings", r"violin|viola|cello|string|orchestra|basses|contrabass|pizz|harp"),
    ("brass", r"brass|horn|trumpet|trombone|tuba|sax|flute|oboe|clarinet|bassoon|winds?\b"),
    ("kick", r"kick|\bbd\b"),
    ("snare", r"snare|\bsd\b"),
    ("clap", r"clap|snap"),
    ("hat", r"hat|\bhh\b|ride|shaker|tamb"),
    ("perc", r"perc|rim|tom\b|conga|bongo|cowbell|glitch|timpani"),
    ("bass", r"808|bass|\bsub\b|reese|log drum"),
    ("guitar", r"guitar|gtr|tele|strat"),
    ("pad", r"pad|choir|atmos|ambien|drone|texture"),
    ("lead", r"lead|bell|pluck|arp|glock|vibe|synth|melod|whistle|vox|vocal|chop|music ?box|celest|kalimba"),
    ("keys", r"piano|keys|rhodes|wurli|organ|\bep\b|chord|sampel|sample|harpsichord"),
]
ROLE_KIND = {"kick": "kick", "snare": "snare", "clap": "clap", "hat": "hat", "openhat": "hat",
             "perc": "perc", "bass": "bass", "chords": "keys", "pad": "pad", "guitar": "guitar"}
DRUM_KINDS = ("kick", "snare", "clap", "hat", "perc")


def kind_of(name, role=None):
    low = (name or "").lower()
    for kind, pattern in KINDS:
        if re.search(pattern, low):
            return kind
    return ROLE_KIND.get(role, "other")


# ---- the effects, as (plugin, params) ------------------------------------------------------
HALL = ("Fruity Reeverb 2", {"Dry level": 0.0, "Wet level": 0.8, "Low cut": 0.06,
                             "High cut": 0.25, "Predelay": 0.04, "Room size": 0.8,
                             "Decay time": 0.12, "High damping": 0.2,
                             "Early reflection level": 0.3})
ROOM = ("Fruity Reeverb 2", {"Dry level": 0.0, "Wet level": 0.8, "Low cut": 0.06,
                             "High cut": 0.2, "Predelay": 0.02, "Room size": 0.4,
                             "Decay time": 0.05, "High damping": 0.18,
                             "Early reflection level": 0.5})
ECHO = ("Fruity Delay 3", {"Tempo sync": 1.0, "Time": 0.187, "Feedback level": 0.3,
                           "Feedback cutoff": 0.5, "Output dry": 0.0, "Output wet": 0.8})
CLIP = ("Fruity Soft Clipper", {})
SATURATE = ("Fruity Fast Dist", {"Pre amp": 0.4, "Threshold": 0.8, "Mix level": 0.35})
PUNCH = ("CF-76", {"Input": 0.5, "Output": 0.5, "Attack": 0.33, "Release": 0.83,
                   "Ratio": 0.0, "Analog": 0.0, "Mix": 0.6})       # parallel: 60% wet
SMOOTH = ("CF-2A", {"Peak Reduction": 0.3, "Mix": 1.0})
GENTLE = ("CF-2A", {"Peak Reduction": 0.2, "Mix": 1.0})
CEILING = ("Fruity Limiter", {})                                  # 0 dB ceiling, a safety
MASTER_EQ = [{"shape": "low cut", "freq": 20, "slope": 24},
             {"shape": "bell", "freq": 300, "gain": -0.75, "q": 0.7}]

# EQ for channels that play no beat part (hand-written pieces: Organ, Horns, Choir,
# Violins...): a low cut under the kind's usual range and pocket cuts that leave the
# vocal's 2.5-3 kHz and the lead's core free. Subtractive only, as the user's rules ask.
KIND_EQ = {
    "keys": [{"shape": "low cut", "freq": 100}, {"shape": "bell", "freq": 300, "gain": -1.5, "q": 1.5},
             {"shape": "bell", "freq": 2500, "gain": -1.5, "q": 2}],
    "brass": [{"shape": "low cut", "freq": 120}, {"shape": "bell", "freq": 350, "gain": -1.5, "q": 2},
              {"shape": "bell", "freq": 2800, "gain": -1.5, "q": 2}],
    "strings": [{"shape": "low cut", "freq": 60}, {"shape": "bell", "freq": 300, "gain": -1.5, "q": 2},
                {"shape": "bell", "freq": 3000, "gain": -1, "q": 2}],
    "pad": [{"shape": "low cut", "freq": 200}, {"shape": "bell", "freq": 600, "gain": -2, "q": 3},
            {"shape": "bell", "freq": 3000, "gain": -1.5, "q": 2}],
    "guitar": [{"shape": "low cut", "freq": 120}, {"shape": "bell", "freq": 1200, "gain": -1.5, "q": 2},
               {"shape": "bell", "freq": 3000, "gain": -1, "q": 2}],
    "lead": [{"shape": "low cut", "freq": 250}],
    "bass": [{"shape": "low cut", "freq": 25, "slope": 24},       # a second bass (an 808
             {"shape": "bell", "freq": 250, "gain": -1.5, "q": 1.5}],  # under a bass guitar)
    "fx": [{"shape": "low cut", "freq": 200}, {"shape": "bell", "freq": 3000, "gain": -1.5, "q": 1.5}],
}

# a section's own low cut, just under its lowest open string (violin G3, viola C3,
# cello C2, double bass E1): the generic strings cut at 60 Hz is far too low for
# violins (seen on Corner Psalm, whose violins play from D5 up)
SECTION_CUT = [(r"violin", 180), (r"viola", 120), (r"cello", 60), (r"basses|contrabass", 35)]


def eq_for_channel(name, kind):
    """KIND_EQ for a channel, with an orchestral section's low cut put right."""
    bands = [dict(b) for b in KIND_EQ.get(kind, [])]
    for pattern, freq in SECTION_CUT:
        if re.search(pattern, (name or "").lower()) and bands and bands[0]["shape"] == "low cut":
            bands[0]["freq"] = freq
            break
    return bands


# ---- plans per family of genres ------------------------------------------------------------
FAMILY = {"trap": "trap", "drill": "trap", "jersey": "trap", "dubstep": "dance",
          "boombap": "boombap", "lofi": "boombap",
          "house": "dance", "techno": "dance", "garage": "dance", "dnb": "dance",
          "disco": "dance", "afrobeats": "dance", "amapiano": "dance", "reggaeton": "dance",
          "rnb": "rnb", "soul": "band", "funk": "band", "pop": "band", "rocknroll": "band",
          "country": "band", "jazz": "jazz", "classical": "classical"}

PLANS = {
    "trap": {
        "inserts": {"kick": [CLIP], "snare": [CLIP], "bass": [SATURATE]},
        "buses": {"Hall": (HALL, {"keys": 0.3, "pad": 0.55, "strings": 0.55, "brass": 0.4,
                                  "lead": 0.4, "guitar": 0.3, "snare": 0.2, "clap": 0.25,
                                  "fx": 0.3}),
                  "Echo": (ECHO, {"lead": 0.3, "brass": 0.15, "fx": 0.15})},
        "sidechain": [("bass", "kick", "medium")],
        "master": [CEILING]},
    "boombap": {
        "inserts": {"kick": [PUNCH], "snare": [PUNCH], "bass": [SMOOTH], "keys": [GENTLE]},
        "buses": {"Room": (ROOM, {"snare": 0.25, "keys": 0.3, "hat": 0.1, "perc": 0.2,
                                  "guitar": 0.25}),
                  "Hall": (HALL, {"pad": 0.4, "lead": 0.35, "strings": 0.4, "brass": 0.3,
                                  "fx": 0.3})},
        "sidechain": [("bass", "kick", "light")],
        "master": [CEILING]},
    "dance": {
        "inserts": {"kick": [CLIP], "bass": [SATURATE]},
        "buses": {"Hall": (HALL, {"pad": 0.5, "lead": 0.35, "keys": 0.3, "clap": 0.25,
                                  "snare": 0.2, "strings": 0.45, "fx": 0.3}),
                  "Echo": (ECHO, {"lead": 0.3, "perc": 0.2, "fx": 0.15})},
        "sidechain": [("bass", "kick", "heavy"), ("pad", "kick", "light")],
        "master": [CEILING]},
    "rnb": {
        "inserts": {"bass": [SMOOTH], "keys": [GENTLE]},
        "buses": {"Hall": (HALL, {"keys": 0.4, "pad": 0.5, "lead": 0.4, "snare": 0.25,
                                  "clap": 0.3, "guitar": 0.3, "strings": 0.45, "fx": 0.3}),
                  "Echo": (ECHO, {"lead": 0.25})},
        "sidechain": [("bass", "kick", "light")],
        "master": [CEILING]},
    "band": {
        "inserts": {"kick": [PUNCH], "snare": [PUNCH], "bass": [SMOOTH], "keys": [GENTLE]},
        "buses": {"Room": (ROOM, {"kick": 0.1, "snare": 0.35, "hat": 0.15, "perc": 0.2}),
                  "Hall": (HALL, {"keys": 0.35, "guitar": 0.3, "pad": 0.45, "strings": 0.5,
                                  "brass": 0.35, "lead": 0.35, "fx": 0.3})},
        "sidechain": [],
        "master": [CEILING]},
    "jazz": {
        "inserts": {"bass": [GENTLE]},
        "buses": {"Room": (ROOM, {"snare": 0.3, "hat": 0.2, "keys": 0.3, "bass": 0.1,
                                  "lead": 0.3, "brass": 0.3, "guitar": 0.3})},
        "sidechain": [],
        "master": []},
    "classical": {
        "drum_bus": False,
        "inserts": {},
        "buses": {"Hall": (HALL, {"strings": 0.55, "brass": 0.5, "keys": 0.4, "pad": 0.5,
                                  "lead": 0.45, "bass": 0.4, "perc": 0.35, "fx": 0.3})},
        "sidechain": [],
        "master": []},
}


def plan_for(genre_key):
    return PLANS[FAMILY.get(genre_key, "band")]


def family_of(genre_key):
    return FAMILY.get(genre_key, "band")


def same_plugin(a, b):
    """Does a slot's plugin name match a plan's ("FruityLimiter" ~ "Fruity Limiter")?"""
    norm = lambda n: re.sub(r"[^a-z0-9]", "", (n or "").lower())
    return norm(a) == norm(b)
