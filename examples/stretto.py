"""Stretto - the track after Ground. A fugue about being followed. D minor, 138 BPM,
half time.

    python examples/stretto.py          # compose, print the plan and the checks
    python examples/stretto.py build    # add the channels
    python examples/stretto.py write    # write the patterns (lay them out with arrange)

Ground ended on F major. Stretto opens on that chord, held on a church organ in the
rain, and slides a D under it: F major becomes D minor, its relative minor, so the
album turns a corner. Where Ground was variations over a ground, this is a fugue:
one theme walks out alone, then a second voice enters behind it, then a third,
each one following. The fourth entry is the 808, playing the theme at half speed
(augmentation), and the beat drops there. The hooks are stretti: the entries
crowd in a bar apart, then (over a pedal on A) half a bar apart, the follower
closing the distance. A Baroque episode climbs down the circle of fifths while
the El train passes. And it ends the way Bach's Art of Fugue does: it breaks off
in the middle of an entry. A door slams on it, and only the rain, the footsteps
and a heartbeat go on.

The theme (2 bars): D up to A, falling back through the leading note C#, then
climbing the scale to A and its dark neighbour Bb.

Harmony under the 808's theme (two chords a bar):
  Dm Dm | Dm A7/C# | Dm Gm7/F | A Bb-A
Answer (exposition, at the dominant): Am Am | Am E7/G# | Am Dm7/C | E F-E
Episode (circle of fifths): Dm | Gm | C | F | Bb | Edim | A | A

Verses (room for a rapper): drums, the 808's theme and one piano. The drums and
808 drop out for the last two beats of each 8-bar phrase, an FX takes the gap.

Sounds: Lunch77 Inner Light kit, picked by measurement (kick 31, snare 111 and
clap 9 ring on D, hat 46, open hat 70, perc 35) and its 808 (32), measured C1 at
note 60. FLEX GM Church Organ and Orchestra Hit, Core Strings violas, Core Winds
bassoon and oboes, Austrian Grand "Shadowing Piano". FX: FLEX GM rain, footsteps,
heartbeat, siren, train, car, door, church bell; Cymatics Trap Gods Reverse
(Reflect, D minor), Tonal Ambience (Crust, a D drone), two impacts.

Form: Rain 4 | Exposition 8 | Verse 1 16 | Hook 1 8 | Verse 2 16 | Hook 2 8 |
      Episode 8 | Pedal 8 | Last Hook 8 (breaks off) | Coda 4 = 88 bars, 2:33.
"""

import collections
import json
import os
import random
import statistics
import sys

TEMPO = 138
MIX = "trap"                      # the mix plan (engine.mix) this piece follows
BEAT = 60.0 / TEMPO
SAMPLES = os.environ.get("PATTERN_SEEKER_SAMPLES", os.path.join(os.path.expanduser("~"), "Music", "Samples"))
KIT = os.path.join(SAMPLES, r"Inner Light Drumkit\Inner Light Drumkit")
GODS = os.path.join(SAMPLES, "Cymatics Trap Gods")
GM = "FLEX/General Midi Library/"


def il(folder, kind, n):
    return KIT + "\\%s\\Lunch77 Inner-Light %s (%d).wav" % (folder, kind, n)


# channel: (sound, colour, volume, pan). Hats a little left (drum-panning memory).
BAND = {
    "Kick": (il("Kicks", "Kick", 31), "#C8553D", 0.80, 0.0),
    "Snare": (il("Snares", "Snare", 111), "#E0A33A", 0.62, 0.0),
    "Clap": (il("Claps", "Clap", 9), "#E8C15A", 0.44, 0.0),
    "Hat": (il("Closed Hats", "Closed Hat", 46), "#D9CB5E", 0.38, -0.15),
    "Open hat": (il("Open Hats", "Open Hat", 70), "#C9B85A", 0.26, -0.15),
    "Perc": (il("Percs", "Perc", 35), "#B89A4A", 0.34, 0.25),
    "808": (il("808s", "808", 32), "#7A4FA0", 0.48, 0.0),
    "Organ": (GM + "Church Org.1", "#8F6FAF", 0.42, 0.0),
    "Violas": ("FLEX/Core Strings/STR Violas Sustain", "#3F9E6E", 0.46, -0.25),
    "Bassoon": ("FLEX/Core Winds/WND Bassoon Sustain", "#9E6E3F", 0.48, 0.20),
    "Oboes": ("FLEX/Core Winds/WND Oboes Sustain", "#C8A050", 0.40, 0.30),
    "Piano": ("FLEX/Austrian Grand Piano by UVI/Shadowing Piano", "#4F6FBF", 0.60, 0.0),
    "Orchestra Hit": (GM + "Orchestra Hit 1", "#B04A4A", 0.34, 0.0),
    # FX (named with "FX" so the mix treats them as effects)
    "Rain FX": (GM + "Rain", "#4A5A6A", 0.30, 0.0),
    "Footsteps FX": (GM + "Footsteps", "#6A5A4A", 0.36, -0.20),
    "Heartbeat FX": (GM + "Heart Beat", "#7A3A3A", 0.40, 0.0),
    "Siren FX": (GM + "Siren", "#5A4A7A", 0.24, 0.35),
    "Train FX": (GM + "Train", "#5A5A5A", 0.28, -0.30),
    "Car FX": (GM + "Car-Pass", "#6A6A7A", 0.30, 0.30),
    "Door FX": (GM + "Door", "#8A6A5A", 0.42, 0.0),
    "Bell FX": (GM + "Church Bell", "#B0A8C8", 0.30, 0.25),
    "Reflect FX": (GODS + r"\FX\Cymatics - Reverse (Reflect) - D Min.wav", "#6A5A7A", 0.32, 0.0),
    "Drone FX": (GODS + r"\FX\Cymatics - Tonal Ambience (Crust) - D Min.wav", "#3A3A4A", 0.30, 0.0),
    "Impact FX": (GODS + r"\FX\Cymatics - Impact (Fighter).wav", "#5A4A6A", 0.34, 0.0),
    "Aftermath FX": (GODS + r"\FX\Cymatics - Cinematic Impact (Aftermath).wav", "#4A3A5A", 0.32, 0.0),
}
DRUMS = {"Kick", "Snare", "Clap", "Hat", "Open hat", "Perc"}
FX = {n for n in BAND if n.endswith("FX")}
VOICES = ("Organ", "Violas", "Bassoon", "Oboes")
ORCH = set(VOICES) | {"Piano", "Orchestra Hit"}

REFLECT_LEAD = 4.4 / BEAT        # the reverse peaks 4.4 s in, at its end
DRONE_BEATS = 16.0 / BEAT        # the D drone: 16 s

# ---- the theme -------------------------------------------------------------------------------
SUBJECT = [(62, 0, 1), (69, 1, 1), (65, 2, .5), (64, 2.5, .5), (62, 3, .5), (61, 3.5, .5),
           (62, 4, .5), (64, 4.5, .5), (65, 5, .5), (67, 5.5, .5), (69, 6, 1), (70, 7, .5),
           (69, 7.5, .5)]
# the answer at the dominant (a fifth up, sung a fourth down)
ANSWER = [(p - 5, t, d) for p, t, d in SUBJECT]

# chords, as pitch classes; the first is the bass
CH = {"Dm": (2, 5, 9), "A7/C#": (1, 4, 7, 9), "Gm7/F": (5, 7, 10, 2), "A": (9, 1, 4),
      "Bb": (10, 2, 5), "Am": (9, 0, 4), "E7/G#": (8, 11, 2, 4), "Dm7/C": (0, 2, 5, 9),
      "E": (4, 8, 11), "F": (5, 9, 0), "Gm": (7, 10, 2), "C": (0, 4, 7), "Edim": (4, 7, 10),
      "A7": (9, 1, 4, 7), "Fmaj": (5, 9, 0), "Dm7": (2, 5, 9, 0), "E7": (4, 8, 11, 2),
      "A7b9": (9, 1, 7, 10, 4, 5)}
# the organ voices A7b9 without its 5th and 13th
VOICING = {"A7b9": (9, 1, 7, 10)}
# under the 808's theme, per half bar (the 808 plays the bass)
TONIC = ["Dm", "Dm", "Dm", "Dm A7/C#", "Dm", "Gm7/F", "A", "Bb A"]
DOMINANT = ["Am", "Am", "Am", "E7/G#", "Am", "Dm7/C", "E", "F E"]
# the subject's own two bars, per half bar (for the voices around an entry)
SUBJ_HARM = {"tonic": ["Dm", "Dm A7", "Dm", "A"], "dominant": ["Am", "Am E7", "Am", "E"]}
# a stretto a bar apart sounds the theme's two bars together: D minor, then A7(b9)
# with the F on top (the Phrygian dominant of D harmonic minor)
HOOK_HARM = ["Dm", "A7b9"] * 8
EPISODE = ["Dm", "Gm", "C", "F", "Bb", "Edim", "A", "A7"]

DYN = {"Rain": 60, "Exposition": 64, "Verse 1": 66, "Hook 1": 78, "Verse 2": 68, "Hook 2": 80,
       "Episode": 70, "Pedal": 76, "Last Hook": 84, "Coda": 60}
LEVEL = {"Rain": -6, "Exposition": -6, "Verse 1": -2, "Hook 1": 3, "Verse 2": -1, "Hook 2": 4,
         "Episode": -4, "Pedal": 2, "Last Hook": 5, "Coda": -6}


class Sec:
    def __init__(self, name, bars, color):
        self.name, self.bars, self.color = name, bars, color
        self.parts = collections.defaultdict(list)
        self.harm = {}          # half bar -> chord name, for the checks and the free voices

    def add(self, ch, pitch, start, length, vel):
        self.parts[ch].append([pitch, round(start, 4), round(length, 4), vel])

    def drop(self, t0, t1, chans):
        for ch in chans:
            keep = []
            for n in self.parts.get(ch, []):
                if t0 - 0.01 <= n[1] < t1 - 0.01:
                    continue
                if n[1] < t0 < n[1] + n[2]:
                    n[2] = round(t0 - n[1] - 0.02, 4)
                keep.append(n)
            self.parts[ch] = keep


def hit(s, rng, ch, t, vel, pitch=60, length=0.2):
    s.add(ch, pitch, max(0.0, t + rng.uniform(-0.004, 0.004)), length, vel + rng.randint(-3, 3))


def fx(s, ch, t, vel=84, length=8.0, pitch=60):
    s.add(ch, pitch, max(0.0, t), length, vel)


def set_harm(s, at_bar, names):
    """Chords per half bar from bar at_bar; "Bb A" splits a half bar into quarters."""
    for k, name in enumerate(names):
        s.harm[at_bar * 2 + k] = name


def chord_at(s, t):
    name = s.harm.get(int(t // 2))
    if name and " " in name:
        a, b = name.split(" ")
        return a if t % 2 < 1 else b
    return name


# ---- voices ----------------------------------------------------------------------------------
def entry(s, rng, ch, t, v, shift=0, line=SUBJECT, scale=1.0, cut=None):
    """One entry of the theme in a voice, from beat t: shifted, augmented by scale."""
    for p, at, d in line:
        start = t + at * scale
        if cut is not None and start >= cut:
            break
        acc = 4 if at in (0, 1, 6) else 0
        hit(s, rng, ch, start, v + acc, p + shift, d * scale - 0.03)


def free_voice(s, rng, ch, t0, t1, v, lo, hi, step=2.0):
    """A countersubject from the harmony: on each step the chord tone nearest the
    last note, inside lo..hi, so the line moves smoothly against the entry."""
    last = (lo + hi) // 2
    t = t0
    while t < t1 - 1e-6:
        c = chord_at(s, t)
        if c:
            pcs = CH[c]
            options = [p for p in range(lo, hi + 1) if p % 12 in pcs and p != last] or [last]
            last = min(options, key=lambda p: (abs(p - last), p))
            hit(s, rng, ch, t, v, last, step - 0.05)
        t += step


def organ_chords(s, v, t0, t1, low=50, top=69):
    """The organ's sustained harmony: the chord on every half bar inside low..top."""
    t = t0
    while t < t1 - 1e-6:
        c = chord_at(s, t)
        length = 1.0 if (s.harm.get(int(t // 2)) or "").count(" ") else 2.0
        if c:
            pcs = VOICING.get(c, CH[c])
            notes = [p for p in range(low, top + 1) if p % 12 in pcs][-4:]
            for k, p in enumerate(notes):
                s.add("Organ", p, t, length - 0.04, v - 4 - k)
        t += length


def bass_theme(s, rng, t, v, cut=None):
    """The 808 takes the theme at half speed: 4 bars."""
    entry(s, rng, "808", t, v, 0, SUBJECT, 2.0, cut)


def hook_808(s, rng, end):
    """Under a stretto: D for half a bar, A for the other, an octave hop on D."""
    for i in range(8):
        t = i * 4
        for p, at, d in ((62, 0, 1.45), (62, 1.5, 0.45), (69, 2, 1.2), (74 if i % 2 else 69, 3.25, 0.7)):
            if t + at < end:
                s.add("808", p, t + at, d, 92 if at == 0 else 84)


def piano_shadow(s, rng, v, t0, t1):
    """The verse's one keys part: the chord on each half bar, and its top note an
    octave up an 8th and a half later, like a step behind you."""
    t = t0
    while t < t1 - 1e-6:
        c = chord_at(s, t)
        if c:
            pcs = CH[c]
            bass = 38 + (pcs[0] - 2) % 12
            notes = [p for p in range(55, 68) if p % 12 in pcs][:3]
            hit(s, rng, "Piano", t, v, bass, 1.9)
            for k, p in enumerate(notes):
                hit(s, rng, "Piano", t + 0.01 * k, v - 4, p, 1.4)
            hit(s, rng, "Piano", t + 1.5, v - 8, notes[-1] + 12, 0.4)
        t += 2.0


# ---- drums -----------------------------------------------------------------------------------
VERSE_KICKS = [[0, 1.5], [0, 0.75, 2.5], [0, 1.5, 3.25], [0, 2.5, 3.5]]
HOOK_KICKS = [[0, 0.75, 1.5, 2.75], [0, 1.5, 2.5, 3.25], [0, 0.75, 2.5], [0, 1.0, 1.5, 3.0]]
ROLLS = [(3.0, 4.0, 1 / 6), (3.5, 4.0, 0.125), (1.0, 2.0, 1 / 6), (2.5, 3.0, 0.125)]


def hats(s, rng, t, busy, roll):
    step = 0.25 if busy else 0.5
    r0, r1, rstep = roll if roll else (9, 9, 0)
    k = 0.0
    while k < 4 - 1e-6:
        if not (r0 <= k < r1):
            v = 76 if k == int(k) else 68 if (k * 2) == int(k * 2) else 60
            hit(s, rng, "Hat", t + k, v, length=0.08)
        k += step
    if roll:
        n = int(round((r1 - r0) / rstep))
        for r in range(n):
            hit(s, rng, "Hat", t + r0 + r * rstep, 58 + int(16 * r / max(1, n - 1)), length=0.05)


def drums(s, rng, kicks, busy, clap, open_hats, perc, start=0, bars=None, hats_on=True):
    for i in range(start, bars or s.bars):
        t = i * 4
        for k in kicks[i % 4]:
            hit(s, rng, "Kick", t + k, 96 if k == 0 else 88)
        hit(s, rng, "Snare", t + 2, 94)
        if clap:
            hit(s, rng, "Clap", t + 2.01, 80)
        if hats_on:
            roll = rng.choice(ROLLS) if (busy and i % 2 == 1) or (not busy and i % 4 == 3) else None
            hats(s, rng, t, busy, roll)
        if open_hats and i % 2 == 1:
            hit(s, rng, "Open hat", t + 3.5, 70, length=0.4)
        if perc:
            for k in ((0.75, 3.75) if i % 2 else (1.75,)):
                hit(s, rng, "Perc", t + k, 70)


def snare_roll(s, rng, t, beats=4.0):
    n16 = int(beats / 2 / 0.25)
    for r in range(n16):
        hit(s, rng, "Snare", t + r * 0.25, 60 + 2 * r)
    t2 = t + beats / 2
    n32 = int(beats / 2 / 0.125)
    for r in range(n32):
        hit(s, rng, "Snare", t2 + r * 0.125, 66 + int(26 * r / (n32 - 1)))


def phrase_gaps(s, fills):
    for p in range(8, s.bars + 1, 8):
        t0 = p * 4 - 2
        s.drop(t0, p * 4, DRUMS | {"808"})
        if p in fills:
            fills[p](t0)


def footsteps(s, rng, t0, t1, v, every=1.0, fade=0):
    t, n = t0, 0
    while t < t1 - 1e-6:
        hit(s, rng, "Footsteps FX", t, int(v - fade * n), 60, 0.4)
        t += every
        n += 1


def heartbeat(s, rng, t0, t1, v, every=2.0, faster=0.0):
    t = t0
    while t < t1 - 1e-6:
        hit(s, rng, "Heartbeat FX", t, v, 60, 0.6)
        every = max(0.5, every - faster)
        t += every


# ---- sections --------------------------------------------------------------------------------
def rain(rng):
    """Ground's last chord, F major, on the organ in the rain; a bell; a D under it."""
    s = Sec("Rain", 4, "#2F3F4F")
    v = DYN["Rain"]
    fx(s, "Rain FX", 0, 74, 16)
    fx(s, "Bell FX", 0, 72, 6, pitch=62)
    for k, p in enumerate((53, 57, 60, 65)):
        s.add("Organ", p, 0, 7.9, v - k)
    for k, p in enumerate((50, 57, 60, 65)):                 # the D: Dm7
        s.add("Organ", p, 8, 7.9, v - k + 2)
    fx(s, "Drone FX", 8, 70, DRONE_BEATS)
    fx(s, "Bell FX", 8, 66, 6, pitch=62)
    footsteps(s, rng, 10, 16, 66)
    return s


def exposition(rng):
    """The theme alone on the organ; the answer in the violas while the organ
    follows; the theme low in the bassoon; then all three hold A7 and wait."""
    s = Sec("Exposition", 8, "#3F3F5F")
    v = DYN["Exposition"]
    set_harm(s, 0, SUBJ_HARM["tonic"] + SUBJ_HARM["dominant"] + SUBJ_HARM["tonic"]
             + ["A7", "A7", "A7", "A7"])
    fx(s, "Rain FX", 0, 70, 32)
    footsteps(s, rng, 0, 24, 64)
    entry(s, rng, "Organ", 0, v + 4)
    entry(s, rng, "Violas", 8, v + 4, line=ANSWER)
    free_voice(s, rng, "Organ", 8, 16, v, 64, 76, step=1.0)
    entry(s, rng, "Bassoon", 16, v + 4, -12)
    free_voice(s, rng, "Violas", 16, 24, v, 57, 69, step=1.0)
    free_voice(s, rng, "Organ", 16, 24, v - 2, 65, 77, step=2.0)
    for ch, notes in (("Organ", (57, 61, 64, 67)), ("Violas", (55,)), ("Bassoon", (45,))):
        for k, p in enumerate(notes):
            s.add(ch, p, 24, 5.9, v + 2 - k)
    heartbeat(s, rng, 24, 30, 76, 1.0)
    fx(s, "Reflect FX", 32 - REFLECT_LEAD, 80, REFLECT_LEAD)
    return s


def verse(name, rng, busy):
    """The 808 is the fourth entry: the theme at half speed, four times."""
    s = Sec(name, 16, "#3F4F6F")
    v = DYN[name]
    for c in range(4):
        set_harm(s, c * 4, TONIC)
        bass_theme(s, rng, c * 16, 90)
    piano_shadow(s, rng, v, 0, 64)
    drums(s, rng, VERSE_KICKS, busy=busy, clap=busy, open_hats=False, perc=True)
    fx(s, "Impact FX", 0, 84)
    if busy:
        heartbeat(s, rng, 32, 62, 62, 2.0)
    fx(s, "Siren FX", 40, 64, 20)
    nxt = lambda t0: fx(s, "Reflect FX", 64 - REFLECT_LEAD, 84, REFLECT_LEAD)
    phrase_gaps(s, {8: lambda t0: fx(s, "Car FX", t0 - 1, 78, 6), 16: nxt})
    return s


def stretto(s, rng, v, t0, bars, gap=4, order=("Oboes", "Violas", "Bassoon", "Organ"),
            cut=None):
    """Entries `gap` beats apart, in turn: oboes high, violas, bassoon low, organ."""
    shift = {"Oboes": 12, "Violas": 0, "Bassoon": -12, "Organ": 0}
    t, k = t0, 0
    while t < t0 + bars * 4 - 1e-6:
        ch = order[k % len(order)]
        entry(s, rng, ch, t, v, shift[ch], cut=cut)
        t += gap
        k += 1


def hook(name, rng, last=False):
    s = Sec(name, 8, "#8F3F3F")
    v = DYN[name]
    set_harm(s, 0, HOOK_HARM)
    cut = 26.0 if last else None
    hook_808(s, rng, cut or 32)                          # the Art of Fugue: it breaks off
    stretto(s, rng, v, 0, 8, cut=cut)
    organ_chords(s, v - 6, 0, cut or 32, low=45, top=60)
    for b in (0, 16):
        hit(s, rng, "Orchestra Hit", b, v + 6, 62, 1.0)
        hit(s, rng, "Orchestra Hit", b + 14.5, v, 61, 0.5)
        hit(s, rng, "Orchestra Hit", b + 15, v + 4, 69, 1.0)
    drums(s, rng, HOOK_KICKS, busy=True, clap=True, open_hats=True, perc=False)
    fx(s, "Impact FX", 0, 88)
    fx(s, "Aftermath FX", 16, 80)
    if last:
        s.drop(cut, 32, set(BAND) - {"Door FX"})
        fx(s, "Door FX", cut, 94, 2.0)
    else:
        phrase_gaps(s, {8: lambda t0: fx(s, "Car FX", t0 - 1, 76, 6) if name == "Hook 1"
                        else snare_roll(s, rng, t0 - 2, 4.0)})
    return s


def episode(rng):
    """The circle of fifths, Baroque: the theme's head on each chord in the organ,
    imitated a beat later in the violas; the 808 on the roots; the El passing."""
    s = Sec("Episode", 8, "#4F3F2F")
    v = DYN["Episode"]
    for i, c in enumerate(EPISODE):
        s.harm[i * 2] = s.harm[i * 2 + 1] = c
        root = CH[c][0]
        r = 62 + (root - 2) % 12 - (12 if (root - 2) % 12 > 6 else 0)
        third = next(p for p in range(r + 1, r + 5) if p % 12 == CH[c][1])
        fifth = next(p for p in range(r + 5, r + 9) if p % 12 == CH[c][2])
        cell = [(r, 0, 1), (fifth + 0, 1, 1), (third, 2, .5), (r + 2 if c != "Edim" else r + 1, 2.5, .5),
                (r, 3, .5), (r - 1 if c in ("Dm", "A", "A7") else r - 2, 3.5, .5)]
        cell = [(p, at, d) for p, at, d in cell]
        for p, at, d in cell:
            hit(s, rng, "Organ", i * 4 + at, v + (3 if at == 0 else 0), p + 12, d - 0.03)
            if i * 4 + at + 1 < 32:
                hit(s, rng, "Violas", i * 4 + at + 1, v - 2, p, d - 0.03)
        hit(s, rng, "Bassoon", i * 4, v - 2, 38 + (root - 2) % 12, 3.9)
        s.add("808", 60 + root, i * 4, 3.9, 88)
        hit(s, rng, "Kick", i * 4, 92)
        if i >= 4:
            hit(s, rng, "Snare", i * 4 + 2, 86)
        hit(s, rng, "Perc", i * 4 + 1.75, 70)
        hit(s, rng, "Perc", i * 4 + 3.25, 64)
    fx(s, "Rain FX", 0, 72, 32)
    fx(s, "Train FX", 0, 78, 24)
    heartbeat(s, rng, 0, 32, 66, 2.0)
    return s


def pedal(rng):
    """The 808 holds A while the entries come half a bar apart; the heartbeat runs."""
    s = Sec("Pedal", 8, "#6F2F2F")
    v = DYN["Pedal"]
    set_harm(s, 0, ["A7b9"] * 16)
    for b in range(0, 32, 4):
        s.add("808", 69 if b % 8 == 0 else 57 + 12, b, 3.9, 90)
    stretto(s, rng, v, 0, 7, gap=2)
    organ_chords(s, v - 6, 0, 28, low=45, top=57)
    for i in range(8):
        t = i * 4
        hit(s, rng, "Kick", t, 94)
        hit(s, rng, "Kick", t + 2.5, 86)
        hit(s, rng, "Snare", t + 2, 90)
        hats(s, rng, t, True, None if i % 2 == 0 else (3.0, 4.0, 1 / 6))
    heartbeat(s, rng, 0, 28, 70, 2.0, faster=0.12)
    snare_roll(s, rng, 24, 4.0)
    for k in range(8):                                      # 8th kicks into the last hook
        hit(s, rng, "Kick", 28 + k * 0.5, 80 + 2 * k)
    s.drop(28, 32, set(VOICES))
    fx(s, "Reflect FX", 32 - REFLECT_LEAD, 86, REFLECT_LEAD)
    return s


def coda(rng):
    """Nobody plays. The rain, footsteps walking off, the heart slowing, one bell."""
    s = Sec("Coda", 4, "#2F3F4F")
    fx(s, "Rain FX", 0, 72, 16)
    footsteps(s, rng, 1, 13, 74, 1.0, fade=1.5)
    heartbeat(s, rng, 0, 14, 64, 1.0, faster=-0.15)
    fx(s, "Bell FX", 8, 62, 8, pitch=62)
    return s


def compose(seed=138):
    rng = random.Random(seed)
    secs = [rain(rng), exposition(rng), verse("Verse 1", rng, False), hook("Hook 1", rng),
            verse("Verse 2", rng, True), hook("Hook 2", rng), episode(rng), pedal(rng),
            hook("Last Hook", rng, last=True), coda(rng)]
    for i, s in enumerate(secs):
        end = s.bars * 4
        level, dyn = LEVEL[s.name], DYN[s.name]
        nxt = LEVEL[secs[i + 1].name] if i + 1 < len(secs) else level
        ndyn = DYN[secs[i + 1].name] if i + 1 < len(secs) else dyn
        for ch in list(s.parts):
            s.parts[ch] = [n for n in s.parts[ch] if n[1] < end - 0.01]   # nothing past the end
        for ch, notes in s.parts.items():
            for n in notes:
                ramp = max(0.0, (n[1] - (end - 8)) / 8)
                if ch in ORCH:
                    n[3] = int(round(min(92, max(50, n[3] + ramp * (ndyn - dyn) * 0.5))))
                elif ch in DRUMS or ch == "808":
                    n[3] = int(round(min(100, max(50, n[3] + level + ramp * (nxt - level) * 0.5))))
                else:
                    n[3] = int(round(min(100, max(50, n[3]))))
                n[1] = round(max(0.0, n[1]), 4)
                n[2] = round(max(0.05, min(n[2], end - n[1])), 4)
    return secs


def clashes(secs):
    """Counterpoint check: on every beat, each voice's note against the chord there.
    Returns (section, beat, channel, note, chord) for notes outside the chord."""
    out = []
    for s in secs:
        for ch in list(VOICES) + ["808", "Piano"]:
            for p, t, d, v in s.parts.get(ch, []):
                if abs(t - round(t)) > 0.02:
                    continue                                  # off the beat: passing notes
                c = chord_at(s, round(t))
                if c and p % 12 not in CH[c]:
                    out.append((s.name, round(t, 2), ch, p, c))
    return out


def check(secs, orch_only=True):
    meds = []
    for s in secs:
        for b in range(s.bars):
            vs = [n[3] for ch, ns in s.parts.items() if (ch in ORCH) == orch_only
                  for n in ns if b * 4 <= n[1] < b * 4 + 4]
            meds.append((s.name, b + 1, statistics.median(vs) if vs else None))
    return sorted(((abs(b[2] - a[2]), a, b) for a, b in zip(meds, meds[1:]) if a[2] and b[2]),
                  reverse=True)


def main(argv):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, root)
    do = argv[1] if len(argv) > 1 else "plan"
    secs = compose()
    if do == "plan":
        bar = 1
        for s in secs:
            ov = [n[3] for ch, ns in s.parts.items() if ch in ORCH for n in ns] or [0]
            dv = [n[3] for ch, ns in s.parts.items() if ch not in ORCH for n in ns] or [0]
            fxs = sorted(ch for ch in s.parts if ch in FX and s.parts[ch])
            print("bars %3d-%3d  %-10s %4d notes  orch %d-%d  rest %d-%d\n      fx: %s" % (
                bar, bar + s.bars - 1, s.name, sum(len(v) for v in s.parts.values()),
                min(ov), max(ov), min(dv), max(dv), ", ".join(fxs)))
            bar += s.bars
        print("%d bars, %.2f minutes at %d BPM" % (bar - 1, (bar - 1) * 4 / TEMPO, TEMPO))
        for jump, a, b in check(secs)[:5]:
            print("  orchestra median move %.1f: %s %d -> %s %d" % (jump, a[0], a[1], b[0], b[1]))
        bad = clashes(secs)
        print("%d notes on a beat outside the chord" % len(bad))
        for row in bad[:60]:
            print("   ", row)
        return
    from seeker import link
    from seeker.engine import Engine
    engine = Engine()
    try:
        if do == "build":
            have = {c["name"] for c in engine.status()["channels"]}
            for name, (sound, color, volume, pan) in BAND.items():
                if name in have:
                    continue
                made = engine.add_channel(sound, name, color, volume, pan)
                print(name, "-> channel", made["channel"], "insert", made.get("insert"),
                      made["warnings"], file=sys.stderr, flush=True)
        elif do == "rewrite":
            # stretto.py rewrite 5 7 9: those patterns' notes again, playlist kept
            first = int(os.environ.get("FIRST_PATTERN", "2"))
            for n in map(int, argv[2:]):
                sec = secs[n - first]
                engine._song(pattern=n)
                for ch, notes in sec.parts.items():
                    if notes:
                        bad = engine.write_part(ch, notes)["problems"]
                        print("pattern %d %s %s %s" % (n, sec.name, ch, bad or "ok"), flush=True)
        elif do == "write":
            sections = [{"name": s.name, "color": s.color,
                         "parts": {k: v for k, v in s.parts.items() if v}} for s in secs]
            done = engine.write_song(sections, tempo=TEMPO, arrange=False)
            print(json.dumps({"sections": done["sections"], "problems": done["problems"],
                              "warnings": done.get("warnings")}, default=str))
    finally:
        link.close()


if __name__ == "__main__":
    main(sys.argv)
