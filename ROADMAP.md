# Roadmap

The work is tracked in [GitHub issues](https://github.com/jnd-cz/prague-transport-sim/issues), one
milestone per architecture step ([docs/architecture.md](docs/architecture.md) §8). This file only says
what each milestone is for; the issues hold the tasks.

| Milestone | Goal |
|---|---|
| **M1 Hygiene** | Agent rules (AGENTS.md), headless benches (Python + Playwright), one coordinate module for every tool, seeded randomness, going public cleanly (licences, store details private). |
| **W1–W4** | The static world, one layer at a time (below); M2 "World compiler, line 17" is closed into them (2026-11-05). |
| **M3 Tiles and streaming** | One tram world built per tile and streamed around the player within a memory budget. |
| **M4 Track graph, several lines** | Vehicles on the track graph, one controller per junction, both directions drivable, line ends and depots. |
| **M5 Simulation tiers and Worker** | A deterministic fixed-step core without Three.js in a Worker; meso / macro tiers. |
| **M6 Buses and passengers** | Buses and trolleybuses on the lane graph; one passenger model. |
| **Backlog** | Realism and content not tied to a step: signals and traffic detail, sound, lighting, weather, assets, sources to obtain. |

## World checkpoints

The maintainer's plan of 2026-11-05: the static world is built bottom-up, one layer at a time on all five
lines, and each layer ends at a **checkpoint**: one run of every check on every line, a PR that explains
what moved, and a tag on main (`W1` …). Within a layer one branch rebuilds and publishes (the `rebuild`
label, AGENTS.md). The simulation lane waited for W2. GitHub's blocked-by links hold the order between
the issues.

| Checkpoint | The layer | Issues |
|---|---|---|
| **W1 Track network** | DI's chain graph as the network, the routes map-matched over it, all five lines | [milestone W1](https://github.com/jnd-cz/prague-transport-sim/milestone/8) |
| **W2 On the track** | the top-of-rail profile on all lines, the stop signs, the speed limits, placement rules and validation in the build; one rebuild at the end | [milestone W2](https://github.com/jnd-cz/prague-transport-sim/milestone/9) |
| **W3 The ground** | one ground surface built offline: survey, track beds, building plots and terrain; before it, the OSM2World study (#15) | [milestone W3](https://github.com/jnd-cz/prague-transport-sim/milestone/10) |
| **W4 Structures and scenery** | passages, bridge decks, railway tracks; the feature layer, buildings, street furniture, power data | [milestone W4](https://github.com/jnd-cz/prague-transport-sim/milestone/11) |

**W1 is done** (2026-11-06, #341): every check on every line is stored as checkpoint W1, measured on commit a3b4652, the tag `W1`.

**W2 is done** (2026-11-09, #414): every check on every line is stored as checkpoint W2, measured on commit d2c105c, the tag `W2`. The simulation lane resumes from it.

**W3 is done** (2026-11-19, [#731](https://github.com/jnd-cz/prague-transport-sim/issues/731)). The store holds the five-line checkpoint for the offline ground. The tag `W3` names the measured commit, `0a0a3b0`.

## Beta: five gates

The beta is the version a casual player can open and enjoy: driving within a few minutes without reading
anything, smoothly, in a city that does not look broken. It follows the closed alpha for a few public-transport
enthusiasts. The maintainer set the gates on 2026-12-20 and keeps them at five;
[#1461](https://github.com/jnd-cz/prague-transport-sim/issues/1461) lists the issues of each.

| Gate | Done when |
|---|---|
| **1 Plays smoothly** | 30 fps at Low traffic on the N100 and on the maintainer's phone, by the city's reference test ([#1438](https://github.com/jnd-cz/prague-transport-sim/issues/1438), [#37](https://github.com/jnd-cz/prague-transport-sim/issues/37), [#705](https://github.com/jnd-cz/prague-transport-sim/issues/705)) |
| **2 The first ten minutes** | a first-timer is moving without opening Help, in Czech and English ([#1450](https://github.com/jnd-cz/prague-transport-sim/issues/1450)) |
| **3 One game** | the city's page does everything the line game does and the line game is gone: the steps and the parity list below |
| **4 No immersion-breakers on the shown routes** | the first drive's and the sightseeing ride's routes reviewed clean, most of it and not everything perfect: signals in their places, no poles on the track or the road, junction controllers with believable cycles and one per junction area, walkers who keep the rules, bridges without holes, cars at their road's height |
| **5 Safe to update while people play** | a deploy never shows a player a broken or mixed game ([#1459](https://github.com/jnd-cz/prague-transport-sim/issues/1459), [#339](https://github.com/jnd-cz/prague-transport-sim/issues/339)) |

Not gates: buses and trolleybuses (M6), the breadth of W4's scenery, more vehicle types, publicity. Outside
contributions are expected for 3D models only.

The order: gate 1 first, as the longest and the least certain; gate 2 beside it (the menu and the HUD, not the
simulation); gate 3 by the steps below; gate 4's world fixes in one batch rebuild after the bridges; gate 5's
lasting part before the beta, not now. An issue that serves a gate carries the label `beta`, any other
`after-beta` (taken when it unblocks a gate or a lane is free). The findings lists are sorted into the two once a
week, and each alpha is followed by a stretch of fixes only.

Beside the gates and holding no release (maintainer, 2027-01-01): the driver's book of rides
([#1675](https://github.com/jnd-cz/prague-transport-sim/issues/1675), the first step of
[#1668](https://github.com/jnd-cz/prague-transport-sim/issues/1668)), and the game's own name, address and website with
a small server for players' rides, by tiers
([#1674](https://github.com/jnd-cz/prague-transport-sim/issues/1674): the address and the basic server features ready
by the beta as far as they get).

## The order now: to the city's files alone

The order of work since batch N (maintainer, 2026-12-08; [#1147](https://github.com/jnd-cz/prague-transport-sim/issues/1147) holds it with its numbers and the issue of each step). The game is to run on the city's files alone: no line file is added to the ones built today, and those go as soon as nothing reads them.

The focus (maintainer, 2026-12-18), beside the fixes of the current release: the separate lines gone (steps 1 and 2), the rest of the line game's functions on the city's page (step 3 and the parity list below), then one game (step 4).

1. **What the page builds at each start, into the build.** The line game draws its world from the city's tiles, layer by layer ([#1145](https://github.com/jnd-cz/prague-transport-sim/issues/1145)), and what stands on a bridge stands on its deck, not on the ground under it as the tiles' records have it ([#1174](https://github.com/jnd-cz/prague-transport-sim/issues/1174)); what has no tile layer yet gets one (the overhead line's spans, [#1059](https://github.com/jnd-cz/prague-transport-sim/issues/1059); supports, portals, road ribbons, [#720](https://github.com/jnd-cz/prague-transport-sim/issues/720)); what the page decides along its route is written per edge and direction ([#1055](https://github.com/jnd-cz/prague-transport-sim/issues/1055) lists each with its issue). The timetable's runs stay on the page ([#985](https://github.com/jnd-cz/prague-transport-sim/issues/985)).
2. **What a line file holds, from the city's files.** The track and its lists from the city, the menu with every route of the feed ([#715](https://github.com/jnd-cz/prague-transport-sim/issues/715) stage D step 8); the placement record as the one layer of where everything stands ([#1150](https://github.com/jnd-cz/prague-transport-sim/issues/1150)'s record, written by [#1178](https://github.com/jnd-cz/prague-transport-sim/issues/1178), its facts, ids, overlays and editor by [#1179](https://github.com/jnd-cz/prague-transport-sim/issues/1179)-[#1182](https://github.com/jnd-cz/prague-transport-sim/issues/1182); [#1057](https://github.com/jnd-cz/prague-transport-sim/issues/1057), [#1058](https://github.com/jnd-cz/prague-transport-sim/issues/1058), [#1035](https://github.com/jnd-cz/prague-transport-sim/issues/1035), [#973](https://github.com/jnd-cz/prague-transport-sim/issues/973)); `data/index.json` ([#716](https://github.com/jnd-cz/prague-transport-sim/issues/716)); the build without its per-line steps; what only a line's files still give the F8 overlay, which the city's page
   draws from the city's files ([#1166](https://github.com/jnd-cz/prague-transport-sim/issues/1166)): the lowered
   kerbs of the survey's kerb report (into the tile's markers) and OSM's stop-line nodes (into the placement record);
   last the road, lane and footway network ([#1140](https://github.com/jnd-cz/prague-transport-sim/issues/1140), [its design](docs/decisions/2026-12-10-city-traffic.md)): the carriageway's division for the city ([#556](https://github.com/jnd-cz/prague-transport-sim/issues/556)), the city's lanes ([#1188](https://github.com/jnd-cz/prague-transport-sim/issues/1188)), the tiles' network layer ([#1189](https://github.com/jnd-cz/prague-transport-sim/issues/1189)), then the traffic and the walkers on them ([#1190](https://github.com/jnd-cz/prague-transport-sim/issues/1190)-[#1193](https://github.com/jnd-cz/prague-transport-sim/issues/1193)) and the line's network retired ([#1194](https://github.com/jnd-cz/prague-transport-sim/issues/1194)).
3. **The game's rules on a route over the graph**, last or beside 1 and 2 when a lane is free (they need no build step): the free ride in the menu with a start and an end stop ([#1146](https://github.com/jnd-cz/prague-transport-sim/issues/1146)); stops, the trip's times, signals, scoring and the autopilot on a graph route ([#32](https://github.com/jnd-cz/prague-transport-sim/issues/32), [#34](https://github.com/jnd-cz/prague-transport-sim/issues/34), [#722](https://github.com/jnd-cz/prague-transport-sim/issues/722)); the autopilot driving the free ride to its end stop, the line game's autopilot moved from the line files to the city's (#1146's step 4, maintainer 2026-12-08); cars, buses and walkers on the city's graphs, then passengers.
4. **One game** (maintainer, 2026-12-18): once the city's page does everything the line game does, it is the only way to play. The line game's code and its menu entries go, and with them every word that tells the two apart, such as the timetable menu's note on which page runs a trip ([#1413](https://github.com/jnd-cz/prague-transport-sim/issues/1413)). [One game](docs/one-game.md) lists what goes, the gaps this list does not hold, and the order.

**City mode parity: what the line game does that the city's page does not yet.** The line game retires once the city's page does everything it does; the gaps were read on 2026-12-14, the user's check (the pack 1188-alpha7-pack, acc3ef46). The checks come first, since the line game cannot go before its checks run on the city's page:

- **The checks:** `tools/headless.py` driving the city's page, with replay, the street bot and the city's reference test ([#1308](https://github.com/jnd-cz/prague-transport-sim/issues/1308)).
- **The rules on a run:**
  - a collision's outcome, the sand, the desk at the platform, the messages, the autopilot's indicators ([#1309](https://github.com/jnd-cz/prague-transport-sim/issues/1309));
  - the weather's grip and the climate ([#1310](https://github.com/jnd-cz/prague-transport-sim/issues/1310));
  - obstacles, after the cars and walkers ([#1311](https://github.com/jnd-cz/prague-transport-sim/issues/1311));
  - the speed switches ([#380](https://github.com/jnd-cz/prague-transport-sim/issues/380));
  - the switches' locking ([#1252](https://github.com/jnd-cz/prague-transport-sim/issues/1252), [#1254](https://github.com/jnd-cz/prague-transport-sim/issues/1254));
  - a run's end ([#1261](https://github.com/jnd-cz/prague-transport-sim/issues/1261)).
- **Traffic and passengers:** cars and walkers ([#1190](https://github.com/jnd-cz/prague-transport-sim/issues/1190)-[#1193](https://github.com/jnd-cz/prague-transport-sim/issues/1193)); passengers ([#1203](https://github.com/jnd-cz/prague-transport-sim/issues/1203)).
- **Drawn:**
  - the weather and the menu's options ([#1312](https://github.com/jnd-cz/prague-transport-sim/issues/1312));
  - the timetable's trams posed, the driver with the switch iron, the render scale, a lost context ([#1313](https://github.com/jnd-cz/prague-transport-sim/issues/1313));
  - the track signs, distant signals, contact signs and the speed switches' elements ([#1314](https://github.com/jnd-cz/prague-transport-sim/issues/1314));
  - our collector at the wire's height ([#71](https://github.com/jnd-cz/prague-transport-sim/issues/71));
  - the stop signs round the player ([#1058](https://github.com/jnd-cz/prague-transport-sim/issues/1058));
  - the loading screen at every wait ([#1315](https://github.com/jnd-cz/prague-transport-sim/issues/1315)).
- **Supply:** the line voltage from the wire layer ([#1060](https://github.com/jnd-cz/prague-transport-sim/issues/1060)).

**Where the data lives** (maintainer, 2026-12-08):

- **A tile has two files** ([#1149](https://github.com/jnd-cz/prague-transport-sim/issues/1149)): the ground, the base everything stands on, refined by its batches; and the tile's objects and markers. A new layer joins the objects file.
- **The placement record** is the one layer of where everything stands: buildings and other 3D objects, signals, painted features, and markers nobody sees (stop lines, stop points, contacts). The build writes it once and cuts it per tile for drawing and per edge and junction for the simulation. People are to place and move things in an editor later; an edit is an overlay over the built record, not a change to a built file ([#1150](https://github.com/jnd-cz/prague-transport-sim/issues/1150)).
- **The city-wide files are the least that runs the city-wide simulation** or says where something may travel: the graphs, the routes, the junctions, and the placement's cut the rules read. They are what a player's browser loads whole, and what a server directing a multiplayer game would run on; nothing that is only drawn belongs in them.

Ground fixes go on in batches on their places (below). W4 scenery and the Backlog wait as before.

## After W3 (the order before, [#731](https://github.com/jnd-cz/prague-transport-sim/issues/731); its steps 2 to 4 are now in the order above)

The first public target is a T3 that can drive the whole Prague tram network in one world. Passengers need connected walks, stops and boarding. The work followed the order agreed in [#731](https://github.com/jnd-cz/prague-transport-sim/issues/731).

**First, the fused ground**, stable and free of issues as the immediate goal, with faster iteration over specific problem places ([#757](https://github.com/jnd-cz/prague-transport-sim/issues/757)). A ground rule is tried on named places, each built alone in about a minute (`tools/ground_place.py`, `data/truth.json` `groundPlaces`); the open ground issues are fixed through them and the lines rebuilt once for the batch. The loop is in place and #757 closed on batch E (2026-11-27); each later batch has its own issue, which holds `rebuild` ([batch F](https://github.com/jnd-cz/prague-transport-sim/issues/885)). A tile's ground is made to depend on the tile and its neighbours only, which step 2 builds on.

1. Make the existing build and checks reliable. Cache the ground and its dependent network together, identify their build, and measure raster error when the change calls for it. [Build integrity](https://github.com/jnd-cz/prague-transport-sim/issues/702) · [Raster checks](https://github.com/jnd-cz/prague-transport-sim/issues/704)
2. Agree on identities for track edges, areas and routes. Build the ground and lightweight network once per city tile, stream them around the player, and compare a streamed drive with the pinned five-line world. The five lines currently list 854 ground tiles at 561 distinct positions. [City data model](https://github.com/jnd-cz/prague-transport-sim/issues/714) · [City build](https://github.com/jnd-cz/prague-transport-sim/issues/715) · [Player-load check](https://github.com/jnd-cz/prague-transport-sim/issues/710)
3. Meet the load and frame-time budgets on weaker machines, then drive either direction over connected track edges, through termini and junctions. [Rendering budget](https://github.com/jnd-cz/prague-transport-sim/issues/705) · [Driving on the graph](https://github.com/jnd-cz/prague-transport-sim/issues/32)
4. Move the simulation core out of the renderer. Extend the track model to city railways, then add buses and trolleybuses on the road graph. Crossings, footways and stop access serve the passenger model across modes. [Simulation core](https://github.com/jnd-cz/prague-transport-sim/issues/722) · [Railways](https://github.com/jnd-cz/prague-transport-sim/issues/65) · [Footway network](https://github.com/jnd-cz/prague-transport-sim/issues/683) · [Passengers](https://github.com/jnd-cz/prague-transport-sim/issues/40)

The issue order within each step is recorded in [#731](https://github.com/jnd-cz/prague-transport-sim/issues/731). The small build and check fixes also include #701, #703, #708, #709, #711, #707 and #713. The city build incorporates the first two steps of #30, coverage in #712 and moving ground generation out of the runtime in #720. #706 and #723 accompany the rendering budget. Graph driving continues through #34 and #35 before #33. The simulation split continues with #226, #228 and #560 with #566 before #37. #69 accompanies the railway work and #249 the passenger model.

Vehicle and package work is tracked in #724–#726. Build-tool maintenance is tracked in #716–#719, and the working rules and tooling in #727–#729, #721 and #730.

The remaining ground work has two inputs to the city build. Streets outside survey coverage supply junction polygons and their sidewalks share the carriageway kerb ([streets](https://github.com/jnd-cz/prague-transport-sim/issues/301), [sidewalks](https://github.com/jnd-cz/prague-transport-sim/issues/302)). Where two surfaces meet at different heights, check both sides on the decoded mesh at the acceptance places (`data/truth.json` `groundPlaces`). The Rašínovo quay (#697) and the raised garden (#663) hold since batch E; the [Krejcárek ramp](https://github.com/jnd-cz/prague-transport-sim/issues/653) is open, as are the track's height against the roads beside it ([#876](https://github.com/jnd-cz/prague-transport-sim/issues/876)) and the areas on their own outline ([#638](https://github.com/jnd-cz/prague-transport-sim/issues/638)).

W4 scenery and the remaining Backlog wait until the tram city runs. The lane lists keep off-path findings for the next checkpoint. [World findings](https://github.com/jnd-cz/prague-transport-sim/issues/732) · [Asset findings](https://github.com/jnd-cz/prague-transport-sim/issues/734)

History of how the project got here: [docs/history/ at 35133a2](https://github.com/jnd-cz/prague-transport-sim/tree/35133a2/docs/history), the last commit that has them (not maintained).
