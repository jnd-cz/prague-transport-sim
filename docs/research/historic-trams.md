# Prague's historic two-axle trams

Five cars on the maintainer's photos of November and December 2026 (#1519): the motor cars 349, 412 and 2272 and the
trailers 723 and 1419. The motor cars 349 and 2272 and the trailer 1419 are built in code as light exterior models
(`src/historicTrams.js`, drawn alone by `tools/historic_trams.py`). None is driveable.

The photos stay with the maintainer. No pixel of one is in the repository, `raw/` or on GitHub. The models' areas of
colour, their lettering in a general serif face and the plain shield where the city's arms are were drawn anew. Christmas
garlands, banners, flags and event plates on the photos are not the cars' and are left out.

**No source read gives a figure measured on one of these five cars.** The data sheets are of cars of the same series, or
of the next one. Each value below says whose it is.

## Dimensions the models use

Metres, heights over the rail. `tools/test_historic_trams.py` holds the module's `CARS` to this table.

| Key | Value | Whose figure | Source |
|---|---|---|---|
| `349.length` | `10.82` | over the couplers, Olomouc 205 (ex-Prague 430, 1923); a playing card of its sister 351 says 10.8 | [205], [351] |
| `349.body` | `9.62` | Prague 2051 (1927); 205 has 9.60, a page on 351 says 10.00 without telling how measured | [2051], [205], [351] |
| `349.width` | `2.13` | 205 | [205] |
| `349.height` | `3.262` | the cars of 1905–09; 205 has 3.260 | [KE], [205] |
| `349.wheelbase` | `3.1` | **read from the photo**, against 3.6 for the cars of 1905–09 and for 205 (below) | photo of 2026-12-19 |
| `349.wheel` | `0.865` | 205, a diameter | [205] |
| `2272.length` | `10.82` | 2238 and 2051 of its own series 2051–2317 | [2238], [2051] |
| `2272.body` | `9.62` | 2051 | [2051] |
| `2272.width` | `2.13` | 2238 and 2051 | [2238], [2051] |
| `2272.height` | `3.305` | 2238; 2051 has 3.300 | [2238], [2051] |
| `2272.wheelbase` | `3.1` | 2238 and 2051 | [2238], [2051] |
| `2272.wheel` | `0.865` | 2238 and 2051 | [2238], [2051] |
| `1419.length` | `11.61` | over the couplers, 1404 of the same batch of 1933 | [1404] |
| `1419.body` | `10.41` | 1404 | [1404] |
| `1419.width` | `2.13` | 1404 and the series 1301–1580 | [1404], [Krasin] |
| `1419.height` | `2.935` | 1404 and the series | [1404], [Krasin] |
| `1419.wheelbase` | `3.65` | 1404 | [1404] |
| `1419.wheel` | `0.58` | 1404 | [1404] |

[205]: https://expozicemhd.cz/exponaty/tramvaje/olomouc-elektricky-motorovy-vuz-c-205/
[2051]: https://expozicemhd.cz/exponaty/tramvaje/praha-elektricky-motorovy-vuz-c-2051/
[2238]: https://dpmo.cz/dpmo/historie/historicka-vozidla/o-tramvaji-c-223/
[1404]: https://expozicemhd.cz/exponaty/tramvaje/praha-vlecny-vuz-c-1404/
[Krasin]: https://cs.wikipedia.org/wiki/Krasin_(tramvaj)
[KE]: https://imhd.sk/ke/vehicle-type-description/654/Ringhoffer-1-39
[351]: https://tramtravels.com/tram/prague-railcar-351

### What was measured on the photos

A side photo gives a car's proportions, not its size: the camera was fitted to posts that stand alike on both halves of
the car (residuals 3.5, 2.2 and 1.6 px for 349, 2272 and 1419), then one published length set the scale. The other
published figures check it:

| | Scale from | Then the photo gives | Published |
|---|---|---|---|
| 2272 | wheelbase 3.10 | body 9.6–9.7 m, eave 2.69 m | body 9.62 (2051) |
| 1419 | body 10.41 | wheelbase 3.6–3.7 m, axle 0.30 m high, door sill 0.41 m | wheelbase 3.65, wheel 0.58, floor about 0.39 m |
| 349 | body 9.62 | **wheelbase 3.1–3.2 m**, roof 3.23 m at the clerestory's edge | 3.6 (1905–09 and 1923 cars), height 3.26 |

- **349's wheelbase.** On the photo it is a third of the length over the dashes, as 2272's is. With 3.6 m between the axles
  the body would be 11 m long. The published 3.6 m is of other cars, and some of those were shortened to 3.1 m later
  ([KE]). 349 was a snow plough from 1963 until its return to its passenger form, and transphoto.org gives a new body
  around 1924–27, marked uncertain. The model follows the photo.
- **The coupled pair.** On the photo of 2026-12-06 the bodies of 2272 and 1419 stand 0.9 m apart. The published lengths
  over the couplers would leave 1.2 m. Coupled Prague heads lie side by side, so the model lets them overlap by 0.3 m.
  Where the drawbars turn (0.75 m behind the coupler's face) is an estimate.
- Read off the photos alone: windows, doors, posts, the platforms' outline, the livery's bands, the running gear's
  parts, the collector (arms of about 1.4 and 1.95 m).

## The cars

All were built by Ringhoffer in Smíchov ([tram.mobilnitabla.cz](https://tram.mobilnitabla.cz/vuz/349), one page a car by
its number, which also gives the works numbers and motors).

| | 349 | 412 | 2272 | 723 | 1419 |
|---|---|---|---|---|---|
| Kind | motor car | motor car | motor car | trailer | trailer, "Krasin" |
| Built, works no. | 1915, 85229 | 1920, 106988 | 1931, 124593 | 1920, 107010 | 1933, 125373 |
| Series | 348–358 | 359–498 | 2051–2317 | 708–767 | 1301–1580 |
| Motors | 2 × TM 60 since 1954 | 2 × TM 60 since 1933 | 2 × TM 60 | – | – |
| Mass empty | 12.0 or 12.7 t (351) | 12.0 t (205, 2051) | 12.0 t (2238, 2051) | 4.4 t (series) | 6.7 t (1404), 7.6 t (series) |
| Seats | 24 (351) | 24 | 24 (2238) | 18 (series) | 32 (1404) |
| Body | five windows a side, closed platforms with one-leaf doors, clerestory | as the 2000s, two-leaf doors, clerestory | five equal windows, two-leaf doors, clerestory | small, two glazed platforms | riveted steel, plain rounded roof, four-leaf entrance in the middle |
| Collector today | pantograph | pantograph | pantograph | – | – |
| History | plough 4022, 4212 from 1963, line 91 since 1993 | plough 4037, 4225 after 1965, back since 2000 | withdrawn 1973, back since 2009 | museum since 1997 | museum since 2002 |

**412 and 723 are studied, not modelled.** After hitting a locomotive in 1944, 412 got a body like the 2000 series
([DPP's museum](https://muzeum.dpp.cz/cz/historicky-provoz/historicka-linka-41)). Its wheelbase is not published: 3.6 and
3.1 m are both possible. For 723 the length over the couplers, the wheelbase and the wheels were not found (body 6.99 ×
2.10 × 3.00 m for the series, [cs.wiki](https://cs.wikipedia.org/wiki/Vlečné_vozy_Ringhoffer_série_596–615,_623–692,_708–767_(Praha))).
The trailer 1207 of another series is not a stand-in.

**Livery.** Red dashes and panels on black, lined in gold, off-white posts, doors and window band, a cream-yellow lower
band with "ELEKTRICKÉ DRÁHY (KRÁL.) HLAV. MĚSTA PRAHY." on the motor cars, a white roof, black running gear. 349 has brown
window frames and a brass headlight, 2272 white posts and a chrome one. No source read names the livery of these cars; the
colours are read off the photos by eye.

### Which photo shows what

Each is cited as the maintainer's photo of its date.

| Car | Photos | Shown | Not shown |
|---|---|---|---|
| 349 | 2026-11-21, one, on line 42 near Královský letohrádek; 2026-12-19, 23 in the loop at Radošovická on a special run | one side square on, both ends, the open door, the running gear, the panels without a banner (November) | the roof from above, the underside |
| 412 | 2026-12-06, eight at Královský letohrádek, line 42 | front, three-quarter, running gear | the roof, the far side |
| 723 | 2026-12-06, three behind 412 | side at an angle, rear | square on, the roof, the running gear |
| 2272 | 2026-12-06, fourteen in the loop at Malovanka, line 42 | one side, roof and front from above, an open platform | the front without decorations, the clerestory's side (a banner covers it: 349's panes are used) |
| 1419 | 2026-12-06, fourteen behind 2272 | one side square on, rear, roof, the coupling | the front end free, the underside |

Other cars on photos: the K2 7000 (2026-11-01 and 12-06, also on line 42; 20.4 m without couplers, 2.5 m wide,
[cs.wiki](https://cs.wikipedia.org/wiki/Tatra_K2)), the T6A5 8601 on line 23 (four days, 2026-11-17 to 12-12; 14.7 m,
[cs.wiki](https://cs.wikipedia.org/wiki/Tatra_T6A5)) and the T3 Coupé 5573 (one photo, 2026-11-21, Chotkova; 14.0 m,
[cs.wiki](https://cs.wikipedia.org/wiki/T3_Coupé)). The K2 and the T6A5 run in the timetable's service or beside these
cars and are bogie cars: types for the other trams' models, not for this module.

## Their service today

- **Line 42**, every day from Dlabačov, 17 rides at 30 min from 9:30 to 17:30, a loop of about 50 min: Dlabačov, Pohořelec,
  Brusnice, Pražský hrad, Královský letohrádek, Malostranská, Právnická fakulta, Čechův most, Dlouhá třída, Náměstí
  Republiky, Masarykovo nádraží, Jindřišská, Václavské náměstí, Vodičkova, Lazarská, Národní třída, Národní divadlo,
  Újezd, Tyršův dům, Malostranské náměstí, Malostranská, Královský letohrádek, Pražský hrad, Brusnice, Pohořelec, Dlabačov
  ([timetable](https://prague.eu/cs/jizdni-rad/), [stops](https://muzeum.dpp.cz/cz/historicky-provoz/historicka-linka-42)).
- **Line 41**, weekends and holidays from 28 March to 17 November 2026, about 10:00–18:00 every 90 min, Vozovna Střešovice –
  Výstaviště and back through the centre ([DPP's museum](https://muzeum.dpp.cz/cz/historicky-provoz/historicka-linka-41)).
- **Not in our data.** The pinned timetable (`raw/PID_GTFS.zip`, 21 October to 3 November 2026) has 37 tram lines and neither
  41 nor 42, though both ran on those days. The stops are all served by other lines, so the graph covers the way.

## The models

| | Near: triangles, draw calls | Far (under 12 px a metre) | Shapes made in |
|---|---|---|---|
| 349 | 5,210 in 5 | 240 in 1 | |
| 2272 | 4,242 in 5 | 240 in 1 | |
| 1419 | 2,180 in 5 | 144 in 1 | |

- A car is a body with a colour at each vertex, its glass, its lamps, a small sheet of lettering and the bars that move: the
  collector, which stands at the wire's height, and the coupled drawbars. Both ends are alike, built once and turned round.
- **Two axles on the track.** `src/articulated.js` places a rigid section on two supports. Each axle is a fixed bogie there,
  so the axles stand on the track's centre line `wheelbase` apart in a straight line and neither turns against the body.
  What the flanges take up shows as the pose's angle of attack.
- **Coupled.** `hangUnits` hangs each car on the drawbars of the one ahead, as `src/consist.js` does for two T3s, for cars
  that are not alike. Through the five tightest curves of the city's graph (19.3 to 19.8 m of
  radius) the bodies of 2272 and 1419 stay 0.54 m apart at least, and a drawbar turns up to 46° against its car as the
  pair enters or leaves a curve.
- **By night** the saloon's windows and the signs light up. The game has no night: only the tool's sheets and
  `?historic=night` show it.

## What a nostalgic line in the city game would still need

Not built. Estimates are of work, in sessions of an agent, with what was found in the code.

| Step | What is there | What is missing | Size |
|---|---|---|---|
| Trips | `src/gtfsRuns.js` cuts the day's vehicle runs from the pinned feed; the graph covers every stop of 42 | a small timetable of our own: 17 rides of 42 a day and the days of 41, written as trips with their stops, source and validity in `data/truth.json`; the run cutter must take trips from two sources | 1–2 |
| The way | shapes are matched for the feed's trips (`tools/graph_routes.py`) | the loop of 42 matched from its stop list, its turning at Dlabačov | 1 |
| The type | #1520 gives the timetable's low-floor trams their types by line and depot, one geometry a type posed by bones | 42 drawn with 2272 + 1419, 349, 412 + 723 or the K2 in turn; the cars' length in the followers' gaps and the stops' places | under 1 on top of that work |
| Speed | the other trams drive between their times at up to 50 km/h and 1.0 m/s² (`src/cityRuns.js` VMAX, ACC) | both by type. A photo caption gives 35 km/h for 2222; DPP's rule book states no limit for historic cars. About 0.5 m/s² is an estimate | 1, with the traffic checks before and after |
| Stops | trams stand 20 s and open their doors | longer stands (boarding by steps, a conductor), no doors to animate on these models | under 1 |
| Checks | city drives by seed on five routes | the trams behind a slow car: how late lines 22 and 23 run. On the real street they share its track too | 1, a night's runs |

About five to seven sessions. The order: the type work first, then speed by type, which the timetable's real mix needs in
any case, then the trips.
