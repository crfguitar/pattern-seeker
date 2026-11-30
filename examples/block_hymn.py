"""Block Hymn - a soul-chopped East Coast street instrumental (the gritty side of the
Philly sound), F# minor, 76 BPM, with room for a rapper. Where Walkout is cinematic
orchestral trap, this one is warm and dusty: Rhodes, organ, a muted soul guitar,
trumpet stabs and a choir over hard drums and a long 808.

    python examples/block_hymn.py          # compose, print the plan and the checks
    python examples/block_hymn.py build    # add the channels
    python examples/block_hymn.py write    # write the patterns (lay them out with arrange)
    python examples/block_hymn.py rewrite Horns Choir   # new notes, playlist kept

Harmony:
  Verse   F#m9 | Gmaj7/F# | F#m9 | C#7b9   the 808 holds F# under the flat-II (the
                                            Phrygian grit), then drops to the V
  Hook    Dmaj9 | E6 | F#m9 | C#7          VI - VII - i - V: the lift
  Bridge  Bm9 | C#7 | Dmaj7 | C#7b9        the beat switch: hats double, horns hit
                                            every chord, left hanging on the V

Verses are drums, 808 and Rhodes (the guitar comes in sparsely in verse 2), so the
midrange is the rapper's. Hooks add organ, horns, choir, clap and open hats. The
drums and 808 drop out for the last two beats of each 8-bar phrase.

Drums from the Hit-Boy pack; the 808 is "808 Just Blaze Long", measured A1 (55 Hz)
at note 60, so F#1 is note 57. Dynamics per the velocity rules the user signed off.

Form (bars): Intro 4 | Hook 1 8 | Verse 1 16 | Hook 2 8 | Verse 2 16 | Bridge 8
             | Hook 3 8 | Outro 4 = 72 bars, 3:47.
"""

import collections
import json
import os
import random
import statistics
import sys

TEMPO = 76
MIX = "boom bap"                      # the mix plan (engine.mix) this piece follows
SAMPLES = os.environ.get("PATTERN_SEEKER_SAMPLES", os.path.join(os.path.expanduser("~"), "Music", "Samples"))
HB = os.path.join(SAMPLES, "Hit-Boy", "Hit-Boy (Shows the Screen)")
GODS = os.path.join(SAMPLES, "Cymatics Trap Gods")

# channel: (sound, colour, volume, pan). Hats left, open + closed together.
BAND = {
    "Kick": (HB + r"\Kicks\Just Blaze Kick.WAV", "#C8553D", 0.82, 0.0),
    "Snare": (HB + r"\Snares\Butta Snare.wav", "#E0A33A", 0.66, 0.0),
    "Clap": (HB + r"\Claps\Clap [HitBoy].wav", "#E8C15A", 0.45, 0.0),
    "Hat": (HB + r"\Closed Hats\ClosedHH Butta 1.wav", "#D9CB5E", 0.40, -0.18),
    "Open hat": (HB + r"\Open Hats\OpenHH Butta 2.wav", "#C9B85A", 0.30, -0.18),
    "Perc": (HB + r"\Percs\just blaze DRY_SNAP.WAV", "#A8B05A", 0.32, 0.22),
    "808": (HB + r"\808s\808 Just Blaze Long.wav", "#7A4FA0", 0.52, 0.0),
    "Rhodes": ("FLEX/Essential Pianos/Rhodes MK1", "#4F8FBF", 0.60, -0.05),
    "Organ": ("FLEX/General Midi Library/Organ 1", "#9F6F3F", 0.30, 0.12),
    "Guitar": ("FLEX/Core Guitars/GTR Electric Bright Mute", "#5FB889", 0.36, 0.30),
    "Horns": ("FLEX/Essential Winds/Trumpets Staccato", "#E0B040", 0.42, -0.12),
    "Choir": ("FLEX/Chill-Lo-Fi/Magnetic Choir", "#9F8FD0", 0.34, 0.0),
    "Crash": (HB + r"\Crashes & Cymbals\MZ Crash [Oz].wav", "#8A8A8A", 0.30, 0.18),
    "Riser": (GODS + r"\FX\Cymatics - Reverse (Breath).wav", "#6A6A6A", 0.28, 0.0),
}
ORCH = {"Rhodes", "Organ", "Guitar", "Horns", "Choir"}
DRUMS = {"Kick", "Snare", "Clap", "Hat", "Open hat", "Perc"}
RISER_BEATS = 3.58 * TEMPO / 60

# ---- harmony ------------------------------------------------------------------------------
VERSE = ["F#m9", "Gmaj7/F#", "F#m9", "C#7b9"]
HOOK = ["Dmaj9", "E6", "F#m9", "C#7"]
BRIDGE = ["Bm9", "C#7", "Dmaj7", "C#7b9"]
RHODES = {"F#m9": (54, 57, 61, 64, 68), "Gmaj7/F#": (54, 59, 62, 67), "C#7b9": (49, 59, 62, 65, 68),
          "Dmaj9": (50, 57, 61, 64, 66), "E6": (52, 56, 59, 61, 64), "C#7": (49, 59, 65, 68),
          "Bm9": (47, 57, 61, 62, 66), "Dmaj7": (50, 57, 61, 66)}
ORGAN = {"F#m9": (61, 64, 69), "Gmaj7/F#": (62, 66, 71), "C#7b9": (62, 65, 71),
         "Dmaj9": (61, 66, 69), "E6": (61, 64, 68), "C#7": (59, 65, 68), "Bm9": (61, 62, 66),
         "Dmaj7": (61, 66, 69)}
HORNS = {"F#m9": (64, 69, 73), "Gmaj7/F#": (66, 71, 74), "C#7b9": (65, 71, 74),
         "Dmaj9": (66, 69, 73), "E6": (64, 68, 73), "C#7": (65, 68, 71), "Bm9": (66, 69, 74),
         "Dmaj7": (66, 69, 73)}
# the 808 sounds A1 at note 60: F#1 = 57, G1 = 58, C#2 = 64, D1 = 53, E1 = 55, B1 = 62
ROOT808 = {"F#m9": 57, "Gmaj7/F#": 57, "C#7b9": 64, "Dmaj9": 53, "E6": 55, "C#7": 64,
           "Bm9": 62, "Dmaj7": 53}
# the muted guitar's one-bar riff per chord: (16th step, pitch)
RIFF = {"F#m9": [(0, 66), (3, 64), (6, 61), (8, 64), (10, 66), (14, 69)],
        "Gmaj7/F#": [(0, 67), (3, 66), (6, 62), (8, 66), (10, 67), (14, 71)],
        "C#7b9": [(0, 65), (3, 62), (6, 59), (8, 62), (10, 65), (14, 68)],
        "Dmaj9": [(0, 66), (3, 64), (6, 61), (8, 64), (10, 66), (14, 69)],
        "E6": [(0, 68), (3, 66), (6, 64), (8, 61), (10, 64), (14, 68)],
        "C#7": [(0, 65), (3, 64), (6, 59), (8, 61), (10, 65), (14, 68)],
        "Bm9": [(0, 66), (3, 62), (6, 61), (8, 62), (10, 66), (14, 69)],
        "Dmaj7": [(0, 66), (3, 61), (6, 57), (8, 61), (10, 66), (14, 69)]}

DYN = {"Intro": 60, "Hook 1": 76, "Verse 1": 66, "Hook 2": 78, "Verse 2": 68,
       "Bridge": 72, "Hook 3": 80, "Outro": 66}
LEVEL = {"Intro": -6, "Hook 1": 3, "Verse 1": -2, "Hook 2": 4, "Verse 2": -1,
         "Bridge": 0, "Hook 3": 5, "Outro": -6}


class Sec:
    def __init__(self, name, bars, color, prog):
        self.name, self.bars, self.color, self.prog = name, bars, color, prog
        self.parts = collections.defaultdict(list)

    def chord(self, bar):
        return self.prog[bar % len(self.prog)]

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


# ---- keys, organ, guitar, horns, choir ----------------------------------------------------
COMP = [(0, 1.4, 4), (1.75, 0.5, -2), (2.5, 1.4, 1)]           # the Rhodes' soul comp
COMP_PUSH = [(0, 0.9, 4), (1.0, 0.4, -3), (1.75, 0.6, -1), (2.5, 0.9, 1), (3.5, 0.45, -2)]


def rhodes(s, rng, v, bars=None, start=0, push=False):
    for i in range(start, bars or s.bars):
        notes = RHODES[s.chord(i)]
        for at, length, acc in (COMP_PUSH if push else COMP):
            for k, p in enumerate(notes):
                hit(s, rng, "Rhodes", i * 4 + at + k * 0.008, v + acc - (2 if k == 0 else 0), p,
                    length)


def organ(s, v, bars=None, start=0):
    for i in range(start, bars or s.bars):
        for k, p in enumerate(ORGAN[s.chord(i)]):
            s.add("Organ", p, i * 4, 3.95, v - 12 - k)      # 8 under the first take: it stuck out


def guitar(s, rng, v, bars=None, start=0, every=1):
    for i in range(start, bars or s.bars):
        if i % every:
            continue
        for step, p in RIFF[s.chord(i)]:
            hit(s, rng, "Guitar", i * 4 + step / 4.0, v - 2 + (4 if step in (0, 8) else 0), p, 0.22)


def horns(s, rng, v, bars=None, start=0, all_chords=False):
    """Stabs on the 1 of each bar; the cycle's last bar adds a pickup on the and of
    3 and 4 into the next."""
    for i in range(start, bars or s.bars):
        c = s.chord(i)
        spots = [0] if not all_chords else [0, 1.5, 2.5]
        if i % 4 == 3:
            spots += [3.0, 3.5]
        for at in spots:
            for k, p in enumerate(HORNS[c]):
                hit(s, rng, "Horns", i * 4 + at, v + (4 if at == 0 else 0) - k, p, 0.3)


def choir(s, v, bars=None, start=0):
    for i in range(start, bars or s.bars):
        for k, p in enumerate(ORGAN[s.chord(i)]):
            s.add("Choir", p, i * 4, 3.95, v - 4 - k)


# ---- drums --------------------------------------------------------------------------------
HOOK_KICKS = [[0, 0.75, 2.5], [0, 1.75, 2.5, 3.25], [0, 0.75, 2.25, 2.75], [0, 2.5, 3.5]]
VERSE_KICKS = [[0, 2.5], [0, 0.75, 2.5], [0, 1.75, 2.5], [0, 2.25, 3.25]]
ROLLS = [(3.5, 4.0, 0.125), (1.5, 2.0, 1 / 6.0), (3.0, 3.5, 0.125)]


def drums(s, rng, kicks, busy, clap, open_hats, perc, bars=None, start=0, double=False):
    kicks_at = []
    for i in range(start, bars or s.bars):
        t = i * 4
        for k in kicks[i % 4]:
            kicks_at.append(t + k)
            hit(s, rng, "Kick", t + k, 96 if k == 0 else 88)
        for b in (1, 3):                                     # backbeat on 2 and 4
            hit(s, rng, "Snare", t + b, 94)
            if clap:
                hit(s, rng, "Clap", t + b + 0.012, 80)
        step = 0.125 if double else (0.25 if busy else 0.5)
        roll = rng.choice(ROLLS) if (i % 2 == 1 and busy) else None
        k = 0.0
        while k < 4 - 1e-6:
            if roll and roll[0] <= k < roll[1]:
                k += step
                continue
            on = k == int(k)
            half = (k * 2) == int(k * 2)
            hit(s, rng, "Hat", t + k + (0.02 if not half else 0), 74 if on else 64 if half else 56,
                length=0.07)
            k += step
        if roll:
            n = int(round((roll[1] - roll[0]) / roll[2]))
            for r in range(n):
                hit(s, rng, "Hat", t + roll[0] + r * roll[2], 58 + int(14 * r / max(1, n - 1)),
                    length=0.05)
        if open_hats and i % 2 == 1:
            hit(s, rng, "Open hat", t + 3.5, 70, length=0.45)
        if perc:
            hit(s, rng, "Perc", t + 2.75, 66)
            if i % 4 == 3:
                hit(s, rng, "Perc", t + 3.75, 60)
    return kicks_at


def bass808(s, kicks_at, bars=None, start=0):
    end = (bars or s.bars) * 4
    kicks = sorted(set(round(k, 4) for k in kicks_at if start * 4 <= k < end))
    if not kicks:
        return
    changes = [b * 4 for b in range(start, bars or s.bars)
               if b * 4 > kicks[0] and ROOT808[s.chord(b)] != ROOT808[s.chord(b - 1)]]
    starts = sorted(set(kicks) | set(changes))
    for j, t in enumerate(starts):
        nxt = starts[j + 1] if j + 1 < len(starts) else end
        s.add("808", ROOT808[s.chord(int(t // 4))], t, max(0.25, nxt - t - 0.04),
              92 if t % 4 == 0 else 84)


def snare_roll(s, rng, t):
    for r in range(4):
        hit(s, rng, "Snare", t + r * 0.25, 62 + 4 * r)
    for r in range(8):
        hit(s, rng, "Snare", t + 1 + r * 0.125, 70 + int(24 * r / 7))


def phrase_drops(s, rng, roll_last):
    for p in range(8, s.bars + 1, 8):
        t0 = p * 4 - 2
        s.drop(t0, p * 4, DRUMS | {"808"})
        if p == s.bars and roll_last:
            snare_roll(s, rng, t0)


def crash(s, rng, at):
    hit(s, rng, "Crash", at, 84, length=5)


def riser(s, end):
    s.add("Riser", 60, round(end - RISER_BEATS, 4), round(RISER_BEATS, 4), 80)


# ---- sections -----------------------------------------------------------------------------
def intro(rng):
    """The Rhodes alone over the verse changes, the organ swelling in under the last
    two bars, then everything stops for two beats while the riser lands."""
    s = Sec("Intro", 4, "#3F4F6F", VERSE)
    v = DYN["Intro"]
    rhodes(s, rng, v)
    for i in (2, 3):
        organ(s, v - 4 + 3 * (i - 2), bars=i + 1, start=i)
    s.drop(14, 16, ORCH)
    riser(s, 16)
    return s


def hook(name, rng, last=False):
    s = Sec(name, 8, "#8F5F3F", HOOK)
    v = DYN[name]
    rhodes(s, rng, v, push=True)
    organ(s, v)
    choir(s, v - 2)
    horns(s, rng, v + 2)
    guitar(s, rng, v - 4)
    kicks = drums(s, rng, HOOK_KICKS, busy=True, clap=True, open_hats=True, perc=True)
    bass808(s, kicks)
    crash(s, rng, 0)
    phrase_drops(s, rng, roll_last=not last)
    if last:
        s.drop(30, 32, ORCH - {"Rhodes"})
    return s


def verse(name, rng, second):
    s = Sec(name, 16, "#3F5F4F", VERSE)
    v = DYN[name]
    rhodes(s, rng, v - 2)
    if second:
        guitar(s, rng, v - 6, every=2)
    kicks = drums(s, rng, VERSE_KICKS, busy=second, clap=False, open_hats=False, perc=True)
    bass808(s, kicks)
    crash(s, rng, 0)
    phrase_drops(s, rng, roll_last=True)
    riser(s, 64)
    return s


def bridge(rng):
    """The beat switch: two bars of Rhodes and choir alone, then the drums come back
    with 32nd hats and the horns hit every chord, hanging on the V."""
    s = Sec("Bridge", 8, "#6F3F5F", BRIDGE)
    v = DYN["Bridge"]
    rhodes(s, rng, v - 4, bars=2)
    rhodes(s, rng, v, start=2, push=True)
    choir(s, v)
    organ(s, v - 2, start=2)
    horns(s, rng, v, start=2, all_chords=True)
    kicks = drums(s, rng, HOOK_KICKS, busy=True, clap=True, open_hats=True, perc=False,
                  start=2, double=True)
    bass808(s, kicks, start=2)
    crash(s, rng, 8)
    s.drop(30, 32, DRUMS | {"808"})
    riser(s, 32)
    return s


def outro(rng):
    s = Sec("Outro", 4, "#3F4F6F", VERSE)
    v = DYN["Outro"]
    rhodes(s, rng, v, bars=3)
    organ(s, v - 4, bars=3)
    for k, p in enumerate(RHODES["F#m9"]):
        s.add("Rhodes", p, 12, 4, v - 4 - k)
    s.add("808", ROOT808["F#m9"], 12, 3.9, 80)
    crash(s, rng, 0)
    return s


def compose(seed=76):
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
            print("bars %3d-%3d  %-8s %4d notes  keys %d-%d  drums %d-%d  %s" % (
                bar, bar + s.bars - 1, s.name, sum(len(v) for v in s.parts.values()),
                min(ov), max(ov), min(dv), max(dv), " | ".join(s.prog)))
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
