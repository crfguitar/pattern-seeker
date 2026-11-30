"""Corner Psalm - a soulful, gospel-tinged intro-style instrumental (the triumphant,
pained opener of a street-rap album: long storytelling verses, no hook), F minor,
70 BPM. Grand piano is the backbone; a choir, vibes, full strings and soaring
violins build it up over hard drums and a long 808.

    python examples/corner_psalm.py          # compose, print the plan and the checks
    python examples/corner_psalm.py build    # add the channels
    python examples/corner_psalm.py write    # write the patterns (lay them out with arrange)
    python examples/corner_psalm.py rewrite Violins   # new notes, playlist kept

Harmony, an 8-bar gospel cycle with the bass walking down:
  Dbmaj9 | C7#9 | Fm9 | Fm9/Eb | Bbm9 | Eb13 | Abmaj9 | G7b9 C7b9
Breakdown, the borrowed minor iv (the "pain" chord):
  Dbmaj9 | Dbm6 | Ab/C | Bbm9 C7b9
Outro: Dbmaj9 | Dbm6 | Fm9 (held)

Build: the intro is the piano alone, then choir and vibes; verse 1 adds the drums
and 808 (the choir creeps in halfway); the Lift brings strings and the full choir;
verse 2 keeps low strings; the breakdown drops the beat; verse 3 is everything,
violins on top. Drums and 808 rest the last two beats of each 8-bar phrase.

Sounds: LIFE OF PIERRE kick / clap / hat / triangle, Shoebill live Room Snare and
Open Hat, Cymatics SOLARIS "808 January" (C1 at note 60, so F1 = 65), FLEX
Austrian Grand Basic Hall, GM Vibraphone, Choir Aahs 2, Essential Strings.
Dynamics per the velocity rules the user signed off.

Form (bars): Intro 8 | Verse 1 16 | Lift 8 | Verse 2 16 | Breakdown 4 | Verse 3 16
             | Outro 8 = 76 bars, 4:21.
"""

import collections
import json
import os
import random
import statistics
import sys

TEMPO = 70
MIX = "soul"                      # the mix plan (engine.mix) this piece follows
SAMPLES = os.environ.get("PATTERN_SEEKER_SAMPLES", os.path.join(os.path.expanduser("~"), "Music", "Samples"))
LOP = os.path.join(SAMPLES, "LIFE OF PIERRE Drum Kit", "LIFE OF PIERRE Drum Kit (Producergrind)")
SHOE = os.path.join(SAMPLES, "Shoebill Kit", "OneWatt’s Shoebill Stork Drum Pack")
SOL = os.path.join(SAMPLES, "Cymatics-808&BassCollection(Solaris)", "Cymatics - 808 & Bass Collection (SOLARIS)")
HB = os.path.join(SAMPLES, "Hit-Boy", "Hit-Boy (Shows the Screen)")
GODS = os.path.join(SAMPLES, "Cymatics Trap Gods")

BAND = {
    "Kick": (LOP + r"\PG LOP - Kicks\PG LOP Kick 02.wav", "#C8553D", 0.82, 0.0),
    "Snare": (SHOE + r"\Room Snare.wav", "#E0A33A", 0.66, 0.0),
    "Clap": (LOP + r"\PG LOP - Snares\PG LOP Clap 01.wav", "#E8C15A", 0.42, 0.0),
    "Hat": (LOP + r"\PG LOP - Hihats\PG LOP Hihat - Classic.wav", "#D9CB5E", 0.40, -0.16),
    "Open hat": (SHOE + r"\Open Hat.wav", "#C9B85A", 0.30, -0.16),
    "Perc": (LOP + r"\PG LOP - Percs\PG LOP Perc - Nudy Triangle.wav", "#A8B05A", 0.26, 0.25),
    "808": (SOL + r"\Cymatics - 808 January (C).wav", "#7A4FA0", 0.50, 0.0),
    "Piano": ("FLEX/Austrian Grand Piano by UVI/Basic Hall", "#4F6FBF", 0.62, 0.0),
    "Vibes": ("FLEX/General Midi Library/Vibraphone", "#5FB8C8", 0.30, 0.25),
    "Choir": ("FLEX/General Midi Library/Choir Aahs 2", "#9F8FD0", 0.34, 0.0),
    "Strings": ("FLEX/Essential Strings/All Strings Sustain", "#3F9E6E", 0.40, 0.15),
    "Violins": ("FLEX/Essential Strings/Violins Sustain", "#5FA8E8", 0.40, -0.30),
    "Crash": (HB + r"\Crashes & Cymbals\MZ Crash [Batman].wav", "#8A8A8A", 0.28, 0.18),
    "Riser": (GODS + r"\FX\Cymatics - Reverse (Breath).wav", "#6A6A6A", 0.26, 0.0),
}
ORCH = {"Piano", "Vibes", "Choir", "Strings", "Violins"}
DRUMS = {"Kick", "Snare", "Clap", "Hat", "Open hat", "Perc"}
RISER_BEATS = 3.58 * TEMPO / 60

# ---- harmony: each bar is one chord or two (half a bar each) -----------------------------
CYCLE = ["Dbmaj9", "C7#9", "Fm9", "Fm9/Eb", "Bbm9", "Eb13", "Abmaj9", "G7b9 C7b9"]
BREAK = ["Dbmaj9", "Dbm6", "Ab/C", "Bbm9 C7b9"]
OUTRO = ["Dbmaj9", "Dbm6", "Fm9", "Fm9", "Dbmaj9", "Dbm6", "Fm9", "Fm9"]
# (left hand, right hand)
VOICE = {"Dbmaj9": ((37, 44), (60, 63, 65, 68)), "C7#9": ((36, 46), (64, 68, 70, 75)),
         "Fm9": ((41, 48), (63, 67, 68, 72)), "Fm9/Eb": ((39, 48), (65, 67, 68, 72)),
         "Bbm9": ((34, 41), (61, 65, 68, 72)), "Eb13": ((39, 49), (65, 67, 72)),
         "Abmaj9": ((32, 39), (60, 63, 67, 70)), "G7b9": ((31, 41), (59, 62, 65, 68)),
         "C7b9": ((36, 46), (61, 64, 67, 70)), "Dbm6": ((37, 44), (64, 68, 70, 73)),
         "Ab/C": ((36, 44), (63, 68, 72, 75))}
# the 808 plays C1 at note 60
ROOT808 = {"Dbmaj9": 61, "C7#9": 60, "Fm9": 65, "Fm9/Eb": 63, "Bbm9": 70, "Eb13": 63,
           "Abmaj9": 68, "G7b9": 67, "C7b9": 60, "Dbm6": 61, "Ab/C": 60}
# the violins' line over one cycle: (pitch, beat, length)
VIOLIN = [[(77, 0, 4)], [(76, 0, 4)], [(80, 0, 2), (79, 2, 2)], [(77, 0, 4)],
          [(77, 0, 2), (80, 2, 2)], [(79, 0, 4)], [(79, 0, 2), (75, 2, 2)], [(74, 0, 2), (76, 2, 2)]]

DYN = {"Intro": 58, "Verse 1": 64, "Lift": 74, "Verse 2": 68, "Breakdown": 70,
       "Verse 3": 80, "Outro": 68}
LEVEL = {"Intro": -6, "Verse 1": -2, "Lift": 3, "Verse 2": 0, "Breakdown": -4,
         "Verse 3": 5, "Outro": -6}


class Sec:
    def __init__(self, name, bars, color, prog):
        self.name, self.bars, self.color, self.prog = name, bars, color, prog
        self.parts = collections.defaultdict(list)

    def chords(self, bar):
        """[(chord, start beat in the bar, beats)] of a bar."""
        names = self.prog[bar % len(self.prog)].split(" ")
        size = 4.0 / len(names)
        return [(c, k * size, size) for k, c in enumerate(names)]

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


# ---- piano, vibes, choir, strings, violins --------------------------------------------------
def piano(s, rng, v, bars=None, start=0, rolled=False):
    """Gospel ballad comp: the left hand's root and fifth, the right hand on the beat
    and pushed into the half bar; rolled chords (spread a touch) in quiet places.
    A walk-up in the last beat of the cycle's 4th and 8th bars."""
    for i in range(start, bars or s.bars):
        for c, at, size in s.chords(i):
            t = i * 4 + at
            lh, rh = VOICE[c]
            s.add("Piano", lh[0], t, size - 0.1, v + 2)
            s.add("Piano", lh[1], t + (0.06 if rolled else 0), size - 0.15, v - 4)
            spread = 0.07 if rolled else 0.012
            hits = [(0, min(1.5, size - 0.1), 3)]
            if size == 4 and not rolled:
                hits += [(1.5, 0.45, -4), (2.0, 1.4, 0)]
            elif size == 4:
                hits += [(2.0, 1.9, -3)]
            for off, length, acc in hits:
                for k, p in enumerate(rh):
                    hit(s, rng, "Piano", t + off + k * spread, v + acc - (1 if k else 0), p, length)
        if i % 4 == 3 and not rolled and (bars or s.bars) - i > 1:
            c = s.chords(i)[-1][0]
            low = VOICE[c][1][0] - 12
            for k, step in enumerate((0, 2, 3, 5)):     # a little walk-up into the next bar
                hit(s, rng, "Piano", i * 4 + 3 + k * 0.25, v - 6 + k, low + step, 0.22)


def vibes(s, rng, v, bars=None, start=0):
    """A soft answer every other bar: the chord's top note, then a step below."""
    for i in range(start, bars or s.bars):
        if i % 2:
            continue
        top = VOICE[s.chords(i)[0][0]][1][-1] + 12
        hit(s, rng, "Vibes", i * 4 + 2.5, v - 2, top, 1.2)
        hit(s, rng, "Vibes", i * 4 + 3.5, v - 6, top - 2 if top % 12 not in (0, 5) else top - 1, 1.0)


def choir(s, v, bars=None, start=0):
    for i in range(start, bars or s.bars):
        for c, at, size in s.chords(i):
            for k, p in enumerate(VOICE[c][1][1:]):
                s.add("Choir", p, i * 4 + at, size - 0.05, v - 4 - k)


def strings(s, v, bars=None, start=0, low=False):
    """Held chords: low (the left hand's fifth and the right hand's bottom) in the
    verses, fuller in the lift and the climax."""
    for i in range(start, bars or s.bars):
        for c, at, size in s.chords(i):
            lh, rh = VOICE[c]
            notes = (lh[1] + 12, rh[0]) if low else (lh[1] + 12, rh[0], rh[2])
            for k, p in enumerate(notes):
                s.add("Strings", p, i * 4 + at, size - 0.05, v - 4 - k)


def violins(s, rng, v, bars=None, start=0):
    for i in range(start, bars or s.bars):
        for p, at, length in VIOLIN[i % 8]:
            hit(s, rng, "Violins", i * 4 + at, v + 4 + (2 if at == 0 else 0), p, length - 0.05)


# ---- drums --------------------------------------------------------------------------------
KICKS = [[0, 0.75, 2.5], [0, 1.75, 2.25], [0, 0.75, 2.5, 3.25], [0, 2.25, 2.75]]
ROLLS = [(3.5, 4.0, 0.125), (1.5, 2.0, 1 / 6.0), (3.0, 3.5, 0.125), (2.5, 3.0, 1 / 6.0)]


def drums(s, rng, busy, clap, open_hats, perc, bars=None, start=0):
    kicks_at = []
    for i in range(start, bars or s.bars):
        t = i * 4
        for k in KICKS[i % 4]:
            kicks_at.append(t + k)
            hit(s, rng, "Kick", t + k, 96 if k == 0 else 86)
        for b in (1, 3):
            hit(s, rng, "Snare", t + b, 94)
            if clap:
                hit(s, rng, "Clap", t + b + 0.01, 78)
        step = 0.25 if busy else 0.5
        roll = rng.choice(ROLLS) if busy and i % 2 == 1 else None
        k = 0.0
        while k < 4 - 1e-6:
            if roll and roll[0] <= k < roll[1]:
                k += step
                continue
            on, half = k == int(k), (k * 2) == int(k * 2)
            hit(s, rng, "Hat", t + k + (0.015 if not half else 0), 74 if on else 64 if half else 55,
                length=0.07)
            k += step
        if roll:
            n = int(round((roll[1] - roll[0]) / roll[2]))
            for r in range(n):
                hit(s, rng, "Hat", t + roll[0] + r * roll[2], 57 + int(14 * r / max(1, n - 1)),
                    length=0.05)
        if open_hats and i % 2 == 1:
            hit(s, rng, "Open hat", t + 3.5, 68, length=0.45)
        if perc:
            hit(s, rng, "Perc", t + 3.5, 62, length=0.4)
    return kicks_at


def bass808(s, kicks_at, bars=None, start=0):
    end = (bars or s.bars) * 4

    def root(t):
        bar = int(t // 4)
        c = [c for c, at, size in s.chords(bar) if at <= t - bar * 4 + 1e-6][-1]
        return ROOT808[c]
    kicks = sorted(set(round(k, 4) for k in kicks_at if start * 4 <= k < end))
    if not kicks:
        return
    changes = [b * 4 + at for b in range(start, bars or s.bars) for c, at, size in s.chords(b)
               if b * 4 + at > kicks[0] and root(b * 4 + at) != root(b * 4 + at - 0.01)]
    starts = sorted(set(kicks) | set(changes))
    for j, t in enumerate(starts):
        nxt = starts[j + 1] if j + 1 < len(starts) else end
        s.add("808", root(t), t, max(0.25, nxt - t - 0.04), 92 if t % 4 == 0 else 84)


def snare_roll(s, rng, t):
    for r in range(4):
        hit(s, rng, "Snare", t + r * 0.25, 62 + 4 * r)
    for r in range(8):
        hit(s, rng, "Snare", t + 1 + r * 0.125, 70 + int(24 * r / 7))


def phrase_drops(s, rng, roll_last, start=0):
    for p in range(start + 8, s.bars + 1, 8):
        t0 = p * 4 - 2
        s.drop(t0, p * 4, DRUMS | {"808"})
        if p == s.bars and roll_last:
            snare_roll(s, rng, t0)


def crash(s, rng, at):
    hit(s, rng, "Crash", at, 82, length=5)


def riser(s, end):
    s.add("Riser", 60, round(end - RISER_BEATS, 4), round(RISER_BEATS, 4), 78)


# ---- sections -----------------------------------------------------------------------------
def intro(rng):
    s = Sec("Intro", 8, "#3F4F6F", CYCLE)
    v = DYN["Intro"]
    piano(s, rng, v, bars=4, rolled=True)
    piano(s, rng, v + 2, start=4, rolled=True)
    choir(s, v - 2, start=4)
    vibes(s, rng, v, start=4)
    s.drop(30, 32, ORCH)
    riser(s, 32)
    return s


def verse(name, rng, n):
    s = Sec(name, 16, "#3F5F4F" if n != 3 else "#6F4F3F", CYCLE)
    v = DYN[name]
    piano(s, rng, v - (2 if n < 3 else 0))
    if n == 1:
        choir(s, v - 6, start=8)                 # it creeps in halfway
    if n == 2:
        strings(s, v - 2, low=True)
        choir(s, v - 6)
    if n == 3:
        strings(s, v)
        choir(s, v - 2)
        violins(s, rng, v - 2)
        vibes(s, rng, v - 4)
    kicks = drums(s, rng, busy=n > 1, clap=n > 1, open_hats=n == 3, perc=n == 3)
    bass808(s, kicks)
    crash(s, rng, 0)
    phrase_drops(s, rng, roll_last=n != 3)
    if n == 1:
        riser(s, 64)
    return s


def lift(rng):
    """The hookless lift: strings and the full choir come in, the hats double, and
    the vibes answer; the rapper keeps going over it."""
    s = Sec("Lift", 8, "#8F5F3F", CYCLE)
    v = DYN["Lift"]
    piano(s, rng, v)
    strings(s, v)
    choir(s, v)
    vibes(s, rng, v - 2)
    kicks = drums(s, rng, busy=True, clap=True, open_hats=True, perc=True)
    bass808(s, kicks)
    crash(s, rng, 0)
    phrase_drops(s, rng, roll_last=True)
    return s


def breakdown(rng):
    """The beat drops out over the minor iv; a snare roll brings the climax in."""
    s = Sec("Breakdown", 4, "#5F3F6F", BREAK)
    v = DYN["Breakdown"]
    piano(s, rng, v, rolled=True)
    choir(s, v)
    strings(s, v - 2)
    s.add("808", ROOT808["Dbmaj9"], 0, 7.9, 82)
    snare_roll(s, rng, 14)
    riser(s, 16)
    return s


def outro(rng):
    s = Sec("Outro", 8, "#3F4F6F", OUTRO)
    v = DYN["Outro"]
    piano(s, rng, v, rolled=True, bars=7)
    choir(s, v - 2, bars=7)
    strings(s, v - 4, bars=4)
    for k, p in enumerate(VOICE["Fm9"][0] + VOICE["Fm9"][1]):
        s.add("Piano", p, 28 + k * 0.08, 4 - k * 0.08, v - 4)
    s.add("808", ROOT808["Fm9"], 0, 7.9, 84)
    kicks = drums(s, rng, busy=False, clap=False, open_hats=False, perc=False, bars=2)
    crash(s, rng, 0)
    return s


def compose(seed=70):
    rng = random.Random(seed)
    secs = [intro(rng), verse("Verse 1", rng, 1), lift(rng), verse("Verse 2", rng, 2),
            breakdown(rng), verse("Verse 3", rng, 3), outro(rng)]
    for i, s in enumerate(secs):
        end = s.bars * 4
        level = LEVEL[s.name]
        nxt = LEVEL[secs[i + 1].name] if i + 1 < len(secs) else level
        dyn = DYN[s.name]
        ndyn = DYN[secs[i + 1].name] if i + 1 < len(secs) else dyn
        for ch, notes in s.parts.items():
            for n in notes:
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
            print("bars %3d-%3d  %-9s %4d notes  keys %d-%d  drums %d-%d  %s" % (
                bar, bar + s.bars - 1, s.name, sum(len(v) for v in s.parts.values()),
                min(ov), max(ov), min(dv), max(dv), " | ".join(s.prog[:8])))
            bar += s.bars
        print("%d bars, %.2f minutes at %d BPM" % (bar - 1, (bar - 1) * 4 / TEMPO, TEMPO))
        for jump, a, b in check(secs)[:4]:
            print("  keys median move %.1f: %s %d -> %s %d" % (jump, a[0], a[1], b[0], b[1]))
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
                    elif sec.parts.get(ch):
                        bad = engine.write_part(ch, sec.parts[ch])["problems"]
                        print("pattern %d %s %s %s" % (first + n, sec.name, ch, bad or "ok"), flush=True)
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
