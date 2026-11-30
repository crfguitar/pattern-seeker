"""The hand-written pieces in examples/ (Ground, Toccata, Siciliana...): find them,
build their rack, write their patterns and lay them out in the playlist.

Each piece is a script with BAND (channel: (sound, colour, volume, pan)), TEMPO and
compose() (its sections, each with a name, a colour, bars and parts). A script may
also have MIX (the genre its mix plan follows) and channels() (when its sounds
aren't all in BAND). The scripts still run on their own (plan / build / write);
this does the same steps for the desktop window, in one go.
"""

import ast
import importlib.util
import os

from .engine import SeekerError

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples")
NEEDS = {"compose", "BAND", "TEMPO"}


def _summary(doc):
    """The docstring's first paragraph, as one line."""
    return " ".join(doc.strip().split("\n\n", 1)[0].split())


def find(folder=FOLDER):
    """The pieces in `folder`: [{file, path, name, summary, mix}], by name. Read
    without running them (ast), so a broken script can't stop the window."""
    out = []
    try:
        files = sorted(os.listdir(folder))
    except OSError:
        return out
    for f in files:
        if not f.endswith(".py"):
            continue
        path = os.path.join(folder, f)
        try:
            with open(path, encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
        except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
            continue
        names, mix = set(), None
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                names.add(node.name)
            elif isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        names.add(t.id)
                        if t.id == "MIX" and isinstance(node.value, ast.Constant):
                            mix = node.value.value
        if not NEEDS <= names:
            continue
        summary = _summary(ast.get_docstring(tree) or "")
        title = summary.split(" - ", 1)[0].strip() if " - " in summary else ""
        out.append({"file": f, "path": path, "summary": summary, "mix": mix,
                    "name": title or f[:-3].replace("_", " ").title()})
    return sorted(out, key=lambda p: p["name"].lower())


def load(path):
    """Import a piece's script (its main() only runs from the command line)."""
    name = "piece_" + os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SeekerError("Can't read %s." % path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as e:      # a script's own bug, said in words
        raise SeekerError("%s doesn't load: %s" % (os.path.basename(path), e))
    missing = [n for n in sorted(NEEDS) if not hasattr(mod, n)]
    if missing:
        raise SeekerError("%s has no %s: it isn't a piece the window can make."
                          % (os.path.basename(path), ", ".join(missing)))
    return mod


def channels(mod):
    """[(name, sound, colour, volume, pan)] the piece needs in the rack."""
    if hasattr(mod, "channels"):
        return list(mod.channels())
    pack = getattr(mod, "PACK", None)
    out = []
    for name, (sound, color, volume, pan) in mod.BAND.items():
        if pack and sound.startswith(("\\", "/")):      # relative to the pack
            sound = pack + sound
        out.append((name, sound, color, volume, pan))
    return out


def sections(mod):
    """compose()'s sections as write_song takes them, with their bars."""
    out = []
    for s in mod.compose():
        if not all(hasattr(s, a) for a in ("name", "parts", "bars")):
            raise SeekerError("This piece's sections aren't the usual kind: run its own "
                              "script (python examples/<name>.py write).")
        out.append({"name": s.name, "color": getattr(s, "color", None), "bars": int(s.bars),
                    "parts": {k: v for k, v in s.parts.items() if v}})
    return out


def build(engine, mod):
    """Add the channels the rack doesn't have yet (by name). Each sample channel
    cuts itself (add_channel does that)."""
    have = {c["name"] for c in engine.status()["channels"]}
    out = {"added": [], "kept": [], "problems": []}
    for name, sound, color, volume, pan in channels(mod):
        if name in have:
            out["kept"].append(name)
            continue
        try:
            made = engine.add_channel(sound, name, color, volume, pan)
        except SeekerError as e:
            out["problems"].append("%s: %s" % (name, e))
            continue
        out["added"].append({"name": name, "channel": made["channel"],
                             "insert": made.get("insert"), "warnings": made.get("warnings", [])})
        have.add(name)
    return out


def runs(rows):
    """Split [(pattern, bars, pattern_bars)] where a pattern is shorter than its
    section (a piece that stops early on purpose): the next one needs its own
    start bar, or it would move up into the gap."""
    out, cur = [], []
    for row in rows:
        cur.append(row)
        if row[2] != row[1]:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def write(engine, mod, track=1, start_bar=None):
    """Write every section as a new pattern, then lay them out on `track` from
    `start_bar` (None: where the song ends now), each at its own bar."""
    secs = sections(mod)
    done = engine.write_song([{k: s[k] for k in ("name", "color", "parts")} for s in secs],
                             tempo=mod.TEMPO, arrange=False)
    rows = [(row["pattern"], s["bars"], max(1, -(-int(round(row["beats"] * 1000)) // 4000)))
            for row, s in zip(done["sections"], secs)]
    laid, warnings, bar = [], [], start_bar
    for run in runs(rows):
        got = engine.arrange([{"pattern": p} for p, _, _ in run], track=track, start_bar=bar)
        warnings += got.get("warnings", [])
        bar = got["startBar"]
        for p, bars, _ in run:
            laid.append({"pattern": p, "bar": bar, "bars": bars})
            bar += bars
    for row, s in zip(laid, secs):
        row["section"] = s["name"]
    return {"tempo": mod.TEMPO, "track": track, "sections": laid,
            "problems": list(done.get("problems") or []), "warnings": warnings}
