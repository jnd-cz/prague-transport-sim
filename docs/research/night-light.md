# Night and the light of the day (#1089, #1557)

Asked by the maintainer on 24 December 2026: how night should work so that the Christmas lights glow and the streets stay
drivable, and what real light by the time of day and the weather would take. The maintainer agreed to the steps below on
25 December 2026; the first two are built (#1557): `src/rail.js`, and `src/daylight.js` with `src/sun.js` and
`src/nightLight.js`. The menu's Light, or `&light=auto`, `day`, `night` in a city ride's address.

## What the photos ask for

About sixty of the maintainer's night photos, 6 to 12 December: the lamps are a warm orange, the road under them is lit in
one nearly unbroken band, house fronts are lit up to the lamp's height and dark above, the sky is a brown-grey, not black.
What a driver reads by: the lit road, the lit edge of a platform, signals, other vehicles' lamps, the own headlights on the
rails where a street has no lamps.

## How the trial draws it

1. **The lamp itself**: its glass shines (a flag in the model's colour bytes, no second material) with a soft glow round it,
   all glows of the page in one draw call. The figures' rope the same way, a small glow every 0.4 m.
2. **The light on the street**: one picture of the ground's light from above, 512 x 512 texels for 384 x 384 m round the
   camera, one soft disc a lamp, drawn when the camera has moved 8 m. Every lit material reads it once a pixel at its own
   place, so roads, platforms, trams, people and fronts are lit alike. A lamp more costs one small disc, not a light in every
   material. It keeps the ground's height too: a front is dark above the lamp's head, the river under a bridge stays dark.
3. **The own headlights**: one long soft shape in the same picture, drawn anew with every frame while a tram is driven (since
   step 2 a formula in the materials' code).
4. **Windows**: 28 % of a front's windows lit, the same ones every time. The share is a guess.
5. **The sky**: a dark brown-blue and a quarter of the day's light from it, so that nothing is quite black.

Real lights of the renderer would not do: three.js computes every light for every pixel of every material, and a street view
holds 30 to 90 lamps.

**What the trial costs**, own time a frame on the development machine (Intel Arc A770, 1280 x 720, standing in the cab for
7 s, 24 December, two rounds, Na Poříčí one), lamps alone against lamps, figures and night:

| Place | Lamps, ms | With the night, ms | Longest frame, ms |
|---|---|---|---|
| Chmelnice, a wide street | 1.36 / 1.41 | 1.75 / 2.22 | 340 / 122, by night 446 / 404 |
| Karlovo náměstí, a square | 6.99 / 7.95 | 8.52 / 12.75 | 78 / 141, by night 455 / 431 |
| Štvanice, a bridge | 3.49 / 3.65 | 5.88 / 5.61 | 140 / 145, by night 370 / 726 |
| Bílá labuť, Na Poříčí with its stars | 4.06 | 7.32 | 139, by night 564 |

That is 0.4 to 4.8 ms more, too much to put into the game as it is: it has not been tried on the N100 of the roadmap's goal.
Step 2 below does it otherwise: the headlights need no picture drawn every frame, and the shaders are made ahead of dusk, one
after another, and one material a frame takes its own, where the trial changed every material at once.

## Real light by the clock and the weather

- **The sun's place** needs no data: a formula of ten lines from the date and the clock. Tried against the forecast's own
  times for 24 December: sunrise 7:59, sunset 16:03, both to the minute. Civil dusk, when the lamps go on, 16:42.
- **The weather**: the game asks Open-Meteo for `temperature_2m` alone (`src/weather.js fetchForecast`). The same request
  answers `cloud_cover`, `direct_radiation`, `diffuse_radiation`, `precipitation`, `snowfall`, `visibility` and `weather_code`
  by the hour, tried on 24 December: 3.5 kB in place of 1.4 kB, no key, no second request.
- **What they set**

| From | Sets |
|---|---|
| the sun's height | the sky's and the fog's colour (day, low sun, blue hour, night), the light from the sky |
| the sun's height and way | the sun's direction, warmer as it sinks |
| direct against diffuse radiation | how strong the sun is beside the sky: hard on a clear day, none under cloud |
| the sky's light under a threshold | the lamps, windows, other trams' and cars' lights on |
| visibility | the fog's distance |
| precipitation, snowfall, temperature | rain, wet streets, snow, which today the menu alone sets |

### Whose time: the maintainer's rules (24 December 2026)

The light follows the game's clock always. The weather outside cannot: the game's clock is often not the real one.

1. **Within an hour of the real time** the game shows Prague's weather as it is, asked again every 30 minutes and blended over
   some minutes, so that no cloud jumps. (Read here as the time of day: the timetable's date is the feed's, seldom today.)
2. **Further away**: a steady weather or the player's pick in the menu. The menu's list gets "Prague now" beside today's four;
   its second choice says what holds when the clock is too far off.
3. **What is drawn and what the rail does come apart.** Today one word (`dry`, `rain`, `leaves`, `snow`) sets the sky, the rain,
   the wet or white ground and, in the simulation, the grip (0.30, 0.17, 0.15, 0.12), the leaves' slippery patches and the ice
   at crossings (`src/game.js _initAdhesion`, the city's in `src/rideGame.js`). Two values take its place: **the look** (cloud,
   sun, falling rain or snow, wet or white ground, fog), free to change by the minute, and **the rail** (dry, wet, leaves, snow),
   which the simulation alone reads. The rail's choice in the menu: "by the weather" or one of the four.
4. A changing rail must stay repeatable: with "by the weather" it changes only at moments written into the run's record, so that
   a replay, a shared result and a seeded test see the same rail. The temperature, which the heating and the fans read, is
   apart already and follows the same record.

### Later: weather by the game's clock, from a server of our own

A small service records the weather every 5 to 15 minutes and answers "Prague on this day at this hour". What the sources hold,
looked up on 24 December 2026:

| Wanted | Source | What it gives | Open |
|---|---|---|---|
| past hours | Open-Meteo, the same request with `past_days` (0 to 92 by its documentation) | the last 7 days asked for came back whole, every field, 12.6 kB | a few weeks of the past need no recorder at all |
| the next days | the same, `forecast_days` | hourly; every 15 minutes with `minutely_15` | |
| rain and snow as they fell | the Czech weather institute's radar, `opendata.chmi.cz`, `maxz` | a picture every 5 minutes, 1 km a pixel, 3 to 34 kB; the folder went back 7 days | its licence: none is stated in the data's description. To be asked before a recorder is built |
| rain in the next hour | the same, `fct_maxz` | the echoes moved on 10 to 60 minutes ahead, every 5 minutes | as above |
| thunderstorms | Open-Meteo `lightning_potential`, every 15 minutes | a model's likelihood, not strikes seen | no open data of lightning strikes was found |

The recorder is worth its upkeep for three things: the radar's shower that really crossed the street at 17:10, one question to
the source in place of one a player (Open-Meteo's free use is for non-commercial projects, under 10,000 calls a day), and a game
that keeps its weather when a source is away. The first two points above need none of it.

## Steps, each its own change

1. **The look and the rail apart**: two values in place of one word, the menu's second choice, the run's record. Nothing drawn
   changes, and seeded runs must come out the same to the last figure. First, because every later step would touch it.
2. **The clock's light**: the sun's formula and a table of colours by its height (`src/sun.js`), the menu's "Light: by the
   clock, day, night", the lamps, windows and Christmas figures from civil dusk to civil dawn (`src/daylight.js`); our
   headlights show on the road from the sun 2 degrees under the horizon, half an hour before the lamps. Seeded runs, page
   tests and the performance test keep the day's light. Built with it, from step 3: every lit material takes the street's light
   where its program is made (`src/litMaterials.js`), in place of the trial's search of the scene; and the headlights are a
   formula in that code, not a picture drawn with every frame.
3. **The lamps by day too**: their models on by default, once the published tiles name their types. Until then a lamp
   whose type is unknown stands as a plain post, after dark only.
4. **Prague's weather now**: cloud, direct sun, visibility, rain and snow within the hour, every 30 minutes.
5. **Other vehicles**: trams' lit saloons and headlights, cars' beams in the same picture; shop windows, stops, signals and
   signs, some of which today keep a day's brightness at night. The stops' furniture as models (`?gfx=stops`) is lit as on
   the photos: [what shines](stop-furniture.md#after-dark-and-the-roofs-glass-by-day-1557). A shelter's lights are discs in
   the street's picture like a lamp's, their ground reckoned 6 m lower, for the picture knows no roof: the light fades out
   above the shelter instead of climbing the house behind it.
6. **Wet streets by night**: the lamps' streaks on wet asphalt, much of what makes the photos look as they do. It costs the most
   per pixel.
7. **The weather server**: past days and the radar's showers by the game's clock, after the licence is answered.

Shadows are no part of this: the game draws none, and the low sun of winter would ask for them first.
