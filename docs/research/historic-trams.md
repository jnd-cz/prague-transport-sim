# Prague's historic two-axle trams

Five cars on the maintainer's photos of November and December 2026 (#1519): the motor cars 349, 412 and 2272 and the
trailers 723 and 1419. All five are built in code as light exterior models (`src/historicTrams.js`, drawn alone by
`tools/historic_trams.py`). None is driveable.

The photos stay with the maintainer. No pixel of one is in the repository, `raw/` or on GitHub. The models' areas of
colour, their lettering in a general serif face and the plain shield where the city's arms are were drawn anew. Christmas
garlands, banners, flags and event plates on the photos are not the cars' and are left out.

**No source read gives a figure measured on one of these five cars.** The works' type drawings of their series do (below).
Each value says whose it is.

## The type drawings

The Technical Museum in Brno has 1,027 drawings of trams online as large scans, nearly all of Prague's cars, from the works
and from the Electric Company ([Výkresy MHD](https://sbirkytmb.museion.cz/?kolekce=150533260), read on 2026-12-24). They
carry the museum's watermark, and reproducing them needs its consent. So none is kept here: only figures written on them are used.

57 other cars are modelled from these drawings, for a museum in the game (#1530): 47 of Prague's, one of Brno's, nine of other
places. The game does not load them. [museum-trams](museum-trams/README.md) lists them by city.

| Drawing | Shows | Figures read on it, mm |
|---|---|---|
| [24360a], Ringhoffer, 1:10 | the series of 349 as built in 1915: side, section, plan, end | 10,800 over the couplers, body 9,600, width 2,130, height 3,262, **wheelbase 3,600**, clerestory 1,160 wide under a roof of 1,490 |
| [866], Electric Company, June 1915 | outline sketches "348–358" | wheelbase 3,600, height 3,270 |
| [39695], Ringhoffer, 10 June 1928, 1:10 | the series of 2272 | 10,820, body 9,620, wheelbase 3,100, width 2,130, height 3,305.5, the same clerestory; the box with the line's number stands at the side of the roof |
| [74116], Ringhoffer-Tatra, 1:50 | trailers 1420–1480, the batch after 1419's | 11,610, body 10,410, wheelbase 3,650, width 2,130, height 2,935, end wall 1,540 wide, windows 1,150, mass 6,950 kg |
| [1124], Electric Company, March 1922, 1:10 | "359–418", the series of 412 as built | 10,800, body 9,600, height 3,240 |
| [977], Electric Company, January 1918, 1:10 | trailers 623–692 and, added in red, 708–767: the series of 723 | 7,990, body 6,990, width 2,100, height 2,930, wheelbase 2,500, axle 300 high (a wheel of 600) |
| [1395], Electric Company, 20 November 1929 | every motor car of the time with its main dimensions | 348–358, 359–498 and 2001–2050 with 3,600; from 359 on with the note "the wheelbase is being reduced to 3100" |

[24360a]: https://sbirkytmb.museion.cz/?kolekce=150533260&id=147844016
[866]: https://sbirkytmb.museion.cz/?kolekce=150533260&id=147844049
[39695]: https://sbirkytmb.museion.cz/?kolekce=150533260&id=148049954
[74116]: https://sbirkytmb.museion.cz/?kolekce=150533260&id=150193158
[1124]: https://sbirkytmb.museion.cz/?kolekce=150533260&id=147842985
[977]: https://sbirkytmb.museion.cz/?kolekce=150533260&id=150178558
[1395]: https://sbirkytmb.museion.cz/?kolekce=150533260&id=150216764

## Dimensions the models use

Metres, heights over the rail. `tools/test_historic_trams.py` holds the module's `CARS` to this table.

| Key | Value | Whose figure | Source |
|---|---|---|---|
| `349.length` | `10.8` | its own series as built; the list of 1929 has 10.65 | [24360a], [1395] |
| `349.body` | `9.6` | its own series as built | [24360a] |
| `349.width` | `2.13` | its own series | [24360a] |
| `349.height` | `3.262` | its own series | [24360a] |
| `349.wheelbase` | `3.1` | **read from the photo**: built with 3.6, shortened since (below) | photo of 2026-12-19, [24360a] |
| `349.wheel` | `0.865` | 205, a diameter | [205] |
| `412.length` | `10.8` | its series as built | [1124] |
| `412.body` | `9.6` | its series as built; the photo fits it | [1124] |
| `412.width` | `2.13` | 349's and 2272's series, before and after it | [24360a], [39695] |
| `412.height` | `3.24` | its series as built | [1124] |
| `412.wheelbase` | `3.1` | **read from the photo**: built with 3.6, which was "being reduced to 3100" in 1929 | photo of 2026-12-06, [1395] |
| `412.wheel` | `0.865` | 205, once Prague's 430 of the next batch, a diameter | [205] |
| `2272.length` | `10.82` | its own series | [39695], [2238] |
| `2272.body` | `9.62` | its own series | [39695], [2051] |
| `2272.width` | `2.13` | its own series | [39695], [2238] |
| `2272.height` | `3.305` | its own series, 3.3055 | [39695], [2238] |
| `2272.wheelbase` | `3.1` | its own series | [39695], [2238] |
| `2272.wheel` | `0.865` | 2238 and 2051 | [2238], [2051] |
| `723.length` | `7.99` | its own series | [977] |
| `723.body` | `6.99` | its own series | [977] |
| `723.width` | `2.1` | its own series | [977] |
| `723.height` | `2.93` | its own series | [977] |
| `723.wheelbase` | `2.5` | its own series | [977] |
| `723.wheel` | `0.6` | its own series, twice the axle's height | [977] |
| `1419.length` | `11.61` | over the couplers, the next batch and 1404 of its own | [74116], [1404] |
| `1419.body` | `10.41` | the same | [74116], [1404] |
| `1419.width` | `2.13` | the same | [74116], [1404] |
| `1419.height` | `2.935` | the same | [74116], [1404] |
| `1419.wheelbase` | `3.65` | the same | [74116], [1404] |
| `1419.wheel` | `0.58` | 1404 | [1404] |

[205]: https://expozicemhd.cz/exponaty/tramvaje/olomouc-elektricky-motorovy-vuz-c-205/
[2051]: https://expozicemhd.cz/exponaty/tramvaje/praha-elektricky-motorovy-vuz-c-2051/
[2238]: https://dpmo.cz/dpmo/historie/historicka-vozidla/o-tramvaji-c-223/
[1404]: https://expozicemhd.cz/exponaty/tramvaje/praha-vlecny-vuz-c-1404/

### What was measured on the photos

A side photo gives a car's proportions, not its size: the camera was fitted to posts that stand alike on both halves of
the car (residuals 3.5, 2.2 and 1.6 px for 349, 2272 and 1419), then one published length set the scale. The other
published figures check it:

| | Scale from | Then the photo gives | Published |
|---|---|---|---|
| 2272 | wheelbase 3.10 | body 9.6–9.7 m, eave 2.69 m | body 9.62 (2051) |
| 1419 | body 10.41 | wheelbase 3.6–3.7 m, axle 0.30 m high, door sill 0.41 m | wheelbase 3.65, wheel 0.58, floor about 0.39 m |
| 349 | body 9.62 | **wheelbase 3.1–3.2 m**, roof 3.23 m at the clerestory's edge | 3.6 (1905–09 and 1923 cars), height 3.26 |
| 412 | body 9.6 | **wheelbase 3.0–3.17 m**, window frames 0.87 m high | 3.6 as built, 3.1 after |
| 723 | body 6.99 | axles 1.27 m either side of the middle | wheelbase 2.5 |

- **349's wheelbase.** On the photo it is a third of the length over the dashes, as 2272's is. With 3.6 m between the axles
  the body would be 11 m long. The series was built with 3.6 m ([24360a]), and Prague shortened its cars of 3.6 m to 3.1 m: the
  list of 1929 says so of 359 to 498 and 2001 to 2050 ([1395]), though not yet of 348 to 358. No source read says when 349 was.
  The model follows the photo.
- **412 and 723** have no photo square on. The cameras of two photos at an angle were fitted to the drawings' posts
  (2.3 and 3 px off on average).
- **412's body is not its first.** A locomotive hit the car in 1944. [DPP's museum](https://muzeum.dpp.cz/cz/historicky-provoz/historicka-linka-41)
  says that the repaired car had a body built like the 2000 series'. An [enthusiasts' page](https://tram.rusign.com/cz/histor-c.htm)
  of about 2001 has the first body destroyed, a "somewhat atypical" new one in 1946, and another being built for the overhaul of
  1998 to 2000. The photos of 2026 show nine windows a side, narrow and wide in turn, where the drawing of its own series as
  built has them ([1124]). 2272's series has five equal ones ([39695]). The model follows the photos and that drawing.
- **The coupled pairs.** On the photo of 2026-12-06 the bodies of 2272 and 1419 stand 0.9 m apart. The published lengths
  over the couplers would leave 1.2 m. Coupled Prague heads lie side by side, so the model lets them overlap by 0.3 m.
  Where the drawbars turn (0.75 m behind the coupler's face) is an estimate.
- 1419's windows, corners and end wall are the drawing's ([74116]). Read off the photos alone: the motor cars' windows, doors
  and posts, the platforms' outline, the livery's bands, the running gear's parts, the collector (arms of about 1.4 and 1.95 m).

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
| Body | five windows a side, closed platforms with one-leaf doors, clerestory | nine windows a side, narrow and wide in turn, two-leaf doors, clerestory | five equal windows, two-leaf doors, clerestory | small, four windows a side, two glazed platforms with two-leaf doors, clerestory | riveted steel, plain rounded roof, four-leaf entrance in the middle |
| Collector today | pantograph | pantograph | pantograph | – | – |
| History | plough 4022, 4212 from 1963, line 91 since 1993 | crash in 1944, plough 4037, 4225 after 1965, back since 2000 with a new body | withdrawn 1973, back since 2009 | museum since 1997 | museum since 2002 |

**Livery.** Red dashes and panels on black, lined in gold, off-white posts, doors and window band, a cream-yellow lower
band with "ELEKTRICKÉ DRÁHY (KRÁL.) HLAV. MĚSTA PRAHY." on the motor cars, a white roof, black running gear. 349 has brown
window frames and a brass headlight, 412 and 723 frames of light wood, 2272 white posts. 412 and 2272 have a chrome
headlight, 723 none: a lamp with a red spot stands on its roof. No source read names the livery of these cars; the
colours are read off the photos by eye.

### Which photo shows what

Each is cited as the maintainer's photo of its date.

| Car | Photos | Shown | Not shown |
|---|---|---|---|
| 349 | 2026-11-21, one, on line 42 near Královský letohrádek; 2026-12-19, 23 in the loop at Radošovická on a special run | one side square on, both ends, the open door, the running gear, the panels without a banner (November) | the roof from above, the underside |
| 412 | 2026-12-06, eight at Královský letohrádek, line 42 | front, three-quarter, one side at an angle, running gear, the disc with the line's number at the front only | square on, the roof from above, the far side |
| 723 | 2026-12-06, three behind 412 | side at an angle, rear | square on, the roof from above, the front end, most of the running gear (drawn simply) |
| 2272 | 2026-12-06, fourteen in the loop at Malovanka, line 42 | one side, roof and front from above, an open platform | the front without decorations, the clerestory's side (a banner covers it: 349's panes are used) |
| 1419 | 2026-12-06, fourteen behind 2272 | one side square on, rear, roof, the coupling | the front end free, the underside |

Other cars on photos: the K2 7000 (2026-11-01 and 12-06, also on line 42; 20.4 m without couplers, 2.5 m wide,
[cs.wiki](https://cs.wikipedia.org/wiki/Tatra_K2)), the T6A5 8601 on line 23 (four days, 2026-11-17 to 12-12; 14.7 m,
[cs.wiki](https://cs.wikipedia.org/wiki/Tatra_T6A5)) and the T3 Coupé 5573 (one photo, 2026-11-21, Chotkova; 14.0 m,
[cs.wiki](https://cs.wikipedia.org/wiki/T3_Coupé)). The K2 and the T6A5 run in the timetable's service or beside these
cars and are bogie cars: types for the other trams' models, not for this module.

## Their service today

- **Line 42**, every day from Dlabačov, 17 rides at 30 min from 9:30 to 17:30, a loop of 50 min on workdays and 48 min at
  weekends: Dlabačov, Pohořelec, Brusnice, Pražský hrad, Královský letohrádek, Malostranská, Právnická fakulta, Čechův most,
  Dlouhá třída, Náměstí Republiky, Masarykovo nádraží, Jindřišská, Václavské náměstí, Vodičkova, Lazarská, Národní třída,
  Národní divadlo, Újezd, Tyršův dům, Malostranské náměstí, Malostranská, Královský letohrádek, Pražský hrad, Brusnice,
  Pohořelec, Dlabačov. The last three rides end at Pražský hrad
  ([DPP's sheet](https://jrportal.dpp.cz/jrportal3/LineList.aspx?t=2&mi=4&n=0&lc=42&d=2027-01-04),
  [stops](https://muzeum.dpp.cz/cz/historicky-provoz/historicka-linka-42)). Three trams a day serve it. The museum publishes
  [which cars](https://muzeum.dpp.cz/cz/historicky-provoz/vozy-ktere-potkate-v-ulicich) a few days ahead.
- **Line 41**, weekends and holidays in season (in 2026 from 28 March to 17 November), five rides every 90 min from 10:30 to
  16:30, Vozovna Střešovice – Výstaviště and back through the centre
  ([DPP's museum](https://muzeum.dpp.cz/cz/historicky-provoz/historicka-linka-41)).
- **Not in our data.** The pinned timetable (`raw/PID_GTFS.zip`, 21 October to 3 November 2026) has 37 tram lines and neither
  41 nor 42, though both ran on those days. The stops are all served by other lines, so the graph covers the way. The national
  timetable export has both, as 199041 and 199042, but without DPP's short days at Christmas and line 41's winter break (#1551).

## The models

| | Near: triangles, draw calls | Far (under 12 px a metre) | Shapes made in | Then a car set up in |
|---|---|---|---|---|
| 349, the first made | 5,154 in 5 | 258 in 1 | 14.0 ms | 15.4 ms |
| 412 | 5,238 in 5 | 274 in 1 | 7.4 ms | 1.5 ms |
| 723 | 3,940 in 5 | 238 in 1 | 3.9 ms | 0.8 ms |
| 1419 | 2,124 in 5 | 144 in 1 | 2.0 ms | 0.4 ms |
| 2272 | 4,186 in 5 | 258 in 1 | 2.9 ms | 0.5 ms |

- **The times** are one run of `tools/historic_trams.py --table` on the development PC, in the order the cars were made. The first
  one costs the most: 412 is as large as 349 and took half as long for its shapes and a tenth to set up, as the page had run the
  code once by then. The near shapes, the far shape and the setting up are a turn of the page's loop each, so the longest stop
  was about 15 ms. A slower machine will need longer (not measured): before these cars run in the game, the first car's work
  should be split or done ahead.
- A car is a body with a colour at each vertex, its glass, its lamps, a small sheet of lettering and the bars that move: the
  collector, which stands at the wire's height, and the coupled drawbars. Both ends are alike, built once and turned round.
- **Two axles on the track.** `src/articulated.js` places a rigid section on two supports. Each axle is a fixed bogie there,
  so the axles stand on the track's centre line `wheelbase` apart in a straight line and neither turns against the body.
  What the flanges take up shows as the pose's angle of attack.
- **Coupled.** `hangUnits` hangs each car on the drawbars of the one ahead, as `src/consist.js` does for two T3s, for cars
  that are not alike. Through the five tightest curves of the city's graph (19.3 to 19.8 m of
  radius) the bodies of 2272 and 1419 stay 0.55 m apart at least, those of 412 and 723 0.60 m, and a drawbar turns up to
  46° against its car as a pair enters or leaves a curve.
- **In the city**, behind `?historic=1` (`src/historicShow.js`): 349 stands by the track, 2272 with 1419 runs past it, or 412
  with 723 on `&historicRun=412`. 349, 2272 and 1419 near add 15 draw calls and 11,464 triangles
  (to 211 calls and 543,791 triangles at Královský letohrádek), from afar 3 calls and 660 triangles; 349, 412 and 723 add 15
  and 14,332. Posing them takes 0.06 to 0.2 ms a frame (five runs of 226 to 2,571 frames).
- **By night** the saloon's windows and the signs light up. The game has no night: only the tool's sheets and
  `?historic=night` show it.

## How 2272 drives

For a 2272 one can drive (#1552). Read on 2026-12-24 in the same collection of the museum in Brno. Figures only: no picture of
the drawings may be kept here.

| Drawing | What it gives |
|---|---|
| [ČKD DRA 1390], 17 February 1936 | speed and pull against motor current, two TM 60 motors, 5 + 4 driving notches |
| [ČKD DRA 1391], the same day | motor voltage against current at 5 to 40 km/h, 7 braking notches |
| [1163], 9 December 1922 | wiring of the cars of 1923 with a 4 + 3 / 6 drum controller, contact by contact |
| [Description to 39695], Ringhoffer | mechanical part of cars 2051 and on, the series of 2272 |
| [Kolben's specification], June 1913 | electrical equipment of cars 354–358, TM 40 motors |

[ČKD DRA 1390]: https://sbirkytmb.museion.cz/?kolekce=150533260&id=148088867
[ČKD DRA 1391]: https://sbirkytmb.museion.cz/?kolekce=150533260&id=148085562
[1163]: https://sbirkytmb.museion.cz/?kolekce=150533260&id=147849781
[Description to 39695]: https://sbirkytmb.museion.cz/?kolekce=150533260&id=147856989
[Kolben's specification]: https://sbirkytmb.museion.cz/?kolekce=150533260&id=147847485

**Stated.** 2272's series has two TM 60 motors of 44 kW and 4 + 3 driving and 6 braking notches
([car 2051](https://expozicemhd.cz/exponaty/tramvaje/praha-elektricky-motorovy-vuz-c-2051/)). On drawing 1163 a controller with
these notches runs the motors in series on 1 to 4 and in parallel on 5 to 7. Its resistor has five sections between the taps
a to f:

| | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| Driving, left in circuit | a–f | b–f | c–f | none | d–f | e–f | none |
| Braking, left in circuit | a–f | b–f | c–f | d–f | e–f | none | |

So 4 and 7 are the notches without a resistor. They are also the only two DPP's exam for drivers of historic trams allows one to
hold (`raw/reference/dpp/testy_d8_1_ridic_historicky_20260201.pdf`).

- Hand brake of 2272's series: leverage about 385, about 9,655 kg on eight blocks for 25 kg on the hand wheel, from either platform.
- The specification of 1913: gear 14 : 70 for the TM 40. The rail brake has one winding in the braking current and one fed from
  the trolley wire, so it works with sliding wheels too. The trailer is braked by a solenoid in the motor car's braking circuit.

**Derived from the two ČKD sheets**, read off at 13 currents from 25 to 145 A. The voltage per speed comes from the braking sheet.
With 500 V and 0.44 Ω a motor it gives the driving sheet's speeds on the two notches without a resistor within 0.7 % on average
and 2.2 % at worst.

| Motor current, A | 25 | 35 | 45 | 55 | 65 | 75 | 85 | 95 | 105 | 115 | 125 | 135 | 145 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Motor voltage per m/s, V | 71.3 | 77.1 | 81.3 | 85.1 | 88.7 | 92.2 | 95.0 | 97.7 | 100.1 | 101.9 | 103.9 | 105.7 | 107.4 |
| Pull of both motors, kN | 3.0 | 4.6 | 6.5 | 8.6 | 10.8 | 12.9 | 15.2 | 17.3 | 19.5 | 21.7 | 23.9 | 26.1 | 28.3 |

The resistors come out at 4.79, 3.17, 1.64, 0.87 and 0.40 Ω, from the driving and from the braking sheet within 0.05 Ω of each other.

**Estimated for 2272.** The sheets are for a car with 5 + 4 notches and smaller wheels, probably the one-way cars from 1935 on:
0.76 m on [their wheelset's drawing](https://sbirkytmb.museion.cz/?kolekce=150533260&id=149871038), 0.70 m on
[the museum's page of car 3005](https://expozicemhd.cz/exponaty/tramvaje/praha-elektricky-motorovy-vuz-c-3005/). Taken over with the
same gear and resistors, wheels of 0.865 m and 600 V:

- at 100 A a motor 10.6 to 11.5 km/h on notch 4 and 23 to 25 km/h on notch 7, with a pull of 15 to 16 kN: about 1 m/s² for 14 t;
- a top speed on the level of about 40 to 45 km/h, which lies beyond the end of the curves;
- 1 to 2 kN of braking on the first braking notch at 10 km/h, about 10 kN at 30 km/h.

**Not known:** the TM 60's gear and the resistors in 2272 itself, the rail brake's force, the platform's layout, the sounds.

## What a nostalgic line in the city game would still need

Not built. **Decided by the maintainer on 2026-12-24:** line 42 is to run on its real days and times, after the modern trams'
types (#1520), and 2272 is to be the first of these cars one can drive. #1551 and #1552 hold the two. Estimates are of work,
in sessions of an agent, with what was found in the code.

| Step | What is there | What is missing | Size |
|---|---|---|---|
| Trips | `src/gtfsRuns.js` cuts the day's vehicle runs from the pinned feed; the graph covers every stop of 42 | both lines' trips from the national export, once its terms of use are known, with DPP's exceptions in `data/truth.json` (#1551); the run cutter must take trips from two sources | 1–2 |
| The way | shapes are matched for the feed's trips (`tools/graph_routes.py`) | the loop of 42 matched from its stop list, its turning at Dlabačov | 1 |
| The type | #1520 gives the timetable's low-floor trams their types by line and depot, one geometry a type posed by bones; it has no hook yet for a geometry built elsewhere, a car without a collector or a set of unlike cars | 42 drawn with 2272 + 1419, 349, 412 + 723 or the K2 in turn; the cars' length in the followers' gaps and the stops' places | under 1 on top of that work |
| Speed | the other trams drive between their times at up to 50 km/h and 1.0 m/s² (`src/cityRuns.js` VMAX, ACC) | both by type. A photo caption gives 35 km/h for 2222; DPP's rule book states no limit for historic cars. 2272's motors would give about 1 m/s² and 40 to 45 km/h (above); what drivers use is not known | 1, with the traffic checks before and after |
| Stops | trams stand 20 s and open their doors | longer stands (boarding by steps, a conductor), no doors to animate on these models | under 1 |
| Checks | city drives by seed on five routes | the trams behind a slow car: how late lines 22 and 23 run. On the real street they share its track too | 1, a night's runs |

About five to seven sessions. The order: the type work first, then speed by type, which the timetable's real mix needs in
any case, then the trips.
