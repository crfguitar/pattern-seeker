"""Cut itself on existing channels: the channel menu read as pixels, the buttons
found by their hints, and the engine driving both against a fake channel rack."""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_engine import SoundsFixture  # noqa: E402
from seeker import rack as rack_mod  # noqa: E402
from seeker.engine import Engine, SeekerError  # noqa: E402

PITCH, TOP_ROW = 22, 7                  # a menu row's height and the first one's top
SAMPLER = [2, 4, 3, 5, 1]               # FL 2026's channel menu, left column
PLUGIN = [2, 4, 2, 5, 1]


class Menu:
    """FL's channel menu, tinted like the channel: two columns with a border round
    each, text rows, a 1-pixel line between groups, and a check mark at the left of
    the rows that can be ticked: faint when off, solid when on."""

    def __init__(self, groups, cut_on, tint=(211, 183, 177)):
        self.bg, self.groups, self.cut_on = tint, groups, cut_on
        self.border = (46, 16, 10)
        self.sep = tuple(c - 33 for c in tint)
        self.width, self.rows, self.seps = 470, [], []
        y = TOP_ROW
        for g, n in enumerate(groups):
            for k in range(n):
                self.rows.append((y, y + 12, g, k))
                y += PITCH
            self.seps.append(y - 4)
            y += 9
        self.height = y
        self.col = 230                  # the line between the two columns

    def cut_row(self):
        g = 2
        k = self.groups[g] - 2
        return next(r for r in self.rows if r[2] == g and r[3] == k)

    def px(self, x, y):
        if x <= 1 or x >= self.width - 2 or y <= 1 or y >= self.height - 2 or x == self.col:
            return self.border
        if y in self.seps:
            return self.sep
        for y0, y1, g, k in self.rows:
            if y0 <= y <= y1:
                if 30 <= x <= 120 and (x + y) % 3 == 0:
                    return (20, 20, 20)                       # text
                mark = 6 <= x <= 14 and y0 + 3 <= y <= y0 + 8
                if mark and (y0, y1) == self.cut_row()[:2]:
                    return (25, 25, 25) if self.cut_on else tuple(c - 30 for c in self.bg)
                if mark and (g, k) == (0, 0):                     # Piano roll: faint
                    return tuple(c - 30 for c in self.bg)
        return self.bg


class FakeRackScreen:
    """FL's channel rack at 100%: name buttons 22 px tall every 30 px from y 40,
    between x 128 and 230; hovering one fills the hint bar with its name. The
    wheel scrolls it 3 rows a notch... in the fake, one row. A right click on a
    button opens its menu; clicking the Cut itself row toggles it."""

    RECT = (0, 0, 1600, 340)    # room for 10 rows
    scale = 1.0
    hwnd = 1

    def __init__(self, fl, plugins=()):
        self.fl, self.plugins = fl, set(plugins)
        self.cut = {}            # channel name -> ticked
        self.offset = 0          # rows scrolled
        self.at = (0, 0)
        self.open = None         # (box, channel name)
        self.clicks = 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def find(self):
        return True

    def forward(self):
        pass

    def rect(self):
        return self.RECT

    def button(self, x, y):
        if not 128 <= x <= 230:
            return None
        i, r = divmod(int(y) - 40, 30)
        if r > 22 or i < 0 or i >= 10:
            return None
        k = i + self.offset
        return self.fl.names[k] if k < len(self.fl.names) else None

    def move(self, x, y):
        self.at = (x, y)
        self.fl.hint = self.button(x, y) or "Step"

    def wheel(self, notches, shift=False):
        self.offset = max(0, min(len(self.fl.names) - 10, self.offset - notches))

    def rclick(self, x, y):
        name = self.button(x, y)
        if name:
            menu = Menu(PLUGIN if name in self.plugins else SAMPLER, self.cut.get(name, False))
            self.open = ((x, y, x + menu.width, y + menu.height), name, menu)

    def menu(self, wait=0.8):
        return self.open[0] if self.open else None

    def grab(self, box):
        menu = self.open[2]
        return menu.width, menu.height, menu.px

    def click(self, x, y):
        self.clicks += 1
        if not self.open:
            return
        box, name, menu = self.open
        y0, y1 = menu.cut_row()[:2]
        if box[0] + 2 < x < box[0] + menu.col and box[1] + y0 <= y <= box[1] + y1:
            self.cut[name] = not self.cut.get(name, False)
        self.open = None

    def key(self, vk):
        self.open = None


class MenuTest(unittest.TestCase):
    def read(self, menu):
        return rack_mod.read_menu(menu.width, menu.height, menu.px, 1.0)

    def test_the_cut_row_and_its_tick_on_both_layouts(self):
        for layout in (SAMPLER, PLUGIN):
            for on in (False, True):
                for tint in ((211, 183, 177), (190, 175, 205)):
                    menu = Menu(layout, on, tint)
                    parsed = self.read(menu)
                    self.assertEqual([len(g) for g in parsed[2]], layout)
                    x, y, ticked = rack_mod.cut_row(parsed)
                    y0, y1 = menu.cut_row()[:2]
                    self.assertTrue(y0 <= y <= y1)
                    self.assertEqual(ticked, on)

    def test_another_layout_is_never_clicked(self):
        with self.assertRaises(rack_mod.RackError):
            rack_mod.cut_row(self.read(Menu([2, 3, 3, 5, 1], False)))


class CutItselfTest(SoundsFixture):
    def setUp(self):
        super().setUp()
        self.rack.names[:] = ["Sampler", "Kick", "Snare", "Hat", "Open hat", "808", "Organ",
                              "Violas", "Piano", "Rain FX", "Glass FX", "Tape FX", "Bell FX",
                              "Thunder FX"]
        for i in (6, 7, 8, 12):
            self.rack.plugins[i] = {"name": "FLEX", "params": []}
        self.screen = FakeRackScreen(self.rack, plugins={"Organ", "Violas", "Piano", "Bell FX"})
        self.screen.cut["Kick"] = True                       # the user ticked it already
        self.engine._rack_screen = lambda: self.screen

    def test_every_sample_channel_cuts_itself_and_nothing_is_switched_off(self):
        out = self.engine.cut_itself()
        samples = ["Sampler", "Kick", "Snare", "Hat", "Open hat", "808", "Rain FX",
                   "Glass FX", "Tape FX", "Thunder FX"]
        self.assertEqual(out["already"], ["Kick"])
        self.assertEqual(sorted(out["set"]), sorted(set(samples) - {"Kick"}))
        self.assertEqual(out["skipped"], ["Organ", "Violas", "Piano", "Bell FX"])
        self.assertEqual(out["problems"], [])
        self.assertTrue(all(self.screen.cut[n] for n in samples))       # incl. scrolled to
        self.assertFalse(any(self.screen.cut.get(n) for n in out["skipped"]))
        # again: all already, nothing clicked
        clicks = self.screen.clicks
        again = self.engine.cut_itself()
        self.assertEqual((again["set"], self.screen.clicks), ([], clicks))

    def test_an_instrument_when_named_and_names_must_be_unique(self):
        out = self.engine.cut_itself(["Organ"])
        self.assertEqual(out["set"], ["Organ"])
        self.assertTrue(self.screen.cut["Organ"])
        self.rack.names[10] = "Rain FX"
        with self.assertRaises(SeekerError):
            self.engine.cut_itself()


if __name__ == "__main__":
    unittest.main()
