"""The hand-written pieces the window's Pieces tab makes, and the window's words for
the Mix tab's results.

    python -m unittest discover tests
"""

import os
import sys
import tempfile
import textwrap
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from seeker import pieces  # noqa: E402
from seeker.engine import SeekerError  # noqa: E402
from test_window import window  # noqa: E402

PIECE = '''\
"""Tide - a test piece. E-flat major, 72 BPM.

More words that aren't the summary.
"""
import collections

TEMPO = 72
MIX = "soul"
PACK = r"C:\\Kit"
BAND = {"Kick": (r"\\Kicks\\k.wav", "#C8553D", 0.8, 0.0),
        "Flute": ("FLEX/Core Winds/WND Flutes Sustain", "#8FC8D8", 0.4, 0.1)}


class Sec:
    def __init__(self, name, bars):
        self.name, self.bars, self.color = name, bars, "#4A6A8A"
        self.parts = collections.defaultdict(list)


def compose():
    a, b, c = Sec("Shore", 4), Sec("Stop", 8), Sec("Out", 2)
    a.parts["Kick"] += [[60, 0, 1, 90], [60, 15, 1, 90]]
    b.parts["Flute"].append([72, 0, 27.5, 80])     # stops after 7 bars of 8, on purpose
    b.parts["Kick"] = []                           # an empty part isn't written
    c.parts["Flute"].append([75, 0, 8, 70])
    return [a, b, c]
'''


class FakeEngine:
    """write_song and arrange as the real engine answers them, without FL."""

    def __init__(self, rack=("Sampler",)):
        self.names = list(rack)
        self.added, self.calls, self.end = [], [], 0

    def status(self):
        return {"channels": [{"index": i, "name": n} for i, n in enumerate(self.names)]}

    def add_channel(self, sound, name, color, volume, pan):
        if sound.endswith("missing.wav"):
            raise SeekerError("No such sound")
        self.names.append(name)
        self.added.append((name, sound))
        return {"channel": len(self.names) - 1, "insert": len(self.names) - 1, "warnings": []}

    def write_song(self, sections, tempo=None, arrange=True):
        self.tempo = tempo
        self.written = sections
        return {"sections": [{"section": s["name"], "pattern": n + 2, "beats": max(
            n[1] + n[2] for notes in s["parts"].values() for n in notes)}
            for n, s in enumerate(sections)], "problems": []}

    def arrange(self, sections, track=1, start_bar=None):
        bar = start_bar or self.end + 1
        self.calls.append(([s["pattern"] for s in sections], track, start_bar))
        lengths = {2: 4, 3: 7, 4: 2}
        self.end = bar - 1 + sum(lengths[s["pattern"]] for s in sections)
        return {"startBar": bar, "warnings": []}


class Pieces(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        with open(os.path.join(self.dir, "tide.py"), "w", encoding="utf-8") as f:
            f.write(PIECE)
        with open(os.path.join(self.dir, "helper.py"), "w", encoding="utf-8") as f:
            f.write('"""Not a piece."""\nTEMPO = 1\n')
        with open(os.path.join(self.dir, "broken.py"), "w", encoding="utf-8") as f:
            f.write("def compose(:\n")
        self.mod = pieces.load(os.path.join(self.dir, "tide.py"))

    def test_only_scripts_with_compose_band_and_tempo_are_pieces(self):
        found = pieces.find(self.dir)
        self.assertEqual([p["file"] for p in found], ["tide.py"])
        self.assertEqual(found[0]["name"], "Tide")
        self.assertEqual(found[0]["mix"], "soul")
        self.assertEqual(found[0]["summary"], "Tide - a test piece. E-flat major, 72 BPM.")

    def test_the_examples_folder_has_the_album(self):
        names = {p["name"] for p in pieces.find()}
        self.assertTrue({"Ground", "Stretto", "Rubato", "Toccata", "Siciliana"} <= names)
        self.assertNotIn("Divertimento in B-flat", names)     # a different shape: its script

    def test_sounds_relative_to_a_pack_are_joined_to_it(self):
        chans = dict((n, s) for n, s, _, _, _ in pieces.channels(self.mod))
        self.assertEqual(chans["Kick"], r"C:\Kit\Kicks\k.wav")
        self.assertEqual(chans["Flute"], "FLEX/Core Winds/WND Flutes Sustain")

    def test_build_adds_only_what_the_rack_lacks(self):
        engine = FakeEngine(["Sampler", "Kick"])
        done = pieces.build(engine, self.mod)
        self.assertEqual([a["name"] for a in done["added"]], ["Flute"])
        self.assertEqual(done["kept"], ["Kick"])
        self.assertEqual(pieces.build(engine, self.mod)["added"], [])

    def test_a_sound_that_fails_is_reported_and_the_rest_still_built(self):
        self.mod.BAND["Kick"] = (r"\Kicks\missing.wav",) + self.mod.BAND["Kick"][1:]
        done = pieces.build(FakeEngine(), self.mod)
        self.assertEqual([a["name"] for a in done["added"]], ["Flute"])
        self.assertIn("Kick: No such sound", done["problems"])

    def test_a_section_that_stops_early_keeps_its_slot(self):
        engine = FakeEngine()
        done = pieces.write(engine, self.mod, track=2, start_bar=1)
        self.assertEqual(engine.tempo, 72)
        self.assertNotIn("Kick", engine.written[1]["parts"])
        # Shore (4) and Stop (7 of 8 bars) go in one run; Out gets its own start bar
        self.assertEqual(engine.calls, [([2, 3], 2, 1), ([4], 2, 13)])
        self.assertEqual([(r["section"], r["bar"], r["bars"]) for r in done["sections"]],
                         [("Shore", 1, 4), ("Stop", 5, 8), ("Out", 13, 2)])

    def test_runs_break_after_a_short_pattern(self):
        self.assertEqual(pieces.runs([(2, 4, 4), (3, 8, 7), (4, 2, 2), (5, 8, 8)]),
                         [[(2, 4, 4), (3, 8, 7)], [(4, 2, 2), (5, 8, 8)]])

    def test_a_script_that_is_not_a_piece_says_so(self):
        with self.assertRaisesRegex(SeekerError, "isn't a piece"):
            pieces.load(os.path.join(self.dir, "helper.py"))
        with self.assertRaisesRegex(SeekerError, "doesn't load"):
            pieces.load(os.path.join(self.dir, "broken.py"))


class MixText(unittest.TestCase):
    def test_a_dry_run_lists_the_plan(self):
        w = window()
        text = w.mix_text({"genre": "Trap", "plan": {
            "inserts": {"Kick": ["CFilteR-01", "Fruity Soft Clipper"]},
            "buses": {"Hall": {"effect": "Fruity Reeverb 2", "sends": {"Piano": 0.3}}},
            "sidechain": ["808 ducks under Kick (light)"], "drumBus": ["Kick", "Snare"],
            "master": ["CFilteR-01", "Fruity Limiter"]}})
        self.assertIn("dry run", text)
        self.assertIn("Kick:  CFilteR-01, Fruity Soft Clipper", text)
        self.assertIn("Hall bus (Fruity Reeverb 2):  Piano 0.30", text)
        self.assertIn("Drum bus:  Kick, Snare", text)

    def test_a_mix_folds_the_repeats_and_reports_the_drum_bus(self):
        w = window()
        text = w.mix_text({"genre": "Soul", "problems": ["Harp: no CFilteR-01"], "done": [
            "CFilteR-01 on Kick", "CFilteR-01 on Snare", "EQ", "EQ on Harp", "CF-76 on Kick",
            "drum bus"], "drumBus": {"bus": 18, "glue": [{"reduction": 1.2}, {"reduction": 2.8}],
                                     "makeup": 9.3, "before": {"average": -15.7},
                                     "after": {"average": -12.5}, "limiting": 3.3}})
        self.assertIn("Soul mix: 6 steps.", text)
        self.assertIn("CFilteR-01 added on 2 inserts.", text)
        self.assertIn("EQ by kind on: Harp", text)
        self.assertIn("CF-76 on Kick", text)
        self.assertIn("Drum bus on insert 18:  glue 2.8 dB, makeup 9.3 dB,  drums -15.7 -> "
                      "-12.5 dB average,  limiting 3.3 dB", text)
        self.assertIn("Harp: no CFilteR-01", text)

    def test_cut_itself_and_a_piece(self):
        w = window()
        self.assertIn("Cut itself ticked:  Kick, Snare", w.cut_text(
            {"set": ["Kick", "Snare"], "already": [], "skipped": ["Piano"], "problems": []}))
        text = w.piece_text({"name": "Tide", "tempo": 72, "built": {
            "added": [{"name": "Flute", "insert": 2, "warnings": []}], "kept": ["Kick"],
            "problems": []}, "written": {"track": 1, "problems": [], "warnings": [],
                                         "sections": [{"section": "Shore", "bar": 1, "bars": 4,
                                                       "pattern": 2}]}})
        self.assertIn("Tide  ·  72 BPM", text)
        self.assertIn("Added 1 channels: Flute (insert 2)", text)
        self.assertIn("Shore  bars 1-4  ·  Pattern 2", text)


if __name__ == "__main__":
    unittest.main()
