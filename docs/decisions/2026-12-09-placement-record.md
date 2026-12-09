# The placement record: one layer of where everything stands, cut by tile and by edge, edited through overlays (#1150)

Status: **proposed** (PR #1171). Part 2 of the order (#1147). It decides with #1149 what a tile's objects file holds, and
builds on [the city data model](2026-11-29-city-data-model.md) (identity by place or a source's ID, §1; what is the
city's and what lies in a tile, §3), [the feature layer](2026-11-28-feature-layer.md) (one record per placed object)
and [the tile container](2026-11-06-tile-container.md).

## Why

Measured on main `aa078a8e` with snapshot 2026-12-08a (`python -P -E tools/bench/placement_record.py`, which prints
every number here):

- **What stands where is in eight city files, each with its own record and its own identity rule:**

  | file | bytes | brotli | records | identity |
  |---|---|---|---|---|
  | `city.features.json` | 11,447,720 | 2,798,150 | 313,199 of 31 kinds (valve caps 89,480, manholes 82,294, lights on poles 59,898, inlets 26,796, catenary supports 11,471 …) | the source's, else kind, source and place to 2 m |
  | `city.placement.json` | 1,223,396 | 167,829 | signals 716, stops 634, switches 699, crossings 5,688, roads over the track 5,380 | OSM node, GTFS stop; a switch by its trunk edge's number (`switch:2`) |
  | `city.heads.json` | 2,254,723 | 235,361 | heads: tram 662, car 1,927, walkers' 3,868 | a tram head by OSM node and edge number (`9949179449@231+`); car and walkers' by OSM ways and nodes |
  | `city.geo.json` + `city.bld.bin` | 1,623,641 + 47,310,642 | 352,459 + 9,973,394 | trees 76,737, retaining walls 42, building and bridge models 41,879 | none (the build drops the register's and the models' ids) |
  | `city.platforms.json`, `city.stops.json` | 195,439, 91,104 | 38,617, 13,134 | platforms 677, stop points 780; stops 634 | OSM way or place; GTFS stop |
  | `city.decks.json`, `city.structures.json` | 60,508, 64,158 | 4,874, 8,474 | intervals along edges (spans 84, tunnels 212, …), headroom 135 | edge number, OSM way |

  An edge's number lives inside one build (the data model §1), so the 699 switches' and 662 tram heads' ids, and the
  111 `tramSignals` facts keyed by the heads' ids, hold only while the graph is numbered the same.
- **The facts that place a thing are five sections of `data/truth.json` in five shapes:** `stopSigns` 126,
  `tramSignals` 111, `streetHeads` 102, `tractionPoles` 198, `features` 1 (538), each with its own importer and key.
- **A tile brings up to eight files**, one a layer, each layer with its own layout (`tools/tile_*.py`,
  `src/tileObjects.js`): of the 866 tiles, 285 have the ground alone, 170 seven files and 18 eight. The layers but
  the ground are 96.8 MB (brotli: buildings 12.2 MB, features 3.76, decks 3.35, tracks 1.78, zebras 1.72, trees 0.70,
  walls and tunnels 0.01). The page fetches each by itself.
- **The page loads `city.placement.json` and `city.heads.json` whole** (403 kB brotli) for the rules, with the heads'
  poles, sides and arms that only the drawing reads; the drawing has no tile of them.

## 1. One record

**Everything placed is a record of one shape**: a building, a tree, a bench, a pole, a signal head, a stop sign, a
zebra's paint, and the markers nobody sees (a tram's stop line, a stop point, a contact, a car's stop line).

| field | what |
|---|---|
| `id` | lasts across builds: the source's own (`osm:node/N`, `dtmp:N`, `lod2:N`, `tree:N`); a record a rule makes is named by **what it is made for** (`contact:` and the switch's tip place, `stop_point:U1006Z1P`, `stop:` and its head), and only where it serves nothing by its kind and place (`kind@x,y`, to the cm) |
| `kind` | one vocabulary, a table in code (the record's tool), each kind with its cuts (below), its drawer or placeholder and whether an edit may move it |
| `at` | x, y in the city frame, to the mm (the data model §1); in a tile's file from the tile's south-west corner |
| `on` | what it stands on: `ground`, `edge` (a track, a road or a footway, bound at build to (edge, m, dir), the data model §1), a surface of the survey (`deck`, `platform` and its id), or another record (`record` and its id: a head on its pole, a sign on a span's rosette, a light on a building) |
| `dz` | its height over what it stands on (a head 2.6 m up its pole; 0 mostly) |
| `z` | the build's height, from `on` and `dz` (§3) |
| `heading` | compass degrees to 0.1°, the way the model's +Z faces (the feature layer's convention); absent where nothing turns it |
| `shape` | where it has an extent: a footprint (`length`, `width`), a polyline from `at` (a wall, a railing's run, a zebra, a stop line across its lane), or its mesh in the tile's mesh section (a building, a bridge model) |
| `model` | the model where it is not the kind's own (the feature layer's `variant`) |
| `src`, `rule` | a level of `tools/sources.py`'s chain for its kind; the rule that made it (`rule:placement`, `platformHang`) |
| `fixed` | what a fact set over the source (the feature layer's: `place`, `heading`, `drop`, `variant`, `added`) |
| the kind's own | what its readers need: a shelter's `stop`, a bicycle stand's `capacity`, a signal's `demand` and `ways`, a head's `ctl` and `group` |

**What becomes a cut of it**: the feature layer (`city.features.json`, the tiles' `features`), the placement's
signals, stops, switches and crossings (`city.placement.json`), the heads (`city.heads.json`: each head splits into
the head drawn on its pole, its stop line and its pole), the trees and the retaining walls (`city.geo.json`, the
tiles' `trees` and `walls`), the buildings' and bridge models' tables (the tiles' `buildings` header) and the
zebras (a record a painted crossing; its bars stay the paint drawn; not in the bench yet).

**What stays its own:**
- **Meshes**, as blobs a record points to: the buildings and bridge models (`city.bld.bin`, the tiles' mesh), the
  rails, decks and tunnels: they are the surfaces things stand on or the record's drawn form, built from the record
  and the ground.
- **What lies along an edge**, as intervals of the graph (the data model §2): speeds, structures, decks and
  underpasses, the wire's height, the rails' heights, the roads over the track (`city.placement.json` `roads`).
- **Areas**: the platforms (`city.platforms.json`: the survey's surfaces, bound to their edge and side), the survey.
- **The service and the relations**: the stops of the timetable (`city.stops.json`), the junctions and their
  controllers (`city.junctions.json`, which name their heads and stop lines by id), the trams' rests
  (`city.rests.json`).

## 2. Two cuts, one writer

**One step writes the records and both cuts from them; nothing edits a cut.** The steps that decide where things stand
today (`features.py --city`, `city_placement.py`, `city_heads.py`, `geoportal.py`, `tile_trees.py`) hand their
records to it; it applies the facts (§4), gives each record its height (§3) and writes:

- **By tile, for drawing:** every record whose `at` lies in the tile, in the tile's objects file (#1149), as its
  `records` section: groups by kind, source and what they stand on, column by column, the header of today's features
  layer widened to every kind. The meshes, rails, decks, tunnels and zebra bars are the file's other sections, each as
  its layer is written today. A thing that reaches over the border is its anchor's tile's, as a building is today.
- **By edge and junction, for the rules:** only the kinds a rule reads (the maintainer, #1150, 2026-12-08), in a city
  file the page and a server load whole (`city.placement.json`, format 2): per kind, the records' ids, their (edge,
  m, dir) on their graph and the rule's fields. A junction names its members by id. A kind that is both drawn and read
  (a stop sign, a contact, a switch's indicator) is in both, under one id: the id is how the rules' record finds its
  drawn one.

Which kinds the rules read, from what they read today: a tram's stop line (`signals`), a stop point and its sign
(`stops`), a contact and an indicator (`switches`), a crossing of the track (`crossings`), a car's stop line and a
walkers' (`heads`' `stop`). A head, its pole, the furniture, a tree, a building: drawn only.

**Measured**, today's files written as the record (the bench's `build_records`): 438,199 records of 46 kinds.

- **The tile cut:** 425,366 records in 638 tiles (3 of them outside the 866 of `data/tiles.json`: heads beyond the
  tiles' reach). As JSON columns 19.8 MB, **4.68 MB brotli**; a tile's section median 4.5 kB brotli, 95th percentile
  20.9 kB, largest 31.6 kB. It stands for today's `features`, `trees` and `walls` layers (16.8 MB, 4.47 MB brotli,
  372,620 records) and holds 52,746 records more: the buildings' and bridge models' tables (41,879), the heads (6,457)
  with their 2,905 poles by rule, the stop signs, contacts and indicators: 5 % more bytes.
- **Numbers as arrays do not pay:** the same sections with places, heights and headings as little-endian integers after
  a JSON header are 16.1 MB raw but 5.13 MB brotli, 9.5 % more than the JSON. The section stays JSON columns, as the
  features layer is.
- **A record costs** 10-12 B brotli where it is a place and little else (a valve cap 10.1, a manhole 10.7, a tree 10.4,
  a building's row 12.4), 25-105 B with a kind's own fields (a catenary pole 26.9, a car head 41.0, a tram head 73.0,
  a shelter 103.8).
- **The edge cut:** 15,146 records of 8 kinds (crossings of the track 5,688, walkers' stop lines 3,868, cars' 1,927,
  stop signs 926, tram stop lines 716, indicators 696, contacts 691, stop points 634), 1.82 MB, **238 kB brotli**,
  against 3.48 MB and 403 kB of `city.placement.json` with `city.heads.json` today: the heads' drawn half (poles,
  sides, arms, faces) goes to the tiles. The 5,380 roads over the track stay intervals of their edges beside it.

## 3. Heights

**A built record carries the height the build gave it; an edit says what it stands on and never a height.**

- The build gives `z` from `on` and `dz`: on the ground, the tiles' ground under `at` (the highest triangle there,
  as `tile_features.py` gives `gz` today, the bed of a paved track among them); on an edge, the top of rail
  (`city.heights.json`) or its road's surface; on a deck or a platform, the survey's surface there; on a record, that
  record's `z` and its own `dz`.
- `z` is never an input: a refined ground is re-read at the next build for every record, so no record is stranded by
  a better ground.
- An edited or added record has `on` and `dz` and no `z`: the page gives it its height from what it holds as it
  draws it (the tile's ground lookup, the tile's rails, the record it stands on), the next build from the build's.
  Where `on` says `ground` and a deck lies over the place, the ground it is; the editor offers the deck.

## 4. Edits: overlays, and facts once accepted

**An edit is a package of changes to records, by id, over the built records; the page applies it as a tile comes
in, with no rebuild.** A change is the shape of the feature layer's facts (`data/truth.json` `features`), widened:

```json
{"format": 1, "name": "Palackého náměstí, the shelters", "author": "…", "made": "2026-12-09",
 "base": {"graph": "5aebb959", "data": "2026-12-08a"},
 "changes": [
  {"op": "move", "id": "dtmp:1354617", "was": {"at": [-1374.38, -3981.75], "heading": 12.0},
   "at": [-1373.9, -3981.1], "heading": 15.0, "on": "ground", "note": "on the kerb, the street view"},
  {"op": "add", "id": "new:2a1c…", "kind": "bench", "at": [-1380.2, -3990.4], "heading": 270.0, "on": "ground"},
  {"op": "remove", "id": "osm:node/8598496988", "was": {"at": [-1402.1, -3975.0]}},
  {"op": "replace", "id": "shelter:zps:-743932,-1047366", "was": {"model": "P.3"}, "model": "P.12"}]}
```

- **What it may touch:** records, and only their fields: place, heading, what they stand on, model, kind's own;
  adding and removing. The ground, the track and what lies along an edge change only through facts and a rebuild.
- **Seen where it changed** (the maintainer, #1150, 2026-12-08: like an OSM changeset, but showing clearly what
  changed and where): every change is drawn at its place, the record as built a ghost beside the record as changed,
  joined by a line; the editor lists the changes by place with a jump to each and a count per tile; a package exports
  the same as GeoJSON (before and after) for a map.
- **Applied as a tile comes in:** the page indexes a package's changes by the tile of `was` and of the change, so a
  move over a tile's border takes the record out of one and puts it into the other. A change to a kind the rules read
  binds its new place to its graph as the build does (the data model §1: 1.5 m in plan, 2 m in height, the
  direction where two tracks are within reach) and is refused where that is ambiguous, listed with its reason.
- **Two overlays over one thing:** the packages apply in the order the player lists them; a later change to the same
  id wins and both are listed at the place. A change whose `was` the built record no longer matches (moved over 1 m,
  turned over 10°, another model: the build moved it since) still applies, since its place is absolute, and is marked
  stale; a change whose record is gone is dropped and listed.
- **Accepted, it becomes a fact** in `data/truth.json` (`placement`, which `features` becomes; its reader the
  record's step), and the build builds it in; `tools/fact_status.py` says per build whether each holds, matches (the
  source now agrees: it can retire) or changed. The facts stay one section of `data/truth.json` until their number
  asks for a file per tile (question 3).

## 5. The editor's first cut

The review page on the city's tiles (#1107) opens a place without a line, draws the city's tiles round it, picks a
card and answers into a store (`serve.py`, `reviews.py`). Placing needs beyond it:

1. **Picking a record:** the drawn instances keep their record's id (the records section's order); the kinds nobody
   sees are drawn as the F8 overlay's markers (#1166) and picked the same way.
2. **Moving and turning** it on what it stands on (dragged over the ground, along its edge for a kind the rules
   read), **removing** it, **adding** one from the catalogue (the kinds with a drawer: `src/streets.js`,
   `src/furniture.js`, the placeholders of `src/features.js`).
3. **Drawing a changed record** from the record and its base (§3): the drawers the tiles use, given one record.
4. **Saving the package** to the same store as the answers, and a download; loading one; the change list of §4.

The first cut: 1-4 for the drawn kinds only (furniture, signs, shelters, poles), saved as a package. The rules' kinds
(with the binding to the graph and the page's rules re-read) come second.

## 6. Cost at full coverage

**Prague is 496.2 km², 2,160 tiles of 500 m** (OSM's boundary, relation 435514), against the 866 tiles within 1,200 m
of a track today. Each kind is scaled by a proxy counted within its records' reach of a track (the 98th percentile of
their distance to the nearest edge) against the whole city: road length for the survey's points, railings and shelters
(11,733 km of roads and paths in Prague), area for the trees, OSM's own nodes for OSM's furniture, OSM's 173,515
buildings, its signalled nodes for the heads; the tram's own kinds stay.

| kinds | today | reach, m | proxy | × | the city |
|---|---|---|---|---|---|
| trees | 59,379 | 225 | area | 8.34 | 495,466 |
| valve caps, manholes, lights on poles | 231,672 | 525 | road length | 2.43 | 563,882 |
| buildings | 41,696 | 225 | OSM buildings | 4.95 | 206,245 |
| gutter inlets, hydrant caps, signs, signals, poles | 52,706 | 425-525 | road length | 2.43-2.71 | 131,655 |
| the survey's other points (transformers, hydrants, booths, clocks …) | 5,348 | 200-575 | road length | 2.33-4.31 | 14,199 |
| OSM's benches, bins, stands, bollards, post boxes, columns | 3,921 | 75 | OSM's nodes of each kind | 1.83-7.06 | 23,257 |
| railings, shelters, retaining walls | 4,291 | 100-125 | road length | 5.96-7.01 | 29,749 |
| heads, their poles, walkers' stop lines | 12,568 | 1,350-1,475 | OSM signalled nodes | 1.17-1.19 | 14,854 |
| the tram's own (supports, rosettes, markers, heads, bridge models) | 24,691 | 25-225 | | 1 | 24,691 |
| **all with a place** | **436,272** | | | | **1,503,998** |

- **The tiles' record sections:** 4.68 MB brotli today, about **15.3 MB for the city** (the kinds' sections grow
  3.26×). The buildings' meshes grow with the buildings (×4.95; 12.2 MB brotli today); the ground is #1149's.
- **The edge cut:** 15,146 records today, about **16,209 for the city, about 255 kB brotli**: it grows with the track
  and the signalled junctions, not with the furniture, so the browser and a server keep it whole. Buses and
  trolleybuses add their stop points and stop lines (OSM has 2,968 bus stops in Prague).
- **What the browser keeps** (#339): the edge cut whole, with the graph; the records of the tiles in its window, each
  tile a median 386 records (17.5 kB of JSON to parse), 95th percentile 1,952 (91 kB), largest 3,042 (145 kB),
  cached with its tile.

## What carries it out

In order; the first is the feature layer and the placement written in the one shape. New issues are opened once this
record is accepted.

1. **The record written: the feature layer and the placement in one shape** (after #1149). The record's step and its
   kinds table; the producers hand it their records (`features.py --city`, `city_placement.py`, `city_heads.py`, the
   trees and walls of `tile_objects.py`, the buildings' tables); a rule's record named by what it serves; the tile's
   `records` section in the objects file (the `features`, `trees` and `walls` layers and the buildings' tables go into
   it) and `city.placement.json` format 2; `data/truth.json` `features` becomes `placement`. The page reads both
   (`src/tileObjects.js`, `src/placementAlong.js`, `src/cityLists.js`, `src/ridePlan.js`). Done when every record of
   today's files is in it under its id and place (a check listing each difference with its reason), the city's page
   draws the same (pictures at three places), and the five lines' seeded `stops,u3` on the city's lists are as before.
2. **The facts that place a thing in the one change shape**: `stopSigns` (126), `tramSignals` (111), `streetHeads`
   (102), `tractionPoles` (198) and `features` (1) become changes of §4 in `placement`, each with its `was`, read by
   the record's step; the review importers write that shape (`city_stops_review.py`, `signal_review.py`,
   `city_heads.py --street-import`, `pole_review.py`).
3. **The sources' own ids kept**: `geoportal.py` keeps the LOD2 and Mosty 3D models' ids and the tree register's
   (the data model §1 said it would; today a building and a tree have none, so an edit to one has nothing to hold to).
4. **Overlay packages on the page** (§4): the format, applied as a tile comes in, a rule's kind bound to its graph,
   the change list and the ghosts, stale and dropped changes, the GeoJSON export; the import of an accepted package
   into `data/truth.json` and `fact_status.py` over it.
5. **The editor's first cut** (§5) on #1107's page: pick, move, turn, remove, add from the catalogue, save and load a
   package; the drawn kinds first.

**How the open issues change:**
- **#973** (the city's feature layer): its records are the record's furniture kinds; what is open of it (the city's
  survey points fetched, `--check` against each line's file) stays, and its output goes to the record's step, not to
  a tile layer of its own.
- **#1057** (the signals and signs the page adds): each is a kind of the record (a distant signal, a contact, an
  indicator, a switch's signs and plates, a speed switch's registration, a feed section's end), written by
  `city_placement.py` into the record, named by the switch or signal it serves; the drawn ones in the tile, the read
  ones in the edge cut too.
- **#1058** (platforms and stops both ways): the stop points, signs, shelters with their model and the platforms'
  letters are records; the widths, sides and the walking band stay the platform's (an area of `city.platforms.json`).
- **#1035** (heads where they stand): a head is three records, the head drawn on its pole, its pole (shared by the
  heads of one controller on one approach and side), its stop line read by the rules; `city.heads.json` goes into the
  record, and the junctions name their heads and stop lines by id.
- **#1149** (two files a tile): the objects file's first section is the records; the `features`, `trees` and `walls`
  layers are not packed as they are but replaced by it, the buildings' header table moves into it, the meshes stay.
- **#1059**, **#1166**: a zebra is a record (its bars the paint section); OSM's stop-line nodes come in as tram stop
  lines of source `osm`.
- **#730** (players' corrections) and **#725** (packages): a placement overlay is a package kind, and a player's
  correction of a place can be a change of one.
- **#339** (the client's cache): the edge cut is loaded whole with the graph, the records with their tile, cached as
  the tile is.

## Questions for the maintainer

1. **A record a rule makes is named by what it serves** (a contact by its switch, a stop point by its stop, a tram's
   stop line by its signal), not by where the rule put it, so that an edit still finds it when a better rule moves it.
   Only a record that serves nothing (a catenary pole by the rule) is named by its kind and place, as the feature
   layer names it today. Recommended: yes.
2. **A stale change still applies.** A change whose record the build has moved since (over 1 m, 10°, or another
   model) puts it where the editor put it, since a place is absolute, and is marked stale at its place; only a change
   whose record is gone is dropped. Recommended: apply and mark, rather than hold it until someone looks.
3. **The accepted edits stay one section of `data/truth.json`** (`placement`, which `features` becomes), not a file a
   tile, until players send packages or the section passes about 5,000 facts (the five sections that place a thing
   hold 538 today). Recommended: one section now.
