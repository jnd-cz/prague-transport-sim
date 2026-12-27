# Architecture proposal: from one line to a city network

> Moved 2026-10-29 from the root (was ARCHITECTURE-PROPOSAL.md); the companions it names are in
> [docs/history/ at 35133a2](https://github.com/jnd-cz/prague-transport-sim/tree/35133a2/docs/history), the last
> commit that has them. §§0–8 and 10 are the current design; its tasks are GitHub issues (see
> [ROADMAP.md](../ROADMAP.md)). §9 is done and now says what replaced its proposal. §11 is done and kept
> as history.

Written in the remote session (2026-10-24) for the original project, after a long stretch of work on
line 17: performance, signals, traffic, pedestrians, weather and OSM data. The companions are
`REMOTE-CHANGES.md` (what changed, by section), `BUILD-TOOLS-HANDOFF.md` (build-side to-do list and
test procedure; "handoff §n" below) and `PERF-ANALYSIS.md` (numbers), in
[docs/history/ at 35133a2](https://github.com/jnd-cz/prague-transport-sim/tree/35133a2/docs/history), the last
commit that has them.

## 0. Where the project stands

**Strengths**
- Built from real data: OSM, the DTM street survey, Geoportál buildings and the PID timetable. Many
  details (run cards, the Czech light sequence, signal phases) give it a feel hand-made worlds rarely
  have.
- No build step means fast iteration.
- The seeded headless benches (`tools/bench/*.js`) found every real bug in this session. They are
  the most valuable tool the project has.

**The recurring problem**
- Most fixes in this session were the runtime guessing at meaning from imperfect data:
  - where a signal really stands;
  - where a stop line goes;
  - whether a crossing really crosses the track;
  - which projection a dataset uses.
- Each fix is a heuristic with a line number in a comment.
- That works for one line. It won't hold up for a city network.

## 1. Split the project into a world compiler and a runtime

**The compiler (offline, `tools/`)** turns raw sources into clean, checked meaning:
- **One geo module** for all coordinate conversion. Two different formulas in two tools caused up to
  45 m of error (handoff §1).
- **One semantic model:**
  - track graph, road lane graph, footpath graph;
  - stops and platforms, signals and junction controllers, crossings, doors.
  - Every feature is attached to a **network edge** with an offset, not to a line's route position.
- **All placement heuristics live here,** with a validation report on every build (handoff §3).
  For the city's page they do (2026-12-14, #1055's sweep on the pack 51551e0a): what it still works out at
  each start is the heads' mount beside the track (#1035), the pantograph's height (the build has the
  wire's), the bicycle stands' spread and the trees' hue; parapets, track supports and road portals it
  does not draw. The line game (`?line=N`, `?bot`, a line's review) keeps its own copies of nearly every
  rule (`game.js` `_placeSignals`, the platform rule, `world.js`, `terrain.js`) until it draws from the
  tiles (#1145).
- **Output:** versioned schemas (`schemaVersion` in every file), compact binary tiles (PERF §6) and a
  small city-wide network index.

**The runtime** trusts the data, simulates and draws. Its remaining heuristics are safety nets that
log what they do.

Data bugs then surface at build time ("71 crossings without a match"), where someone can look at a
map, instead of as a collision in seed 2.

## 2. Model a network, not a line

Today everything is a position along one route: signals, stops, conflicts, platforms, even the
traffic spawn. For many lines:
- **A track graph:** nodes at switches, crossings and the ends of tracks; edges with geometry,
  gradient, speed limits and clearance. A vehicle's position is `(edge, offset)`.
- **Lines as paths over the graph,** taken from the timetable data. Each run follows its path.
  Switches are set by route requests, as at a real interlocking.
- **One controller per junction,** not per tram signal:
  - its inputs: tram requests (by radio or loop), car detectors, pedestrian buttons;
  - its outputs: the tram signal aspects, car heads and pedestrian heads;
  - its phases and priorities as data.
  - Several lines sharing a junction then work naturally (REMOTE-CHANGES §16 lists that gap).
- **Route-relative views** (distance to the next signal, stop or crossing) are computed from the
  graph for each vehicle's path. The tram UI and autopilot keep their current simple interface.

## 3. Level of detail for the simulation, not just the graphics

Simulating a whole city at full detail won't be playable. Use three tiers with clean handoffs:

| tier | where | what runs |
|---|---|---|
| **Micro** | ~1 km around the player | Full tram physics, lane-level cars, walkers, signal phases (today's code) |
| **Meso** | the rest of the nearby network | Trams as block-section movers obeying signals and dwell times; cars as flows and queues per link |
| **Macro** | the rest of the city | The timetable plus a delay model; passengers as counts per stop |

- Vehicles and passengers change tier as the player moves, **keeping their state**: delay, load, run
  number, destination. A tram met at Palackého náměstí then really came from Modřany, 3 minutes late
  and full.
- A handoff must not teleport anything visible. Promote at the edge of the micro area, and fade
  where nothing can be promoted cleanly. The spawn ring round the tram's front (`traffic.focus`, #722; it was
  round the camera) is the first version of this.

## 4. Separate the simulation core from rendering

Where it stands: a run is built from a plain options object and stepped by one loop (`src/run.js`
`createRun`, `run.step`, #226), which the page and the benches share; the page steps it at a fixed
1/30 s with the rest carried over, and the traffic lives round the tram, not the camera (#722). The
game and the traffic still make their own meshes.

- **A fixed-step, deterministic core** with no Three.js inside it, and seeded random numbers
  everywhere (the benches depend on that; `Math.random` must not leak into the simulation).
- **Drawn between two steps:** the page steps 1/30 s and draws our tram, the camera, the cars, the other trams
  and the game's movers between the last two steps (`drawnS`, `src/between.js`, #722). The steps still read
  some poses off the meshes (`traffic._pathObstacles`: the other trams' cars), so a drawn pose is put back
  after the draw; once the core keeps its own state, the renderer blends two of its snapshots instead.
  The city's page steps 1/60 s and does the same by route position: our tram and the camera (`src/cityDrive.js`
  `drawnS`) and the timetable's trams (`src/cityTrams.js` `pose`) between the last two steps (#1267). Nothing the
  steps read is drawn there, so nothing is put back.
- **State in flat typed arrays** (structure of arrays) for the numerous things: cars, walkers,
  passengers. The WASM benchmark (PERF §9) showed data layout matters more than the language. WASM
  is worth it only for hot kernels later.
- **The city ride's step is behind a boundary** (`src/cityStep.js`, #37 stage 2): the page sends it commands
  (`src/cabCommands.js` has the driver's), it runs the fixed steps and returns events in their order. It names no page
  and no Three.js (`tools/test_city_step.py`), and its tape of commands replays a drive to the same state
  (`tools/test_city_replay.py`). The page still reads its objects to draw.
- **The core runs in a Web Worker;** the renderer reads a state snapshot each frame
  ([the design and its stages](decisions/2026-12-20-simulation-worker.md), #37). Then:
  - rendering and tile loading stop competing with the simulation;
  - the same core runs **in Node** for tests and CI;
  - replays and recorded bug scenes come almost for free (seed + inputs).
- **Systems with explicit interfaces:** TrackNetwork, Interlocking (junction controllers),
  Vehicles, RoadTraffic, Pedestrians, Passengers, Weather, Scoring. They talk through queries and
  events, not by reaching into each other: today `traffic.js` reads `game.signals`, `game.stops` and
  `game.tram` directly, and `game.js` reads `traffic.carsCrossing`.

## 5. A streaming world

- **500 m tiles** loaded ahead of the vehicle and unloaded behind it. Sizes are in PERF §6: ~0.1–0.2
  MB each on average, ~1 MB in the centre, data that arrives GPU-ready.
- **A GPU memory budget** with mesh levels of detail (buildings and DTM at distance). This is the
  real answer to "what if GPU memory runs out". REMOTE-CHANGES §14 covers the lost-context
  handling meanwhile.
- **Startup in seconds:** ~12–16 tiles around the start.

## 6. Other modes of transport

- **Buses and trolleybuses:** vehicles on the lane graph with stops and timetables. The car logic,
  lights and giving way already exist.
- **Metro and trains:** mostly the meso and macro tiers. Little geometry underground, but their
  stations matter as entrances, passenger sources and transfers.
- **One passenger model across all modes:**
  - demand from the timetable and land use (building classes are already in the data);
  - origin–destination counts, transfers, crowding.
  - A crowd at a stop is then consistent: people waiting for line 17 differ from those for line 3.

## 7. Realism per unit of effort

Ranked by impact versus cost:
1. **Sound:** `src/audio.js` synthesises the tram (motor, rolling, rail joints, flange squeal, bell,
   doors), but it is very simplified and does not sound like a real T3 (maintainer, 2026-10-24).
   - **The tram itself:** move from pure synthesis to recorded or sampled sources layered by speed and
     load: the traction motor and its accelerator and resistor-stepping steps, gear whine, the
     motor-generator and its fans (the T3 has no compressor), the brakes, door mechanisms, bogie noise over switches and joints, and the
     flange squeal in curves.
     - Pitch and blend layers by speed and current.
     - Model the space: in the cab vs outside, tunnels, under bridges, open streets.
     - Licensing matters: own recordings of a T3 (the cab, standing at stops, passing) are worth
       planning.
   - **The city around it:** passing cars and their horns, crossing ticks, crowds at stops, rain and
     wind, the other trams.
   - The sound system should read the same simulation state the renderer does (§4), so it works with
     the Worker split.
2. **Light:** time of day and the lighting that comes with it.
3. **Dispatcher-driven operations:** delays, short turns, diversions, disruptions on the network.
4. **Coherent traffic and pedestrians around junctions:** mostly done now; walkers crossing the
   tracks with push buttons come once junction controllers exist.
5. **Cab procedures, weather and adhesion:** already started.

## 8. A possible order

1. **Hygiene:**
   - a remote for git (§9);
   - the shared geo module;
   - the benches running in Node (they need a headless core, or Playwright first);
   - JSDoc types with `tsc --checkJs` in CI.
2. **Compiler and semantic model for line 17 only,** with the runtime consuming it. The runtime
   heuristics stay as logging fallbacks; the benches must stay green.
3. **Tiles and streaming.**
4. **Track graph,** several lines, controllers per junction.
5. **Simulation tiers and the Worker.**
6. **Buses,** then the city-wide passenger model and the other modes.

Each step keeps the game playable, and the benches show whether it still behaves.

## 9. Working from several computers and with several agents

This section proposed a private remote, Git LFS or a shared store for the data, a `tools/fetch_data.py`
and a `VERSION` file. What replaced them (2026-11-09):

- **Repository:** GitHub, `jnd-cz/prague-transport-sim`. Tasks are its issues, grouped by milestone
  ([ROADMAP.md](../ROADMAP.md)).
- **Data:** outside the code history, in a private data store.
  - `raw/` comes from pinned source snapshots and `data/` from published builds, both fetched by
    `tools/snapshot.py`.
  - `data/MANIFEST.json` is committed and names the build `main` uses.
  - A machine cache shares the files between checkouts.

  [DATA.md](../DATA.md) has the details.
- **Deployment:** `tools/autodeploy.py` deploys `main` after a merge, and `version.json` carries the
  commit ([DEVELOPING.md](../DEVELOPING.md)).
- **Branches and agents:** one issue, one branch, one worktree. PRs are squash-merged on the maintainer's word.
  `tools/board.py` shows who works where and which files clash. The hotspots are measured at each
  checkpoint's review (#291).
- **CI:** `.github/workflows/tests.yml` runs the tests that need no data, plus `ruff`. The headless
  checks run on the dev PC: the nightly baseline and the checkpoints. CI for them is #102, the type
  check #4.
- **Instructions for agents:** [AGENTS.md](../AGENTS.md), which `CLAUDE.md` includes.

## 10. Ground truth: an annotation editor that scores the rules

**Goal:** a world rebuilt from current open data by general rules, with as little hand editing as
possible. The editor therefore records **ground truth that the rules are scored against**, not edits
to the world. Hand work then improves every stop in the city, not the one that was looked at. (Until
now the truth came as screenshots painted over on a phone, e.g. Palackého náměstí, REMOTE-CHANGES §18.)

### 10.1 Three kinds of annotation

| kind | records | the build |
|---|---|---|
| `truth` | where a real thing is (a stop post, a signalled track crossing, a car stop line, …) | matches it with what the rules made: position error, missed, extra |
| `verdict` | a judgement on one built feature ("road-only crossing", "stop line right") | counts it as correct or wrong for that rule |
| `override` | "use this, whatever the rules say" | applies it, **only as a last resort**, and flags it as stale when the source data under it changes |

- **Reviewed areas:** polygons where the annotations are complete. Built features inside them with
  no truth are false positives, so precision is meaningful.
- **Fix the source where the source is wrong:** many failures are OSM gaps (crossings without a tag,
  missing stop lines and stop positions). Correcting OSM itself, following its rules, improves every
  future rebuild. The editor shows "looks like an OSM data issue" next to such a failure.

### 10.2 The editor

- **A static page in the repository** (`tools/annotate/index.html`, no build step) that works on a
  phone.
- **Base layer:** the orthophoto the project already uses, with its capture date always visible. A map
  library from a CDN (MapLibre GL or Leaflet).
- **Overlays, each toggleable:** OSM (from the build's cached raw data), the **compiled world** (§10.4),
  the annotations, and the validation flags (`osm_validate.py`, the build report).
- **A to-do queue:** "next flagged item" jumps to the next suspicious spot (a crossing inside a
  platform, a stop far from OSM, a signal kept short of its junction, a failed score). The user
  confirms, marks it wrong, or drags in the truth. Seconds per item.
- **A link to the game:** "open in game here" (`?line=17&debug&at=<s>`, F8 overlay) for what an
  orthophoto cannot show: heights, and what the driver sees.
- **Storage:** `annotations/lineN.geojson` in the repository (or per area once the network grows),
  reviewed in git like code. The editor saves through a download or upload until there is a small
  write endpoint.

### 10.3 Workflow

1. Build → **score** against the annotations → flag what is suspicious.
2. Work the queue in the editor: mostly verdicts, some truth points.
3. Change a rule → rebuild → compare the scores. Scores must not drop, and the benches keep behaviour
   safe.
4. Correct OSM where it is wrong; the next rebuild picks it up.
5. Overrides only for what no rule or source can get right; they expire with the source.

**Start:** ~20 hand-checked stops and junctions on line 17 (Palackého nám., Kublov, Hodkovičky,
Staroměstská, Čechův most, Přístaviště, Kobylisy, the four platform crossings of REMOTE-CHANGES §18,
…) as a reviewed area. That is enough to measure the current rules and pick the first one to improve.

**Lead to check:** whether IPR Praha or TSK publish open data on traffic signal installations or road
markings. That would cover the biggest gaps (tram signals, stop lines, zebras) from an authoritative
source.

### 10.4 Formats (shared by the build, the game's export and the editor)

Both are **GeoJSON FeatureCollections in WGS84** (RFC 7946: `[lon, lat]`), so the orthophoto, OSM, the
built world and the annotations line up without any game-specific conversion. The build converts with
the shared geo module (handoff §1.1): `y = (lat − lat0)·110574`, `x = (lon − lon0)·111320·cos(lat0)`.

**Feature types** (one vocabulary for both files):

| `type` | geometry | main properties |
|---|---|---|
| `tram_stop_point` | Point (on our track) | `stop` (name), `s` |
| `stop_post` | Point | `stop` |
| `platform` | Polygon, or LineString for an edge | `stop`, `side` (`left`/`right` of travel), `surveyed` |
| `shelter` | Point | `stop` |
| `tram_signal` | Point (the head) | `stopAt` (the route position the tram stops for it), `mount` (`kerb`/`span`/`platform_head`) |
| `tram_signal_stop` | LineString across the track | `signal` (id) |
| `track_crossing` | LineString, or Point where it crosses | `signalled` (bool), `kind` (`road`/`foot`) |
| `road_crossing` | LineString | `signalled`, `zebra` (bool), `fromPlatform` (bool) |
| `car_stop_line` | LineString across the lane | `heading` (degrees), `junction` (id), `source` (`osm`/`edge`/`short`) |
| `car_signal_head` | Point | `heading`, `junction` |
| `pedestrian_signal_head` | Point | `heading`, `crossing` (id) |
| `conflict` | Point (near edge, on the route) | `car` (bool) |
| `reviewed_area` | Polygon | annotations only |

**Common properties:**
- `id`: stable across rebuilds, so verdicts keep pointing at the right thing. It comes from the
  source where there is one (`track_crossing:osm:node/123`, `stop_post:pid:U388Z2P`), else from the
  rule and its input (`tram_signal:17:sig@12343`). As a last resort a spatial key: type + coordinates
  rounded to 2 m.
- `line`, `s` (route position, informative), `rule` (which rule made it, e.g. `platformEnd`,
  `junctionEdge`, `osmNode`), `build` (data and tool version).

**Compiled world** (`data/lineN.built.geojson`, written by the build; the game can export the same
from what it decided at run time, `window.exportBuiltGeoJSON()`, see `src/debugOverlay.js`):

```json
{ "type": "FeatureCollection",
  "properties": { "line": "17", "build": "2026-10-24 remote", "origin": [50.0655, 14.4273] },
  "features": [
    { "type": "Feature", "geometry": { "type": "Point", "coordinates": [14.41365, 50.07402] },
      "properties": { "id": "tram_stop_point:17:Palackého náměstí", "type": "tram_stop_point",
                      "stop": "Palackého náměstí", "s": 12360.5, "rule": "platformEnd" } } ] }
```

**Annotations** (`annotations/lineN.geojson`):

```json
{ "type": "FeatureCollection",
  "properties": { "line": "17", "imagery": { "source": "<orthophoto name>", "date": "2023-06-04" } },
  "features": [
    { "type": "Feature", "geometry": { "type": "Point", "coordinates": [14.41368, 50.07405] },
      "properties": { "kind": "truth", "type": "stop_post", "stop": "Palackého náměstí",
                      "author": "jt", "date": "2026-10-24", "note": "red dot in the orthophoto" } },
    { "type": "Feature", "geometry": null,
      "properties": { "kind": "verdict", "target": "road_crossing:17:@12353", "value": "wrong_type",
                      "correct": "road_crossing", "note": "zebra from the island across the road only" } },
    { "type": "Feature", "geometry": { "type": "Point", "coordinates": [14.41371, 50.07409] },
      "properties": { "kind": "override", "type": "tram_signal", "mount": "platform_head",
                      "basis": { "osm": "sha1 of the OSM elements within 30 m", "imageryDate": "2023-06-04" },
                      "reason": "on its own pole at the island tip, street view" } },
    { "type": "Feature", "geometry": { "type": "Polygon", "coordinates": [[[14.4131, 50.0735], [14.4142, 50.0735], [14.4142, 50.0746], [14.4131, 50.0746], [14.4131, 50.0735]]] },
      "properties": { "kind": "truth", "type": "reviewed_area", "covers": ["stop_post", "tram_signal", "track_crossing", "road_crossing", "car_stop_line"] } } ] }
```

- **Verdict `value`:** `ok`, `wrong_position` (add a truth point), `wrong_type` (with `correct`),
  `should_not_exist`, `missing` (with a truth point).
- **Scoring** (printed by the build per type, kept over time to spot regressions): match truth and
  built features of one type within a tolerance (stop posts and points 3 m, signals 3 m, stop lines
  2 m, crossings 3 m); report recall, precision inside reviewed areas, and the median and 90th
  percentile position error. Verdicts count directly.

## 11. Bringing this remote session's work home
This copy has no git:
1. Make a branch `remote/2026-10-line17` from the commit this deployment was made from (or from
   `main` if unknown).
2. Copy the changed files over. `REMOTE-CHANGES.md` lists them per section:
   - `src/`, `index.html`;
   - `.claude/` tools and benches;
   - `data/line17.signals.json`;
   - the three docs.
3. Diff against the branch. Where the original project has moved on in the same files, merge by
   section using the change log.
4. Run the benches (handoff §4.2) and the lints (with `?keepgeo`); re-baseline `traffic_lint`.
5. Merge, then move `tools/osm_signals.py` into `tools/` (handoff §2.1).
