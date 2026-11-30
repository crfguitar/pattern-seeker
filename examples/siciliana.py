"""Siciliana - the track after Toccata. E-flat major, 12/8 at 72 BPM.

    python examples/siciliana.py          # compose, print the plan and the checks
    python examples/siciliana.py build    # add the channels
    python examples/siciliana.py write    # write the patterns (lay them out with arrange)
    python examples/siciliana.py rewrite 3 5   # rewrite chosen patterns in place

Four tracks in, the listener has had minor keys, dark rooms, a chase, and the
grind's relentless sixteenths. Ears tire of that, so this track is the window
opened. It is the album's first major key, and its first track led by a guitar
and a flute rather than a keyboard. The drums are the user's own live Shoebill
kit, played soft. Nothing distorts, nothing slams, and there is no heavy section
at all.

Toccata ended with the train pulling away. This is where it goes: down the
shore, the way Philly does in summer. The train arrives and the waves and gulls
take over. A siciliana is the old pastoral dance of the sea, in a lilting 12/8:
dotted eighth, sixteenth, eighth. The guitar fingerpicks it, the flute sings it
and the drums sway in it.

The key is E-flat major, the relative major of Toccata's C minor: the same
notes in a different light. The bridge proves it. It is Toccata's hook, the
same chords (Abmaj7 Bb Cm Cm/Bb) and the same theme, slowed into the siciliana's
lilt, and this time it resolves home to E-flat major. The grind theme at rest.

Harmony:
  Verse   Ebmaj7 | Cm9 | Abmaj7 | Bb7sus | Gm7 | Cm9 | Fm9 | Bb13
  Hook    Abmaj9 | Bb6 | Gm7 | Cm9 | Fm9 | Gm7 | Abmaj7 Bb7sus | Ebmaj9
  Bridge  Abmaj7 | Bb | Cm | Cm/Bb | Abmaj7 | Fm7 | Bbsus Bb7 | Ebmaj9   (Toccata's hook, home)

For a rapper: the verses are the soft kit, the upright bass and the guitar. The
hooks bring the flute, the Rhodes, the clarinets, the harp, and a sub (a clean
808, no distortion) under the upright.

Sounds: Shoebill kit (the user's own recording): Kick In (A1), Room Snare,
ClosedHat3, Open Hat4, Rack Tom; Hit-Boy "Neptunes Shaker"; Trap Gods 808
"Likes" (the purest sub, C1 at note 60). FLEX: Core Guitars Nylon, Core Winds
Alto Flute Solo, Essential Bass Guitars Upright Bass, Essential Pianos Rhodes MK1,
Core Strings Orchestral Harp, Core Winds Clarinets. FX: GM Seashore, Bird 2
(the gulls), Train.

Form: Arrival 4 | Verse 1 16 | Hook 1 8 | Verse 2 16 | Hook 2 8 | Bridge 8 |
      Hook 3 8 | Shore 4 = 72 bars, 4:00.
"""

import collections
import json
import os
import random
import statistics
import sys

TEMPO = 72
MIX = "soul"                      # the mix plan (engine.mix) this piece follows
BEAT = 60.0 / TEMPO
T = 1 / 3.0                                   # a triplet eighth: the 12/8 grid
SAMPLES = os.environ.get("PATTERN_SEEKER_SAMPLES", os.path.join(os.path.expanduser("~"), "Music", "Samples"))
SHOE = os.path.join(SAMPLES, "Shoebill Kit", "OneWatt’s Shoebill Stork Drum Pack")
GODS = os.path.join(SAMPLES, "Cymatics Trap Gods")
HITBOY = os.path.join(SAMPLES, "Hit-Boy", "Hit-Boy (Shows the Screen)")
GM = "FLEX/General Midi Library/"

# channel: (sound, colour, volume, pan). Hats a little left (drum-panning memory).
BAND = {
    "Kick": (SHOE + r"\Kick In.wav", "#C8553D", 0.74, 0.0),
    "Snare": (SHOE + r"\Room Snare.wav", "#E0A33A", 0.58, 0.0),
    "Hat": (SHOE + r"\ClosedHat3.wav", "#D9CB5E", 0.32, -0.20),
    "Open hat": (SHOE + r"\Open Hat4.wav", "#C9B85A", 0.28, -0.20),
    "Shaker": (HITBOY + r"\Percs\Neptunes Shaker.WAV", "#B8A85A", 0.26, 0.30),
    "Tom": (SHOE + r"\Rack Tom.wav", "#A0704A", 0.40, 0.15),
    "808": (GODS + r"\808s\Cymatics - 808 Likes (C).wav", "#7A4FA0", 0.40, 0.0),
    "Bass": ("FLEX/Essential Bass Guitars/Upright Bass", "#6A4A2A", 0.56, 0.0),
    "Guitar": ("FLEX/Core Guitars/GTR Nylon", "#C89A5A", 0.56, -0.10),
    "Flute": ("FLEX/Core Winds/WND Alto Flute Solo Sustain", "#8FC8D8", 0.46, 0.10),
    "Rhodes": ("FLEX/Essential Pianos/Rhodes MK1", "#4F8FBF", 0.38, 0.20),
    "Clarinets": ("FLEX/Core Winds/WND Clarinets Sustain", "#9FB86A", 0.32, -0.25),
    "Harp": ("FLEX/Core Strings/STR Orchestral Harp", "#D8C8A0", 0.38, 0.30),
    # FX (named with "FX" so the mix treats them as effects)
    "Waves FX": (GM + "Seashore", "#4A7A9A", 0.30, 0.0),
    "Gulls FX": (GM + "Bird 2", "#B0B8C0", 0.18, 0.45),
    "Train FX": (GM + "Train", "#5A5A5A", 0.26, -0.30),
}
DRUMS = {"Kick", "Snare", "Hat", "Open hat", "Shaker", "Tom"}
FX = {n for n in BAND if n.endswith("FX")}
ORCH = {"Guitar", "Flute", "Rhodes", "Clarinets", "Harp", "Bass"}

# ---- harmony ------------------------------------------------------------------------------
# chord: (bass pitch class, chord pitch classes)
CH = {"Ebmaj7": (3, (3, 7, 10, 2)), "Cm9": (0, (0, 3, 7, 10, 2)), "Abmaj7": (8, (8, 0, 3, 7)),
      "Bb7sus": (10, (10, 3, 5, 8)), "Gm7": (7, (7, 10, 2, 5)), "Fm9": (5, (5, 8, 0, 3, 7)),
      "Bb13": (10, (10, 2, 8, 7)), "Abmaj9": (8, (8, 0, 3, 7, 10)), "Bb6": (10, (10, 2, 5, 7)),
      "Ebmaj9": (3, (3, 7, 10, 2, 5)), "Bb": (10, (10, 2, 5)), "Cm": (0, (0, 3, 7)),
      "Cm/Bb": (10, (0, 3, 7, 10)), "Fm7": (5, (5, 8, 0, 3)), "Bbsus": (10, (10, 3, 5)),
      "Bb7": (10, (10, 2, 5, 8))}
VERSE = ["Ebmaj7", "Cm9", "Abmaj7", "Bb7sus", "Gm7", "Cm9", "Fm9", "Bb13"]
HOOK = ["Abmaj9", "Bb6", "Gm7", "Cm9", "Fm9", "Gm7", "Abmaj7 Bb7sus", "Ebmaj9"]
BRIDGE = ["Abmaj7", "Bb", "Cm", "Cm/Bb", "Abmaj7", "Fm7", "Bbsus Bb7", "Ebmaj9"]

S1, S2 = 0.5, 2 * T                          # the siciliana: long (0-.5), short (.5), long (2/3)


def sic(a, b, c, at=0.0):
    """The siciliana figure on one beat: dotted eighth, sixteenth, eighth."""
    return [(a, at, S1), (b, at + S1, S2 - S1), (c, at + S2, 1 - S2)]


# the flute's hook melody: (pitch, beat, length)
MELODY = [
    sic(79, 80, 82) + [(84, 1, 1)] + sic(82, 80, 79, 2) + [(75, 3, 1)],
    [(77, 0, 1.5), (79, 1.5, .5), (82, 2, 2)],
    sic(86, 84, 82) + [(79, 1, 2), (77, 3, 1)],
    sic(75, 77, 79) + [(82, 1, 1), (86, 2, 2)],
    [(84, 0, 1.5), (82, 1.5, .5)] + sic(80, 79, 77, 2) + [(75, 3, 1)],
    sic(74, 75, 77) + [(79, 1, 2), (82, 3, 1)],
    [(84, 0, 1), (80, 1, 1)] + sic(82, 80, 77, 2) + [(75, 3, 1)],
    [(79, 0, 3.5)],
]
# Toccata's hook theme, in the siciliana's rhythm, an octave down, resolving home
BRIDGE_THEME = [
    sic(72, 70, 67) + [(68, 1, 2), (67, 3, 1)],
    sic(65, 67, 70) + [(74, 1, 3)],
    sic(75, 74, 72) + [(67, 1, 2), (63, 3, 1)],
    [(72, 0, 1.5), (70, 1.5, .5), (67, 2, 2)],
    sic(72, 70, 67) + [(68, 1, 2), (72, 3, 1)],
    sic(75, 77, 75) + [(72, 1, 2), (68, 3, 1)],
    sic(65, 68, 72) + [(70, 1, 1), (68, 2, 1), (74, 3, 1)],
    [(75, 0, 3.8)],
]

DYN = {"Arrival": 58, "Verse 1": 62, "Hook 1": 70, "Verse 2": 63, "Hook 2": 72, "Bridge": 64,
       "Hook 3": 74, "Shore": 58}
LEVEL = {"Arrival": -8, "Verse 1": -6, "Hook 1": -2, "Verse 2": -5, "Hook 2": -1, "Bridge": -8,
         "Hook 3": 0, "Shore": -8}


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
    s.add(ch, pitch, max(0.0, t + rng.uniform(-0.006, 0.006)), length, vel + rng.randint(-3, 3))


def fx(s, ch, t, vel=80, length=8.0, pitch=60):
    s.add(ch, pitch, max(0.0, t), length, vel)


def tones(c, lo, hi):
    return [p for p in range(lo, hi) if p % 12 in CH[c][1]]


def halves(s, i):
    names = s.prog[i % len(s.prog)].split(" ")
    span = 4.0 / len(names)
    return [(i * 4 + h * span, span, c) for h, c in enumerate(names)]


# ---- the band ------------------------------------------------------------------------------
def guitar(s, rng, v, start=0, bars=None, sparse=False):
    """Fingerpicked triplets: the thumb on the root (beat 1) and the fifth (beat 3),
    the fingers rolling up and down the chord on the other triplet eighths."""
    for i in range(start, bars or s.bars):
        for t0, span, c in halves(s, i):
            root = next(p for p in range(40, 52) if p % 12 == CH[c][0])
            fifth = next((p for p in range(root + 5, root + 9) if p % 12 in CH[c][1]), root + 12)
            up = tones(c, 55, 72)[:4]
            roll = [up[0], up[1], up[2], up[3] if len(up) > 3 else up[2] + 12, up[2], up[1]]
            for k in range(int(round(span * 3))):
                t = t0 + k * T
                if k % 6 == 0:
                    p, vel = (root if k == 0 else fifth), v - 2
                else:
                    p, vel = roll[k % 6], v - (6 if k % 3 == 0 else 10)
                if sparse and k % 3 == 2:
                    continue
                hit(s, rng, "Guitar", t, vel, p, (span - k * T) if k % 6 == 0 else 2 * T)


def flute(s, rng, v, theme, shift=0, ch="Flute"):
    for i in range(s.bars):
        for p, at, d in theme[i % len(theme)]:
            acc = 4 if at in (0, 2) else 0
            hit(s, rng, ch, i * 4 + at, v + 5 + acc, p + shift, d - 0.03)


def upright(s, rng, v, start=0, bars=None):
    """The upright in the siciliana's lilt: the root long, the fifth short, the root
    again on beat 3, and a note leading to the next chord."""
    for i in range(start, bars or s.bars):
        parts = halves(s, i)
        for j, (t0, span, c) in enumerate(parts):
            root = next(p for p in range(28, 40) if p % 12 == CH[c][0])
            fifth = root + 7
            if span == 4:
                hit(s, rng, "Bass", t0, v + 2, root, 1.45)
                hit(s, rng, "Bass", t0 + 1.5, v - 6, fifth, 0.45)
                hit(s, rng, "Bass", t0 + 2, v - 2, root, 1.6)
            else:
                hit(s, rng, "Bass", t0, v + 2, root, span - 0.4)
            nxt = s.chord(i + 1) if j == len(parts) - 1 else parts[j + 1][2]
            target = next(p for p in range(28, 40) if p % 12 == CH[nxt][0])
            lead = target + (1 if target - root > 0 else -1) if target != root else root + 7
            hit(s, rng, "Bass", t0 + span - T, v - 6, lead, T - 0.03)


def sub(s, v, start=0, bars=None):
    """A clean 808 sub under the upright in the hooks: the root, held."""
    for i in range(start, bars or s.bars):
        for t0, span, c in halves(s, i):
            s.add("808", 60 + CH[c][0], t0, span - 0.05, v)


def rhodes(s, rng, v):
    for i in range(s.bars):
        for t0, span, c in halves(s, i):
            ch = tones(c, 58, 74)[:4]
            for k, p in enumerate(ch):
                hit(s, rng, "Rhodes", t0 + k * 0.012, v - 4 - k, p, min(span, 2) - 0.1)
            if span == 4:
                for k, p in enumerate(ch[1:]):
                    hit(s, rng, "Rhodes", t0 + 2 + S2 + k * 0.012, v - 10 - k, p, 1.2)


def clarinets(s, v):
    for i in range(s.bars):
        for t0, span, c in halves(s, i):
            for k, p in enumerate(tones(c, 60, 72)[:3]):
                s.add("Clarinets", p, t0, span - 0.06, v - 8 - k)


def harp(s, rng, v, every=2, gliss=True):
    """A rolled gliss into each hook, then a chord rolled up every other bar."""
    if gliss:
        run = tones(s.chord(0), 55, 92)
        for k, p in enumerate(run):
            hit(s, rng, "Harp", k * 0.75 / len(run), v - 8 + int(10 * k / len(run)), p, 1.5)
    for i in range(1 if gliss else 0, s.bars, every):
        for t0, span, c in halves(s, i)[:1]:
            c = s.chord(i, 2)
            for k, p in enumerate(tones(c, 60, 86)[:6]):
                hit(s, rng, "Harp", t0 + 2 + k * T / 2, v - 6 - k, p, 1.8)


# ---- drums ---------------------------------------------------------------------------------
KICKS = [[0, 1 + 2 * T, 2 + 2 * T], [0, 2 + T], [0, 1 + 2 * T, 2 + 2 * T, 3 + 2 * T], [0, 2.5]]


def drums(s, rng, start=0, bars=None, shaker=False, open_hats=False, tom_fill=True):
    """A soft swaying kit: the snare on 2 and 4, hats on the triplet eighths (the
    middle one ghosted), the kick on the siciliana's last eighth."""
    for i in range(start, bars or s.bars):
        t = i * 4
        for k in KICKS[i % 4]:
            hit(s, rng, "Kick", t + k, 88 if k == 0 else 78)
        for b in (1, 3):
            hit(s, rng, "Snare", t + b, 84)
        for k in range(12):
            if k % 3 == 1 and rng.random() < 0.6:
                continue
            hit(s, rng, "Hat", t + k * T, (70 if k % 3 == 0 else 58 if k % 3 == 2 else 52), length=0.1)
        if shaker:
            for k in range(12):
                hit(s, rng, "Shaker", t + k * T, 62 if k % 3 == 0 else 54, length=0.15)
        if open_hats and i % 2 == 1:
            hit(s, rng, "Open hat", t + 3 + 2 * T, 62, length=0.3)
        if tom_fill and i % 8 == 5:
            for k, p in enumerate((62, 60, 57)):
                hit(s, rng, "Tom", t + 3 + k * T, 66 - k * 2, p, 0.3)


def gaps(s):
    """The drums and the bass drop out for the last two beats of each 8-bar phrase."""
    for p in range(8, s.bars + 1, 8):
        s.drop(p * 4 - 2, p * 4, DRUMS | {"808", "Bass"})


# ---- sections -------------------------------------------------------------------------------
def arrival(rng):
    """The train from Toccata arrives and fades; waves and gulls; the guitar alone,
    the flute coming in with the hook's last phrase."""
    s = Sec("Arrival", 4, "#4A6A8A", VERSE[:4])
    v = DYN["Arrival"]
    fx(s, "Train FX", 0, 62, 6)
    fx(s, "Waves FX", 2, 66, 14)
    fx(s, "Gulls FX", 5, 58, 3)
    fx(s, "Gulls FX", 11.5, 54, 3)
    guitar(s, rng, v)
    for p, at, d in sic(79, 80, 82, 8) + [(84, 9, 1)] + sic(75, 77, 79, 10) + [(80, 11, 1),
                                                                               (77, 12, 3.5)]:
        hit(s, rng, "Flute", at, v + 2, p, d - 0.03)
    return s


def verse(name, rng, second=False):
    s = Sec(name, 16, "#4A6A5A", VERSE)
    v = DYN[name]
    guitar(s, rng, v)
    upright(s, rng, v)
    drums(s, rng, shaker=second)
    fx(s, "Waves FX", 0, 58, 16)
    if second:
        fx(s, "Gulls FX", 30, 52, 3)
    gaps(s)
    return s


def hook(name, rng):
    s = Sec(name, 8, "#C8904A", HOOK)
    v = DYN[name]
    flute(s, rng, v, MELODY)
    guitar(s, rng, v - 6, sparse=True)
    rhodes(s, rng, v)
    clarinets(s, v)
    harp(s, rng, v)
    upright(s, rng, v)
    sub(s, 76)
    drums(s, rng, shaker=True, open_hats=True)
    gaps(s)
    return s


def bridge(rng):
    """No drums. Toccata's hook, the same chords and the same theme, in the lilt,
    on the flute an octave down with the clarinets; the harp and the guitar; the
    waves. On its last bar it lands home on E-flat."""
    s = Sec("Bridge", 8, "#6A8AAA", BRIDGE)
    v = DYN["Bridge"]
    flute(s, rng, v, BRIDGE_THEME)
    clarinets(s, v)
    guitar(s, rng, v - 4, sparse=True)
    harp(s, rng, v, every=1, gliss=False)
    for i in range(8):
        for t0, span, c in halves(s, i):
            root = next(p for p in range(28, 40) if p % 12 == CH[c][0])
            hit(s, rng, "Bass", t0, v, root, span - 0.1)
    fx(s, "Waves FX", 0, 62, 32)
    fx(s, "Gulls FX", 17, 52, 3)
    for k, p in enumerate(tones("Ebmaj9", 46, 80)):     # the gliss into the last hook
        hit(s, rng, "Harp", 31 + k * 0.9 / 12, v - 8 + k, p, 1.0)
    return s


def shore(rng):
    """The beat leaves; the guitar and the flute's last phrase; a last E-flat (add 9)
    on the harp; the waves."""
    s = Sec("Shore", 4, "#4A6A8A", ["Abmaj7", "Bb7sus", "Ebmaj9", "Ebmaj9"])
    v = DYN["Shore"]
    guitar(s, rng, v, bars=2)
    for p, at, d in sic(72, 70, 68) + [(72, 1, 2), (67, 3, 1), (70, 4, 1.5), (68, 5.5, .5),
                                         (63, 6, 2)]:
        hit(s, rng, "Flute", at, v + 2, p + 12, d - 0.03)
    for k, p in enumerate((39, 46, 51, 55, 58, 62, 65, 70)):
        hit(s, rng, "Harp", 8 + k * 0.1, v - k, p, 7.8 - k * 0.1)
    hit(s, rng, "Bass", 8, v, 27, 7.8)
    fx(s, "Waves FX", 0, 62, 16)
    fx(s, "Gulls FX", 10, 50, 3)
    return s


def compose(seed=72):
    rng = random.Random(seed)
    secs = [arrival(rng), verse("Verse 1", rng), hook("Hook 1", rng), verse("Verse 2", rng, True),
            hook("Hook 2", rng), bridge(rng), hook("Hook 3", rng), shore(rng)]
    for i, s in enumerate(secs):
        end = s.bars * 4
        for ch in list(s.parts):
            s.parts[ch] = [n for n in s.parts[ch] if n[1] < end - 0.06]
        level, dyn = LEVEL[s.name], DYN[s.name]
        nxt = LEVEL[secs[i + 1].name] if i + 1 < len(secs) else level
        ndyn = DYN[secs[i + 1].name] if i + 1 < len(secs) else dyn
        for ch, notes in s.parts.items():
            for n in notes:
                ramp = max(0.0, (n[1] - (end - 8)) / 8) if s.bars > 4 else 0.0
                if ch in ORCH:
                    n[3] = int(round(min(92, max(50, n[3] + ramp * (ndyn - dyn) * 0.5))))
                elif ch in DRUMS or ch == "808":
                    n[3] = int(round(min(96, max(50, n[3] + level + ramp * (nxt - level) * 0.5))))
                else:
                    n[3] = int(round(min(100, max(50, n[3]))))
                n[1] = round(max(0.0, n[1]), 4)
                n[2] = round(max(0.05, min(n[2], end - n[1])), 4)
    return secs


def clashes(secs):
    """On-beat notes outside the chord under them (a chord's bass counts)."""
    out = []
    for s in secs:
        for ch in ("Guitar", "Flute", "Rhodes", "Clarinets", "Harp", "Bass", "808"):
            for p, t, d, v in s.parts.get(ch, []):
                if abs(t - round(t)) > 0.03:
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
            print("bars %3d-%3d  %-8s %4d notes  orch %d-%d  rest %d-%d  ends %.2f/%d\n      fx: %s" % (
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
