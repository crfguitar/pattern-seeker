"""Rubato - the track after Stretto. A nocturne. G minor, 70 BPM (hats at 140).

    python examples/rubato.py          # compose, print the plan and the checks
    python examples/rubato.py build    # add the channels
    python examples/rubato.py write    # write the patterns (lay them out with arrange)

Tempo rubato is Italian for "robbed time": the way Chopin played a nocturne, the
left hand strict, the melody leaning late and catching up. Robbed time is the
other meaning too. Stretto ended with a door slamming on a chase, the rain, the
footsteps, a heart slowing. Rubato is the other side of that door: inside, at
night. The heartbeat carries over and slows into this song's tempo; the rain is
through a window now; a clock ticks. Stretto's coda ended on D, and D is the
dominant of G minor, so a lone D on the piano opens it and falls home.

The form is Chopin's: a song for piano over wide left-hand arpeggios (A), an
agitated middle (B), the song again, ornamented (A'). For a rapper: the verses
are the nocturne's left hand, the 808 under it and the drums; the hooks bring the
melody, a flugelhorn and the strings. The middle is where the album remembers:
the 808 plays Ground's lament bass (G F Eb D, track one's ground in this key)
and the cello plays Stretto's fugue theme over it, the follower still outside,
while a phone rings three times and nobody answers. The end: the melody alone,
with a Chopin run; a music box winding down; the radio tuning; a needle drops on
the next record.

Harmony:
  A (the song)   Gm | Gm/F | Ebmaj7 | D7 | Cm7 | F7 | Bbmaj7 | Am7b5 D7
                 (bars 1-4 walk Ground's lament down the bass: G F Eb D)
  B (agitato)    Gm | F | Ebmaj7 | D7b9, twice

Sounds: MF DOOM kit (Lunch77) picked by measurement - kick 14 (body at G1),
"dirt" snare (rings at G3), hat 9, the "sahara" open hat; Cymatics SOLARIS 808
January (C1 at note 60, measured). FLEX Austrian Grand "Romantic Piano", Core
Brass flugelhorn, Core Strings cello and "All Slow", GM Music Box. FX: GM heart
beat, rain, woodblock (the clock), telephone, thunder; FL's radio tuning, needle
drop and Big Reverse.

Form: Room 2 | A 4 | Verse 1 16 | Hook 1 8 | Agitato 8 | Verse 2 16 | Hook 2 8 |
      Reprise 4 | Coda 4 = 70 bars, 4:00.
"""

import collections
import json
import math
import os
import random
import statistics
import sys

TEMPO = 70
MIX = "boom bap"                      # the mix plan (engine.mix) this piece follows
BEAT = 60.0 / TEMPO
SAMPLES = os.environ.get("PATTERN_SEEKER_SAMPLES", os.path.join(os.path.expanduser("~"), "Music", "Samples"))
DOOM = os.path.join(SAMPLES, r"MF DOOM KIT\The Lunch77 MF DOOM Drumkit")
SOL = os.path.join(SAMPLES, "Cymatics-808&BassCollection(Solaris)", "Cymatics - 808 & Bass Collection (SOLARIS)")
GM = "FLEX/General Midi Library/"

# channel: (sound, colour, volume, pan). Hats a little left (drum-panning memory).
BAND = {
    "Kick": (DOOM + r"\Kicks\07_Kick_14_SP.wav", "#C8553D", 0.78, 0.0),
    "Snare": (DOOM + r"\Snares\2 Snare -dirt.wav", "#E0A33A", 0.62, 0.0),
    "Rim": (DOOM + r"\Snares\ACE_RIM.wav", "#B89A4A", 0.34, 0.20),
    "Hat": (DOOM + r"\Closed Hats\07_Hats_09_SP.wav", "#D9CB5E", 0.36, -0.15),
    "Open hat": (DOOM + r"\Open Hats\1 Oh -sahara.wav", "#C9B85A", 0.36, -0.15),
    "808": (SOL + r"\Cymatics - 808 January (C).wav", "#7A4FA0", 0.50, 0.0),
    "Piano": ("FLEX/Austrian Grand Piano by UVI/Romantic Piano", "#4F6FBF", 0.64, 0.0),
    "Flugelhorn": ("FLEX/Core Brass/BRS Flugel Solo Sustain", "#D0A040", 0.44, 0.15),
    "Cello": ("FLEX/Core Strings/STR Cellos Sustain", "#3F9E6E", 0.46, 0.25),
    "Strings": ("FLEX/Core Strings/STR All Slow", "#5F8FAF", 0.34, -0.10),
    "Music Box": (GM + "Music Box", "#C8B0D8", 0.34, 0.20),
    # FX (named with "FX" so the mix treats them as effects)
    "Heartbeat FX": (GM + "Heart Beat", "#7A3A3A", 0.40, 0.0),
    "Rain FX": (GM + "Rain", "#4A5A6A", 0.26, -0.30),
    "Clock FX": (GM + "Woodblock", "#8A7A5A", 0.24, 0.35),
    "Phone FX": (GM + "Telephone", "#6A6A8A", 0.28, -0.40),
    "Thunder FX": (GM + "Thunder", "#4A4A5A", 0.30, 0.0),
    "Radio FX": ("Legacy/FX/FLS_Radio Tuning 001", "#7A7A7A", 0.30, 0.0),
    "Needle FX": ("Legacy/FX/FLS_BadNeedleDrop_02", "#6A6A6A", 0.40, 0.0),
    "Reverse FX": ("SFX/FX Big Reverse", "#6A5A7A", 0.30, 0.0),
}
DRUMS = {"Kick", "Snare", "Rim", "Hat", "Open hat"}
FX = {n for n in BAND if n.endswith("FX")}
ORCH = {"Piano", "Flugelhorn", "Cello", "Strings", "Music Box"}

REV_LEAD = 2.40 / BEAT           # Big Reverse peaks 2.4 s in (measured)
RADIO_BEATS = 4.9 / BEAT

# ---- harmony ------------------------------------------------------------------------------
# chord: (bass pitch class, chord pitch classes)
CH = {"Gm": (7, (7, 10, 2)), "Gm/F": (5, (7, 10, 2, 5)), "Ebmaj7": (3, (3, 7, 10, 2)),
      "D7": (2, (2, 6, 9, 0)), "Cm7": (0, (0, 3, 7, 10)), "F7": (5, (5, 9, 0, 3)),
      "Bbmaj7": (10, (10, 2, 5, 9)), "Am7b5": (9, (9, 0, 3, 7)), "D7b9": (2, (2, 6, 9, 0, 3)),
      "F": (5, (5, 9, 0)), "Gm9": (7, (7, 10, 2, 9)), "D": (2, (2, 6, 9))}
SONG = ["Gm", "Gm/F", "Ebmaj7", "D7", "Cm7", "F7", "Bbmaj7", "Am7b5 D7"]
AGITATO = ["Gm", "F", "Ebmaj7", "D7b9"] * 2

# the nocturne's melody over SONG: (pitch, beat, length)
MELODY = [
    [(74, 0, 2.5), (75, 2.5, .5), (74, 3, 1)],
    [(82, 0, 1.5), (81, 1.5, .5), (79, 2, 1), (77, 3, 1)],
    [(79, 0, 2), (74, 2, 1), (75, 3, .5), (77, 3.5, .5)],
    [(78, 0, 2), (79, 2, .25), (78, 2.25, .25), (76, 2.5, .25), (78, 2.75, .25), (81, 3, 1)],
    [(82, 0, 1.5), (79, 1.5, .5), (75, 2, 2)],
    [(81, 0, 1), (77, 1, 1), (75, 2, 1), (72, 3, 1)],
    [(74, 0, 3), (81, 3, 1)],
    [(79, 0, 1), (75, 1, 1), (78, 2, 1.5), (74, 3.5, .5)],
]
# bar 4 again, for the reprise: a Chopin run from A down to the F# (12 in two beats)
RUN = [81, 79, 78, 76, 75, 74, 72, 70, 69, 67, 66, 67]
# Stretto's fugue theme, in G minor, in the cello's register
STRETTO = [(55, 0, 1), (62, 1, 1), (58, 2, .5), (57, 2.5, .5), (55, 3, .5), (54, 3.5, .5),
           (55, 4, .5), (57, 4.5, .5), (58, 5, .5), (60, 5.5, .5), (62, 6, 1), (63, 7, .5),
           (62, 7.5, .5)]

DYN = {"Room": 58, "A": 60, "Verse 1": 64, "Hook 1": 74, "Agitato": 80, "Verse 2": 66,
       "Hook 2": 76, "Reprise": 60, "Coda": 56}
LEVEL = {"Room": -8, "A": -8, "Verse 1": -2, "Hook 1": 2, "Agitato": 4, "Verse 2": -1,
         "Hook 2": 3, "Reprise": -8, "Coda": -8}


class Sec:
    def __init__(self, name, bars, color, prog=None):
        self.name, self.bars, self.color, self.prog = name, bars, color, prog or []
        self.parts = collections.defaultdict(list)

    def chord(self, bar, beat=0.0):
        c = self.prog[bar % len(self.prog)]
        parts = c.split(" ")
        return parts[min(int(beat // (4 / len(parts))), len(parts) - 1)]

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


def fx(s, ch, t, vel=80, length=8.0, pitch=60):
    s.add(ch, pitch, max(0.0, t), length, vel)


def rubato(t, amount):
    """Chopin's rubato, for the right hand only: late in the middle of a 2-bar
    phrase, back in time at its ends, where the left hand is waiting."""
    return amount * math.sin(math.pi * (t % 8) / 8.0)


# ---- the piano ------------------------------------------------------------------------------
def bass_of(c):
    return 36 + CH[c][0]                     # C2..B2


def left_hand(s, rng, v, start=0, bars=None):
    """The nocturne's left hand: the bass, then the chord spread up over a tenth and
    back, in 8ths, held with the pedal to the chord change. Strict time."""
    for i in range(start, bars or s.bars):
        halves = s.prog[i % len(s.prog)].split(" ")
        span = 4.0 / len(halves)
        for h, c in enumerate(halves):
            t0 = i * 4 + h * span
            b = bass_of(c)
            ups = [p for p in range(b + 5, b + 24) if p % 12 in CH[c][1]][:4]
            line = [b] + ups + ups[-2::-1]
            for k in range(int(span * 2)):
                at = t0 + k * 0.5
                hit(s, rng, "Piano", at, v - 6 + (6 if k == 0 else 0) - (2 if k % 2 else 0),
                    line[k % len(line)], t0 + span - at - 0.02)


def melody(s, rng, v, bars, start=0, amount=0.06, octave=False, reprise=False, ch="Piano",
           shift=0):
    for i in range(start, bars):
        notes = MELODY[i % 8]
        if reprise and i % 8 == 3:
            notes = [(78, 0, 1.9)] + [(p, 2 + k / 6.0, 1 / 6.0) for k, p in enumerate(RUN)]
        for p, at, d in notes:
            t = i * 4 + at
            t += rubato(t, amount)
            acc = 4 if at == 0 else 0
            hit(s, rng, ch, t, v + 6 + acc, p + shift, d - 0.03)
            if octave:
                hit(s, rng, ch, t + 0.005, v - 2 + acc, p + shift - 12, d - 0.03)


def sigh(s, rng, v, start=0, bars=None):
    """The verse's right hand: a falling second (the nocturne's sigh), once every two
    bars, high and soft, out of the rapper's way."""
    for i in range(start, bars or s.bars, 2):
        c = s.chord(i)
        top = max(p for p in range(72, 84) if p % 12 in CH[c][1])
        hit(s, rng, "Piano", i * 4 + 2.5 + rubato(i * 4 + 2.5, 0.03), v, top + 1 if (top + 1) % 12
            not in CH[c][1] and c != "D7" else top + 2, 0.45)
        hit(s, rng, "Piano", i * 4 + 3.0, v - 4, top, 0.95)


def strings(s, v, start=0, bars=None):
    for i in range(start, bars or s.bars):
        for h, c in enumerate(s.prog[i % len(s.prog)].split(" ")):
            span = 4.0 / len(s.prog[i % len(s.prog)].split(" "))
            notes = [p for p in range(55, 68) if p % 12 in CH[c][1]][:3]
            for k, p in enumerate(notes):
                s.add("Strings", p, i * 4 + h * span, span - 0.04, v - 6 - k)


# ---- drums --------------------------------------------------------------------------------
KICKS = [[0, 0.75, 2.5], [0, 1.5, 2.25], [0, 0.75, 2.5, 3.5], [0, 2.25, 2.75]]
ROLLS = [(3.0, 4.0, 1 / 6), (3.5, 4.0, 0.125), (1.5, 2.0, 1 / 6), (2.5, 3.0, 0.125)]


def hats(s, rng, t, roll, busy=False):
    step = 0.25
    r0, r1, rstep = roll if roll else (9, 9, 0)
    k = 0.0
    while k < 4 - 1e-6:
        if not (r0 <= k < r1):
            v = 74 if k == int(k) else 66 if (k * 2) == int(k * 2) else 58
            if busy or k * 2 == int(k * 2) or rng.random() < 0.5:
                hit(s, rng, "Hat", t + k, v, length=0.08)
        k += step
    if roll:
        n = int(round((r1 - r0) / rstep))
        for r in range(n):
            hit(s, rng, "Hat", t + r0 + r * rstep, 56 + int(16 * r / max(1, n - 1)), length=0.05)


def drums(s, rng, start=0, bars=None, busy=False, open_hats=False, rim=True):
    kicks_at = []
    for i in range(start, bars or s.bars):
        t = i * 4
        for k in KICKS[i % 4]:
            kicks_at.append(t + k)
            hit(s, rng, "Kick", t + k, 94 if k == 0 else 86)
        for b in (1, 3):                                   # the backbeat (140's snare on 3)
            hit(s, rng, "Snare", t + b, 92)
        hats(s, rng, t, rng.choice(ROLLS) if i % 2 == 1 else None, busy)
        if open_hats and i % 2 == 0:
            hit(s, rng, "Open hat", t + 3.5, 70, length=0.4)
        if rim and i % 4 == 2:
            hit(s, rng, "Rim", t + 2.75, 66)
    return kicks_at


def bass808(s, rng, kicks_at, start=0, bars=None):
    """The 808 on the bass of each chord, from the bar's first kick, retriggered on
    the kicks after it (held to the next)."""
    end = (bars or s.bars) * 4
    changes = []
    for i in range(start, bars or s.bars):
        halves = s.prog[i % len(s.prog)].split(" ")
        changes += [i * 4 + h * 4.0 / len(halves) for h in range(len(halves))]
    starts = sorted(set(round(k, 4) for k in kicks_at if start * 4 <= k < end) | set(changes))
    for j, t in enumerate(starts):
        nxt = starts[j + 1] if j + 1 < len(starts) else end
        c = s.chord(int(t // 4), t % 4)
        pitch = 60 + CH[c][0]                    # C1..B1 (the 808 is C1 at note 60)
        s.add("808", pitch, t, max(0.25, nxt - t - 0.04), 92 if t % 4 == 0 else 84)


def gaps(s, fills):
    for p in range(8, s.bars + 1, 8):
        t0 = p * 4 - 2
        s.drop(t0, p * 4, DRUMS | {"808"})
        if p in fills:
            fills[p](t0)


def clock(s, rng, t0, t1, v):
    """Tick, tock: the woodblock on every beat, high then low."""
    t, k = t0, 0
    while t < t1 - 1e-6:
        hit(s, rng, "Clock FX", t, v - (4 if k % 2 else 0), 84 if k % 2 == 0 else 79, 0.2)
        t += 1.0
        k += 1


# ---- sections -------------------------------------------------------------------------------
def room(rng):
    """Inside. The heartbeat from Stretto slows into this tempo; the rain is through
    a window; the clock starts; a lone D on the piano, then D7 rising into the song."""
    s = Sec("Room", 2, "#2F2F3F", ["D", "D7"])
    v = DYN["Room"]
    fx(s, "Rain FX", 0, 70, 8)
    t, gap = 0.0, 0.55
    while t < 6:                                   # the heart slowing to one a beat
        hit(s, rng, "Heartbeat FX", t, 72, 60, 0.6)
        t += gap
        gap = min(1.0, gap + 0.09)
    clock(s, rng, 4, 8, 66)
    s.add("Piano", 74, 0, 3.9, v + 2)              # the D the bell left
    s.add("Piano", 62, 0.02, 3.9, v - 4)
    for k, p in enumerate((38, 45, 50, 54, 57, 60, 62, 66)):       # D7, rising
        hit(s, rng, "Piano", 4 + k * 0.5, v - 2 + k, p, 4 - k * 0.5 - 0.02)
    return s


def a_section(rng):
    """The song, piano alone: the strict left hand, the melody robbing time."""
    s = Sec("A", 4, "#3F3F5F", SONG)
    v = DYN["A"]
    fx(s, "Rain FX", 0, 66, 16)
    clock(s, rng, 0, 16, 62)
    left_hand(s, rng, v)
    melody(s, rng, v, 4, amount=0.07)
    fx(s, "Reverse FX", 16 - REV_LEAD, 72, REV_LEAD)
    return s


def verse(name, rng, second=False):
    s = Sec(name, 16, "#3F4F6F", SONG)
    v = DYN[name]
    left_hand(s, rng, v)
    sigh(s, rng, v - 4)
    kicks = drums(s, rng, busy=second, rim=True)
    bass808(s, rng, kicks)
    clock(s, rng, 0, 4, 60)                        # the clock fades under the beat
    if second:
        fx(s, "Rain FX", 0, 62, 16)
    gaps(s, {8: lambda t0: hit(s, rng, "Clock FX", t0, 70, 84, 0.2) or
             hit(s, rng, "Clock FX", t0 + 1, 66, 79, 0.2),
             16: lambda t0: fx(s, "Reverse FX", 64 - REV_LEAD, 80, REV_LEAD)})
    return s


def hook(name, rng):
    """The melody in octaves on the piano, the flugelhorn singing it with it, the
    strings holding the chords, the beat fuller."""
    s = Sec(name, 8, "#8F4F3F", SONG)
    v = DYN[name]
    left_hand(s, rng, v - 4)
    melody(s, rng, v, 8, amount=0.025, octave=True)
    melody(s, rng, v - 2, 8, amount=0.02, ch="Flugelhorn", shift=-12)
    strings(s, v)
    kicks = drums(s, rng, busy=True, open_hats=True, rim=False)
    bass808(s, rng, kicks)
    if name == "Hook 1":
        gaps(s, {8: lambda t0: fx(s, "Reverse FX", 32 - REV_LEAD, 82, REV_LEAD)})
    else:                       # the band stops; the clock alone, then the reprise, soft
        s.drop(30, 32, DRUMS | ORCH | {"808"})
        hit(s, rng, "Clock FX", 30, 72, 84, 0.2)
        hit(s, rng, "Clock FX", 31, 68, 79, 0.2)
    return s


def agitato(rng):
    """The middle. Ground's lament in the 808 and the left hand's octaves; the right
    hand in agitated triplets; Stretto's theme in the cello over the last two bars of
    each round (Eb, D), the follower outside; the phone ringing three times."""
    s = Sec("Agitato", 8, "#6F2F3F", AGITATO)
    v = DYN["Agitato"]
    for i in range(8):
        c = s.chord(i)
        b = bass_of(c)
        for at in (0, 2):
            hit(s, rng, "Piano", i * 4 + at, v + 2, b, 1.95)
            hit(s, rng, "Piano", i * 4 + at, v - 2, b - 12, 1.95)
        notes = [p for p in range(62, 75) if p % 12 in CH[c][1]][:3]
        for k in range(12):
            for p in notes:
                hit(s, rng, "Piano", i * 4 + k / 3.0, v - 8 + (6 if k % 3 == 0 else 0), p, 0.3)
        s.add("808", 60 + CH[c][0], i * 4, 3.9, 92)
        for k in KICKS[i % 4]:
            hit(s, rng, "Kick", i * 4 + k, 94 if k == 0 else 86)
        for bb in (1, 3):
            hit(s, rng, "Snare", i * 4 + bb, 94)
        hats(s, rng, i * 4, rng.choice(ROLLS), busy=True)
    for at in (8, 24):                                       # Eb -> D, each round
        for p, t, d in STRETTO:
            hit(s, rng, "Cello", at + t, v - 4 + (4 if t in (0, 1, 6) else 0), p, d - 0.03)
    strings(s, v - 6)
    for b in (0, 1, 2):
        fx(s, "Phone FX", b * 4, 76, 2.0)
    fx(s, "Thunder FX", 16, 78)
    s.drop(30, 32, DRUMS | ORCH | {"808"})              # only the clock in the gap
    hit(s, rng, "Clock FX", 30, 74, 84, 0.2)
    hit(s, rng, "Clock FX", 31, 70, 79, 0.2)
    return s


def reprise(rng):
    """The song alone again, softer, the melody ornamented: a run of twelve where
    it held the F#. The strings stay under it."""
    s = Sec("Reprise", 4, "#3F3F5F", SONG)
    v = DYN["Reprise"]
    fx(s, "Rain FX", 0, 66, 16)
    left_hand(s, rng, v)
    melody(s, rng, v, 4, amount=0.08, reprise=True)
    strings(s, v - 4)
    clock(s, rng, 0, 16, 60)
    return s


def coda(rng):
    """A music box plays the song's first two bars, winding down (written slower and
    slower); a last Gm(add9); the radio tuning, and a needle on the next record."""
    s = Sec("Coda", 4, "#2F2F3F", ["Gm", "Gm/F", "Gm9", "Gm9"])
    v = DYN["Coda"]
    fx(s, "Rain FX", 0, 62, 16)
    t = 0.0
    stretch = 1.0
    for bar in MELODY[:2]:
        for p, at, d in bar:
            hit(s, rng, "Music Box", t, v + 4, p + 12, d * stretch)
            t += d * stretch
            stretch += 0.07                              # the spring running down
    for k, p in enumerate((43, 50, 57, 58, 62, 69)):    # Gm(add9), rolled
        hit(s, rng, "Piano", 8 + k * 0.08, v - k, p, 7.9 - k * 0.08)
    clock(s, rng, 0, 12, 58)
    fx(s, "Radio FX", 10, 70, RADIO_BEATS)
    fx(s, "Needle FX", 15.5, 76, 0.5)
    return s


def compose(seed=70):
    rng = random.Random(seed)
    secs = [room(rng), a_section(rng), verse("Verse 1", rng), hook("Hook 1", rng), agitato(rng),
            verse("Verse 2", rng, second=True), hook("Hook 2", rng), reprise(rng), coda(rng)]
    for i, s in enumerate(secs):
        end = s.bars * 4
        for ch in list(s.parts):
            s.parts[ch] = [n for n in s.parts[ch] if n[1] < end - 0.01]
        level, dyn = LEVEL[s.name], DYN[s.name]
        nxt = LEVEL[secs[i + 1].name] if i + 1 < len(secs) else level
        ndyn = DYN[secs[i + 1].name] if i + 1 < len(secs) else dyn
        for ch, notes in s.parts.items():
            for n in notes:
                ramp = max(0.0, (n[1] - (end - 8)) / 8) if s.bars > 2 else 0.0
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
    """On-beat notes of the melody instruments outside the chord under them."""
    out = []
    for s in secs:
        if not s.prog:
            continue
        for ch in ("Piano", "Flugelhorn", "Cello", "Music Box", "808"):
            for p, t, d, v in s.parts.get(ch, []):
                if abs(t - round(t)) > 0.1 or s.name == "Coda":
                    continue
                b = int(round(t)) // 4
                if b >= s.bars:
                    continue
                c = s.chord(b, round(t) % 4)
                if p % 12 not in CH[c][1] and not (ch == "808" and p % 12 == CH[c][0]):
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
            print("bars %3d-%3d  %-8s %4d notes  orch %d-%d  rest %d-%d\n      fx: %s" % (
                bar, bar + s.bars - 1, s.name, sum(len(v) for v in s.parts.values()),
                min(ov), max(ov), min(dv), max(dv), ", ".join(fxs)))
            bar += s.bars
        print("%d bars, %.2f minutes at %d BPM" % (bar - 1, (bar - 1) * 4 / TEMPO, TEMPO))
        for jump, a, b in check(secs)[:5]:
            print("  orchestra median move %.1f: %s %d -> %s %d" % (jump, a[0], a[1], b[0], b[1]))
        bad = clashes(secs)
        print("%d on-beat notes outside the chord" % len(bad))
        for row in bad[:40]:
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
                      "cut", made.get("cutGroup"), made["warnings"], file=sys.stderr, flush=True)
        elif do == "rewrite":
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
