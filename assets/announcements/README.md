# Czech stop announcements

`manifest.json` maps the city's stop names to clips and stores the ordered calls, platform IDs,
request flags and spoken overrides for the verified timetable runs. Stops with the same name share
one recording. The route and transfer data come from the pinned PID GTFS timetable (ROPID / PID,
CC BY 4.0). The roadway and pronunciation facts come from `data/truth.json`.

Google Cloud Text-to-Speech generated 16-bit PCM masters using stock Czech Chirp 3 HD voices
Aoede, Algieba and Sulafat at 0.85×. The project encodes Ogg Opus and MP3 directly from the WAVs.
[Generated audio usage](https://docs.cloud.google.com/text-to-speech/docs/basics)

The browser downloads and caches one whole file for the chosen recorded voice and codec. It uses
the manifest's byte offsets to decode upcoming segments locally. The MP3 is the Opus fallback.

See the [announcement pack authoring guide](../../docs/announcement-packs.md) for your own recordings
and [regenerating the built-in pack](../../DEVELOPING.md#sound-packs-files) for its source workflow.
