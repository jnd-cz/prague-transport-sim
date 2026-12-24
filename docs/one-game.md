# One game: what only the line game has, and how it goes

The plan for [#1413](https://github.com/jnd-cz/prague-transport-sim/issues/1413) and step 4 of [ROADMAP.md](../ROADMAP.md).
Read on main `1a2adb21` and brought to `c16514fc` (23 December 2026). A place in `src/` is given by its function's name; where
that is a long one, by `c16514fc`'s line. Three tables come from a tool:

```
python -I tools/one_game.py            # the code by module; --units lists each function
python -I tools/one_game.py --write    # writes the tables of this file again
```

"The line game" is `index.html?line=9|17|22|23|37`. "The city" is the same page without a line or with `?line=city`.
"Listed" means that ROADMAP.md's parity list names the gap.

## In short

- **The line game cannot go yet.** 14 issues of the parity list are open. This reading found **59 more gaps** that the
  list does not hold (R, P, D, M, E, T and B below). 21 of them, in bold, should be closed first; the rest are small. Six
  have an open issue of their own already, named with them.
- **The city's data still come out of the lines' files in two places** (B1, B2): the ground's filled pits and the height
  of the rails. And without a built line a rebuild makes none of the city's heights and tiles (B3).
- **What goes:** about 7,900 lines of `src/`, 51 data files (282.7 MB, 31 % of the published data), 14 tools and
  the line mode of 39 more, 43 page tests (29 of them are needed anew for the city), 36 texts in each language.
- **What must be moved out first:** the city runs 12 methods of `src/game.js`, five of `src/gameView.js` and constants
  of `src/lineJunctions.js` and `src/lineFiles.js`. These files look like the line game's; parts of them are not.
- **The first load can shrink at once, before any parity work.** The page downloads the whole line game to show the city.
  Loaded only when a line is asked for, it takes 208 kB (76 kB gzip) off the start, 395 kB (139 kB) once the shared code
  is moved out, and 449 kB (154 kB) of 3.01 MB when it is gone.
- **Machine time saved:** 22 minutes for each change now compared on the five lines too, 21-27 minutes a night,
  16 minutes of the browser matrix's 103, some 30 of a full rebuild's 118.

## 1. The parity gaps

### 1.1 On the list

| Issue | State | What is left on the city |
|---|---|---|
| [#1308](https://github.com/jnd-cz/prague-transport-sim/issues/1308) checks | open, draft PR #1480 | seven checks refused, comfort and the cars' counts (#1480), the street bot, the export of the built world |
| #1309 collision, sand, messages | closed | done; the outcome differs by decision (10 s hold, no jump of the clock) |
| #1310 grip and climate | closed | done; the leaf mash is not drawn (D4) |
| [#1311](https://github.com/jnd-cz/prague-transport-sim/issues/1311) obstacles | open | all of it: parked cars, people on the track, the bell clearing them, the menu's option (`src/rideGame.js:120`) |
| [#380](https://github.com/jnd-cz/prague-transport-sim/issues/380) speed switches | open | see the issue; the autopilot's selector is R7 |
| [#1252](https://github.com/jnd-cz/prague-transport-sim/issues/1252), [#1254](https://github.com/jnd-cz/prague-transport-sim/issues/1254) switches' locking | open | the city has more than the line game already |
| #1261 a run's end | closed | done |
| #1190 cars | closed | done, less R1-R5 |
| [#1191](https://github.com/jnd-cz/prague-transport-sim/issues/1191), [#1192](https://github.com/jnd-cz/prague-transport-sim/issues/1192) lane changes, walkers | open | what the line game does is there: both games use the same code |
| [#1193](https://github.com/jnd-cz/prague-transport-sim/issues/1193) traffic on the city's page | open | R3-R5 fit it |
| [#1203](https://github.com/jnd-cz/prague-transport-sim/issues/1203) passengers | open | works; P2-P6 fit it |
| #1312 weather and options, #1314 track signs | closed | done, less D4 |
| [#1313](https://github.com/jnd-cz/prague-transport-sim/issues/1313) trams posed, the switch iron | open | indicators at a kerb stop, the T3M's side display |
| [#71](https://github.com/jnd-cz/prague-transport-sim/issues/71) collector | open | ours is done; the timetable's trams keep theirs at one height |
| [#1058](https://github.com/jnd-cz/prague-transport-sim/issues/1058) stop signs | open | see the issue |
| [#1315](https://github.com/jnd-cz/prague-transport-sim/issues/1315) loading screens | open | D3 fits it |
| [#1060](https://github.com/jnd-cz/prague-transport-sim/issues/1060) voltage | open | all of it: 600 V always, other trams load nothing (`Feeding`, `src/electric.js:30-77`, waits for it) |

### 1.2 Not on the list

**Bold** ones change how a drive goes, are seen at once, or block the removal: recommended before it.
The others are small, or can be dropped by a decision.

**The rules and the traffic**

| | What the line game does | The city | Evidence |
|---|---|---|---|
| **R1** | Our autopilot waits before a junction while the tram ahead stands just past it | no rule: `keepClear` gives null. The comment waits for the cross streets' cars, which came with #1190. Trams already keep off each other's way (`cityTrams.js` `CityTrams._crossings`); nothing keeps us off the cars' | `game.js` `Game.keepClear`, `autopilot.js:240`; `rideGame.js` `RideGame.keepClear`, `cityTraffic.js` `cityTraffic` |
| **R2** | Cars standing on our track before our signal get their light first | nothing on the city asks for it; draft PR #1447 brings it | `lineJunctions.js:218-233`, `junction.js:479-495` |
| **R3** | Cars wait behind any tram at a stop in the street | behind ours, and only on a run; not behind a timetable tram, not in the free ride. [#1437](https://github.com/jnd-cz/prague-transport-sim/issues/1437) works on the same stops and does not name this | `traffic.js` `Traffic._stopHeld`, `cityTraffic.js` `cityTraffic` |
| **R4** | A car does not start over tracks where a tram stands across its way out | the rule reads only the line game's random trams, so timetable trams do not count | `traffic.js` `Traffic._tramInWay` |
| R5 | Cars keep to their side beside both tracks | beside our own route's track only; and the distance kept on a lane is not renewed after a new route (a defect, on #733) | `traffic.js` `Traffic._across`, `Traffic._routeMade` |
| **R6** | A contact works for its switch wherever it lies | one that lies before an earlier fork is dropped and not announced. 314 of 707 contacts lie on another edge than their switch; 124-168 (two counts from the placement file) more than 4.5 m before another facing fork. Only without automatic switches | `cityDrive.js:750-755`, `rideGame.js` `RideGame.nextContact`; `game.js` `Game._updateSwitches` |
| R7 | The autopilot sets a speed switch's selector | it looks in a list that the city does not fill. Only without automatic switches | `autopilot.js:412-418`, `rideGame.js` `RideGame._switches` |
| R8 | A turn planned past a short second lane | needs the line's opposite track | `traffic.js` `Traffic._seq` |
| **R9** | Real time down to 4 frames a second | below 10 frames a second the city runs slow. [#609](https://github.com/jnd-cz/prague-transport-sim/issues/609) is this rule | `main.js` `STEP`; `cityDrive.js:1179` |

**Passengers, words and points**

| | What the line game does | The city | Evidence |
|---|---|---|---|
| **P1** | "Emergency brake: standing passengers thrown forward" | missing; draft PR #1480 brings the comfort rule and the curve's message, not this one | `game.js` `Game._updateRules` |
| **P2** | At a change of number (9 goes on as 10) people may stay aboard | everybody gets off at each trip's end. The guides promise it | `game.js` `Game._initStops`; `rideGame.js` `RideGame._runStops`, `stopCrowd.js` `crowdAt` |
| P3 | The door the driver left by with the switch iron stays open while somebody waits at it | it always shuts, at 15 points a person | `game.js` `Game._ironOut`; `rideGame.js` `RideGame._ironOut` |
| P4 | Those coming go to another door when the driver changes between doors I and II | they keep the one they were given | `game.js` `Game._openDoors`; `rideGame.js` `RideGame._openDoors` |
| P5 | As many come as in the line's interval | 10 minutes for every line and hour | `game.js` `Game._comeTo`; `rideGame.js` `COME_HEADWAY`, `RideGame._comeTo` |
| P6 | People waiting for other lines, by the lines that stop there | always as for two lines | `game.js` `Game._initStops`; `rideGame.js` `RideGame._runStops`, `stopCrowd.js` `crowdAt` |
| P7 | A sound when a contact sets a switch | none | `game.js` `Game._updateSwitches`; `cityDrive.js:750-755` |
| P8 | The single-track section's own sign on the desk, message, and 600 points for a head-on collision | an ordinary signal, and 400 points. The 300 points for passing it are there (Letenská, the one such section) | `chips.js` `chipsOf`, `game.js` `Game._updateGauntlets`; `rideGame.js` `SECTION_PENALTY`, `RideGame._stepSignals` |
| P9 | The line's number on the info screen and the desk's timetable | the row is empty | `rideGame.js:127`; `hud.js` `Hud.update`, `panel.js` `Panel.update` |

**What is drawn**

| | What the line game does | The city | Evidence |
|---|---|---|---|
| **D1** | Buildings, trees and wires to the end of the fog | only on the tiles whose ground is drawn in detail, 400 m round the camera. [#1321](https://github.com/jnd-cz/prague-transport-sim/issues/1321) covers it | `main.js` `frame`; `cityMain.js:135`, `:167`, `tileObjects.js` `TileObjects.tick` |
| **D2** | Small things hidden by distance | all drawn: 290 more draw calls and 0.6 M triangles at Národní divadlo, by the code's own note | `nearbatch.js`; `tileObjects.js:182-185` |
| **D3** | The first frame and its programs made behind the loading screen (it took 0.86 s) | the screen closes first | `main.js` `start` |
| D4 | The leaf mash on the rails | slippery, but not seen (#1312 closed with it left) | `gameView.js:97-110`, `rideGame.js:1268` |
| D5 | Cars drawn between two steps | where the last step left them ([#1438](https://github.com/jnd-cz/prague-transport-sim/issues/1438); our tram and the timetable's are drawn between) | `between.js`; `cityDrive.js:1230` |
| D6 | Other trams lean with the track | upright | `cityTrams.js` `_at` |
| D7 | Other trams fade in and out | they appear at 800 m and go at 900 m | `cityTrams.js` `NEAR`, `LEAVE` |
| D8 | The driver out with the iron is a modelled person | a figure of boxes | `cityDrive.js:1092-1111`, `runCrowd.js:23` |
| D9 | Flat covers left out of the mirror | drawn in it | `cityDrive.js:230` |
| D10 | A resized window drawn at once behind the menu | blank for up to 250 ms | `cityDrive.js:1279` |
| D11 | The start waits for the signs' font | it does not, so a sign's face may keep the substitute | `main.js` `figureFont`, `start` |
| D12 | The ground in detail 1,000 m ahead on the route | 400 m round the camera only: the page gives the tiles no route. [#1321](https://github.com/jnd-cz/prague-transport-sim/issues/1321) says so | `groundFile.js` `WINDOW_AHEAD`, `windowPoints`; `main.js` `frame`, `cityDrive.js:1276` |

**The page**

| | What the line game does | The city | Evidence |
|---|---|---|---|
| **M1** | The browser tab names its line | always "Line 22" | `i18n.js` `currentLine`, `applyStatic`, `index.html:20` |
| M2 | The touch buttons change with the language | after a reload only | `main.js:426`; `cityMenu.js:176` |
| M3 | The sound of a crash fades at a shift's end | cut in 0.05 s | `audio.js:662-672`; `cityDrive.js:1196` |
| M4 | The feedback note holds the seed, weather, obstacles and passengers | none of them | `main.js:761-783`; `cityDrive.js:980-992` |
| M5 | The far scenery is left out if made for another build | not tested | `main.js:141-148`; `cityMain.js:49-54` |
| M6 | The console lists where the data fell back to a rule | nothing | `provenance.js:26-46` |
| M7 | Review mode rests while its camera is still | it draws every frame | `cityMain.js:160` |

**The developer's views**

| | What the line game does | The city | Evidence |
|---|---|---|---|
| E1 | F8 shows what holds each standing car, the lowered kerbs and OSM's stop-line nodes | none of the three | `debugOverlay.js:162-214`, `heldFeatures`; `cityOverlay.js:26-27` |
| E2 | Review mode: the height profile of a card, kerb and seam findings, the survey's source lines, the tracks by source, heights over the bare grid (`heights=dem`) | none; the last would throw | `review.js:1360`, `Review._card`, `Review._loadSource`, `reviewView.js` `ReviewView.heights` |
| E3 | The waits graph says why our tram stands | it never does | `traffic.js` `Traffic._noteWaits`; `cityTraffic.js` `cityTraffic` |

**The checks, tests and tools**

| | What hangs on the lines | Evidence |
|---|---|---|
| **T1** | **Done (#1512, 24 December 2026):** `tiers.py` reads from the pages' imports whether a change asks for the lines, the city's routes or both; the smoke run drives the city without a line's file; the nightly publishes each half by itself. At step 8 the line half of each goes | `tiers.py` `page_modules`, `city_steps`; `test_all.py` `SMOKE_LINE`; `autodeploy.py` `HALVES` |
| T2 | About 13 lints of what is drawn have no city count: signs and signals inside the swept tram, track spacing, track in buildings, what carries the rails, steps of an oncoming tram, wire spans, decks cutting a tram, ground through a deck, underpass heights, street waves, the drawn ground against the read one, lanes off the carriageway, stop facts | `lint.js`; `bench/city_lint.js:15-46` |
| **T3** | `canted`, `crossing`, `surfaces`, `spacing`, `heights`, `limits` and `lanes` are refused on the city. #1308 passes them to #1145 and #715, whose texts name the five lines only | `headless.py:169`, `:1318` |
| T4 | A run is the same at 20 and at 60 frames a second and in both views | `test_frame_rate.py:165` |
| T5 | The autopilot behind a tram that stops dead 60 m and 35 m ahead | `test_follow.py` |
| T6 | The compare's report gives no replay address for a city run, though the page can replay it; ([#1338](https://github.com/jnd-cz/prague-transport-sim/issues/1338)); no address sets a load of 10 % or 90 % | `headless.py:566-577` |
| T7 | `redruns` on the city has no `avoidable`, `warnPasses` or `holds` | `headless.py:271-281` |
| **T8** | No page test on the city for: gamepad, touch pedals, zoom, the cab camera, the panel, the HUD, the help, the mirror, liveries, added vehicles, sample sounds, the sound in a pause, drawing while paused | section 3.6 |
| **T9** | Tools that open only a line: `shot.py`, `flicker.py`, `frametime.py`, `mirror_bench.py`, `rides_limits.py`, `profile_check.py`, `submission_check.py`, `track_structure_review.py`, `place_watch.py` (#1338) | section 3.5 |
| **T10** | The city's own checks read `lineN.json` for their route (`city9` and the like) | `headless.py:603-616`; `bench/city_run.js:294`, `:319`; `bench/city_signals.py:48` |
| T11 | Five city tests open the line benches' `batch.html` as an empty page | `test_city_signals.py:304` and others |

**The build**

| | What hangs on the lines | Evidence |
|---|---|---|
| **B1** | `data/ipr.fills.json`, which the city's ground, streets and tiles read, is made from `line*.dtm.json`. Streets away from the five lines are never searched for pits; about 30 % of the city's surveyed areas lie near the lines | `ipr_pits.py:332-346` |
| **B2** | `data/city.heights.json` takes the bridges' surveyed decks and the maintainer's track facts from the line files, and the rail's height over its bed from the lines' routes. Away from them that height is 0, so 538 m of ballast and 92 m of grass track filled from the ground get their rails too low by the built lift (counted from the files, not looked at in the game) | `track_decks.py:191-245`, `line_heights.py:118-152` |
| **B3** | `rebuild.py` makes nothing after its first city list when no line was built, and the tiles only when all five were | `rebuild.py:930`, `:659`, `:689`, `:912` |
| **B4** | The announcements' list of recordings is made from `lines.json` and each `lineN.json` | `announcements.py:341-342` |
| B5 | The places that guard the ground's rules are given as a line and metres ([#715](https://github.com/jnd-cz/prague-transport-sim/issues/715) has it: "`groundPlaces` names a tile") | `truth.json` `groundPlaces`; `ground_place.py:71-110`, `ground_rules.py:35` |
| B6 | The check of the built data against OSM exists for lines only | `osm_validate.py`, `validation.py` |
| B7 | The facts `stopSigns`, `grassReview` and `trackSurfaceReview` are reported as used only by line files | `fact_status.py:39-43` |
| B8 | Review sets made along a line: stairs, sidewalks at walls, troughs, grass, surfaces, kerbs | section 3.5 |

#1147's fourth step covers the heights and the rebuild in general. It names neither the pits nor the two inputs of B2.

### 1.3 Logged elsewhere, not on the parity list

The wet rails' gloss and the `Tab` key that folds the panel (#734); F8's place watch (#1338); a car stopped across a
timetable tram's way (#733); the mouths of road tunnels and bridges without a model (#720, #1152); signal heads hung on
wires and at island tips (#1035); the mounting of track signs (#1057).

### 1.4 Different by decision

A wrong switch leads off the route, with a way back (#1261). A derailment sets the tram back on the rails and the run goes
on. The clock never jumps. The menu stands over the city instead of a preview of the stop. There is one performance test,
on line 17's run.

## 2. The removal, in order

Sizes are lines of code, tests apart. Every step that changes `src/` or `tools/bench/` needs a new baseline of the city's
five routes before a compare, because the baseline's key covers both. "City compare" is
`headless.py --lines city9,city17,city22,city23,city37`.

| | Step | Needs | Size | Checks | Gain |
|---|---|---|---|---|---|
| 1 | **Small faults now:** the tab's title, 12 unused texts, the second performance test button hidden on the city, the touch buttons' language, the guides' outdated sentences | – | about 100 | quick, menu tests | no wrong words |
| 2 | **Shared code moved out** of `game.js`, `gameView.js`, `lineJunctions.js`, `lineFiles.js`, `route.js`, `terrain.js`; the signs' font started by the city (section 3.2). Moves only | the drafts on `rideGame.js`, `cityJunctions.js`, `cityTraffic.js` and `hud.js` | about 700 moved | five lines and city compare: no number may move | the line game is one closed part |
| 3 | **The line game loaded on demand:** `main.js` from its line 91 on becomes a module that is imported when the address names a line | 2 for the full gain | about 1,020 moved | full browser matrix | **395 kB, 139 kB gzip, 18 fewer requests at every start** |
| 4 | **The rules' gaps:** R1, R3, R4, R6, R9, P1, P2, then #1311, #1060, #380; the small R and P with them | 2; R2 comes with #1447 | R and P about 300, the issues beside | city compare with a reason for each moved number | parity |
| 5 | **The drawn gaps:** D1-D3, then #1313, #1315, #71 and the small D and M | – | about 300 | `cityframe.py`, pictures, page tests | parity, frame time |
| 6 | **The checks and tools** (#1308): T3, T8-T10 (T1 is done, #1512); the 29 tests of section 3.6. `tools/lint.js` parted from the line game: it imports `streetbot.js` and `roofIndex`, and the city's lint imports it | #1480 | about 6,600 lines of tests to rework | the new checks against the lines' on the same five routes | the city stands on its own checks |
| 7 | **The build turned round** (#1147 step 4): B1, B2, B4, then B3 | #1447 (`ipr_pits.py`) | about 400 | the places of the ground rules, heights by edge before and after, a full rebuild at night by the `rebuild` holder | the city's data need no line; pits and lift right everywhere |
| 8 | **The menu, the words, the old links** (sections 3.3, 3.4, 4), both performance buttons made one; the answers of the lines' reviews exported | 4, 5, **6**: from here on no address opens a line's page, and until 6 is done 43 page tests, nine half and the five lines' compare open one | about 350, both guides | menu and address tests, both languages | one game for the player |
| 9 | **The line game removed:** `main.js`'s part, 11 whole modules, parts of the rest. With it 14 page tests and the five tests of its modules (`built_route`, `city_lists`, `pedestrian_crossings`, `wire`, `wire_build`); the other scripts of section 3.6's table edited in the same change. No page reads `data/lineN.*` any more | 6, 8 | about 7,400 | full browser matrix; city compare unchanged | 54 kB more off the start (15 kB gzip), 16 min of the matrix |
| 10 | **`traffic.js` cleaned:** the random trams and what serves them, `_updateAhead` in a commit of its own | 9 | about 500 more, not in the table of 3.1 | city compare: the seeded runs all move once, since `_updateAhead` still draws random numbers on the city | simpler traffic |
| 11 | **The build's and the files' end:** the lines' steps, `lineN.*` out of the manifest, 14 tools, the line mode of 39, the documents (section 3.7) | 7, 9; #1194 (its shared parts moved first) | about 4,000-6,000 | a full rebuild: the city's files the same byte for byte | 262 MB off the host, about 30 min a rebuild |
| 12 | **The names:** `city17` becomes `17`, `CityPerfTest` and the like lose their first word | all | names only | quick, one city compare | no word tells two games apart |

Steps 1, 2, 3 and 7 need no parity and can start now. 4, 5, 6 and 7 can run side by side. Step 8 is the point where a player
loses something, and 9 follows it directly. Until 8 `#btnPerfRef` stays in `index.html`: a line's page puts its listener on
it (`PerfTest`), `touch.js` `STARTS` names it, `test_menu.py` looks for it and `test_perf.py` clicks it.

Open drafts on the steps' files (23 December; #1477 and #1483 are merged):

| Step | Drafts |
|---|---|
| 1 | #1468 (`cityMenu.js`, `i18n.js`, both guides), #1470 (`i18n.js`), #1482 (`index.html`) |
| 2 | `rideGame.js` #1447, #1468, #1470, #1479, #1480; `cityJunctions.js` #1364, #1447, #1470; `cityTraffic.js` #1454; `cityMain.js` #1364, #1494; `hud.js` #1468, #1470, #1479; `traffic.js` #1354, #1454 |
| 3 | #1482 (`main.js`) |
| 4 | those of step 2 without `cityMain.js`; `cityDrive.js` #1467, #1468, #1470, #1479; `cityTrams.js` #1447, #1467, #1470 |
| 5 | `tileObjects.js` #1466, `cars.js` #1354, #1482 |
| 6 | `headless.py` #1443, #1480, #1489; `city_run.js` #1480; `tiers.py` ten of them |
| 7 | #1447 (`ipr_pits.py`, `ground_rules.py`); `rebuild.py` #1286, #1489 |

**What must be kept:** the maintainer's answers in `reports/reviews/lineN.json` and on the test host; every section of
`data/truth.json` (city steps read the file whole, so no list proves a section unused); `data/lines.json` until step 8
(the city's menu reads it).

### 2.1 The gain in numbers

| | Now | After | Source |
|---|---|---|---|
| Scripts at the start | 167 modules, 3,005 kB, 1,074 kB gzip | 156, 2,556 kB, 920 kB | sizes of the files on `c16514fc`, `gzip -6` each |
| Published data | 905.0 MB | 622.3 MB | `data/MANIFEST.json` |
| On the page's host | – | 262.0 MB less. **117.7 MB of it, `lineN.ground.bin`, is read by no page today** and could stay off now (one pattern in `tools/make_dist.py:17`) | the same |
| Browser matrix | 6,178 s | about 5,250 s once the 29 tests are ported | journals of 23 December 2026 |
| Compare of one change | five lines 1,320 s, city 1,450 s | the city's alone | the heavy queue's history |
| World checkpoint | five lines 4,499 s, city 5,059 s | the city's alone | the same |
| Nightly, the lines' half | 1,261-1,606 s | 0 | nine nights to 16 December |
| Full rebuild | 118 min; the lines' steps 5,437 s of work | about 30 min less | the steps' end times on 23 December; inferred, not run |

A line's data files are not part of the city's first load, so removing them changes nothing there.
Porting the seven refused checks and the lints would cost about 14 page-minutes, 3-4 minutes on five pages (from the
lines' times).

## 3. The inventory

### 3.1 The code

What only the line game reaches, followed from the pages' scripts. It is a lower bound: branches inside functions that both
run are in the list after the tables.

<!-- one_game.py code -->

| Module | Goes | Of | KB | What of it |
|---|---|---|---|---|
| `src/game.js` | 1707 | 1885 | 99.2 | DOOR_OPEN_TIME, DOOR_CLOSE_TIME (19), DOOR_PASSABLE (20-22), FRONT_ONLY (23), STOP_AHEAD (24), PHASE_HOLD (25-27), Game (60-1885) |
| `src/main.js` | 990 | 1111 | 65.9 | all below the hand-over (line 91 on), and what only it imports |
| `src/terrain.js` | 727 | 783 | 41.2 | Grid (4-33), Terrain (35-52), builtWays (54-111), chainTunnels (113-120), chainWays (121-151), TRACK_ZONE (153-157) and 10 more |
| `src/world.js` | 453 | 453 | 27.6 | all of it |
| `src/structures.js` | 305 | 305 | 19.8 | all of it |
| `src/gameView.js` | 290 | 388 | 15.6 | RELEASE (21-22), GameView (24-388) |
| `src/streetbot.js` | 288 | 288 | 15.6 | all of it |
| `src/lineJunctions.js` | 274 | 313 | 13.9 | STAND (37-38), FLUSH_REACH (39), SOON (42-43), BACK (44), WARM (45), LineJunctions (47-313) |
| `src/route.js` | 247 | 301 | 11.5 | checkBuiltRoute (44-53), NEAR (55-56), Route (58-301) |
| `src/pedestrianCrossings.js` | 239 | 239 | 12.9 | all of it |
| `src/debugOverlay.js` | 231 | 231 | 15.2 | all of it |
| `src/catenary.js` | 183 | 183 | 11.7 | all of it |
| `src/wire.js` | 174 | 306 | 11.3 | all of it |
| `src/worldMesh.js` | 167 | 276 | 8.8 | flatMat (12-14), pointInRing (24-31), densify (33-42), polyLength (43), SegmentIndex (45-130), FootprintIndex (132-154) and 1 more |
| `src/groundDraw.js` | 154 | 439 | 10.3 | flushDtm (19-139), CAP_REACH, CAP_OVER, CAP_NEAR (141-148), CAP_CLASSES (149), capDecks (150-173) |
| `src/lineFiles.js` | 143 | 162 | 11.2 | CITY_TRACK_FILES (16-18), routeLean (22-35), lengthOf (36), loadLine (38-162) |
| `src/cityLists.js` | 113 | 145 | 7.4 | MATCH (31-32), JUNCTION (33-35), ANSWERED (36-38), STOP_NEAR (39-40), FIELDS (41), applyCityLists (43-138) and 1 more |
| `src/nearbatch.js` | 103 | 103 | 5.5 | all of it |
| `src/between.js` | 88 | 88 | 4.1 | all of it |
| `src/run.js` | 77 | 77 | 4.1 | all of it |
| `src/streets.js` | 74 | 187 | 4.3 | widenTramStreets (9-31), wayHeight (33-37), uncoveredRuns (39-50), buildRoads (52-85) |
| `src/heights.js` | 65 | 96 | 4.3 | trackStyleOffsets (8-19), loadHeightFacts (21-29), STREET_BELOW (35-38), ROAD_BELOW (39), resampleHeights (41-52), trackStyles (70-96) |
| `src/electric.js` | 64 | 174 | 3.5 | WIRE (12-22), along (24-28), Feeding (30-77) |
| `src/platformRules.js` | 31 | 115 | 2.2 | NO_ENDS (12-13), platformsOf (15-35), stopOf (37-44) |
| `src/routeFile.js` | 31 | 129 | 1.8 | RouteFile.edgesOf (37-52), lineRoutes (115-129) |
| `src/compileAhead.js` | 21 | 21 | 1.3 | all of it |
| `src/provenance.js` | 21 | 46 | 0.9 | fallbacks (25-38), logProvenance (40-46) |
| `src/runCards.js` | 20 | 61 | 0.9 | cardsFor (7-26) |
| `src/edgeLists.js` | 16 | 119 | 1.0 | samples (96-111) |
| `src/speedRules.js` | 16 | 118 | 1.0 | NEAR_TRACKWORK (11), withoutOwnPieces (104-118) |
| `src/groundFile.js` | 15 | 516 | 0.8 | GroundTiles.loadLookups (270-278), TiledLookup.bedOffSurvey (420), GroundLookup.bedOffSurvey (492-496) |
| `src/loading.js` | 15 | 303 | 0.6 | Loader.partDone (175-189) |
| `src/platforms.js` | 15 | 130 | 1.0 | place (11-25) |
| `src/speedSigns.js` | 13 | 332 | 1.0 | signFacts (320-332) |
| `src/speedSwitch.js` | 13 | 44 | 0.8 | legOf (31-36), switchSignal (38-44) |
| `src/cameras.js` | 12 | 117 | 0.5 | previewSpot (106-110), previewCamera (111-117) |
| `src/buildId.js` | 10 | 35 | 0.7 | checkBuild (26-35) |
| `src/trackGraph.js` | 8 | 169 | 0.5 | checkGraph (162-169) |
| `src/cityJunctions.js` | 7 | 462 | 0.3 | CityJunctions.holdLeft (428-434) |
| `src/runPicker.js` | 5 | 89 | 0.2 | hereIndex (75-79) |
| `src/trafficAuto.js` | 2 | 99 | 0.2 | levelFor (88-89) |
| `src/i18n.js` | 1 | 752 | 0.0 | setLine (735) |
| **together** | **7428** | | **441** | 11 modules whole, parts of 31 |

<!-- /one_game.py -->

What replaces it on the city:

| Line game | City |
|---|---|
| `main.js`, `run.js` | `cityMain.js`, `cityDrive.js` |
| `game.js` | `rideGame.js`, `rideLists.js`, `ridePlan.js`; stops by `stopRules.js`, crowds by `stopCrowd.js`, both shared |
| `gameView.js` | `runCrowd.js`, `cityTrackSigns.js`, `cityLamps.js`, `cityDrive.js` |
| `lineJunctions.js` | `cityJunctions.js`; both on `junction.js` |
| `traffic.js`'s random trams | `cityTrams.js`, the timetable's |
| `world.js`, `structures.js`, `catenary.js`, `wire.js`, `pedestrianCrossings.js`, most of `terrain.js`, `streets.js`, `groundDraw.js` | the tiles: `groundFile.js`, `tileObjects.js`, `tileOverhead.js` |
| `lineFiles.js`, `cityLists.js`, `route.js`, `routeFile.js`'s line half | `trackGraph.js`, `graphRoute.js`, `cityRuns.js` |
| `debugOverlay.js` | `cityOverlay.js` (less E1) |
| `between.js`, `nearbatch.js`, `compileAhead.js`, `streetbot.js` | **nothing yet**: D5, D2, D3, #1308. Use them there before deleting them |

Whole functions that only the line game needs, which the tool keeps because shared code names them (460 lines, in none of the
numbers above):

- `traffic.js`: the random trams `_tramState`, `_otherLine`, `_newTram`, `_place`, `_switchStop`, `_tramGone`, `_tramFade`,
  `_updateAhead`, `_updateOncoming` and `_wireLoads`, with `stopDistance`, `timeTo`, `AI_UNDER`, `AI_REQUEST` and
  `limitSpeed`; the line's lanes and walks `_loadLanes`, `_deckFn` (with `DECK_NEAR` to `DECK_EASE`), `_rampFn`, `_cityReach`
  and `CITY_REACH`. The city runs `_updateAhead`, `_updateOncoming` and `_wireLoads` at every step, over no trams.
- `trafficView.js` `movers`, `_tram`, `poseTram`, and what only they use: `setNextStop` in `models.js` (#1313 may want it for the
  T3M's side display), `FULL_IN` and `FULL_OUT` in `rigged.js`.
- `electric.js` `aiLineCurrent`: called by `_wireLoads` alone. #1060 needs it.
- `loading.js` `Loader.parts`: called by `main.js` alone, with `partDone`.

Branches to fold inside shared functions:

- `traffic.js`: in the constructor the loops over the line's `network` file (the city gives an empty one), the oncoming trams'
  stops and `OTHER_LINES`; `_loadDoors` and the lights of `_loadSignals`; `_carsOnTracks` (`this.back`), `_spawnXing` (its last
  test), `_seq` (R8), `_pathObstacles`, `_stopArea` and `_stopHeld` (the way without a view). For the switches `?cars=line` and
  `?walkers=line` in `nextLanes`, `connector`, `_density`, `lightAspect`, `_ringWalk` and `_updateWalkers`. Some 270 lines
  in all.
- `hud.js` `section`, `Hud.drawOverview`; `chips.js` `chipsOf` (`gauntlet`); `touch.js` `constructor` and `update` (`city`);
  `input.js` `Controls` (`debug`); `panel.js` `foldKey`; `perfTest.js` `PerfTest` (`buttons`), `start`, `finish`;
  `trafficAuto.js` `autoLevel` (`city`).
- `cityMenu.js` `initCityMenu` (`selLine`); `freeMenu.js` `initFreeMenu` (`selLine`, `city`); `runMenu.js` `initRunPicker`
  (`line`, `lines`, `here`); `runPicker.js` `whereDriven`.
- `review.js` where it asks `data.city` or `route`: `Review`, `where`, `_ui`, `_loadOtherAnswers`, `_card`, `_loadSource`, `_track`,
  `groundOr`, `_highlight`, `_trackSources`; `reviewIndex.js` `setRow`; `overview.js` `waiting`.
- `routeFile.js` `RouteFile.shapesOf`, `along`, `key`, `within`, `sAt`; `placementAlong.js` `supports`; `groundFile.js` `WINDOW_AHEAD`,
  `windowPoints` (D12 decides), the line's half of `fetchGroundTiles`, `covered`; `groundDraw.js` `attachGround` (`hole`);
  `junction.js` (`sections: false`); `people.js` `sync` (`obstacles`); `cars.js` `_box` and `sync` (`parked`).
- `cityTraffic.js` `cityTraffic`: the stand-in for a `Game`, with its empty fields.
- `tileObjects.js` `KEEP`: `keepgeo|bot` loses `bot`.

An import of a name that is gone stops the page, used or not. `one_game.py --imports` lists the imports in modules that stay
which must go with their names.

**Used by neither page already.** `one_game.py --unused` lists it and names the scripts of `tools/` that take it; a method's users
it does not look for. Only what no script takes can go today:

- **today:** `buildDtm`, `buildParapets`, `SLAB_OVER` and `SLAB_MIN` in `groundDraw.js` (151 lines; its imports `DTM_LIFT` and
  `STREET_BELOW` with them), `buildZebras` in `streets.js` (44), `addFlatPolygon`, `addSide` and `signedArea` in `worldMesh.js`
  (32), `meetHeights` in `heights.js` (15), and a few constants;
- **with its check or tool:** `roofIndex` in `buildings.js` (`tools/lint.js` imports it, and `bench/city_lint.js` imports that);
  `t3photo.js` (979 lines: `tools/t3-model/studio.js` shows it, `test_t3photo.py` tests it, draft PR #1251 edits it);
  `trackworkStretches` and `placeStretches` in `speedRules.js` (`bench/speedLimits.js`, `test_speed_signs.py`,
  `test_edge_limits.py`); `Ceilings` and `headroomAt` in `wire.js` (`test_wire.py`, `test_wire_build.py`; the module goes whole
  at step 9, `makeWire` is what its `wireFromFile` calls);
- **stays, a bench's:** `gpuTimer` in `perf.js`, `MAX_WALKERS` in `traffic.js`, `lineGraph` in `trackView.js`.

The benches `heads.js` and `walkers.js` read `window.game` and `window.traffic`, so a line's page only. `walkers.js` measured the
city's footways there (#1192): it is ported or goes with step 9.

### 3.2 Looks like the line game's, is shared

| Where | What the city uses | Move to |
|---|---|---|
| `game.js` | `doorS`, `_nearestDoor`, `platformEnds`, `_spawnWalker`, `_doorPassable`, `runnersFor`, `_initAdhesion`, `muAt`, `_initClimate`, `_updateClimate`, `setHeating`, `heatingDraws` (`rideGame.js:1265-1268`, `RideGame.runnersFor`); `fmtTime`, `fmtDev`, `JOIN_D`, `RUN_HOPE`, `RUN_IF`, `RUN_V`, `WALK_V`, `WAITED_FOR`; `demandAt` only passed on, `hud.js` takes it here: it is `stopCrowd.js`'s | `rideGame.js`; a small module for the times |
| `gameView.js` | `syncCrowd`, `_crowdCount`, `_stand`, `crowdSpots`, `_runners` (`runCrowd.js:52`) | `runCrowd.js` |
| `lineJunctions.js` | `CALL`, `CLEAR`, `BUTTON`, `LOCK`, `EXCHANGE`; `queue` as #1447 has it | `cityJunctions.js` |
| `lineFiles.js` | `CITY_CAR_FILES` | `cityTraffic.js` |
| `route.js` | `smoothPolyline` | a file of its own |
| `terrain.js` | `Grid.prototype.height`, for review mode's heights over the bare grid (E2). `DTM_LIFT` is not shared: only unused code and `bench/crossingSlab.js` read it | `reviewView.js` |
| `main.js` | the only call of `loadFigureFont` (`figureFont`) | `cityMain.js` |
| `streets.js`, `heights.js`, `groundDraw.js`, `buildId.js`, `provenance.js` | `buildStreetDetail`; `RAIL_HEAD`, `BED_BELOW`; `groundStyles`, `attachGround`; `crc32`; `credits` | stay |
| `trafficView.js`, `perfTest.js`, `junction.js` | `TrafficView`; `PerfTest`, the base of the city's; `flush`, for R2 | stay |
| `electric.js` | `Feeding`, `aiLineCurrent` | stay for #1060 |
| `tools/build_line.py` | `gtfs_open` (`city_platforms.py:354`) | a module of its own |
| `tools/network.py` | rules for `ground_at.py`, `ground_mesh.py`, `tile_objects.py`, `city_lanes.py`. #1194 says the file goes: move these first | a module of its own |
| `tools/line_heights.py`, `line_structures.py`, `cross_level.py`, `track_styles.py`, `placement.py`, `ground_mesh.py`, `street_profile.py`, `dtm.py`, `zps_source.py`, `deck_fit.py`, `cant.py`, `osm_speeds.py`, `features.py` | the city's steps run on their rules | only their line mode goes |
| `tools/bench/stops.js`, `stuck.js`, `giveway.js`, `scenes.js`, `tools/traffic_lint.js`, five lints of `tools/lint.js` | the city's checks | stay. `scenes.js` stands on a line's lanes and `route.js`: rewrite it on the city's before step 9 |

### 3.3 The menu, its options, the addresses, what the browser keeps

**The menu** (`index.html`)

| Element | Line | What becomes of it |
|---|---|---|
| `#selLine`, the list "Line" with the group "Legacy: the line games" | 299 | goes; what is left of it, the free ride, needs no list |
| `#selStop`, `#selTrip`, `#routeName`, `#legacyNote` | 296-301 | go; the city has the list of runs |
| `#menuLine`, the number in the menu's head | 265 | goes |
| `#btnPerfRef` | 342 | on the city it starts the same test as the button above it: hidden there now, gone at step 8 |
| `#btnPerfTest` | 341 | takes the text `menu.perfCity` |
| `#optObst` | 326 | hidden on the city; #1311 decides |
| `#optCars` | 364 | stays, for the free ride only (section 3.4) |
| `#freeBox` | 305 | always shown |
| `<title>` | 20 | M1 |

Every other option is read by both.

**Address parameters of the line game only:** `line=<number>`, `tracks`, `lists`, `junctions`, `cars=line`, `walkers`,
`profile`, `notunnels`, `dep`, `replay`, `t`, `bot`, `reftest=<line>`. Three have another meaning on the city: `from` (a
stop's name; a platform's id), `at` (metres along the line; along the ride), `reftest`.

**Kept in the browser:** `tram.line` goes. In `tram.freeRide` the field `on` and in `tram.settings` the obstacles lose their
use. `tram-review:line9` to `line37` are answers given in a line's review: export them first.

**Hooks for the tools:** `window.game`, `traffic`, `run`, `startRun`, `camera`, `scene`, `tramModel` and the others that
`main.js` sets are read by up to 52 files of `tools/`. The city's are `window.ride` and `window.cityPage`.

### 3.4 The words

**Only the line game's: they go.**

| key | Czech | English |
|---|---|---|
| `menu.routeName` | {from} → {to} · {km} km · {stops} zastávek · {trips} spojů dnes | {from} → {to} · {km} km · {stops} stops · {trips} trips today |
| `menu.startStop` | Začít na zastávce | Start at stop |
| `menu.trip` | Spoj podle jízdního řádu (odjezd z této zastávky) | Timetable trip (departure from that stop) |
| `menu.tripOption` | {dep}  (z {first} {t0}) | {dep}  (from {first} {t0}) |
| `menu.line` | Linka | Line |
| `menu.legacyNote` | Starší režim: hra na jedné z pěti postavených linek, s vlastním světem, spoji a cestujícími. Celá síť výše je postupně nahradí. | Legacy: a line game of one of the five built lines, with its own world, timetable trips and passengers. The whole network above takes them over. |
| `menu.legacyLines` | Starší: hry na linkách | Legacy: the line games |
| `msg.lineChange` | Linka {a} zde končí. Vůz pokračuje jako linka {b}. | Line {a} ends here. The tram continues as line {b}. |
| `msg.headOn` | protijedoucí tramvají ve splítce | an oncoming tram in the single-track section |
| `msg.passedGauntlet` | Projetí návěsti STŮJ u splítky! | Passed the single-track signal at STOP! |
| `chip.gauntlet` | Splítka {d} m: {state} | Single track {d} m: {state} |
| `gaunt.go` | VOLNO | GO |
| `gaunt.wait` | čekat | wait |
| `msg.wrongSwitch` | Špatně postavená výhybka! Couvání a ruční přestavení, +30 s | Wrong switch position! Reversed and reset by hand, +30 s |
| `pen.switch` | Špatná výhybka | Wrong switch |
| `msg.ircNone` | IRC: v dosahu není rádiová výhybka | IRC: no radio switch in range |
| `msg.ircLocked` | IRC: výhybka je uzamčena | IRC: switch is locked |
| `msg.ircNoBranch` | IRC: výhybka nemá směr {dir} | IRC: the switch has no {dir} branch |
| `res.end` | Konečná | End of the line |
| `res.derailed` | Konec směny — vykolejení | Shift ended — derailed |
| `pick.note` | {n} spojů: {here} se jezdí zde, {other} na jiné postavené lince, {city} na stránce města, {not} zatím ne.{more} | {n} trips: {here} driven here, {other} on another built line, {city} on the city's page, {not} not built yet.{more} |
| `pick.offTrack` | její trasa opouští postavenou trať linky | its route leaves the line's built track |
| `pick.otherLine` | na lince {line}: otevře její svět | on line {line}: opens its world |
| `pick.city` | na stránce města | on the city's page |
| `data.gtfsDone` | {date} ({from}): {runs} pořadí tramvají; ze {trips} spojů této linky nalezeno {found} (za {s} s). Pořadí platí od další směny.{marks} | {date} ({from}): {runs} tram runs; {found} of this line's {trips} trips found (in {s} s). The cards apply from the next shift.{marks} |
| `menu.perfTest` | Test výkonu (tato linka, 1 min) | Performance test (this line, 1 min) |
| `pt.title` | Test výkonu | Performance test |
| `pt.titleRef` | Referenční test (linka 17) | Reference test (line 17) |
| `load.profile` | Pokládám koleje… | Laying the track… |
| `load.gpu` | Předávám město grafické kartě… | Handing the city to the graphics card… |
| `load.w.tracks` | koleje | tracks |
| `load.w.terrain` | terén | ground |
| `load.w.streets` | zaměřené ulice | surveyed streets |
| `load.w.roads` | silnice a kolejové lože | roads and track beds |
| `load.w.buildings` | budovy | buildings |
| `load.w.wires` | stromy a trolejové vedení | trees and overhead wires |

**The line game's today, the city waits for them:** they stay until the issue is decided.

| key | Czech | English | then |
|---|---|---|---|
| `menu.obstacles` | Překážky | Obstacles | keep until #1311 decides |
| `obst.off` | vypnuto | off | keep until #1311 |
| `obst.normal` | normálně | normal | keep until #1311 |
| `obst.many` | hodně | many | keep until #1311 |
| `obj.parkedCar` | zaparkovaným autem | a parked car | keep until #1311 |
| `obj.pedestrian` | chodcem | a pedestrian | keep until #1311 |
| `msg.bellHeard` | Řidič zaslechl zvonec a vrací se k autu | The driver heard the bell and is coming back | keep until #1311 |
| `msg.lateral` | Do oblouku příliš rychle — cestující padají do stran | Too fast in the curve — passengers thrown sideways | keep: the comfort rule comes to the city with #1308 (draft PR #1480) |
| `msg.emergencyPax` | Nouzové brzdění: stojící cestující padají dopředu | Emergency brake: standing passengers thrown forward | keep: gap P1 |
| `pen.comfort` | Pohodlí cestujících | Passenger comfort | keep: #1308 / #1480 |

**To reword,** because they tell the two apart or speak of "the line" of the page:

| key | Czech | English | then |
|---|---|---|---|
| `doc.title` | Tatra T3 – linka {line} | Tatra T3 – Line {line} | **Fault on the city now:** `setLine` is never called there, so the tab always says "Line 22" / "linka 22" (default at `currentLine` in i18n.js; index.html:20 the same). New: cs "Tatra T3 — pražská tramvaj", en "Tatra T3 — Prague tram" (the text of `menu.title`: use that key and drop `doc.title`, `currentLine`, `setLine`) |
| `load.missing` | pro tuto linku není | not for this line | cs "v datech není", en "not in the data" |
| `gl.lostWhy` | Prohlížeč odebral hře grafickou kartu (možná jí došla grafická paměť). Pro pokračování stránku znovu načtěte; pomoci může menší linka nebo zavření jiných záložek. | The browser took back the graphics card (it may have run out of graphics memory). Reload the page to continue; a smaller line or closing other tabs may help. | drop the smaller line: cs "… Pro pokračování stránku znovu načtěte; pomoci může zavření jiných záložek.", en "… Reload the page to continue; closing other tabs may help." |
| `menu.perfCity` | Test výkonu (město, linka 17, 1 min) | Performance test (the city, line 17, 1 min) | cs "Test výkonu (linka 17, 1 min)", en "Performance test (line 17, 1 min)" |
| `menu.perfRef` | Referenční test (město, linka 17, 1 min) | Reference test (the city, line 17, 1 min) | on the city this button starts the same test as the one above it (cityMenu.js:170-171). Hide it there now; the button and the key go at step 8 |
| `pt.titleCity` | Test výkonu ve městě (linka 17) | Performance test in the city (line 17) | cs "Test výkonu (linka 17)", en "Performance test (line 17)" |
| `k.skipWait` | přeskočit čekání před odjezdem pořadí (město: jede autopilot, do minuty před ním) | skip a wait before a run's departure (the city: the autopilot drives, to a minute before it) | cs "přeskočit čekání před odjezdem pořadí (jede autopilot, do minuty před ním)", en "skip a wait before a run's departure (the autopilot drives, to a minute before it)" |
| `pick.noteCity` | {n} spojů: {city} na stránce města, {other} ve hře na lince, {not} zatím ne.{more} | {n} trips: {city} on the city's page, {other} on a line game, {not} not built yet.{more} | cs "{n} spojů: {city} lze jet, {not} zatím ne.{more}", en "{n} trips: {city} can be driven, {not} not yet.{more}" |
| `pick.title` | Jet pořadí z jízdního řádu po celé síti | Drive a run of the timetable on the whole network | cs "Jet pořadí z jízdního řádu", en "Drive a run of the timetable" (the whole network needs no saying) |
| `pick.offGraph` | zatím ne po tratích města | not over the city's track yet | text stays; the choice `line ? pick.offTrack : pick.offGraph` goes |
| `free.option` | Volná jízda: celá síť | Free ride: the whole network | the list's entry goes, the text stays as the label of what Start begins: cs "Volná jízda", en "Free ride" |
| `consist.auto` | Podle linky | As on the line | the city reads "Set" for a free ride only; a run has its vehicle's cars (cityDrive.js:533-536). With no route it is one car. New: cs "Automaticky", en "Automatic" |
| `menu.consist` | Souprava | Set | cs "Souprava (volná jízda)", en "Set (free ride)" |
| `data.resetAbout` | Zpět na výchozí hodnoty, jazyk a linka zůstanou; stránka se znovu načte. | Back to the defaults, the language and the line kept; the page loads again. | cs "Zpět na výchozí hodnoty, jazyk zůstane; stránka se znovu načte.", en "Back to the defaults, the language kept; the page loads again." |
| `fb.what` | S poznámkou dostaneme: místo na lince, verzi a nastavení hry, prohlížeč, velikost obrazovky a případné chyby. Žádné jméno ani účet. | With the note we receive: the place on the line, the game version and settings, the browser, screen size and any errors. No name or account. | cs "… místo ve městě, verzi …", en "… the place in the city, the game version …" |

**Used by nobody already:** they can go now. `pick.notBuilt` is still named in `initRunPicker`, in a branch no trip reaches
(`whereDriven` gives every trip it refuses its reason): the branch goes with it. The tool lists seven of the twelve: it
keeps every `tb.` text, since the buttons' names are looked up at run time.

| key | Czech | English |
|---|---|---|
| `menu.settings` | Nastavení | Settings |
| `menu.vehicles` | Vozidla… | Vehicles… |
| `sub.sending` | Posílám… | Sending… |
| `k.irc` | IRC: postavit rádiovou výhybku vlevo / rovně / vpravo | IRC: set radio switch left / straight / right |
| `pick.notBuilt` | její trasa zatím není postavená | its route is not built yet |
| `tb.saloon` | Topení | Saloon heat |
| `tb.cab` | Kalorifer | Cab heat |
| `tb.flash` | Problik | Flash |
| `tb.beam` | Dálková | High beam |
| `notch.drive` | J{n} | P{n} |
| `notch.brake` | B{n} | B{n} |
| `notch.emerg` | KB | EB |

**The players' guides** ([README.md](../README.md), [README.en.md](../README.en.md)), by line. The part between the `help`
marks is also the game's Help, so every row but the first shows there too.

| README.md | README.en.md | It says | Then |
|---|---|---|---|
| 5-6 | 5-6 | "on lines 9, 17, 22, 23 and 37 (lines 17 and 22 with their surveyed streets)" | reword: every tram line of Prague by the timetable, and free rides. Outside the help; the repository's front text |
| 26-28 | 26-29 | the game opens over the city | keep |
| 29-30 | 29-30 | "The games on the five built lines stay in the line list as legacy…", their stop posts, trams ahead | delete |
| 31 | 31 | Free ride "first in the menu's line list" | "in the menu": the list goes |
| 39-40 | 39-40 | the autopilot does not drive it yet; the choice is kept | keep the first; the second ("The free ride's choice is kept") goes: only the stops are kept then |
| 56-58 | 57-58 | at a line's first stop the tram starts empty; people waiting for other lines stand only where other lines stop | first keep; second is the line game's only: gap P6 |
| 58-59 | 58-59 | comers "as many as come in the line's interval by the timetable" | the city uses 600 s for all: gap P5 |
| 76-78 | 79-81 | a trip that changes its number (9 → 10), those aboard may stay | reword for a run's next trip; "may stay aboard" is not so on the city: gap P2 |
| 105 | 108 | Tab folds the driver's panel | on the city Tab sets the radio (31-36 say so): the fold is on #734 |
| 111 | 114 | `T` "the city, a run: skip…" | drop "the city, a run:"; say "a run" |
| 113 | 116 | F2 "the current trip from terminus to terminus" | keep |
| 134-136 | 139-142 | the wire's voltage falls with distance and other trams | line game only until #1060; keep if #1060 lands first |
| 148 | 154 | lateral comfort in curves | #1308 (PR #1480) |
| 159-161 | 166-168 | sets: most lines two cars, line 23 one; "Set" in the menu changes it | reword: a run has its vehicle's cars; "Set" is for the free ride (one car by default) |
| 175-181 | 182-189 | speed switches; "In the city without automatic switches, Tab…" (180-181 / 188-189) | keep; drop "In the city" / "Ve městě" |
| 191-193 | 198-200 | junction controllers "with a fixed cycle", the cross street | check against the city's controllers (docs/review.md:347-366): most run on demand. Reword |
| 194-196 | 201-204 | Letenská: held "until the section is clear plus 6 s" | the city's section has 3 s after the warning (`SETTLE`, junction.js:66) and counts collectors. Drop the 6 s |
| 242-244 | 251-253 | trams ahead and oncoming, each "turns off (fades out) after the last stop it shares with your line" | reword: they are the day's timetable trams, each on its own run, from depot to depot |
| 249-255 | 258-265 | Traffic: low "as in the line game" (250-251 / 260); automatic on "a city ride" (252 / 262) | drop the comparison; drop "městem" / "city" |
| 256 | 266 | Obstacles | the city has none and hides the option: #1311. Keep or delete by its outcome |
| 276 | 286 | the Drive tab: "the free ride and the line games" | drop the line games |
| 283-286 | 293-297 | "In the menu over the city" | "In the menu" |
| 304-307 | 315-317 | "In a line game a trip of this line sets the stop and the trip…, one of another built line opens its world, the rest say their route is not built yet" | delete; one sentence stays: a trip whose route the city's tracks do not cover says why (also at 325-326 / 336-337) |
| 309-310 | 319-320 | Gameplay: "obstacles" | #1311 |
| 311-312 | 321-323 | Performance test "in a line game that line's, in the city a run of line 17", the Reference test | one test: line 17 from Palackého náměstí |
| 320-321 | 330-331 | Reset: "the language and the line stay" | "the language stays" |
| 330-331 | 341-342 | greyed choices "(line, tram, weather…)" | "(tram, weather…)" |
| 335-336 | 346-347 | automatic switches "in the city those of a run's route and of the way to the end stop" | drop "in the city" |
| 337-339 | 348-350 | Performance test and Reference test | one test |
| 345-348 | 356-360 | with the simple model the other trams run as T3, T3SUCS, T3M | keep |
| 383 | 394 | touch: "In free ride, tap Route" | keep; on a run without automatic switches the button is there too (touch.js:305) |
| 437-445 | 447-456 | the autopilot "in the menu, or O during a shift"; "obstacles" (438 / 448) | add: on a run, not in the free ride (it is said only at 39 / 39); obstacles by #1311 |
| 459-460 | 470-471 | feedback adds "the place on the line" | "the place in the city" |
| 462-464 | 474-477 | smoothness: a fixed stretch of a line; Reference test always line 17; the Performance test measures the line you have loaded | one test |
| 469-471 | 482-484 | leave for now: "driving in one direction only and the missing depots" | delete both: runs go both ways and from the depots (#1247). True of the line game only |

`docs/vehicles.md` and `docs/vehicles.cs.md`, lines 21 and 28: the tram and the credits are made in `src/cityDrive.js`,
`src/cityTrams.js` and `src/cityMain.js`, not in `src/main.js`. The changelogs need an entry for the release that removes the
line game: old links, kept settings, one performance test.

### 3.5 The data and the build

**The files** (bytes of all five lines, from the manifest):

| File | Bytes | Written by | Read by the page | A city file is made from it | The city's own |
|---|---|---|---|---|---|
| `lineN.json` | 25,757,409 | `build_line.py`, then nine steps in place | `main.js`, `lineFiles.js` | **heights (B2)**, announcements (B4) | `city.graph`, `city.routes` and the city's lists |
| `lineN.dtm.json` | 40,896,903 | `dtm.py`, `deck_fit.py` | `main.js`, `lineFiles.js`, review | **pits (B1), decks for the heights (B2)** | `city.dtm.json` |
| `lineN.ground.bin` | 117,709,700 | `ground_mesh.py` | **nobody** | no | the tiles |
| `lineN.ground.json` | 418,598 | `ground_mesh.py` | `groundFile.js` | no | `data/tiles.json` |
| `lineN.network.json` | 47,215,082 | `network.py` | `lineFiles.js`, `traffic.js` | no | the tiles' `network` layer, `city.lanes` |
| `lineN.streets.bin`, `.json` | 20,736,377 | `street_profile.py` | nobody | no | `city.streets.*` |
| `lineN.zps.json` | 29,285,570 | `zps_source.py` | review only | no | `city.zps.json` |
| `line17.signals.json` | 34,266 | `osm_signals.py` | `lineFiles.js`, `game.js` | no | `city.placement`, `city.heads` |
| `lineN.built.geojson` | 665,728 | `placement.py` | nobody | no | `city.placement.json` |
| `lineN.validate.json` | 20,510 | `osm_validate.py` | nobody | no | none (B6) |
| `lines.json` | 607 | `build_line.py` | `main.js:82` and the city's menu | announcements (B4) | not needed |

Who names each kind today:

<!-- one_game.py files -->

| File | Named in `src/` | Named in `tools/` (tests apart) | Tests |
|---|---|---|---|
| `lineN.bed_surface.aaaaaaaaaa.json` | - | - | 1 |
| `lineN.bld.bin` | - | `city_landmarks.py` | 2 |
| `lineN.built.geojson` | `main.js`:584 | `placement.py` | 0 |
| `lineN.canted.json` | - | `bed_troughs.py` | 1 |
| `lineN.dtm.json` | `lineFiles.js`:142 | `bench/city_survey.py`, `bench/deck_planes.py`, `bench/decks.py`, `bench/ground_cut.py`, `bench/ground_inside.py`, `bench/ipr_dsm.py`, `bench/paved_ipr.py`, `bench/street_at_walls.py`, `bench/street_scatter.py`, `bench/styles_facts.py`, `bench/survey_ground.py`, `bench/survey_planes.py`, `cross_level.py`, `deck_drive.py`, `dtm.py`, `dtmp_tracks.py`, `edge_styles.py`, `ground_partition.py`, `ground_place.py`, `ipr_pits.py`, `line_heights.py`, `line_structures.py`, `network.py`, `placement.py`, `rebuild.py`, `review_sets.py`, `stairs_review.py`, `street_profile.py`, `survey_street.py`, `track_beds.py`, `track_decks.py`, `track_styles.py`, `zps_source.py` | 19 |
| `lineN.extra.json` | - | - | 1 |
| `lineN.features.json` | - | `features.py` | 1 |
| `lineN.fine.json` | - | - | 1 |
| `lineN.geo.json` | - | `bench/ipr_dsm.py`, `bench/object_container.py`, `bench/survey_planes.py` | 2 |
| `lineN.ground.bin` | - | `bench/street_at_walls.py`, `bench/style_borders.py`, `bench/tile_sizes.py`, `ground_mesh.py`, `ground_place.py`, `network.py`, `stairs_review.py` | 4 |
| `lineN.ground.json` | `groundFile.js`:46, `main.js`:139 | `bench/deck_ramps.py`, `bench/street_at_walls.py`, `bench/street_pits.py`, `bench/style_borders.py`, `bench/tile_sizes.py`, `city_tiles.py`, `ground_mesh.py`, `ground_place.py`, `network.py`, `stairs_review.py` | 10 |
| `lineN.json` | `buildId.js`:29, `lineFiles.js`:40 | `announcements.py`, `audit_run_timetable.py`, `bed_troughs.py`, `bench/city_run.js`, `bench/city_signals.py`, `bench/deck_planes.py`, `bench/decks.py`, `bench/edge_lists.py`, `bench/graph_curvature.py`, `bench/graph_heights.py`, `bench/graph_routes.py`, `bench/graph_speeds.py`, `bench/graph_structures.py`, `bench/ipr_dsm.py`, `bench/kerb_causes.py`, `bench/paved_ipr.py`, `bench/street_scatter.py`, `bench/styles_facts.py`, `bench/survey_ground.py`, `bench/survey_planes.py`, `bench/terrain_mesh.py`, `bench/tile_sizes.py`, `bench/track_deviation.py`, `bench/track_fit.py`, `bench/track_holes.py`, `bench/track_topology.py`, `bridge_poles_review.py`, `build_id.py`, `build_line.py`, `cant.py`, `catenary.py`, `city_ground.py`, `city_heads.py`, `city_landmarks.py`, `city_placement_check.py`, `city_platforms.py`, `city_stops_review.py`, `city_tile.py`, `clearances.py`, `cross_level.py`, `datadiff.py`, `deck_fit.py`, `di_network.py`, `dtm.py`, `dtm_points.py`, `edge_beds.py`, `edge_cant.py`, `edge_cross_level.py`, `edge_strings.py`, `edge_structures.py`, `edge_styles.py`, `fact_review.py`, `features.py`, `fork_review.py`, `frametime.py`, `geo.py`, `geoportal.py`, `grass_review.py`, `ground_mesh.py`, `ground_partition.py`, `line_heights.py`, `line_structures.py`, `lint.js`, `network.py`, `open_track.py`, `osm_signals.py`, `osm_speeds.py`, `osm_validate.py`, `place_files.py`, `placement.py`, `platforms.py`, `pole_review.py`, `registration.py`, `route.py`, `route_review.py`, `sidewalk_walls_review.py`, `speed_survey.py`, `stairs_levels_review.py`, `stairs_review.py`, `street_profile.py`, `style_pieces.py`, `style_reading.py`, `submission_check.py`, `surface_review.py`, `ti_review.py`, `track_beds.py`, `track_curve.py`, `track_decks.py`, `track_sources.py`, `track_span_evidence.py`, `track_styles.py`, `walk_graph.py`, `zps_source.py` | 89 |
| `lineN.lint.json` | - | - | 2 |
| `lineN.network.json` | `lineFiles.js`:155, `traffic.js`:564 | `bench/network_layer.py`, `network.py`, `walk_graph.py` | 5 |
| `lineN.partition.json` | - | `ground_partition.py` | 0 |
| `lineN.signals.json` | `lineFiles.js`:147 | `network.py`, `osm_signals.py`, `placement.py` | 1 |
| `lineN.signs.json` | - | `build_line.py`, `dtm_points.py` | 1 |
| `lineN.streets.bin` | - | `street_profile.py` | 1 |
| `lineN.streets.json` | - | `street_profile.py` | 2 |
| `lineN.surfaces.json` | - | `bench/kerb_causes.py` | 0 |
| `lineN.validate.json` | - | `osm_validate.py`, `validation.py` | 2 |
| `lineN.zps.json` | `review.js`:660 | `zps_source.py` | 4 |

<!-- /one_game.py -->

**The steps of `tools/rebuild.py`** (seconds of work over the five lines, 23 December 2026)

| Step | Seconds | When it can go |
|---|---|---|
| `build_line`, `platforms`, `dtm --line`, `track_styles --line` | 398, 39, 305, 267 | after B1, B2 and B4 |
| `osm_speeds`, `cant`, `clearances`, `osm_signals`, `osm_validate` | 41 together | once no page reads a line |
| `zps_source --line`, `placement --line`, `deck_fit --line`, `line_structures`, `cross_level --line` | 31, 18, 77, 12, 54 | the same |
| `street_profile --build N` | 846 | the same |
| `ground_mesh --line` | 3,097 | the same |
| `network`, `build_id` | 242, 10 | the same |
| `ipr_pits` | 170 | **stays**, on `city.dtm.json`: after `edge_styles`, before `deck_fit --city` |
| `line_heights` | 285 | **stays**, without lines: decks from `city.dtm.json`, facts and lift from `city.styles.json` |

In `rebuild.py` itself: 106, 138-180 (the lines' tables), 492-543, 588, 624 (the pits, the heights and the city's mesh sit
between the lines' steps), 659, 689, 912, 930 (B3), 939-944 (the lines' report).

**The tools.** 137 of 251 touch no line file (`1a2adb21`).

- **Go (14):** `audit_run_timetable`, `build_id`, `clearances`, `dtm_points`, `fork_review` (its
  `--city` mode stays), `osm_signals`, `osm_validate`, `platforms`, `registration`, `speed_survey`, `track_moves`,
  `track_sources`, `validation`, `walk_graph`. Who imports them goes or is edited with them: `rebuild.py`
  (`validation`), `bench/track_topology.py` (`fork_review`), `test_rebuild.py` (`build_id`), `test_network.py` (`walk_graph`).
- **Only the line mode goes (39):** `build_line`, `cant`, `catenary`, `city_ground`, `city_placement_check` (its comparison with a
  line's file goes; `walk_signals`, `walk_switches` and `on_walk` stay: `city_placement.py` places the switches by them in every
  build, and two tests of the city read them), `city_platforms`, `city_tile`,
  `city_tiles`, `cross_level`, `deck_fit`, `di_network`, `dtm`, `dtm_di`, `dtmp_tracks`, `edge_beds`, `edge_cant`,
  `edge_cross_level`, `edge_strings`, `edge_structures`, `edge_styles`, `features`, `geo`, `geoportal`, `ground_at`,
  `ground_mesh`, `ground_partition`, `line_structures`, `network`, `osm_speeds`, `placement`, `route`, `stop_points`,
  `street_profile`, `survey_street`, `track_beds`, `track_curve`, `track_styles`, `wall_lines`, `zps_source`.
- **To the city's files first (4):** `ipr_pits`, `line_heights`, `track_decks`, `import_track_heights`.
- **To the city's files, or dropped where a review is done (22):** `announcements`, `bed_troughs`,
  `calibrate_track_heights`, `datadiff`, `deck_drive`, `fact_review`, `fact_status`, `grass_review`, `ground_place`,
  `ground_rules`, `height_answers`, `open_track`, `rebuild`, `review_sets`, `sidewalk_walls_review`, `snapshot`,
  `stairs_levels_review`, `stairs_review`, `style_pieces`, `submission_check`, `surface_review`, `track_structure_review`.
- **Open a line's page (11):** `autodeploy`, `baseline_store`, `flicker`, `frametime`, `headless`, `mirror_bench`,
  `place_watch`, `profile_check`, `rides_limits`, `shot`, `tiers`.

Eight tools of city places call their review set line 17's (`city_heads`, `city_landmarks`, `city_stops_review`,
`deck_points_review`, `junction_review`, `pole_review`, `signal_review`, `ti_review`). The label must become `city`, as
`switch_lamps_review.py:42` has it, or the set opens a line's page. 29 of the 53 sets in `reports/review/` are a line's.

### 3.6 The checks, tests and benches

**`tools/headless.py`:** the city takes 11 of the 18 checks; the seven of T3 are refused, and `lint` runs 5 of some 40
lints. Line only: `CALLS` 122-163, the judges at 262-263, 268-270 and 308-372, `beside_rows` 1078-1121, `--player` 1045-1076
(the city always streams), and the default `--lines 17` at 1246.

**`tools/bench/`.** Line only: `u3.js`, `redruns.js`, `crossingSlab.js`, `surfaces.js`, `spacing.js`, `heights.js`,
`speedLimits.js`, `lanes.js`, `frametime.js`, `mirror.js`, `placeWatch.js`, `shift.js`, `batch.html`. Of the Python benches 34
read a line's files or open its page; most are finished measurements and can go with them. `city_signals.py` stays and must
read the routes instead. Outside the folder: `tools/autopilot.js`, `tools/edge_limits_ref.js`.

**CI** runs Python only and touches no line data.

**Page tests that open only a line's page** (43 files, 9,552 lines, 1,846 s). 14 go, 29 are needed on the city in full or in
part (**port**). The tables leave out `tools/test_`.

| Test | Lines | s | Proves | On the city |
|---|---|---|---|---|
| `audio_pause.py` | 83 | 11.5 | sound stops in a pause / hidden page | **port** (cityDrive.js setActive; no city test) |
| `bed_surface_page.py` | 83 | 110.5 | tools/bed_surface.py rows = src/world.js bedRows, five lines | goes: the page's copy of the rule goes; the tiles draw the build's |
| `cab_view.py` | 103 | 15.0 | cab camera fixed to the car body in a curve (#597) | **port** |
| `cars.py` | 260 | 30.4 | part 1 the car models (no page data); part 2 near/far cars in a line's traffic | part 1 stays; part 2 **port** |
| `csp.py` | 127 | 25.1 | the pages' security policy; a line and its review opened | policy part stays; the opened pages **port** (open ?line=city) |
| `diagnostic_boards.py` | 95 | 11.4 | diagnostic speed boards only under F8 (#389) | test_city_track_signs (the city's own boards) |
| `fleet.py` | 209 | 97.5 | fleet number dealer + numbers on a line's trams | test_city_fleet (numbers on the page); dealer part stays |
| `follow.py` | 103 | 24.0 | our autopilot behind a tram that stops dead, 60 m and 35 m ahead (#221, #260) | **port** (test_drives has the rule on a made-up line, test_city_rules one collision) |
| `frame_rate.py` | 200 | 47.3 | 1) a run is the same at 20 / 60 fps, cab / chase (#722); 2) cars drawn between steps | 1) **port**; 2) test_city_frame_rate has the trams, not the cars: **port** with D5 |
| `frametime.py` | 69 | 53.9 | tools/frametime.py works | test_cityframe (the city's bench) |
| `free_camera.py` | 137 | 15.8 | orbit / fly camera, mouse and keys (#342) | partly test_city_inspect; the rest **port** |
| `gamepad.py` | 332 | 31.8 | a pad drives: triggers, doors, buttons (#592) | **port** (test_city_menu only starts a ride with a pad) |
| `gfx.py` | 197 | 70.1 | automatic render scale rule; antialias and pixel ratio in the page (#705) | rule part stays; the page part waits for #1313 |
| `ground_at.py` | 218 | 144.0 | tools/ground_at.py = the page's heights, five lines (--browser) | goes with the line ground reader; Python part stays with the module |
| `ground_tiles.py` | 119 | 12.7 | tile window along line 37 (#30) | partly test_free_ride:208; window reach at each step **port** |
| `height_styles.py` | 142 | 3.8 | truth-fact offsets (module, made-up); one start of line 37 | module part goes with the line's heights; start goes |
| `help.py` | 177 | 16.2 | guide and changelog panels, CZ/EN, phone and desktop (#330) | **port** (cityMenu.js imports help.js; no city test opens it) |
| `hud.py` | 90 | 16.8 | distances in whole metres (#403) | **port** |
| `idle.py` | 84 | 38.4 | draws a second: menu, driving, paused, review (#149) | menu: test_city_menu:179-184; paused, driving, review **port** |
| `landmarks.py` | 144 | 19.0 | landmarks past the fog on a line (#610) | test_city_landmarks (build), test_city_perf (pass named); the far pass picture **port** |
| `line_junctions.py` | 107 | 29.4 | no two conflicting groups open, our signals bound (#33) | test_city_signals, test_city_rules |
| `line_tile_objects.py` | 202 | 12.0 | a line's world comes from the tiles (#1145) | goes; test_tile_objects, test_free_ride hold the city's |
| `liveries.py` | 265 | 39.9 | two sample liveries on our tram and AI trams (#529) | **port** (own server on a line page) |
| `loading.py` | 267 | 14.6 | download sizes; the message when the page stops (#371) | module part stays; test_loading_screens has the screens; the messages **port** |
| `menu.py` | 341 | 88.3 | the line menu's tabs, settings kept, reset (#896) | test_city_menu, test_free_menu; reset and summary setting to check |
| `mirror_game.py` | 104 | 15.9 | mirror picture, cached idle, disable paths (#79) | **port** (test_city_perf only names its pass) |
| `network_layer.py` | 169 | 11.4 | Start reads no survey (#658) | goes: data/lineN.network.json goes (#1194) |
| `panel.py` | 375 | 55.6 | limit needles, lamp strip, cab frame (#246) | **port** |
| `people.py` | 854 | 41.3 | part 1 the figures; part 2 figures in a line's traffic (#251) | part 1 stays; part 2 **port** (test_run_crowd, test_run_walkers count, they do not look at figures) |
| `perf.py` | 869 | 179.2 | performance log and test, line switches in one page (#350) | test_city_perf; log of switches goes |
| `place_watch.py` | 104 | 28.5 | F8 Alt+click place record, tools/place_watch.py (#1338) | **port**: the tool itself has no city form |
| `placement_page.py` | 115 | 69.7 | page's placement = the build's, five lines | goes: the line's own placement goes; test_city_placement, test_placement_along stay |
| `repeat.py` | 113 | 48.4 | a seed's run repeats every 5 s of game time (#1304) | test_headless (same seed twice), test_city_watch; the 5 s digest **port** |
| `review.py` | 615 | 39.2 | review mode on a phone, answers saved (#136) | test_review_city (partly); shared findings, height findings **port** |
| `review_view.py` | 163 | 22.4 | review address views &hide &xray &section … (#1020), line 37 | **port** (test_review_city opens the city's review; to check which views it reads) |
| `shift_rain.py` | 126 | 44.3 | a shift in rain starts, 2 seeds (#1188) | test_city_weather |
| `sounds.py` | 273 | 53.5 | sound events, sample pack, impacts (#528) | **port** (test_contactor_pack covers the shipped pack) |
| `submission_check.py` | 180 | 30.5 | package sent, checked, played (#580) | **port** (tools/submission_check.py opens a line) |
| `switch_blocked.py` | 105 | 9.7 | switch set against the route, a few cm before the node (#733) | **port** (the city's own switch code is src/rideGame.js; test_free_ride:347-354 and test_run_depot:111 only count wrong switches = 0) |
| `t3h.py` | 364 | 22.0 | part 1 the model; part 2 it in a line game | part 1 stays; part 2 **port** |
| `touch.py` | 496 | 101.5 | on-screen pedals, doors, layout on phone and tablet (#79, #661) | partly test_free_ride:231-238 (bell), test_city_menu (shown); the pedals and layouts **port** |
| `vehicles_game.py` | 230 | 68.1 | every manifest model and an added folder drive (#455) | **port** |
| `zoom.py` | 143 | 25.3 | G narrows the cab view, boards readable (#382) | **port** |

**Tests of both pages** (9 files, 596 s):

| Test | Lines | s | The line half |
|---|---|---|---|
| `announcement_playback.py` | 518 | 74.7 | announcements; one autopilot approach on line 17: drop it, test_city_* has none (**port**) |
| `city_menu.py` | 341 | 90.6 | the legacy group's one line opened (L317-325): drop |
| `free_menu.py` | 424 | 86.8 | the line page's start and return: drop, city part stays |
| `headless.py` | 452 | 68.2 | the two pages beside each other: drop beside_rows and data/line17.json; city part stays |
| `lamps.py` | 233 | 26.8 | line part: indicators at line junctions; city part: test_city_lamps; the AI tram's lamp part **port** |
| `loading_screens.py` | 166 | 36.8 | one line case: drop |
| `packages.py` | 483 | 48.9 | the menu's package page, a drive with it on a line: **port** for the drive |
| `run_picker.py` | 113 | 20.4 | opens a line from the legacy group: drop |
| `speed_switches.py` | 287 | 142.7 | line 17 and 9 driven three ways (#380): **port** (the city's ride: #380 remainder) |

**Python tests that read a line's file** (21):

| Test | Lines | s | Part | Proves | Then |
|---|---|---|---|---|---|
| `announcements.py` | 154 | 5.3 | L48-125 (real) | stop names of the five lines have a recording | read the city's stops |
| `bed_troughs.py` | 154 | 0.4 | whole | trough cards from line files | goes with tools/bed_troughs.py |
| `city_platforms.py` | 206 | 0.3 | L171-185 | reads line answers beside the city's | edit |
| `city_tiles.py` | 142 | 0.8 | L115-121 | finds ground files by name | edit |
| `di_network.py` | 820 | 62.0 | L736-793 (real) | line 17's drawn track on DI's network | read city.graph.json |
| `dtm.py` | 226 | 0.9 | L76-118, 219-222 | the per-line survey file | per-line mode goes |
| `dtm_packages.py` | 457 | 2.8 | L176-269 | the per-line survey file from packages | per-line mode goes |
| `fact_status.py` | 81 | 7.9 | whole | facts' states in built files, by line | port to the city's files (it lists all data/*.json, tools/fact_status.py:37) |
| `features.py` | 408 | 0.4 | L279-295 | survey points kept per line | edit |
| `gpkg.py` | 133 | 1.6 | L107-129 (real) | the package = the service along line 17 | read a city box |
| `ground_mesh.py` | 2123 | 74.8 | L1977-1999 (real) | no crack in the five ground files | test_city_ground has the seams of tiles; port the crack check to tiles |
| `ground_place.py` | 406 | 6.6 | L112-135 | a place against a line's written ground | edit to tiles |
| `line_structures.py` | 94 | 0.4 | whole | structures along a line's route | module read by edge_structures.py; rules stay |
| `network.py` | 578 | 0.9 | whole | tools/network.py: a line's roads | module read by city_lanes, ground_mesh, tile_objects: rules stay, per-line write goes |
| `stairs_review.py` | 248 | 1.7 | L137-144, 217-235 | stairs from a line's ground file | edit or goes with the set |
| `street_profile.py` | 1032 | 1.6 | L678-724 | one line file read | edit |
| `style_pieces.py` | 158 | 0.5 | L109-154 | style cards from a line file | edit |
| `track_heights.py` | 626 | 6.5 | L218-287, 522-537 | line track and survey loaded | edit |
| `track_structure_review.py` | 558 | 1.6 | part | cards on a line's review | tool opens a line page (tools/track_structure_review.py); port or drop |
| `wall_lines.py` | 323 | 0.8 | L237-271 | one line survey file | edit |
| `zps_source.py` | 46 | 0.4 | whole | survey areas of a line file | edit |

**Browser tests without a page, on line files or a module that goes** (18):

| Test | Lines | s | Proves | Then |
|---|---|---|---|---|
| `articulated.py` | 243 | 3.8 | gear geometry; the vehicles on the five lines' routes (L142-180) | geometry stays; the lines' part: read city routes |
| `built_route.py` | 92 | 1.7 | page route = the build's path, five lines | goes with lineN.json |
| `city_lists.py` | 145 | 2.2 | city signals and stops on a line's lists (src/cityLists.js, read by lineFiles.js only) | goes with cityLists.js |
| `crossing_check.py` | 132 | 2.7 | bench crossingSlab | goes, or ported with a city crossing check |
| `edge_limits.py` | 393 | 10.8 | Rules part made-up; Lines part five line files | Rules stays; Lines goes |
| `edge_lists_js.py` | 125 | 3.6 | src/edgeLists.js = tools/edge_lists.py, five lines' routes | module shared (cityTrackSigns.js): read city routes instead |
| `graph_route.py` | 234 | 2.8 | src/graphRoute.js, trackGraph.js on the five lines | modules shared: read city routes instead |
| `lanes.py` | 82 | 1.2 | bench lanes (made-up) | goes, or ported with a city lanes check |
| `lint_decks.py` | 65 | 1.2 | lint deckClip + parapetCaps (made-up) | goes unless the lint is ported |
| `nearbatch.py` | 105 | 1.4 | src/nearbatch.js (world.js its only reader) | stays: gap D2 needs it |
| `pedestrian_crossings.py` | 180 | 1.8 | src/pedestrianCrossings.js (world.js only) | goes; the tiles draw the zebras (test_tile_objects) |
| `placement_along.py` | 197 | 2.8 | src/placementAlong.js = the tools', five lines' routes | module shared: read city routes instead |
| `route_direction.py` | 48 | 1.4 | Route.nearestOnHeading (src/route.js) | test_track_view has the city's; route.js is still read by cityOverlay.js, traffic.js |
| `stop_signs.py` | 96 | 1.7 | name plates of the five lines' stops | read names from the city's stops instead |
| `surfaces_check.py` | 85 | 1.2 | bench surfaces (made-up) | goes, or ported with a city surfaces check |
| `t3photo.py` | 395 | 21.8 | src/t3photo.js (only tools/t3-model/studio.js imports it; #1251 edits it) | goes with the module, if it goes |
| `wire.py` | 157 | 1.3 | src/wire.js (main.js only) | goes; test_edge_wire holds the build's |
| `wire_build.py` | 168 | 3.6 | tools/wire.py = src/wire.js | goes with src/wire.js; test_edge_wire stays |

**Tests of tools that go or change** (14):

| Test | Lines | s | Tool | Then |
|---|---|---|---|---|
| `audit_run_timetable.py` | 98 | 0.5 | tools/audit_run_timetable.py: a line's kept trips against the feed | goes |
| `build_id.py` | 90 | 0.2 | tools/build_id.py: the line file's CRC in its other files (#702) | goes |
| `build_line.py` | 118 | 0.5 | tools/build_line.py planner | goes, once `gtfs_open` has moved |
| `datadiff.py` | 222 | 0.9 | tools/datadiff.py --line: classes of a line's files | goes, or ported to tiles |
| `kerb_causes.py` | 113 | 0.3 | tools/bench/kerb_causes.py on line files | goes with the surfaces check |
| `load_times.py` | 41 | 0.1 | tools/bench/load_times.py: a line's load | goes; loads of the city: test_city_perf |
| `paved_ipr.py` | 92 | 0.7 | tools/bench/paved_ipr.py on line files | goes or edited |
| `plan_run.py` | 113 | 0.4 | the per-line run planner | goes |
| `rides_limits.py` | 77 | 0.3 | tools/rides_limits.py (opens a line page) | goes or ported: rides against limits has no city form |
| `snapshot_lines.py` | 45 | 0.2 | tools/snapshot.py incomplete_lines | goes with that function |
| `street_at_walls.py` | 86 | 0.4 | tools/bench/street_at_walls.py on line files | goes |
| `survey_planes.py` | 130 | 0.8 | tools/bench/survey_planes.py on line files | goes |
| `track_topology.py` | 84 | 0.4 | tools/bench/track_topology.py --lines | goes |
| `validation.py` | 70 | 0.2 | tools/validation.py over lineN.validate.json (#23) | goes; no city report counts the same |

**Scripts that take code of `src/` which goes** (from the tool; a class's methods are not looked for). At step 9 each is edited or
goes in the same change, or its import fails:

<!-- one_game.py takers -->

| Script | Takes of the line game's code | Takes of what no page reaches today |
|---|---|---|
| `bench/city_traffic.js` | - | `traffic.js` MAX_WALKERS |
| `bench/cityframe.js` | - | `perf.js` gpuTimer |
| `bench/crossingSlab.js` | `pedestrianCrossings.js` inside, pedestrianShape; `terrain.js` DTM_LIFT | - |
| `bench/frametime.js` | - | `perf.js` gpuTimer |
| `bench/scenes.js` | `route.js` Route | `trackView.js` lineGraph; `traffic.js` MAX_WALKERS |
| `bench/speedLimits.js` | - | `speedRules.js` trackworkStretches |
| `lint.js` | `streetbot.js` runStreetBot | `buildings.js` roofIndex |
| `release_probe.py` | - | `timetablePack.js` packDays |
| `t3-model/studio.js` | - | `t3photo.js` makePhotoT3, photoT3Stats, posePhotoT3 |
| `test_articulated.py` | `route.js` Route | `articulated.js` gearProblems, restPoints |
| `test_built_route.py` | `route.js` Route, checkBuiltRoute | - |
| `test_city_lists.py` | `cityLists.js` ANSWERED, JUNCTION, MATCH, applyCityLists; `routeFile.js` lineRoutes | - |
| `test_consist.py` | `game.js` Game | - |
| `test_edge_limits.py` | `route.js` NEAR, Route; `routeFile.js` lineRoutes; `speedRules.js` withoutOwnPieces; `speedSigns.js` signFacts | `speedRules.js` TIP, placeStretches, trackworkStretches |
| `test_edge_lists_js.py` | `edgeLists.js` samples | `edgeLists.js` curvature, intervals |
| `test_electric.py` | `electric.js` Feeding, WIRE | - |
| `test_giveway.py` | `route.js` Route | - |
| `test_graph_route.py` | `route.js` Route; `routeFile.js` lineRoutes; `trackGraph.js` checkGraph | - |
| `test_gtfs_runs_js.py` | `runCards.js` cardsFor; `runPicker.js` hereIndex | `timetables.js` archiveVersions |
| `test_height_styles.py` | `heights.js` loadHeightFacts, trackStyleOffsets, trackStyles | - |
| `test_landmarks.py` | - | `landmarks.js` LANDMARK_HIGH, LANDMARK_RISE, LANDMARK_TALL |
| `test_line_tile_objects.py` | `route.js` Route; `structures.js` buildRockTunnels | - |
| `test_loading.py` | `buildId.js` checkBuild | - |
| `test_nearbatch.py` | `nearbatch.js` NearBatches, UPRIGHT_PX | - |
| `test_pedestrian_crossings.py` | `pedestrianCrossings.js` preparePedestrianCrossings | - |
| `test_route_direction.py` | `route.js` Route | - |
| `test_shift_rain.py` | `compileAhead.js` compileAhead | - |
| `test_speed_signs.py` | `speedRules.js` withoutOwnPieces; `speedSigns.js` signFacts | `speedRules.js` placeStretches, trackworkStretches; `speedSigns.js` KINDS |
| `test_t3photo.py` | - | `t3photo.js` T3_PHOTO, bindPhotoT3, box, mesh, posePhotoT3, surface |
| `test_tile_network_page.py` | - | `tileNetwork.js` networkOf |
| `test_track_view.py` | - | `trackView.js` lineGraph |
| `test_traffic_auto.py` | `trafficAuto.js` levelFor | - |
| `test_wire.py` | `wire.js` LIFT_REACH, WIRE_FROM, WIRE_GRADE, WIRE_MIN, WIRE_UNDER, makeWire and 1 more | `wire.js` CLEARANCE, CLEAR_MARGIN, COLLECTOR, Ceilings, SLAB_LEFT, headroomAt |
| `test_wire_build.py` | `wire.js` WIRE_GRADE, WIRE_UNDER, makeWire | `wire.js` Ceilings, headroomAt |

<!-- /one_game.py -->

Of these, not in the tables above:

| Test | Lines | s | What it takes | Then |
|---|---|---|---|---|
| `consist.py` | 491 | 2.5 | one part borrows `Game.prototype` for a made-up crowd | edit: `RideGame` |
| `electric.py` | 332 | 1.4 | `Feeding`, `WIRE` | stays: #1060 needs them |
| `giveway.py` | 239 | 2.0 | made-up tracks as a `Route` | edit: another path; `scenes.js` the same |
| `gtfs_runs_js.py` | 474 | 78.5 | `hereIndex`, `cardsFor` (the five lines' cards), `archiveVersions` | those parts go; the feed's runs and the picker stay |
| `speed_signs.py` | 286 | 1.6 | `signFacts`, `withoutOwnPieces`, `placeStretches`, `trackworkStretches` | those parts go; the signs' faces and the risk of derailing stay |
| `traffic_auto.py` | 186 | 57.1 | `levelFor`, `autoLevel` with `city: false` | edit |

**Tests with a line's name or address in their fixtures,** without its page: `headless_compare.py`, `headless_plan.py`,
`headless_server.py`, `headless_timeout.py` (`--lines 17`, `line17-lint`: to `city17`) and `review_index.py` (links that open
`?line=17`, and the lines' routes read from `data/lineN.json`: to the city's).

### 3.7 The documents

| Document | What changes |
|---|---|
| `AGENTS.md` 21-22, 29, 45-47, 57, 65-66, 73-74 | "by line", "all lines", "every line": the city's routes and the city's build |
| `ROADMAP.md` 49, 62-94, 111 | the gate, the retirement's order and the parity list, when done |
| `DEVELOPING.md` 101, 185-186, 200; `DATA.md` 103-125, 153-156, 180-194, 241-245 | examples and steps of one line |
| `docs/world-build.md` 35-62, 177-201, 220-293, 441-489, 505-535 | the largest rewrite: the lines' chain goes |
| `docs/testing.md` 76-153, 186-263, 273-302, 326-367 | `--lines 17` becomes a route of the city; "beside the line game" goes |
| `docs/review.md` 26-57, 115-135, 165-262, 279-305, 347-397 | addresses of review sets, the developer's switches, the bot |
| `docs/performance.md` 19-57, 124-130, 268-272 | one test |
| `docs/architecture.md` 45-51, 93-120, 237-239, 292-304 | the simulation's core, the exports |
| `docs/deployment.md` 117, 179, 215; `docs/heavy-jobs.md` 39; `docs/known-failures.md` 9-15; `docs/assets-inventory.md` 129, 235-258; `docs/vehicles.md` and `docs/vehicles.cs.md` 21, 28 | single lines |
| `docs/knowledge.md` | about 25 places describe the running line game; measurements "on the five lines" stay, they are the evidence |
| `.claude/skills/regress/SKILL.md` | the whole skill picks lines |
| `docs/decisions/`, `docs/research/`, the changelogs | records: unchanged |

## 4. What an old link does

`main.js:87` decides, in one place. `line=city` must go on working: tools and notes use it.

| Old address | Then |
|---|---|
| `?line=17` | the menu, with line 17 picked in the list of runs (recommended: the old link opened a menu too). A ride at once is `?line=city&route=17`, which works today |
| `?line=17&from=<stop>&dep=<seconds>` | today's trip of line 17 that leaves then, from that stop, if there is one; else the menu with line 17. `from` must not reach the city's own `from`, a platform's id |
| `?line=17&review=<set>&at=X,Y` | `?line=city&review=<set>&at=X,Y`: the same coordinates |
| `?line=17&seed=…&at=…&replay` | the menu with line 17: metres along the old route mean nothing on the city |
| `?line=<any number the timetable has>` | the same as 17; for an unknown one the plain menu |

## 5. How this was read, and what is not certain

- The code tables: `tools/one_game.py` follows the imports, the calls and the methods from the pages' scripts. The branches,
  gaps, files, tests and texts were read from the source at `1a2adb21` and followed to `c16514fc`; the gaps of the lists R, P,
  D, M and E were looked up in both games' code. The groups of the review tools and benches rest on their file names and heads, not on every function.
- The list is held against what the city's page really runs by `tools/city_coverage.py` (Chromium's count of the calls; 7 minutes,
  through `tools/heavy.py`). On `c16514fc`'s `src/`: 2,977 functions ran, none of them listed; 443 shared ones did not run, and
  those that only the line game can reach are named in section 3.1. **The tour is the autopilot's:** nobody plays, so a wrong
  switch, a collision, a derailment, the touch controls, a gamepad and the menus' settings are not on it. For those the list
  rests on the calls read in the code.
- The open draft PRs were searched for the gaps' code on 23 December: only #1447 touches one (R2).
- No gap was driven in the game. How often R1-R5 matter in a run is not measured.
- Not certain: whether every place under a track is closed on the tiles as `structures.js` closed it; which facts of
  `truth.json` the city's steps use; the time a rebuild really saves; the lines' share in the tests of both pages; whether
  the old review answers of the lines were all taken over.
