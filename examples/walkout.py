"""Walkout - a cinematic orchestral trap instrumental (Philly street-anthem style),
C minor, 140 BPM with a half-time feel, built to leave room for a rapper.

    python examples/walkout.py          # compose, print the plan and the checks
    python examples/walkout.py build    # add the channels
    python examples/walkout.py write    # write the patterns (lay them out with arrange)
    python examples/walkout.py rewrite Brass Choir   # new notes, playlist kept

The sound: a dark, reverberant grand piano is the backbone (low octaves in the left
hand, a haunting arpeggio or motif in the right); staccato brass stabs on the
downbeats and turnarounds; driving cello 8ths under a legato violin line; a choir
in the hooks; hard trap drums with snare rolls and hat rolls; a long distorted 808.

Harmony (all C minor):
  Hook    Cm | Ab | Bb | G        i - VI - VII - V (harmonic minor's B natural pulls home)
  Verse   Cm | Db/C | Cm | Ab G   the 808 holds C under bars 1-3 (pedal), the piano
                                  steps a half step up to Db over it (Phrygian grit)
  Bridge  Cm | Ab | G7 | G7       i - bVI - V7, the beat switch: four bars without
                                  drums, then a triplet bounce, left hanging on G7
  Outro   Cm | Ab | Bb | G, then Cm held

Arrangement: verses are drums, 808 and piano only, so the midrange stays open for
the vocal; hooks add brass, strings, choir, clap and open hats. The drums and 808
drop out for the last two beats of each 8-bar phrase (piano alone, or a snare roll
into the next section). Crash on the 1 of every section the beat enters, a reverse
riser timed to end on the downbeat into each hook, a tonal impact in C on the hooks.

Dynamics follow the rules the user signed off on (velocity-dynamics memory): the
orchestra and piano stay in velocity 52-92, every section starts at its own level,
and the contrast comes from the texture, not from velocity jumps.

Form (bars): Intro 8 | Hook 1 16 | Verse 1 16 | Hook 2 16 | Verse 2 16 | Bridge 8
             | Hook 3 16 | Outro 8 = 104 bars, 2:58.
"""

import collections
import json
import os
import random
import statistics
import sys

TEMPO = 140
MIX = "trap"                      # the mix plan (engine.mix) this piece follows
SAMPLES = os.environ.get("PATTERN_SEEKER_SAMPLES", os.path.join(os.path.expanduser("~"), "Music", "Samples"))
GODS = os.path.join(SAMPLES, "Cymatics Trap Gods")

# channel: (sound, colour, volume, pan). Hats left of centre, open + closed the same
# side (drum-panning memory). 808 at .50: the Burned 808 at .74 buried the hats in
# Night Shift.
BAND = {
    "Kick": (GODS + r"\Kicks\Cymatics - Kick (Bob).wav", "#C8553D", 0.80, 0.0),
    "Snare": (GODS + r"\Snares\Cymatics - Snare (Hybrid).wav", "#E0A33A", 0.64, 0.0),
    "Clap": (GODS + r"\Claps\Cymatics - Clap (Burner).wav", "#E8C15A", 0.46, 0.0),
    "Hat": (GODS + r"\Hats\Closed\Cymatics - Hihat (Magnet).wav", "#D9CB5E", 0.42, -0.15),
    "Open hat": (GODS + r"\Hats\Open\Cymatics - Open Hat (Attention).wav", "#C9B85A", 0.30, -0.15),
    "808": (GODS + r"\808s\Cymatics - 808 Burned (C).wav", "#7A4FA0", 0.50, 0.0),
    "Piano": ("FLEX/Austrian Grand Piano by UVI/Cinematic Piano", "#4F6FBF", 0.62, 0.0),
    "Brass": ("FLEX/Core Brass/BRS All Staccato", "#E0B040", 0.46, 0.10),
    "Cellos": ("FLEX/Essential Strings/Cellos Staccato", "#3F9E6E", 0.50, 0.28),
    "Violins": ("FLEX/Essential Strings/Violins Sustain", "#5FA8E8", 0.48, -0.30),
    "Choir": ("FLEX/General Midi Library/Choir Aahs", "#9F8FD0", 0.36, 0.0),
    "Crash": (GODS + r"\FX\Cymatics - Cinematic Impact (Crash).wav", "#8A8A8A", 0.30, 0.15),
    "Riser": (GODS + r"\FX\Cymatics - Reverse (Breath).wav", "#6A6A6A", 0.30, 0.0),
    "Impact": (GODS + r"\FX\Cymatics - Tonal Impact (BatCave) - C.wav", "#5A4A6A", 0.34, 0.0),
}
ORCH = {"Piano", "Brass", "Cellos", "Violins", "Choir"}
DRUMS = {"Kick", "Snare", "Clap", "Hat", "Open hat"}
RISER_BEATS = 3.58 * TEMPO / 60          # Reverse (Breath) is 3.58 s: start it this early

# ---- harmony ------------------------------------------------------------------------------
HOOK = ["Cm", "Ab", "Bb", "G"]
VERSE = ["Cm", "Db/C", "Cm", "Ab G"]
BRIDGE = ["Cm", "Ab", "G7", "G7"]
# the 808 sample is C1 at note 60, so it plays up from there (C1-Bb1, C2 for hops)
ROOT808 = {"Cm": 60, "Ab": 68, "Bb": 70, "G": 67, "G7": 67, "Db/C": 60}
LH = {"Cm": 36, "Ab": 32, "Bb": 34, "G": 31, "G7": 31, "Db/C": 36}   # piano octave, low note
ARP = {"Cm": (60, 63, 67), "Ab": (60, 63, 68), "Bb": (62, 65, 70), "G": (59, 62, 67),
       "G7": (59, 65, 67)}                                          # right hand, low to high
BRASS = {"Cm": (48, 55, 60, 63), "Ab": (44, 51, 56, 60), "Bb": (46, 53, 58, 62),
         "G": (43, 50, 55, 59), "G7": (43, 50, 53, 59)}
CHOIR = {"Cm": (60, 63, 67), "Ab": (60, 63, 68), "Bb": (62, 65, 70), "G": (59, 62, 67),
         "G7": (59, 62, 65)}
CELLO = {"Cm": 48, "Ab": 44, "Bb": 46, "G": 43, "G7": 43}
# the hook's violin line over two cycles, (pitch, beat, length): slow, lifting on the VI
# and VII, landing on the B natural so it pulls back to C
VIOLINS = [
    [(75, 0, 2), (74, 2, 2)],
    [(72, 0, 4)],
    [(74, 0, 2), (77, 2, 2)],
    [(74, 0, 2), (71, 2, 2)],
    [(79, 0, 3), (77, 3, 1)],
    [(75, 0, 2), (72, 2, 2)],
    [(74, 0, 2), (70, 2, 2)],
    [(71, 0, 4)],
]
# the verse motif, 8ths per bar (None = rest): G-Ab-G is the minor sixth's menace,
# Db the half step over the pedal
MOTIF = {
    "Cm": [72, 67, 68, 67, None, 63, 67, None],
    "Db/C": [73, 68, 65, 68, None, 65, 68, None],
    "Ab G": [72, 68, 63, 68, 71, 67, 62, 67],
}

# level per section: the orchestra's accompaniment velocity (melody +5, under -4)
DYN = {"Intro": 60, "Hook 1": 78, "Verse 1": 66, "Hook 2": 80, "Verse 2": 68,
       "Bridge": 70, "Hook 3": 82, "Outro": 68}
LEVEL = {"Intro": -6, "Hook 1": 3, "Verse 1": -2, "Hook 2": 4, "Verse 2": -1,
         "Bridge": -3, "Hook 3": 5, "Outro": -6}            # the drums' offset


class Sec:
    def __init__(self, name, bars, color, prog):
        self.name, self.bars, self.color, self.prog = name, bars, color, prog
        self.parts = collections.defaultdict(list)

    def chord(self, bar):
        return self.prog[bar % len(self.prog)]

    def add(self, ch, pitch, start, length, vel):
        self.parts[ch].append([pitch, round(start, 4), round(length, 4), vel])

    def drop(self, t0, t1, chans):
        """Silence chans from beat t0 to t1: notes starting inside go, notes ringing
        into it are cut at t0."""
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


def chords_of(name):
    """'Ab G' = two chords, half a bar each."""
    return name.split(" ") if " " in name else [name]


# ---- piano --------------------------------------------------------------------------------
def piano_hook(s, rng, v, bars=None, start=0, arp=True):
    """Left hand: the root in octaves on 1 and on the and of 2. Right hand: the chord
    in a falling three-note cell over 8ths, so it turns over against the bar."""
    for i in range(start, bars or s.bars):
        c = s.chord(i)
        t = i * 4
        lo = LH[c]
        for at, length, acc in ((0, 2.4, 4), (2.5, 1.4, 0)):
            s.add("Piano", lo, t + at, length, v + acc)
            s.add("Piano", lo + 12, t + at, length, v - 2 + acc)
        if arp:
            a, b, top = ARP[c]
            cell = (top, b, a)
            for k in range(8):
                hit(s, rng, "Piano", t + k * 0.5, v - 4 + (5 if k % 3 == 0 else 0), cell[k % 3], 0.48)


def piano_verse(s, rng, v, bars=None, start=0):
    """Softer: one low octave per chord and the half-step motif on top."""
    for i in range(start, bars or s.bars):
        c = s.chord(i)
        t = i * 4
        parts = chords_of(c)
        for j, cc in enumerate(parts):
            at = j * 4 / len(parts)
            length = 4 / len(parts) - 0.1
            s.add("Piano", LH[cc], t + at, length, v - 2)
            s.add("Piano", LH[cc] + 12, t + at, length, v - 4)
        for k, p in enumerate(MOTIF[c]):
            if p is not None:
                hit(s, rng, "Piano", t + k * 0.5, v - 3 + (4 if k == 0 else 0), p, 0.46)


def piano_blocks(s, v, bars=None, start=0):
    """Bridge: block chords in half notes over the octave."""
    for i in range(start, bars or s.bars):
        c = s.chord(i)
        for at in (0, 2):
            s.add("Piano", LH[c], i * 4 + at, 1.9, v)
            s.add("Piano", LH[c] + 12, i * 4 + at, 1.9, v - 2)
            for p in ARP[c]:
                s.add("Piano", p, i * 4 + at, 1.9, v - 4 + (3 if at == 0 else 0))


# ---- orchestra ----------------------------------------------------------------------------
def brass_stabs(s, rng, v, bars=None, start=0, every=(0,)):
    """Staccato stabs on the downbeat; the fourth bar of the cycle adds a turnaround
    pickup on the and of 3 and on 4 into the next bar."""
    for i in range(start, bars or s.bars):
        c = s.chord(i)
        t = i * 4
        spots = list(every)
        if i % 4 == 3:
            spots += [2.5, 3.0]
        for at in spots:
            acc = 4 if at == 0 else 0
            for k, p in enumerate(BRASS[c]):
                hit(s, rng, "Brass", t + at, v + acc - k, p, 0.32)


def cellos(s, rng, v, bars=None, start=0):
    """Driving 8ths: root, root, octave, root, root, root, fifth, root."""
    shape = (0, 0, 12, 0, 0, 0, 7, 0)
    for i in range(start, bars or s.bars):
        r = CELLO[s.chord(i)]
        for k, d in enumerate(shape):
            hit(s, rng, "Cellos", i * 4 + k * 0.5, v - 4 + (4 if k % 2 == 0 else 0), r + d, 0.34)


def violins(s, rng, v, bars=None, start=0):
    for i in range(start, bars or s.bars):
        for p, at, length in VIOLINS[i % 8]:
            hit(s, rng, "Violins", i * 4 + at, v + 5 + (2 if at == 0 else 0), p, length - 0.05)


def choir(s, v, bars=None, start=0):
    for i in range(start, bars or s.bars):
        for k, p in enumerate(CHOIR[s.chord(i)]):
            s.add("Choir", p, i * 4, 3.95, v - 4 - k)


# ---- drums --------------------------------------------------------------------------------
HOOK_KICKS = [[0, 0.75, 2.75], [0, 1.5, 2.5, 3.25], [0, 0.75, 1.75, 3.0], [0, 2.75, 3.5]]
VERSE_KICKS = [[0, 1.75], [0, 0.75, 2.75], [0, 1.5], [0, 2.5, 3.25]]
SWITCH_KICKS = [[0, 2.667], [0, 1.333, 2.667], [0, 2.667, 3.333], [0, 0.667, 2.667]]


def hats(s, rng, t, busy, roll):
    """16ths (busy) or 8ths, with one roll when asked: 16th triplets or 32nds."""
    step = 0.25 if busy else 0.5
    r0, r1, rstep = roll if roll else (9, 9, 0)
    k = 0.0
    while k < 4 - 1e-6:
        if r0 <= k < r1:
            k += step
            continue
        v = 76 if k == int(k) else 68 if (k * 2) == int(k * 2) else 60
        hit(s, rng, "Hat", t + k, v, length=0.08)
        k += step
    if roll:
        n = int(round((r1 - r0) / rstep))
        for r in range(n):
            hit(s, rng, "Hat", t + r0 + r * rstep, 58 + int(16 * r / max(1, n - 1)), length=0.05)


ROLLS = [(3.0, 4.0, 1 / 6), (3.5, 4.0, 0.125), (1.0, 2.0, 1 / 6), (2.5, 3.0, 0.125),
         (3.0, 4.0, 0.125)]


def drums(s, rng, kicks, busy, clap, open_hats, bars=None, start=0):
    kicks_at = []
    for i in range(start, bars or s.bars):
        t = i * 4
        for k in kicks[i % 4]:
            kicks_at.append(t + k)
            hit(s, rng, "Kick", t + k, 96 if k == 0 else 88)
        hit(s, rng, "Snare", t + 2, 94)                      # half time: the snare on 3
        if clap:
            hit(s, rng, "Clap", t + 2.01, 82)
        roll = rng.choice(ROLLS) if (busy and i % 2 == 1) or (not busy and i % 4 == 3) else None
        hats(s, rng, t, busy, roll)
        if open_hats and i % 2 == 0:
            hit(s, rng, "Open hat", t + 3.5, 72, length=0.45)
    return kicks_at


def switch_drums(s, rng, bars, start):
    """The bridge's beat switch: kicks and hats on an 8th-note triplet bounce."""
    kicks_at = []
    for i in range(start, bars):
        t = i * 4
        for k in SWITCH_KICKS[i % 4]:
            kicks_at.append(t + k)
            hit(s, rng, "Kick", t + k, 94 if k == 0 else 86)
        hit(s, rng, "Snare", t + 2, 92)
        hit(s, rng, "Clap", t + 2.01, 80)
        for j in range(12):
            if i % 2 == 1 and j >= 9:                        # 16th-triplet roll on beat 4
                continue
            hit(s, rng, "Hat", t + j / 3, 74 if j % 3 == 0 else 62, length=0.08)
        if i % 2 == 1:
            for r in range(6):
                hit(s, rng, "Hat", t + 3 + r / 6, 60 + 3 * r, length=0.05)
    return kicks_at


def bass808(s, rng, kicks_at, bars=None, start=0, pedal=False, hops=True):
    """The 808 on the kicks, held to the next kick or the chord change. With pedal
    it stays on C wherever the chord isn't the cycle's last bar."""
    end = (bars or s.bars) * 4

    def pitch_at(t):
        parts = chords_of(s.chord(int(t // 4)))
        cc = parts[min(int((t % 4) // (4 / len(parts))), len(parts) - 1)]
        return 60 if pedal and len(parts) == 1 else ROOT808[cc]

    kicks = sorted(set(round(k, 4) for k in kicks_at if start * 4 <= k < end))
    if not kicks:
        return
    # chord changes the 808 must follow even without a kick on them
    changes = [b * 4 + h for b in range(start, bars or s.bars) for h in (0, 2)
               if b * 4 + h > kicks[0] and pitch_at(b * 4 + h) != pitch_at(b * 4 + h - 0.01)]
    starts = sorted(set(kicks) | set(changes))
    for j, t in enumerate(starts):
        nxt = starts[j + 1] if j + 1 < len(starts) else end
        pitch = pitch_at(t)
        if hops and not pedal and t in kicks and t % 4 != 0 and rng.random() < 0.22:
            pitch += 12                                       # an octave hop off the beat
        s.add("808", pitch, t, max(0.25, nxt - t - 0.04), 92 if t % 4 == 0 else 84)


def snare_roll(s, rng, t, beats=2.0):
    """A Lex Luger style roll into the downbeat at t + beats: 16ths, then 32nds."""
    n16 = int(beats / 2 / 0.25)
    for r in range(n16):
        hit(s, rng, "Snare", t + r * 0.25, 62 + 3 * r)
    t2 = t + beats / 2
    n32 = int(beats / 2 / 0.125)
    for r in range(n32):
        hit(s, rng, "Snare", t2 + r * 0.125, 70 + int(24 * r / (n32 - 1)))


def fx_in(s, rng, at):
    """The crash on the 1 the beat enters on."""
    hit(s, rng, "Crash", at, 86, length=8)


def riser(s, end):
    s.add("Riser", 60, round(end - RISER_BEATS, 4), round(RISER_BEATS, 4), 82)


def phrase_drops(s, rng, roll_last):
    """The drums and 808 rest for the last two beats of every 8-bar phrase; the
    section's last one carries a snare roll into the next section if asked."""
    for p in range(8, s.bars + 1, 8):
        t0 = p * 4 - 2
        s.drop(t0, p * 4, DRUMS | {"808"})
        if p == s.bars and roll_last:
            snare_roll(s, rng, t0)


# ---- sections -----------------------------------------------------------------------------
def intro(rng):
    """A lone piano for four bars, then the choir and violins swell in, the cellos
    start driving, and everything stops for two beats while the riser lands."""
    s = Sec("Intro", 8, "#2F3F5F", HOOK)
    v = DYN["Intro"]
    piano_hook(s, rng, v, bars=4)
    for i in range(4, 8):
        piano_hook(s, rng, v + 2 * (i - 3), bars=i + 1, start=i)
        choir(s, v - 2 + 3 * (i - 4), bars=i + 1, start=i)
    for i in range(4, 8):
        for p, at, length in VIOLINS[i % 8]:
            s.add("Violins", p, i * 4 + at, length - 0.05, v + 2 + 3 * (i - 4))
    cellos(s, rng, v + 6, start=6)
    s.drop(30, 32, ORCH)
    riser(s, 32)
    return s


def hook(name, rng, last=False):
    s = Sec(name, 16, "#8F3F3F", HOOK)
    v = DYN[name]
    piano_hook(s, rng, v)
    brass_stabs(s, rng, v + 2)
    cellos(s, rng, v)
    violins(s, rng, v)
    choir(s, v - 4)
    kicks = drums(s, rng, HOOK_KICKS, busy=True, clap=True, open_hats=True)
    bass808(s, rng, kicks)
    fx_in(s, rng, 0)
    s.add("Impact", 60, 0, 16, 84)
    phrase_drops(s, rng, roll_last=not last)     # the brass turnaround fills each gap
    if last:
        s.drop(62, 64, ORCH - {"Piano"})
    return s


def verse(name, rng, busy):
    """Drums, 808 and the piano only: the midrange is the rapper's."""
    s = Sec(name, 16, "#3F4F6F", VERSE)
    v = DYN[name]
    piano_verse(s, rng, v)
    kicks = drums(s, rng, VERSE_KICKS, busy=busy, clap=busy, open_hats=False)
    bass808(s, rng, kicks, pedal=True)
    fx_in(s, rng, 0)
    phrase_drops(s, rng, roll_last=True)
    if name == "Verse 1":
        riser(s, 64)
    return s


def bridge(rng):
    """The beat switch: four bars of piano blocks, choir and violins with no beat,
    then a triplet bounce under brass stabs, hanging on G7 into the last hook."""
    s = Sec("Bridge", 8, "#5F3F6F", BRIDGE)
    v = DYN["Bridge"]
    piano_blocks(s, v - 4, bars=4)
    piano_hook(s, rng, v, start=4)
    choir(s, v - 2)
    for i in range(8):
        top = {"Cm": 79, "Ab": 75, "G7": 77}[s.chord(i)]
        s.add("Violins", top if i % 4 != 3 else 74, i * 4, 3.9, v + 3 + (2 if i >= 4 else 0))
    cellos(s, rng, v, start=4)
    brass_stabs(s, rng, v, start=4, every=(0, 1.5))
    s.add("Impact", 60, 0, 16, 76)
    kicks = switch_drums(s, rng, 8, start=4)
    bass808(s, rng, kicks, start=4, hops=False)
    fx_in(s, rng, 16)
    s.drop(30, 32, DRUMS | {"808"})
    riser(s, 32)
    return s


def outro(rng):
    """The hook's chords with the beat gone: strings and choir for four bars, then
    the piano alone, ending on C minor."""
    s = Sec("Outro", 8, "#2F3F5F", HOOK)
    v = DYN["Outro"]
    piano_hook(s, rng, v, bars=4)
    choir(s, v - 2, bars=4)
    violins(s, rng, v - 4, bars=4)
    for i in range(4, 7):
        piano_hook(s, rng, v - 2 * (i - 3), bars=i + 1, start=i)
    for p in (36, 48, 60, 63, 67):
        s.add("Piano", p, 28, 4, v - 6)
    s.add("808", 60, 0, 7.9, 86)
    fx_in(s, rng, 0)
    return s


def compose(seed=140):
    rng = random.Random(seed)
    secs = [intro(rng), hook("Hook 1", rng), verse("Verse 1", rng, False), hook("Hook 2", rng),
            verse("Verse 2", rng, True), bridge(rng), hook("Hook 3", rng, last=True), outro(rng)]
    for i, s in enumerate(secs):
        end = s.bars * 4
        level = LEVEL[s.name]
        nxt = LEVEL[secs[i + 1].name] if i + 1 < len(secs) else level
        dyn = DYN[s.name]
        ndyn = DYN[secs[i + 1].name] if i + 1 < len(secs) else dyn
        for ch, notes in s.parts.items():
            for n in notes:
                # ease toward the next section over the last two bars (half the step);
                # each section still starts at its own level
                ramp = max(0.0, (n[1] - (end - 8)) / 8)
                if ch in ORCH:
                    n[3] = int(round(min(92, max(52, n[3] + ramp * (ndyn - dyn) * 0.5))))
                elif ch in DRUMS or ch == "808":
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
            print("bars %3d-%3d  %-8s %4d notes  orch %d-%d  drums %d-%d  %s" % (
                bar, bar + s.bars - 1, s.name, sum(len(v) for v in s.parts.values()),
                min(ov), max(ov), min(dv), max(dv), " | ".join(s.prog)))
            bar += s.bars
        print("%d bars, %.2f minutes at %d BPM" % (bar - 1, (bar - 1) * 4 / TEMPO, TEMPO))
        for jump, a, b in check(secs)[:4]:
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
        elif do == "rewrite":
            first = int(os.environ.get("FIRST_PATTERN", "2"))
            parts = argv[2:] or list(BAND)
            for n, sec in enumerate(secs):
                engine._song(pattern=first + n)
                for ch in parts:
                    if not sec.parts.get(ch) and argv[2:]:
                        engine.clear_part(ch)
                        print("pattern %d %s %s cleared" % (first + n, sec.name, ch), flush=True)
                    elif sec.parts.get(ch):
                        bad = engine.write_part(ch, sec.parts[ch])["problems"]
                        print("pattern %d %s %s %s" % (first + n, sec.name, ch, bad or "ok"), flush=True)
        elif do == "write":
            sections = [{"name": s.name, "color": s.color, "parts": {k: v for k, v in s.parts.items() if v}} for s in secs]
            done = engine.write_song(sections, tempo=TEMPO, arrange=False)
            print(json.dumps({"sections": done["sections"], "problems": done["problems"],
                              "warnings": done.get("warnings")}, default=str))
    finally:
        link.close()


if __name__ == "__main__":
    main(sys.argv)
