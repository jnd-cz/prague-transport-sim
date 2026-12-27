# How free railway dispatcher games and simulators run their trains (2026-12-23, #65)

Read on the web for the [railway operation note](railway-operation.md), which has our own trial of these rules. Nothing was
installed or run, and no code was copied.

**How to read the marks**

- **[P]** = I read it on the primary page (repository, source file, manual, paper, the project's own site).
- **[S]** = only from a search result, a repository description or a list. Not checked further.
- **[K]** = from general knowledge, no page read. Check before relying on it.
- **[Idea]** = my own suggestion for our game, not a claim about a source.

Repository dates and licences are from `api.github.com` on 2026-12-23 unless a row says otherwise.

---

## 1. Short answer

1. **Nobody needs a smart dispatcher for background trains.** Three open projects run a whole passenger timetable with no
   player: SUMO (all of Berlin and Brandenburg from OSM + GTFS), MATSim *railsim* (paid for at the start by Swiss Federal
   Railways) and OSRD (checks a timetable, does not run it live). SUMO's recipe is the closest to our case.
2. **The common core is the same everywhere:** claim a whole path up to the next place where the train may safely stand,
   all or nothing, then release it piece by piece behind the tail.
3. **Deadlock has a simple proven rule** (IJCAI 2024, section 6): keep a small graph "where each train is → where it wants to
   go next". The state is safe exactly when every full place can reach a place with a free track. It needs only the next place
   of each train and its cost grows linearly with the number of trains. The proof has conditions that real stations break,
   so a watchdog is still needed.
4. **Platforms:** plan first, then an alternative of the same station if the planned one is still taken when the train gets
   close. Never change after the entry route is set.
5. **Signals can be generated.** OSRD has written rules with numbers (100 m before a switch group, blocks from the braking
   distance). SUMO has a simpler rule (one signal at each end of a platform).
6. **No free simulator of a real Prague station with the Czech control system (JOP / ESA 11) was found.** The nearest are
   community maps for *Rail Route*, at least one of which says it uses the real 2022 timetable and real station layouts.
7. **Licences:** hJOP (Apache-2.0), Flatland (MIT), OSRD (LGPL-3.0), Open Rails (GPL-3.0-or-later), SUMO and railsim
   (GPL-2.0-or-later possible) can go into an AGPL-3.0 project. OpenTTD, JMRI and Train Director are GPL version 2 only: ideas yes, code no.

---

## 2. The projects

### 2.1 Open source, read in depth

| Project | Licence | Last push | Language | Prague? |
|---|---|---|---|---|
| [OSRD](https://github.com/OpenRailAssociation/osrd) [P] | LGPL-3.0 | 2026-12-22 | Kotlin, Rust, TypeScript, Python | No. Demo data is France, Belgium, Morocco ([guide](https://github.com/OpenRailAssociation/osrd-website/blob/master/content/docs/guides/osm_infra/_index.en.md)) |
| [SUMO](https://github.com/eclipse-sumo/sumo) [P] | EPL-2.0 or GPL-2.0-or-later | 2026-12-22 | C++, Python tools | No. Tutorial is [Berlin + Brandenburg](https://github.com/eclipse-sumo/sumo/blob/main/docs/web/docs/Tutorials/RailwayScenario.md) |
| [MATSim railsim](https://github.com/matsim-org/matsim-libs/tree/main/contribs/railsim) [P] | GPL-2.0-or-later | 2026-12-22 | Java | No |
| [Flatland](https://github.com/flatland-association/flatland-rl) and its [baselines](https://github.com/flatland-association/flatland-baselines) [P] | MIT | 2026-12-06, 2026-11-27 | Python | No, artificial grids |
| [Open Rails](https://github.com/openrails/openrails) [P] | GPL-3.0-or-later | 2026-12-22 | C# | Not seen in the repository. Routes are separate add-ons |
| [hJOP server](https://github.com/kmzbrnoI/hJOPserver) [P] | Apache-2.0 | 2026-12-15 | Delphi | No, club model layouts in Brno |
| [OpenTTD](https://github.com/OpenTTD/OpenTTD) [P] | GPL **version 2 only** | 2026-12-22 | C++ | No |
| [Simutrans](https://github.com/simutrans/simutrans) [P] | Artistic License ([file](https://github.com/simutrans/simutrans/blob/master/LICENSE.txt)) | 2026-12-22 | C++ | No |
| [JMRI Dispatcher](https://github.com/JMRI/JMRI/tree/master/java/src/jmri/jmrit/dispatcher) [P] | GPL **version 2 only** + linking exception ([file](https://github.com/JMRI/JMRI/blob/master/LICENSE.txt)) | 2026-12-22 | Java | No, model railways |
| [Railway Operation Simulator](https://www.railwayoperationsimulator.com/) ([code](https://github.com/AlbertBall/railway-dot-exe)) [P] | GPL-3.0 on GitHub | 2026-09-28 | C++ | None among the 128 [community repositories](https://github.com/Railway-Op-Sim), mostly Great Britain |
| [TS2](https://github.com/ts2/ts2) and [server](https://github.com/ts2/ts2-sim-server) [P] | GPL-2.0; server file headers say "or any later version" | 2024-12-07, 2026-08-24 | Python, Go | No (London, Gretz-Armainvilliers) |
| [YuTreno](https://github.com/nicola-amatucci/yutreno) [P] | EUPL-1.2 | 2026-11-10 | TypeScript, **runs in the browser** | No, Italian lines |
| [Train Director](https://www.backerstreet.com/traindir/en/trdireng.php) [P] | GPL version 2 ([architecture page](https://www.backerstreet.com/traindir/en/architecture.php)) | version 3.9.14, 2026-12-14 (site) | not checked | No Czech name in its [territory list](https://www.backerstreet.com/traindir/trackse.htm) (text search only) |

### 2.2 What describes the track, and where the data came from

| Project | Track format | Source of the data |
|---|---|---|
| OSRD | "railjson": track sections, switches, detectors, signals, routes (entry, exit, switch positions, release detectors), operational points, speed sections, electrification ([converter design](https://github.com/OpenRailAssociation/osrd-website/blob/master/content/docs/reference/design-docs/osm-to-railjson/index.en.md)) [P] | Real SNCF data is private. **A public converter from OSM exists**: [`osm_to_railjson`](https://github.com/OpenRailAssociation/osrd/tree/dev/editoast/osm_to_railjson) [P] |
| SUMO | Edges, connections, junctions of type `rail_signal`, stops ([Railways](https://github.com/eclipse-sumo/sumo/blob/main/docs/web/docs/Simulation/Railways.md)) [P] | OSM + GTFS, missing signals guessed [P] |
| railsim | Links with capacity, a *resource id* (links that are claimed together), minimum headway at a switch, station entry and exit marks ([specification](https://github.com/matsim-org/matsim-libs/blob/main/contribs/railsim/docs/network-specification.md)) [P] | Prepared by the user |
| hJOP | Route table: signal, next signal, turnouts and positions, track sections, flank protection, crossings, line consent, speed ([`TechnologieJC.pas`](https://github.com/kmzbrnoI/hJOPserver/blob/master/src/jc/TechnologieJC.pas)) [P] | Written by hand by the club |
| TS2 | JSON: line, points, signal, platform and place items; routes with begin signal, end signal, point directions; services with place code and **track code** ([`routes.go`](https://github.com/ts2/ts2-sim-server/blob/master/simulation/routes.go), [manual](https://github.com/ts2/ts2-sim-server/blob/master/docs/ts2-technical-manual.adoc)) [P] | Drawn by authors |
| Open Rails | Track database of the route, trains get a path file, signals follow scripts ([manual](https://github.com/openrails/openrails/blob/master/Source/Documentation/Manual/operation.rst)) [P] | Route authors |
| RailOS | Tiles with "preferred directions" ([manual PDF](https://github.com/AlbertBall/railway-dot-exe/blob/Post_v2.23.4_Dev/Help_Files/Manual%20v2.23.3.pdf)) [P] | Drawn by authors. A [GTFS converter](https://github.com/Railway-Op-Sim/gtfs-to-ros-converter) exists (GPL-3.0, last change 2020) [S] |
| YuTreno | JSON line + generated control table, conflicts worked out from shared points and sections ([trackside](https://github.com/nicola-amatucci/yutreno/blob/main/docs/TRACKSIDE.md)) [P] | OSM + RINF (the EU register) + height model. **Single path only: no station tracks, points or real signal positions** ([import](https://github.com/nicola-amatucci/yutreno/blob/main/docs/INFRA_IMPORT.md)) [P] |

### 2.3 Closed games with community content

| Game | What matters to us |
|---|---|
| [Rail Route](https://store.steampowered.com/app/1124180/Rail_Route/) (Bitrich.info, Prague) [P] | Full release 2024-02-22. Store page: built-in level editor, over 2,000 community maps, timetable mode. No page I read says where the studio's own map data comes from. |
| [The Story of Jozic](https://store.steampowered.com/app/1896900) [P] | Free separate game set in Prague. Its store page claims an accurate map with real station names. |
| [SimSig](https://www.simsig.co.uk/Home/About) [P] | Owned by Hitachi, for non-commercial hobby use. British areas [S]. Many simulations have automatic route setting [S]. No Czech one seen. |
| [SimRail](https://store.steampowered.com/app/1422130) [P] | Paid. About 500 km of real Polish lines made from geodetic data, players can be dispatcher or driver. |
| [Train Driver 2](https://store.steampowered.com/app/3660700) [P] | Free to play, Polish, driver or dispatcher, multiplayer. Community scenery editor [S]. |
| Train Dispatcher | Not read. Train Director calls itself a clone of it ([page](https://www.backerstreet.com/traindir/en/trdireng.php)) [P]. |

**Rail Route community maps of Prague.** The Workshop search returned 6 items for "Praha", 25 for "Prague", 27 for "Czech". I read these pages:

| Map | What its author says [P] |
|---|---|
| [Southeast Prague](https://steamcommunity.com/sharedfiles/filedetails/?id=2768366647) (2022) | Lines 091, 171, 210, 221 with the Prague-South yard. Claims accurate distances and station layouts, the real 2022 weekday timetable and train numbers. 54 trains, 2 hours, including freight and empty stock. |
| [Prague Wilson](https://steamcommunity.com/sharedfiles/filedetails/?id=2842804550) (2022) | Trains around the main station, routes made to match reality. |
| [Greater Prague](https://steamcommunity.com/sharedfiles/filedetails/?id=2611125080) (2021–2023) | The game's own Prague area with more lines. A challenge map, not a copy. |
| [Praha-Nymburk (via Lysá nL)](https://steamcommunity.com/sharedfiles/filedetails/?id=3471794781) (2025) | "Inspired by" the real line; first map of its author, unfinished. |
| [001 - Hostivice](https://steamcommunity.com/sharedfiles/filedetails/?id=2722060152) (2022) | Around Hostivice, 18 trains in 50 minutes. |
| [Praha](https://steamcommunity.com/sharedfiles/filedetails/?id=3474313714) (2025) | No description. |

Titles seen but pages not read [S]: Greater Prague 2, Prague North East, East Prague (two versions), Prague 2040, Prague City Tram, Olbramovice - Tabor.
No map names its data source and none names a licence on the page, so **do not take data from them**. They are useful only to compare a station scheme by eye.

### 2.4 Czech and Slovak finds

| Find | State |
|---|---|
| [hJOP](https://hjop.kmz-brno.cz/) [P] | The best Czech source: open code (Apache-2.0) that copies the real Czech control system for model railways. See section 9. |
| [pyDopSim](https://github.com/Jakuko99/pyDopSim) | Relay interlocking of Czech and Slovak type, Python, active in 2026-11, **no licence** (so no reuse) [S] |
| [ModelEST3](https://github.com/JOHNZsk/ModelEST3) | Model railway control inspired by JOP, GPL-3.0, 2026-04 [S] |
| [sim-jop](https://libraries.io/pypi/sim-jop) | Python package "The Game of Railway Traffic Control" [S]. Its data page did not load, and this link refuses automatic checks (403). |
| [Automatický dispečer železničního provozu](https://dspace.cuni.cz/handle/20.500.11956/27615) | Charles University thesis, 2009. Editor + simulator with disturbances and an automatic controller. The abstract does not name the algorithm [P, abstract only] |
| [Simulátor železničního stavědla](https://dspace.vutbr.cz/handle/11012/56259) | Brno thesis [S] |
| [AŽD training centre](https://www.azd.cz/en/services/training-centre) | Professional JOP trainer, not public [S] |

### 2.5 Smaller browser projects (descriptions or readme only)

[signal-box-simulator](https://github.com/mafu-d/signal-box-simulator) (Vue; GitHub says GPL-3.0 but its readme says all rights reserved: unclear) [P, readme],
[uk-railway-signaller-simulator](https://github.com/tom14343/uk-railway-signaller-simulator) (TypeScript, MIT, one invented area with 44 signals) [P, readme],
[m-marini/railways](https://github.com/m-marini/railways) (Java, MIT) [S],
[stellwerk-simulator](https://github.com/Andynator17/stellwerk-simulator) (Wien Westbahnhof, no licence) [S],
[ATSSim](https://github.com/baranonen/ATSSim) (JavaScript, MIT) [S].

---

## 3. Question 1: how is a path claimed?

| Project | Claimed | Released | Against deadlock |
|---|---|---|---|
| Real-style interlocking (hJOP, [`TechnologieJC.pas`](https://github.com/kmzbrnoI/hJOPserver/blob/master/src/jc/TechnologieJC.pas)) [P] | Whole route, signal to signal. Order: check barriers, move turnouts, close crossings, lock, clear the signal. Gives up after 30 s (50 s with a crossing) | Signal back to red when the first section is occupied. Sections free in order behind the train | Line direction consent on single track ([`BlockRailway.pas`](https://github.com/kmzbrnoI/hJOPserver/blob/master/src/blocks/BlockRailway.pas)). The rest is up to the operator |
| OSRD ([conflict detection](https://github.com/OpenRailAssociation/osrd-website/blob/master/content/docs/reference/design-docs/conflict-detection/index.en.md)) [P] | Per *zone* and time window. "Spacing" use is exclusive. "Routing" use can be shared if entry, exit and switch positions are the same | Zone by zone at release detectors | Reports a conflict. Does not solve it live |
| railsim ([`SimpleDeadlockAvoidance.java`](https://github.com/matsim-org/matsim-libs/blob/main/contribs/railsim/src/main/java/ch/sbb/matsim/contrib/railsim/qsimengine/deadlocks/SimpleDeadlockAvoidance.java)) [P] | Track ahead up to the braking distance | When the tail leaves the resource | Before entering single track, claim **every** single-track piece in a row up to the first place with 2 or more tracks. The source says this does not guarantee freedom from deadlock |
| SUMO ([Railways](https://github.com/eclipse-sumo/sumo/blob/main/docs/web/docs/Simulation/Railways.md)) [P] | "Driveway" from signal to signal, with flank and opposite direction checked | Partial release behind the train | Checks for 2–3 (sometimes 4) trains. Then detection, then removal of the longest waiting train |
| OpenTTD ([`yapf_rail.cpp`](https://github.com/OpenTTD/OpenTTD/blob/master/src/pathfinder/yapf/yapf_rail.cpp), [`pbs.cpp`](https://github.com/OpenTTD/OpenTTD/blob/master/src/pbs.cpp)) [P] | Whole path to the first *safe waiting position*. One tile taken = the whole claim is undone | Tile by tile behind the tail, a platform as one piece | None. The player places signals well or trains jam |
| Simutrans ([`rail_vehicle.cc`](https://github.com/simutrans/simutrans/blob/master/src/simutrans/vehicle/rail_vehicle.cc)) [P] | Signal to signal. A *long block* signal looks on, past stops of the schedule, until it finds the next signal | Behind the train | The long block signal: go only if the whole stretch to the next signal is free |
| Open Rails ([manual](https://github.com/openrails/openrails/blob/master/Source/Documentation/Manual/operation.rst), [`DeadlockInfo.cs`](https://github.com/openrails/openrails/blob/master/Source/Orts.Simulation/Simulation/Signalling/DeadlockInfo.cs)) [P] | Signal to signal. Without signals up to 5,000 m or 2 minutes | Section by section | All train paths are compared at the start. A stretch shared in opposite directions gets a trap at both ends: the first train in closes the other end |
| Flatland ([heuristic](https://github.com/flatland-association/flatland-baselines/tree/main/flatland_baselines/deadlock_avoidance_heuristic)) [P] | Next cell only | At once | Do not move unless a free place remains between me and each oncoming train. Safe for each pair, not for all trains together |
| JMRI ([`DeadlockAvoidance.java`](https://github.com/JMRI/JMRI/blob/master/java/src/jmri/jmrit/dispatcher/DeadlockAvoidance.java), [`DeadlockCheck.java`](https://github.com/JMRI/JMRI/blob/master/java/src/jmri/jmrit/dispatcher/DeadlockCheck.java)) [P] | From one *standing place* to the next, all or nothing | When the train has left | Searches the future: goes only if some order of moves lets every train keep running. Stops after 200,000 arrangements and then says "unsafe" |
| YuTreno ([trackside](https://github.com/nicola-amatucci/yutreno/blob/main/docs/TRACKSIDE.md)) [P] | Whole route; refused if a conflicting route is active | Section by section. Cancelling a route already promised to a train takes 120 s | *Block consent* on single track: one of the two stations holds it and passes it only when the stretch is empty |

**Two trains facing at a station throat.** The answer is the same in all of them: the throat is not a place to stand. A train either
gets the way through the throat *and* its platform, or it waits outside. JMRI's comment in `DeadlockCheck.java` adds a useful warning:
looking only one move ahead is not enough in general, because two trains can each make a "good" move and be stuck one move later [P].

---

## 4. Question 2: how is a platform track chosen?

| Way | Who | What if it is occupied? |
|---|---|---|
| Fixed in the timetable | TS2 (`trackCode`; wrong platform costs points), Open Rails (the path), Train Director (a "wrong platform" penalty in the [manual](https://www.backerstreet.com/traindir/en/usermanual.php)) [P] | The train waits outside. Open Rails can use another platform on a passing path (option) and `$callon` lets a train into an occupied platform. Its [manual](https://github.com/openrails/openrails/blob/master/Source/Documentation/Manual/timetable.rst) warns that queueing into short platforms can block the throat |
| Plan first, then an alternative | railsim ([`SimpleDisposition.java`](https://github.com/matsim-org/matsim-libs/blob/main/contribs/railsim/src/main/java/ch/sbb/matsim/contrib/railsim/qsimengine/disposition/SimpleDisposition.java), [`TrainRouter.java`](https://github.com/matsim-org/matsim-libs/blob/main/contribs/railsim/src/main/java/ch/sbb/matsim/contrib/railsim/qsimengine/router/TrainRouter.java)), SUMO ([`stationReroute`](https://github.com/eclipse-sumo/sumo/blob/main/docs/web/docs/Simulation/Rerouter.md)) [P] | railsim: at the station entry, if any link of the plan is occupied, search the shortest way from entry to exit with occupied links costing more. Any stop link of the same *stop area* counts. No change once the train is past the entry |
| Main track, else the loop | YuTreno ([trackside](https://github.com/nicola-amatucci/yutreno/blob/main/docs/TRACKSIDE.md)) [P] | Asks for the main track from 3,500 m. Takes the loop only when closer than 1,500 m and the main track is still occupied. **This delay is a good idea:** no needless change when the train ahead is about to leave |
| Automatic at a signal | Simutrans "choose signal" ([`rail_vehicle.cc`](https://github.com/simutrans/simutrans/blob/master/src/simutrans/vehicle/rail_vehicle.cc)) [P] | Tries the planned platform. If not free, searches another free one of the same stop. If none, red |
| Automatic by cost | OpenTTD ([settings](https://github.com/OpenTTD/OpenTTD/blob/master/src/table/settings/pathfinding_settings.ini)) [P] | Default penalties in tiles: occupied platform 8, platform too long 8, **platform too short 40** |

---

## 5. Question 3: overtaking, delays, order at junctions

| Method | Who | How |
|---|---|---|
| First come, first served | OpenTTD, Open Rails without timetable commands [P] | No train types. Simple, but a slow train can go just ahead of a fast one |
| **Keep the planned order** | SUMO [`generateRailSignalConstraints.py`](https://github.com/eclipse-sumo/sumo/blob/main/docs/web/docs/Tools/Railways.md); YuTreno's default `timetable` rule; Flatland 2020 winner ([paper, §4.1](https://arxiv.org/pdf/2103.16511)) [P] | At each merging switch, the train planned second waits for the train planned first. The paper says that keeping the planned order at every place lets all trains arrive in finite time after a breakdown |
| Planned order with a limit | Open Rails `$wait` with `/maxdelay` and `/owndelay` ([timetable manual](https://github.com/openrails/openrails/blob/master/Source/Documentation/Manual/timetable.rst)) [P] | Wait for the other train only if it is not too late. My own delay counts in my favour |
| Compute the gain | SUMO [`overtakingReroute`](https://github.com/eclipse-sumo/sumo/blob/main/docs/web/docs/Simulation/Rerouter.md) [P] | Slow train goes to the siding if `prioFast·(time saved) − prioSlow·(time lost)` is above a minimum. Default weights 1 and 0.001. No overtaking for a fast train more than 7,200 s late |
| Priority that grows with waiting | JMRI ([options page](https://github.com/JMRI/JMRI/blob/master/help/en/package/jmri/jmrit/dispatcher/Options.shtml)) [P] | One step per minute, so nobody waits for ever |
| A separate *regulator* | YuTreno ([regulator](https://github.com/nicola-amatucci/yutreno/blob/main/docs/REGULATOR.md)) [P] | Every 5 s it may change times, priority or track, but it cannot touch safety. A bad regulator gives delays, never a crash |
| Optimisation | Flatland winner (planning with repeated repair) ([paper](https://arxiv.org/pdf/2103.16511)), OSRD short-term path search [P] | Not needed for background traffic |

**SUMO warns** that planned order from inconsistent times can itself cause a deadlock, and drops the order for a train that has been overtaken
([tool page](https://github.com/eclipse-sumo/sumo/blob/main/docs/web/docs/Tools/Railways.md)) [P]. So planned order needs an exception rule too.

---

## 6. Question 5: the simplest rule known to work

### 6.1 The rule and its proof

**Paper:** *Linear-Time Optimal Deadlock Detection for Efficient Scheduling in Multi-Track Railway Networks*, IJCAI 2024,
<https://www.ijcai.org/proceedings/2024/0641.pdf> [P]. It builds on work by Reveliotis and others from 1997.

- Nodes = places: a station, or a line section between stations. Each has a number of tracks.
- For each train draw one arrow: *place where it is* → *place it goes to next*.
- A place with a free track is "red". A full place is "black".
- **The state is safe if, and only if, every black place has a way along the arrows to a red place.**
- Before a train moves, pretend it has moved and check. If the new state is not safe, it waits.

What the paper shows [P]:

| Point | Detail |
|---|---|
| Proven for | every place with **2 or more tracks** |
| Cost | linear in the number of trains; needs only the current and next place |
| Single track | treated as a connection: the train goes station to station without stopping between. Used for the Konkan line |
| Tested on | Ajmer (52 stations, 444 trains), Kanpur (27, 190), Konkan (59, 85), all in India |
| Simpler rule | *Critical first*: enter only if one track stays free after you. No deadlock in their tests, more delay |
| No rule at all | the greedy version got stuck on the dense cases |

**Where the proof does not cover us [Idea].** It takes all tracks of a station as equal and reachable from everywhere.
At Praha hl.n. a platform is reachable only from some lines, trains have lengths, and a throat blocks several tracks at once.
So the rule lowers the number of deadlocks and cannot promise zero. A watchdog must stay.

Other work: Simon, Jaumard, Le, *Deadlock avoidance and detection in railway simulation systems*
([abstract](https://www.gerad.ca/en/papers/G-2013-43), abstract only read) [P];
Cui 2010, thesis on the banker's algorithm in railway simulation
([Stuttgart](https://elib.uni-stuttgart.de/server/api/core/bitstreams/6d8ab94a-449f-43ce-871a-e7bc9ba11d32/content)) [S];
Pachl's Dynamic Route Reservation [S]; an SBB matrix method described in railsim's
[deadlock notes](https://github.com/matsim-org/matsim-libs/blob/main/contribs/railsim/docs/deadlock-avoidance.md) [P].

### 6.2 Recommended algorithm for our background trains

All of this is **[Idea]**, put together from the sources named in each step.

| Step | Rule | Taken from |
|---|---|---|
| 0. Data | Build once, offline: *places* (groups of parallel station tracks, line tracks between stations), *routes* (signal to next standing place, with their sections and switch positions), and which routes conflict (same section, or same switch in another position) | OSRD routes, YuTreno conflicts |
| 1. Ask | A train asks for its next route when it nears its braking point, or when it is ready to leave | railsim |
| 2. Track | Planned platform first. If still taken when the train is close (YuTreno uses 1,500 m), take another free platform of the same station that is long enough and leads to the right line. After the route is set, no change | railsim, YuTreno, OpenTTD |
| 3. Claim | Whole route or nothing. On single track, claim on to the next place with 2 tracks | OpenTTD, railsim |
| 4. Order | At a shared switch the planned order holds. Swap when the first train's delay minus my own delay is above a limit | SUMO, Open Rails |
| 5. Safe? | Pretend the move is done and run the arrow check from 6.1. Not safe: wait. First version: *critical first* | IJCAI 2024 |
| 6. Release | Section by section when the tail has passed. The platform when the tail has left it | all |
| 7. Fair | Waiting trains gain priority with time | JMRI |
| 8. Watchdog | If trains wait for each other in a circle for N seconds, solve it by a visible rule (another platform, or remove one train) and **count it in the F8 panel** | SUMO |

```text
every tick, for each train that needs a route, by (priority + waiting time, planned time):
    route = route to the planned platform
    if platform busy and train is close: route = best free alternative of the same station
    if any section of route is claimed, or a conflicting route is set: wait
    if an earlier planned train still has to pass this switch and is not too late: wait
    if not safeAfter(train, route): wait
    claim route; set switches; clear signal

safeAfter: move the train in a copy; full places must all reach a place with a free track
```

**Keep two layers apart** (YuTreno's best idea): the *interlocking* decides what is safe and the *dispatcher* decides what is wise.
A later player-driver or player-dispatcher then replaces only the second layer.

### 6.3 SUMO's full recipe for a region

The [tutorial](https://github.com/eclipse-sumo/sumo/blob/main/docs/web/docs/Tutorials/RailwayScenario.md) runs one day of Berlin and Brandenburg passenger trains from OSM + GTFS [P].
Its choices show which problems to expect:

| Problem | What the tutorial does |
|---|---|
| Gaps in OSM signals | adds signals at stations |
| Wrong track direction in OSM | makes every track usable both ways, then prefers the usual side (factor 5) |
| Stop points far from the track in big stations | search radius 500 m, not 200 m |
| Train taking an odd way round | throws out routes with a large detour and **reports them** |
| Two trips coupled as one train | removes the second |
| Train standing over 30 minutes on a doubtful platform | parks it off the track |
| Circular waiting | finds it, acts after 300 s |

---

## 7. Question 4: signals and blocks where no data exists

| Source | Rule |
|---|---|
| **OSRD** [`generate_signals.rs`](https://github.com/OpenRailAssociation/osrd/blob/dev/editoast/osm_to_railjson/src/generate_signals.rs) [P] | A signal **100 m before** each switch group. Track pieces under **500 m** between switches get none (they are one junction). Between them, equal blocks of length `1.2 · (v²/(2a) + 5 s · v)`, with *a* 0.3–0.5 m/s² by speed. No speed known: 1,500 m |
| **OSRD** [`generate_routes.rs`](https://github.com/OpenRailAssociation/osrd/blob/dev/editoast/osm_to_railjson/src/generate_routes.rs) [P] | Search the graph from each detector or buffer stop to the next one. Each way through is a route, with its switch positions |
| **OSRD** from OSM ([design](https://github.com/OpenRailAssociation/osrd-website/blob/master/content/docs/reference/design-docs/osm-to-railjson/index.en.md)) [P] | Uses nodes with `railway:signal:main` or `:combined`, their direction, side and `ref` |
| **SUMO** [`guess.by-stops`](https://github.com/eclipse-sumo/sumo/blob/main/docs/web/docs/Simulation/Railways.md) [P] | At most two signals per stop: at its end, and at its start or at least 200 m before. The page says real signals stand 50–200 m before a switch |
| **SUMO** [`patchRailConflicts.py`](https://github.com/eclipse-sumo/sumo/blob/main/docs/web/docs/Tools/Railways.md) [P] | Groups switches within 200 m and guards only the ways into the group. Made mainly for **trams** |
| **YuTreno** ([import](https://github.com/nicola-amatucci/yutreno/blob/main/docs/INFRA_IMPORT.md)) [P] | Block length = middle value of the gaps between known main signals (400 m to 4 km), else 1,300 m |
| **OpenTTD** ([`rail_cmd.cpp`](https://github.com/OpenTTD/OpenTTD/blob/master/src/rail_cmd.cpp)) [P] | Fixed spacing until the next junction or signal |

**Do not copy this part:** at each switch group OSRD's generator also adds a second signal for the opposite direction. Its own comment says this
signal should not exist and is a temporary way round a route-generation problem ([issue 15465](https://github.com/OpenRailAssociation/osrd/issues/15465), still open) [P].

**Recommendation [Idea]:** real signals first; where a station throat has none, OSRD's switch-group rule plus SUMO's platform-end rule;
on open line, equal blocks using YuTreno's middle value from nearby real signals. Mark each generated signal as generated, so F8 can show it.

---

## 8. Question 6: licences for an AGPL-3.0 project

This is a reading of licence texts, not legal advice. The compatibility column is [K] except where a page is named.

| Licence | Projects | Code into AGPL-3.0? |
|---|---|---|
| MIT | flatland-rl, flatland-baselines | Yes, keep the notice |
| Apache-2.0 | hJOP | Yes, keep the notice |
| LGPL-3.0 | OSRD | Yes |
| GPL-3.0 or later | Open Rails, RailOS (GitHub; its website shows a Creative Commons licence, so ask first) | Yes |
| GPL-2.0 **or later** | SUMO (second licence), railsim, ts2-sim-server (file headers) | Yes, through version 3 |
| EUPL-1.2 | YuTreno | Probably, by its list of compatible licences. **Not checked** |
| GPL-2.0 **only** | OpenTTD, JMRI, Train Director | **No.** Ideas only |
| Artistic License | Simutrans | Doubtful. Treat as no |
| None | pyDopSim, the IJCAI paper's code ([repository](https://github.com/Hastyn/Linear-Time-Deadlock-Detection)) | **No.** Write our own from the paper |
| Closed | Rail Route, SimSig, SimRail, Train Driver 2 | No code, no maps |

**No engine fits as it is.** We need plain JavaScript without a build step. YuTreno is the only complete one in a browser language, and it has no real station tracks.
The rules are short enough to write ourselves. Worth reading beside our own code: `SimpleDisposition.java` (206 lines), Flatland's heuristic, hJOP's route table.

**Data:** none of these projects offers Prague track data. A line built from OSM is under the ODbL, which asks for attribution and share-alike
([YuTreno's note](https://github.com/nicola-amatucci/yutreno/blob/main/docs/INFRA_IMPORT.md)) [P].

---

## 9. What hJOP teaches about Czech practice

hJOP copies the real Czech operator system for model railways, so its names and lists are a good start for a Czech interlocking. Check them against the SŽ rules before use.

| Term | Meaning | File [P] |
|---|---|---|
| jízdní cesta (JC) | train route; table with turnouts, sections, crossings, speed | [`TechnologieJC.pas`](https://github.com/kmzbrnoI/hJOPserver/blob/master/src/jc/TechnologieJC.pas) |
| závěr | lock on a section or turnout while the route is set | same |
| odvrat | flank turnout that must lie the safe way | same |
| variantní bod | point that picks between two ways to the same signal | same |
| bariéry | reasons why a route cannot be set: critical, needs a confirmation, warning | [`JCBarriers.pas`](https://github.com/kmzbrnoI/hJOPserver/blob/master/src/jc/JCBarriers.pas) |
| zásobník | queue of up to 12 routes that are set when they become free | [`AreaStack.pas`](https://github.com/kmzbrnoI/hJOPserver/blob/master/src/areas/AreaStack.pas) |
| automatické stavění | routes set again and again without the operator | [`TechnologieAB.pas`](https://github.com/kmzbrnoI/hJOPserver/blob/master/src/jc/TechnologieAB.pas) |
| traťový souhlas | right to send trains onto a line in one direction | [`BlockRailway.pas`](https://github.com/kmzbrnoI/hJOPserver/blob/master/src/blocks/BlockRailway.pas) |
| návěsti | Stůj, Volno, Výstraha, Očekávej 40, 40 a Volno, 40 a Výstraha, Přivolávací, Posun… | [`BlockSignal.pas`](https://github.com/kmzbrnoI/hJOPserver/blob/master/src/blocks/BlockSignal.pas) |

---

## 10. New ideas for our plan [Idea]

1. **Check the timetable before running it.** OSRD's method (each train gives sections + time windows, overlaps are conflicts) can run in the build.
   Conflicts then show wrong platforms, wrong track direction or missing tracks before any train moves. A real timetable should have few.
2. **Report odd routes instead of hiding them.** SUMO throws out trips with a large detour and lists them. The same list tells us where our track graph has a gap.
3. **Planned order can be worked out from GTFS** in the build: for each merging switch, the trains sorted by the time at the next stop.
4. **Use the delay before changing a platform** (YuTreno), or announcements and passengers will jump for no reason.
5. **One module for trams and trains?** SUMO uses signals for trains and "keep a distance" for trams. Keep our tram code as it is.
6. **Start small:** one double-track line with a through station (critical first is enough), then a single-track line (claim through to the next loop), then hl.n.

---

## 11. Not verified

- Whether any Rail Route map is really accurate, and where its author got the layout. I read only the descriptions of six maps.
- Where Rail Route's studio and SimSig get their track data: the pages I read do not say.
- SimSig's automatic route setting and its list of areas; Train Driver 2's editor: search results only. Train Dispatcher, StellwerkSim: not read, a search for StellwerkSim found nothing useful.
- sim-jop: its package page did not load. The Rail Route fan wiki refused access, so I did not read how its automatic signals choose a path.
- The theses by Cui and from Brno, Pachl's method and the full paper by Simon and others.
- Train Director's scripts were read only in the introduction, its territory list only searched for Czech and Prague words.
- Licence compatibility in section 8, above all EUPL-1.2 and the Artistic License.
- Nothing was run, so all statements about how well a program works are the authors' own.
- **Our trial did not bear out one of them:** keeping the planned order made more delay and no fewer jams
  ([control](railway-operation.md#late-or-driven-trains-need-one)).
