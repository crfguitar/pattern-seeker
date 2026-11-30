"""Toccata - the track after Rubato. C minor, 150 BPM (half-time drums).

    python examples/toccata.py          # compose, print the plan and the checks
    python examples/toccata.py build    # add the channels
    python examples/toccata.py write    # write the patterns (lay them out with arrange)
    python examples/toccata.py rewrite 3 5   # rewrite chosen patterns in place

Rubato ended with a needle dropping on the next record. This is that record: an
organ toccata, a free flourish of runs and held chords over a pedal C. Then
morning. The door from Stretto opens again, the birds are out, the El goes over,
and the record turns into the grind: a toccata's perpetual motion, sixteenths
that never stop. It is the keys part for a rapper, accented 3+3+2. That is the
tresillo, the rhythm a trap 808 bounces in, so the classical motor and the
street bounce are one figure.

The album's keys step down in fifths: Stretto's coda on D, Rubato in G minor,
Rubato's last chord on G, and G is the dominant of C. So the organ's first
chord is C minor.

The form is the organ toccata's: free (the flourish), strict (the motor),
free again (the cadenza), strict to the end. The cadenza is the risk. After
Hook 2 and a short verse, the motor stops for the first time and a whole bar
is silent. Then the 808 plays alone, as an organ's pedals do in a
toccata's pedal solo, over a C-minor swarm. The organ comes back with the
flourish and the last hook takes everything. The end is one C-minor chord on
the downbeat, cut off, and the train.

Harmony:
  Verse  Cm | Db/C | Bdim7/C | Cm | Ab | Fm/Ab | Dm7b5 | G7b9   (the first four over a C pedal)
  Hook   Abmaj7 | Bb | Cm | Cm/Bb | Abmaj7 | Fm7 | Dm7b5 G7b9 | Cm
The hook's theme is in trumpets and trombones, and each bar opens on the motor's
3+3+2.

Sounds: Cymatics Trap Gods, measured. Kick "Crank" (its body is C1), snare
"Bog", clap "Clade" (rings at Eb3), hat "Crumble", open hat "Nests", perc
"Toronto" (C3), rim "Atomic", 808 "Damage" (C1 at note 60, 3.9 s, gritty).
FLEX: Austrian Grand "Basic Hard" (the motor), GM Church Organ 2, Core Brass
trumpets and trombones, Core Strings violins staccato, GM Choir Aahs.
FX: FL's needle drop, GM birds and train, Trap Gods "LostInSpace" swarm
(C minor), Cinematic Impact (Crash), Reverse (Breath).

Form: Flourish 4 | Motor 4 | Verse 1 16 | Hook 1 8 | Verse 2 16 | Hook 2 8 |
      Verse 3 8 | Cadenza 8 | Last Hook 8 | End 2 = 82 bars, 2:11.
"""

import collections
import json
import os
import random
import statistics
import sys

TEMPO = 150
MIX = "trap"                      # the mix plan (engine.mix) this piece follows
BEAT = 60.0 / TEMPO
SAMPLES = os.environ.get("PATTERN_SEEKER_SAMPLES", os.path.join(os.path.expanduser("~"), "Music", "Samples"))
GODS = os.path.join(SAMPLES, "Cymatics Trap Gods")
GM = "FLEX/General Midi Library/"

# channel: (sound, colour, volume, pan). Hats a little left (drum-panning memory).
BAND = {
    "Kick": (GODS + r"\Kicks\Cymatics - Kick (Crank).wav", "#C8553D", 0.80, 0.0),
    "Snare": (GODS + r"\Snares\Cymatics - Snare (Bog).wav", "#E0A33A", 0.62, 0.0),
    "Clap": (GODS + r"\Claps\Cymatics - Clap (Clade).wav", "#E8C15A", 0.44, 0.0),
    "Hat": (GODS + r"\Hats\Closed\Cymatics - Hihat (Crumble).wav", "#D9CB5E", 0.36, -0.15),
    "Open hat": (GODS + r"\Hats\Open\Cymatics - Open Hat (Nests).wav", "#C9B85A", 0.30, -0.15),
    "Perc": (GODS + r"\Percussion\Cymatics - Percussion (Toronto).wav", "#B89A4A", 0.36, 0.25),
    "Rim": (GODS + r"\Snares\Rim\Cymatics - Rim (Atomic).wav", "#A88A4A", 0.30, -0.25),
    "808": (GODS + r"\808s\Cymatics - 808 Damage (C).wav", "#7A4FA0", 0.50, 0.0),
    "Piano": ("FLEX/Austrian Grand Piano by UVI/Basic Hard", "#4F6FBF", 0.58, 0.0),
    "Organ": (GM + "Church Org.2", "#8F6FAF", 0.40, 0.0),
    "Trumpets": ("FLEX/Core Brass/BRS Trumpets Sustain", "#E0B040", 0.40, 0.15),
    "Trombones": ("FLEX/Core Brass/BRS Trombones Sustain", "#C08A30", 0.40, -0.15),
    "Violins": ("FLEX/Core Strings/STR Violins Staccato", "#5FA8E8", 0.38, -0.30),
    "Choir": (GM + "Choir Aahs", "#9F8FD0", 0.30, 0.0),
    # FX (named with "FX" so the mix treats them as effects)
    "Needle FX": ("Legacy/FX/FLS_BadNeedleDrop_02", "#6A6A6A", 0.40, 0.0),
    "Birds FX": (GM + "Bird 1", "#8AAA6A", 0.22, 0.40),
    "Train FX": (GM + "Train", "#5A5A5A", 0.28, -0.30),
    "Swarm FX": (GODS + r"\FX\Cymatics - Tonal Swarm (LostInSpace) - 76 BPM C Min.wav", "#3A3A5A", 0.34, 0.0),
    "Impact FX": (GODS + r"\FX\Cymatics - Cinematic Impact (Crash).wav", "#5A4A6A", 0.32, 0.0),
    "Riser FX": (GODS + r"\FX\Cymatics - Reverse (Breath).wav", "#6A5A7A", 0.30, 0.0),
}
DRUMS = {"Kick", "Snare", "Clap", "Hat", "Open hat", "Perc", "Rim"}
FX = {n for n in BAND if n.endswith("FX")}
ORCH = {"Piano", "Organ", "Trumpets", "Trombones", "Violins", "Choir"}

RISE = 3.45 / BEAT              # Reverse (Breath) peaks 3.45 s in (measured)
SWARM = 12.6 / BEAT             # the swarm lasts 12.6 s

# ---- harmony ------------------------------------------------------------------------------
# chord: (bass pitch class, chord pitch classes)
CH = {"Cm": (0, (0, 3, 7)), "Db/C": (0, (1, 5, 8)), "Bdim7/C": (0, (11, 2, 5, 8)),
      "Ab": (8, (8, 0, 3)), "Fm/Ab": (8, (5, 8, 0)), "Dm7b5": (2, (2, 5, 8, 0)),
      "G7b9": (7, (7, 11, 2, 5, 8)), "Abmaj7": (8, (8, 0, 3, 7)), "Bb": (10, (10, 2, 5)),
      "Cm/Bb": (10, (0, 3, 7, 10)), "Fm7": (5, (5, 8, 0, 3)), "Fm": (5, (5, 8, 0)),
      "Ab/C": (0, (8, 0, 3))}
VERSE = ["Cm", "Db/C", "Bdim7/C", "Cm", "Ab", "Fm/Ab", "Dm7b5", "G7b9"]
HOOK = ["Abmaj7", "Bb", "Cm", "Cm/Bb", "Abmaj7", "Fm7", "Dm7b5 G7b9", "Cm"]

# the hook's theme over HOOK: (pitch, beat, length). Each bar opens 3+3+2.
THEME = [
    [(84, 0, .75), (82, .75, .75), (79, 1.5, .5), (80, 2, 1.5), (79, 3.5, .5)],
    [(77, 0, .75), (79, .75, .75), (82, 1.5, .5), (86, 2, 2)],
    [(87, 0, .75), (86, .75, .75), (84, 1.5, .5), (79, 2, 1), (75, 3, 1)],
    [(84, 0, 1.5), (82, 1.5, .5), (79, 2, 2)],
    [(84, 0, .75), (82, .75, .75), (79, 1.5, .5), (80, 2, 1), (84, 3, 1)],
    [(87, 0, .75), (89, .75, .75), (87, 1.5, .5), (84, 2, 1), (80, 3, 1)],
    [(77, 0, .75), (80, .75, .75), (84, 1.5, .5), (83, 2, .75), (80, 2.75, .75), (77, 3.5, .5)],
    [(84, 0, 3)],
]
# the cadenza's 808 solo, as an organ's pedals would play it: semitones above C1,
# (interval, beat, length) per bar. Starts on the motor's 3+3+2.
PEDAL = [
    [(0, 0, 1.5), (7, 1.5, .5), (12, 2, .75), (10, 2.75, .75), (7, 3.5, .5)],
    [(8, 0, 1.5), (3, 1.5, .5), (8, 2, .75), (7, 2.75, .75), (5, 3.5, .5)],
    [(3, 0, .75), (2, .75, .75), (3, 1.5, .5), (5, 2, .5), (7, 2.5, .5), (8, 3, .5), (11, 3.5, .5)],
    [(12, 0, .5), (11, .5, .5), (8, 1, .5), (7, 1.5, .5), (5, 2, .5), (3, 2.5, .5), (2, 3, .5),
     (-1, 3.5, .5)],
]
GROUPS = (3, 3, 2, 3, 3, 2)                 # the motor's sixteenths: the tresillo, twice

DYN = {"Flourish": 80, "Motor": 60, "Verse 1": 64, "Hook 1": 76, "Verse 2": 66, "Hook 2": 78,
       "Verse 3": 68, "Cadenza": 74, "Last Hook": 82, "End": 84}
LEVEL = {"Flourish": -6, "Motor": -6, "Verse 1": -2, "Hook 1": 2, "Verse 2": -1, "Hook 2": 3,
         "Verse 3": 0, "Cadenza": -2, "Last Hook": 4, "End": 4}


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


def tones(c, lo, hi):
    return [p for p in range(lo, hi) if p % 12 in CH[c][1]]


# ---- the motor ------------------------------------------------------------------------------
def motor(s, rng, v, lo=60, start=0, bars=None, ch="Piano", octave=False, accents_only=False):
    """The toccata's perpetual motion: sixteenths in groups of 3+3+2. Each group opens
    on a line note that climbs the chord and falls back. Under it a repeated pedal (the
    chord's bass, the thumb hammering) and a middle note. accents_only plays the line
    notes alone (the violins, an octave up)."""
    for i in range(start, bars or s.bars):
        k = 0
        for g, size in enumerate(GROUPS):
            c = s.chord(i, k / 4.0)
            pedal = next(p for p in range(lo, lo + 12) if p % 12 == CH[c][0])
            line = tones(c, pedal + 1, pedal + 17)
            idx = (0, 1, 2, 3, 2, 1)[g]
            top = line[min(idx, len(line) - 1)]
            mid = line[max(0, min(idx, len(line) - 1) - 1)]
            for j in range(size):
                t = i * 4 + (k + j) / 4.0
                if j == 0:
                    p, vel = top, v + 6
                elif j == 1:
                    p, vel = pedal, v - 6
                else:
                    p, vel = mid, v - 2
                if accents_only and j:
                    continue
                hit(s, rng, ch, t, vel, p + (12 if accents_only else 0), 0.22 if not accents_only else 0.18)
                if octave and j == 0:
                    hit(s, rng, ch, t + 0.004, vel - 4, p + 12, 0.22)
            k += size


def theme(s, rng, v, bars=8):
    for i in range(bars):
        for p, at, d in THEME[i % 8]:
            acc = 4 if at == 0 else 0
            hit(s, rng, "Trumpets", i * 4 + at, v + 5 + acc, p - 12, d - 0.04)
            hit(s, rng, "Trombones", i * 4 + at + 0.004, v + 1 + acc, p - 24, d - 0.04)


def held(s, ch, v, lo, hi, count, start=0, bars=None, drop=0):
    """Chords held a bar (or half a bar where the bar has two)."""
    for i in range(start, bars or s.bars):
        halves = s.prog[i % len(s.prog)].split(" ")
        span = 4.0 / len(halves)
        for h, c in enumerate(halves):
            for k, p in enumerate(tones(c, lo, hi)[:count]):
                s.add(ch, p, i * 4 + h * span, span - 0.05, v - drop - k)


# ---- drums ---------------------------------------------------------------------------------
KICKS = [[0, 0.75, 2.5], [0, 1.5, 3.25], [0, 0.75, 1.5, 3.5], [0, 2.75]]
ROLLS = [(3.0, 4.0, 1 / 6), (3.5, 4.0, 0.125), (1.5, 2.0, 1 / 6), (2.5, 3.0, 0.0625)]


def hats(s, rng, t, roll, busy=False):
    step = 0.25 if busy else 0.5
    r0, r1, rstep = roll if roll else (9, 9, 0)
    k = 0.0
    while k < 4 - 1e-6:
        if not (r0 <= k < r1):
            v = 72 if k == int(k) else 64 if k * 2 == int(k * 2) else 56
            hit(s, rng, "Hat", t + k, v, length=0.08)
        k += step
    if roll:
        n = int(round((r1 - r0) / rstep))
        for r in range(n):
            hit(s, rng, "Hat", t + r0 + r * rstep, 54 + int(18 * r / max(1, n - 1)), length=0.05)


def drums(s, rng, start=0, bars=None, busy=False, clap=False, open_hats=False, perc=True, rim=False):
    kicks_at = []
    for i in range(start, bars or s.bars):
        t = i * 4
        for k in KICKS[i % 4]:
            kicks_at.append(t + k)
            hit(s, rng, "Kick", t + k, 96 if k == 0 else 86)
        hit(s, rng, "Snare", t + 2, 94)                      # half time: the snare on 3
        if clap:
            hit(s, rng, "Clap", t + 2.01, 86)
        hats(s, rng, t, rng.choice(ROLLS) if i % 2 == 1 else None, busy)
        if open_hats and i % 2 == 0:
            hit(s, rng, "Open hat", t + 3.5, 70, length=0.4)
        if perc:                                             # the tresillo's offbeats, on C
            for at in ((0.75, 1.5) if i % 2 == 0 else (3.75,)):
                hit(s, rng, "Perc", t + at, 68)
        if rim and i % 4 == 3:
            hit(s, rng, "Rim", t + 3.25, 66)
            hit(s, rng, "Rim", t + 3.75, 70)
    return kicks_at


def bass808(s, rng, kicks_at, start=0, bars=None, jump=True):
    """The 808 on each chord's bass, struck on the bar's 3+3+2 and on the kicks,
    each held to the next (it cuts itself). On the bar before each turn it jumps an
    octave on the tresillo's second hit."""
    end = (bars or s.bars) * 4
    changes = []
    for i in range(start, bars or s.bars):
        halves = s.prog[i % len(s.prog)].split(" ")
        changes += [i * 4 + h * 4.0 / len(halves) for h in range(len(halves))]
        changes += [i * 4 + 0.75, i * 4 + 1.5]
    starts = sorted(set(round(k, 4) for k in kicks_at if start * 4 <= k < end) | set(changes))
    for j, t in enumerate(starts):
        nxt = starts[j + 1] if j + 1 < len(starts) else end
        c = s.chord(int(t // 4), t % 4)
        pitch = 60 + CH[c][0]                       # C1..B1 (the 808 is C1 at note 60)
        if jump and int(t // 4) % 4 == 3 and abs(t % 4 - 0.75) < 0.01:
            pitch += 12
        s.add("808", pitch, t, max(0.25, nxt - t - 0.04), 92 if t % 4 == 0 else 84)


def gaps(s, fills):
    """The drums and 808 drop out for the last two beats of each 8-bar phrase."""
    for p in range(8, s.bars + 1, 8):
        t0 = p * 4 - 2
        s.drop(t0, p * 4, DRUMS | {"808"})
        if p in fills:
            fills[p](t0)


def riser_into(s, end):
    fx(s, "Riser FX", end - RISE, 76, RISE)


# ---- sections -------------------------------------------------------------------------------
HARM_MINOR = (0, 2, 3, 5, 7, 8, 11)


def scale_run(a, b):
    step = 1 if b > a else -1
    return [p for p in range(a, b + step, step) if p % 12 in HARM_MINOR]


def organ_chord(s, rng, t, length, pitches, v):
    for k, p in enumerate(pitches):
        hit(s, rng, "Organ", t + k * 0.01, v - k, p, length)


def flourish(rng):
    """The record: a needle, then an organ toccata's free opening. A run up to a held
    C minor over a pedal C, a run down to B diminished over the same pedal, the
    Neapolitan, the dominant, and a breath of silence before the motor starts."""
    s = Sec("Flourish", 4, "#2F2F3F", ["Cm", "Cm", "Bdim7/C", "Ab/C G7b9"])
    v = DYN["Flourish"]
    fx(s, "Needle FX", 0, 76, 1.0)
    up = scale_run(48, 84)
    for k, p in enumerate(up):                            # beats 1-3
        hit(s, rng, "Organ", 1 + 2.0 * k / len(up), v - 8 + int(12 * k / len(up)), p, 0.16)
    organ_chord(s, rng, 3, 4.9, (36, 48, 55, 60, 63, 67, 72), v)
    down = scale_run(84, 47)
    for k, p in enumerate(down):                          # beats 8-9.5
        hit(s, rng, "Organ", 8 + 1.5 * k / len(down), v - 2 - int(8 * k / len(down)), p, 0.12)
    organ_chord(s, rng, 9.5, 2.4, (36, 47, 50, 53, 56, 59, 62), v - 2)
    organ_chord(s, rng, 12, 1.45, (36, 48, 56, 60, 63, 68), v - 4)               # Ab/C
    organ_chord(s, rng, 13.5, 1.4, (31, 43, 55, 59, 62, 65, 68), v - 2)         # G7b9
    fx(s, "Birds FX", 8, 60, 8)
    return s


def motor_intro(rng):
    """Morning. The motor alone, then the perc and the 808's pedal C under it."""
    s = Sec("Motor", 4, "#3F4F6F", VERSE)
    v = DYN["Motor"]
    motor(s, rng, v)
    fx(s, "Birds FX", 0, 62, 16)
    for i in (2, 3):
        for at in (0.75, 1.5, 3.75):
            hit(s, rng, "Perc", i * 4 + at, 64)
    s.add("808", 60, 8, 7.9, 82)
    riser_into(s, 16)
    return s


def verse(name, rng, second=False, third=False):
    bars = 8 if third else 16
    s = Sec(name, bars, "#3F4F6F", VERSE)
    v = DYN[name]
    motor(s, rng, v, lo=48 if third else 60)
    kicks = drums(s, rng, busy=second or third, perc=not third, rim=second, open_hats=third)
    bass808(s, rng, kicks)
    if second:
        fx(s, "Train FX", 28, 66, 16)                    # the El goes over
    fills = {16: lambda t0: riser_into(s, 64)} if not third else {}
    gaps(s, fills)
    if third:                                            # the motor stops; the bar is silent
        s.drop(30, 32, DRUMS | ORCH | {"808"})
    return s


def hook(name, rng, last=False):
    """The theme in trumpets and trombones, the organ holding the chords, the motor
    an octave up with the violins striking its accents, the choir, the full beat."""
    s = Sec(name, 8, "#8F4F3F", HOOK)
    v = DYN[name]
    motor(s, rng, v - 6, lo=60, octave=last)
    motor(s, rng, v - 10, lo=72, ch="Violins", accents_only=True)
    theme(s, rng, v)
    held(s, "Organ", v - 6, 55, 72, 4)
    held(s, "Choir", v - 10, 60, 74, 3)
    kicks = drums(s, rng, busy=True, clap=True, open_hats=True, perc=False)
    bass808(s, rng, kicks)
    fx(s, "Impact FX", 0, 80, 8)
    if name == "Hook 1":
        fx(s, "Train FX", 8, 64, 16)
        gaps(s, {})
    else:
        gaps(s, {})
    return s


def cadenza(rng):
    """The motor stops. A bar of silence, the first on the record. Then the 808 alone
    over a C-minor swarm, like an organ's pedal solo. The organ comes back with the
    flourish (C minor, a run, Ab over C, G7b9), and a breath rises into the last hook."""
    s = Sec("Cadenza", 8, "#2F2F4F", ["Cm", "Cm", "Ab", "Cm Fm", "Cm G7b9", "Cm", "Ab/C G7b9", "G7b9"])
    v = DYN["Cadenza"]
    fx(s, "Swarm FX", 4, 70, min(SWARM, 16))
    for b, bar in enumerate(PEDAL):
        for iv, at, d in bar:
            s.add("808", 60 + iv, 4 + b * 4 + at, d - 0.04, 88 if at in (0, 2) else 80)
    for b in range(1, 5):                                 # a rim keeps the time, barely
        hit(s, rng, "Rim", 4 * b + 2, 58)
    organ_chord(s, rng, 20, 3.9, (36, 48, 55, 60, 63, 67, 72), v)
    up = scale_run(55, 80)
    for k, p in enumerate(up):
        hit(s, rng, "Organ", 22 + 2.0 * k / len(up), v - 6 + int(8 * k / len(up)), p, 0.14)
    organ_chord(s, rng, 24, 1.9, (36, 48, 56, 60, 63, 68, 72), v + 2)
    organ_chord(s, rng, 26, 3.9, (31, 43, 55, 59, 62, 65, 68), v + 4)
    s.add("808", 67, 26, 3.9, 90)
    hit(s, rng, "Kick", 20, 90)
    hit(s, rng, "Kick", 24, 90)
    hit(s, rng, "Kick", 26, 92)
    riser_into(s, 32)
    return s


def end(rng):
    """One C minor on the downbeat, everything at once, cut off after a bar and a half;
    the train going away."""
    s = Sec("End", 2, "#2F2F3F", ["Cm", "Cm"])
    v = DYN["End"]
    organ_chord(s, rng, 0, 5.9, (36, 48, 55, 60, 63, 67, 72), v)
    for p, ch in ((84, "Trumpets"), (79, "Trumpets"), (60, "Trombones"), (55, "Trombones")):
        hit(s, rng, ch, 0, v, p - 12 if ch == "Trumpets" else p - 12, 5.9)
    for p in (60, 63, 67):
        s.add("Choir", p, 0, 5.9, v - 10)
    hit(s, rng, "Piano", 0, v, 36, 5.9)
    hit(s, rng, "Piano", 0, v, 48, 5.9)
    s.add("808", 60, 0, 5.9, 96)
    hit(s, rng, "Kick", 0, 98)
    hit(s, rng, "Clap", 0, 90)
    fx(s, "Impact FX", 0, 84, 8)
    fx(s, "Train FX", 0, 64, 8)
    fx(s, "Birds FX", 4, 58, 4)
    return s


def compose(seed=150):
    rng = random.Random(seed)
    secs = [flourish(rng), motor_intro(rng), verse("Verse 1", rng), hook("Hook 1", rng),
            verse("Verse 2", rng, second=True), hook("Hook 2", rng),
            verse("Verse 3", rng, third=True), cadenza(rng), hook("Last Hook", rng, last=True),
            end(rng)]
    for i, s in enumerate(secs):
        end_t = s.bars * 4
        for ch in list(s.parts):
            s.parts[ch] = [n for n in s.parts[ch] if n[1] < end_t - 0.01]
        level, dyn = LEVEL[s.name], DYN[s.name]
        nxt = LEVEL[secs[i + 1].name] if i + 1 < len(secs) else level
        ndyn = DYN[secs[i + 1].name] if i + 1 < len(secs) else dyn
        for ch, notes in s.parts.items():
            for n in notes:
                ramp = max(0.0, (n[1] - (end_t - 8)) / 8) if s.bars > 2 else 0.0
                if ch in ORCH:
                    n[3] = int(round(min(96, max(50, n[3] + ramp * (ndyn - dyn) * 0.5))))
                elif ch in DRUMS or ch == "808":
                    n[3] = int(round(min(100, max(50, n[3] + level + ramp * (nxt - level) * 0.5))))
                else:
                    n[3] = int(round(min(100, max(50, n[3]))))
                n[1] = round(max(0.0, n[1]), 4)
                n[2] = round(max(0.05, min(n[2], end_t - n[1])), 4)
    return secs


def clashes(secs):
    """On-beat notes outside the chord under them (a chord's bass counts: the pedal)."""
    out = []
    for s in secs:
        if not s.prog or s.name in ("Flourish", "End"):
            continue
        for ch in ("Piano", "Trumpets", "Trombones", "Violins", "Organ", "808"):
            for p, t, d, v in s.parts.get(ch, []):
                if abs(t - round(t)) > 0.05:
                    continue
                b = int(round(t)) // 4
                if b >= s.bars:
                    continue
                c = s.chord(b, round(t) % 4)
                if p % 12 not in CH[c][1] and p % 12 != CH[c][0]:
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
            last = max((n[1] + n[2] for ns in s.parts.values() for n in ns), default=0)
            fxs = sorted(ch for ch in s.parts if ch in FX and s.parts[ch])
            print("bars %3d-%3d  %-9s %4d notes  orch %d-%d  rest %d-%d  ends %.2f/%d\n      fx: %s" % (
                bar, bar + s.bars - 1, s.name, sum(len(v) for v in s.parts.values()),
                min(ov), max(ov), min(dv), max(dv), last, s.bars * 4, ", ".join(fxs)))
            bar += s.bars
        print("%d bars, %.2f minutes at %d BPM" % (bar - 1, (bar - 1) * 4 / TEMPO, TEMPO))
        for jump, a, b in check(secs)[:6]:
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
