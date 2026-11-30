"""Benediction - a church service told backwards. It opens at the shout, not at
an intro: the whole band, the choir and the strings on beat one, in A-flat. Then
a bar of silence, and the floor is gone: a testimony in F minor, the piano close
and quiet, a gospel bass where an 808 would be, a drummer barely touching the kit.
The time melts into a 12/8 church feel at the same tempo, and the shout comes
back in that triplet feel, earned this time. Then everything falls away: the
piano slows down (written into the notes, FL has one tempo), one more silence,
and the last chord with a single held voice over it and a harp.

    python examples/benediction.py          # compose, print the plan and the checks
    python examples/benediction.py build    # add the channels
    python examples/benediction.py write    # write the patterns (lay them out with arrange)

Harmony:
  Shout        Ab | C7#9 | Fm7 | Ab7/Eb | Db | Dbm6 | Ab/Eb Eb9sus | Ab
  Testimony    (F minor, two bars a chord) Fm9 | Dbmaj7 | Bbm9 | C7sus C7b9
  Church       Db Dbm6 | Ab/C Fm7 | Bbm7 Eb7 | Ab C7#9   (12/8: every beat in three)
  Shout 2      the shout in 12/8, then a tag: Db | Dbm6 | Ab/Eb | Eb9sus Eb7
  Benediction  Dbmaj7 | Dbm6 | Ab/C | Bbm7 Eb9sus, a silence, Ab(add9)

The testimony is the 16 bars a voice would take. Velocities stay within the
rules the user signed off on; the big drops in level only ever come after a
silence.

Sounds: Shoebill live kit (Kick In, Snare Top, Rack Tom, hats), LIFE OF PIERRE
Kick 03 and an 808 (Cymatics SOLARIS "808 Rowley", C1 at note 60) under the
shouts only, FL's vintage hand clap and Thrower tambourine, FLEX Austrian Grand
Basic Close, Core Bass Finger Neck, Choir Aahs, Core Strings All Slow and
Orchestral Harp.
"""

import collections
import json
import os
import random
import statistics
import sys

TEMPO = 72
MIX = "soul"                      # the mix plan (engine.mix) this piece follows
SAMPLES = os.environ.get("PATTERN_SEEKER_SAMPLES", os.path.join(os.path.expanduser("~"), "Music", "Samples"))
SHOE = os.path.join(SAMPLES, "Shoebill Kit", "OneWatt’s Shoebill Stork Drum Pack")
LOP = os.path.join(SAMPLES, "LIFE OF PIERRE Drum Kit", "LIFE OF PIERRE Drum Kit (Producergrind)")
SOL = os.path.join(SAMPLES, "Cymatics-808&BassCollection(Solaris)", "Cymatics - 808 & Bass Collection (SOLARIS)")

BAND = {
    "Kick": (SHOE + r"\Kick In.wav", "#C8553D", 0.80, 0.0),
    "Shout Kick": (LOP + r"\PG LOP - Kicks\PG LOP Kick 03.wav", "#A8453D", 0.60, 0.0),
    "Snare": (SHOE + r"\Snare Top.wav", "#E0A33A", 0.66, 0.0),
    "Tom": (SHOE + r"\Rack Tom.wav", "#D08A3A", 0.50, 0.25),
    "Hat": (SHOE + r"\Closed Hat.wav", "#D9CB5E", 0.36, -0.18),
    "Open hat": (SHOE + r"\Open Hat.wav", "#C9B85A", 0.28, -0.18),
    "Clap": ("Legacy/Drums/Vintage/VT_HandClap", "#E8C15A", 0.42, 0.0),
    "Tambourine": ("Drums/Kits/Thrower/Tamborine 1", "#B8B05A", 0.30, 0.30),
    "808": (SOL + r"\Cymatics - 808 Rowley (C).wav", "#7A4FA0", 0.46, 0.0),
    "Bass": ("FLEX/Core Bass/BAS Finger Neck", "#5F4FA0", 0.55, 0.0),
    "Piano": ("FLEX/Austrian Grand Piano by UVI/Basic Close", "#4F6FBF", 0.64, 0.0),
    "Choir": ("FLEX/General Midi Library/Choir Aahs", "#9F8FD0", 0.36, 0.0),
    "Strings": ("FLEX/Core Strings/STR All Slow", "#3F9E6E", 0.40, 0.15),
    "Harp": ("FLEX/Core Strings/STR Orchestral Harp", "#7FC8B8", 0.40, -0.25),
}
ORCH = {"Piano", "Choir", "Strings", "Harp", "Bass"}
DRUMS = {"Kick", "Shout Kick", "Snare", "Tom", "Hat", "Open hat", "Clap", "Tambourine"}

# ---- harmony ------------------------------------------------------------------------------
# (left hand, right hand)
V = {"Ab": ((32, 44), (60, 63, 68, 70)), "C7#9": ((36, 46), (64, 67, 70, 75)),
     "Fm7": ((41, 48), (63, 65, 68, 72)), "Ab7/Eb": ((39, 44), (60, 63, 66, 68)),
     "Db": ((37, 44), (61, 63, 65, 68)), "Dbm6": ((37, 44), (64, 68, 70, 73)),
     "Ab/Eb": ((39, 51), (60, 63, 68, 72)), "Eb9sus": ((39, 46), (61, 65, 68, 70)),
     "Eb7": ((39, 46), (61, 65, 67, 70)), "Fm9": ((41, 48), (63, 67, 68, 72)),
     "Dbmaj7": ((37, 44), (60, 65, 68, 72)), "Bbm9": ((34, 41), (61, 65, 68, 72)),
     "C7sus": ((36, 43), (58, 65, 67, 70)), "C7b9": ((36, 46), (61, 64, 67, 70)),
     "Bbm7": ((34, 41), (61, 65, 68, 70)), "Ab/C": ((36, 44), (63, 68, 72, 75)),
     "Abadd9": ((32, 44), (58, 60, 63, 70))}
ROOT = {"Ab": 8, "C7#9": 0, "Fm7": 5, "Ab7/Eb": 3, "Db": 1, "Dbm6": 1, "Ab/Eb": 3,
        "Eb9sus": 3, "Eb7": 3, "Fm9": 5, "Dbmaj7": 1, "Bbm9": 10, "C7sus": 0, "C7b9": 0,
        "Bbm7": 10, "Ab/C": 0, "Abadd9": 8}          # the bass note's pitch class
SHOUT = ["Ab", "C7#9", "Fm7", "Ab7/Eb", "Db", "Dbm6", "Ab/Eb Eb9sus", "Ab"]
TAG = ["Db", "Dbm6", "Ab/Eb", "Eb9sus Eb7"]
TESTIMONY = ["Fm9", "Fm9", "Dbmaj7", "Dbmaj7", "Bbm9", "Bbm9", "C7sus", "C7b9"]
CHURCH = ["Db Dbm6", "Ab/C Fm7", "Bbm7 Eb7", "Ab C7#9"]
BLESSING = ["Dbmaj7", "Dbm6", "Ab/C", "Bbm7 Eb9sus"]


def bass_note(chord, low=29):
    """The chord's bass note at or above `low` (29 = F1; a real bass's low E is 28)."""
    pc = ROOT[chord]
    return low + (pc - low) % 12


def note808(chord):
    return 60 + ROOT[chord]                 # C1 at note 60, so Ab1 = 68


class Sec:
    def __init__(self, name, bars, color, prog, lead_in=0):
        self.name, self.bars, self.color, self.prog = name, bars, color, prog
        self.lead_in = lead_in              # beats of silence before bar 1
        self.parts = collections.defaultdict(list)

    def chords(self, bar):
        names = self.prog[bar % len(self.prog)].split(" ")
        size = 4.0 / len(names)
        return [(c, k * size, size) for k, c in enumerate(names)]

    def t(self, bar, beat=0.0):
        return self.lead_in + bar * 4 + beat

    def add(self, ch, pitch, start, length, vel):
        self.parts[ch].append([pitch, round(start, 4), round(length, 4), vel])


def hit(s, rng, ch, t, vel, pitch=60, length=0.2, loose=0.006):
    s.add(ch, pitch, max(0.0, t + rng.uniform(-loose, loose)), length, vel + rng.randint(-3, 3))


# ---- the two feels: straight 16ths and the 12/8 church triplet ----------------------------
TRIP = [0, 1 / 3.0, 2 / 3.0]


def shout_band(s, rng, v, bars, start=0, triplet=False):
    """The shout: piano chords on every subdivision with the offbeats pushed, the
    bass walking up into each chord, the choir and strings holding it, drums
    driving with toms filling the turnarounds."""
    for i in range(start, bars):
        for c, at, size in s.chords(i):
            t0 = s.t(i, at)
            lh, rh = V[c]
            s.add("Piano", lh[0], t0, size - 0.1, v + 2)
            s.add("Piano", lh[1], t0, size - 0.1, v - 2)
            beats = int(size)
            for b in range(beats):
                subs = TRIP if triplet else [0, 0.5]
                for k, sub in enumerate(subs):
                    acc = 4 if (k == len(subs) - 1) else (1 if k == 0 else -2)
                    for j, p in enumerate(rh):
                        hit(s, rng, "Piano", t0 + b + sub, v + acc - (2 if j == 0 else 0), p,
                            0.28 if triplet else 0.4)
            for j, p in enumerate(rh[1:]):
                s.add("Choir", p + 12 if p < 66 else p, t0, size - 0.05, v - 2 - j)
            for j, p in enumerate((lh[1] + 12, rh[0], rh[2])):
                s.add("Strings", p, t0, size - 0.05, v - 6 - j)
            s.add("808", note808(c), t0, size - 0.06, 90)
            bass_line(s, rng, c, t0, size, v, high=True, triplet=triplet,
                      nxt=_next_chord(s, i, at))


def _next_chord(s, i, at):
    names = s.chords(i)
    for c, a, size in names:
        if a > at:
            return c
    return s.chords(i + 1)[0][0] if i + 1 < s.bars else None


def bass_line(s, rng, c, t0, size, v, high=False, triplet=False, nxt=None, sparse=False):
    """Root, octave pops, and a walk-up into the next chord in the last beat."""
    low = 40 if high else 29
    r = bass_note(c, low)
    if sparse:
        hit(s, rng, "Bass", t0, v, r, size - 1.1)
    else:
        subs = TRIP if triplet else [0, 0.5]
        for b in range(int(size) - (1 if nxt else 0)):
            for k, sub in enumerate(subs):
                p = r + 12 if (k == 1 and b % 2 == 1) else r
                hit(s, rng, "Bass", t0 + b + sub, v - (0 if k == 0 else 6), p,
                    (0.3 if triplet else 0.45))
    if nxt:
        target = bass_note(nxt, low)
        if target <= r - 6:
            target += 12
        walk = [target - 5, target - 3, target - 2, target - 1] if target > r else \
               [target + 4, target + 3, target + 2, target + 1]
        last = t0 + size - 1
        steps = [0, 1 / 3.0, 2 / 3.0] if triplet else [0, 0.25, 0.5, 0.75]
        for k, step in enumerate(steps):
            hit(s, rng, "Bass", last + step, v - 4 + k * 2, walk[k + (1 if triplet else 0)], 0.22)


def shout_drums(s, rng, v, bars, start=0, triplet=False, end_hits=None):
    for i in range(start, bars):
        t0 = s.t(i)
        fill = i % 4 == 3
        kicks = [0, 1.5, 2.75] if not triplet else [0, 1 + 2 / 3.0, 2, 3 + 1 / 3.0]
        for k in kicks:
            hit(s, rng, "Kick", t0 + k, v + 8)
            hit(s, rng, "Shout Kick", t0 + k, v + 4)
        for b in (1, 3):
            if fill and b == 3:
                continue
            hit(s, rng, "Snare", t0 + b, v + 10)
            hit(s, rng, "Clap", t0 + b + 0.01, v + 2)
        subs = TRIP if triplet else [0, 0.5]
        for b in range(4 if not fill else 3):
            for k, sub in enumerate(subs):
                if k == len(subs) - 1:
                    hit(s, rng, "Open hat", t0 + b + sub, v - 2, length=0.3)
                else:
                    hit(s, rng, "Hat", t0 + b + sub, v - 4 + (4 if k == 0 else 0), length=0.06)
        if triplet:
            for b in range(4):
                hit(s, rng, "Tambourine", t0 + b + 2 / 3.0, v - 6, length=0.2)
        if fill:                                      # a tom and snare fill into the next bar
            notes = ([(0, "Tom", 62), (0.25, "Tom", 59), (0.5, "Snare", 60), (0.75, "Tom", 55)]
                     if not triplet else
                     [(0, "Tom", 62), (1 / 3.0, "Tom", 59), (2 / 3.0, "Snare", 60)])
            for off, ch, p in notes:
                hit(s, rng, ch, t0 + 3 + off, v + 4, p, 0.25)
    if end_hits:
        for at in end_hits:
            for ch, d in (("Kick", 8), ("Shout Kick", 4), ("Snare", 10), ("Clap", 2)):
                hit(s, rng, ch, s.t(bars - 1, at), v + d)


# ---- sections -----------------------------------------------------------------------------
def shout(rng):
    s = Sec("Shout", 8, "#C8553D", SHOUT)
    v = 80
    shout_band(s, rng, v, 7)
    shout_drums(s, rng, v, 7)
    # the last bar: the band hits the Ab on 1 and the and of 2, then lets it ring
    c = "Ab"
    lh, rh = V[c]
    for at, length in ((0, 1.4), (1.5, 2.4)):
        for p in lh + rh:
            hit(s, rng, "Piano", s.t(7, at), v + 2, p, length)
        s.add("808", note808(c), s.t(7, at), length, 90)
        s.add("Bass", bass_note(c, 40), s.t(7, at), length, v)
    for j, p in enumerate((68, 72, 75)):
        s.add("Choir", p, s.t(7), 3.9, v - j)
    shout_drums(s, rng, v, 8, start=8, end_hits=[0, 1.5])
    return s


def testimony(rng):
    """After a bar of silence: the piano close, the bass on the one, a drummer who
    only plays kick and a soft half-time snare; the hats and a faint choir come in
    for the second eight."""
    s = Sec("Testimony", 16, "#3F4F6F", TESTIMONY, lead_in=4)
    v = 62
    for i in range(16):
        c = s.chords(i)[0][0]
        lh, rh = V[c]
        t0 = s.t(i)
        first = i % 2 == 0
        if first:
            s.add("Piano", lh[0], t0, 7.8, v)
            for j, p in enumerate(rh):
                hit(s, rng, "Piano", t0 + j * 0.06, v - 2 - j, p, 3.6)
        else:                                       # the answer: a turn on the top notes
            for k, (off, idx) in enumerate(((1.5, 3), (2.0, 2), (2.5, 3), (3.0, 1))):
                hit(s, rng, "Piano", t0 + off, v - 4 + (2 if k == 0 else 0), rh[idx] + 12, 0.45)
        nxt = s.chords(i + 1)[0][0] if i + 1 < 16 and not first else None
        if first:
            hit(s, rng, "Bass", t0, v + 4, bass_note(c), 6.8)
        elif nxt and nxt != c:
            bass_line(s, rng, c, t0, 4, v + 2, nxt=nxt, sparse=True)
        hit(s, rng, "Kick", t0, v + 6)
        if i % 2:
            hit(s, rng, "Kick", t0 + 2.5, v + 2)
        hit(s, rng, "Snare", t0 + 2, v - 4 + (4 if i >= 8 else 0))
        if i >= 8:
            for b in range(8):
                hit(s, rng, "Hat", t0 + b * 0.5, v - 6 + (4 if b % 2 == 0 else 0), length=0.06)
            if first:
                for j, p in enumerate(rh[1:3]):
                    s.add("Choir", p, t0, 7.8, v - 8 - j)
    return s


def church(rng):
    """12/8: the piano in church triplets, the bass walking in triplets, tambourine
    and a backbeat with triplet ghost notes; it grows bar by bar into the shout."""
    s = Sec("Church", 8, "#8F5F3F", CHURCH)
    for i in range(8):
        v = 64 + i * 2                              # a long crescendo, one bar at a time
        for c, at, size in s.chords(i):
            t0 = s.t(i, at)
            lh, rh = V[c]
            s.add("Piano", lh[0], t0, size - 0.1, v + 2)
            for b in range(int(size)):
                for k, sub in enumerate(TRIP):
                    for j, p in enumerate(rh[1:] if k else rh):
                        hit(s, rng, "Piano", t0 + b + sub, v + (3 if k == 0 else -3) - j, p, 0.3)
            for j, p in enumerate(rh[1:3]):
                s.add("Choir", p, t0, size - 0.05, v - 6 - j)
            if i >= 4:
                for j, p in enumerate((lh[1] + 12, rh[1])):
                    s.add("Strings", p, t0, size - 0.05, v - 8 - j)
            bass_line(s, rng, c, t0, size, v, triplet=True, nxt=_next_chord(s, i, at))
        t0 = s.t(i)
        hit(s, rng, "Kick", t0, v + 6)
        hit(s, rng, "Kick", t0 + 2 + 2 / 3.0, v + 2)
        for b in (1, 3):
            hit(s, rng, "Snare", t0 + b, v + 8)
            hit(s, rng, "Snare", t0 + b - 1 / 3.0, v - 12)     # the ghost before the backbeat
            hit(s, rng, "Tambourine", t0 + b, v)
        for b in range(4):
            hit(s, rng, "Hat", t0 + b, v - 2, length=0.06)
            hit(s, rng, "Hat", t0 + b + 2 / 3.0, v - 8, length=0.06)
            hit(s, rng, "Tambourine", t0 + b + 2 / 3.0, v - 10, length=0.15)
    hit(s, rng, "Tom", s.t(7, 3), 72, 62, 0.25)
    hit(s, rng, "Tom", s.t(7, 3 + 1 / 3.0), 76, 58, 0.25)
    hit(s, rng, "Tom", s.t(7, 3 + 2 / 3.0), 80, 55, 0.25)
    return s


def shout_again(rng):
    s = Sec("Shout 2", 12, "#E0603D", SHOUT[:7] + ["Ab"] + TAG)
    v = 84
    shout_band(s, rng, v, 12, triplet=True)
    shout_drums(s, rng, v, 12, triplet=True)
    # cut off on the dominant: everything stops at beat 3 of the last bar, after one
    # hit on the Eb7, and nothing resolves it until the benediction
    cut = s.t(11, 2.0)
    for ch in list(s.parts):
        s.parts[ch] = [n for n in s.parts[ch] if n[1] < cut - 0.02]
        for n in s.parts[ch]:
            n[2] = min(n[2], cut - n[1] - 0.02)
    lh, rh = V["Eb7"]
    for p in lh + rh:
        hit(s, rng, "Piano", cut, v + 4, p, 1.2)
    for j, p in enumerate((67, 70, 73)):
        s.add("Choir", p, cut, 1.4, v + 2 - j)
    s.add("808", note808("Eb7"), cut, 1.2, 92)
    s.add("Bass", bass_note("Eb7", 40), cut, 1.2, v + 2)
    for ch, d in (("Kick", 8), ("Shout Kick", 4), ("Snare", 10), ("Clap", 2), ("Open hat", 0)):
        hit(s, rng, ch, cut, v + d, length=0.5)
    return s


def warp(t, start, depth):
    """A written ritardando: after `start` each beat takes a little longer."""
    return t if t <= start else t + depth * (t - start) ** 2


def benediction(rng):
    """A bar of silence after the cut-off, then the piano alone in broken chords, slowing down; a bar
    of silence; the last chord with one held choir note and the harp."""
    s = Sec("Benediction", 6, "#3F4F6F", BLESSING + ["Abadd9", "Abadd9"], lead_in=4)
    plan = []                                         # (part, pitch, start, length, vel)
    for i in range(4):
        v = 64 - i * 3
        for c, at, size in s.chords(i):
            lh, rh = V[c]
            t0 = i * 4 + at
            plan.append(("Piano", lh[0], t0, size - 0.1, v))
            for k in range(int(size * 2)):
                p = (lh[1],) + rh
                plan.append(("Piano", p[[1, 2, 3, 4, 3, 2, 1, 2][k % 8]], t0 + k * 0.5, 0.9, v - 4))
    lh, rh = V["Abadd9"]
    last = 20.0                                        # a bar of silence after bar 4
    for j, p in enumerate(lh + rh):
        plan.append(("Piano", p, last + j * 0.09, 7.5, 58 - j))
    plan.append(("Choir", 72, last, 8, 56))           # the one voice: C, the third
    for k, p in enumerate((56, 63, 68, 72, 75, 80, 82, 87)):
        plan.append(("Harp", p, last + 0.5 + k * 0.18, 4, 54 + k))
    for ch, p, t, length, vel in plan:
        a, b = warp(t, 4, 0.035), warp(t + length, 4, 0.035)
        hit(s, rng, ch, s.lead_in + a, vel, p, b - a, loose=0.012)
    s.bars = int(-(-max(n[1] + n[2] for ns in s.parts.values() for n in ns) // 4))
    return s


def compose(seed=72):
    rng = random.Random(seed)
    secs = [shout(rng), testimony(rng), church(rng), shout_again(rng), benediction(rng)]
    for s in secs:
        for ch, notes in s.parts.items():
            for n in notes:
                n[3] = int(round(min(100, max(50, n[3]))))
                n[1] = round(max(0.0, n[1]), 4)
                n[2] = round(max(0.05, n[2]), 4)
    return secs


def check(secs, orch_only=True):
    """Bar-to-bar moves of the median velocity; a move across a silent bar is fine."""
    meds = []
    for s in secs:
        span = int(-(-max(n[1] + n[2] for ns in s.parts.values() for n in ns) // 4))
        for b in range(span):
            vs = [n[3] for ch, ns in s.parts.items() if (ch in ORCH) == orch_only
                  for n in ns if b * 4 <= n[1] < b * 4 + 4]
            meds.append((s.name, b + 1, statistics.median(vs) if vs else None))
    out = []
    for a, b in zip(meds, meds[1:]):
        if a[2] and b[2]:
            out.append((abs(b[2] - a[2]), a, b))
    return sorted(out, reverse=True)


def main(argv):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, root)
    do = argv[1] if len(argv) > 1 else "plan"
    secs = compose()
    if do == "plan":
        total = 0
        for s in secs:
            end = max(n[1] + n[2] for ns in s.parts.values() for n in ns)
            bars = int(-(-end // 4))
            ov = [n[3] for ch, ns in s.parts.items() if ch in ORCH for n in ns]
            print("bars %3d-%3d  %-11s %4d notes  band vel %d-%d  %s" % (
                total + 1, total + bars, s.name, sum(len(v) for v in s.parts.values()),
                min(ov), max(ov), " | ".join(s.prog)))
            total += bars
        print("%d bars, %.2f minutes at %d BPM" % (total, total * 4 / TEMPO, TEMPO))
        for jump, a, b in check(secs)[:5]:
            print("  band median move %.1f: %s %d -> %s %d" % (jump, a[0], a[1], b[0], b[1]))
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
