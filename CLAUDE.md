# Pattern Seeker

This repo is an MCP server (`mcp_server.py`) and desktop window (`pattern_seeker.pyw`)
that write genre-true beats into FL Studio. Both run on `seeker/engine.py`.

## Making beats in FL Studio

When the user asks for a beat, a groove, drums, an 808, chords or a pad in FL Studio,
use the **pattern-seeker** MCP tools. Don't write MIDI files or scripts by hand.

- Request a beat → call `new_beat` straight away. Map their words to its arguments:

  - `genre`: a name from `list_genres`. Use `auto` if they don't name one. Common
    other names work too: "rock n roll", "motown", "swing", "orchestral".
  - `key`, `scale` (`minor` / `major`).
  - `bass`, `chords`, `pad`, `guitar`: turn a part off when they ask, e.g. "no pad" →
    `pad=false`. Only rock and country have a guitar part.
  - `tempo`: the exact BPM when they name one, e.g. "90 bpm" → `tempo=90`.
  - `passing`: `true` when they ask for a passing / diminished chord at the end.

  Use `set_tempo=true` only when they want a tempo that suits the genre but give no
  number. Leave `new_pattern` off unless they ask for a new pattern.
- "Another one", "again", "different" → call `new_beat` again with the same arguments.
  Every call gives a different groove and progression.
- "Go back", "undo", "I liked the last one" → call `back`.
- Questions about the project (tempo, which channel is what) → call `fl_status`.

## Making a whole song

When the user wants a song, an arrangement, a structure ("verse chorus verse",
"ABABCB") or patterns "in the playlist", use `new_song` or `arrange`.

- "Make me a trap song", "turn this into a full song" -> `new_song` with the
  genre, key and scale. `structure` is one letter per section: A = verse, B =
  chorus, C = bridge. Default `ABABCB`, 8 bars each. Map words to letters:
  "verse chorus verse chorus bridge chorus" -> `ABABCB`. Add `build=true` on an
  empty rack.
- Building it step by step ("make a pattern and put it in the playlist, now a
  second one") -> `new_beat` with `new_pattern=true`, then `arrange` with that
  pattern number. `arrange` continues where the song ends unless `start_bar`
  is given.
- "Put pattern 2 after it", "repeat the chorus" -> `arrange`.
- "Undo", "take that out" straight after -> `back` removes the clips.
- "A jazz ballad", "a slow jazz tune", "something like Wynton Kelly / Bill
  Evans" -> `new_ballad` with the key (Eb, Bb, F, Ab, C, Db suit it) and the
  tempo (66 when none is named). It writes the whole song note by note:
  Intro, A, A, bridge, A + tag ending, 40 bars. Add `build=true` on a rack
  without the jazz trio. Reply with each section's bars and chords, and the
  `seed` (the same seed rebuilds the same ballad). "Another one" -> call it
  again without a seed. `new_song` with genre "jazz ballad" does the same.
  The generator came from a hand-written ballad the user loved
  (`examples/jazz_ballad.py`); for a new style, hand-write it first and turn
  what works into rules.
- Hand-writing a whole piece → `write_song`: every section's parts in one
  call, a new pattern each, laid out in the playlist. Use it instead of dozens
  of `write_part` calls. `arrange=false` writes the patterns only, for forms
  that repeat a section (a rondo) or leave gaps between movements.
- A classical piece is not a loop: themes in phrases with cadences, a key
  plan (away and home), development, a return, a coda, and changing textures
  and dynamics. The hand-written models are `examples/sinfonietta.py` (three
  movements, chamber orchestra, Classical era) and `examples/divertimento.py`
  (B-flat, ten players so each gets one of the CFilteR-01 inserts 1-10;
  sonata form with the exposition repeated, an Adagio, a 6/8 rondo). The
  user signed off on the Divertimento's dynamics: model new pieces on it.
- Dynamics are velocity, and FLEX turns velocity straight into loudness (it
  has no velocity-sensitivity setting). The user found a span of 34-125, with
  sections jumping p to ff on one beat, "absolutely LOUD then soft,
  unnatural". What works (`DYN`, `OFF_SCALE`, `shape` in divertimento.py):
  pp-ff = velocity 54-88; the melody about +5 over its section and the
  accompaniment -4 to -6 under; accents +3; changes smoothed over two bars,
  centred, so each is a short crescendo or diminuendo; every section starts at
  its own level (entering at the previous section's level makes a soft theme
  open loud and fade); ff only for a movement's climax and coda, transitions
  and cadence chords at f. Check it before writing: velocities stay within
  about 50-100, and the median of a bar moves no more than about 10 from the
  last one.
- Too many notes for one MCP call (the Divertimento has about 10,000)? A
  script in `examples/` calls `Engine.write_song` directly while the MCP server
  runs. To change notes without touching the playlist, select each pattern
  (`engine._song(pattern=n)`) and `write_part` every part again: the
  piano-roll script only replaces Pattern Seeker's own notes
  (`divertimento.py rewrite`).
- EQ for a hand-written piece comes from its score:
  `examples/divertimento_eq.py` puts each low cut under the part's lowest note
  in any movement. It finds where two parts share a frequency at the same
  time and cuts the part that is accompanying, never the tune: at most two
  bells per part, -1.5 to -3 dB, Q 2.5-3.5, nothing above 4 kHz, no boosts.
  Apply the bands with `eq` per channel.
- "Make a (Meek Mill / street rap / ...) instrumental", "a beat for a rapper"
  -> hand-write it as a script in `examples/`, then `build`, `write`, `arrange`
  and `mix`. The models the user liked: `walkout.py` (cinematic orchestral trap),
  `block_hymn.py` (soul-chop street beat), `corner_psalm.py` (gospel album
  intro, long verses, no hook) and `ground.py` (classical meets experimental
  trap: an 808 ground bass under a passacaglia, heavy on FX) and `stretto.py`
  (its sequel: a fugue, the 808 as the bass entry) and `rubato.py` (track three: a
  nocturne, rubato written into the right hand only, the earlier tracks' themes
  returning in its middle) and `toccata.py` (track four: an organ toccata, the
  piano's perpetual motion accented 3+3+2 like the 808's bounce, a silent bar
  and an 808 pedal solo as its cadenza) and `siciliana.py` (track five, the
  contrast after four dark tracks: major key, 12/8 lilt, guitar and flute instead
  of keys, a soft live kit, nothing heavy). On an album, plan each track against
  the last one so the ear doesn't tire: change key colour, feel, tempo, lead
  timbre and density. Counterpoint gets checked
  before writing (`clashes` in stretto.py: every on-beat note against the chord),
  and nothing may start past a section's end, or FL makes the pattern longer. What makes room for a rapper: verses are drums,
  808 and one keys part; hooks bring in the rest; the drums and 808 drop out for
  the last two beats of each 8-bar phrase; no busy lead on top. Measure a
  sample's pitch before writing an 808 or one-shot line, and pick drum kits the
  last pieces didn't use when the user asks for something different. Time an FX
  by its envelope (where a reverse peaks, when a tape stop dies): FL's own packs
  are Vorbis inside a WAV, so decode from the `OggS` bytes with soundfile.
  Name FX channels with "FX" so the mix treats them as effects (Hall and Echo
  sends). A full mixer grows when channels are routed.

Tell the user beforehand that FL comes to the front and the mouse moves for a
few seconds. Afterwards reply with the structure, the bars each section covers
and the chords of each section. FL is left in song mode and not playing.
`arrange` can't see clips already on a track: on a project with content, ask
which track is free or let it continue at the end.

## Building the rack

Pattern Seeker can add channels and load sounds, so the user needs no template.

- "Make me a trap song from scratch", "set up a house track", "build the
  instruments", or a beat request when `fl_status` shows an empty rack → call
  `new_beat` with `build=true` and a genre. It adds a channel for each part the
  rack lacks (kick, snare, clap, hat, open hat, perc, bass, keys, pad), then
  writes the beat. `build_rack` does the building alone; `parts` limits it,
  e.g. `["drums"]`.
- A beat request on a rack that has some parts → plain `new_beat`. If it returns
  parts under `noChannelFor`, say so and offer to add them. Don't add channels
  the user didn't ask for: they can't be removed from here.
- A genre only plays channels whose sound suits it. Channels are told apart by
  the style word in their name: `Rock Kick`, `Jazz Ride`, `Cello`, `808 Bass`,
  `Strings`. Plain names (`Kick`, `Bass`) suit every genre. Classical, jazz,
  country, rock and soul never play an 808, a drum machine or a synth pad, so
  on a trap rack they come back with most parts under `noChannelFor`: that is
  the cue to offer `build=true`, which adds the genre's own kit beside the
  others. When the user says a part sounds wrong for the genre ("there's an
  808 in my classical"), rename the channel to say what it is with
  `set_channel`, or build the right one.
- A specific sound ("add a Sytrus pluck", "a different kick") → `list_sounds`
  to find it, then `add_channel`. Name the channel Kick, Snare, Clap, Hat,
  Open hat, Perc, 808, Bass, Piano, Keys or Pad when `new_beat` should write to
  it, with the style word in front when it belongs to one kind of music
  ("Rock Kick", "Tele Guitar").
- "Make the pad darker", "more release", "try another preset" →
  `channel_params` for the parameter and preset names, then `set_channel`.
  Parameters run from 0 to 1. Loading a preset by name works on FLEX; on
  plugins where it fails, step with `preset=1`.

Every sample channel `add_channel` makes cuts itself (the user's rule: right-click >
Cut itself on every track unless an overlap is the point), so a new note stops the
last one's tail. It is written into the sampler preset FL loads (event 132), so
it costs no clicks. Closed and open hats share one group (the closed hat chokes
the open one). Instruments (FLEX, plugins) get nothing written: FL ticks Cut
itself on a new plugin channel by itself (seen on FLEX), and chords still play. `cut=false` when tails should ring over each other (a crash
wash, layered risers), a number to make channels choke each other.
Channels that already exist (a project built before, or the user's own) get it
with `cut_itself`: it right-clicks each channel's button > Cut itself, found by
the rack's hint bar and read from the menu (`seeker/rack.py`), and never unticks
one. Default every sample channel; name instruments to include them.

Every channel gets its own mixer insert, named and coloured after it, instead
of summing into the master: `add_channel` and `build_rack` route what they add.
On a rack whose channels still go to the master (`fl_status` shows `insert`
0), call `route_channels`. It uses an insert already named like the channel
(a template's labelled insert with an EQ on it) first, then insert N for rack
index N (the first instrument after FL's Sampler gets insert 1), and never
takes an insert that is in use or that the user named. Mention the inserts
when listing channels.

EQ runs on CFilteR-01, the user's own Pro-Q 4 clone (`mix` adds it to every
insert and the master where it's missing). "EQ the mix", "make the parts fit" →
`mix_eq` with the genre: starting points from `kits.GENRE_EQ` (else
`DEFAULT_EQ`). "Cut the Rhodes below 150", "less boom on the bass" → `eq` for
that channel, in Hz, dB and Q. The master: `eq` with `channel="master"` (or
`insert=0`; `insert` reaches any insert, e.g. a bus); keep it gentle (a
subsonic cut, a broad dip under 1 dB). Both read the bands back from the plugin:
report what it shows. The starting points were not chosen by ear, so ask the
user to listen. When CFilteR-01 is missing from an insert, `add_effect` can load
it ("CFilteR-01").

Mixing is part of making anything. After a beat, a song or a hand-written
instrumental is written, call `mix` with its genre; don't ask about the user's
template or inserts first. It routes every channel to its own insert, adds
CFilteR-01 wherever it's missing (inserts and master), sets the genre EQ (pass
`eq=false` after hand-setting EQ with `eq`), adds the genre's insert effects
(Soft Clipper on trap kicks and snares, Fast Dist on the 808, the user's CF-76
on boom bap / band drums, CF-2A on bass and keys), reverb and echo buses with
sends (Hall, Room, Echo), sidechains (the bass ducks under the kick in trap,
boom bap, R&B and dance) and the master chain (CFilteR-01, a gentle EQ, Fruity
Limiter). Plans live in `seeker/mixplan.py`: channels are sorted into kinds by
name (Violins, Brass, Choir, 808, Crash...), so name hand-written channels
plainly. Effects already on an insert are reused, never removed. `dry_run=true`
shows the plan. Tell the user FL comes to the front for a minute or two, then
report what was added and any `problems`; ask them to listen.

"The drums are too low", "make the kit hit harder", "glue the drums" ->
`drum_bus` (`mix` already builds one for every genre with drums). It routes the
kit into a bus, plays the song and sets the bus compressor and makeup from FL's
meters, so warn the user that FL plays out loud for about 40 s. Raising drum
faders doesn't fix a clean, uncompressed kit (the user's own Shoebill kit was
recorded that way): its peaks are already high, its body is what's low. Report
`limiting`; over 6 dB, offer a smaller `lift`.

Single changes: "add reverb", "saturate the 808" -> `effects` lists what can be
loaded (FL's Plugin database), `add_effect` loads one into a channel's insert
(or `insert=` a bus, `channel="master"`), `fx_params` / `set_fx` dial it in,
`replace_effect` swaps one in place, `remove_effect` deletes one. "Sidechain the
808 to the kick" -> `sidechain(channel="808", by="Kick")`. FL's API can't load
or remove effects, so these click through the mixer (about 3 s the first time,
while the slot list is measured, then 1-2 s each). Values are 0-1 in each
plugin's own scale: read the text set_fx returns and adjust (Fruity Delay 3
synced Time 0.187 = "3:0", a dotted 8th). Shared reverb and delay go on a bus:
`send("Hall", channels=[...], level=)` names a free insert and sends to it;
load the reverb with `add_effect(insert=<bus>)`, fully wet (Dry 0). The user
wants effects set up by automation, not a stored library of chains.

After building, list the channels added and the sound in each, and relay any
`problems`. The kit sounds were chosen from their names, not by ear, so invite
the user to swap any they don't like.

After each beat, reply in one or two lines: the genre, the key, the chord progression,
and which channel got which part. Mention any warnings the tool returned.

If a tool returns `ok: false`, relay its error. It says what to fix, usually the FL
MIDI settings, or that the Pattern Seeker window is open and holding the ports.

## Working on the code

- Tests: `python -m unittest discover tests`. They run the real FL controller script
  against a simulated rack.
- `mcp_server.py` talks MCP over stdout, so nothing may print to stdout. Log to stderr.
- With the classic Windows MIDI driver only one process can open the loopMIDI
  ports; under the Windows MIDI Service (this PC) the example scripts and the MCP
  server share them. A running MCP server keeps its old code: changes to
  `seeker/` need it restarted (scripts in `examples/` pick them up at once).
- After changing `fl_script/`, bump `SCRIPT_VERSION`, then reload it in FL: View >
  Script output > Pattern Seeker In tab > Reload script.
- The window's Pieces tab is `seeker/pieces.py`: a script in `examples/` with
  `BAND`, `TEMPO` and `compose()` (sections with name, colour, bars, parts) is a
  piece; `MIX = "trap"` names its mix plan; `channels()` when its sounds aren't
  all in `BAND`. Give a new hand-written piece those, and it shows up there.
- Genre kits and channel styles live in `seeker/kits.py`; which channel plays which
  part is `mapping.fit_rack`; loading sounds into FL is `seeker/sounds.py`.
- Placing clips in the playlist is `seeker/playlist.py`: mouse clicks steered and
  checked by FL's hint bar (the `song` command of the FL script). The tests
  drive it against `FakeScreen` in `tests/test_playlist.py`.
- Effects in mixer slots are `seeker/fxmenu.py` (the slot list found by hint,
  FL's plugin menu read as pixels and matched against the Plugin database,
  slot menus, Fruity Limiter's SIDECHAIN field); what a mix gets is
  `seeker/mixplan.py`. The tests drive them against `FakeMixer` in
  `tests/test_fx.py`. Scales of each plugin's 0-1 parameters, as read back
  live, are in mixplan's docstring.
- FL controller scripts (`fl_script/`) can't use file I/O, `ctypes` or `subprocess`.
  Everything crosses as SysEx (`seeker/wire.py`).
