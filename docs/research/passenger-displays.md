# Exterior passenger displays

On a city ride with `?gfx=tramtypes`, inspect a 15T passing a stop, then the
other end and both sides of a KT8. The 15T should keep the next stop on the
lower line. The KT8 can cycle interchanges. An ordinary T3 keeps its plates.
The six-row PID signs appear at the platform IDs in `data/truth.json`, including
in line games with those stop IDs. Inspect from the platform and from the cab.

## Which dots to light

The [PID equipment list](https://pid.cz/wp-content/uploads/system/sk_tram/ois/SK_tram_Seznam_certifikovanych_zarizeni_TRAM_2026-03-16.pdf)
and [information equipment standard](https://pid.cz/wp-content/uploads/system/sk_tram/SK_tram_priloha_odbavovaci_a_informacni_zarizeni_2025-01-01.pdf)
give the equipment context. The following are the working masks in dots.
They combine counted examples with estimates for obscured and unseen variants.

| Family | Long front | Short front and side | Number | Height |
| --- | ---: | ---: | ---: | ---: |
| Amber Bustec | 144 | 120 | 32 | 19 |
| Green BUSE | — | 112 | 28 | 19 |
| Older amber EM | 144 | 120 | 32 | 20 |

- 15T and 52T have long fronts. 14T and KT8 have short fronts. KT8 repeats the
  full front at the opposite end and has two long boards per side. The other
  three have a small rear number and a left number repeater. On the door side
  the 15T and 14T each have three boards, the 52T four. The 52T end windows
  use an estimated 64 × 19 stacked route above destination as on car 9518,
  except 9506 which retains the long composition.
- T3M has 28 × 19 at both ends and 112 × 19 over the right window. Its panels
  use cached geometry with canvas dots and mipmaps. Do not apply a digital
  front to a Prague T3 or T3SUCS with a printed number.
- `hardware` uses the model default in service. The timetable supplies duties,
  not individual car identities. The alternative hardware on 9224, 9245 and
  9506 remains a bench fixture. No number range is guessed from a duty.
  F8 labels the nearest model and the assumptions. Inspect
  `window.ride.trams.types.rows` for each record's `profile`, including
  `assumed`, `estimatedGrid` and the mixed origin of the glyphs.
  Types still represented by a T3 have no new vehicle model here.
- The common amber design shares glyphs and composition across models. A
  28-column route prefix leaves the rest for a destination or two lines with
  seven-row capitals. Compare the diagonal 1, the lowercase x-height, háček,
  metro arrows and rail badge. The glyph tables contain both measured and
  reconstructed letters. Page timing and the interchange selection are
  approximations. Changing a sign must leave the spoken and menu names alone.

On the 15T the sliding leaf can hide the route field. Keep the hardware fixed.
The newer amber panel then shows a centred ten-row number over a destination
moving through the central 64 columns. The lower line uses rows 12–18 with
room above for accents. Photographs show this behaviour per section and
through the end of closing. The game has one shared door fraction, so all
three sections switch together. The one-second hold and 16 columns per
second are estimates. A single uniform moves the read position without
transferring any image data. The older layout seen on 9224 and 9245 has a
separate lower number box that lights with the doors open. The upper
panel then shows two text rows without the large route field. Its exact
grid and supplier are inferred. Similar fleet numbers alone are insufficient
to infer that second box.

The PID board is 256 × 128. The rules occupy rows 20 and 114 (zero based).
Route numbers align right, text starts at column 44. Six rows start at row
28 with pitch 14. The date and time start at row 117. The platform letter is
reversed. The original 12-row title, 9-row body and lighter footer have
separate tables. Earlier installations use this current layout as well.

The worker indexes departures by exact platform, with the player and nearby
trams overriding the timetable. The selected service day includes calls
after 24:00. A full multimode pack or ZIP can supply connecting services.
Tram-only inputs, including the reduced Data import, cannot. Only a positive
low-floor flag lights the wheelchair. Arrows follow the onward stop at each platform.
Where the observation covers only a particular destination, both must
match. At Anděl D the right arrow was seen on 12 and 20 displaying Na
Knížecí. Leave the arrow blank for services continuing via that stop.
Cooling equipment has no reliable field.

The 27 cited installations are facts. 20 masts stand where they were read
on the orthophotos (`at`, [the reading](board-reading-2026-12.md)). The other
seven are estimates.
For those `tools/tile_platforms.py` starts behind the stop post, fits the foot to the
platform band and checks for nearby shelters. The offset is measured in the
direction of travel. At Lihovar D check the elevated sidewalk under the mast
against the deck, since the ground lookup returns the street far below it.
Tiles with no boards field temporarily use the corresponding placement rule
on the page, which estimates every mast. Remove that path after the rebuilt platform layer is deployed.
The line and city games expose `game.pidBoards`. On the review page use
`window.tileObjects.pid.placements`. Each entry gives the source, position,
setback, reason, estimated status and which path supplied the mast.

## Rendering and checks

The first T3M canvas or detailed tram sign requests the tram matrix and
glyph tables. A failed font request is shared for 30 seconds before another
attempt. During loading, a blank 2 × 1 PID face and an instanced housing
prepare both programs for the canvas and the mirror. Both housing detail
levels share one material. The city also includes these samples when it
prepares the street lighting at dusk. On a missing or silent board script,
the ride continues without the affected display. A failed placement read
can be retried on a later tile after the loader’s retry delay. Rebuilt tiles
carry the full placement.

Each board
shares one 256 × 128 R8 texture across its two opposing faces (42.7 KiB
including mipmaps). Between 48 and 60 m the image blends into its last mip.
Beyond 60 m a populated board keeps its mean light and skips timetable
refreshes until the viewer returns.

The fleet reuses the body draw. Three padded masks per car occupy a shared
160 × 96 × 128 single-channel array (1.875 MiB before mipmaps). Upload the
changed car layer on a destination, call or page change. Each layer is 15,360
bytes. WebGL regenerates the mipmaps of the entire array after an update.
The four run offsets can spread page changes across four frames every two
seconds. Check frame times on the N100 before enabling `tramtypes` by default.

The platform faces
refresh on render, at most once per simulation second, and only rewrite a
texture when its visible fields change. There are no individual diode meshes,
lights or post-processing passes.

At about three framebuffer pixels per dot the shader resolves individual
discs. Near 1.3 pixels it finishes blending to area-weighted filtered coverage.
Foreshortening, render scale and mirrors affect this transition. Keep physical
size, average light and the original spacing as the letters disappear.

Run `python -I tools/test_all.py --browser -k test_tram_matrix -k test_tram_models -k test_pid_boards`.
Check a stationary image and then a moving view for shimmer, a stale next stop,
reversed panels, clipped accents, and light leaking between rows or vehicles.
The layout tests use synthetic schedules so the checks survive timetable changes.
