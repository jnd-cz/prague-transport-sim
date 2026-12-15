# Cars, buses and walkers on the city's graphs: lanes with widths, junction paths, footways per tile (#1140)

Status: **accepted** with the maintainer's answers to its four questions (PR #1187, 2026-12-10), listed before
them. Step 1 of #1140, piece 3 of alpha-7 (#1183). It
decides #1036's questions 5-7 and where #556's division goes, and builds on [the network
layer](2026-11-18-network-layer.md) (the network is the build's, heights stored), [the city data
model](2026-11-29-city-data-model.md) (§1 identities, §3 what is the city's and what a tile's) and [the placement
record](2026-12-09-placement-record.md) (heads, stop lines and contacts are its records, cut by edge and junction).

## Why

Measured on main `a425a9d7`, data 2026-12-09a. `python -P -E tools/bench/city_lanes.py` (2 min, 0.8 GB) and
`python -P -E tools/bench/city_traffic.py --t 40` (6 min, run alone) print every number here that has no other source named.

- **Cars and walkers run on a network per line.** `tools/network.py` writes `data/lineN.network.json` (47 MB for the
  five lines); it takes 19.6 s on line 37 and 41.5 s on line 17, 0.9 GB (`--no-write`). A car is a place along a line
  1.7 m in from the survey's kerb; `src/traffic.js` holds 30 cars and 90 walkers (`MAX_CARS`, `MAX_WALKERS`) and
  measures a car on the track by the line's `s`.
- **The city has the graphs and nothing drives on them.** `data/city.roads.json` (59,934 edges, 54,379 open to cars
  or buses, 3,044 km), `data/city.footways.json` (205,015 edges, 6,482 km), `data/city.heads.json` (1,927 car heads,
  3,868 walkers' heads) and `data/city.junctions.json` (1,308 controllers). The city's page loads none of the first
  two.
- **The survey's carriageway is not the lanes.** At 15,902 stations 10 m apart on 100 of the street surface's 1,012
  squares, the carriageway from kerb to kerb is a median 6.2 m per lane OSM gives (p10 2.9, p90 17.8); 61 % of the
  stations have more than 5 m a lane (parking, a shoulder, lanes OSM does not count) and 7 % under 2.5 m. A lane
  placed from the kerb alone is wrong at most stations, which is #556's finding on the five lines.
- **The line game's stand-in rule** (#1136): on line 17, 27 car lanes and 21 crossings have no group in their
  junction's record, because the line's network and the city's heads are two builds with two identities.

## 1. The road model: lanes with widths; a vehicle is a place along and across its lane

**Recommended: a lane graph per road edge and direction, each lane a strip with a width, and a vehicle's place
(lane, m along, m across).** Not rails (today's), and not free steering on the surface.

| | rails (today) | **lane strips** | free steering (#1036 question 6 taken whole) |
|---|---|---|---|
| a vehicle's state | lane, s | lane, s, d (its place across the strip) | x, y, heading |
| who is in front | the next on its lane | the next on its lane whose body overlaps its own across | every vehicle of the cells round it, in its own frame |
| passes a stopped vehicle, keeps off the tram's band (#602), pulls into a bay or a parking strip, changes lane | no | yes: d moves within the strip and into the lane beside it where that is free | yes |
| leaves the carriageway's lanes (a car park, a yard, reversing) | no | no | yes |
| what it reads beside the lane file | nothing | nothing | the carriageway's 0.5 m cells round the player, every step |
| on the track: (edge, offset) | from the lane's intervals (§5) | the same | projected onto the track graph every step |
| the rules (junction conflicts, give way, circles of waits, #560) | 1D intervals on paths | the same, with a body's reach across | rewritten on swept shapes |
| movement and search alone, 300 cars | 0.03 ms a step | 0.03 ms | 0.20 ms |
| the same, 1,000 cars | 0.07 ms | 0.07 ms | 0.88 ms |
| the same, 4,000 cars | 0.52 ms | 0.54 ms | 5.40 ms |

The stepping cost does not decide it: every model's movement is under a millisecond of the 33 ms step up to 1,000
cars. **The rules are the cost.** Today's `Traffic.update` on a grid of 36 junctions 110 m apart (13.2 lane-km, a
flat ground, no tram), with walkers on 3.6 km of footway round the nine middle blocks who cross the streets between
them in front of the cars; the mean ms a step over 40 s, and the cars' mean speed with no walkers:

| cars (a lane-km) | 30 (2) | 100 (8) | 300 (23) | 600 (45) | 900 (68) | 1,200 (91) |
|---|---|---|---|---|---|---|
| no walkers | 0.14 | 0.46 | 2.47 | 6.11 | 10.84 | 17.26 |
| 90 walkers (25 a km) | 0.23 | 0.64 | 2.60 | 6.55 | 11.75 | 17.91 |
| 300 walkers (83 a km) | 0.52 | 1.02 | 3.36 | 7.97 | 12.78 | 19.51 |
| 600 walkers (167 a km) | 0.88 | 1.65 | 4.61 | 9.57 | 14.85 | 22.03 |
| 1,200 walkers (333 a km) | 1.68 | 2.81 | 6.93 | 13.19 | 18.90 | 27.48 |
| the cars' mean speed, km/h | 34 | 30 | 16 | 7 | 0 | 0 |

- **The streets fill before the step does.** At 300 cars the grid is busy (16 km/h, 74 % of the cars moving), at 600
  it crawls (7 km/h) and from 900 every car stands: 45 cars a lane-km is a jam on a grid with no signals. So the
  count worth having round the player is 100 to 300 cars, ten times today's 30 at most, for 0.5 to 2.5 ms of the 33.
- **Cars cost more each as they grow:** 4.6 µs a car at 30 and 100, 8 at 300, 10 at 600, 14 at 1,200.
- **A walker costs 1.3 µs where cars are few and 1.9 to 6 µs among 100 to 600 cars** (each car looks for walkers
  ahead; 3 to 9 cars stood held by a walker at any time with 1,200 walkers). 300 walkers add 0.4 to 0.9 ms to a
  street of 30 to 300 cars, and 600 add 0.7 to 2.1 ms.
- **300 cars with 600 walkers take 4.6 ms a step (14 %)**; 600 with 1,200 take 13.2 ms (40 %).
- The game steps 90 walkers at most (`MAX_WALKERS`); the bench steps more by calling its walkers' step once more per
  further 90. Lifting the limit is §8's step 6.

**How far those counts reach in the city.** Within a radius of each of the 634 stops (p10 / median / p90 over the
stops; the lanes from OSM's count):

| radius | lane-km, all | lane-km without service roads and living streets | walked km of footway |
|---|---|---|---|
| 150 m | 1.7 / 2.6 / 4.0 | 1.2 / 2.0 / 3.2 | 2.2 / 3.3 / 4.3 |
| 260 m (today's walkers) | 4.7 / 7.0 / 10.2 | 3.2 / 5.4 / 8.1 | 6.1 / 9.0 / 11.4 |
| 420 m (today's cars) | 11.7 / 16.9 / 22.7 | 7.9 / 12.7 / 17.4 | 14.1 / 22.5 / 27.4 |
| 600 m | 24.2 / 33.1 / 41.9 | 15.7 / 24.2 / 33.2 | 29.4 / 44.4 / 52.4 |

Within 420 m: Národní divadlo 9.8 lane-km without service roads, Karlovo náměstí 16.4, Anděl 19.4, Náměstí Míru
15.5, Sídliště Řepy 5.3, Nádraží Modřany 12.0, Divoká Šárka 12.1, Lehovec 14.2.

- Today's 30 cars within 420 m are about 2 a lane-km at the median stop, a car every 400 m of lane; the 90 walkers
  within 260 m are 10 a km of footway.
- At the bench's flowing street (8 cars a lane-km, 30 km/h) the same 420 m hold 100 cars at the median stop (40 at
  Sídliště Řepy, 155 at Anděl); at its busy street (23 a lane-km, 16 km/h) 290. So 100 to 300 cars is today's reach
  filled as a street is, not a wider reach.
- 300 walkers within today's 260 m are 33 a km of footway (one every 30 m), 600 are 67 a km (one every 15 m). The
  bench's footways are denser than that (83 and 167 a km), so its walkers' cost is on the high side.

**How many: by density, in three levels of one setting** (the maintainer, PR #1187, 2026-12-10). Cars and walkers
are put in by the lane-km and the footway km within reach, up to a cap, so that a housing estate is not as full as
Anděl. The walkers' reach grows from 260 m to the cars' 420 m, so their cap covers the whole area the cars fill.

| level of "Traffic" in the menu | cars a lane-km, cap | walkers a km of footway, cap | at the median stop | ms a step at the caps |
|---|---|---|---|---|
| Low | 2, 30 | 4, 90 | 25 cars, 90 walkers | 0.50 (at 250 walkers) |
| Medium (default) | 5, 100 | 20, 500 | 64 cars, 450 walkers | 1.53 |
| High | 10, 200 | 30, 800 | 127 cars, 675 walkers | 3.59 |

- Low is alpha-6's cars. High is a moderately busy street: a car every 100 m of lane, a walker every 33 m of footway.
- The step's cost is the bench's, run at each level's caps (`--cars 30,100,200 --walkers 250,500,800`); High's is
  11 % of a step. What the levels cost to draw is not measured here: it is why there is a setting (#705; far figures
  instanced, #251), and the frame-time run of §8's step 7 sets the default.
- The setting changes how many are put in, never a rule. The seeded checks run at Low, comparable to the line game
  (maintainer, 2026-12-15, #1304); High was their level until then, and its jams stay on #733 until #1338's tools show
  their rules. Low's walkers were 10 a km up to 250 until then: on line 9 (seeds 1-5, the second pack's data) 216 stood
  round the tram against the line game's 90, walkerHit 90 a run against main's 43, and seed 2 stuck behind walkers
  crossing at Mezi Hřbitovy. At 4 a km up to 90: 81 round the tram, walkerHit 32, chains headed by a walker 3 against
  main's 9, none stuck.
- A stop's crowd does not follow it: passengers come from the timetable and the run (§6).
- Later the densities may follow the place and the hour, with the setting a factor over them; not in alpha-7.

Not in these numbers: drawing them (#705's frame budget, #251's instanced figures), and the ground under the wheels,
which #245 measured at four lookups a car a step; §4
stores the lanes' heights so that it goes. What decides it:

- **Free steering has no rules yet.** The kernel without rules stood still at the junctions: 37 of 300 cars still
  moved after 40 s, against 282 on lanes. Every rule the five lines' checks hold today (junction order, the tram's
  give-way, the waits graph) would be written again on swept shapes, and the seeded checks would follow headings in
  floating point.
- **Lane strips keep those rules** and give what the maintainer asked of #1036: lanes as guides, not rails. A car
  passes a stopped car, keeps clear of the tram's swept band and pulls into a bay by moving across; it changes lane
  where its strip's neighbour is free.
- **Nothing is redone later.** #1036's question 6 already takes the lane graph as the guide a steered vehicle aims
  for. A vehicle that must leave its lanes (a depot's yard, a car park) can be steered freely there on the same file;
  alpha-7 has none.

**The lanes come from #556's division, built for the city** (`tools/carriageway.py`, as #556 specifies it, at the
street surface's stations): the kerbs, the tram space and its kind, parking strips, cycle and bus lanes, then the
driving lanes with their widths; a lane is its edge's line in `data/city.roads.json` moved across by its offset at
each station. Where the survey has no carriageway under a station (39 % of the stations sampled: 65 % of a service
road's, 31 % of a residential street's, 14-17 % of a tertiary or secondary street's; bridges and tunnels) the lane
keeps OSM's line, its lanes that way and the class's width, and the build logs it.

**A car's height and tilt** (#1036 question 5) are read from its lane's stored heights and cross slope (§4), not
from the ground's triangles at four wheels.

**What the build costs.** The lanes, the junctions' connectors, the lights and the track's intervals for the whole
city take 13 s and 0.8 GB (the bench builds them from OSM's lanes and class widths). The division's reading of the
kerbs is 0.03 ms a station from the street surface's road cells, 10 s over the city's 304,364 stations; its sources
beside them (TSK's parking sections, OSM's parking tags) are #556's to snapshot. It reads `data/city.streets.bin`,
which the ground's build makes anyway (55 min, 21 GB); it adds no heavy step.

## 2. Junctions: every movement a path from a stop line, every lane's light its approach's group

Counted on the city (lanes from OSM's count; the division changes the lanes' number at some approaches):

- 21,048 junctions, 54,715 approaches a car or bus may enter by, 114,646 movements, 142,309 connectors (lane to
  lane). 17,365 joins where two edges meet and the lanes run on, 1,130 of them with another number of lanes.
- 396 approaches have no way out by the graph (a one-way street's end, a gate) and 10,927 edges end dead. These are
  where cars come from and go to (§3's doors, for cars).

**A movement** is a path from its approach's stop line through the junction's own edges to an exit, as
`tools/junctions.py` already takes it for the conflicts. The lane file writes each as connectors, lane to lane:
straight on lane to lane, a turn from the lane on its side, OSM's `turn:lanes` where it is tagged (`street_graph.py`
does not read it yet: the lane build's step counts them). A connector's curve is the build's (changed 2026-12-11,
#1188, on the maintainer's word: smooth curves from the entry lane to the exit lane over the whole junction): the lanes
end at their junction's mouth, an edge inside a junction holds none, and the file gives each path's two handles
(`tools/city_lanes.py`).

**A lane's light is its approach's car head's group**, written in the lane file as the group's id:

| | approaches | lanes |
|---|---|---|
| signalled by OSM, with a car head and its group | 1,453 of 1,630 | |
| into a tram's or walkers' signalled junction, with a car head and its group | 474 | |
| lanes with a group, all | | 3,116 |
| signalled by OSM, no head | 177 | 225 |

Every one of the 1,927 car heads has its group in `data/city.junctions.json`. The 177 approaches with no head are
`tools/street_heads.py`'s own rules: a compound junction's inner link under 40 m (the maintainer's cards, #1035: 10
of 10 none), a service road with nothing mapped, or a head the maintainer struck (13 facts). **No stand-in rule is
needed:**
- a lane on an inner link is inside the junction: a car on it came in on a head's go and is covered by that
  movement's clearance (the conflict's metres from the stop line, which the controller times its intergreens by);
- a service road's or struck head's approach is an unsignalled side entry: it gives way.

The line game's 27 lanes and 21 crossings go the same way once it reads the city's lanes (§8's last step).

**Stop lines** are the approaches' stop places (the placement record's `car_stop_line`, one per lane once the
division gives the lanes). **Without signals:** the approach's own sign (821 give way, 140 stop), else the higher
road class goes first, else the car from the right, as today (#560).

## 3. Walkers: on the footway graph in the tiles, across their strip, through the crossings' groups

- **The graph holds together.** 204,295 walked edges, 6,463 km, in 1,245 components; the largest is 6,319 km (97.8
  %), the next two 9.7 and 7.1 km. A walker is put only on the largest.
- **A walker's place is (edge, m along, m across).** Across is free within the sidewalk the survey gives the edge
  (`side`, on the 948 km of sidewalks along streets) or the path's width, and walkers keep apart there: #1036's question 7, in the same
  shape as the cars' strip. Its height is its edge's stored height (§4). Free walking over an area (a square, a
  platform's crowd) costs 0.15 µs a walker a step against 0.008 µs on the graph: 0.05 ms for 300, so a platform's
  crowd may spread over the platform's outline (§6).
- **Crossings are the roads file's one list** (19,474, #16). The build writes on each the lanes it crosses (lane, m)
  and the track places (edge, mm), so a car and a walker at one crossing read one record.

  | crossing of a footway with | signals | zebra | none or unknown |
  |---|---|---|---|
  | a road | 1,904 (1,894 with a walkers' group) | 8,837 | 3,700 |
  | a track | 221 (217) | 178 | 2,126 |
  | a road and track on one level | 7 (7) | 2 | 894 |

  At signals a walker waits for its group (1,934 groups; 2,118 of the 2,132 signalled crossings have one, the 14
  without are those `street_heads.py` found no end for and counts: they go to its review). At a zebra cars give way;
  elsewhere a walker waits for a gap; at a track a walker waits for a tram (#683's rule), all as today.
- **Buttons.** 1,018 of the 1,934 walkers' groups have a button. A walker reaching such a crossing's end presses it
  once: the group asks for its stage, which the controller already takes (`src/junction.js`, a group on demand;
  on the city's page with piece 2, #33).
- **Doors** (where walkers appear and leave: building entrances, metro entrances) go into the tile's markers from
  the tile's buildings, by the rule `tools/network.py` has for a line.

## 4. What is the city's and what a tile's

AGENTS.md's rule (the maintainer, 2026-12-08): a city-wide file holds what the city-wide simulation reads or what
says where something may travel; what is drawn goes into its tile. The city data model's §3 put the road, lane and
footway graphs in the tiles. Measured, the roads and lanes are small enough for the first, and a bus route or a
far tier of traffic (#38) needs them whole:

| what | where | bytes | brotli |
|---|---|---|---|
| `data/city.roads.json` (exists) | the city, loaded at start | 16.3 MB | 2.91 MB |
| `data/city.lanes.json`: lanes (edge, direction, kind, width, offsets), connectors, groups, the track's intervals | the city, loaded at start | 3.6 MB without the division's offsets | 0.47 MB |
| the lanes' own points, were they written out | (not written: a lane is its edge's line moved across) | 4.9 MB | 1.71 MB |
| `data/city.junctions.json` (exists) | the city | 0.96 MB | 0.11 MB |
| `data/city.footways.json` whole | (the build's input, not loaded) | 24.0 MB | 6.20 MB |
| the footways' piece of a tile: points, sides, heights, crossings, doors, platforms' accesses | the tile's objects file, layer `network` | 11.1 MB over 1,037 tiles (points alone) | 3.73 MB; a tile p50 3.1 kB, p90 7.8 kB, max 17.4 kB |
| the lanes' heights and cross slope along each lane's run through a tile | the same layer | 368,449 points city-wide | (the tile step measures it) |

**Recommended:** the road graph and the lanes are the city's (3.4 MB brotli more at the start); the footways and
every height lie in the tiles (#1149: a layer of the objects file, no third file).

- **A car crossing a tile's edge** changes nothing: its place is (lane, m) in the city's file. It is stepped only
  where its tile's layer is loaded (its heights); the traffic's ring round the focus lies inside the window, as
  today's 420 m does.
- **A walker crossing a tile's edge:** an edge cut by it is two runs, each with the footway build's edge number and
  its first point's index, sharing a point each way (221,077 runs for 205,015 edges). The tile names the footway
  build it was cut from, as it names the graph's. Walkers are put in and taken out inside the window (today 260 m).
- **Streaming:** nothing of the network is fetched by itself: the tile's objects file brings it (#31).

## 5. Cars on the track by (edge, offset)

- **Along the rails:** the lane build writes each stretch of a lane on a track as an interval [lane, m from, m to,
  track edge, mm from, mm to]: 2,228 intervals, 84 lane-km with OSM's lanes (8.7 s for the city: lane points every
  4 m within 1.6 m of an axis and 30° of its direction). With the division, its tram space's kind says it (shared,
  reserved, separate bed) and the interval is where a lane lies in a shared space.
- **Across:** the roads file's 2,508 level crossings of a road with a track are [track edge, mm] and [road edge,
  mm] already; the build adds the lanes there, and where a connector crosses a track.
- **At run:** a car in an interval or on a crossing is entered on its track edge with its span of offsets. A tram
  (`TrackPlace`, (edge, offset), #32) reads the edges of its path ahead, and the page gives the rules the same lists
  they read now (`carsOnTrack`, `carsCrossing`) in the route's `s`, which stays a view (the data model §2). **The
  trams' give-way and the contacts do not change.** AI trams on other routes read the same edges, which one line's
  `s` cannot give them.

## 6. Passengers (alpha-7, #1183 piece 4): what they need from this

Alpha-6's passengers live in the tram's frame: a stop's crowd, boarding and getting off at the doors
(`src/passengers/`, `src/passengerView.js`), an alighter walking off along the track and gone. On a graph route they
need, from the tile's `network` layer and the placement record:

1. **Each platform by its GTFS stop id** with its outline, its track edge and side and its stop point (edge,
   offset): `data/city.platforms.json` and `data/city.stops.json` hold them.
2. **The platform's accesses:** the footway graph's points on or at its outline (edge, m). Of the 677 platforms 674
   lie within 5 m of a walked edge of the largest component (655 within 2 m; the farthest 12 m); platforms 86, 499
   and 671 touch only a piece apart, which the footway build is to join. An alighter becomes a walker at an access;
   a walker whose way ends at an access becomes one of the crowd.
3. **The crowd's place:** the platform's outline, walked freely (§3).
4. **Where a stop has no platform** (the Vienna type, a stop in the street): the lanes between the track and the
   sidewalk at the stop (lane, m from, m to), so that cars wait while the doors are open, and the crossing a boarder
   walks. Today the line's network holds this by the line's `s`. Decided by the maintainer (PR #1260, 2026-12-13):
   only the lanes going the tram's way wait, a lane against it does not ("keep waiting only the cars behind tram
   where passengers get off at road level"). Where such a lane runs through the stop beside the tram ("Újezd,
   Dělnická or Vysočanská from center have lane through the stop where cars could pass next to the tram"), its cars
   "must stop behind tram entering the stop" and enter the stop's area "only once tram get moving again", or at the
   earliest after its doors close. The tiles' layer gives each such lane its span and its place right of the track
   (`stopLanes`, `tools/tile_network.py`); the rule is the traffic's (#1190).
5. **The doors' places** come from the tram's (edge, offset) and its model, as now.

The passenger piece starts once the walkers read the tiles (§8 step 6); its rules (who boards, the saloon) do not
change.

## 7. The checks, and where it runs

- **What the traffic checks read.** `u3`, `traffic`, `giveway` and `lint` name cars, lanes and walks by the line
  network's numbers and places by the line's `s`. After the switch they name a lane by (road edge, direction,
  number), a walk by its footway edge, and a place by (track edge, offset) with the route's `s` beside it.
- **The checkpoint.** "Inside main's seed spread" compares like with like only while the network is the same, so:
  1. The rules are held by the **traffic scenes** (`tools/test_traffic_scenes.py`), which have no ids: the scenes'
     network is written in the city's format, and with every car kept in its strip's middle each scene gives the same
     run as before, step for step.
  2. On the lines, the switch is judged **by what must hold, not by the old means:** no hit, no stuck or unfinished
     run, no red passed, the give-way counts of #602. Every mean outside the old spread gets its reason by class (a
     lane moved off the rails, a head that now has a group).
  3. That run of every check on the five lines' routes over the city's world is stored as checkpoint **`T1`**, and
     the spread rule holds again from it. #1183's last check before the tag is the same run.
- **Against the simulation core (#722).** `src/traffic.js` is rules and state already (#228). The switch gives it a
  focus that is the tram and its path, not the camera, and the fixed step, which #722 asks; it does not wait for the
  Worker (#37).
- **Buses and trolleybuses (M6).** A bus is a vehicle on the same lanes: the lane file has the lanes open to buses
  only (`psv`, 441 busway edges), bus lanes and bays as kinds from the division. M6 adds the routes (a GTFS shape
  matched over the road graph) and the stops; a trolleybus's wire is an attribute of its lanes (the data model §5).

## 8. The steps, each a PR with its checks

| | issue | step | lane | checks |
|---|---|---|---|---|
| 1 | #556 | **The division for the city** (on the city's stations): `tools/carriageway.py`, its sources snapshotted, the calibration sample as a `?review` set | world | its test; km by tram kind, parking by source, lanes by count and width; the sample's score per answer; build time and bytes |
| 2 | #1188 | **`data/city.lanes.json`** (`tools/city_lanes.py`): lanes, connectors with `turn:lanes`, groups, stop lines per lane, the track's intervals and crossings | world | its test; this record's counts again with the division; no signalled lane without a group or a reason; `lint` `lanes-realistic` on the city's lanes; the F8 overlay draws them |
| 3 | #1189 | **The tiles' `network` layer:** footway pieces with sides and heights, crossings with their lanes and groups, doors, platforms' accesses, the lanes' heights | world | `tools/test_tile_*.py`; bytes a tile; the three platforms apart joined; a page test that a tile's walks join its neighbours' |
| 4 | #1190 | **`src/traffic.js` on the city's lanes**, cars kept in their strip's middle | sim | the scenes step for step as before; the five lines by §7's rule |
| 5 | #1191 | **Across the strip:** passing a stopped vehicle, clear of the tram's band (#602), lane changes | sim | a scene for each; `giveway`; the five lines |
| 6 | #1192 | **Walkers on the tiles' footways,** crossings by their groups and buttons; cars and walkers put in by density to the level's caps, the walkers' reach 420 m, the menu's "Traffic" setting of three levels (§1) | sim | the walkers' scenes and `tools/bench/walkers.js`; `traffic` |
| 7 | #1193 | **The free ride and the runs with traffic** (`src/cityDrive.js`): cars on the track by (edge, offset) | sim | the page tests of the free ride; `tools/bench/city_traffic.py` on the page; frame time (#705) |
| 8 | #1194 | **The line game on the same files;** `tools/network.py` and `data/lineN.network.json` go | world | `tools/test_line_junctions.py` with no stand-in lane; checkpoint `T1` stored |

Steps 1 to 3 need no rebuild of the lines; 2 and 3 are published with a batch by the holder of `rebuild`. Passengers
(#1183 piece 4) follow step 6.

## The maintainer's answers (PR #1187, 2026-12-10)

- **To 1: the lanes.** And the parking spaces and parking lanes are in the lane file as their own kind: nobody
  drives there, also where no car stands now. (The division's parking strips, §1; a car moving across its strip
  stops at their edge.)
- **To 3 and 4: yes.** The traffic first in the strips' middle, then across; alpha-7 has passing a stopped vehicle,
  keeping clear of the tram's band and lane changes on streets of two lanes or more.
- **To 2: yes, the road graph and the lanes are the city's.** The footways stay in the tiles until walkers'
  destinations are simulated: they would be the city's then.
- **How many:** by density with caps, the walkers' reach lifted to the cars', three levels of one setting (§1).

## The questions asked

1. **The road model: lanes with widths, a vehicle's place along and across its lane (§1), and walkers the same on
   their footways (§3)?** Recommended. The other way is free steering on the surface now: every traffic rule written
   again, 7 to 13 times the movement's cost (under a millisecond up to 1,000 cars), the carriageway's cells read every step.
2. **The road graph and the lanes are the city's, loaded at start (3.4 MB brotli); the footways and all heights lie
   in the tiles (§4)?** Recommended. It changes the data model's answer 3 for the roads and lanes; the footways
   whole would be 6.2 MB more at start and nothing city-wide reads them.
3. **Step 4 before step 5:** the traffic first runs on the city's lanes with every car in its strip's middle, so the
   scenes prove the rules unchanged, and moves across in the next PR. Recommended. It is one PR's proof on the
   final lanes and state, not the line's network ported; if that still reads as "fixed lines first", steps 4 and 5
   are one PR judged by §7's rule alone.
4. **What of the strip's behaviours alpha-7 needs:** passing a stopped vehicle and keeping clear of the tram's band
   (recommended, with lane changes on streets of two lanes or more); bus bays with M6; parked cars not drawn (#556:
   strips only).
