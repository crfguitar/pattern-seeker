"""Effects: reading FL's plugin menu, clicking an effect into a mixer slot, FX buses."""

import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from seeker import fxmenu  # noqa: E402
from seeker import engine as engine_mod  # noqa: E402
from seeker.engine import SeekerError  # noqa: E402
from test_engine import SoundsFixture, fake_cfilter  # noqa: E402

ROWS = ([("item", n) for n in fxmenu.FIXED]
        + [("item", n) for n in ("ATTRACTOR", "CF-2A", "CF-76", "CFilteR-01", "Fruity Delay 3",
                                        "Fullerton Bus Compressor")]
        + [("header", "Delay reverb")]
        + [("item", n) for n in ("Fruity Delay 3", "Fruity Reeverb 2", "LuxeVerb")]
        + [("header", "Distortion")]
        + [("item", n) for n in ("Fruity Fast Dist", "Fruity Soft Clipper", "Hardcore")]
        + [("header", "Dynamics")]
        + [("item", n) for n in ("Fruity Compressor", "Fruity Limiter", "Maximus")])

TEXT = (30, 40, 45)
LIT = (70, 80, 90)          # FL draws the row under the mouse dark, its text light


class Menu:
    """FL's plugin menu as pixels: columns of rows 22 px high, grey headings 19 px,
    a 1 px separator under the two fixed rows, a dark line round each column."""

    ROW, HEAD, COL = 22, 19, 160

    def __init__(self, rows, per_column=7, lit=None, scale=1.0):
        s = scale
        self.row, self.head, self.col = int(self.ROW * s), int(self.HEAD * s), int(self.COL * s)
        self.where = []             # (x0, y0, y1) of each row, in order
        self.height = int(per_column * self.row + 6 * s)
        n_cols = -(-len(rows) // per_column)
        self.width = n_cols * (self.col + 1) + 1
        col, y = 0, 2
        for i, (kind, _) in enumerate(rows):
            if i and i % per_column == 0:
                col, y = col + 1, 2
            h = self.head if kind == "header" else self.row
            self.where.append((col * (self.col + 1) + 1, y, y + h - 1))
            y += h
            if i == len(fxmenu.FIXED) - 1:
                y += 2              # the separator
        self.rows, self.lit = rows, lit

    def px(self, x, y):
        if x % (self.col + 1) == 0 or y < 1 or y >= self.height - 1:
            return fxmenu.BORDER
        for i, (x0, y0, y1) in enumerate(self.where):
            if x0 <= x < x0 + self.col and y0 <= y <= y1:
                if self.rows[i][0] == "header":
                    return fxmenu.HEADER_BG
                if i == self.lit:
                    return LIT if x - x0 < 8 or not 20 <= x - x0 <= 90 else (230, 230, 230)
                mid = (y0 + y1) // 2
                return TEXT if 20 <= x - x0 <= 90 and abs(y - mid) <= 4 else fxmenu.MENU_BG
        sep = self.where[len(fxmenu.FIXED) - 1][2] + 1
        if x < self.col and y == sep:
            return fxmenu.HEADER_BG
        return fxmenu.MENU_BG

    def row_at(self, x, y):
        for i, (x0, y0, y1) in enumerate(self.where):
            if x0 <= x < x0 + self.col and y0 <= y <= y1:
                return i
        return None


class MenuTest(unittest.TestCase):
    def parsed(self, menu, scale=1.0):
        return fxmenu.parse(menu.width, menu.height, menu.px, scale)

    def test_every_row_is_found_and_clicks_land_on_it(self):
        for scale, lit in ((1.0, None), (1.25, 9), (1.5, 2)):
            menu = Menu(ROWS, lit=lit, scale=scale)
            parsed = self.parsed(menu, scale)
            self.assertEqual([len(c) for _, _, c in parsed], [7, 7, 6])
            for name in ("CF-76", "Fruity Reeverb 2", "Maximus", "Fruity Fast Dist"):
                x, y = fxmenu.locate(parsed, ROWS, name)
                self.assertEqual(ROWS[menu.row_at(x, y)], ("item", name), (scale, name))

    def test_a_plugin_in_a_folder_and_loose_is_clicked_once(self):
        menu = Menu(ROWS)
        x, y = fxmenu.locate(self.parsed(menu), ROWS, "fruity delay 3")
        self.assertEqual(menu.row_at(x, y), 6)          # the loose one comes first

    def test_a_menu_that_differs_from_the_folder_is_never_clicked(self):
        menu = Menu(ROWS)
        moved = ROWS[:6] + [("item", "New Plugin")] + ROWS[6:]
        with self.assertRaises(fxmenu.MenuError):
            fxmenu.locate(self.parsed(menu), moved, "Maximus")
        with self.assertRaises(fxmenu.MenuError):
            fxmenu.locate(self.parsed(menu), ROWS, "Valhalla")

    def test_the_folder_gives_the_menu_order(self):
        tmp = tempfile.mkdtemp()
        try:
            for path in ("b plug.fst", "A Plug.fst", "notes.nfo", "Visual/Fruity NoteBook 2.fst",
                         "Visual/Fruity NoteBook.fst", "Visual/icon.png", "empty/readme.txt",
                         "Delay/Echo.FST"):
                full = os.path.join(tmp, path)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                open(full, "w").close()
            self.assertEqual(fxmenu.expected(tmp)[2:], [
                ("item", "A Plug"), ("item", "b plug"), ("header", "Delay"), ("item", "Echo"),
                ("header", "Visual"), ("item", "Fruity NoteBook"), ("item", "Fruity NoteBook 2")])
            self.assertEqual(fxmenu.plugins(tmp)[:2], ["A Plug", "b plug"])
        finally:
            shutil.rmtree(tmp)

    def test_slot_hints(self):
        self.assertEqual(fxmenu.slot_of("Effect slot 1"), 1)
        self.assertEqual(fxmenu.slot_of("FX slot 10 options"), 10)
        self.assertIsNone(fxmenu.slot_of("Mix level: 100%"))


OPTIONS_MENU = ([("header", "Options")] + [("item", "Option %d" % i) for i in range(4)]
                + [("header", "Layout"), ("item", "Dock to"), ("item", "Move left"),
                   ("item", "Move right"), ("item", "Delete"), ("item", "Insert one")])
SLOT_MENU = [("item", "Replace"), ("item", "Delete..."), ("item", "Patcherize"),
             ("item", "Patcherize all"), ("header", "Presets"), ("item", "Presets")]
LATENCY = {"Fruity Limiter", "Fruity Fast Dist"}     # show their latency as the hint
LIMITER = ["Gain", "Soft saturation threshold", "Limiter ceiling", "Limiter attack time",
           "Limiter attack curve", "Limiter release time", "Limiter release curve",
           "Limiter peak window", "Comp threshold", "Comp ratio", "Comp knee",
           "Comp attack time", "Comp release time"]


def fake_params(name):
    """A plugin's parameters as FL lists them, for the plugins a mix sets."""
    if name == "CFilteR-01":
        return fake_cfilter()["params"]
    if name == "Fruity Limiter":
        return [[n, 0.5] for n in LIMITER]
    if name == "Fruity Reeverb 2":
        return [[n, 0.5] for n in ("Low cut", "High cut", "Predelay", "Room size", "Diffusion",
                                   "Decay time", "High damping", "Dry level",
                                   "Early reflection level", "Wet level")]
    if name == "Fruity Fast Dist":
        return [[n, 0.5] for n in ("Pre amp", "Threshold", "Mix level")]
    if name == "Fullerton Bus Compressor":
        return [[n, 0.5] for n in ("Threshold", "Makeup", "Ratio", "Attack", "Release",
                                   "Bypass", "Sidechain HPF", "Mix")]
    if name == "Fruity Soft Clipper":
        return [["Threshold", 0.78], ["Post gain", 0.8]]
    if name == "Fruity Delay 3":
        return [[n, 0.5] for n in ("Tempo sync", "Time", "Feedback level", "Feedback cutoff",
                                   "Output dry", "Output wet")]
    return [["Mix", 0.5]]


class FakeMixer:
    """FL's mixer at 100%: the slot list down the right side, 37 px a slot from
    y = 190, each row an arrow (x 780-792) then the name. Hovering fills the hint
    bar like FL (a plugin with latency shows that instead of "Effect slot N").
    An empty slot's click opens the plugin menu; a used slot's arrow opens its
    menu (Replace > the plugin menu, Delete... > a Confirm box); a right click
    on a used slot's name opens the plugin's window, where Fruity Limiter has
    its SIDECHAIN field."""

    RECT = (0, 100, 1000, 900)
    SLOTS_X, ARROW_END, SLOT_TOP, PITCH = (780, 990), 792, 190, 37
    EDITOR = (100, 200, 741, 535)
    scale = 1.0
    hwnd = 1

    def __init__(self, rack, rows=ROWS):
        self.fl, self.rows = rack, rows
        self.drawn = Menu(rows)
        self.slot_drawn = Menu(SLOT_MENU, per_column=10)
        self.options_drawn = Menu(OPTIONS_MENU, per_column=20)
        self.options_clicked = []       # rows of the options menu clicked
        self.open = {}          # "plugins" / "slot": (box, slot number, purpose)
        self.confirm = None     # slot about to be deleted
        self.editor = None      # slot whose window is open
        self.clicks = 0
        self.at = (0, 0)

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

    def slot_at(self, x, y):
        if self.SLOTS_X[0] <= x <= self.SLOTS_X[1] and y >= self.SLOT_TOP:
            n = int((y - self.SLOT_TOP) // self.PITCH) + 1
            return n if n <= 10 else None
        return None

    def fx(self, n):
        return self.fl.fx.get((self.fl.mixer_selected, n - 1))

    def move(self, x, y):
        self.at = (x, y)
        if abs(x - (self.RECT[0] + 16)) <= 4 and abs(y - (self.RECT[1] + 15)) <= 4:
            self.fl.hint = "Mixer options"
            return
        if self.editor is not None:
            l, t = self.EDITOR[:2]
            if abs(x - (l + 377)) <= 10 and abs(y - (t + 310)) <= 8:
                self.fl.hint = "Sidechain input number"
                return
            if l <= x <= self.EDITOR[2] and t <= y <= self.EDITOR[3]:
                self.fl.hint = "Gain"
                return
        n = self.slot_at(x, y)
        if n is None:
            self.fl.hint = "Mix level: 100%"
        elif x < self.ARROW_END or not self.fx(n):
            self.fl.hint = "FX slot %d options" % n
        elif self.fx(n)["name"] in LATENCY:
            self.fl.hint = "64 samples / 1.45ms latency"
        else:
            self.fl.hint = "Effect slot %d" % n

    def _box(self, menu, left, top):
        return (left, top, left + menu.width, top + menu.height)

    def click(self, x, y):
        self.clicks += 1
        if "options" in self.open:
            box = self.open.pop("options")[0]
            i = self.options_drawn.row_at(x - box[0], y - box[1])
            if i is not None:
                self.options_clicked.append(OPTIONS_MENU[i][1])
                if OPTIONS_MENU[i][1] == "Insert one":
                    self.fl.insert_track(self.fl.mixer_selected)
            return
        if abs(x - (self.RECT[0] + 16)) <= 4 and abs(y - (self.RECT[1] + 15)) <= 4:
            self.open["options"] = (self._box(self.options_drawn, 20, 110), None, "options")
            return
        if "plugins" in self.open:
            box, n, purpose = self.open.pop("plugins")
            self.open.pop("slot", None)
            i = self.drawn.row_at(x - box[0], y - box[1])
            if i is not None and self.rows[i][0] == "item" and i >= len(fxmenu.FIXED):
                self.fl.fx[(self.fl.mixer_selected, n - 1)] = {
                    "name": self.rows[i][1], "params": fake_params(self.rows[i][1])}
            return
        if "slot" in self.open:
            box, n, _ = self.open["slot"]
            i = self.slot_drawn.row_at(x - box[0], y - box[1])
            if i == 0:          # Replace >: the plugin menu opens beside it
                self.open["plugins"] = (self._box(self.drawn, 200, 120), n, "replace")
            else:
                self.open.pop("slot")
                if i == 1:
                    self.confirm = n
            return
        n = self.slot_at(x, y)
        if not n:
            return
        if not self.fx(n):
            self.open["plugins"] = (self._box(self.drawn, 300, 120), n, "load")
        elif x < self.ARROW_END:
            self.open["slot"] = (self._box(self.slot_drawn, 600, 300), n, "slot")

    def rclick(self, x, y):
        n = self.slot_at(x, y)
        if n and self.fx(n) and x >= self.ARROW_END:
            self.editor = n

    def menu(self, wait=0.8):
        for key in ("options", "slot", "plugins"):
            if key in self.open:
                return self.open[key][0]
        return None

    def menus(self):
        return [v[0] for v in self.open.values()]

    def grab(self, box):
        for key, menu in (("options", self.options_drawn), ("slot", self.slot_drawn),
                          ("plugins", self.drawn)):
            if key in self.open and self.open[key][0] == tuple(box):
                return menu.width, menu.height, menu.px
        raise AssertionError("grabbed a box with no menu in it")

    def key(self, vk):
        if vk == 0x1B:
            self.open.clear()
        elif vk == 0x0D and self.confirm:
            del self.fl.fx[(self.fl.mixer_selected, self.confirm - 1)]
            self.confirm = None

    def dialog(self, cls, wait):
        return 7 if self.confirm else None

    def wheel(self, notches, shift=False):
        x, y = self.at
        if self.editor is not None and self.fl.hint == "Sidechain input number":
            fx = self.fx(self.editor)
            fx["sidechain"] = max(0, fx.get("sidechain", 0) + int(notches))

    def editors(self):
        return {9} if self.editor is not None else set()

    def window_rect(self, hwnd):
        return self.EDITOR

    def close(self, hwnd):
        self.editor = None

    def close_new(self, before):
        return 1

    def enlarge(self):
        return None

    def restore(self, was):
        pass


class FxTest(SoundsFixture):
    def setUp(self):
        super().setUp()
        self.engine.route_channels()        # Kick 7, Clap 1, ... 808 4, FL Keys 5
        self.mixer = FakeMixer(self.rack)
        self.saved_fx = (fxmenu.MixerScreen, fxmenu.expected, fxmenu.plugins)
        fxmenu.MixerScreen = lambda: self.mixer
        fxmenu.expected = lambda folder=None: ROWS
        fxmenu.plugins = lambda folder=None: [n for k, n in ROWS[2:] if k == "item"]
        self.rack.fx[(4, 0)] = {"name": "CFilteR-01", "params": [["Band 1 Used", 0.0]]}
        self.measure = (engine_mod.Engine.MEASURE_SECONDS, engine_mod.Engine.MEASURE_SKIP)
        engine_mod.Engine.MEASURE_SECONDS, engine_mod.Engine.MEASURE_SKIP = 0.05, 0.0

    def tearDown(self):
        engine_mod.Engine.MEASURE_SECONDS, engine_mod.Engine.MEASURE_SKIP = self.measure
        fxmenu.MixerScreen, fxmenu.expected, fxmenu.plugins = self.saved_fx
        super().tearDown()

    def test_add_effect_clicks_the_plugin_into_the_first_free_slot(self):
        out = self.engine.add_effect("fruity fast dist", channel="808")
        self.assertEqual((out["insert"], out["slot"], out["plugin"]), (4, 2, "Fruity Fast Dist"))
        self.assertEqual(self.rack.fx[(4, 1)]["name"], "Fruity Fast Dist")
        self.assertTrue(out["editorClosed"])
        # the slot list is measured once, then remembered
        clicks = self.mixer.clicks
        out = self.engine.add_effect("Maximus", channel="808", slot=5)
        self.assertEqual(self.rack.fx[(4, 4)]["name"], "Maximus")
        self.assertEqual(self.mixer.clicks, clicks + 2)

    def test_add_effect_refuses_what_it_cant_do(self):
        with self.assertRaises(SeekerError):
            self.engine.add_effect("Valhalla Delay", channel="808")
        with self.assertRaises(SeekerError):
            self.engine.add_effect("Maximus", channel="808", slot=1)     # CFilteR is there
        with self.assertRaises(SeekerError):
            self.engine.add_effect("Maximus", channel="808", slot=11)

    def test_a_menu_that_doesnt_match_closes_without_loading(self):
        self.mixer.rows = ROWS[:4] + ROWS[5:]        # FL's menu lacks a row the folder has
        self.mixer.drawn = Menu(self.mixer.rows)
        with self.assertRaises(SeekerError):
            self.engine.add_effect("Maximus", channel="808")
        self.assertEqual(self.mixer.open, {})
        self.assertNotIn((4, 1), self.rack.fx)

    def test_set_fx_and_fx_params_by_name(self):
        self.rack.fx[(5, 1)] = {"name": "Fruity Reeverb 2",
                                "params": [["Dry level", 0.8], ["Wet level", 0.4]]}
        out = self.engine.set_fx("reeverb", {"Wet level": 0.2, "Dry level": 0}, channel="FL Keys")
        self.assertEqual(out["slot"], 2)
        self.assertEqual(self.rack.fx[(5, 1)]["params"], [["Dry level", 0.0], ["Wet level", 0.2]])
        self.assertEqual([r[1] for r in out["set"]], ["Wet level", "Dry level"])
        listed = self.engine.fx_params(2, channel="FL Keys", search="wet")
        self.assertEqual([p[1] for p in listed["params"]], ["Wet level"])
        with self.assertRaises(SeekerError):
            self.engine.set_fx("Delay", {"Wet": 1}, channel="FL Keys")

    def test_send_makes_a_named_bus_and_keeps_the_master(self):
        out = self.engine.send("Hall", channels=["FL Keys", "Padilion"], level=0.5)
        bus = out["bus"]
        self.assertTrue(out["created"])
        self.assertNotIn(bus, range(1, 8))                      # not a channel's insert
        self.assertEqual(self.rack.insert_names[bus], "Hall")
        self.assertEqual(self.rack.sends[(5, bus)], 0.5)
        self.assertEqual(self.rack.sends[(6, bus)], 0.5)
        self.assertNotEqual(self.rack.sends.get((5, 0), 0.8), None)     # master route kept
        again = self.engine.send("hall", channels=["Snare"], level=0.25)
        self.assertEqual((again["bus"], again["created"]), (bus, False))
        self.engine.send(bus, channels=["FL Keys"], on=False)
        self.assertIsNone(self.rack.sends[(5, bus)])
        with self.assertRaises(SeekerError):
            self.engine.send(5, channels=["FL Keys"])           # to itself

    def test_remove_and_replace_through_the_slot_menu(self):
        self.engine.add_effect("Fruity Limiter", channel="808")      # slot 2: has latency
        self.engine.add_effect("Maximus", channel="808")             # slot 3
        out = self.engine.replace_effect("limiter", "Fruity Compressor", channel="808")
        self.assertEqual((out["slot"], out["replaced"], out["plugin"]),
                         (2, "Fruity Limiter", "Fruity Compressor"))
        self.assertEqual(self.rack.fx[(4, 1)]["name"], "Fruity Compressor")
        out = self.engine.remove_effect(3, channel="808")
        self.assertEqual(out["removed"], "Maximus")
        self.assertNotIn((4, 2), self.rack.fx)
        self.assertEqual(self.rack.fx[(4, 0)]["name"], "CFilteR-01")     # left alone
        with self.assertRaises(SeekerError):
            self.engine.remove_effect("Maximus", channel="808")

    def test_sidechain_keys_a_limiter_from_the_kick(self):
        self.rack.fx[(4, 0)] = {"name": "CFilteR-01", "params": [["Band 1 Used", 0.0]]}
        self.rack.sends[(3, 4)] = 0.8           # the Snare already sends into the 808
        out = self.engine.sidechain("808", by="Kick", depth="heavy")
        kick = self.engine.status()["channels"][0]["insert"]
        self.assertEqual(self.rack.sends[(kick, 4)], 0.0)       # a key, no audio
        self.assertTrue(out["limiterAdded"])
        # the inputs into the 808's insert are numbered in order: Snare (3), Kick (7)
        self.assertEqual(out["sidechainInput"], 2)
        limiter = self.rack.fx[(4, 1)]
        self.assertEqual(limiter["sidechain"], 2)
        params = dict(limiter["params"])
        self.assertEqual((params["Comp threshold"], params["Comp ratio"]), (0.1, 0.9))
        self.assertIsNone(self.mixer.editor)                    # its window closed again
        again = self.engine.sidechain("808", by="Kick", depth="light")
        self.assertFalse(again["limiterAdded"])
        self.assertEqual(limiter["sidechain"], 2)               # wheeled down, then up


    def test_mix_sets_up_a_whole_trap_rack(self):
        self.rack.fx.clear()                    # nothing on any insert, not even EQ
        out = self.engine.mix("trap")
        self.assertEqual(out["problems"], [])
        inserts = {c["channel"]: c["insert"] for c in out["channels"]}
        kinds = {c["channel"]: c["kind"] for c in out["channels"]}
        self.assertEqual(kinds, {"Kick": "kick", "Clap": "clap", "Closed hat": "hat",
                                 "Snare": "snare", "808": "bass", "FL Keys": "keys",
                                 "Padilion": "pad"})

        def chain(insert):
            return [fx["name"] for (i, s), fx in sorted(self.rack.fx.items()) if i == insert]
        for name, ins in inserts.items():
            self.assertEqual(chain(ins)[0], "CFilteR-01", name)
        self.assertIn("Fruity Soft Clipper", chain(inserts["Kick"]))
        self.assertIn("Fruity Soft Clipper", chain(inserts["Snare"]))
        self.assertEqual(chain(inserts["808"]),
                         ["CFilteR-01", "Fruity Fast Dist", "Fruity Limiter"])  # + sidechain
        hall = next(t for t, n in self.rack.insert_names.items() if n == "Hall")
        self.assertEqual(chain(hall), ["Fruity Reeverb 2"])
        self.assertEqual(self.rack.sends[(inserts["Padilion"], hall)], 0.55)
        self.assertEqual(self.rack.sends[(inserts["FL Keys"], hall)], 0.3)
        self.assertNotIn("Echo", self.rack.insert_names.values())   # no lead, no brass
        self.assertEqual(self.rack.sends[(inserts["Kick"], inserts["808"])], 0.0)
        self.assertEqual(chain(0), ["CFilteR-01", "Fruity Limiter"])
        self.assertNotIn("EQ on Padilion", out["done"])     # a beat part: the genre's EQ
        # a second run reuses everything and adds nothing
        before = dict(self.rack.fx)
        again = self.engine.mix("trap")
        self.assertEqual(again["problems"], [])
        self.assertEqual(set(self.rack.fx), set(before))

    def test_mix_dry_run_touches_nothing(self):
        out = self.engine.mix("boom bap", dry_run=True)
        self.assertEqual(out["plan"]["inserts"]["Kick"], ["CFilteR-01", "CF-76"])
        self.assertIn("808 ducks under Kick (light)", out["plan"]["sidechain"])
        self.assertEqual(self.mixer.clicks, 0)

    def test_kinds_from_names(self):
        from seeker.mixplan import kind_of
        for name, kind in (("Violins", "strings"), ("Basses", "strings"), ("808 Bass", "bass"),
                           ("Upright Bass", "bass"), ("Rock Crash", "fx"), ("Jazz Ride", "hat"),
                           ("808 Kick", "kick"), ("Choir", "pad"), ("Brass", "brass"),
                           ("Sampel", "keys"), ("Tele Guitar", "guitar"), ("Glock", "lead"),
                           ("Impact", "fx"), ("Open hat", "hat"), ("Horns", "brass")):
            self.assertEqual(kind_of(name), kind, name)
        self.assertEqual(kind_of("default", "chords"), "keys")      # FL named it after a preset

    def test_section_cuts_and_808_ducking_in_any_family(self):
        from seeker.mixplan import eq_for_channel
        self.assertEqual(eq_for_channel("Violins", "strings")[0]["freq"], 180)
        self.assertEqual(eq_for_channel("Cellos", "strings")[0]["freq"], 60)
        self.assertEqual(eq_for_channel("Strings", "strings")[0]["freq"], 60)
        self.rack.names.append("Bass Guitar")             # a real bass: no ducking
        out = self.engine.mix("soul", dry_run=True)     # the band plan has no sidechain
        self.assertEqual(out["plan"]["sidechain"], ["808 ducks under Kick (light)"])


    def test_insert_track_clicks_insert_one_and_nothing_else(self):
        loader = fxmenu.Loader(self.mixer, self.engine._song, lambda i: {})
        fxmenu.insert_track(loader)
        self.assertEqual(self.mixer.options_clicked, ["Insert one"])
        # a menu whose last group isn't Dock to .. Insert one is never clicked
        global OPTIONS_MENU
        self.mixer.options_drawn = Menu(OPTIONS_MENU[:-1], per_column=20)
        with self.assertRaises(fxmenu.MenuError):
            fxmenu.insert_track(loader)
        self.assertEqual(self.mixer.options_clicked, ["Insert one"])
        self.assertEqual(self.mixer.open, {})

    def test_a_full_mixer_grows_for_new_channels(self):
        rack = self.rack
        rack.track_count = len(rack.names) + 1          # one insert per channel, all used
        for i in range(len(rack.names)):
            rack.inserts[i] = i + 1
        rack.names.append("Glass FX")
        out = self.engine.route_channels(["Glass FX"])
        new = out["routed"][0]["insert"]
        self.assertEqual(self.mixer.options_clicked, ["Insert one"])
        self.assertEqual(rack.inserts[len(rack.names) - 1], new)
        self.assertEqual(rack.insert_names.get(new), "Glass FX")
        # the others still have their own insert each
        used = [rack.inserts[i] for i in range(len(rack.names))]
        self.assertEqual(len(set(used)), len(used))
        # a reverb bus grows one more, and the last channel's send follows its insert
        sent = self.engine.send("Hall", channels=["Glass FX"], level=0.3)
        self.assertEqual(rack.insert_names[sent["bus"]], "Hall")
        self.assertEqual(rack.sends[(rack.inserts[len(rack.names) - 1], sent["bus"])], 0.3)
        used = [rack.inserts[i] for i in range(len(rack.names))]
        self.assertNotIn(sent["bus"], used)

    def test_drum_bus_routes_the_kit_and_learns_its_level(self):
        self.rack.fx.clear()
        self.rack.levels = {5: 10 ** (-9 / 20.0), 6: 10 ** (-12 / 20.0)}   # keys, pad
        out = self.engine.drum_bus(bar=5)
        bus = out["bus"]
        self.assertEqual(self.rack.insert_names[bus], "Drums")
        drums = {d["channel"]: d["insert"] for d in out["drums"]}
        self.assertEqual(set(drums), {"Kick", "Clap", "Closed hat", "Snare"})   # no 808
        for name, ins in drums.items():
            self.assertEqual(self.rack.sends[(ins, bus)], 0.8, name)
            self.assertIsNone(self.rack.sends[(ins, 0)], name)        # off the master
        chain = [fx["name"] for (i, s), fx in sorted(self.rack.fx.items()) if i == bus]
        self.assertEqual(chain, ["CFilteR-01", "Fullerton Bus Compressor",
                                 "Fruity Soft Clipper", "Fruity Limiter"])
        self.assertAlmostEqual(out["glue"][-1]["reduction"], 3.0, delta=0.75)
        self.assertEqual(out["before"]["average"], -11.0)
        # the drums end up `lift` (1 dB) over the band's loudest part, the keys at -9
        self.assertAlmostEqual(out["after"]["average"], -8.0, delta=0.75)
        self.assertEqual(out["bandLoudest"], -9.0)

    def test_mix_builds_a_drum_bus_unless_told_not_to(self):
        plan = self.engine.mix("trap", dry_run=True)["plan"]
        self.assertEqual(set(plan["drumBus"]), {"Kick", "Clap", "Closed hat", "Snare"})
        self.assertEqual(self.engine.mix("trap", dry_run=True, drum_bus=False)["plan"]["drumBus"],
                         [])
        self.assertEqual(self.engine.mix("classical", dry_run=True)["plan"]["drumBus"], [])


if __name__ == "__main__":
    unittest.main()