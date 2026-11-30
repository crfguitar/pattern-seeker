"""Ground - a Baroque passacaglia played on the corner. F minor, 160 BPM, half time.

    python examples/ground.py          # compose, print the plan and the checks
    python examples/ground.py build    # add the channels
    python examples/ground.py write    # write the patterns (lay them out with arrange)

The idea: a ground bass is a bass line that repeats under the whole piece while
everything over it changes (Purcell, Bach's Passacaglia). Here the ground is the
lament every classical composer used, F - Eb - Db - C, and the 808 IS the ground
bass. The piece opens as a classical record found on a radio dial (needle drop,
the dial tuning in): a cello plays the ground, a harpsichord turns over it, a solo
violin brings in the theme. A scratch takes the record off and the 808 picks up
the same four notes. The hooks are variations, as a passacaglia's are: tremolo
strings, horns in tenths over the ground, choir, tubular bells, the harpsichord in
16ths, the violin theme on top. Verse 2 makes the ground chromatic (F E Eb D Db C).
Hook 2 stops like tape. Then the experiment: Cymatics' Demon arp (F minor, 160 BPM,
measured) over an F pedal and chopped drums, and the ground played BACKWARDS,
rising C - Db - D - Eb - E, into the finale. It ends where it began, the cello and
the harpsichord alone, the radio losing the station, and a Picardy third: the last
chord is F major.

Harmony (one chord a bar):
  Ground      Fm | Eb | Db | C | Fm | Fm/Eb | Bbm/Db | C7b9
  Chromatic   Fm | C/E | Fm/Eb | Ddim7 | Dbmaj7 | C7 | Dbmaj7 | C7b9
  Backwards   Fm (arp) x4 | C7 | Db | Ddim7 | Eb C/E

Room for a rapper: the verses are drums, 808 and pizzicato strings; the drums and
808 drop out for the last two beats of each 8-bar phrase, and an FX fills the gap
(police radio, a reverse, a scratch). Velocities keep to the rules the user signed
off on (50-100, sections start at their own level).

Sounds: Cymatics PLUTO drums, the Spinz 808 (measured C1 at note 60), FLEX
Harpsichord, Timpani, Core Strings (cello, solo violin, pizzicato, tremolo, col
legno), Core Brass horns, Magnetic Choir, DX7 Tub Bells; FX from FL's packs and
Cymatics Trap Gods. FX lengths were measured (FL's packs are Vorbis in a WAV).

Form: Intro 16 | Verse 1 16 | Hook 1 16 | Verse 2 16 | Hook 2 16 | Backwards 8
      | Finale 16 | Outro 8 = 112 bars, 2:48.
"""

import collections
import json
import os
import random
import statistics
import sys

TEMPO = 160
MIX = "trap"                      # the mix plan (engine.mix) this piece follows
BEAT = 60.0 / TEMPO
SAMPLES = os.environ.get("PATTERN_SEEKER_SAMPLES", os.path.join(os.path.expanduser("~"), "Music", "Samples"))
PLUTO = os.path.join(SAMPLES, r"Cymatics-DrumOneShots(PLUTO)\Cymatics - Drum One Shots (PLUTO)")
GODS = os.path.join(SAMPLES, "Cymatics Trap Gods")
SPINZ = os.path.join(SAMPLES, r"Official Spinz 808\Official Spinz 808\Spinz 808 - C.wav")

# channel: (sound, colour, volume, pan). Hats a little left (drum-panning memory).
BAND = {
    "Kick": (PLUTO + r"\Cymatics - Kick (Stone).wav", "#C8553D", 0.80, 0.0),
    "Snare": (PLUTO + r"\Cymatics - Snare (Hardcore).wav", "#E0A33A", 0.64, 0.0),
    "Clap": (PLUTO + r"\Cymatics - Clap (War).wav", "#E8C15A", 0.44, 0.0),
    "Hat": (PLUTO + r"\Cymatics - Hihat (Drilling).wav", "#D9CB5E", 0.40, -0.15),
    "Open hat": (PLUTO + r"\Cymatics - Open Hat (Wire).wav", "#C9B85A", 0.28, -0.15),
    "Rim": (PLUTO + r"\Cymatics - Rim (Martian).wav", "#B89A4A", 0.36, 0.20),
    "808": (SPINZ, "#7A4FA0", 0.50, 0.0),
    "Timpani": ("FLEX/General Midi Library/Timpani", "#8A5A3A", 0.46, 0.10),
    "Harpsichord": ("FLEX/General Midi Library/Harpsichord", "#B07A4F", 0.44, 0.22),
    "Cello": ("FLEX/Core Strings/STR Cellos Sustain", "#3F9E6E", 0.50, 0.25),
    "Pizz Strings": ("FLEX/Core Strings/STR All Pizzicato", "#5FBF8E", 0.52, -0.10),
    "Solo Violin": ("FLEX/Core Strings/STR Solo Violin Sustain", "#5FA8E8", 0.46, -0.25),
    "Tremolo Strings": ("FLEX/Core Strings/STR All Tremolo", "#4F88B8", 0.40, 0.0),
    "Col Legno Strings": ("FLEX/Core Strings/STR All Col Legno ", "#6F9E8E", 0.38, -0.30),
    "Horns": ("FLEX/Core Brass/BRS Horns Sustain", "#E0B040", 0.42, 0.10),
    "Choir": ("FLEX/Chill-Lo-Fi/Magnetic Choir", "#9F8FD0", 0.34, 0.0),
    "Tubular Bells": ("FLEX/Saif Sameer Synthwave/DX7 Tub Bells", "#C8C0E0", 0.30, 0.30),
    # FX (named with "FX" so the mix treats them as effects)
    "Needle FX": ("Legacy/FX/FLS_BadNeedleDrop_02", "#6A6A6A", 0.40, 0.0),
    "Radio FX": ("Legacy/FX/FLS_Radio Tuning 001", "#7A7A7A", 0.32, 0.0),
    "Dispatch FX": ("Drums/SFX/Alma Radio 3 SFX", "#5A6A7A", 0.36, -0.35),
    "Scratch FX": ("Legacy/FX/FX_Scratch", "#8A7A6A", 0.38, 0.0),
    "Impact FX": (GODS + r"\FX\Cymatics - Cinematic Impact (Dungoen).wav", "#5A4A6A", 0.34, 0.0),
    "Thunder FX": ("SFX/SFX Thunder Sheet", "#4A4A5A", 0.30, 0.15),
    "Quake FX": ("SFX/SFX Earthquake", "#3A3A4A", 0.32, 0.0),
    "Sub Drop FX": ("SFX/SFX SubBass Drop", "#4A3A5A", 0.30, 0.0),
    "Glass FX": ("Legacy/FX/FLS_Glass Break_01", "#9AAABA", 0.30, 0.30),
    "Reverse FX": ("SFX/FX Big Reverse", "#6A5A7A", 0.34, 0.0),
    "String Rev FX": ("SFX/FX Drone Strings Rev", "#5A7A6A", 0.32, 0.0),
    "Tape Stop FX": ("SFX/FX Spin Down", "#7A5A5A", 0.34, 0.0),
    "Nightmare FX": ("SFX/FX Piano Nightmare", "#5A5A7A", 0.30, -0.15),
    "Choir Swell FX": ("SFX/FX Choir Swell", "#8F7FB0", 0.32, 0.0),
    "Demon Arp FX": (GODS + r"\FX\Cymatics - Arp Strike (Demon) - 160 BPM F Min.wav", "#A04F6F", 0.34, 0.0),
}
DRUMS = {"Kick", "Snare", "Clap", "Hat", "Open hat", "Rim"}
FX = {n for n in BAND if n.endswith("FX")}
ORCH = set(BAND) - DRUMS - FX - {"808", "Timpani"}

# where each FX peaks or how long it rings, measured, in beats at 160 BPM
REV_LEAD = 2.40 / BEAT            # Big Reverse peaks at its end, 2.4 s in
STRREV_LEAD = 3.45 / BEAT         # Drone Strings Rev peaks at 3.45 s, gone by 3.6
SWELL_LEAD = 6.9 / BEAT           # Choir Swell peaks at ~6.9 s
TAPE_BEATS = 3.6 / BEAT           # Spin Down: the slow-down is over by ~3.6 s
RADIO_BEATS = 4.9 / BEAT

# ---- harmony --------------------------------------------------------------------------------
GROUND = ["Fm", "Eb", "Db", "C", "Fm", "Fm/Eb", "Bbm/Db", "C7b9"]
CHROMATIC = ["Fm", "C/E", "Fm/Eb", "Ddim7", "Dbmaj7", "C7", "Dbmaj7", "C7b9"]
BACKWARDS = ["Fm", "Fm", "Fm", "Fm", "C7", "Db", "Ddim7", "Eb C/E"]
OUTRO = ["Fm", "Eb", "Db", "C", "Bbm/Db", "C7b9", "F", "F"]
PC = {"Fm": 5, "Eb": 3, "Db": 1, "C": 0, "Fm/Eb": 3, "Bbm/Db": 1, "C7b9": 0, "C/E": 4,
      "Ddim7": 2, "Dbmaj7": 1, "C7": 0, "F": 5}       # the ground note (bass pitch class)
UP = {"Fm": (56, 60, 65), "Eb": (55, 58, 63), "Db": (56, 61, 65), "C": (55, 60, 64),
      "Fm/Eb": (56, 60, 65), "Bbm/Db": (58, 61, 65), "C7b9": (58, 61, 64),
      "C/E": (55, 60, 64), "Ddim7": (56, 59, 65), "Dbmaj7": (56, 60, 65), "C7": (55, 58, 64),
      "F": (57, 60, 65)}                               # upper voices, low to high

# horns: a tenth over the ground, the way a passacaglia doubles it (Ab over F, G over Eb...)
HORN_TOP = {"Fm": 56, "Eb": 55, "Db": 53, "C": 52, "Fm/Eb": 56, "Bbm/Db": 53, "C7b9": 52,
            "C/E": 55, "Ddim7": 53, "Dbmaj7": 53, "C7": 52, "F": 57}

# the backwards ground's upper horn: a third over it (E over C, F over Db and D, G over Eb and E)
RISE_TOP = {"C7": 52, "Db": 53, "Ddim7": 53, "Eb": 55, "C/E": 55}

# the theme, over the eight bars of the ground: (pitch, beat, length)
THEME = [
    [(72, 0, 1), (68, 1, 1), (65, 2, 2)],
    [(67, 0, 1), (68, 1, .5), (70, 1.5, .5), (67, 2, 1), (63, 3, 1)],
    [(65, 0, 1.5), (68, 1.5, .5), (73, 2, 2)],
    [(72, 0, 1), (70, 1, .5), (68, 1.5, .5), (67, 2, 1), (64, 3, 1)],
    [(65, 0, 2), (68, 2, 1), (72, 3, 1)],
    [(75, 0, 2), (73, 2, 1), (72, 3, 1)],
    [(73, 0, 1.5), (72, 1.5, .5), (70, 2, 1), (68, 3, 1)],
    [(67, 0, 2), (64, 2, 1), (60, 3, 1)],
]

DYN = {"Intro": 62, "Verse 1": 68, "Hook 1": 76, "Verse 2": 70, "Hook 2": 80,
       "Backwards": 72, "Finale": 84, "Outro": 62}
LEVEL = {"Intro": -6, "Verse 1": -2, "Hook 1": 3, "Verse 2": -1, "Hook 2": 4,
         "Backwards": 0, "Finale": 5, "Outro": -6}


class Sec:
    def __init__(self, name, bars, color, prog):
        self.name, self.bars, self.color, self.prog = name, bars, color, prog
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


def fx(s, ch, t, vel=84, length=None, pitch=60):
    """A one-shot FX: plays to its end unless a length is given."""
    s.add(ch, pitch, max(0.0, t), length or 8.0, vel)


# ---- the ground and the orchestra -------------------------------------------------------------
def ground_808(s, rng, kicks_at, start=0, bars=None, hops=True):
    """The 808 is the ground: the bar's ground note from the first kick of the bar,
    retriggered on the kicks after it, held to the next one."""
    end = (bars or s.bars) * 4
    kicks = sorted(set(round(k, 4) for k in kicks_at if start * 4 <= k < end))
    downs = [b * 4 + h for b in range(start, bars or s.bars) for h in (0, 2)
             if PC[s.chord(b, h)] != PC[s.chord(b, max(0, h - 0.01))] or h == 0]
    starts = sorted(set(kicks) | set(downs))
    for j, t in enumerate(starts):
        nxt = starts[j + 1] if j + 1 < len(starts) else end
        b = int(t // 4)
        pitch = 60 + PC[s.chord(b, t % 4)]
        if hops and t % 4 != 0 and t in kicks and rng.random() < 0.2:
            pitch += 12
        s.add("808", pitch, t, max(0.25, nxt - t - 0.04), 92 if t % 4 == 0 else 84)


def cello(s, v, start=0, bars=None):
    for i in range(start, bars or s.bars):
        for h, c in ((0, s.chord(i, 0)), (2, s.chord(i, 2))):
            if h == 2 and PC[c] == PC[s.chord(i, 0)]:
                continue
            length = 4 if h == 0 and PC[c] == PC[s.chord(i, 2)] else 2
            s.add("Cello", 36 + PC[c], i * 4 + h, length - 0.05, v + (3 if h == 0 else 0))


def harpsichord(s, rng, v, start=0, bars=None, sixteenths=False):
    """8ths: the chord broken low-top-middle-top with the bass on 1 and 3. 16ths:
    a Bach prelude figure, up through the chord and back, twice a bar."""
    for i in range(start, bars or s.bars):
        t = i * 4
        c = s.chord(i)
        a, b, top = (p + 12 for p in UP[c])
        s.add("Harpsichord", 48 + PC[c], t, 1.9, v)
        s.add("Harpsichord", 48 + PC[c], t + 2, 1.9, v - 4)
        if sixteenths:
            cell = (a, b, top, a + 12, top, b, top, a + 12)
            for k in range(16):
                hit(s, rng, "Harpsichord", t + k * 0.25, v - 6 + (5 if k % 4 == 0 else 0),
                    cell[k % 8], 0.24)
        else:
            cell = (a, top, b, top)
            for k in range(8):
                hit(s, rng, "Harpsichord", t + k * 0.5, v - 4 + (4 if k % 4 == 0 else 0),
                    cell[k % 4], 0.46)


def theme(s, rng, v, start=0, bars=None, octave=0):
    for i in range(start, bars or s.bars):
        for p, at, length in THEME[i % 8]:
            hit(s, rng, "Solo Violin", i * 4 + at, v + 5 + (3 if at == 0 else 0), p + octave,
                length - 0.04)


def pizz(s, rng, v, start=0, bars=None):
    """The verse's one keys part: a pizzicato ostinato in 8ths, a rest on the and of 3
    so the bar breathes."""
    for i in range(start, bars or s.bars):
        a, b, top = UP[s.chord(i)]
        lo = 48 + PC[s.chord(i)]
        cell = (lo, top, b, top, a, None, b, top)
        for k, p in enumerate(cell):
            if p is not None:
                hit(s, rng, "Pizz Strings", i * 4 + k * 0.5, v - 3 + (5 if k in (0, 4) else 0), p, 0.3)


def col_legno(s, rng, v, start=0, bars=None):
    """The wood of the bow on the string: a dry tick on the 16th before each beat."""
    for i in range(start, bars or s.bars):
        top = UP[s.chord(i)][2] + 12
        for beat in (0.75, 1.75, 2.75, 3.75):
            if rng.random() < 0.85:
                hit(s, rng, "Col Legno Strings", i * 4 + beat, v - 6, top, 0.12)


def tremolo(s, v, start=0, bars=None):
    for i in range(start, bars or s.bars):
        for k, p in enumerate(UP[s.chord(i)]):
            s.add("Tremolo Strings", p + 12, i * 4, 3.95, v - 3 - k)


def horns(s, v, start=0, bars=None):
    for i in range(start, bars or s.bars):
        c = s.chord(i)
        s.add("Horns", 48 + PC[c], i * 4, 3.9, v - 2)
        s.add("Horns", HORN_TOP[c] + 12, i * 4, 3.9, v)


def choir(s, v, start=0, bars=None):
    for i in range(start, bars or s.bars):
        for k, p in enumerate(UP[s.chord(i)]):
            s.add("Choir", p + 12, i * 4, 3.95, v - 6 - k)


def bells(s, v, start=0, bars=None):
    """Tolls: F on the first bar of each half of the ground, E (the leading note,
    over C) on its fourth."""
    for i in range(start, bars or s.bars):
        if i % 4 == 0:
            s.add("Tubular Bells", 77, i * 4, 3.9, v)
        elif i % 8 == 3:
            s.add("Tubular Bells", 76, i * 4, 3.9, v - 4)


def timpani(s, rng, v, start=0, bars=None):
    for i in range(start, bars or s.bars):
        if i % 2 == 0:
            hit(s, rng, "Timpani", i * 4, v, 36 + PC[s.chord(i)], 1.8)


def timp_roll(s, rng, t0, t1, pitch, v0, v1):
    n = int((t1 - t0) / 0.125)
    for r in range(n):
        hit(s, rng, "Timpani", t0 + r * 0.125, int(v0 + (v1 - v0) * r / max(1, n - 1)), pitch, 0.12)


# ---- drums ------------------------------------------------------------------------------------
VERSE_KICKS = [[0, 0.75, 2.5], [0, 1.5, 3.0, 3.5], [0, 0.75, 2.75], [0, 2.5, 3.25]]
HOOK_KICKS = [[0, 0.75, 1.5, 2.75], [0, 1.0, 2.5, 3.25], [0, 0.75, 2.5, 3.5], [0, 1.5, 2.75]]
ROLLS = [(3.0, 4.0, 1 / 6), (3.5, 4.0, 0.125), (1.0, 2.0, 1 / 6), (2.5, 3.0, 0.125),
         (3.0, 4.0, 0.25)]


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


def drums(s, rng, kicks, busy, clap, open_hats, rim, start=0, bars=None):
    kicks_at = []
    for i in range(start, bars or s.bars):
        t = i * 4
        for k in kicks[i % 4]:
            kicks_at.append(t + k)
            hit(s, rng, "Kick", t + k, 96 if k == 0 else 88)
        hit(s, rng, "Snare", t + 2, 94)                       # half time: the snare on 3
        if clap:
            hit(s, rng, "Clap", t + 2.01, 82)
        roll = rng.choice(ROLLS) if (busy and i % 2 == 1) or (not busy and i % 4 == 3) else None
        hats(s, rng, t, busy, roll)
        if open_hats and i % 2 == 1:
            hit(s, rng, "Open hat", t + 3.5, 72, length=0.45)
        if rim and i % 2 == 1:
            hit(s, rng, "Rim", t + 1.25 if i % 4 == 1 else t + 3.75, 74)
    return kicks_at


def snare_roll(s, rng, t, beats=4.0):
    n16 = int(beats / 2 / 0.25)
    for r in range(n16):
        hit(s, rng, "Snare", t + r * 0.25, 60 + 2 * r)
    t2 = t + beats / 2
    n32 = int(beats / 2 / 0.125)
    for r in range(n32):
        hit(s, rng, "Snare", t2 + r * 0.125, 66 + int(26 * r / (n32 - 1)))


def phrase_gaps(s, fills):
    """The drums and 808 rest for the last two beats of every 8-bar phrase, and an FX
    takes the gap: fills = {bar: callable(t0)}."""
    for p in range(8, s.bars + 1, 8):
        t0 = p * 4 - 2
        s.drop(t0, p * 4, DRUMS | {"808"})
        if p in fills:
            fills[p](t0)


# ---- sections ---------------------------------------------------------------------------------
def intro(rng):
    """The radio dial finds a classical station: the needle, the tuning noise, the cello
    on the ground and the harpsichord; the violin's theme at bar 9 with a roll of
    thunder; dispatch chatter bleeding through; a timpani roll; the record scratched off."""
    s = Sec("Intro", 16, "#2F3F4F", GROUND)
    v = DYN["Intro"]
    fx(s, "Needle FX", 0, 80)
    fx(s, "Radio FX", 0, 80, RADIO_BEATS)
    cello(s, v)
    harpsichord(s, rng, v - 4, bars=8)
    harpsichord(s, rng, v, start=8)
    theme(s, rng, v, start=8)
    fx(s, "Thunder FX", 32, 74)
    fx(s, "Dispatch FX", 26, 66, pitch=58)
    timp_roll(s, rng, 56, 62, 36, 56, 84)
    fx(s, "String Rev FX", 64 - STRREV_LEAD, 82, STRREV_LEAD)
    s.drop(62, 64, ORCH)
    fx(s, "Scratch FX", 62, 90)
    fx(s, "Scratch FX", 62.75, 84, pitch=56)
    return s


def verse(name, rng, prog, busy):
    s = Sec(name, 16, "#3F4F6F", prog)
    v = DYN[name]
    pizz(s, rng, v)
    if busy:
        col_legno(s, rng, v)
    kicks = drums(s, rng, VERSE_KICKS, busy=False, clap=busy, open_hats=False, rim=True)
    ground_808(s, rng, kicks)
    fx(s, "Impact FX", 0, 82)
    fx(s, "Sub Drop FX", 0, 74)
    if name == "Verse 2":
        fx(s, "Nightmare FX", 0, 70)
    nxt = (lambda t0: fx(s, "Reverse FX", 64 - REV_LEAD, 84, REV_LEAD)) if name == "Verse 1" \
        else (lambda t0: fx(s, "String Rev FX", 64 - STRREV_LEAD, 84, STRREV_LEAD))
    phrase_gaps(s, {8: lambda t0: fx(s, "Dispatch FX", t0, 74, 2.0), 16: nxt})
    return s


def hook(name, rng, tape_stop=False):
    """A variation: everything over the ground."""
    s = Sec(name, 16, "#8F3F3F", GROUND)
    v = DYN[name]
    tremolo(s, v - 2)
    horns(s, v)
    choir(s, v - 2)
    bells(s, v - 6)
    harpsichord(s, rng, v - 6, bars=8)
    harpsichord(s, rng, v - 4, start=8, sixteenths=True)
    theme(s, rng, v)
    kicks = drums(s, rng, HOOK_KICKS, busy=True, clap=True, open_hats=True, rim=False)
    ground_808(s, rng, kicks)
    timpani(s, rng, v)
    fx(s, "Impact FX", 0, 88)
    fx(s, "Thunder FX", 0, 78)
    if name == "Hook 2":
        fx(s, "Glass FX", 0.02, 86)
    fills = {8: lambda t0: (fx(s, "Scratch FX", t0, 86), fx(s, "Scratch FX", t0 + 0.5, 80, pitch=55),
                            fx(s, "Scratch FX", t0 + 1.0, 84))}
    if tape_stop:
        # the tape slows to a stop over the last bar and a half, the band with it
        s.drop(58, 64, DRUMS | {"808", "Timpani"})
        s.drop(60, 64, ORCH)
        fx(s, "Tape Stop FX", 56, 90, TAPE_BEATS)
        phrase_gaps(s, fills)
    else:
        fills[16] = lambda t0: (fx(s, "Dispatch FX", t0, 76, 2.0), snare_roll(s, rng, t0 - 2, 4.0))
        phrase_gaps(s, fills)
    return s


def backwards(rng):
    """The experiment. Bars 1-4: the Demon arp over an F pedal, drums chopped into
    stutters. Bars 5-8: the ground run backwards, rising chromatically from C to E,
    horns and cello and timpani on it, a choir swelling out of nothing into the finale."""
    s = Sec("Backwards", 8, "#5F2F5F", BACKWARDS)
    v = DYN["Backwards"]
    fx(s, "Demon Arp FX", 0, 84, 16)
    fx(s, "Sub Drop FX", 0, 78)
    for b in (0, 2):
        s.add("808", 65, b * 4, 7.9, 90)
    for i in range(4):
        t = i * 4
        hit(s, rng, "Kick", t, 94)
        for k in (2.5, 2.75, 3.5, 3.625, 3.75, 3.875):        # the kick chopped
            hit(s, rng, "Kick", t + k, 70 + int(10 * (k - 2.5)))
        hit(s, rng, "Snare", t + 2, 90)
        for burst in ((0.5, 1.0), (1.5, 1.75) if i % 2 else (3.0, 3.5)):
            k = burst[0]
            while k < burst[1] - 1e-6:                        # hats in 32nd stutters
                hit(s, rng, "Hat", t + k, 64 + int(30 * (k - burst[0])), length=0.04)
                k += 0.125
        hit(s, rng, "Rim", t + 1.75, 76)
    fx(s, "Dispatch FX", 10, 70, 2.0, pitch=55)
    # the ground backwards
    for i in range(4, 8):
        for h in ((0, 2) if " " in s.prog[i] else (0,)):
            c = s.chord(i, h)
            length = 2 if " " in s.prog[i] else 4
            s.add("Cello", 36 + PC[c], i * 4 + h, length - 0.05, v + 2 * (i - 4))
            s.add("808", 60 + PC[c], i * 4 + h, length - 0.05, 90)
            s.add("Horns", 48 + PC[c], i * 4 + h, length - 0.05, v - 2 + 2 * (i - 4))
            s.add("Horns", RISE_TOP[c], i * 4 + h, length - 0.05, v + 2 * (i - 4))
            for k, p in enumerate(UP[c]):
                s.add("Tremolo Strings", p + 12, i * 4 + h, length - 0.05, v - 4 - k + 2 * (i - 4))
        hit(s, rng, "Timpani", i * 4, v + 2 * (i - 4), 36 + PC[s.chord(i)], 1.8)
        hit(s, rng, "Kick", i * 4, 92)
    timp_roll(s, rng, 30, 32, 36, 70, 92)
    snare_roll(s, rng, 28, 4.0)
    fx(s, "Choir Swell FX", 32 - SWELL_LEAD, 86, SWELL_LEAD)
    fx(s, "Reverse FX", 32 - REV_LEAD, 80, REV_LEAD)
    return s


def finale(rng):
    s = Sec("Finale", 16, "#AF2F2F", GROUND)
    v = DYN["Finale"]
    tremolo(s, v - 2)
    horns(s, v)
    choir(s, v - 2)
    bells(s, v - 4)
    harpsichord(s, rng, v - 4, sixteenths=True)
    theme(s, rng, v - 2, bars=8)
    theme(s, rng, v, start=8, octave=12)
    kicks = drums(s, rng, HOOK_KICKS, busy=True, clap=True, open_hats=True, rim=True)
    ground_808(s, rng, kicks)
    timpani(s, rng, v)
    fx(s, "Quake FX", 0, 90)
    fx(s, "Impact FX", 0, 90)
    fx(s, "Thunder FX", 0.02, 80)
    phrase_gaps(s, {8: lambda t0: fx(s, "Dispatch FX", t0, 76, 2.0)})
    s.drop(62, 64, ORCH | {"Timpani"})
    return s


def outro(rng):
    """The record again: the cello and the harpsichord on the ground, the radio
    drifting off the station, and a Picardy third, F major, held to the end."""
    s = Sec("Outro", 8, "#2F3F4F", OUTRO)
    v = DYN["Outro"]
    cello(s, v, bars=6)
    harpsichord(s, rng, v, bars=6)
    choir(s, v - 4, start=4, bars=6)
    fx(s, "Radio FX", 16, 74, RADIO_BEATS)
    for p in (41, 53):                                        # F major, the A natural on top
        s.add("Cello", p, 24, 7.9, v)
    for k, p in enumerate((57, 60, 65, 69)):
        s.add("Choir", p + 12, 24, 7.9, v - 4 - k)
        s.add("Tremolo Strings", p + 12, 24, 7.9, v - 6 - k)
        s.add("Harpsichord", p + 12, 24 + 0.06 * k, 4, v - 2)  # rolled
    s.add("Harpsichord", 41, 24, 4, v)
    fx(s, "Needle FX", 31.5, 76, 0.5)
    return s


def compose(seed=160):
    rng = random.Random(seed)
    secs = [intro(rng), verse("Verse 1", rng, GROUND, False), hook("Hook 1", rng),
            verse("Verse 2", rng, CHROMATIC, True), hook("Hook 2", rng, tape_stop=True),
            backwards(rng), finale(rng), outro(rng)]
    for i, s in enumerate(secs):
        end = s.bars * 4
        level, dyn = LEVEL[s.name], DYN[s.name]
        nxt = LEVEL[secs[i + 1].name] if i + 1 < len(secs) else level
        ndyn = DYN[secs[i + 1].name] if i + 1 < len(secs) else dyn
        for ch, notes in s.parts.items():
            for n in notes:
                ramp = max(0.0, (n[1] - (end - 8)) / 8)
                if ch in ORCH:
                    n[3] = n[3] + ramp * (ndyn - dyn) * 0.5
                    n[3] = int(round(min(92, max(50, n[3]))))
                elif ch in DRUMS or ch in ("808", "Timpani"):
                    n[3] = int(round(min(100, max(50, n[3] + level + ramp * (nxt - level) * 0.5))))
                else:
                    n[3] = int(round(min(100, max(50, n[3]))))
                n[1] = round(max(0.0, n[1]), 4)
                n[2] = round(max(0.05, min(n[2], end - n[1])), 4)
    return secs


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
            print("bars %3d-%3d  %-9s %4d notes  orch %d-%d  rest %d-%d  %s\n      fx: %s" % (
                bar, bar + s.bars - 1, s.name, sum(len(v) for v in s.parts.values()),
                min(ov), max(ov), min(dv), max(dv), " | ".join(s.prog), ", ".join(fxs)))
            bar += s.bars
        print("%d bars, %.2f minutes at %d BPM" % (bar - 1, (bar - 1) * 4 / TEMPO, TEMPO))
        for jump, a, b in check(secs)[:5]:
            print("  orchestra median move %.1f: %s %d -> %s %d" % (jump, a[0], a[1], b[0], b[1]))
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
