# The city's simulation in a Worker, the page drawing from its snapshots (#37)

Status:
- **Decided by the maintainer (#705, 2026-12-20):**
  - the simulation is to run apart from the drawing;
  - the Worker takes the whole stepped game, the player's tram included;
  - it keeps the 60 Hz step; a control reaching the tram up to a frame later is accepted;
  - #1364's trial stays parked: the page's own stepping moves, no second set of rules is written.
- **Proposed here (Claude, 2026-12-20), not yet built:** the boundary, the snapshot, the clock, the stages. Each
  stage below names what it must show before the next begins.

## Why

On the testers' machines the simulation is about half of a frame, and it runs on the thread that draws.

| Machine (Firefox, Medium, the city's reference) | Frames a second | Simulation, CPU s for a second of the game | The frame's other work |
|---|---:|---:|---:|
| N100, 1920 × 1080 (#705, 2026-12-18) | 10.4 | about 0.5 | about 40 ms |
| GTX 980 machine, 4 threads, 3581 × 2085 (#705, 2026-12-19) | 14.5 | 0.45 | about 25 ms timed, 14 ms untimed |

The steps are fixed, so a slow frame runs more of them and gets slower: with the simulation taking the share S of
a second, a frame takes its other work divided by (1 − S). Both machines have four hardware threads and the
simulation uses one of them together with the drawing. Apart from it, a frame costs its other work only, and the
simulation has a thread to itself: 0.5 s for a second of the game keeps real time there.

It does not reach 30 frames a second by itself: 40 ms is 25. The drawing's own time (#908, the mirror) and the
simulation's (#1438) are reduced beside it.

## What others do

- **A fixed step, drawn between two states.** The loop adds the frame's time to an accumulator, steps while a
  whole step is owed, and draws between the last two states by the rest
  ([Fiedler, Fix Your Timestep](https://gafferongames.com/post/fix_your_timestep/)). The page does this for our
  tram and the timetable's trams (`drawnS`, `between()`, `trams.pose`, `src/cityDrive.js`).
- **A game thread and a render thread.** Unreal's renderer runs in its own thread, a frame or two behind the game's.
  The game thread never touches a render object after handing it over: it sends commands through a queue, and the
  renderer keeps its own copies of what it draws
  ([Epic, Threaded rendering](https://dev.epicgames.com/documentation/en-us/unreal-engine/threaded-rendering-in-unreal-engine)).
- **Drawing a little in the past, from buffered snapshots.** Network games keep the last few snapshots and draw
  between two of them instead of the newest as it arrives, and may skip one that is late
  ([Fiedler, Snapshot Interpolation](https://gafferongames.com/post/snapshot_interpolation)). Two threads are the
  same problem with a perfect network.
- **In a browser, the state crosses by message or by shared memory.**
  - An `ArrayBuffer` passed as a transferable moves without a copy
    ([Chrome, Transferable objects](https://developer.chrome.com/blog/transferable-objects-lightning-fast?hl=en)).
  - A `SharedArrayBuffer` needs the page cross-origin isolated: the server sends
    `Cross-Origin-Opener-Policy: same-origin` and `Cross-Origin-Embedder-Policy: require-corp`, and every
    resource of another origin must opt in ([web.dev, COOP and COEP](https://web.dev/articles/coop-coep)).
- **Or the drawing moves instead** (`OffscreenCanvas`): three.js draws in a worker, which sees no HTML element and
  receives no mouse or key event, so the page forwards them
  ([three.js manual](https://threejs.org/manual/en/offscreencanvas)).
- **Timers in a hidden tab** are slowed in Chrome, which set out to slow dedicated workers' too
  ([Chrome 88](https://developer.chrome.com/blog/timer-throttling-in-chrome-88.md.txt),
  [blink-dev, background dedicated workers](https://groups.google.com/a/chromium.org/d/topic/blink-dev/8xpEA-iNHwg)).
  What each browser does to a worker's timers today is not settled here: a hidden game must pause by its own rule.
- **Rates.** Traffic simulators decide far less often than 60 Hz (SUMO, Vissim, CARLA: #1438 has the figures).

## Where the city's page stands (main a5da09ce)

- **Free of three.js and of the page already:** `src/game.js`, `src/traffic.js`, `src/tram.js`, `src/electric.js`,
  `src/tr37.js`, `src/autopilot.js`, `src/junction.js`, `src/cityJunctions.js`, `src/trackGraph.js`,
  `src/graphRoute.js`, `src/trackPlace.js`, `src/cityRuns.js`, `src/waits.js`, `src/stopRules.js`. #1364 ran
  `Tram`, `Junction`, `CityJunctions`, `TrackGraph`, `GraphRoute` and the timetable pack's reader in Node unchanged.
- **The step is a closure of the page.** `stepOnce` lives inside `rideCity` (`src/cityDrive.js`, 1,454 lines) beside
  the desk, the sound and the menu. It reads the keys (`controls.hold`), writes messages as translated text
  (`game.msg(t(…))`), keeps the ride in `localStorage` (`S.keep`) and times its parts for the page's report.
- **The timetable's trams are driven and drawn by one class.** `src/cityTrams.js` imports `src/models.js`; each
  near tram holds its model.
- **The drawing reads the simulation's objects.** `TrafficView.sync` walks `traffic.cars`; `cars.sync` and
  `people.sync` take `traffic.view`; `hud.update(game)` and `audio.update(tram, …)` read the game and the tram;
  the heads ask `junctions.face(head, game)` each frame.
- **The traffic reads the ground the page holds.** The tiles' heights under each car and walker come from the
  tiles the renderer loaded (`cityGround`, `src/cityTraffic.js`); the lookup is a fifth of the traffic's time
  (#1438, 2026-12-20). The lanes have their own heights from the tiles' network layer.
- **The tools read the game in the page.** 112 files of `tools/` read `window.game`, `window.ride` or
  `window.traffic` in one call, without waiting.
- **The page already starts module workers** (`src/groundFile.js`, `src/runCards.js`, `src/dayRoutes.js`) and
  loads three.js from a CDN under a `Content-Security-Policy` in `index.html`.

## The design

### One core, two hosts

The core is everything a step changes: the game and our tram, the autopilot, the junctions, the timetable's trams,
the cars and walkers, the stop crowds' counts, the clock. It imports no three.js and touches no `document`,
`window`, `localStorage` or wall clock. A host calls it.

| Host | Where the core runs | Who uses it |
|---|---|---|
| Inline | the page's thread | the tools and checks, which read the game's objects at once; a browser that fails to start the Worker |
| Worker | a module worker | players |

Both hosts step the same code with the same seed and the same commands at the same ticks, so a run is the same in
both. That is tested (below), and it is why the 112 tools need no change: they keep the inline host.

### What crosses the boundary

- **Commands, in.** A control's change (the controller's step, the bell, the doors, a switch asked for, the
  autopilot on or off), pause, the clock's pace, a wait skipped. Each is applied at the next tick and recorded with
  that tick. The record replays a ride.
- **Snapshots, out.** What is drawn, as numbers in typed arrays, one buffer for a step:
  - our tram: its place along the route, speed, acceleration, and the values the desk and the sound read;
  - each near timetable tram: its cars' poses, doors, lamps, line and run;
  - each car and walker: slot, kind, pose, lamps, fade, and **the tick its pose holds for**;
  - the heads' aspects that changed.

  A snapshot may be dropped or drawn late. The buffers go back to the core to be filled again.
- **Events, out, in order, none dropped.** A message to show (its key and values, not its text), a sound, a score
  or log entry, a stop served, the record to keep, a part's time for the report.
- **Queries, rare.** F8's inspection and a note's facts ask and wait for an answer.

The ride is kept by the page on a `keep` event: the core holds no storage. Text is the page's too, in the end:
`src/game.js` writes 32 messages through `src/i18n.js`, which reads `navigator`, `localStorage` and `document`
where it loads. Stage 2 either sends each message's key and values, or gives the core the language at its start
and leaves the keys for later, whichever is the smaller change.

### Messages, not shared memory

At Medium a snapshot is about 100 cars, 500 walkers and 30 trams: some 10 kB. As a transferred buffer it crosses
without a copy. Shared memory would need the host's server to send two headers on every page and the CDN's
three.js to opt in; the pages set their policy in a `meta` tag today, which cannot carry those headers. It stays
an optimisation for later, behind the same snapshot.

Measured on the dev PC (stage 1, below): under 2 ms a second for the page. The N100 is still to run it.

### The clock

The Worker steps by its own clock: on each wake of a short timer it adds the time passed and steps while a step is
owed, as the page does now. At most a set number of steps a wake: a machine too slow for real time plays slower,
as now, and never spirals.

The page draws one step in the past. It keeps the last three snapshots and draws each thing between the two
poses that bracket the drawn time. If the next snapshot is late it holds the last pose for one step, then carries
on from it by its speed.

The page tells the Worker to pause when the tab is hidden, the menu opens or the player pauses. A check stepping
by hand and the wait's skip are commands ("step n", "pace 20"), never timers.

A control is sent when its event fires, not at the next frame. It is applied at the next tick (within 17 ms) and
seen one drawn step later.

### Each thing drawn between its own steps

A far car or walker steps less often than our tram (#1438). Its snapshot entry carries the tick of its pose, and
the page keeps each thing's last two poses with their ticks. So the drawing does not care how often a thing
steps, and #1438's tiers need no second mechanism.

### What moves where

| Today | Becomes |
|---|---|
| `stepOnce` and the ride's state in `rideCity` | the core's step, with the commands and events above |
| `src/cityTrams.js` | the trams' driving in the core; their models, poses and detail in a view |
| `TrafficView`, `cars.sync`, `people.sync` reading `traffic` | views reading the snapshot |
| `hud.update(game)`, `audio.update(tram)` | reading a plain object filled from the snapshot, with the field names they read today |
| heads asking `junctions.face` each frame | aspects in the snapshot when they change |
| the traffic's tile feed and the lanes' heights | loaded by the core (a worker can fetch) |
| the tiles' ground under each wheel | out of the step: the rules read the path's stored profile; the view sits what is near on the drawn surface (below) |

### Heights: the path's profile for the rules, the drawn surface for what is near

Decided with the maintainer (2026-12-20; #1370 has the build's side):

- **The rules read a path's own stored profile**, never the ground's triangles: the lane's or footway's height and
  cross slope from the tiles' network layer (`src/roadHeights.js`), the track's from the graph. A gradient is the
  profile's slope (our tram's is the track's already; cars and walkers use none today, a driven bus would). Over and
  under is the path's level, not a difference of two heights.
- **The view sits what is near the camera on the drawn surface**, each wheel at its own point later. Far away the
  profile's height is drawn as it is.
- **The two are to agree at aligned points** (#1370): today the profile has a station every 3 m on the road edge's
  line and the mesh 5 m faces, both from the same built ground.
- **So the core loads no ground mesh**, in either host, and a run no longer depends on which tiles are held (#1308's
  check found one seed's runs parting by that).

Stage 2 lists every place the step reads the ground today (`ground.surface`: paths through junctions, bridges and
tunnels, points past 15 m from a road's line, the walks' heights, the lights' poles) and gives each a profile or
moves it to the view.

Free steering (a vehicle with a place and a heading, for a driven road vehicle and for going round what a lane's
strip cannot pass) comes after stage 3, near the player only, on a built surface of cells (#1036, #1370).

## Not chosen

- **The drawing in a worker (`OffscreenCanvas`).** The desk, the mirror's element and the menu are HTML and stay
  on the page, every event would be forwarded, and the simulation would still share a thread with them. It gives
  no core for Node and no replay.
- **Two workers, traffic apart from the trams.** They read each other every step; apart, a run would depend on
  which message came first.
- **The player on the page and the rest in the Worker.** Our tram, the cars before it and the signals decide
  together within a step.
- **Shared memory from the start, or WebAssembly.** Neither is needed for 10 kB a step; both can come behind the
  same boundary.
- **#1364's core.** It decides again what the page decides (the review on #1364).

## Stages

Each is a PR that can merge alone and be measured alone.

1. **Measure and list** (no behaviour change; done on the dev PC, below).
   - A bench page: 60 snapshots a second of the Medium size through a worker and back, on the dev PC and a weak
     machine.
   - The list of every field the desk, the sound, the views and the heads read from `game`, `tram`, `traffic` and
     the trams, made by a tool, kept as the snapshot's first draft.
2. **The core behind its boundary, inline.** `stepOnce` and the ride's state move out of `rideCity`; commands in,
   events out; the views still read the core's objects.
   - Every seeded comparison equal to main on the five routes; the full browser matrix.
   - A check that no core module imports three.js or names `document`, `window` or `localStorage`.
   - Step work for a simulated second within 2 % of main's.
3. **The views draw from snapshots, still inline.** `src/cityTrams.js` split; cars, walkers, trams, desk, sound
   and heads read the snapshot; each thing drawn between its own steps. In two PRs (the maintainer, 2026-12-22):
   first `src/cityTrams.js` and `src/cityTraffic.js` split into a driving and a drawing half, then the snapshot's
   layout.
   - Pictures equal to main's at the reference places while every thing steps at 60 Hz.
   - A far thing moves on every drawn frame (#1438's point).
   - A check that no view module reads a core object.
4. **The Worker host, behind `?sim=worker`.**
   - The same seed and command record give the same state hash each second in both hosts, on two routes.
   - The N100 and the GTX 980 machine: frames a second, the game's pace, the longest frame, both hosts back to back.
   - A worker that fails to start falls back to the inline host and says so in F8.
5. **The default for players** once stage 4's device runs show it better; `?sim=inline` stays, and the tools keep it.
6. **Later, each with its own issue:** the core in Node for the checks; shared memory; a replay from a command
   record as a bug report's attachment.

## Stage 1, measured (2026-12-20, the dev PC)

**Snapshots by message** (`tools/bench/sim_messages.py`: a worker stepping at 60 Hz by its own clock and posting a
buffer a step; Chromium and Firefox, 8 s a run, 16 runs):

| | Chromium | Firefox |
|---|---|---|
| Snapshots a second arrived, 10 and 40 kB, moved or copied | 60.0 | 59.9 to 60.0 |
| The page's handler, a snapshot | 4 to 28 µs | 0 to 27 µs (its clock shows 1 ms steps) |
| The same, a second | 0.2 to 1.7 ms | at most 1.6 ms |
| Post to handler, the page idle | 0.04 to 0.14 ms | under its clock's 1 ms |
| With 40 ms of work a frame: snapshots a frame, the mean and the most | 2.4, 3 | 2.4, 3 |
| The same: the newest snapshot's age at a frame's start, mean and 99th percentile | 8.6 ms, 19 ms | 9 ms, 19 ms |
| The worker's wakes (4 ms asked): 99th percentile, the longest | 5.2 ms, 6.1 ms | 6 ms, 25 ms |
| Steps in one wake at most; steps dropped | 2; none | 2; none |

- **By message is enough.** 60 snapshots a second cost the page under 2 ms a second. Moved and copied cost the same
  at these sizes; moved stays the choice because it makes no garbage.
- **Drawing one step in the past is not always enough.** Behind a 40 ms frame the newest snapshot is up to 19 ms
  old, more than a step. Stage 3 compares two ways: drawing two steps in the past, or drawing the present from
  the newest pose carried on by its speed (at 3 m/s² over 20 ms that is 0.6 mm off).
- **The worker's timer holds 60 Hz** in both browsers here, with a wake of up to 25 ms in Firefox taken up by two
  steps.
- **Not measured:** a weak machine, and the page's thread throttled. The bench takes `--throttle`; the N100 needs
  the bench served to it.

**What the page reads** (`tools/core_fields.py`, a floor: only reads through the usual names are seen). 27
page-side modules of the city's page read 205 properties of `game`, `tram`, `eq`, `traffic`, `ride` and
`junctions`: 150 read, 49 called, 6 written.

- **The six written are the first commands:** `tram.eq.lever`, `tram.eq.mode`, `eq.direction` and `game.autopilot`
  (`src/input.js`), `game.paused` (`src/input.js`, `src/hud.js`, `src/perfTest.js`), and `eq.onLineContactor`, a
  callback the sound sets (`src/audio.js`), which becomes an event.
- **The 49 called** are stage 2's to sort: a value computed on request goes into the snapshot or becomes a query.
- `game` has 83 of the properties and `tram` with its equipment 82: the desk's and the sound's block of the
  snapshot is some 150 numbers, far under the cars' and walkers'.

## Stage 2, built (2026-12-22)

`src/cityStep.js` (`CityStep`) owns a city ride's step and its state; `src/cityDrive.js` makes the ride's parts, sends
commands and draws. The order inside a step is the old one.

- **Commands** are plain values with a name. The driver's are the methods of `src/cabCommands.js` (shared with the line
  game, which applies them at once); the page's others are in `src/cityStep.js` `COMMANDS`: pause, autopilot, switch
  thrown, wait skipped, a choice on a card, back on the rails, the traffic's level, and what the page alone knows (a
  screen is up). A test's ride keeps each with the step it came before (`tape`, at most 50,000 entries); a player's
  keeps none.
- **The inline host applies a command as it is sent**, between two steps. A step never sees the difference, and the
  tools that press a key and read the game in one call keep working. The Worker host cannot offer that: such a tool
  stays inline.
- **Events** keep their order: sounds, announcements, the line contactor's edges, messages, the record to keep, the
  cards and the end screen, the route made again, a look for what stands round the tram. The page hears them after the
  frame's steps. The distance to the next stop, said to the announcements at every step, is no event but one record used
  again (`stopAhead`): a field of the snapshot later.
- **For the Worker, what the page compares with the core's own state:** `tell` in `src/cityDrive.js` sends `busy` and
  `offered` only where they differ from what the core holds, and the core sets both itself. A page-side copy of what was
  last sent has to follow the `end`, `offer` and `offerOver` events, or "Ride on" after the run's end is never sent and
  the ride's later end never shown. The cab's held keys outlive a ride and are on no tape, a card's choice (`way`) names
  its place in the list but not the offer, and `trip` and `end` carry the game's own log and penalties: each needs its
  own value before the two sides are apart (the review of PR #1479, 2026-12-24).
- **Messages carry their text**, made in the core by `t()`: the smaller change. Keys and values wait for stage 4, when
  the Worker needs the language anyway (the maintainer, 2026-12-22). `src/i18n.js` and `src/random.js`
  still read the page where they load or are asked for a seed: the two exceptions `tools/test_city_step.py` names.
- **Not in the core yet:** the ride's making (files read, parts built) stays in `rideCity`. The timetable's trams and
  the traffic's city adapter are stepped by the core but still import drawing modules (stage 3 splits them).
- **The switches outlive a ride:** they lie on the page's track graph, so a ride begins on what the last one left, and a
  seed's drive depends on the ride before it on its page (#733, 2026-12-22). The Worker's core takes its switches with
  the ride's start, or a tape does not replay there. Until then equality is judged on fresh pages (`--batch 1`).
- **The ground the step reads today**, unchanged and left for stage 3, where the views take over the drawn heights:

  | Read, on the city's page | Where | What it is to take instead |
  |---|---|---|
  | a road where its edge's layer has no height: past the edge's ends, no tile held | `src/traffic.js` `road.hf` | the edge's own profile, held at its ends |
  | a bridge or tunnel with no layer height | `ground.way`, `src/cityTraffic.js` `spans` | the level's stored heights |
  | the rock over a tunnel's mouth, by the road and the walk beside it | `portals`, `_walkHeight` | the profile at the mouth |
  | every walk's height, and what a walker stands on | `_walkHeight`, `walk.hf` | the footways layer's stations (`src/footways.js` reads them, for `under` only) |
  | a car with no road under it | `_poseCar` | the last road's profile |
  | the cars' and walkers' light poles | `head.h`, `later` | the view, as nothing decides by them |
  | two levels told apart (over or under) by a difference of heights | `LEVEL_APART` in `src/traffic.js` | the path's level |

  Our tram, the timetable's trams and the stops read the graph's stored heights only.

## With #1438

- **Its first half needs no drawing change:** every car and walker still *moves* each tick, which is cheap, and
  only *decides* less often, spread over the ticks. It touches `src/traffic.js` and `src/cityTrams.js` and can go
  on beside stages 1 and 2, which touch `src/cityDrive.js`.
- **Its second half** (far things moving less often, drawn between their steps) is stage 3's drawing. It waits for
  stage 3 or is done as part of it, once.

## Open

- The stop crowds (`src/people.js`, `src/runCrowd.js`): which part is counts for the core and which is models.
- The performance report's parts when the simulation's time is no longer inside the frame.
- How much of the track graph and the timetable both threads need, and what that costs in memory.
