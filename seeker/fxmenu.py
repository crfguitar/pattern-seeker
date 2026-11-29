"""Loading an effect into a mixer slot, which FL's scripting API can't do.

Clicking an empty slot of a mixer insert opens FL's plugin menu: "More plugins...",
"Plugin database", then the effects saved in Documents/.../Plugin database/Effects
(loose files first, then one grey heading per folder), in columns. The menu is
custom drawn, so nothing tells which row is which plugin. It is read from the
screen: the column borders, the grey headings and the text rows are found from
its pixels, and matched against the list the same folder gives. A row is only
clicked when the two agree exactly; FL's script then says what landed in the slot.
"""

import ctypes
import os
import re
from ctypes import wintypes

FIXED = ["More plugins...", "Plugin database"]     # always the first two rows
MENU_BG = (187, 195, 200)       # a row's background (FL 2026's default theme)
HEADER_BG = (146, 157, 164)     # a folder heading's
BORDER = (21, 30, 35)           # the line round each column
TOLERANCE = 18                  # per channel, for matching those colours
TEXT_DARK = 110                 # a pixel this dark (0-255) in a row is text
MIN_HEADER = 8                  # rows of heading grey, at 100%; a separator is 1-2
MIN_TEXT = 4

_SLOT = re.compile(r"(?:Effect|FX) slot (\d+)", re.I)
_LATENCY = re.compile(r"\d+ samples / [\d.]+ ?ms latency", re.I)


class MenuError(Exception):
    pass


def effects_folder():
    docs = os.path.join(os.path.expanduser("~"), "Documents")
    try:
        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0:
            docs = buf.value
    except Exception:
        pass
    return os.path.join(docs, "Image-Line", "FL Studio", "Presets", "Plugin database", "Effects")


def _names(folder):
    try:
        files = [f for f in os.listdir(folder) if f.lower().endswith(".fst")
                 and os.path.isfile(os.path.join(folder, f))]
    except OSError:
        return []
    return sorted((os.path.splitext(f)[0] for f in files), key=str.lower)


def expected(folder=None):
    """The menu as FL builds it: [("item", name) | ("header", folder name), ...]."""
    folder = folder or effects_folder()
    rows = [("item", n) for n in FIXED] + [("item", n) for n in _names(folder)]
    try:
        subs = sorted((d for d in os.listdir(folder) if os.path.isdir(os.path.join(folder, d))),
                      key=str.lower)
    except OSError:
        subs = []
    for d in subs:
        names = _names(os.path.join(folder, d))
        if names:
            rows.append(("header", d))
            rows += [("item", n) for n in names]
    return rows


def plugins(folder=None):
    """Every effect the menu offers, once each."""
    seen = []
    for kind, name in expected(folder)[len(FIXED):]:
        if kind == "item" and name not in seen:
            seen.append(name)
    return seen


def slot_of(hint):
    """The slot number (1-10) a mixer hint names, or None."""
    m = _SLOT.search(hint or "")
    return int(m.group(1)) if m else None


def _near(c, ref, tol=TOLERANCE):
    return all(abs(a - b) <= tol for a, b in zip(c, ref))


def _lum(c):
    return (c[0] + c[1] + c[2]) / 3.0


def columns(width, height, px):
    """x ranges of the menu's columns, from the border lines: a column of border
    colour nearly all the way down (text has dark pixels too, but never a line)."""
    ys = range(4, height - 4, max(1, height // 60))
    edges = [x for x in range(width)
             if sum(_near(px(x, y), BORDER, 10) for y in ys) >= 0.9 * len(ys)]
    cols, start = [], None
    for x in edges + [width]:
        if start is not None and x - start > 40:
            cols.append((start + 1, x - 1))
        start = x
    return cols


def parse(width, height, px, scale=1.0):
    """[(column x0, x1, [(kind, y0, y1), ...]), ...]: each column's headings and text
    rows, top to bottom. A highlighted row (under the mouse) counts as a text row."""
    out = []
    for x0, x1 in columns(width, height, px):
        probe = x0 + 3
        lo, hi = x0 + 5, x1 - 5
        kinds = []
        for y in range(height):
            bg = px(probe, y)
            if _near(bg, BORDER, 10):
                kinds.append(None)
            elif _near(bg, HEADER_BG):
                kinds.append("header")
            elif _near(bg, MENU_BG):
                dark = any(_lum(px(x, y)) < TEXT_DARK for x in range(lo, hi, 1))
                kinds.append("text" if dark else None)
            else:
                kinds.append("lit")         # the highlighted row
        bands, y = [], 0
        while y < height:
            k = kinds[y]
            if k is None:
                y += 1
                continue
            y0 = y
            while y < height and kinds[y] == k:
                y += 1
            bands.append([k, y0, y - 1])
        rows = []
        for k, y0, y1 in bands:
            size = y1 - y0 + 1
            if k == "header":
                if size >= MIN_HEADER * scale:
                    rows.append(["header", y0, y1])
            elif k == "lit":
                if size >= MIN_HEADER * scale:
                    rows.append(["item", y0, y1])
            elif size >= MIN_TEXT * scale:
                if rows and rows[-1][0] == "item" and y0 - rows[-1][2] <= 2 * scale:
                    rows[-1][2] = y1                # one row's text split by a gap
                else:
                    rows.append(["item", y0, y1])
        out.append((x0, x1, [tuple(r) for r in rows]))
    return out


def locate(parsed, rows, name):
    """(x, y) inside the menu to click for `name`, checked against what the folder
    says the menu holds. The first row of that name wins (a plugin in a folder
    and loose is the same plugin)."""
    flat = [(kind, (x0 + x1) // 2, (y0 + y1) // 2, x0)
            for x0, x1, col in parsed for kind, y0, y1 in col]
    if len(flat) < len(rows):
        raise MenuError("The plugin menu shows %d rows, the Plugin database has %d."
                        % (len(flat), len(rows)))
    for i, (kind, _) in enumerate(rows):
        if flat[i][0] != kind:
            raise MenuError("The plugin menu doesn't match the Plugin database (row %d is "
                            "a %s on screen, a %s on disk)." % (i + 1, flat[i][0], kind))
    want = name.strip().lower()
    for i, (kind, n) in enumerate(rows):
        if kind == "item" and i >= len(FIXED) and n.lower() == want:
            return flat[i][3] + 30, flat[i][2]
    raise MenuError("No effect named %r in FL's Plugin database." % name)


# ---- the screen ---------------------------------------------------------------------------
class _BMI(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", ctypes.c_long),
                ("biHeight", ctypes.c_long), ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", ctypes.c_long),
                ("biYPelsPerMeter", ctypes.c_long), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD), ("colors", wintypes.DWORD * 3)]


def grab(left, top, right, bottom):
    """The screen's pixels in a rectangle: (width, height, px(x, y) -> (r, g, b))."""
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    for f in (gdi32.CreateCompatibleDC, gdi32.CreateCompatibleBitmap, gdi32.SelectObject):
        f.restype = ctypes.c_void_p
    gdi32.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
    gdi32.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    gdi32.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    gdi32.BitBlt.argtypes = [ctypes.c_void_p] + [ctypes.c_int] * 4 + [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
    gdi32.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT, wintypes.UINT,
                                ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
    gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
    gdi32.DeleteDC.argtypes = [ctypes.c_void_p]
    user32.GetDC.restype = ctypes.c_void_p
    user32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    w, h = right - left, bottom - top
    screen = user32.GetDC(None)
    mem = gdi32.CreateCompatibleDC(screen)
    bmp = gdi32.CreateCompatibleBitmap(screen, w, h)
    old = gdi32.SelectObject(mem, bmp)
    try:
        gdi32.BitBlt(mem, 0, 0, w, h, screen, left, top, 0x00CC0020)     # SRCCOPY
        info = _BMI()
        info.biSize = ctypes.sizeof(_BMI) - ctypes.sizeof(wintypes.DWORD * 3)
        info.biWidth, info.biHeight, info.biPlanes, info.biBitCount = w, -h, 1, 32
        data = ctypes.create_string_buffer(w * h * 4)
        gdi32.GetDIBits(mem, bmp, 0, h, data, ctypes.byref(info), 0)
    finally:
        gdi32.SelectObject(mem, old)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem)
        user32.ReleaseDC(None, screen)
    raw = data.raw

    def px(x, y):
        i = (y * w + x) * 4
        return raw[i + 2], raw[i + 1], raw[i]
    return w, h, px


# ---- the mixer ----------------------------------------------------------------------------
MIXER_CLASS = "TFXForm"
EDITOR_CLASS = "TPluginForm"    # a plugin's window: FL opens one for each new effect
MARK = "Pattern Seeker..."
SLOTS = 10
# where to look for the slot list, as fractions of the mixer window from its right
# edge and top (it sits down the right-hand side in FL 2026's mixer)
SCAN_X = (190, 150, 230, 270, 120)     # pixels from the right edge, at 100%
SCAN_TOP, SCAN_BOTTOM, SCAN_STEP = 40, 520, 10
PARK_X = 32                            # a slot row's mix knob, from the right edge
WRAPPER = "Fruity Wrapper"             # what FL calls a VST until it has loaded
CONFIRM_CLASS = "TMsgForm"             # FL's "Confirm" box (Delete...)
# Fruity Limiter's window at 100%: the SIDECHAIN number under COMP, and a knob to rest
# the mouse on (GAIN) so the hint renews. Measured from the window's top-left corner.
LIMITER_SC = (377, 310)
LIMITER_PARK = (38, 234)
SC_HINT = "sidechain input number"
MIN_MIXER = (500, 450)
OPTIONS_BUTTON = (16, 15)   # the mixer's "Mixer options" arrow, from its top-left, at 100%
LAYOUT_ROWS = 5             # the menu's last group: Dock to, Move left, Move right, Delete, Insert one      # smaller than this (at 100%) the slot list may not show


class Loader:
    """Load effects into a mixer insert's slots through FL's plugin menu.

    screen: mouse, keys and pixels (MixerScreen; the tests give a fake one).
    ask(**fields): the engine's "song" request (hint bar, windows).
    slots(insert): {slot index: plugin name} of an insert, from the FL script."""

    def __init__(self, screen, ask, slots, sleep=None):
        import time as _time
        self.screen, self.ask, self.slots = screen, ask, slots
        self.sleep = sleep or _time.sleep
        self.geometry = None        # (x, y of slot 1's middle, pitch)
        self.arrow_dx = None        # how far left of the slot's name its menu arrow is
        self.editors = set()

    def hint_at(self, x, y, park=None):
        """FL's hint for a point. FL only renews the hint when the mouse enters
        another control, so it first rests on a different one: by default the mix
        knob at the right-hand end of the same slot row."""
        import time as _time
        if park is None:
            left, top, right, bottom = self.screen.rect()
            px = right - PARK_X * self.screen.scale
            if abs(px - x) < 20 * self.screen.scale:
                px = right - SCAN_X[0] * self.screen.scale
            park = (px, y)
        self.screen.move(*park)
        self.ask(hint=MARK)
        self.screen.move(x, y)
        deadline = _time.time() + 0.6
        while True:
            hint = self.ask().get("hint", "")
            if hint != MARK:
                return hint
            if _time.time() > deadline:
                return ""
            self.sleep(0.02)

    def find_slots(self):
        """(x, y of slot 1's middle, row pitch) by hovering until the hint names slots."""
        left, top, right, bottom = self.screen.rect()
        s = self.screen.scale
        for dx in SCAN_X:
            x = right - dx * s
            y = top + SCAN_TOP * s
            while y < min(bottom, top + SCAN_BOTTOM * s):
                n = slot_of(self.hint_at(x, y))
                if n:
                    return self._measure(x, y, n)
                y += SCAN_STEP * s
        raise MenuError("Couldn't find the effect slots in FL's mixer. Is the mixer showing "
                        "an insert's slot list on its right-hand side?")

    def _measure(self, x, y, n):
        """From a point in slot n, the edges to the next two slots: a coarse walk
        down, then halving back to the pixel."""
        s = self.screen.scale
        step = 8 * s
        edges, at, last = [], y, n
        # a slot whose plugin has latency names no number (see slot_point), so the
        # two edges found may be several slots apart: each is where slot k starts
        while len(edges) < 2 and at < y + 400 * s:
            prev, at = at, at + step
            k = slot_of(self.hint_at(x, at))
            if k and k != last:
                lo, hi = prev, at               # slot `last` at lo, slot k at hi
                while hi - lo > 1:
                    mid = (lo + hi) / 2.0
                    if slot_of(self.hint_at(x, mid)) == k:
                        hi = mid
                    else:
                        lo = mid
                edges.append((hi, k))
                last = k
        if len(edges) < 2 or edges[1][1] <= edges[0][1]:
            raise MenuError("Couldn't measure the mixer's effect slots.")
        pitch = (edges[1][0] - edges[0][0]) / float(edges[1][1] - edges[0][1])
        first = edges[0][0] + pitch / 2.0 - (edges[0][1] - 1) * pitch
        return x, first, pitch

    def slot_point(self, slot):
        """Where slot number `slot` (1-10) is, checked against the hint."""
        rect = self.screen.rect()
        if rect != getattr(self, "measured_in", None):
            self.geometry, self.arrow_dx = None, None   # the window moved or changed size
        for again in (False, True):
            if self.geometry is None or again:
                self.geometry = self.find_slots()
                self.measured_in = rect
            x, first, pitch = self.geometry
            y = first + (slot - 1) * pitch
            hint = self.hint_at(x, y)
            # a slot holding a plugin with latency shows that instead of its number
            # ("64 samples / 1.45ms latency"), seen live on Fast Dist and Limiter
            if slot_of(hint) == slot or _LATENCY.search(hint):
                return x, y
        raise MenuError("Couldn't find slot %d in FL's mixer." % slot)

    def load(self, insert, plugin, slot, rows):
        """Click `plugin` into empty slot `slot` (1-10) of the selected insert.
        Returns the plugin name FL's script then reports in that slot."""
        import time as _time
        x, y = self.slot_point(slot)
        self.editors = self.screen.editors()
        self.screen.click(x, y)
        box = self.screen.menu(1.5)
        if box is None:
            raise MenuError("FL's plugin menu didn't open on slot %d." % slot)
        try:
            w, h, px = self.screen.grab(box)
            parsed = parse(w, h, px, self.screen.scale)
            mx, my = locate(parsed, rows, plugin)
        except MenuError:
            self.screen.key(0x1B)       # Escape: close the menu, nothing loaded
            raise
        self.screen.click(box[0] + mx, box[1] + my)
        deadline = _time.time() + 8
        got = None
        while _time.time() < deadline:
            got = self.slots(insert).get(slot - 1)
            # a VST is "Fruity Wrapper" for a moment, until FL names it (seen: CF-76)
            if got and got != WRAPPER:
                return got
            self.sleep(0.15)
        if got:
            return got
        raise MenuError("%s didn't appear in slot %d of insert %d." % (plugin, slot, insert))

    # ---- a used slot: its menu (the arrow at the row's left), remove, replace ------------
    def arrow_point(self, slot):
        """The little arrow left of a used slot's name, which opens the slot's menu.
        Its hint is "FX slot N options" where the name's is "Effect slot N"."""
        x, y = self.slot_point(slot)
        s = self.screen.scale

        def is_arrow(ax):
            h = self.hint_at(ax, y)
            return "options" in h.lower() and slot_of(h) == slot
        if self.arrow_dx is not None and is_arrow(x - self.arrow_dx):
            return x - self.arrow_dx, y
        at, right_edge = x, None
        while at > x - 90 * s:
            at -= 3 * s
            if is_arrow(at):
                right_edge = at
                break
        if right_edge is None:
            raise MenuError("Couldn't find the menu arrow of slot %d." % slot)
        left_edge = right_edge
        while left_edge > right_edge - 30 * s and is_arrow(left_edge - 2 * s):
            left_edge -= 2 * s
        self.arrow_dx = x - (left_edge + right_edge) / 2.0
        return x - self.arrow_dx, y

    def slot_menu(self, slot):
        """Open a used slot's menu: its box, the column's x, its rows [(kind, y)]."""
        ax, ay = self.arrow_point(slot)
        self.screen.click(ax, ay)
        box = self.screen.menu(1.5)
        if box is None:
            raise MenuError("The menu of slot %d didn't open." % slot)
        w, h, px = self.screen.grab(box)
        cols = parse(w, h, px, self.screen.scale)
        rows = [(k, (y0 + y1) / 2.0) for k, y0, y1 in (cols[0][2] if cols else [])]
        # FL 2026: Replace >, Delete..., then Patcherize; nothing above them
        if len(rows) < 3 or [k for k, _ in rows[:2]] != ["item", "item"]:
            self.screen.key(0x1B)
            raise MenuError("Slot %d's menu doesn't look like FL's (Replace, Delete...)." % slot)
        return box, cols[0][0], rows

    def remove(self, insert, slot):
        """Delete the effect in slot `slot` (1-10): its menu, Delete..., confirm."""
        import time as _time
        box, x0, rows = self.slot_menu(slot)
        self.screen.click(box[0] + x0 + 30 * self.screen.scale, box[1] + rows[1][1])
        if self.screen.dialog(CONFIRM_CLASS, 2.0):
            self.screen.key(0x0D)   # Enter = Ok: "The selected plugin is about to be deleted"
        deadline = _time.time() + 5
        while _time.time() < deadline:
            if slot - 1 not in self.slots(insert):
                return True
            self.sleep(0.15)
        raise MenuError("The effect in slot %d of insert %d is still there." % (slot, insert))

    def replace(self, insert, slot, plugin, rows):
        """Swap the effect in slot `slot` for `plugin`: its menu, Replace >, the plugin."""
        import time as _time
        old = self.slots(insert).get(slot - 1)
        box, x0, items = self.slot_menu(slot)
        self.editors = self.screen.editors()
        self.screen.click(box[0] + x0 + 30 * self.screen.scale, box[1] + items[0][1])
        deadline, sub = _time.time() + 1.5, None
        while _time.time() < deadline and sub is None:
            sub = next((m for m in self.screen.menus() if m != box), None)
            self.sleep(0.05)
        if sub is None:
            self.screen.key(0x1B)
            raise MenuError("Replace didn't open FL's plugin list.")
        self.sleep(0.12)
        try:
            w, h, px = self.screen.grab(sub)
            mx, my = locate(parse(w, h, px, self.screen.scale), rows, plugin)
        except MenuError:
            self.screen.key(0x1B)
            self.screen.key(0x1B)
            raise
        self.screen.click(sub[0] + mx, sub[1] + my)
        deadline = _time.time() + 8
        while _time.time() < deadline:
            got = self.slots(insert).get(slot - 1)
            if got and got != old and got != WRAPPER:
                return got
            self.sleep(0.15)
        raise MenuError("%s didn't replace %s in slot %d." % (plugin, old, slot))

    # ---- Fruity Limiter's sidechain input, which isn't a parameter --------------------
    def set_sidechain(self, slot, number):
        """Set the SIDECHAIN number of the Fruity Limiter in slot `slot`: open its
        window, find the field by its hint, wheel it down to "--", then up `number`."""
        import time as _time
        x, y = self.slot_point(slot)
        before = self.screen.editors()
        new = []
        # a right click on the name opens the window; seen once live, the first click
        # after selecting another insert did nothing, so one more try
        for attempt in range(2):
            if self.screen.editors() - before:
                break
            self.screen.rclick(x, y)
            deadline = _time.time() + 1.5
            while _time.time() < deadline and not new:
                new = [hw for hw in self.screen.editors() if hw not in before]
                self.sleep(0.05)
            if new:
                break
        if not new:
            raise MenuError("Fruity Limiter's window didn't open.")
        hwnd = new[0]
        try:
            self.sleep(0.3)
            left, top = self.screen.window_rect(hwnd)[:2]
            s = self.screen.scale
            park = (left + LIMITER_PARK[0] * s, top + LIMITER_PARK[1] * s)
            for dy in (0, -6, 6, -12, 12):
                for dx in (0, -8, 8, -16, 16):
                    px, py = left + (LIMITER_SC[0] + dx) * s, top + (LIMITER_SC[1] + dy) * s
                    if self.hint_at(px, py, park).strip().lower() == SC_HINT:
                        break
                else:
                    continue
                break
            else:
                raise MenuError("Couldn't find the SIDECHAIN field in Fruity Limiter's window.")
            self.screen.move(px, py)
            self.screen.wheel(-20)          # down to "--" (no sidechain), whatever it was
            self.sleep(0.1)
            self.screen.wheel(int(number))
            self.sleep(0.2)
            return True
        finally:
            self.screen.close(hwnd)


def insert_track(loader):
    """Add a mixer insert: "Mixer options" > Insert one, which puts a new, empty
    insert BEFORE the selected one (FL keeps every route pointing at the right
    track). The menu's last group must be exactly Dock to / Move left / Move right /
    Delete / Insert one, so a different menu is never clicked: Delete sits right
    above the row we want."""
    screen = loader.screen
    left, top, right, bottom = screen.rect()
    s = screen.scale
    x, y = left + OPTIONS_BUTTON[0] * s, top + OPTIONS_BUTTON[1] * s
    if loader.hint_at(x, y, park=(left + 200 * s, y)).strip().lower() != "mixer options":
        raise MenuError("Couldn't find FL's \"Mixer options\" button.")
    screen.click(x, y)
    box = screen.menu(1.5)
    if box is None:
        raise MenuError("The mixer's options menu didn't open.")
    w, h, px = screen.grab(box)
    cols = parse(w, h, px, s)
    rows = cols[0][2] if cols else []
    heads = [i for i, r in enumerate(rows) if r[0] == "header"]
    tail = rows[heads[-1] + 1:] if heads else []
    if len(tail) != LAYOUT_ROWS or any(r[0] != "item" for r in tail):
        screen.key(0x1B)
        raise MenuError("The mixer's options menu doesn't look like FL 2026's; nothing clicked.")
    k, y0, y1 = tail[-1]
    screen.click(box[0] + cols[0][0] + 40 * s, box[1] + (y0 + y1) / 2.0)
    return True


class MixerScreen:
    """playlist.Screen, aimed at the mixer window, plus a screen grab."""

    def __new__(cls):
        from . import playlist, pianoroll

        user32 = ctypes.windll.user32
        user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                                        wintypes.LPARAM]

        def _editors():
            """FL's visible plugin windows (TPluginForm), docked in the main one or not."""
            found = []
            main = pianoroll._windows(pianoroll.MAIN_CLASS)

            def visit(hwnd, _):
                buf = ctypes.create_unicode_buffer(64)
                user32.GetClassNameW(hwnd, buf, 64)
                if buf.value == EDITOR_CLASS and user32.IsWindowVisible(hwnd):
                    found.append(hwnd)
                return True
            if main:
                user32.EnumChildWindows(main[0], pianoroll._EnumProc(visit), 0)
            found += pianoroll._windows(EDITOR_CLASS)
            return found

        class _Screen(playlist.Screen):
            def find(self):
                mains = pianoroll._windows(pianoroll.MAIN_CLASS)
                if not mains:
                    return False
                self.main = mains[0]
                found = pianoroll._windows(MIXER_CLASS)

                def visit(hwnd, _):
                    buf = ctypes.create_unicode_buffer(64)
                    user32.GetClassNameW(hwnd, buf, 64)
                    if buf.value == MIXER_CLASS and user32.IsWindowVisible(hwnd):
                        found.append(hwnd)
                    return True
                user32.EnumChildWindows(self.main, pianoroll._EnumProc(visit), 0)
                self.hwnd = found[0] if found else None
                if self.hwnd:
                    self.scale = (user32.GetDpiForWindow(self.hwnd) or 96) / 96.0
                return bool(self.hwnd)

            def grab(self, box):
                return grab(*box)

            def rclick(self, x, y):
                import time as _t
                self._fl_in_front()
                self.move(x, y)
                user32.mouse_event(0x8, 0, 0, 0, 0)
                _t.sleep(0.03)
                user32.mouse_event(0x10, 0, 0, 0, 0)
                _t.sleep(0.05)

            def menus(self):
                return [self.window_rect(h) for h in pianoroll._windows(pianoroll.MENU_CLASS)]

            def window_rect(self, hwnd):
                r = wintypes.RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(r))
                return r.left, r.top, r.right, r.bottom

            def dialog(self, cls, wait):
                import time as _t
                deadline = _t.time() + wait
                while _t.time() < deadline:
                    found = pianoroll._windows(cls)
                    if found:
                        _t.sleep(0.15)
                        return found[0]
                    _t.sleep(0.03)
                return None

            def close(self, hwnd):
                user32.PostMessageW(hwnd, 0x0010, 0, 0)        # WM_CLOSE

            def enlarge(self):
                """Maximise the mixer when it is too small to show its slot list (seen:
                the user kept it as a thin strip). Returns how to put it back, or None."""
                import time as _t
                left, top, right, bottom = self.rect()
                if bottom - top >= MIN_MIXER[1] * self.scale and \
                        right - left >= MIN_MIXER[0] * self.scale:
                    return None
                parent = user32.GetParent(self.hwnd)
                corner = wintypes.POINT(left, top)
                if parent:
                    user32.ScreenToClient(parent, ctypes.byref(corner))
                was = (bool(user32.IsZoomed(self.hwnd)), corner.x, corner.y,
                       right - left, bottom - top)
                user32.ShowWindow(self.hwnd, 3)                 # SW_MAXIMIZE
                _t.sleep(0.5)
                return was

            def restore(self, was):
                if not was:
                    return
                zoomed, x, y, w, h = was
                if not zoomed:
                    user32.ShowWindow(self.hwnd, 9)             # SW_RESTORE
                    user32.MoveWindow(self.hwnd, x, y, w, h, True)

            def editors(self):
                return set(_editors())

            def close_new(self, before):
                """Close the plugin windows opened since `before`; how many."""
                new = [h for h in _editors() if h not in before]
                for h in new:
                    user32.PostMessageW(h, 0x0010, 0, 0)        # WM_CLOSE
                return len(new)
        return _Screen()

