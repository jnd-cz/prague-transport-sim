# Make a Czech stop announcement voice pack

The announcement builder takes one recording per stop name or shared phrase. You can record them with a
microphone or generate them with a speech engine you have permission to use. The builder runs locally and
works with Python 3.12+ and FFmpeg with the `libopus` and `libmp3lame` encoders.

## 1. Export the recording list

From the simulator repository, run:

```sh
python -I tools/announcement_pack.py template reports/my-announcements
```

Open `reports/my-announcements/recordings.csv` in a spreadsheet or text editor. It contains every
stop name and shared phrase needed by the checked-out game. The companion `catalogue.json` pins the
stop IDs, display text, routes and pronunciation hints used for the template. Share both files with
anyone contributing recordings to the same voice. When the game adds stops, export a fresh template
and reuse existing recordings by matching the `key` column. A renamed stop gets a new key.

| Column | What it is for |
|---|---|
| `key` | Stable ID assigned by the game. Keep it as exported. |
| `text` | The stop name or phrase as it appears in the catalogue. |
| `spoken` | The words to record, including pronunciation overrides where available. |
| `file` | Where the recording belongs, relative to the authoring directory. You can change this path. |

Use UTF-8 when saving the CSV. Platforms normally share a recording by stop name. Keep rows
with identical display names and different keys. For example, platforms C and D at *Nákladové
nádraží Žižkov* use the extra row ending in *v Olšanské ulici* for both current and next stops.
The builder preserves the GTFS platform IDs in `platformClips`. To add a variant, edit
`announcementPlatforms` in `data/truth.json`, regenerate the catalogue and export a fresh template.
For a pronunciation shared across platforms, use `announcementPronunciations`.
The `notices` list says at which platforms the game adds the metro, train and roadway phrases. The builder carries it over,
so you only record the phrases.
For example, the catalogue shows *Strossmayerovo náměstí* while its spoken field is
*Štrosmajerovo náměstí*. Read each row on its own. The game joins the clips into complete announcements.
Record `Příští zastávka...` as an open cue and leave a brief margin around the speech so the quiet
consonants are intact. The browser voice has its own punctuation rules.

For AI-assisted recording, give the agent the CSV and have it generate one file per `spoken` field
at the corresponding `file` path. Keep the same voice, pace and level across the batch. WAV is a
good master format. FFmpeg can also read other supported audio formats. Keep the source recordings
and their usage terms with the project.

## 2. Check and build

```sh
python -I tools/announcement_pack.py check reports/my-announcements
python -I tools/announcement_pack.py build reports/my-announcements --voice "Jana" --credit "Jana Nováková" --license "CC BY 4.0"
```

Use the credit and rights that apply to your own recordings. If FFmpeg is outside your PATH, add
`--ffmpeg path/to/ffmpeg` to the build command. The check lists missing clips by their key and text.
The build decodes the supplied audio and reports the filename if a recording cannot be read.

For a quick audition, fill a few rows and add `--fill-from Aoede` to the build command. The builder
copies the missing clips from that built-in voice and labels the result as a preview. Complete the
recordings and build without `--fill-from` for the contributed pack. Use only recordings and
synthesized voices you have permission to redistribute when sharing a pack.

## 3. Try it in the game and share it

The `pack/` output contains `manifest.json`, `voice.opus.pack`, and `voice.mp3.pack`. Keep the three
files together. To try the voice in a local or self-hosted game build, use a separate preview copy
of the game and replace its `assets/announcements/` directory with this output. For a local copy,
start it with `python tools/serve.py 8743` and open `http://localhost:8743`. In the game,
choose **Audio → Announcement voice**, and start a run. The catalogue supplies the voice's display
name. For now, custom announcement catalogues are installed at the site level. The in-game add-on
installer handles vehicle packages.

For a contribution, send the output together with `catalogue.json`, `recordings.csv`, credit and
usage terms. Include the source audio if its terms allow it. The [contributor workflow](../DEVELOPING.md#package-submissions)
describes package review and [the sound pack guide](vehicles.md#sound-packs) covers vehicle sounds.

## How the generated files work

Each voice has one complete file per codec. The builder encodes every recording separately from
the source to mono Ogg Opus at 32 kb/s VBR and MP3 at 64 kb/s. It then joins the clip files byte
for byte. The manifest maps every segment and voice to `[byte offset, byte length]` in each file.
Both values describe a complete, independently decodable recording. Treat the two files and
their manifest as a set so their offsets stay in sync.

The game downloads the selected voice's whole Opus file and stores the whole file under its
audio version in the browser cache. It slices and decodes the upcoming clips locally. The MP3
file is fetched if Opus fails. A new pack build computes a new cache version from the catalogue
and the encoded audio.
