"""Clicking FL's channel rack: "Cut itself" on channels that already exist.

FL's script API has no call for a channel's cut group (add_channel writes it into
the preset of a new sample channel instead). So this does what the user does:
right-click the channel's name button > Cut itself. It steers the way the mixer
automation does:

- the channel rack's hint bar names the channel under the mouse, which finds the
  button (and scrolls the rack when the channel is out of view);
- the menu is read as pixels, relative to its own colours, since FL tints it with
  the channel's colour. Rows are found as text bands, groups by the 1-pixel lines
  between them. "Cut itself" is the second-to-last row of the left column's third
  group (Load sample / Cut itself / Show waveform preview on a sampler, Cut itself /
  Show waveform preview on a plugin). Any other layout is not clicked.
- a ticked row has a solid dark check mark; FL draws a faint one on unticked rows
  that can be ticked. Only an unticked row is clicked, so a channel already
  cutting itself is never switched off. The menu is opened again to confirm.
"""

import ctypes
import time
from ctypes import wintypes

RACK_CLASS = "TStepSeqForm"
MARK = "Pattern Seeker..."
BUTTON_X = (175, 150, 200, 125)    # the name buttons' column, from the rack's left, at 100%
PARK_X = 700                       # the step grid, to rest on before each hover
SCAN_TOP, SCAN_STEP = 30, 3        # from the rack's top, at 100%
TEXT_DIFF = 28                     # a text pixel differs this much (luminance) from the row's background
TICK_DIFF = 70                     # a ticked row's check mark: this much darker than the background
MIN_TICK = 4                       # pixels of it
LAYOUT = (2, 4)                    # the left column's first two groups: sizes
CUT_GROUP_SIZES = (2, 3)           # the third: plugin / sampler


class RackError(Exception):
    pass


def _lum(c):
    return (c[0] + c[1] + c[2]) / 3.0


def _mode(colors):
    seen = {}
    for c in colors:
        seen[c] = seen.get(c, 0) + 1
    return max(seen, key=seen.get)


def read_menu(width, height, px, scale=1.0):
    """The channel menu's left column: (x0, x1, groups), each group a list of rows
    (y0, y1, ticked)."""
    mid = height // 2
    bg = _mode([px(x, y) for x in range(4, width - 4, 3) for y in range(4, height - 4, 7)])
    border = px(0, mid)
    # columns: x where nearly every row has the border colour
    ys = range(3, height - 3, max(1, height // 50))
    lines = [x for x in range(width)
             if sum(all(abs(a - b) <= 12 for a, b in zip(px(x, y), border)) for y in ys)
             >= 0.9 * len(ys)]
    edges, start = [], None
    for x in lines + [width]:
        if start is not None and x - start > 60 * scale:
            edges.append((start + 1, x - 1))
        start = x
    if not edges:
        raise RackError("Couldn't read the channel's menu (no columns).")
    x0, x1 = edges[0]
    text_lo, text_hi = x0 + int(18 * scale), x1 - int(10 * scale)
    bl = _lum(bg)

    def row_kind(y):
        line = [px(x, y) for x in range(x0 + 2, x1 - 2, 2)]
        if all(abs(_lum(c) - _lum(line[0])) < 4 for c in line) and _lum(line[0]) < bl - 15:
            return "sep"
        if any(abs(_lum(px(x, y)) - bl) > TEXT_DIFF for x in range(text_lo, text_hi)):
            return "text"
        return None

    kinds = [row_kind(y) for y in range(height)]
    groups, rows, y = [], [], 0
    while y < height:
        k = kinds[y]
        if k is None:
            y += 1
            continue
        y0 = y
        while y < height and kinds[y] == k:
            y += 1
        if k == "sep":
            if rows:
                groups.append(rows)
            rows = []
        elif y - y0 >= 4 * scale:
            if rows and y0 - rows[-1][1] <= 3 * scale:      # one row's text, split
                rows[-1][1] = y - 1
            else:
                rows.append([y0, y - 1])
    if rows:
        groups.append(rows)
    mark_lo, mark_hi = x0 + 2, x0 + int(17 * scale)
    out = []
    for g in groups:
        out.append([(a, b, sum(1 for yy in range(a, b + 1) for xx in range(mark_lo, mark_hi)
                               if _lum(px(xx, yy)) < bl - TICK_DIFF) >= MIN_TICK)
                    for a, b in g])
    return x0, x1, out


def cut_row(menu):
    """(x, y) inside the menu of "Cut itself" and whether it is ticked; RackError for
    a menu laid out otherwise."""
    x0, x1, groups = menu
    sizes = [len(g) for g in groups]
    if len(groups) < 3 or tuple(sizes[:2]) != LAYOUT or sizes[2] not in CUT_GROUP_SIZES:
        raise RackError("The channel's menu isn't laid out as expected (groups of %s); "
                        "nothing clicked." % sizes)
    y0, y1, ticked = groups[2][-2]
    return x0 + 40, (y0 + y1) // 2, ticked


class Cutter:
    """Finds channel buttons by their hints and ticks Cut itself on them."""

    def __init__(self, screen, ask, sleep=time.sleep):
        self.screen, self.ask, self.sleep = screen, ask, sleep
        self.x = None
        self.pitch = None
        self.seen = {}          # channel name -> button y, from the last scan

    def hint_at(self, x, y):
        left, top, right, bottom = self.screen.rect()
        self.screen.move(left + PARK_X * self.screen.scale, y)
        self.ask(hint=MARK)
        self.screen.move(x, y)
        deadline = time.time() + 0.5
        while True:
            hint = self.ask().get("hint", "")
            if hint != MARK:
                return hint
            if time.time() > deadline:
                return ""
            self.sleep(0.02)

    def visible(self, names):
        """{channel name: y of its button's middle} for the buttons in view."""
        left, top, right, bottom = self.screen.rect()
        s = self.screen.scale
        known = set(names)
        for dx in ([self.x] if self.x else []) + [left + d * s for d in BUTTON_X]:
            seen, y = {}, top + SCAN_TOP * s
            while y < bottom - 4 * s:
                h = self.hint_at(dx, y)
                if h in known:
                    lo = y
                    while y < bottom - 4 * s and self.hint_at(dx, y + SCAN_STEP * s) == h:
                        y += SCAN_STEP * s
                    seen.setdefault(h, (lo + y) / 2.0)
                    if len(seen) >= 2 and self.pitch is None:
                        a, b = sorted(seen.values())[:2]
                        self.pitch = b - a
                    if self.pitch:              # the rest by the pitch, checked by hint
                        y = max(seen.values()) + self.pitch
                        while y < bottom - 4 * s:
                            h = self.hint_at(dx, y)
                            if h in known:
                                seen.setdefault(h, y)
                            y += self.pitch
                        break
                y += SCAN_STEP * s
            if seen:
                self.x = dx
                return seen
        return {}

    def find(self, name, names):
        """y of `name`'s button, scrolling the rack (wheel) until it is in view."""
        order = list(names)
        seen = getattr(self, "seen", None) or {}
        if name in seen and self.hint_at(self.x, seen[name]) == name:
            return seen[name]                   # the last scan still holds: one hover
        for _ in range(40):
            seen = self.seen = self.visible(names)
            if name in seen:
                return seen[name]
            if not seen:
                raise RackError("Couldn't find the channel buttons in the channel rack.")
            first = min(order.index(n) for n in seen)
            down = order.index(name) > first
            left, top, right, bottom = self.screen.rect()
            self.screen.move(self.x, (top + bottom) / 2)
            self.screen.wheel(-3 if down else 3)
            self.sleep(0.2)
            self.seen = {}
        raise RackError("Couldn't scroll the channel rack to %s." % name)

    def menu(self, y):
        self.screen.rclick(self.x, y)
        box = self.screen.menu(1.5)
        if box is None:
            raise RackError("The channel's menu didn't open.")
        w, h, px = self.screen.grab(box)
        return box, read_menu(w, h, px, self.screen.scale)

    def cut_itself(self, name, names):
        """Tick Cut itself on channel `name`. Returns "set" or "already"."""
        y = self.find(name, names)
        box, parsed = self.menu(y)
        try:
            x, yy, ticked = cut_row(parsed)
        except RackError:
            self.screen.key(0x1B)
            raise
        if ticked:
            self.screen.key(0x1B)
            return "already"
        self.screen.click(box[0] + x, box[1] + yy)
        self.sleep(0.25)
        box, parsed = self.menu(y)              # confirm
        ticked = cut_row(parsed)[2]
        self.screen.key(0x1B)
        if not ticked:
            raise RackError("Clicked Cut itself on %s but it isn't ticked." % name)
        return "set"


def rack_screen():
    """playlist.Screen aimed at the channel rack, with a right click and a grab."""
    from . import fxmenu, pianoroll, playlist
    user32 = ctypes.windll.user32

    class _Screen(playlist.Screen):
        def find(self):
            mains = pianoroll._windows(pianoroll.MAIN_CLASS)
            if not mains:
                return False
            self.main = mains[0]
            found = pianoroll._windows(RACK_CLASS)

            def visit(hwnd, _):
                buf = ctypes.create_unicode_buffer(64)
                user32.GetClassNameW(hwnd, buf, 64)
                if buf.value == RACK_CLASS and user32.IsWindowVisible(hwnd):
                    found.append(hwnd)
                return True
            user32.EnumChildWindows(self.main, pianoroll._EnumProc(visit), 0)
            self.hwnd = found[0] if found else None
            if self.hwnd:
                self.scale = (user32.GetDpiForWindow(self.hwnd) or 96) / 96.0
            return bool(self.hwnd)

        def grab(self, box):
            return fxmenu.grab(*box)

        def rclick(self, x, y):
            self._fl_in_front()
            self.move(x, y)
            user32.mouse_event(0x8, 0, 0, 0, 0)
            time.sleep(0.03)
            user32.mouse_event(0x10, 0, 0, 0, 0)
            time.sleep(0.05)
    return _Screen()
