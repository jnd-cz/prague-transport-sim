T2R 6004 · Saloon 1.4.0

Original recordings by Jan Tichavský, repository maintainer.
Prague line 23, 7 and 11 November 2026. AGPL-3.0-or-later.

The three T3 models share this default pack. Choose Built-in in Sounds
to use synthesis throughout. The pedals and direction indicators use
the game's own clicks. Stop announcements are separate.

The TR37 starts are the two original cuts from the partial pack. The
first release is shorter. Opening volume follows the current before
release. The door warning holds one pitch. Closing comes from one take
in car 6004 on 7 November. Both bell strikes come from car 6003.

The four loops are synthesized. The drive follows the spectrum of
T3 7290. At 10 m/s the stronger tone near 253 Hz is consistent with the
gear mesh and the weaker one near 1048 Hz with the armature slots.
Component assignments for short mechanical sounds and track impacts
are approximate. See provenance.json for the cuts, processing and hashes.

The game fetches the Ogg Opus clips, all in sounds.ogg.pack, and uses
sounds.mp3.pack if necessary. python -I tools/sound_pack.py with --split
DIR gives the clips as single files. After changing a WAV
master or event, regenerate the playback files from the repository root
with python -P -E tools/sound_encode.py assets/jnd.t2r6004 --kbps 128
and verify the result with the same command and --check.
