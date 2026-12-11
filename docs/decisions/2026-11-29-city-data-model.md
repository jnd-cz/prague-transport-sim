# The city data model: places, one track graph, lines as routes over it, tiles built once (#714)

Status: **accepted** with the maintainer's answers to its four questions (PR #929, 2026-11-29), listed at the end.
What it decides is built by #715 (one tram world per tile), #32 (vehicles on (edge, offset)), #34 (both directions),
#33 (one controller per junction) and #35 (line ends and depots); this record says what they build on, not how each
is built. Amended 2026-12-01 by [the world and the service](2026-12-01-world-and-service.md): a platform is keyed by its
place, the feed's stop ID bound to it, and the facts given by stops become facts by points.

## Why

Measured on main `ece91a5`, 2026-11-29 (the methods on the PR):

- **Five lines, five worlds.** Each line is built into its own files and everything in `lineN.json` hangs on that
  line's route position `s`. In code, 266 lines in 116 files name a per-line file (158 lines in 60 tools); 48 files
  write the list of lines out (9, 17, 22, 23, 37), and 2 of them read `data/lines.json` first.
- **Built more than once.** Of what the five lines list, a second copy of the same thing is (listed against
  distinct): ground tiles 34 % (854 against 561; 81 of line 23's 84 tiles are line 22's), tracks 21-23 %, roads
  18-20 %, OSM footprints 18 %, LOD2 models 16 %, trees 18 %, placed objects 16.5 % (97,502 against 81,374 source
  IDs), platforms 15 %. A shared tile is not the same tile twice: each line cuts its own corridor, and 6 of the 174
  tiles two lines share are byte-identical (a tile's smallest copy is a median 0.30 of its largest). Where two lines
  meet, the world changes with the line chosen.
- **No identity.** 81 % of `lineN.json`'s bytes are geometry in plan with no ID (tracks, roads, footprints, water,
  green, terrain); 18 % is keyed by `s` (the route, the lists at `s`, the samples every 1-5 m). Only platforms (GTFS
  stop IDs), `headroom` and posted speeds (OSM ways) carry a source's ID. `lineN.network.json` points into the line's
  lists by index; #702's build ID keeps a rebuild from binding it to the wrong signals.
- **Facts by line.** Of `data/truth.json`'s 611 facts, 47 are dropped on every line but the one they were asked on
  (`trackStyles` 12, `grassReview` 8, `trackHeights.reviewAnswers` 27), though the track is the same; 170 are by
  place with the asking line recorded; 68 name a place and the line to build it on (`groundPlaces`).
- **One file, nine writers.** `build_line.py` writes `lineN.json` and nine steps rewrite it whole (platforms,
  osm_speeds, cant, clearances, placement, track_styles, line_heights, line_structures, cross_level).
- **Already the city's.** DI's track graph (2,277 edges, 1,742 nodes, 335 km; 814 forks, 342 crossings), the track
  heights (`line_heights.py` solves every DI chain at once and writes each line from them), the pits (`ipr_pits`)
  and the city's terrain mesh (6.96 M triangles) are built once; each line then takes its part.
- **The page loads a line whole.** Before the menu it fetches every file of the line (66, 65, 68, 31, 28 MB
  uncompressed on lines 9, 17, 22, 23, 37) and decodes every tile's height lookup; a tile is a slice of the line's
  ground file in memory, not a fetch; another line is another page load.

The aim is the maintainer's (#714, 2026-11-18): the whole tram network drivable, railways within the city, then
buses and trolleybuses, with passengers at the core.

## What stands, from earlier records

- **The frame and tiles:** S-JTSK with Bpv heights through `tools/geo.py`; 500 m tiles on the absolute grid, named
  by index (`e-1486_n-2086`) (2026-10-29-city-frame-and-tiles.md; the size: the maintainer, #30, 2026-11-17).
  Networks are graphs, not cut by tiles; their meshes are clipped at tile edges.
- **The tile container** (2026-11-06-tile-container.md): integer lattices per layer, one decoder in a worker.
- **The track graph from DI** (2026-11-05-track-network-from-di.md): chains split into edges where tracks meet, the
  passes at a node, routes matched over it.
- **Placed objects** (2026-11-28-feature-layer.md): one record each, its source's ID, the same on every line.
- **The network layer** (2026-11-18-network-layer.md): built by the build, heights stored; one file a line "until
  lines share a city network" (the maintainer, PR #665). This record is that point.
- **architecture.md §1-§2:** what stands on the track hangs on an edge with an offset; vehicles at (edge, offset);
  lines as paths over the graph; route-relative views (next signal, stop, crossing) computed from the graph.

## 1. Identity: a place or a source's ID across builds, numbers inside one

**What must outlive a rebuild is keyed by a place or by its source's own ID. A number the build gives (an edge,
a node, an index into a list) lives inside one build, and files that use it carry that build's ID.**

A track edge gets no ID across builds because none would hold:
- the graph numbers its nodes and edges as it makes them (`tools/di_network.py` `_node`, `add_edge`), and its quirk
  rules move where edges split (a switch leg of 9 m or less collapses to the tip; nodes closer than 2 m merge);
- DI's own record IDs change when DI redraws a district: the export of 2026-10-31 has 1,112 records of 2025-01-30
  and 2026-05-27 (30 km) lying on records entered 2026-10-07 (`tools/di_tracks.py` `Source`).

| thing | across builds | inside one build |
|---|---|---|
| a place on the track | its point `at: [x, y, z]`, to the millimetre (below) | (edge, offset, direction): bound at build by projection |
| track edge, node | none | numbers in a fixed order (by the start's coordinates), each edge with DI's record IDs |
| switch | its tip's point | the node |
| platform | its place, with OSM's way and the survey's area beside it (2026-12-01; was the GTFS stop ID) | (edge, side) |
| stop (the service's) | GTFS stop ID (`U1006Z1P`), bound to a platform by position | |
| signal, stop post, pole | its source's ID (OSM node, survey point), else the rule and its place (`rule:placement`, 2026-11-28) | (edge, offset, direction) |
| road, lane, footway | OSM way and node IDs | the lane or walk number |
| building | Mosty 3D's and IPR's model IDs (`geoportal.py` reads them and drops them: it will write them), OSM way | |
| survey area | its survey ID, as now | |
| tree | the city register's ID | |
| a line's route | the feed's route, direction and shape (GTFS `route_id`, `direction_id`, `shape_id`) | the route file |
| tile | its name on the grid | |

**A place is a point in the city frame:** x and y are S-JTSK minus the Marian column (`tools/geo.py` `ORIGIN`,
(-742 806, -1 043 024), whole metres), as every tool, the F8 overlay and the page give them; z is the Bpv height.
Stored to the millimetre (the maintainer, 2026-11-29): the gauntlet on Malostranské náměstí runs its two tracks 9 cm
apart and an interlaced switch 13 cm (Čechův most; `tools/di_tracks.py`), so a point to 0.1 m could name the other
track. A place given in latitude and longitude (the review files' answers, a map) is read through `tools/geo.py`;
what a tool writes is in the city frame.

**Binding a place to the track.** It goes to the nearest track within 1.5 m in plan (a place from a map or a photo is
not millimetre-true) and within 2 m in height. Where two tracks are within that reach the place says which: on a
gauntlet or side by side, its direction of travel; at an interlaced switch, the leg (the node it leads to); where
tracks lie on several levels (a bridge over the track, and the railways and the metro once they are in, the
maintainer, 2026-11-29), its height. A place with no hint where it needs one is reported as ambiguous, never bound by
guess. A tool writes z always (it knows the track's height); a fact given by hand may leave z out where one level is
within reach.

architecture.md §10.4's last-but-one rule (`tram_signal:17:sig@12343`, a line and its `s`) goes: a rule's object is
named by its place. A fact or an answer that binds to no track, or to two, is reported as today (`sources.fact_state`,
#670).

## 2. One track graph, and a line as a route over it

**The track graph is the city's, built once: DI's edges with their attributes, each kept along its edge, per
direction where the sources differ.**

- On an edge, as intervals or samples along it (from, to, value): the rails' heights (every 2 m, once per edge, not
  once per line passing), cant, styles, speed limits, structures (bridges, tunnels, decks, underpasses), clearances,
  the wire's height. Per direction where a source says so: OSM's speeds differ by direction between Krejcárek and
  Ohrada (65 and 60 km/h, 2026-11-07-speed-limits-and-signs.md). The posted speeds are intervals whose ends are the
  OSM nodes where `maxspeed` changes, projected onto the edge, not 5 m samples, which round the change to ±2.5 m (the
  maintainer, #715, 2026-11-30). Where the speed sign itself hangs, on the span wire between two of DTM's poles or more
  freely, is later tuning (#732).
- What stands on the track (signals, stop signs, switches, crossings, platforms' edges) as (edge, offset,
  direction), from their places (§1).
- A junction (#33) is a record of the graph: its tram signals, the lanes' and crossings' heads, its detectors, and
  the stops before it (the maintainer, #33, 2026-11-26: the controller reads the schedule, later the crowds).

**A line is a route over the graph: an ordered list of edges, each with its direction and the offsets it enters
and leaves at, its stops (GTFS stop IDs, each with the platform and its offset along the route), its trips, and where
a run continues as another line** (the maintainer, #249, 2026-11-26: passengers may stay aboard). The two directions
are two routes (#34).

**What the player drives** (the maintainer, 2026-11-29):
- **Any line of a timetable:** the pinned feed's, the current one, or one the player supplies. Only the pinned feed is
  built with the world, so a route is matched over the graph where the feed is read: by the build for the pinned
  one, by the page for the others, with one matcher (a module both run, as #37's core). A feed's shapes are optional
  in GTFS, so the matcher takes the shape where there is one and the stops' order over the graph where not. A route
  the graph does not cover is listed with its reason (#715).
- **A line's variants are its routes:** a line has several (lines 17 and 22 alternate termini during the day, beside
  the depot runs), and the player chooses one from the timetable. A route whose terminus is a single track with no
  way to turn (Libuš) is offered only for a bidirectional tram: a single-direction tram may ride one run there but
  cannot turn back to go on (the maintainer, #937, 2026-11-30). A built line starts and ends where its route does,
  the first and last stop of the trips it drives.
- **Free ride:** any track and any switch the player sets, the whole graph, terminus loops included, and on from a
  finished run into the next shift's (as in SimT). So nothing on the track is placed for one line: what stands on an
  edge is placed for the edge in both directions, and the tiles stream around wherever the tram is, not along a
  route alone (#31).
- **Later:** diversions set during a ride, and runs to and from a depot (#35): routes the page makes over the graph.

So a route file is what the build hands over for the pinned feed; the page can make the same from the graph.

**`s` stays as a view.** The page computes a route's `s` from its edges at load, and the lists at `s` (next signal,
next stop) from the graph; the interfaces of the driving, the autopilot and the panel read `s` as now, so #32 moves
the tram to (edge, offset) without changing them (architecture.md §2).

## The timetable's state at the game's time

**What runs is the timetable's, at the date and time the player picks from what the data package holds, whether
that day's service is the regular one or diverted** (the maintainer, 2026-11-29). Nothing in the built world says
which lines serve a platform: the trips running at the game's time do.

- **The state** at a time: the trips that run then (GTFS `calendar` and `calendar_dates` for the date, the trips'
  times), each on its route over the graph (§2), with the platforms it serves. A diverted trip is a trip on another
  route; the graph does not change.
- **Ahead:** the same for the next hour (or as far as asked), recomputed as the game's time goes on, so the city can
  meet a diversion that starts, a changed route or a new timetable period before it comes (the maintainer,
  2026-11-29).
- **What a platform shows:** its lines in regular service and the long-term changes posted at it; how fine that is
  follows how closely the city's traffic is simulated (the maintainer, 2026-11-29). The departures are the state's.
- **What the build gives:** every route of the pinned timetable matched over the graph (one per shape and
  direction), so a diverted pattern is a route too; the page reads the calendar and the trips. Today `stops[].lines`
  takes the pinned feed's two weeks, diversions included, as one list a stop: it goes once the state does this.

## 3. What is the city's and what lies in a tile

**What stands still to be drawn lies in a tile; what is simulated in relations wider than a tile has a city-wide
reference** (the maintainer, 2026-11-29).

**The simulation reads only the city's data, and no tile hands it anything** (as proposed on #31, 2026-11-13): the
track graph with its attributes and what stands on it, the junctions, the stops and platforms, the routes and the
trips. The meso and macro tiers (#38) run on these without a tile loaded.

**A tile holds what is drawn and what walks or drives near the player:** the survey, the ground, the street
surfaces, buildings, trees, placed objects off the track, the meshes of the tracks, and its part of the road, lane
and footway graphs. Those graphs are one graph each in pieces: a piece's ends at the tile's edge are OSM nodes, so
two tiles' pieces join by ID, and the footways are one network (#683) without being loaded whole.

**A tile is built once, from everything of the city in it** (#715), not from one line's corridor, and again only
when one of its inputs changes (the maintainer's pick, #30, 2026-11-05: rebuild a tile when the hash of its inputs
changes). The five lines' 854 tile copies become their 561 tiles, and two lines meeting see one world.

**The index** (loaded at the menu): the routes for the menu and every tile of the city's network with its name,
bounds, bytes per level and fingerprint (#31's flat index); a tile is fetched when the window reaches it, so the whole
network is there without being downloaded whole.

## 4. Facts keyed by place

**A fact holds wherever its place is, on whichever line reaches it.** The line it was asked on may be recorded,
never used to drop it. The 47 facts dropped on other lines today are re-keyed by their places; `groundPlaces`
names the tile to build, not a line. A fact over a source keeps recording what the source said (DATA.md).
Done (#715 step 3): `trackStyles` (12) and `grassReview` (8) hold on every line passing their place (#941);
`trackHeights.reviewAnswers` (27) on every line passing their decision's place, its structure's OSM way, its survey
records or the stops at its ends, with `lines` recording where each was asked (the evidence the same on the five lines
today; 7 answer places no height held for review now, and wait for their decisions to come back).

## 5. The other modes fit the same model; building them stays in their milestones

- **Railways** (#65, #69): a second track graph on the same code (DTM's railway axes with the trams' fallbacks,
  #65), routes from the feed's 91 rail routes. The maintainer, #340 (2026-11-06): the full city tram network,
  then the full city railway network.
- **Buses and trolleybuses** (M6, #39): routes over the lane graph, stops by GTFS ID; a trolleybus's wire an
  attribute of its lanes.
- **Passengers** (#40, #249): platforms by GTFS ID, the footway graph to and between them, the doors on the routes'
  trips.

Nothing here builds them now: the IDs and files above admit them.

## 6. Files

**Each step writes its own file, and no step rewrites another's** (nine rewrite `lineN.json` whole today).

| file | written by | loaded |
|---|---|---|
| `data/index.json` | the last step | at the menu |
| the track graph: its edges and nodes, then one file per attribute (heights, speeds, styles, structures, ...) | `di_network`, then each attribute's step | at Start |
| the junctions, stops and platforms | their steps | at Start |
| a route file per route | the route step | at Start, the one chosen |
| a tile's files (the container, 2026-11-06) | each layer's step, per tile | as the window reaches it (#31) |

**One build ID for the graph; a fingerprint per tile.** The graph's files carry one build ID; a route and a tile
name the graph build they were made against, and a tile its own fingerprint (the hash of its inputs). The page
refuses a route or a tile made against another graph build. This is #702's rule for a city whose tiles are rebuilt
one at a time.

## 7. How the five lines move over

The per-line files are built as now until the city's world drives the five lines the same: `tools/datadiff.py` on
tracks and heights per line, and the seeded checks of each line on the city's world against its per-line world,
within main's seed spread (#715). Then they go, and the tools read `data/index.json` (the 48 files with the list
written out, the 266 lines naming a per-line file).

The order, each a PR with its checks:

1. **The graph with its attributes, built once,** each attribute proven against the lines' lists at `s` by a bench
   (the edges read where each line lies). The graph's size is measured then; the five lines' lists at `s` are 4.7 MB
   today (18 % of their 25.7 MB of `lineN.json`).
2. **Route files from the feed;** `lineN.json`'s route, stops and timetable derived from them, and its lists at `s`
   from the edges, the same numbers (`datadiff`); the page computes `s` from the route. #32 and #34 build on it.
   (The lines take their lists from the edges here, when a line is a list of edges, not in step 1 through each
   line's own path, which this would redo: the maintainer, PR #930, 2026-11-29.) Measured (#715 step 2, 2026-11-30): the speeds, bridges and tunnels
   read along a line's route give the line's own numbers (17,050 of 17,061 speed samples; structure ends within 0.1 m, on
   line 17 nearer OSM's nodes than its own). The curvature gives them within 2 % on 95-97 % of the curve metres; within
   8 m of a node the graph reads on into the straightest pass and a route into its own next edge, so a route reads its
   curvature near a node from its own geometry.
3. **Facts by place** (§4).
4. **Tiles built once** (#715); the page fetches a tile as the window reaches it (#31). The tiles are those within
   1,200 m of a track of the graph, the lines' ground reach (`tools/city_tiles.py`; the maintainer, #715, 2026-12-01:
   the reach stays until the far ground comes from the build, #30). Measured 2026-12-01: 866 tiles (292 hold track)
   over the graph's 347 km, against the five lines' 561 distinct tiles (854 listed), every one of them among the 866.
   The network needs 20 survey districts; 17 are in the snapshot (Slivenec, Praha 15 and Štěrboholy come with the
   whole network's build). In stages, a PR each: the tile list (this); the track facts the ground reads on every edge
   (lift and style, decks and ramps, cross level, tunnels, the city's platforms); a tile's inputs from the city (the
   tile and its ring) and its ground, for the lines' 561 tiles against the lines' copies; the page fetching tile
   files, the five lines on the city's ground; the whole network; objects, streets and network pieces per tile.
5. **The per-line files removed.**

## Questions for the maintainer

1. ~~**No ID for a track edge across builds; what must last is keyed by its place** (§1).~~ **Answered:** yes, by
   place in the city frame, to the millimetre and with the height (the maintainer, 2026-11-29).
2. ~~**Which routes the menu offers.**~~ **Answered:** every line of the chosen timetable (pinned, current or the
   player's) that the graph covers, the rest listed with the reason; and a free ride over the whole graph, terminus
   loops and the next shift included; diversions and depot runs later (the maintainer, 2026-11-29; §2).
3. ~~**The road, lane and footway graphs lie in the tiles, joined at their edges by OSM node IDs; only the track
   graph, the junctions, stops and routes are the city's** (§3).~~ **Answered:** yes: what stands still for display
   is per tile, what is simulated in wider relations has a city-wide reference (the maintainer, 2026-11-29).
   Changed for the roads and lanes (the maintainer, 2026-12-10, PR #1187): they are the city's, the footways stay in
   the tiles ([cars, buses and walkers on the city's graphs](2026-12-10-city-traffic.md) §4).
4. ~~**A platform's lines are its lines in normal service.**~~ **Answered:** no fixed list: what runs is the
   timetable's at the game's date and time, regular or diverted, with the state for the next hour ahead; a platform
   shows its regular lines and the long-term changes, as finely as the traffic is simulated (the maintainer,
   2026-11-29; "The timetable's state at the game's time").
