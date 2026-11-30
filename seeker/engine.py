"""The Pattern Seeker engine: NEW BEAT, Back and status as plain calls.

Both front ends use it: the MCP server (mcp_server.py) and the desktop window
(pattern_seeker.pyw, which runs these calls on a worker thread so it never
freezes). Each call blocks until FL has answered and returns what happened.
Built on generator (the music), mapping (which channel plays what), link (SysEx
over loopMIDI to the FL script) and pianoroll (hands-free chord writing).

Calls are serialised by a lock; `peek` is the one call that never waits, for a
status display that refreshes while a beat is being written.
"""

import functools
import re
import random
import threading
import time

from seeker import ballad, eq, fxmenu, kits, link, mixplan, pianoroll, playlist, rack, sounds
from seeker.generator import (CYCLE, KEYS, Seeker, add_passing, bass_pitches, chord_name, in_register,
                              chord_notes, pad_notes)
from seeker.library import GENRES
from seeker.mapping import build_tracks, detect_role, fit_rack, map_rack

CFILTER = eq.PLUGIN     # the user's EQ, on every insert

APPLY_TIMEOUT = 10.0    # a 64-bar pattern takes FL about 3 s to write
LOAD_TIMEOUT = 40.0     # a big VST can take a while to open
ERRORS = {
    "no_plugin": "That channel has no plugin to tweak (it is a sampler or an audio clip).",
    "rack_changed": "The channel rack changed mid-request - try again.",
    "busy": "FL Studio is busy (is a dialog open?) - try again.",
}
SETUP_HELP = ("FL Studio isn't answering. In FL: Options > MIDI settings > Input "
              "'Pattern Seeker In': Controller type 'Pattern Seeker', enabled, with a port "
              "number; Output 'Pattern Seeker Out': the same port number. Only one program "
              "can hold the ports, so close the Pattern Seeker window while using this.")


class SeekerError(Exception):
    """Something the caller (a person or an AI) should be told in plain words."""


def genre_list():
    """[(key, display name, (min bpm, max bpm))] sorted by name."""
    return sorted(((k, g["name"], tuple(g["bpm"])) for k, g in GENRES.items()),
                  key=lambda g: g[1])


def resolve_genre(text):
    """'boom bap', 'Boom Bap' or 'boom_bap' -> genre key; None/'auto' -> None."""
    if not text or text.strip().lower() in ("auto", "any", "random"):
        return None
    def plain(s):
        return "".join(c for c in s.lower() if c.isalnum())

    want = plain(text)
    for key, name, _ in genre_list():
        if want in [plain(n) for n in [key, name] + list(GENRES[key].get("aka", ()))]:
            return key
    raise SeekerError("Unknown genre %r. Known: %s"
                      % (text, ", ".join(n for _, n, _ in genre_list())))


BALLAD_NAMES = {"jazzballad", "ballad", "balladjazz", "jazzballads"}


def resolve_key(text):
    """'A', 'a', 'Bb', 'F#' -> index into KEYS."""
    t = (text or "C").strip()
    t = t[:1].upper() + t[1:].lower()
    flats = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#"}
    t = flats.get(t, t)
    if t not in KEYS:
        raise SeekerError("Unknown key %r. Use one of %s (flats work too)."
                          % (text, ", ".join(KEYS)))
    return KEYS.index(t)


def _locked(method):
    @functools.wraps(method)
    def run(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return run


class Engine:
    def __init__(self, seed=None):
        self._lock = threading.RLock()
        self.seeker = Seeker(seed)
        self.history = []       # (pattern, previous steps, previous piano rolls)
        self.last_rolls = {}    # pattern -> {role: notes we last wrote to its piano roll}
        self.last_beat = None   # summary dict of the most recent beat
        self._fx_loader = None  # remembers where the mixer's effect slots are

    # ---- talking to FL -------------------------------------------------
    def heartbeat(self, wait=3.0):
        """Latest rack snapshot; waits a little on first use while the ports open."""
        deadline = time.time() + wait
        while True:
            hb = link.heartbeat()
            if hb or time.time() > deadline:
                return hb
            time.sleep(0.05)

    def _need_fl(self):
        hb = self.heartbeat()
        if not hb:
            raise SeekerError((link.problem() + ". " if link.problem() else "") + SETUP_HELP)
        if hb.get("version") != link.script_version():
            raise SeekerError("FL is running an older Pattern Seeker script. In FL: View > "
                              "Script output > Pattern Seeker tab > Reload script.")
        return hb

    def _ask(self, req, timeout=1.5):
        request_id = link.send(req)
        deadline = time.time() + timeout
        while time.time() < deadline:
            res = link.response(request_id)
            if res is not None:
                return res
            time.sleep(0.02)
        return None

    def _apply(self, req):
        res = self._ask(req, APPLY_TIMEOUT)
        if res is None:
            raise SeekerError("FL Studio didn't answer in time.")
        if not res.get("ok"):
            raise SeekerError(ERRORS.get(res.get("error"), "FL error: %s"
                                         % (res.get("detail") or res.get("error"))))
        return res

    # ---- status ----------------------------------------------------------
    def peek(self):
        """(heartbeat or None, problem text) without waiting; None while busy."""
        if not self._lock.acquire(blocking=False):
            return None
        try:
            return link.heartbeat(), link.problem()
        finally:
            self._lock.release()

    @property
    def can_go_back(self):
        return bool(self.history)

    @_locked
    def status(self):
        hb = self.heartbeat()
        if not hb:
            return {"connected": False,
                    "problem": (link.problem() + ". " if link.problem() else "") + SETUP_HELP}
        rolemap = map_rack(hb["channels"])
        by_index = {ch["index"]: role for role, ch in rolemap.items()}
        for ch in hb["channels"]:       # every channel that is some kit's part
            by_index.setdefault(ch["index"], detect_role(ch["name"]))
        return {
            "connected": True,
            "scriptCurrent": hb.get("version") == link.script_version(),
            "pattern": hb["pattern"], "patternName": hb.get("patternName", ""),
            "patternSteps": hb.get("patternSteps", 0),
            "tempo": round(hb["tempo"], 2), "playing": hb.get("playing", False),
            "channels": [dict(ch, role=by_index.get(ch["index"])) for ch in hb["channels"]],
            "canGoBack": bool(self.history),
            "lastBeat": self.last_beat,
        }

    # ---- NEW BEAT ------------------------------------------------------
    @_locked
    def new_beat(self, genre=None, key="C", scale="minor", bass=True, chords=True,
                 pad=True, play=True, set_tempo=False, new_pattern=False, tempo=None,
                 passing=False, build=False, guitar=True, drums=True):
        """tempo: an exact BPM to set FL to (wins over set_tempo).
        drums: False leaves the drums out (a breakdown); their channels are emptied.
        passing: end the progression on a passing diminished chord.
        build: first add a channel for every part of the genre's kit the rack lacks."""
        hb = self._need_fl()
        if tempo is not None:
            try:
                tempo = float(tempo)
            except (TypeError, ValueError):
                raise SeekerError("tempo must be a number of BPM, like 90.")
            if not 10 <= tempo <= 522:
                raise SeekerError("tempo must be between 10 and 522 BPM (FL's range).")
        genre_key = resolve_genre(genre)
        key_i = resolve_key(key)
        scale = (scale or "minor").strip().lower()
        if scale not in ("minor", "major"):
            raise SeekerError("scale must be 'minor' or 'major'.")
        # Auto genre stays in the project's tempo unless we may change it.
        # An exact tempo is always used, and steers an auto genre to one that fits it.
        if tempo is not None:
            beat = self.seeker.next(genre_key, tempo)
            beat.tempo, set_tempo = tempo, True
        else:
            beat = self.seeker.next(genre_key, None if (genre_key or set_tempo) else hb["tempo"])
        built = None
        if build:
            skip = [r for r, on in (("bass", bass), ("chords", chords), ("pad", pad),
                                    ("guitar", guitar)) if not on]
            built = self.build_rack(beat.genre, [r for r in kits.ROLES if r not in skip])
            hb = self._settled_rack(len(hb["channels"]) + len(built["added"]))
        # Only channels whose sound suits the genre play; other kits' drums and
        # basses are silenced in this pattern (`idle`).
        rolemap, idle = fit_rack(hb["channels"], beat.genre, strict=bool(build))
        wanted = [r for r in kits.parts(beat.genre) if r not in kits.optional(beat.genre)]
        keys_ch = rolemap.get("chords") if chords else None
        pad_ch = rolemap.get("pad") if pad else None
        guitar_ch = rolemap.get("guitar") if (guitar and beat.guitar) else None
        # With chords, a pad or a guitar everything follows one four-bar progression
        # and the 808 plays the root of whichever chord is sounding.
        prog = beat.chords["progs"][scale] if (keys_ch or pad_ch or guitar_ch) else None
        if prog and passing:
            prog = add_passing(prog)
        lanes, pitches = dict(beat.lanes), None
        # An upright or a bass guitar is written in its own register, two octaves
        # under the 808's, and no note leaves it.
        register = kits.bass_range(rolemap["bass"]["name"]) if "bass" in rolemap else None
        base = 36 if register else 60
        if not drums:
            lanes.update({r: [0] * len(v) for r, v in lanes.items() if r != "bass"})
        if not bass:
            del lanes["bass"]
        elif prog:
            lanes["bass"] = lanes["bass"] * (CYCLE // len(lanes["bass"]))
            pitches = {"bass": bass_pitches(beat.relative * (CYCLE // len(beat.relative)),
                                            key_i, scale, base, prog=prog)}
        else:
            pitches = {"bass": bass_pitches(beat.degrees, key_i, scale, base)}
        if pitches and register:
            pitches["bass"] = in_register(pitches["bass"], *register)
        tracks, missing = build_tracks(lanes, rolemap, pitches)
        if not tracks and not prog:
            raise SeekerError("No channel in the rack suits %s. Call new_beat with build=true "
                              "(or build_rack) to add its instruments, or name channels like "
                              "Kick, Snare, Hat, Bass, Piano, Pad." % beat.genre_name)
        for ch in idle:
            if bass or detect_role(ch["name"]) != "bass":   # bass off: basses are left alone
                tracks.append({"channel": ch["index"], "name": ch["name"], "role": "idle",
                               "bits": [], "vel": []})
        req = {"cmd": "apply", "tracks": tracks, "fill": True, "patternName": beat.name,
               "newPattern": new_pattern, "autoPlay": play,
               "tempo": beat.tempo if set_tempo else None,
               "minSteps": CYCLE if prog else 0}
        steps = 0 if new_pattern else hb.get("patternSteps", 0)
        total = max(CYCLE, ((steps + 15) // 16) * 16)
        rolls, played = [], {}      # played: part -> the channel it went to
        if keys_ch:
            notes = chord_notes(beat.chords["rhythm"], prog, key_i, scale,
                                beat.chords["voicing"])
            rolls.append((self._roll_key(keys_ch), keys_ch, pianoroll.tile(notes, total, CYCLE)))
            played["chords"] = keys_ch["name"]
        elif chords:
            missing = missing + ["chords"]
        if pad_ch:
            rolls.append((self._roll_key(pad_ch), pad_ch,
                          pianoroll.tile(pad_notes(prog, key_i, scale), total, CYCLE)))
            played["pad"] = pad_ch["name"]
        elif pad and "pad" in wanted:           # jazz, country: no pad to miss
            missing = missing + ["pad"]
        if guitar_ch:
            notes = chord_notes(beat.guitar["rhythm"], prog, key_i, scale,
                                beat.guitar["voicing"], beat.guitar["base"])
            rolls.append((self._roll_key(guitar_ch), guitar_ch,
                          pianoroll.tile(notes, total, CYCLE)))
            played["guitar"] = guitar_ch["name"]
        elif guitar and beat.guitar and "guitar" in wanted:
            missing = missing + ["guitar"]
        missing = [r for r in missing if r in wanted or r in ("chords",)]
        if not new_pattern:
            # Keys, pads and guitars of another kit that we wrote into this pattern
            # earlier are emptied, so only this beat's instruments play.
            now = {key for key, _, _ in rolls}
            by_key = {self._roll_key(ch): ch for ch in hb["channels"]}
            for key in self.last_rolls.get(hb["pattern"], {}):
                if key.startswith("part:") and key not in now and key in by_key:
                    rolls.append((key, by_key[key], []))
        if rolls and pianoroll.write_script(rolls[0][2]):
            req["pianoRoll"] = {"channel": rolls[0][1]["index"], "name": rolls[0][1]["name"]}
        else:
            rolls = []

        res = self._apply(req)
        pattern = res["pattern"]
        self.history.append((pattern, res["prev"], self.last_rolls.get(pattern)))
        del self.history[:-50]
        problems = self._run_rolls(rolls) if rolls else []
        if rolls:
            kept = dict(self.last_rolls.get(pattern, {}), **{k: n for k, _, n in rolls})
            self.last_rolls[pattern] = {k: n for k, n in kept.items() if n}
        lanes_by_channel = {}
        for role, ch in rolemap.items():
            # a lane that sits out (classical has no drums) only clears its channel
            if role in kits.STEP_ROLES and any(lanes.get(role) or ()):
                lanes_by_channel[role] = ch["name"]
        lanes_by_channel.update(played)
        self.last_beat = {
            "genre": beat.genre_name, "tag": beat.tag, "patternName": beat.name,
            "pattern": pattern, "key": "%s %s" % (KEYS[key_i], scale),
            "tempo": beat.tempo if set_tempo else round(hb["tempo"], 2),
            "progression": self._describe(prog, key_i, scale) if prog else None,
            "written": lanes_by_channel,
            "noChannelFor": missing,
            "warnings": list(res.get("warnings") or []),
            "problems": problems,     # piano rolls that couldn't be written
        }
        if built:
            self.last_beat["built"] = built
        return self.last_beat

    @staticmethod
    def _roll_key(channel):
        """How a beat's piano-roll part is remembered: by the channel it is on."""
        return "part:%d:%s" % (channel["index"], channel["name"])

    @staticmethod
    def _describe(prog, key, scale):
        """'1111666644445555' in C major -> ['C', 'Am', 'F', 'G'] (one per change),
        with the beats each chord lasts."""
        out = []
        for ch in prog:
            if out and out[-1][0] == ch:
                out[-1][1] += 1
            else:
                out.append([ch, 1])
        return [{"chord": chord_name(ch, prog, key, scale), "beats": beats} for ch, beats in out]

    # ---- free notes on any channel (solos, melodies) ----------------------
    MAX_PART_NOTES = 2000

    @_locked
    def write_part(self, channel, notes):
        """Write `notes` - [pitch, start beat, length in beats, velocity 1-127], with
        beats counted from 0 at the pattern start and any fraction allowed - into the
        piano roll of `channel` (its rack index from status, or its name). Replaces
        what an earlier write_part put there; anything else in that roll is kept."""
        return self._write_roll(channel, self._steps(notes))

    def clear_part(self, channel):
        """Take out of the selected pattern every note write_part (or a beat) put in
        `channel`'s piano roll; notes drawn by hand stay. back puts them back."""
        return self._write_roll(channel, [])

    def _write_roll(self, channel, steps):
        hb = self._need_fl()
        target = self._find_channel(hb["channels"], channel)
        if not pianoroll.write_script(steps):
            raise SeekerError("Couldn't write the piano-roll script (FL's Settings "
                              "folder is missing).")
        res = self._ask({"cmd": "pianoRoll", "pianoRoll": {
            "channel": target["index"], "name": target["name"]}})
        if res is None:
            link.send({"cmd": "closePianoRoll"})
            raise SeekerError("FL Studio didn't answer in time.")
        if res.get("pianoRoll"):
            link.send({"cmd": "closePianoRoll"})
            raise SeekerError(ERRORS.get(res["pianoRoll"], "Couldn't open the piano roll: %s"
                                         % res["pianoRoll"]))
        pattern = hb["pattern"]
        role = "ch:%d:%s" % (target["index"], target["name"])
        self.history.append((pattern, [], self.last_rolls.get(pattern)))
        del self.history[:-50]
        problems = self._run_rolls([(role, target, steps)])
        self.last_rolls[pattern] = dict(self.last_rolls.get(pattern, {}), **{role: steps})
        end = max((s + l for _, s, l, _ in steps), default=0) / 4.0
        return {"channel": target["name"], "pattern": pattern, "notes": len(steps),
                "beats": round(end, 3), "problems": problems,
                "canGoBack": bool(self.history)}

    def _steps(self, notes, what="notes"):
        """[[pitch, start beat, length in beats, velocity]] -> piano-roll steps, checked."""
        if not isinstance(notes, (list, tuple)) or not notes:
            raise SeekerError("%s must be a non-empty list of "
                              "[pitch, start beat, length in beats, velocity]." % what)
        if len(notes) > self.MAX_PART_NOTES:
            raise SeekerError("At most %d notes at a time." % self.MAX_PART_NOTES)
        steps = []
        for i, n in enumerate(notes):
            try:
                pitch, start, length = int(n[0]), float(n[1]), float(n[2])
                vel = int(n[3]) if len(n) > 3 else 100
            except (TypeError, ValueError, IndexError):
                raise SeekerError("note %d (%r) should be [pitch, start beat, length in "
                                  "beats, velocity]." % (i, n))
            if not 0 <= pitch <= 127:
                raise SeekerError("note %d: pitch %d is outside 0-127." % (i, pitch))
            if start < 0 or length <= 0 or start * 4 >= pianoroll.MAX_STEPS:
                raise SeekerError("note %d: start must be >= 0 (and under %d beats) and "
                                  "length > 0." % (i, pianoroll.MAX_STEPS // 4))
            steps.append((pitch, start * 4, length * 4, max(1, min(127, vel))))
        return steps

    @staticmethod
    def _find_channel(rack, channel):
        if isinstance(channel, str):
            want = channel.strip().lower()
            for ch in rack:             # a name wins: "808" is a channel, not index 808
                if ch["name"].lower() == want:
                    return ch
            if want.lstrip("-").isdigit():
                channel = int(want)
        if isinstance(channel, int) and not isinstance(channel, bool):
            for ch in rack:
                if ch["index"] == channel:
                    return ch
            # MCP clients turn the name "808" into the number 808 before it gets here
            # (the tool takes int | str), so a number that isn't an index may be a name.
            for ch in rack:
                if ch["name"].strip() == str(channel):
                    return ch
        elif isinstance(channel, str):
            want = channel.strip().lower()
            for ch in rack:
                if ch["name"].lower() == want:
                    return ch
        raise SeekerError("No channel %r. The rack has: %s" % (channel, ", ".join(
            "%d %s" % (ch["index"], ch["name"]) for ch in rack)))

    # ---- a whole rack for a genre -------------------------------------------
    @_locked
    def build_rack(self, genre, parts=None):
        """Add a channel for each part of `genre`'s kit (kits.py) that the rack has
        no channel for yet: drums, bass, keys, pad. Parts already there are kept."""
        genre_key = resolve_genre(genre)
        if not genre_key:
            raise SeekerError("build_rack needs a genre: %s"
                              % ", ".join(n for _, n, _ in genre_list()))
        wanted = self._parts(parts)
        hb = self._need_fl()
        # strict: a part counts as there only when its channel has the genre's own
        # kind of sound (or a plain name) - an 808 is no cello.
        have, _ = fit_rack(hb["channels"], genre_key, strict=True)
        out = {"genre": GENRES[genre_key]["name"], "added": [], "problems": [],
               "kept": {r: have[r]["name"] for r in wanted if r in have}}
        spec = kits.parts(genre_key)
        for role in wanted:
            # not in spec: the genre has no such part. optional: played, never built.
            if role in have or role not in spec or role in kits.optional(genre_key):
                continue
            choices = list(spec[role])
            self.seeker.rng.shuffle(choices)
            pick = None
            for sound in choices:
                installed = []
                for option in sound.options:
                    try:
                        sounds.resolve(option)
                        installed.append(option)
                    except sounds.SoundError:
                        pass                # not on this PC
                if installed:               # options are listed best first
                    pick = sound, self.seeker.rng.choice(installed[:3])
                    break
            if not pick:
                out["problems"].append("%s: none of its sounds are on this PC" % role)
                continue
            sound, option = pick
            _, color, volume = kits.CHANNELS[role]
            try:
                made = self.add_channel(option, name=sound.name, color=color, volume=volume)
            except SeekerError as e:        # FL itself is in the way: stop here
                out["problems"].append("%s: %s" % (role, e))
                return out
            out["added"].append({"part": role, "channel": made["channel"],
                                 "name": made["name"], "sound": made["sound"],
                                 "insert": made.get("insert")})
            out["problems"] += ["%s: %s" % (made["name"], w) for w in made["warnings"]
                                if w.startswith("not routed")]
        return out

    @staticmethod
    def _parts(parts):
        """['drums', 'pad'] -> the roles to build, in rack order; None = all."""
        if not parts:
            return list(kits.ROLES)
        drums = list(kits.DRUM_ROLES)
        alias = {"drums": drums, "keys": ["chords"], "piano": ["chords"], "808": ["bass"],
                 "open hat": ["openhat"], "hats": ["hat", "openhat"], "strings": ["pad"]}
        chosen = set()
        for part in parts:
            key = str(part).strip().lower()
            if key not in alias and key not in kits.ROLES:
                raise SeekerError("Unknown part %r. Use: drums, %s."
                                  % (part, ", ".join(kits.ROLES)))
            chosen.update(alias.get(key, [key]))
        return [r for r in kits.ROLES if r in chosen]

    def _settled_rack(self, channels, wait=3.0):
        """The heartbeat once it shows `channels` channels (it trails FL by a second)."""
        deadline = time.time() + wait
        while True:
            hb = self._need_fl()
            if len(hb["channels"]) >= channels or time.time() > deadline:
                return hb
            time.sleep(0.1)

    # ---- new channels, and shaping the ones there ---------------------------
    @_locked
    def list_sounds(self, search="", kind="all", limit=40):
        """Instruments and samples that can be loaded: {total, sounds: [{kind, id}]}."""
        try:
            found = sounds.search(search, kind)
        except sounds.SoundError as e:
            raise SeekerError(str(e))
        limit = max(1, min(int(limit or 40), 500))
        return {"total": len(found), "shown": min(limit, len(found)),
                "sounds": [{"kind": it["kind"], "id": it["id"]} for it in found[:limit]]}

    CUT_BASE = 1000     # cut groups of our own start here, clear of any the user set
    HAT_CHOKE = 999     # closed and open hats share one: the closed hat chokes the open

    @classmethod
    def _cut_group(cls, cut, item, name, index):
        """The cut group a new channel gets. None: a sample cuts itself (a group of
        its own) and hats share the choke group; an instrument gets none written (FL
        ticks Cut itself on new plugin channels itself, seen live on FLEX, and their
        chords still sound). True: as for a sample. False / 0: none. A number:
        that group."""
        if cut is None:
            cut = item["kind"] == "sample"
        if cut is True:
            low = (name or item.get("name") or "").lower()
            if re.search(r"\bhats?\b|hi-?hat|\bhh\b", low):
                return cls.HAT_CHOKE
            return cls.CUT_BASE + index
        return int(cut) if cut else None

    @_locked
    def add_channel(self, sound, name=None, color=None, volume=None, pan=None, show=False,
                    route=True, cut=None):
        """Load an instrument or a sample into a NEW channel at the end of the rack.

        FL itself opens the file (see sounds.py); we watch the rack for the channel
        to appear, then name and colour it and close the plugin window it opened.
        route: send it through its own mixer insert, named after it (route_channels).
        cut: "Cut itself" (see _cut_group). By default a sample's new note stops
        its last one, so tails don't stack; closed and open hats choke each other."""
        hb = self._need_fl()
        change = self._channel_change(name, color, volume, pan)
        try:
            item = sounds.resolve(sound)
            before = [ch["name"] for ch in hb["channels"]]
            group = self._cut_group(cut, item, change.get("name"), len(before))
            if group and item["kind"] != "sample":
                raise SeekerError("A cut group can only be written for a sample channel; "
                                  "set it on %s in FL (right-click > Cut itself)." % item["id"])
            sounds.open_in_fl(item, change.get("name"), group)
        except sounds.SoundError as e:
            raise SeekerError(str(e))
        deadline, rack = time.time() + LOAD_TIMEOUT, None
        while time.time() < deadline:
            now = link.heartbeat()
            if now and len(now["channels"]) > len(before):
                rack = now["channels"]
                break
            time.sleep(0.1)
        if rack is None:
            raise SeekerError("FL Studio didn't add a channel for %s within %d s (is a "
                              "dialog open in FL?)." % (item["id"], LOAD_TIMEOUT))
        new = rack[-1]      # FL appends; if the rack was reordered, find the newcomer
        for i, ch in enumerate(rack):
            if i >= len(before) or ch["name"] != before[i]:
                new = ch
                break
        if item.get("flex"):
            # The preset file carries neutral knobs. One preset on and back again
            # makes FLEX load the preset's own.
            ident = {"channel": new["index"], "name": new["name"]}
            for step in (1, -1):
                self._apply(dict(ident, cmd="plugin", presetStep=step, limit=0))
                self._preset_now(ident, wait=6.0)
        res = self._apply({"cmd": "channel", "channel": new["index"], "name": new["name"],
                           "set": change, "editor": bool(show)})
        info = res["channel"]
        rack_now = (res.get("state") or {}).get("channels") or []
        roles = {ch["index"]: role for role, ch in map_rack(rack_now).items()}
        out = {"channel": info["index"], "name": info["name"], "plugin": info.get("plugin", ""),
               "sound": item["id"], "kind": item["kind"], "role": roles.get(info["index"]),
               "cutGroup": group, "warnings": list(res.get("warnings") or [])}
        if route:
            try:
                done = self._route([dict(c, **info) if c["index"] == info["index"] else c
                                    for c in rack_now] or [info], [info["index"]])
                if done["routed"]:
                    out["insert"] = done["routed"][0]["insert"]
                out["warnings"] += done["warnings"]
            except SeekerError as e:
                out["warnings"].append("not routed to a mixer insert: %s" % e)
        return out

    # ---- EQ on the mixer inserts (CFilteR-01) ---------------------------------
    @_locked
    def eq(self, channel, bands, clear=True, insert=None):
        """Set CFilteR-01 on `channel`'s mixer insert: bands in real units
        ([{shape, freq, gain, q, slope, band?, on?}]). clear: every other band off.

        insert: EQ that mixer insert instead of a channel's (0 = the master).
        channel "master" means the master too, unless a rack channel has that name."""
        hb = self._need_fl()
        if insert is None and isinstance(channel, str) and channel.strip().lower() == "master" \
                and not any(c["name"].strip().lower() == "master" for c in hb["channels"]):
            insert = 0
        if insert is not None:
            if isinstance(insert, bool) or not isinstance(insert, int) or insert < 0:
                raise SeekerError("insert is a mixer insert number: 0 = the master, 1-125.")
            out = self._eq_insert(insert, None, bands, clear)
            out["channel"] = "Master" if insert == 0 else out.get("insertName")
            return out
        if channel is None:
            raise SeekerError("eq needs a channel (rack index or name) or an insert.")
        return self._eq_channel(self._find_channel(hb["channels"], channel), bands, clear)

    @_locked
    def mix_eq(self, genre, clear=True):
        """Give every part the genre's starting EQ (kits.eq_for) on its insert."""
        hb = self._need_fl()
        genre_key = resolve_genre(genre)
        if genre_key is None:
            raise SeekerError("mix_eq needs a genre (the EQ suits the genre's sounds).")
        rolemap, _ = fit_rack(hb["channels"], genre_key)
        out = {"genre": GENRES[genre_key]["name"], "channels": [], "problems": []}
        for role in kits.ROLES:
            ch = rolemap.get(role)
            bands = kits.eq_for(genre_key, role) if ch else []
            if not bands:
                continue
            try:
                done = self._eq_channel(ch, bands, clear)
                out["channels"].append(dict(done, part=role))
            except SeekerError as e:
                out["problems"].append("%s: %s" % (ch["name"], e))
        return out

    def _eq_channel(self, ch, bands, clear):
        insert = ch.get("insert")
        if not insert:
            raise SeekerError("%s plays straight into the master; route_channels gives it "
                              "an insert first." % ch["name"])
        return self._eq_insert(insert, ch["name"], bands, clear)

    def _eq_insert(self, insert, label, bands, clear):
        """CFilteR-01 on mixer insert `insert` (0 = master); label names the channel."""
        if not isinstance(bands, (list, tuple)):
            raise SeekerError("bands must be a list like [{\"shape\": \"low cut\", "
                              "\"freq\": 40}].")
        res = self._apply({"cmd": "mixer", "track": insert, "slots": True})
        slot = next((s for s, name, _ in res.get("slots", [])
                     if eq.PLUGIN.lower() in name.lower()), None)
        if slot is None:
            raise SeekerError("No %s on insert %d (%s). Put one in a slot of that insert."
                              % (eq.PLUGIN, insert, res.get("trackName", "")))
        try:
            rows, used = eq.band_sets(slot, bands)
        except eq.EqError as e:
            raise SeekerError(str(e))
        clears = eq.clear_sets(slot, used) if clear else []
        self._apply({"cmd": "mixer", "track": insert, "set": rows + clears})
        # FL hands a VST's new value back one request late: setting the same values
        # again returns what the plugin now holds, in its own words.
        back = self._apply({"cmd": "mixer", "track": insert, "set": rows})
        got = back.get("set", [])
        warnings = list(back.get("warnings") or [])
        # Seen live: a band read back at its old value, and (2026-11-20, a freshly
        # loaded CFilteR-01) FL's value said a setting took while the plugin's own
        # text showed it hadn't. So a setting counts as set only when both agree.
        wanted = {r[1]: r[2] for r in rows}
        for attempt in range(4):
            bad_text = eq.misread(bands, got)
            off = [r for r in rows
                   if r[1] in bad_text
                   or not any(g[1] == r[1] and abs(g[3] - wanted[r[1]]) < 1e-3 for g in got)]
            if not off:
                break
            if attempt == 3:
                warnings.append("%d settings didn't take on %s: %s. Run eq again, or set "
                                "them by hand." % (len(off), eq.PLUGIN, ", ".join(
                                    g[2] for g in got if g[1] in {r[1] for r in off})))
                break
            # send the whole of each band that's off: its parameters depend on each other
            redo = {r[1] // eq.PARAMS_PER_BAND for r in off}
            again_rows = [r for r in rows if r[1] // eq.PARAMS_PER_BAND in redo]
            self._apply({"cmd": "mixer", "track": insert, "set": again_rows})
            again = self._apply({"cmd": "mixer", "track": insert, "set": again_rows})
            fixed = {g[1]: g for g in again.get("set", [])}
            got = [fixed.get(g[1], g) for g in got]
        shown = eq.describe(got)
        return {"channel": label, "insert": insert, "insertName": res.get("trackName"),
                "slot": slot + 1, "bands": [shown.get("Band %d" % n, "") for n in sorted(used)],
                "warnings": warnings}

    # ---- effects ------------------------------------------------------------
    def _target_insert(self, hb, channel, insert, what):
        """(insert number, label) from a channel (name or index, "master") or an insert."""
        if insert is None and isinstance(channel, str) and channel.strip().lower() == "master" \
                and not any(c["name"].strip().lower() == "master" for c in hb["channels"]):
            insert = 0
        if insert is not None:
            if isinstance(insert, bool) or not isinstance(insert, int) or insert < 0:
                raise SeekerError("insert is a mixer insert number: 0 = the master, 1-125.")
            return insert, "Master" if insert == 0 else None
        if channel is None:
            raise SeekerError("%s needs a channel (rack index or name) or an insert." % what)
        ch = self._find_channel(hb["channels"], channel)
        if not ch.get("insert"):
            raise SeekerError("%s plays straight into the master; route_channels gives it "
                              "an insert first." % ch["name"])
        return ch["insert"], ch["name"]

    def _slots(self, insert):
        res = self._apply({"cmd": "mixer", "track": insert, "slots": True})
        return {s: name for s, name, _ in res.get("slots", [])}, res.get("trackName", "")

    @_locked
    def effects(self, search=""):
        """The effects FL's plugin menu offers (its Plugin database), by name."""
        names = fxmenu.plugins()
        words = search.lower().split()
        return [n for n in names if all(w in n.lower() for w in words)]

    @_locked
    def add_effect(self, plugin, channel=None, insert=None, slot=None):
        """Load an effect into a mixer insert's slot, through FL's plugin menu.

        plugin: a name from effects() (FL's Plugin database), e.g. "Fruity Reeverb 2".
        slot: 1-10, which must be empty; default the first empty one."""
        hb = self._need_fl()
        insert, label = self._target_insert(hb, channel, insert, "add_effect")
        plugin = self._effect_name(plugin)
        used, track_name = self._slots(insert)
        if slot is None:
            free = [s for s in range(fxmenu.SLOTS) if s not in used]
            if not free:
                raise SeekerError("All %d slots of insert %d are full." % (fxmenu.SLOTS, insert))
            slot = free[0] + 1
        elif not 1 <= int(slot) <= fxmenu.SLOTS:
            raise SeekerError("slot is 1-%d." % fxmenu.SLOTS)
        elif int(slot) - 1 in used:
            raise SeekerError("Slot %d of insert %d already holds %s." % (
                slot, insert, used[int(slot) - 1]))
        slot = int(slot)
        got, closed = self._in_mixer(insert, lambda loader: loader.load(
            insert, plugin, slot, fxmenu.expected()))
        return {"insert": insert, "insertName": track_name, "channel": label,
                "slot": slot, "plugin": got, "editorClosed": closed}

    def _in_mixer(self, insert, action):
        """Run `action(loader)` with insert selected in FL's mixer and FL in front.
        Plugin windows that open meanwhile are closed again. Returns (result, closed)."""
        self._apply({"cmd": "mixer", "track": insert, "select": True})
        before = self._song(show=[0]).get("visible", [])
        try:
            with fxmenu.MixerScreen() as screen:
                if not screen.find():
                    raise SeekerError("FL's mixer window isn't open (F9 opens it).")
                screen.forward()
                if self._fx_loader is None or self._fx_loader.screen.hwnd != screen.hwnd:
                    self._fx_loader = fxmenu.Loader(screen, self._song,
                                                    lambda i: self._slots(i)[0])
                self._fx_loader.screen = screen
                self._fx_loader.editors = screen.editors()
                was = screen.enlarge()      # a mixer too small to show its slots
                try:
                    got = action(self._fx_loader)
                    time.sleep(0.3)     # a plugin's window opens a moment after it loads
                    closed = screen.close_new(self._fx_loader.editors) > 0
                finally:
                    screen.restore(was)
        except fxmenu.MenuError as e:
            raise SeekerError(str(e))
        finally:
            if 0 not in before:
                self._song(hide=[0])
        return got, closed

    def _effect_name(self, plugin):
        names = fxmenu.plugins()
        match = [n for n in names if n.lower() == str(plugin).strip().lower()]
        if not match:
            near = [n for n in names if all(w in n.lower() for w in str(plugin).lower().split())]
            raise SeekerError("No effect %r in FL's Plugin database.%s" % (
                plugin, " Did you mean: %s?" % ", ".join(near[:8]) if near else
                " effects() lists them."))
        return match[0]

    @_locked
    def remove_effect(self, slot, channel=None, insert=None):
        """Delete an effect from a mixer insert. slot: its number (1-10) or its name."""
        hb = self._need_fl()
        insert, label = self._target_insert(hb, channel, insert, "remove_effect")
        s, plugin, track_name = self._fx_slot(insert, slot)
        self._in_mixer(insert, lambda loader: loader.remove(insert, s + 1))
        return {"insert": insert, "insertName": track_name, "channel": label,
                "slot": s + 1, "removed": plugin}

    @_locked
    def replace_effect(self, slot, plugin, channel=None, insert=None):
        """Swap an effect for another in the same slot (the chain's order is kept).
        slot: its number (1-10) or the current plugin's name."""
        hb = self._need_fl()
        insert, label = self._target_insert(hb, channel, insert, "replace_effect")
        plugin = self._effect_name(plugin)
        s, old, track_name = self._fx_slot(insert, slot)
        got, closed = self._in_mixer(insert, lambda loader: loader.replace(
            insert, s + 1, plugin, fxmenu.expected()))
        return {"insert": insert, "insertName": track_name, "channel": label, "slot": s + 1,
                "replaced": old, "plugin": got, "editorClosed": closed}

    # How hard a sidechain ducks: Fruity Limiter's compressor, values read back live
    # (threshold 0.2 = -22 dB, ratio 0.8 = 4.6:1, attack 0.05 = 0.73 ms,
    # release 0.55 = 118 ms).
    DUCK = {"light": {"Comp threshold": 0.3, "Comp ratio": 0.7},
            "medium": {"Comp threshold": 0.2, "Comp ratio": 0.8},
            "heavy": {"Comp threshold": 0.1, "Comp ratio": 0.9}}
    DUCK_SHAPE = {"Comp attack time": 0.05, "Comp release time": 0.55, "Comp knee": 0.6}

    @_locked
    def sidechain(self, channel, by, depth="medium", release=None):
        """Duck `channel` (e.g. the 808) whenever `by` (e.g. the Kick) hits.

        A route from by's insert at level 0 (FL's own "Sidechain to this track":
        no audio, only the key), a Fruity Limiter on channel's insert (the one there,
        else a new one at the end of the chain) keyed from it, and its compressor set.
        depth: light, medium or heavy. release: 0-1 on the Limiter's scale (0.55 = 118 ms)."""
        hb = self._need_fl()
        target, label = self._target_insert(hb, channel, None, "sidechain")
        source, src_label = self._target_insert(hb, by, None, "sidechain")
        if source == target:
            raise SeekerError("A channel can't duck itself.")
        if str(depth).lower() not in self.DUCK:
            raise SeekerError("depth is light, medium or heavy.")
        self._apply({"cmd": "mixer", "sends": [[source, target, 0.0, True]]})
        into = self._apply({"cmd": "mixer", "routesInto": target}).get("routesInto", [])
        sources = sorted(r[0] for r in into)
        if source not in sources:
            raise SeekerError("FL didn't make the sidechain route from %s to %s." %
                              (src_label, label))
        number = sources.index(source) + 1      # FL numbers a track's inputs in order
        used, _ = self._slots(target)
        slot = next((s for s, n in sorted(used.items())
                     if n.replace(" ", "").lower() == "fruitylimiter"), None)
        added = slot is None
        if added:
            slot = self.add_effect("Fruity Limiter", insert=target)["slot"] - 1
        self._in_mixer(target, lambda loader: loader.set_sidechain(slot + 1, number))
        params = dict(self.DUCK[str(depth).lower()], **self.DUCK_SHAPE)
        if release is not None:
            params["Comp release time"] = float(release)
        done = self.set_fx(slot + 1, params, insert=target)
        return {"channel": label, "insert": target, "by": src_label, "from": source,
                "sidechainInput": number, "slot": slot + 1, "limiterAdded": added,
                "set": done["set"], "warnings": done["warnings"]}

    def _fx_slot(self, insert, slot):
        """Slot index (0-9) on an insert from a slot number (1-10) or a plugin name."""
        used, track_name = self._slots(insert)
        if isinstance(slot, int) and not isinstance(slot, bool):
            if slot - 1 not in used:
                raise SeekerError("Slot %d of insert %d (%s) is empty." % (slot, insert, track_name))
            return slot - 1, used[slot - 1], track_name
        want = str(slot or "").strip().lower()
        hits = [(s, n) for s, n in sorted(used.items()) if want and want in n.lower()]
        if not hits:
            raise SeekerError("No effect %r on insert %d (%s); it holds: %s." % (
                slot, insert, track_name, ", ".join(used.values()) or "nothing"))
        return hits[0][0], hits[0][1], track_name

    @_locked
    def fx_params(self, slot, channel=None, insert=None, search="", limit=60):
        """An effect's parameters on a channel's insert: index, name, value 0-1, text."""
        hb = self._need_fl()
        insert, label = self._target_insert(hb, channel, insert, "fx_params")
        s, plugin, track_name = self._fx_slot(insert, slot)
        res = self._apply({"cmd": "mixer", "track": insert,
                           "params": [s, str(search or ""), int(limit)]})
        return {"insert": insert, "insertName": track_name, "slot": s + 1, "plugin": plugin,
                "params": [r for r in res.get("params", []) if not str(r[1]).startswith("MIDI CC #")],
                "warnings": res.get("warnings", [])}

    @_locked
    def set_fx(self, slot, params, channel=None, insert=None):
        """Set an effect's parameters: {name or index: value 0-1}. Returns each one as
        the plugin then shows it (FL hands a VST's new value back one request late,
        so the values are sent twice and the second answer is reported)."""
        hb = self._need_fl()
        insert, label = self._target_insert(hb, channel, insert, "set_fx")
        s, plugin, track_name = self._fx_slot(insert, slot)
        if not isinstance(params, dict) or not params:
            raise SeekerError("params is {parameter name or index: value 0-1}.")
        rows = []
        for key, value in params.items():
            k = int(key) if isinstance(key, int) or str(key).isdigit() else str(key)
            try:
                rows.append([s, k, max(0.0, min(1.0, float(value)))])
            except (TypeError, ValueError):
                raise SeekerError("%s: value must be a number from 0 to 1." % key)
        first = self._apply({"cmd": "mixer", "track": insert, "set": rows})
        back = self._apply({"cmd": "mixer", "track": insert, "set": rows}) if first.get("set") \
            else first
        return {"insert": insert, "insertName": track_name, "channel": label, "slot": s + 1,
                "plugin": plugin, "set": [r[1:] for r in back.get("set", [])],
                "warnings": back.get("warnings", [])}

    @_locked
    def send(self, bus, channels=None, inserts=None, level=None, on=True, color="#5A5A6A"):
        """Send channels' inserts to an FX bus (a reverb or delay return), keeping
        their route to the master.

        bus: an insert number, or a name: an insert already called that, else the
        first free insert (default name, nobody routed to it), which gets the name.
        level: the send knob, 0-1 (FL's own scale; None keeps it).
        on: False takes the sends away again."""
        if not channels and not inserts:
            raise SeekerError("send needs channels (names or indexes) or inserts.")
        made = False
        if isinstance(bus, int) and not isinstance(bus, bool):
            target = bus
        elif str(bus).strip().isdigit():
            target = int(str(bus).strip())
        else:
            # named: that insert, else a free one, else a new one (the mixer grows)
            target, made = self._bus(str(bus).strip(), color,
                                     avoid=[int(t) for t in inserts or []])
        # after the bus, since a new insert renumbers the last one
        rack = self._need_fl()["channels"]
        sources = []
        for c in channels or []:
            ch = self._find_channel(rack, c)
            if not ch.get("insert"):
                raise SeekerError("%s plays straight into the master; route_channels gives it "
                                  "an insert first." % ch["name"])
            sources.append((ch["insert"], ch["name"]))
        for t in inserts or []:
            sources.append((int(t), None))
        names = self._insert_names()
        if target in [s for s, _ in sources]:
            raise SeekerError("An insert can't send to itself (insert %d)." % target)
        out = self._apply({"cmd": "mixer", "sends": [[s, target, level, bool(on)]
                                                      for s, _ in sources]})
        back = {r[0]: r for r in out.get("sends", [])}
        rows = [{"from": label or "Insert %d" % s, "insert": s, "on": back.get(s, [0, 0, False])[2],
                 "level": back.get(s, [0, 0, False, None])[3]} for s, label in sources]
        name = names[target - 1] if 0 < target <= len(names) and not made else str(bus)
        return {"bus": target, "busName": name, "created": made, "sends": rows,
                "warnings": out.get("warnings", [])}

    # ---- buses and levels -----------------------------------------------------
    def _insert_names(self):
        res = self._ask({"cmd": "mixer", "names": self.MIXER_INSERTS}, timeout=4.0)
        if res is None or "names" not in res:
            raise SeekerError("FL Studio didn't list its mixer inserts.")
        # FL lists one track past the last insert, unnamed: not an insert
        return [n for n in res["names"]][:max(0, len(res["names"]) - 1)] \
            if res["names"] and res["names"][-1] == "" else res["names"]

    def _new_insert(self):
        """Add an empty mixer insert (Mixer options > Insert one) and return its
        number. It goes in before the last insert; routes follow their tracks."""
        before = self._insert_names()
        last = len(before)
        self._in_mixer(last, lambda loader: fxmenu.insert_track(loader))
        after = self._insert_names()
        if len(after) != len(before) + 1:
            if len(after) < len(before):
                self._song(undo=1)
            raise SeekerError("Adding a mixer insert didn't work (FL now has %d, had %d)."
                              % (len(after), len(before)))
        if after[last - 1] != "Insert %d" % last:
            raise SeekerError("The new mixer insert isn't where it should be.")
        return last

    def _bus(self, name, color=None, avoid=()):
        """The insert called `name`; else a free one (default name, no channel on it),
        else a new one. Named and coloured."""
        names = self._insert_names()
        found = next((t for t, n in enumerate(names, 1)
                      if n.strip().lower() == name.strip().lower()), None)
        if found:
            return found, False
        used = {c.get("insert") for c in self._need_fl()["channels"]} | set(avoid)
        free = next((t for t, n in enumerate(names, 1)
                     if n.strip() == "Insert %d" % t and t not in used), None)
        if free is None:
            free = self._new_insert()
        field = {"cmd": "mixer", "track": free, "name": name}
        if color:
            field["color"] = self._channel_change(None, color, None, None)["color"]
        self._apply(field)
        return free, True

    MEASURE_SECONDS = 4.0       # how long a level is listened to (tests shorten it)
    MEASURE_SKIP = 0.35         # the meters spike as the transport starts: ignore that

    def _measure(self, inserts, bar, seconds=None):
        """Play the song from `bar` and read the inserts' meters: {insert: (peak dB,
        average dB)}. The average is of FL's peak meter, sampled ~50 times a second:
        not RMS, but it moves with how loud a part sounds, which peaks don't."""
        import math
        self._ask({"cmd": "meter", "play": True, "bar": int(bar)}, 2.0)
        seconds = self.MEASURE_SECONDS if seconds is None else seconds * self.MEASURE_SECONDS / 4.0
        sums = {i: [0.0, 0.0, 0] for i in inserts}
        start = time.time()
        try:
            while time.time() - start < seconds + self.MEASURE_SKIP:
                res = self._ask({"cmd": "meter", "inserts": list(inserts)}, 1.0)
                if not res or time.time() - start < self.MEASURE_SKIP:
                    continue
                for i, left, right in res.get("peaks", []):
                    level = max(left, right)
                    sums[i][0] = max(sums[i][0], level)
                    sums[i][1] += level
                    sums[i][2] += 1
        finally:
            self._ask({"cmd": "meter", "play": False}, 2.0)

        def db(x):
            return round(20 * math.log10(x), 1) if x > 1e-6 else None
        return {i: (db(p), db(total / n) if n else None) for i, (p, total, n) in sums.items()}

    def _busiest_bar(self, inserts):
        """Where the drums play hardest: a short listen at a few points of the song."""
        song = self._song()
        bars = max(1, int(song.get("songTicks", 0) // max(1, song.get("ticksPerBar", 384))) + 1)
        best, where = None, 1
        for frac in (0.15, 0.35, 0.55, 0.75):
            bar = max(1, int(bars * frac))
            got = self._measure(inserts, bar, 1.5)
            level = max((a for p, a in got.values() if a is not None), default=None)
            if level is not None and (best is None or level > best):
                best, where = level, bar
        return where

    DRUM_KINDS = ("kick", "snare", "clap", "hat", "perc")
    # the bus chain, values on each plugin's own scale (read back live 2026-11-29):
    # Fullerton Bus Compressor ratio 0.5 = 4:1, attack 0.8 = 10 ms, release 1.0 = Auto,
    # threshold 0..1 = -20..+20 dBu where dBFS ~ dBu - 22; Fruity Limiter Gain
    # 0.5 = 0 dB, +3.62 dB per 0.1 above it; ceiling 0.49 = -0.3 dB
    BUS_GLUE = ("Fullerton Bus Compressor", {"Ratio": 0.5, "Attack": 0.8, "Release": 1.0,
                                             "Makeup": 0.0, "Mix": 1.0, "Sidechain HPF": 0.0})
    BUS_CLIP = ("Fruity Soft Clipper", {})          # shaves the hits' tips so the body can rise
    BUS_CEILING = ("Fruity Limiter", {"Limiter ceiling": 0.49, "Gain": 0.5})
    BUS_EQ = [{"shape": "low cut", "freq": 30, "slope": 24},
              {"shape": "bell", "freq": 400, "gain": -1.5, "q": 1.2}]

    @_locked
    def drum_bus(self, channels=None, name="Drums", bar=None, glue=3.0, lift=1.0, learn=True):
        """Put the drums through one insert and make them sit: every drum channel
        routed into the bus instead of the master (its reverb sends and sidechain
        keys stay), then CFilteR-01, the Fullerton Bus Compressor and Fruity Limiter
        (makeup gain under a -0.3 dB ceiling) on the bus.

        learn: play the song and set the bus by its meters: the compressor's
        threshold until the bus loses about `glue` dB on average, then the makeup
        until the drums sit `lift` dB over the loudest part of the band. bar: where
        to listen (default: the busiest spot, found by listening). FL plays audio
        while it measures."""
        hb = self._need_fl()
        rack = hb["channels"]
        if channels:
            drums = [self._find_channel(rack, c) for c in channels]
        else:
            drums = [c for c in rack if mixplan.kind_of(c["name"], None) in self.DRUM_KINDS]
        drums = [c for c in drums if c.get("insert")]
        if not drums:
            raise SeekerError("No drum channel with its own insert (route_channels first).")
        bus, made = self._bus(name, "#B04A3A", avoid=[c["insert"] for c in drums])
        sends = []
        for c in drums:
            sends += [[c["insert"], bus, None, True], [c["insert"], 0, None, False]]
        self._apply({"cmd": "mixer", "sends": sends})
        off_master = [c["name"] for c in drums
                      if any(r[0] == 0 for r in self._apply(
                          {"cmd": "mixer", "routesOf": c["insert"]}).get("routesOf", []))]
        out = {"bus": bus, "busName": name, "created": made,
               "drums": [{"channel": c["name"], "insert": c["insert"]} for c in drums],
               "warnings": ["%s still goes to the master too" % n for n in off_master]}
        if self._has_effect(bus, CFILTER) is None:
            self.add_effect(CFILTER, insert=bus)
        self.eq(None, self.BUS_EQ, insert=bus)
        glue_slot, _ = self._ensure_effect(bus, *self.BUS_GLUE)
        clip_slot, _ = self._ensure_effect(bus, *self.BUS_CLIP)
        ceil_slot, _ = self._ensure_effect(bus, *self.BUS_CEILING)
        if not glue_slot < clip_slot < ceil_slot:
            out["warnings"].append("The bus chain isn't in order (EQ, compressor, clipper, "
                                   "limiter); move the slots in FL.")
        if not learn:
            return out
        band = [c["insert"] for c in rack if c.get("insert") and c not in drums
                and "808" not in c["name"]          # its sub peaks aren't what's heard
                and mixplan.kind_of(c["name"], None) in ("keys", "bass", "strings", "brass",
                                                          "pad", "guitar", "lead")]
        listen = [bus] + band
        where = bar or self._busiest_bar([bus])
        # 1. the bus without the compressor, then with it, lowering the threshold
        self.set_fx(glue_slot, {"Bypass": 1.0}, insert=bus)
        dry = self._measure(listen, where)
        self.set_fx(glue_slot, {"Bypass": 0.0}, insert=bus)
        peak, avg = dry[bus]
        if avg is None:
            raise SeekerError("The drum bus is silent at bar %d: give a bar where the drums play."
                              % where)
        # The meter's average barely moves while the hits pass a 10 ms attack, so the
        # threshold has to go well under it (seen live: 1 dB after four timid steps).
        thresh_dbfs = avg - glue - 4                   # a first guess under the average
        steps = []
        for attempt in range(6):
            thresh_dbfs = max(-42.0, min(-2.0, thresh_dbfs))
            value = max(0.0, min(1.0, 0.5 + (thresh_dbfs + 22) / 40.0))
            self.set_fx(glue_slot, {"Threshold": value}, insert=bus)
            wet = self._measure([bus], where, 3.0)[bus]
            reduction = avg - wet[1] if wet[1] is not None else 0.0
            steps.append({"threshold": round(thresh_dbfs + 22, 1), "reduction": round(reduction, 1)})
            if abs(reduction - glue) <= 0.75:
                break
            thresh_dbfs += max(-6.0, min(6.0, (reduction - glue) * 2.0))
        # 2. makeup: the drums `lift` dB over the band's loudest part, under the ceiling
        ref = max((dry[i][1] for i in band if dry.get(i) and dry[i][1] is not None),
                  default=None)
        makeup, final = 0.0, self._measure(listen, where, 3.0)
        if ref is not None:
            for attempt in range(3):                    # the ceiling eats some of each step
                short = ref + lift - final[bus][1] if final[bus][1] is not None else 0.0
                if abs(short) <= 0.75:
                    break
                makeup = max(0.0, min(12.0, makeup + short))
                self.set_fx(ceil_slot, {"Gain": 0.5 + makeup / 36.2}, insert=bus)
                final = self._measure(listen, where, 3.0)
        glued = avg - (steps[-1]["reduction"] if steps else 0.0)     # after the compressor
        gained = (final[bus][1] if final[bus][1] is not None else glued) - glued
        out.update({"bar": where, "before": {"peak": peak, "average": avg},
                    "glue": steps, "makeup": round(makeup, 1),
                    "after": {"peak": final[bus][0], "average": final[bus][1]},
                    "bandLoudest": ref,
                    # what the clipper and limiter took back of the makeup, on average
                    "limiting": round(max(0.0, makeup - gained), 1)})
        if out["limiting"] > 6:
            out["warnings"].append("The clipper and limiter take about %.0f dB back: the kit "
                                   "may sound squashed. Ask for less lift." % out["limiting"])
        return out

    # ---- the whole mix -------------------------------------------------------
    def _has_effect(self, insert, plugin):
        """Slot number (1-10) of `plugin` on an insert, or None."""
        used, _ = self._slots(insert)
        return next((s + 1 for s, n in sorted(used.items())
                     if mixplan.same_plugin(n, plugin)), None)

    def _ensure_effect(self, insert, plugin, params):
        """`plugin` on the insert (the one there, else a new one), set to `params`."""
        slot = self._has_effect(insert, plugin)
        added = slot is None
        if added:
            slot = self.add_effect(plugin, insert=insert)["slot"]
        if params:
            self.set_fx(slot, params, insert=insert)
        return slot, added

    @_locked
    def mix(self, genre, eq=True, fx=True, master=True, dry_run=False, drum_bus=True):
        """Set up the mixer for a genre, whatever is on the inserts already:
        every channel on its own insert with CFilteR-01 (added where missing), the
        genre's EQ, insert effects (clipping, saturation, CF-76 / CF-2A compression),
        reverb and echo buses with sends, sidechains (the 808 ducking under the kick),
        and the master (CFilteR-01, a gentle EQ, a limiter). Effects already there are
        reused, never removed. dry_run: only say what it would do."""
        hb = self._need_fl()
        key = resolve_genre(genre)
        if key is None:
            raise SeekerError("mix needs a genre from list_genres (the plan suits the genre).")
        plan = mixplan.plan_for(key)
        rack = hb["channels"]
        rolemap, _ = fit_rack(rack, key)
        roles = {ch["index"]: role for role, ch in rolemap.items() if ch}
        chans = []
        for c in rack:
            if c["name"].strip().lower() == "sampler" and not c.get("insert") \
                    and c["index"] not in roles:
                continue            # FL's own empty first channel
            chans.append(dict(c, kind=mixplan.kind_of(c["name"], roles.get(c["index"]))))
        out = {"genre": GENRES[key]["name"], "family": mixplan.family_of(key),
               "channels": [{"channel": c["name"], "kind": c["kind"], "insert": c.get("insert")}
                            for c in chans], "done": [], "problems": []}
        sends = []
        for bus, ((plugin, params), levels) in plan["buses"].items():
            members = [(c, levels[c["kind"]]) for c in chans if c["kind"] in levels]
            if members:
                sends.append((bus, plugin, params, members))
        chains = []
        rules = [r + (None,) for r in plan["sidechain"]]
        if not any(r[0] == "bass" for r in rules):
            # an 808 always breathes with the kick; a bass guitar playing runs doesn't
            rules.append(("bass", "kick", "light", "808"))
        for (target, source, depth, named) in rules:
            src = next((c for c in chans if c["kind"] == source), None)
            for c in chans:
                if src and c["kind"] == target and c is not src and                         (named is None or named in c["name"]):
                    chains.append((c, src, depth))
        if dry_run:
            out["plan"] = {
                "inserts": {c["name"]: ["CFilteR-01"] + [p for p, _ in plan["inserts"].get(
                    c["kind"], [])] for c in chans},
                "buses": {bus: {"effect": plugin, "sends": {c["name"]: lvl for c, lvl in m}}
                          for bus, plugin, params, m in sends},
                "sidechain": ["%s ducks under %s (%s)" % (c["name"], s["name"], d)
                              for c, s, d in chains],
                "master": ["CFilteR-01"] + [p for p, _ in plan["master"]] if master else [],
                "drumBus": [c["name"] for c in chans if c["kind"] in self.DRUM_KINDS]
                if drum_bus and plan.get("drum_bus", True) else []}
            return out

        def step(label, call):
            try:
                result = call()
                out["done"].append(label)
                return result
            except SeekerError as e:
                out["problems"].append("%s: %s" % (label, e))
                return None

        unrouted = [c for c in chans if not c.get("insert")]
        if unrouted:
            routed = step("route %d channels" % len(unrouted),
                          lambda: self.route_channels([c["index"] for c in unrouted]))
            got = {r["index"]: r["insert"] for r in (routed or {}).get("routed", [])}
            for c in chans:
                c["insert"] = c.get("insert") or got.get(c["index"])
        chans = [c for c in chans if c.get("insert")]
        for c in chans:
            if self._has_effect(c["insert"], CFILTER) is None:
                step("CFilteR-01 on %s" % c["name"],
                     lambda c=c: self.add_effect(CFILTER, insert=c["insert"]))
        if eq:
            done = step("EQ", lambda: self.mix_eq(key))
            out["problems"] += (done or {}).get("problems", [])
            for c in chans:         # the parts no beat role covers: by kind
                bands = mixplan.eq_for_channel(c["name"], c["kind"])
                if bands and c["index"] not in roles:
                    step("EQ on %s" % c["name"], lambda c=c, b=bands: self.eq(c["index"], b))
        if fx:
            for c in chans:
                for plugin, params in plan["inserts"].get(c["kind"], []):
                    step("%s on %s" % (plugin, c["name"]),
                         lambda c=c, p=plugin, v=params: self._ensure_effect(c["insert"], p, v))
            for bus, plugin, params, members in sends:
                made = None
                for level in sorted({lvl for _, lvl in members}, reverse=True):
                    names = [c["index"] for c, lvl in members if lvl == level]
                    made = step("send to %s" % bus, lambda n=names, l=level:
                                self.send(bus, channels=n, level=l)) or made
                if made:
                    step("%s on the %s bus" % (plugin, bus),
                         lambda b=made["bus"], p=plugin, v=params:
                         self._ensure_effect(b, p, v))
            for c, src, depth in chains:
                step("%s ducks under %s" % (c["name"], src["name"]),
                     lambda c=c, s=src, d=depth: self.sidechain(c["index"], s["index"], d))
        drums = [c for c in chans if c["kind"] in self.DRUM_KINDS]
        if fx and drum_bus and plan.get("drum_bus", True) and len(drums) > 1:
            done = step("drum bus", lambda: self.drum_bus([c["index"] for c in drums]))
            if done:
                out["drumBus"] = {k: done.get(k) for k in ("bus", "bar", "glue", "makeup",
                                                           "before", "after", "limiting")}
                out["problems"] += done.get("warnings", [])
        if master:
            if self._has_effect(0, CFILTER) is None:
                step("CFilteR-01 on the master", lambda: self.add_effect(CFILTER, insert=0))
            step("master EQ", lambda: self.eq(None, mixplan.MASTER_EQ, insert=0))
            for plugin, params in plan["master"]:
                step("%s on the master" % plugin,
                     lambda p=plugin, v=params: self._ensure_effect(0, p, v))
        return out

    # ---- mixer routing ------------------------------------------------------
    MIXER_INSERTS = 125     # FL 2026: inserts 1-125 (0 is the master)

    _rack_screen = staticmethod(rack.rack_screen)      # tests swap in a fake

    @_locked
    def cut_itself(self, channels=None):
        """Tick "Cut itself" on channels that already exist (right-click > Cut itself
        in the channel rack, clicked by mouse: FL's API can't set a cut group).

        channels: names or rack indexes. Default: every sample channel (FL shows no
        plugin on them). An instrument is only done when named: cutting itself makes
        FL ticks it on new plugin channels by itself anyway. A channel already ticked
        is left alone, never switched off."""
        hb = self._need_fl()
        chans = hb["channels"]
        if channels:
            targets = [self._find_channel(chans, c) for c in channels]
        else:
            targets = [c for c in chans if not c.get("plugin")]
        names = [c["name"] for c in chans]
        twice = sorted({c["name"] for c in targets if names.count(c["name"]) > 1})
        if twice:
            raise SeekerError("More than one channel is called %s: the rack's hints can't "
                              "tell them apart. Rename them first." % ", ".join(twice))
        out = {"set": [], "already": [], "problems": [],
               "skipped": [c["name"] for c in chans if c.get("plugin") and c not in targets]}
        before = self._song(show=[1]).get("visible", [])
        try:
            with self._rack_screen() as screen:
                if not screen.find():
                    raise SeekerError("FL's channel rack isn't open (F6 opens it).")
                screen.forward()
                cutter = rack.Cutter(screen, self._song)
                for c in targets:
                    try:
                        out[cutter.cut_itself(c["name"], names)].append(c["name"])
                    except rack.RackError as e:
                        out["problems"].append("%s: %s" % (c["name"], e))
        except playlist.PlaylistError as e:
            raise SeekerError(str(e))
        finally:
            if 1 not in before:
                self._song(hide=[1])
        return out

    @_locked
    def route_channels(self, channels=None, reroute=False):
        """Give channels their own mixer insert, named and coloured after the channel.

        channels: rack indexes or names; default every channel still going straight
        to the master. reroute: also move channels that already have an insert."""
        hb = self._need_fl()
        rack = hb["channels"]
        if channels:
            picked = [self._find_channel(rack, c)["index"] for c in channels]
        else:
            picked = [c["index"] for c in rack]
        if not reroute:
            picked = [i for i in picked if not rack[i].get("insert")]
        if not picked:
            return {"routed": [], "kept": [{"channel": c["name"], "insert": c.get("insert")}
                                           for c in rack if c.get("insert")], "warnings": []}
        return self._route(rack, picked)

    def _route(self, rack, picked, grow=True):
        """Route rack channels `picked` (indexes) to free inserts.

        An insert is taken when a channel already plays through it or the user gave
        it a name. Each channel gets, in order of preference: a free-standing insert
        named like it (a template's labelled insert), insert N for rack index N, then
        the lowest free insert. With none left, the mixer grows by as many as it
        lacks (grow)."""
        res = self._ask({"cmd": "mixer", "names": self.MIXER_INSERTS}, timeout=4.0)
        if res is None or "names" not in res:
            raise SeekerError("FL Studio didn't list its mixer inserts (reload the Pattern "
                              "Seeker script in FL: it needs version 16 or newer).")
        names = res["names"]
        by_index = {c["index"]: c for c in rack}
        routed_to = {c.get("insert") for c in rack if c["index"] not in picked} - {0, None}
        named = {t for t, n in enumerate(names, 1) if n.strip() != "Insert %d" % t}
        taken = set(routed_to)
        spots = {}
        # 1: a labelled insert nobody plays through, waiting for this channel
        for i in picked:
            want = by_index[i]["name"].strip().lower()
            spot = next((t for t, n in enumerate(names, 1)
                         if n.strip().lower() == want and t not in taken), None)
            if spot is not None:
                spots[i] = spot
                taken.add(spot)

        def free(t):
            return 1 <= t <= len(names) and t not in taken and t not in named
        # 2: insert N for rack index N. A project starts with FL's Sampler at index
        #    0, so the first instrument added lands on insert 1 (the user's way).
        for i in picked:
            if i not in spots and free(i):
                spots[i] = i
                taken.add(i)
        # 3: the lowest free insert
        short = 0
        for i in picked:
            if i not in spots:
                spot = next((t for t in range(1, len(names) + 1) if free(t)), None)
                if spot is None:
                    short += 1
                    continue
                spots[i] = spot
                taken.add(spot)
        if short:
            # FL 2026's mixer is as long as the project made it: grow it (Mixer
            # options > Insert one) and plan again, since new inserts renumber the last
            if not grow:
                raise SeekerError("Every mixer insert is in use or named.")
            for _ in range(short):
                self._new_insert()
            return self._route(self._need_fl()["channels"], picked, grow=False)
        routes, out = [], []
        for i in picked:
            ch = by_index[i]
            routes.append([i, spots[i], ch["name"], ch.get("color")])
        res = self._apply({"cmd": "mixer", "routes": routes})
        for ch_i, insert, label in res.get("routes", []):
            out.append({"channel": by_index[ch_i]["name"], "index": ch_i, "insert": insert,
                        "insertName": label})
        return {"routed": out, "warnings": list(res.get("warnings") or [])}

    @staticmethod
    def _channel_change(name, color, volume, pan):
        change = {}
        if name is not None and str(name).strip():
            change["name"] = str(name).strip()
        if color is not None and str(color).strip():
            text = str(color).strip().lstrip("#")
            try:
                if len(text) != 6:
                    raise ValueError
                change["color"] = int(text, 16)
            except ValueError:
                raise SeekerError("color must look like #RRGGBB, e.g. #E0782F.")
        for key, value, lo in (("volume", volume, 0.0), ("pan", pan, -1.0)):
            if value is not None:
                try:
                    value = float(value)
                except (TypeError, ValueError):
                    value = None
                if value is None or not lo <= value <= 1.0:
                    raise SeekerError("%s must be a number from %g to 1." % (key, lo))
                change[key] = value
        return change

    @_locked
    def set_channel(self, channel, name=None, color=None, volume=None, pan=None,
                    params=None, preset=0, preset_name=None, show=None):
        """Rename / recolour / set level and pan of a channel, load one of its
        plugin's presets (by name, or stepping: +1 next, -1 previous) and set
        plugin parameters: params = {parameter name or index: value from 0 to 1}."""
        hb = self._need_fl()
        target = self._find_channel(hb["channels"], channel)
        change = self._channel_change(name, color, volume, pan)
        pairs = []
        for key, value in (params or {}).items():
            try:
                value = float(value)
            except (TypeError, ValueError):
                raise SeekerError("parameter %r needs a number from 0 to 1." % key)
            if not 0.0 <= value <= 1.0:
                raise SeekerError("parameter %r: %g is outside 0 to 1 (every plugin "
                                  "parameter runs from 0 to 1)." % (key, value))
            text = str(key).strip()
            pairs.append([int(text) if text.isdigit() else text, value])
        try:
            preset = int(preset or 0)
        except (TypeError, ValueError):
            raise SeekerError("preset is a number of steps: 1 = next, -1 = previous.")
        preset_name = (preset_name or "").strip()
        if not (change or pairs or preset or preset_name or show is not None):
            raise SeekerError("Nothing to change: give a name, color, volume, pan, "
                              "params, preset, preset_name or show.")
        out = {"warnings": []}
        ident = {"channel": target["index"], "name": target["name"]}
        info = None
        if preset or preset_name:
            res, now = self._load_preset(ident, preset, preset_name)
            out["presetCount"] = (res.get("presets") or {}).get("presetCount", 0)
            if now:
                out["preset"] = now["preset"]
            out["warnings"] += res.get("warnings") or []
            info = res["channel"]
        if pairs:
            res = self._apply(dict(ident, cmd="plugin", set=pairs, limit=0))
            out.update(unknownParams=res.get("unknown", []),
                       changed=[self._param(p) for p in res.get("changed", [])])
            out["warnings"] += res.get("warnings") or []
            info = res["channel"]
        if change or show is not None:
            res = self._apply(dict(ident, cmd="channel", set=change,
                                   editor=None if show is None else bool(show)))
            out["warnings"] += res.get("warnings") or []
            info = res["channel"]
        return dict(self._channel(info), **out)

    def _load_preset(self, ident, steps, wanted):
        """Step `steps` presets on, or go to the one named `wanted`. Returns FL's
        last answer and {preset, presetIndex} (None when FL didn't show which)."""
        if wanted:
            listing = self._apply(dict(ident, cmd="plugin", presets=True, limit=0))
            names = (listing.get("presets") or {}).get("presets") or []
            want = wanted.lower()
            hits = [i for i, n in enumerate(names) if n.strip().lower() == want] \
                or [i for i, n in enumerate(names) if want in n.lower()]
            if not hits:
                raise SeekerError("No preset named %r on %s (it has %d; list them with "
                                  "channel_params presets=true)."
                                  % (wanted, ident["name"], len(names)))
            if len(hits) > 1:
                raise SeekerError("%d presets match %r: %s%s" % (
                    len(hits), wanted, ", ".join(names[i] for i in hits[:8]),
                    " ..." if len(hits) > 8 else ""))
            # FL can't say which preset is loaded until one is stepped to: step
            # once, see where that landed, then take the short way round.
            res = self._apply(dict(ident, cmd="plugin", presetStep=1, limit=0))
            now = self._preset_now(ident)
            if now is None:
                self._ask(dict(ident, cmd="plugin", presetStep=-1, limit=0))    # undo the look
                raise SeekerError("%s doesn't show which preset is loaded, so %r can't be "
                                  "found by name. Step with preset=1 / -1, or add a new "
                                  "channel from its preset file (list_sounds %r)."
                                  % (ident["name"], wanted, wanted))
            ahead = (hits[0] - now["presetIndex"]) % len(names)
            steps = ahead if ahead <= len(names) - ahead else ahead - len(names)
            if not steps:
                return res, now
            res = self._apply(dict(ident, cmd="plugin", presetStep=steps, limit=0))
            return res, self._preset_now(ident, expect=hits[0])
        res = self._apply(dict(ident, cmd="plugin", presetStep=steps, limit=0))
        return res, self._preset_now(ident)

    def _preset_now(self, ident, expect=None, wait=2.5):
        """The preset FL's hint bar names, once it does (it trails the step a little)."""
        deadline = time.time() + wait
        while True:
            res = self._ask(dict(ident, cmd="plugin", presetAt=True, limit=0))
            now = ((res or {}).get("presets") or {})
            if "presetIndex" in now and expect in (None, now["presetIndex"]):
                return now
            if time.time() > deadline:
                return None
            time.sleep(0.1)

    @staticmethod
    def _param(row):
        out = {"index": row[0], "name": row[1], "value": row[2]}
        if len(row) > 3:
            out["shows"] = row[3]
        return out

    @staticmethod
    def _channel(info):
        out = {"channel": info["index"], "name": info["name"], "plugin": info.get("plugin", "")}
        if "color" in info:
            out["color"] = "#%06X" % info["color"]
        for key in ("volume", "pan"):
            if key in info:
                out[key] = info[key]
        return out

    @_locked
    def channel_params(self, channel, search="", limit=60, presets=False):
        """A channel's level, pan, colour and - for a plugin - the parameters whose
        name contains `search`, and with `presets` the names of its presets."""
        hb = self._need_fl()
        target = self._find_channel(hb["channels"], channel)
        ident = {"channel": target["index"], "name": target["name"]}
        if not target.get("plugin"):
            res = self._apply(dict(ident, cmd="channel"))
            return dict(self._channel(res["channel"]), params=[], paramCount=0,
                        note="A sampler: only name, color, volume and pan can be set.")
        res = self._apply(dict(ident, cmd="plugin", find=search or "", presets=bool(presets),
                               limit=max(1, min(int(limit or 60), 120))))
        return dict(self._channel(res["channel"]), **dict(
            res.get("presets") or {},
            paramCount=res.get("paramCount", 0), matching=res.get("matching", 0),
                    params=[self._param(p) for p in res.get("params", [])]))

    # ---- the song: patterns laid out in the playlist ------------------------
    # What each letter of a song structure is, and how it differs from the rest.
    SECTIONS = {
        "A": ("Verse", 0x4C8BF5, {"pad": False}),       # leaner: no pad
        "B": ("Chorus", 0xF5A623, {}),                  # everything
        "C": ("Bridge", 0x9B59B6, {"drums": False}),    # a breakdown: no drums
    }
    MAX_CLIPS = 200

    def _song(self, **fields):
        res = self._ask(dict(fields, cmd="song"), 4.0)
        if res is None:
            raise SeekerError("FL Studio didn't answer in time.")
        if not res.get("ok"):
            raise SeekerError("FL error: %s" % (res.get("detail") or res.get("error")))
        return res

    @_locked
    def arrange(self, sections, track=1, start_bar=None, song_mode=True):
        """Lay patterns out along a playlist track, one section after another.

        sections: pattern numbers, or {"pattern": n, "bars": 8}; a pattern
        shorter than its section is repeated to fill it. start_bar: where the
        first one starts; None = where the song ends now (bar 1 when empty)."""
        self._need_fl()
        wanted = []
        for item in sections or []:
            if isinstance(item, dict):
                item = (item.get("pattern"), item.get("bars"))
            elif not isinstance(item, (list, tuple)):
                item = (item, None)
            try:
                pattern = int(item[0])
                bars = int(item[1]) if len(item) > 1 and item[1] else None
            except (TypeError, ValueError):
                raise SeekerError("sections must be pattern numbers, or "
                                  '{"pattern": 2, "bars": 8}.')
            if pattern < 1 or (bars is not None and bars < 1):
                raise SeekerError("Pattern numbers and bars start at 1.")
            wanted.append((pattern, bars))
        if not wanted:
            raise SeekerError("Give at least one pattern to place.")
        try:
            track = int(track)
            start_bar = None if start_bar is None else int(start_bar)
        except (TypeError, ValueError):
            raise SeekerError("track and start_bar must be whole numbers.")
        if start_bar is not None and start_bar < 1:
            raise SeekerError("Bars are counted from 1.")
        info = self._song(lengths=[p for p, _ in wanted])
        per_bar = int(info["ticksPerBar"])
        steps_per_bar = max(1, per_bar * 4 // int(info["ppq"]))
        before = int(info.get("songTicks") or 0)
        bar = start_bar or (before + 1) // per_bar + 1
        first, clips, laid = bar, [], []
        for (pattern, bars), steps in zip(wanted, info["lengths"]):
            length = max(1, -(-int(steps) // steps_per_bar))
            count = -(-(bars or length) // length)
            laid.append({"pattern": pattern, "bar": bar, "bars": count * length,
                         "clips": count})
            for _ in range(count):
                clips.append((pattern, bar))
                bar += length
        if len(clips) > self.MAX_CLIPS:
            raise SeekerError("That is %d clips - %d at most in one go."
                              % (len(clips), self.MAX_CLIPS))
        try:
            out = playlist.place_clips(self._song, clips, track)
        except playlist.PlaylistError as e:
            if e.placed:
                self.history.append(("clips", len(e.placed), before))
            raise SeekerError("%s %d of %d clips were placed%s." % (
                e, len(e.placed), len(clips),
                " (back takes them out)" if e.placed else ""))
        self.history.append(("clips", len(clips), before))
        del self.history[:-50]
        if song_mode:
            self._song(songMode=True)
            time.sleep(0.1)     # FL reports the old mode in the answer that changes it
        mode = self._song()
        return {"track": track, "startBar": first, "endBar": bar - 1, "sections": laid,
                "clips": len(clips), "songMode": bool(mode.get("songMode")),
                "warnings": list(out.get("warnings") or [])}

    @_locked
    def new_song(self, genre=None, key="C", scale="minor", structure="ABABCB", bars=8,
                 tempo=None, set_tempo=False, build=False, track=1, start_bar=None,
                 bass=True, chords=True, pad=True, guitar=True, passing=False):
        """A whole song: one new pattern per letter of `structure` (A verse, B
        chorus, C bridge - same genre, key and tempo, each its own groove and
        progression), then the letters laid out in the playlist, `bars` each."""
        if "".join(c for c in str(genre or "").lower() if c.isalnum()) in BALLAD_NAMES:
            # a ballad has its own form and is written note by note
            return self.new_ballad(key if key else "Eb", tempo, build, track, start_bar)
        letters = [c for c in str(structure or "").upper() if c.isalpha()]
        if not letters:
            raise SeekerError("structure is letters, one per section, like ABABCB.")
        if len(set(letters)) > 8:
            raise SeekerError("At most 8 different sections.")
        try:
            bars = int(bars)
        except (TypeError, ValueError):
            raise SeekerError("bars must be a whole number.")
        if not 1 <= bars <= 64:
            raise SeekerError("bars (per section) must be between 1 and 64.")
        hb = self._need_fl()
        genre_key = resolve_genre(genre)
        if not genre_key:       # auto: one genre for the whole song
            fit = tempo if tempo is not None else (None if set_tempo else hb["tempo"])
            genre_key = self.seeker.next(None, fit).genre
        made, built = {}, None
        for letter in dict.fromkeys(letters):
            title, color, change = self.SECTIONS.get(letter, ("Part " + letter, 0x5F9E6E, {}))
            first = not made
            options = dict(bass=bass, chords=chords, pad=pad, guitar=guitar, drums=True)
            if first and build:
                # the whole kit now, whatever this section leaves out
                skip = [r for r in ("bass", "chords", "pad", "guitar") if not options[r]]
                built = self.build_rack(genre_key, [r for r in kits.ROLES if r not in skip])
                self._settled_rack(len(hb["channels"]) + len(built["added"]))
            options.update({k: v and options[k] for k, v in change.items()})
            beat = self.new_beat(genre_key, key, scale, play=False, new_pattern=True,
                                 tempo=tempo if first else None,
                                 set_tempo=set_tempo and first, passing=passing, **options)
            if beat["problems"]:
                # A piano roll that didn't take (it happens on the first beat after
                # channels were added): once more, on the same pattern.
                beat = self.new_beat(genre_key, key, scale, play=False, passing=passing,
                                     **options)
            name ="%s - %s" % (title, beat["patternName"])
            self._song(pattern=beat["pattern"], name=name, color=color)
            made[letter] = dict(beat, section=title, patternName=name)
        laid = self.arrange([(made[c]["pattern"], bars) for c in letters], track, start_bar)
        for row, letter in zip(laid["sections"], letters):
            row["section"] = made[letter]["section"]
        first = made[letters[0]]
        out = {"genre": first["genre"], "key": first["key"], "tempo": first["tempo"],
               "structure": "".join(letters), "arrangement": laid,
               "patterns": [{"section": m["section"], "letter": c, "pattern": m["pattern"],
                             "patternName": m["patternName"],
                             "progression": m["progression"], "written": m["written"],
                             "noChannelFor": m["noChannelFor"],
                             "warnings": m["warnings"], "problems": m["problems"]}
                            for c, m in made.items()]}
        if built:
            out["built"] = built
        return out

    # ---- Jazz Ballad: a whole song written note by note ---------------------------
    BALLAD_PARTS = {"keys": "chords", "bass": "bass", "ride": "hat", "rim": "perc",
                    "kick": "kick", "snare": "snare"}

    @_locked
    def new_ballad(self, key="Eb", tempo=66, build=False, track=1, start_bar=None, seed=None):
        """A jazz trio ballad (seeker/ballad.py): Intro, A, A, bridge, A + tag
        ending, each section its own pattern of piano-roll parts, laid out in
        the playlist."""
        hb = self._need_fl()
        key_i = resolve_key(key)
        tempo = 66.0 if tempo is None else float(tempo)
        if not 40 <= tempo <= 100:
            raise SeekerError("A ballad sits between 40 and 100 BPM (66 is typical).")
        built = None
        if build:
            built = self.build_rack("jazz", [r for r in kits.ROLES if r not in ("pad", "guitar")])
            hb = self._settled_rack(len(hb["channels"]) + len(built["added"]))
        rolemap, _ = fit_rack(hb["channels"], "jazz", strict=bool(build))
        missing = [part for part, role in self.BALLAD_PARTS.items() if role not in rolemap]
        if "keys" in missing or "bass" in missing:
            raise SeekerError("The ballad needs a keys channel and a bass channel that suit "
                              "jazz (Rhodes, Piano, Upright Bass...). Use build=true to add "
                              "the trio.")
        seed = seed if seed is not None else random.randrange(1 << 30)
        song = ballad.compose(key_i, seed)
        items = []
        for sec in song["sections"]:
            rolls = []
            for part, notes in sec["parts"].items():
                ch = rolemap.get(self.BALLAD_PARTS[part])
                if ch and notes:
                    steps = [(p, s * 4, l * 4, v) for p, s, l, v in notes]
                    rolls.append((self._roll_key(ch), ch, steps))
            items.append((sec["name"], "%s - Jazz Ballad" % sec["name"],
                          ballad.SECTION_COLORS.get(sec["name"].rstrip("123"), 0x4F7FB0), rolls))
        patterns, problems = self._write_patterns(items, tempo)
        made = [{"section": sec["name"], "pattern": pattern, "bars": sec["bars"],
                 "chords": sec["chords"]} for sec, pattern in zip(song["sections"], patterns)]
        laid = self.arrange([(m["pattern"], m["bars"]) for m in made], track, start_bar)
        out = {"genre": "Jazz Ballad", "key": "%s major" % ballad.NAMES[key_i], "tempo": tempo,
               "seed": seed, "form": "Intro A A B A + ending", "sections": made,
               "arrangement": laid,
               "written": {part: rolemap[role]["name"] for part, role in
                           self.BALLAD_PARTS.items() if role in rolemap},
               "noChannelFor": missing, "problems": problems}
        if built:
            out["built"] = built
        return out

    def _write_patterns(self, items, tempo=None):
        """A new pattern for each of `items` = (label, pattern name, colour, rolls),
        its piano rolls written. Returns ([pattern numbers], problems)."""
        patterns, problems = [], []
        for i, (label, name, color, rolls) in enumerate(items):
            req = {"cmd": "apply", "tracks": [], "fill": False, "newPattern": True,
                   "patternName": name, "autoPlay": False,
                   "tempo": tempo if i == 0 else None}
            if rolls and pianoroll.write_script(rolls[0][2]):
                req["pianoRoll"] = {"channel": rolls[0][1]["index"], "name": rolls[0][1]["name"]}
            else:
                rolls = []
            res = self._apply(req)
            pattern = res["pattern"]
            self.history.append((pattern, res["prev"], self.last_rolls.get(pattern)))
            del self.history[:-50]
            wrong = self._run_rolls(rolls) if rolls else []
            if wrong:
                # A piano roll that didn't take (seen on the first one after channels
                # were added): those channels once more.
                again = [r for r in rolls if any(e.startswith(r[1]["name"] + ":") for e in wrong)]
                wrong = self._rewrite_rolls(again)
            problems += ["%s: %s" % (label, w) for w in wrong]
            self.last_rolls[pattern] = {k: n for k, _, n in rolls}
            self._song(pattern=pattern, name=name, color=color)
            patterns.append(pattern)
        return patterns, problems

    MAX_SONG_SECTIONS = 40

    @_locked
    def write_song(self, sections, tempo=None, track=1, start_bar=None, arrange=True):
        """Your own song, note by note, in one go: a new pattern per section with
        every part written into its channel's piano roll, then (arrange) the
        sections laid out in the playlist in the order given.

        sections: [{"name": "Exposition", "parts": {channel: notes}, "color":
        "#RRGGBB"}]; channel is a rack index or name, notes as in write_part."""
        hb = self._need_fl()
        if not isinstance(sections, (list, tuple)) or not sections:
            raise SeekerError('sections must be a list like [{"name": "Intro", "parts": '
                              '{"Piano": [[60, 0, 1, 90]]}}].')
        if len(sections) > self.MAX_SONG_SECTIONS:
            raise SeekerError("At most %d sections in one go." % self.MAX_SONG_SECTIONS)
        if tempo is not None:
            try:
                tempo = float(tempo)
            except (TypeError, ValueError):
                raise SeekerError("tempo must be a number of BPM, like 90.")
            if not 10 <= tempo <= 522:
                raise SeekerError("tempo must be between 10 and 522 BPM (FL's range).")
        items, made = [], []
        for n, sec in enumerate(sections, 1):       # everything is checked before FL is touched
            if not isinstance(sec, dict) or not isinstance(sec.get("parts"), dict):
                raise SeekerError("section %d needs \"parts\": {channel: notes}." % n)
            name = str(sec.get("name") or "Section %d" % n).strip()
            color = self._channel_change(None, sec.get("color"), None, None).get("color", 0x4F7FB0)
            rolls, end = [], 0.0
            for channel, notes in sec["parts"].items():
                ch = self._find_channel(hb["channels"], channel)
                steps = self._steps(notes, "%s / %s" % (name, ch["name"]))
                rolls.append((self._roll_key(ch), ch, steps))
                end = max(end, max(s + l for _, s, l, _ in steps) / 4.0)
            items.append((name, name, color, rolls))
            made.append({"section": name, "beats": round(end, 3),
                         "written": {ch["name"]: len(steps) for _, ch, steps in rolls}})
        patterns, problems = self._write_patterns(items, tempo)
        for row, pattern in zip(made, patterns):
            row["pattern"] = pattern
        out = {"sections": made, "problems": problems, "canGoBack": bool(self.history)}
        if tempo is not None:
            out["tempo"] = tempo
        if arrange:
            out["arrangement"] = self.arrange([(p, None) for p in patterns], track, start_bar)
            for row, sec in zip(out["arrangement"]["sections"], made):
                row["section"] = sec["section"]
        return out

    def _rewrite_rolls(self, rolls):
        """Write rolls whose piano roll didn't take: open each one's roll again."""
        if not rolls:
            return []
        if not pianoroll.write_script(rolls[0][2]):
            return ["%s: couldn't write the piano-roll script" % rolls[0][1]["name"]]
        res = self._ask({"cmd": "pianoRoll", "pianoRoll": {
            "channel": rolls[0][1]["index"], "name": rolls[0][1]["name"]}})
        if res is None or res.get("pianoRoll"):
            link.send({"cmd": "closePianoRoll"})
            return ["%s: couldn't open the piano roll" % r[1]["name"] for r in rolls]
        return self._run_rolls(rolls)

    # ---- Back ------------------------------------------------------------
    @_locked
    def back(self):
        if not self.history:
            raise SeekerError("Nothing to go back to yet.")
        hb = self._need_fl()
        if self.history[-1][0] == "clips":
            # Clips come out the way they went in: one FL undo step each.
            _, count, before = self.history.pop()
            self._song(undo=count)
            time.sleep(0.2)
            after = int(self._song().get("songTicks") or 0)
            out = {"removedClips": count, "problems": [], "canGoBack": bool(self.history)}
            if after != before:
                out["problems"].append(
                    "The song isn't the length it was before - if something else was "
                    "edited in FL since, that was undone instead: redo with Ctrl+Alt+Z.")
            return out
        pattern, tracks, old_rolls = self.history[-1]
        if hb["pattern"] != pattern:
            raise SeekerError("Back restores Pattern %s - select it in FL first." % pattern)
        self.history.pop()
        req = {"cmd": "apply", "tracks": tracks, "fill": False}
        rolemap = {}
        for ch in hb["channels"]:       # rolls are keyed by their channel
            rolemap["ch:%d:%s" % (ch["index"], ch["name"])] = ch
            rolemap[self._roll_key(ch)] = ch
        # every roll written since, and every roll that beat emptied, goes back
        keys = list(self.last_rolls.get(pattern, {}))
        keys += [k for k in (old_rolls or {}) if k not in keys]
        rolls = [(key, rolemap[key], (old_rolls or {}).get(key, []))
                 for key in keys if key in rolemap]
        if rolls and pianoroll.write_script(rolls[0][2]):
            req["pianoRoll"] = {"channel": rolls[0][1]["index"], "name": rolls[0][1]["name"]}
        else:
            rolls = []
        res = self._apply(req)
        problems = self._run_rolls(rolls) if rolls else []
        if rolls:
            self.last_rolls[res["pattern"]] = {k: n for k, _, n in rolls if n}
        return {"restoredPattern": res["pattern"], "problems": problems,
                "canGoBack": bool(self.history)}

    # ---- piano rolls (chords, pad) --------------------------------------
    def _run_rolls(self, rolls):
        """Write each roll in turn. The first one's piano roll was already opened
        (by the apply request, or by write_part); returns a list of problems
        ([] = all written)."""
        problems = []
        try:
            for i, (role, channel, notes) in enumerate(rolls):
                if i:
                    if not pianoroll.write_script(notes):
                        problems.append("%s: couldn't write the piano-roll script"
                                        % channel["name"])
                        continue
                    res = self._ask({"cmd": "pianoRoll", "pianoRoll": {
                        "channel": channel["index"], "name": channel["name"]}})
                    if res is None or res.get("pianoRoll"):
                        problems.append("%s: couldn't open the piano roll" % channel["name"])
                        continue
                problem = self._run_script_once()
                if problem:
                    problems.append("%s: %s" % (channel["name"], problem))
        finally:
            link.send({"cmd": "closePianoRoll"})
        return problems

    def _edits(self):
        res = self._ask({"cmd": "edits"}, 0.4)
        return None if res is None else res.get("edits", 0)

    def _run_script_once(self):
        time.sleep(0.12)
        before = self._edits()
        hwnd = None
        for _ in range(10):                 # the window can take a moment
            hwnd = pianoroll.find_piano_roll()
            if hwnd:
                break
            time.sleep(0.06)
        if before is None or hwnd is None:
            return "FL's piano roll didn't open"
        for way in ("menu", "shortcut"):
            pianoroll.bring_forward(hwnd)
            if way == "menu" and not pianoroll.run_from_menu(hwnd):
                continue                    # icon hidden or script not listed
            if way == "shortcut":
                pianoroll.press_run_last_script()
            deadline = time.time() + 1.6
            while time.time() < deadline:
                time.sleep(0.06)
                if pianoroll.close_script_dialogs():
                    # Ours never opens a dialog: another script ran. Close it so FL
                    # isn't left blocked, and don't re-run "last script" (that one).
                    return "FL ran a different piano-roll script; closed it unchanged"
                now = self._edits()
                if now is not None and now > before:
                    return ""
            before = self._edits() or before
        return "the piano-roll script didn't run (is a window covering its top-left corner?)"
