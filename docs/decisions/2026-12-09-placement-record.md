# The placement record: one layer of where everything stands, cut by tile and by edge, edited through overlays (#1150)

Status: **proposed**, its questions answered (PR #1171, 2026-12-09 and 10), measured on batch N's data. Part 2 of
the order (#1147). It decides with #1149 what a tile's objects file holds, and builds on [the city data
model](2026-11-29-city-data-model.md) (identity by place or a source's ID, §1; what is the city's and what lies in a
tile, §3), [the feature layer](2026-11-28-feature-layer.md) (one record per placed object) and [the tile
container](2026-11-06-tile-container.md) (integer differences for a tile's placed things).

## Why

Measured on main `4c71b1f8` with batch N's data (snapshot 2026-12-09a) (`python -P -E tools/bench/placement_record.py`,
which prints every number here):

- **What stands where is in eight city files, each with its own record and its own identity rule:**

  | file | bytes | brotli | records | identity |
  |---|---|---|---|---|
  | `city.features.json` | 11,694,140 | 2,878,961 | 312,924 of 31 kinds (valve caps 89,480, manholes 82,294, lights on poles 59,898, inlets 26,796, catenary supports 11,256 …) | the source's, else kind, source and place to 2 m |
  | `city.placement.json` | 2,135,330 | 407,639 | signals 716, stops 634, switches 699, crossings 5,688, roads over the track 5,380; since #1151 the overhead line's supports again, 14,238, and shelters 295 | OSM node, GTFS stop; a switch by its trunk edge's number (`switch:2`) |
  | `city.heads.json` | 2,254,723 | 235,361 | heads: tram 662, car 1,927, walkers' 3,868 | a tram head by OSM node and edge number (`9949179449@231+`); car and walkers' by OSM ways and nodes |
  | `city.geo.json` + `city.bld.bin` | 1,951,538 + 47,310,642 | 376,108 + 9,973,394 | trees 93,959, retaining walls 42, building and bridge models 41,879 | none (the build drops the register's and the models' ids) |
  | `city.platforms.json`, `city.stops.json` | 195,439, 91,104 | 38,617, 13,134 | platforms 677, stop points 780; stops 634 | OSM way or place; GTFS stop |
  | `city.decks.json`, `city.structures.json` | 60,508, 73,258 | 4,874, 8,695 | intervals along edges (spans 84, tunnels 214, …), headroom 135 | edge number, OSM way |

  An edge's number lives inside one build (the data model §1), so the 699 switches' and 662 tram heads' ids, and the
  111 `tramSignals` facts keyed by the heads' ids, hold only while the graph is numbered the same.
- **The facts that place a thing are five sections of `data/truth.json` in five shapes:** `stopSigns` 126,
  `tramSignals` 111, `streetHeads` 102, `tractionPoles` 198, `features` 1 (538), each with its own importer and key.
- **A tile brings up to eight files**, one a layer, each layer with its own layout (`tools/tile_*.py`,
  `src/tileObjects.js`): of the 866 tiles, 278 have the ground alone, 172 seven files and 20 eight. The layers but
  the ground are 113.8 MB (brotli: buildings 12.3 MB, decks 5.77, features 3.85, tracks 1.79, zebras 1.72, trees
  1.30, tunnels 0.05, walls 0.01). The page fetches each by itself.
- **The page loads `city.placement.json` and `city.heads.json` whole** (643 kB brotli) for the rules, with the heads'
  poles, sides and arms that only the drawing reads (the drawing has no tile of them), and since #1151 the overhead
  line's 14,238 supports, a copy of the feature layer's, for two decisions the page makes at each start: the span a
  sign hangs from (`src/world.js:442`) and a rule's shelter kept off a surveyed one (`src/gameView.js:37`).
- **A record's height is the ground under it, whatever stands between:** 455 of the 11,256 catenary supports stand
  more than 2 m under the rail of the track they carry, on the ground under its bridge (§3).

## 1. One record

**Everything placed is a record of one shape**: a building, a tree, a bench, a pole, a signal head, a stop sign, a
zebra's paint, and the markers nobody sees (a tram's stop line, a stop point, a contact, a car's stop line).

| field | what |
|---|---|
| `id` | lasts across builds: the source's own (`osm:node/N`, `dtmp:N`, `lod2:N`, `tree:N`); a record a rule makes is named by **what it is made for** (`contact:` and the switch's tip place, `stop_point:U1006Z1P`, `stop:` and its head), and only where it serves nothing by its kind and place, as the feature layer names a rule's record today |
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
  `records` section, in the tile container's form ([its decision](2026-11-06-tile-container.md): integer differences,
  the lattice in the header): groups by kind, source and what they stand on; in a group the records row by row, their x,
  y and z as differences to the record before on **the lattice its source gives** (the maintainer, question 5): the
  centimetre where every place and height of the group comes in whole centimetres (the survey, the registers, the
  models, OSM's as the build rounds it), else the millimetre (the data model §1: what a rule computes, or the build
  moves, as a rosette put on its wall). The build reads it from the places, so nothing is rounded, and the header names
  it. A place that names something stays in mm (a fact's place, a change's `was`), and the edge cut keeps its m along an
  edge. The heading in tenths of a degree, the ids as a prefix table and each number's difference to the one before of
  its prefix, where they have one; the kind's own fields as JSON columns in the header. The meshes, rails, decks,
  tunnels and zebra bars are the file's other sections, each as its layer is written today. A thing that reaches over
  the border is its anchor's tile's, as a building is today.
- **By edge and junction, for the rules:** only the kinds a rule reads (the maintainer, #1150, 2026-12-08), in a city
  file the page and a server load whole (`city.placement.json`, format 2): per kind, its records in the order of
  their edge and the metre along it, each with its id, (edge, m, dir) on its graph and the rule's fields, so a reader
  walks an edge's records without an index of its own. A junction (`city.junctions.json`) names its members by these
  ids, not by the build's numbers it uses today. A kind that is both drawn and read (a stop sign, a contact, a
  switch's indicator) is in both under one id: the id is how the rules' record finds its drawn one.
- **The two cuts are the whole record:** every record is in one of them or both, so there is no third copy. The
  build's later steps and the tools (`fact_status.py`, the review sets) read the cuts.

Which kinds the rules read, from what they read today: a tram's stop line (`signals`), a stop point and its sign
(`stops`), a contact and an indicator (`switches`), a crossing of the track (`crossings`), a car's stop line and a
walkers' (`heads`' `stop`). A head, its pole, the furniture, a tree, a building: drawn only.

**Measured**, today's files written as the record (the bench's `build_records`): 487,543 records of 46 kinds.

- **The tile cut:** 474,710 records in 644 tiles (3 of them outside the 866 of `data/tiles.json`: heads beyond the
  tiles' reach). It stands for today's `features`, `trees` and `walls` layers (421,965 records, 5.15 MB brotli) and
  holds 52,745 records more (the buildings' and bridge models' tables, 41,878; the heads, 6,457, with their 2,905
  poles by rule; the stop signs, contacts and indicators) and an id for every tree, building and wall, which have
  none today. All tiles' sections in each form:

  | form | bytes | brotli |
  |---|---|---|
  | JSON columns, places in mm (today's features layer, widened) | 22,910,488 | 5,902,017 |
  | the same on the cm | 21,585,064 | 5,866,898 |
  | places, heights and headings as int32 and int16 arrays (mm) | 18,861,146 | 6,404,358 |
  | integer differences, every group on the mm | 10,747,759 | 5,651,238 |
  | integer differences, every group on the cm (rounding 9,121 places) | 10,161,423 | 5,267,238 |
  | **integer differences, each group on the lattice its source gives** | 10,175,003 | **5,280,660** |
  | the same without the stand-ins' ids (trees, models, walls) | 9,443,395 | 4,625,709 |
  | the same without any ids | 7,706,651 | 3,645,558 |

  The differences are 10.5 % smaller than the JSON, and 2.5 % over today's layers for 12.5 % more records, every one
  with an id. On the mm everywhere they are 7.0 % more: the sources' places are whole centimetres, so on the mm every
  value is a multiple of ten and every difference ten times larger, about 3.3 bits more for each of x, y and z, which
  brotli does not win back from the varints. The lattice its source gives puts 465,589 records on the
  cm and 9,121 on the mm (the rule's supports and rosettes 5,223, the rosettes put on their walls 1,756, contacts and
  indicators 1,387, heads at a height off the cm, the stop signs placed by facts), and rounds none; the cm everywhere
  would be 0.3 % less and move those 9,121 by up to 5 mm. Plain arrays are 8.5 % larger than the JSON. A tile's
  section is a median 5.8 kB brotli, 95th percentile 22.3 kB, largest 35.3 kB, decoded from 11.2, 44.2 and 68.6 kB.
- **The ids are near a third of the bytes** (1.57 of 5.28 MB). Each is its source's own: a prefix naming the source and
  the source's number, or where there is none, the kind and the place. Measured by leaving one family's ids out:

  | ids | records | e.g. | brotli | B each |
  |---|---|---|---|---|
  | the archive survey's `objectid`, two layers numbered apart (`dtmp:`, `dtmp:ads:`) | 290,534 | `dtmp:172597` | 775,080 | 2.67 |
  | stand-ins for the trees', models' and walls' ids (none today) | 150,919 | `tree:131293397` | 639,591 | 4.24 |
  | a rule's: kind and place | 9,515 | `signal_pole@9887.5,731.4` | 68,134 | 7.16 |
  | heads: OSM node and edge, way and node, crossing | 6,457 | `car@35458162+>251237` | 44,364 | 6.87 |
  | the overhead-line supports' survey id | 7,095 | `catenary_pole:ti:1000424939919` | 14,628 | 2.06 |
  | OSM's node | 3,921 | `osm:node/8710622942` | 10,198 | 2.60 |

  They cost because the records go row by row for their places, and a source's numbers do not follow the place (the
  archive's `objectid` is its service's row number): each id's difference to the one before is a jump. They stay in
  the tile: an overlay finds its record by id as the tile comes in, and again after the build has moved it (§4). The
  ids a rule makes from the kind and place could be left out and made again from the record (68 kB).
- **A record costs** 8-12 B brotli where it is a place and little else (a valve cap 8.3, a manhole 8.9, a light on a
  pole 9.8, a gutter inlet 11.7), 14-16 B with a stand-in id and a few fields (a tree 14.2, a building's row 15.6),
  32-108 B with a kind's own fields (a catenary support 32.7 with the spans it carries, a car head 43.3, a tram head
  74.3, a shelter 108.3).
- **The edge cut:** 15,146 records of 8 kinds (crossings of the track 5,688, walkers' stop lines 3,868, cars' 1,927,
  stop signs 926, tram stop lines 716, indicators 696, contacts 691, stop points 634), 1.82 MB, **234 kB brotli**,
  against 4.39 MB and 643 kB of `city.placement.json` with `city.heads.json` today: the heads' drawn half (poles, sides,
  arms, faces) and the supports go to the tiles. The page reads the supports today for the span a sign hangs from and a
  rule's shelter: the build decides both, the span as the sign's `on`, the shelter as a record (#1057, #1058), so the
  page needs no support along its route. In the order of the edges it is 2 % smaller than in the build's order. The
  5,380 roads over the track stay intervals of their edges beside it.

## 3. Heights

**A built record carries the height the build gave it; an edit says what it stands on and never a height.**

**Today a record's height is the tiles' ground under it** (`tile_features.py` `gz`: the highest triangle of the
ground there). The ground holds one level a place, so under a bridge it is the ground below the bridge, and the page
takes `gz` as it is: a cover or a grate lies on it (`src/streets.js:175`, where a line's own world asked
`ground.deckOver` first, `:173`), a catenary support stands from it to the wire (`src/tileOverhead.js:107`).
Measured: of the 466,010 drawn records with a height, 3,345 lie inside an outline of the survey's 2,230 areas of
level 1 or more (decks, roofs, raised platforms); 2,828 of them more than 2 m under it (a median 8.2 m), 507 within
2 m. Some of those under are right (a manhole in the street under a viaduct, anything under a roof: 294); the
survey's points carry no height to say which. The catenary supports answer for themselves, since each carries a
track: **455 of 11,256 stand more than 2 m under the rail of their own track** (408 more than 5 m; 351 placed by the
rule, 94 surveyed, 10 by facts), most on the Barrandov line's viaducts (186 in the four 500 m cells round (-1750,
-4600)), on the river's bridges in the centre (73 in three cells) and near Libeňský most (27); 108 stand more than
2 m over it. On the city's page at Trojský most's north end, the surveyed support `catenary_pole:ti:100045432804`
(1415.7, 2649.9) is one mesh from 180.38 m, the river, to 201.33 m, with the rail at 194.22 m (the page's scene read,
2026-12-09): from the deck it looks right, the deck hides the rest.

So **what a record stands on is decided by the build, record by record**, and its height follows from that:

- `on` from the record's source where it says (a shelter's footprint with its height, a head on its pole, a support
  carrying a track: that track's structure), else by a rule per kind where a deck's outline holds the record (a gutter
  inlet, a cover or a light in a deck's carriageway or sidewalk: on the deck), calibrated on the supports above (an
  answer of their own) and on a review set by rule and sample (#729) for the survey's points, which have no height.
  The rule logs what it decided (the F8 overlay), and the maintainer's answers become facts.
- `z` from `on` and `dz`: on the ground, the tiles' ground under `at`; on an edge, the top of rail
  (`city.heights.json`) or its road's surface; on a deck or a platform, the survey's surface there; on a record, that
  record's `z` and its own `dz`.
- `z` is never an input: a refined ground is re-read at the next build for every record, so no record is stranded by
  a better ground.
- An edited or added record has `on` and `dz` and no `z`: the page gives it its height from what it holds as it
  draws it (the tile's ground lookup, the tile's decks and rails, the record it stands on), the next build from the
  build's. Where a deck lies over the place, the editor asks which.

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
- **Applied where the record is read:** a drawn record's change as its tile comes in (the page indexes a package's
  changes by the tile of `was` and of the change, so a move over a tile's border takes the record out of one tile and
  puts it into the other); a change to a kind the rules read once, to the edge cut, at the start, since the rules
  read that cut whole. Its new place is bound to its graph as the build binds it (the data model §1: 1.5 m in plan,
  2 m in height, the direction where two tracks are within reach), and the change is refused where that is
  ambiguous, listed with its reason.
- **Only the fields an edit may set:** each kind's table names the fields the build derives from the place (a
  signal's conflict point and the routes' ways out, `cross`, `backCross`, `ways`, `walks`; a head's `exits` and
  `guards`). An overlay never writes them: they keep their built values until the next build derives them from the
  moved place, and the editor shows them as the build's.
- **The rules' kinds are part of a game's rules:** a package that changes one changes what the simulation does, so a
  shared game (a server directing it) names the packages it runs with by their digest, and every page in it applies
  the same. A package of drawn kinds only is each player's own. The seeded checks run with no package.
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
| trees | 108,999 | 450 | area (road length: 2.63, 286,667) | 4.86 | 529,493 |
| valve caps, manholes, lights on poles | 231,672 | 525 | road length | 2.43 | 563,882 |
| buildings | 41,695 | 225 | OSM buildings | 4.95 | 206,240 |
| gutter inlets, hydrant caps, signs, signals, poles | 52,706 | 425-525 | road length | 2.43-2.71 | 131,655 |
| the survey's other points (transformers, hydrants, booths, clocks …) | 5,348 | 200-575 | road length | 2.33-4.31 | 14,199 |
| OSM's benches, bins, stands, bollards, post boxes, columns | 3,921 | 75 | OSM's nodes of each kind | 1.83-7.06 | 23,257 |
| railings, shelters, retaining walls | 4,273 | 100-125 | road length | 5.96-7.01 | 29,623 |
| heads, their poles, walkers' stop lines | 12,568 | 1,350-1,475 | OSM signalled nodes | 1.17-1.19 | 14,854 |
| the tram's own (supports, rosettes, markers, heads, bridge models) | 24,434 | 25-225 | | 1 | 24,434 |
| **all with a place** | **485,616** | | | | **1,537,637** |

- **The trees are the least known:** the register is fetched along the tracks only (`tools/geoportal.py`, cells of
  the corridor), so its whole count is not in the snapshot. By the area round the tracks they are 529,493, by the
  road length 286,667; the street trees follow the roads, the parks' the area. The table takes the area, the larger.
- **The tiles' record sections:** 5.28 MB brotli today, about **17.0 MB for the city** (the kinds' sections
  grow 3.22×). The buildings' meshes grow with the buildings (×4.95; 12.3 MB brotli today); the ground is #1149's.
- **The edge cut:** 15,146 records today, about **16,209 for the city, about 250 kB brotli**: it grows with the
  track and the signalled junctions, not with the furniture, so the browser and a server keep it whole. Buses and
  trolleybuses add their stop points and stop lines (OSM has 2,968 bus stops in Prague).
- **What the browser keeps** (#339): the edge cut whole, with the graph; the records of the tiles in its window, each
  tile a median 508 records, 95th percentile 2,042, largest 3,074, decoded into typed arrays of their places (x, y,
  z as Int32, 12 B a record: 37 kB for the largest tile) beside their ids and fields, and cached with its tile.

## What carries it out

In order; the first is the feature layer and the placement written in the one shape. New issues are opened once this
record is accepted.

1. **The record written: the feature layer and the placement in one shape** (after #1149). The record's step and its
   kinds table (each kind's cuts, lattice, drawer, and the fields the build derives from the place); the producers
   hand it their records (`features.py --city`, `city_placement.py`, `city_heads.py`, the trees and walls of
   `tile_objects.py`, the buildings' tables); a rule's record named by what it serves, and `city.junctions.json`
   naming its members by those ids; the tile's `records` section in the objects file, in the differences form (the
   `features`, `trees` and `walls` layers and the buildings' tables go into it), and `city.placement.json` format 2
   in the order of the edges; `data/truth.json` `features` becomes `placement`. The page reads both
   (`src/tileObjects.js` in its worker, `src/placementAlong.js`, `src/cityLists.js`, `src/ridePlan.js`). Done when
   every record of today's files is in it under its id and place (a check listing each difference with its reason),
   the city's page draws the same (pictures at three places), and the five lines' seeded `stops,u3` on the city's
   lists are as before.
2. **What a record stands on, decided by the build** (§3): opened as #1174 and put first, on today's feature layer
   (the maintainer, question 4; the order's step 1 beside #1145): `on` per record, its height from it; the deck rule
   calibrated on the 455 supports and a review set by rule and sample of the survey's points inside decks. Done when
   no support stands more than 2 m under its own rail without a reason logged, and the pictures at Trojský most and
   the Barrandov viaduct show the supports and the covers on the deck.
3. **The facts that place a thing in the one change shape**: `stopSigns` (126), `tramSignals` (111), `streetHeads`
   (102), `tractionPoles` (198) and `features` (1) become changes of §4 in `placement`, each with its `was`, read by
   the record's step; the review importers write that shape (`city_stops_review.py`, `signal_review.py`,
   `city_heads.py --street-import`, `pole_review.py`).
4. **The sources' own ids kept**: `geoportal.py` keeps the LOD2 and Mosty 3D models' ids and the tree register's
   (the data model §1 said it would; today a building and a tree have none, so an edit to one has nothing to hold to).
5. **Overlay packages on the page** (§4): the format, applied as a tile comes in, a rule's kind bound to its graph,
   the change list and the ghosts, stale and dropped changes, the GeoJSON export; the import of an accepted package
   into `data/truth.json` and `fact_status.py` over it.
6. **The editor's first cut** (§5) on #1107's page: pick, move, turn, remove, add from the catalogue, save and load a
   package; the drawn kinds first.

**How the open issues change:**
- **#973** (the city's feature layer): its records are the record's furniture kinds; what is open of it (the city's
  survey points fetched, `--check` against each line's file) stays, and its output goes to the record's step, not to
  a tile layer of its own.
- **#1057** (the signals and signs the page adds): each is a kind of the record (a distant signal, a contact, an
  indicator, a switch's signs and plates, a speed switch's registration, a feed section's end), written by
  `city_placement.py` into the record, named by the switch or signal it serves; the drawn ones in the tile, the read
  ones in the edge cut too. A sign hung from the overhead line names its span as `on`, decided by the build, so the
  supports leave `city.placement.json` (#1151 put them there for the page to hang its signs at each start).
- **#1058** (platforms and stops both ways): the stop points, signs, shelters with their model and the platforms'
  letters are records; the widths, sides and the walking band stay the platform's (an area of `city.platforms.json`).
  A rule's shelter is placed by the build beside the surveyed ones, so `city.placement.json` `shelters` goes too.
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

Answered by the maintainer on PR #1171: 1-4 on 2026-12-09 ("Agree with the recommended answers"), 5 on
2026-12-10.

1. ~~**A record a rule makes is named by what it serves**, not by where the rule put it.~~ **Answered:** yes. A
   contact by its switch, a stop point by its stop, a tram's stop line by its signal; only a record that serves
   nothing (a catenary pole by the rule) by its kind and place, as the feature layer names it today.
2. ~~**A stale change still applies.**~~ **Answered:** yes. A change whose record the build has moved since (over
   1 m, 10°, or another model) puts it where the editor put it and is marked stale at its place; only a change whose
   record is gone is dropped.
3. ~~**The accepted edits stay one section of `data/truth.json`.**~~ **Answered:** yes: `placement`, which `features`
   becomes, until players send packages or it passes about 5,000 facts (the five sections that place a thing hold 538
   today).
4. ~~**What stands on a deck, first.**~~ **Answered:** yes, as its own issue on today's feature layer, before the
   record is written: #1174, on the order's step 1 beside #1145, since it comes with the switch from line files to
   the city's tiles (the maintainer, 2026-12-09).
5. ~~**One lattice for the tile cut, the centimetre.**~~ **Answered:** "keep the cm records where source also
   specifies cm" (the maintainer, PR #1171, 2026-12-10): a group is on the cm where its source gives every place in
   whole centimetres, else on the mm. The mm everywhere was 7.0 % larger, the sources' places being whole
   centimetres.
