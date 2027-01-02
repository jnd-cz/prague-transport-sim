# Knowledge: data quirks, conventions, why the heuristics exist

What sessions learned and later work needs. Kept current and short; the old notes (HANDOFF.md §n, REMOTE-CHANGES.md
§n) are kept at commit 35133a2: https://github.com/jnd-cz/prague-transport-sim/tree/35133a2/docs/history. Tasks are
GitHub issues, not here.

Read first: [Coordinates and heights](#coordinates-and-heights) and [Environment (Windows dev machines)](#environment-windows-dev-machines); then the sections of what you touch. Each fact is a bold-led point under its heading; search the file for the tool, the source or the issue number.

Sections (`tools/test_readme.py` holds this list to the headings):

- [Coordinates and heights](#coordinates-and-heights)
- [Sources and their quirks](#sources-and-their-quirks): [OSM](#osm), [PID timetable (GTFS)](#pid-timetable-gtfs), [DI track geometry](#di-track-geometry), [Track heights: the archive, DI and the lidar](#track-heights-the-archive-di-and-the-lidar), [Terrain and the street survey (IPR, ČÚZK, ZPS)](#terrain-and-the-street-survey-ipr-čúzk-zps), [What the orthophoto tells of the overhead line's supports](#what-the-orthophoto-tells-of-the-overhead-lines-supports), [What the orthophoto tells of the track's surface](#what-the-orthophoto-tells-of-the-tracks-surface), [Placed objects: the feature layer (#14)](#placed-objects-the-feature-layer-14), [Street design: ČSN 73 6110 (2006, amendment Z1 2010)](#street-design-čsn-73-6110-2006-amendment-z1-2010), [Tram stops: ČSN 73 6425-1 (2007)](#tram-stops-čsn-73-6425-1-2007), [Buildings and structures (Geoportál, Mosty 3D)](#buildings-and-structures-geoportál-mosty-3d)
- [The T3 and the network it runs on](#the-t3-and-the-network-it-runs-on)
- [Heuristics that stand in for missing data](#heuristics-that-stand-in-for-missing-data)
- [Checks and what they measure](#checks-and-what-they-measure)
- [Czech tram terms](#czech-tram-terms)
- [Environment (Windows dev machines)](#environment-windows-dev-machines)
- [The test host](#the-test-host)

## Coordinates and heights

- **The city frame** (`tools/geo.py`, every tool; [decision](decisions/2026-10-29-city-frame-and-tiles.md)):
  game metres = S-JTSK (EPSG:5514) minus the Marian column (−742 806, −1 043 024); every line shares it
  (`data/lineN.json` `frame`). Lat/lon goes through ČÚZK's grid as a pinned PROJ pipeline (the grid file
  is in the snapshot, `raw/proj/`); survey data (DTM, DMR 5G, IPR rasters) is a plain shift. S-JTSK is
  9.6 cm/km short of true length, and grid north is 7.8° off true north.
  `Frame.xy` answers on 1 mm (#1618): the pipeline goes through geocentric metres, 6.4e6 of them, where a double's last
  bit is 9.3e-10 m, and that bit is the machine's.
- **The ground's tiles** (#30, 2026-11-17): 500 m squares on the absolute S-JTSK grid (`geo.TILE`, the decision's), named
  by their south-west corner's index (`e-1486_n-2087` holds the origin: it lies 24 m south of N −1 043 000). The build's
  squares and its 5 m and 25 m lattices lie on that grid, so a tile's border holds the same vertices on both sides. The
  page draws only the tiles within the fog's end of the camera and of 1 km of route ahead. A tile's normals on its
  border take its neighbours' triangles: from its own alone, a 500 m line would show where the two sides average
  different triangles. Line 37, driven every 200 m (`tools/bench/ground_tiles.py`): 31 of 106 tiles drawn on average,
  mesh arrays 32 MB of 77, lookups 21 MB of 48.
- Until 2026-10-29 each line had its own lat/lon origin and a flat-earth scale (110 574 m per degree of
  latitude, 111 320·cos(lat0) of longitude): 0.59 % short N–S, 0.20 % E–W (line 17 was 100 m short), so
  positions quoted in older notes (route `s`, x/y) are off by up to that much.
- **Layer registration** (`tools/registration.py --line 17|22`, against the DTM survey; 2026-10-29): IPR LOD2
  buildings 0.04–0.10 m, OSM buildings 0.06–0.10 m, trees 0.2–0.3 m, tree rows 0.16 m from the trees.
  IPR's hosted feature layers are stored in Web Mercator, and each was loaded from S-JTSK with its own
  datum shift: the **tree register's lat/lon was ~10 m off** and `geoportal.py` asked its service for S-JTSK
  (`outSR=5514`), which gave the shift back. **The layer was published anew between 2026-11-06 and 12-03** (its
  object IDs changed) with its lat/lon right, and the S-JTSK answer became the one 10 m off, (-6.3, -7.5) m: the
  40,711 trees fetched on 12-03 for the city's other tracks went into batches M and N 17 % on their rows (74 % for
  those of 11-06), 3,385 register trees on the survey's carriageways, seen in the free ride (#1155, 2026-12-08;
  orthophotos of Na Maninách, Rohanské nábřeží, Kardašovská). Since #1155 the register is asked for lat/lon and
  **every build of the trees holds them to the tree rows** (`tools/tree_fit.py`: a build whose trees fit the rows
  better at a shift stops). **The new publication holds a tree in several records** (fetched 2026-12-08; #1199): of
  143,500 single-point tree records 94,232 pairs lie on one spot under different `objectid`, most differing in
  `aktualizace` alone, some 2,500 more pairs 0.05–0.5 m apart; `id_strom` is no identity (none on 59,330 records,
  3,407 ids on records 10 m or more apart). The build's one plant a 1.5 m cell takes out those on one spot, and since
  #1199 two trees stand no nearer than half the larger one's crown radius (`tools/tile_trees.py` `thin`: the
  register's before a row's sample before a wood's; bushes stand together): of the 102,847 trees of data 2026-12-09a
  4,276 go (rebuilt: 98,571 trees), the pairs of trees under 2 m fall from 3,335 to 128 and the trees with another
  within 2 m from 6,060 to 251 (the woods' trees, 45,985, were put in with no look at the register's: 792 pairs under
  3 m, now 312). The tree rows and the archived DTM street points are right as
  lat/lon (asking those for S-JTSK puts them 6–10 m off: −6.24, −7.67 m at Trojanova; naming a
  `datumTransformation` makes it 170–300 m, 2026-11-05, #258). A new Geoportál layer gets measured both ways
  before use. The current DTM's JVF packages (DI, TI, ZPS) are S-JTSK natively.
- **The tree rows are lines drawn along a row, not its trees** (#649, near line 22, 2026-11-18): of the 169 rows
  with register trees along them, 104 lie within 0.5 m of those trees and 141 within 1 m, 6 are 2–4 m off and 6
  more than 4 m. The other ~1100 rows have no register trees (owners other than the city: the castle's limes),
  and nothing but imagery places them. The castle's row south of Mariánské hradby runs 2.5 m into the
  carriageway, its trunks 2.5 m behind the kerb (5 m). A row's samples near a register tree repeat that tree
  (`src/trees.js` ROW_DUP); samples on a carriageway move to the nearest other ground (ROW_SNAP).
- **Heights are Bpv** (Baltic after adjustment) in DMR 5G, the DTM survey and Mosty 3D alike: measured,
  the model tops sit 0–0.5 m over the surveyed decks (an ellipsoid mix-up would be ~45 m).
- Archived track Z is guarded separately from DI geometry by `tools/track_heights.py`; the staging
  command and evidence contract are in [the fallback decision](decisions/2026-10-30-track-height-fallback.md).
- Geoportál I3S layers are Web Mercator with absolute heights; the orthophoto ImageServer is S-JTSK.
- The track ribbon is drawn 0.20 m (bed) and 0.26 m (rails) over the profile height: rendering offsets
  to redefine with "what each height means" (M2).
- Bpv vs EVRF2007 in Prague: 0.13 m (ČÚZK's `vertoffset` in PROJ, EPSG:8357 → 5621).

## Sources and their quirks

### OSM

- **OSM** (local extract only, [decision](decisions/2026-10-23-local-osm-extract.md)): route relations
  PTv2; track ways are merged into chains split only at junctions and bridge ends (no smoothing kinks).
  Tunnels from `tunnel`, `covered=yes`, negative `layer`. OSM splits tunnels and bridges into many ways:
  heights must run along the whole chain (`chainTunnels`), or inner ends take the hill top or the river.
  Interlaced track is tagged `railway:interlaced=yes` (Letenská).
- **Switch detection** (facing only): a route node with an extra track neighbour heading forward; a
  neighbour on a track passing straight through is a diamond crossing (line 22: 16 of 33 "switches").
- **OSM maps a tram under reconstruction as `railway=disused` + `disused:railway=tram`** (Libeňský most,
  `bridge=yes`, 2026-11 extract) while the 2026 DI keeps the track; tools that select `railway=tram` miss it.
  The DI's own track there is new (inserted 2025-01-30, 24 m pieces, Z = 0).
- **OSM joins a crossing and a switch in one node** (Strossmayerovo náměstí, Palackého náměstí: nodes of 5-6
  edges) where DI has them 0.4-0.5 m apart; a node placed nearest all its tracks lies off each of them.
- **OSM draws interlaced track as one way** (#204): a `railway=switch` node at the tip (often with its number,
  `ref` 111 at Čechův most), one way both routes share, and the split where the tracks part at a
  `railway=railway_crossing` node noted "rozjezdová/sjezdová splítka" (diverging/converging interlace). Where DI
  draws the tongue, its tip lies 0.4-3.3 m from OSM's switch (Dejvice, Chotkova, Čechovo náměstí); where DI starts
  the branch 13 cm off at a record joint, OSM's switch lies a tongue (8.0-8.8 m) before it. Malostranské náměstí
  is a gauntlet with no switch: crossing nodes at both ends, the two directions interlaced for 45 m.
- **OSM roads drawn over the rails** (#344, the `railSupport` places left after the heights): where the street way runs
  onto a bridge, `ground.at` gives it the ground under the bridge, at the abutment level with the deck (Most Legií, 8-18 cm
  over the rails); a road tunnel under 60 m is drawn open at its portals' grade, so an underpass under the tram lies across
  the rails (50.0755 N 14.4303 E, 28 cm; 50.0884 N 14.4325 E, 15 cm); a road crossing the track between two of its nodes
  is linear between them (50.0707 N 14.3802 E, 7 cm). W3's ground surface (#276, #301) replaces this drawing.
- **Road tunnels have no height in our sources, and OSM forks them underground** (2026-12-18 extract, #1244): 23.8 of
  31.8 km of tunnel road belong to chains with an end at an underground fork (Blanka, Mrázovka, Strahov), so a line
  from end to end climbs to the street above there. `tools/road_tunnels.py` takes only the portals for known heights.
- **A road tagged `tunnel` under a street or a railway on a deck has a height: the ground's** (#1638, measured
  2026-12-30). The tiles' ground is the passage's own floor there, and as a tunnel's cover it held 19 road edges in
  12 passages, and an open one beside them, 0.4 to 5.1 m under it, most of them before #1638 too: Na Veselí 5.0 m, K Žižkovu 4.8, Průběžná 2.7, nábřeží
  Edvarda Beneše 2.5, Divadelní 1.6. `road_tunnels.Tunnels` lays them on it where the survey has a surface of level 1
  or above over the way.
- **OSM tags the metro's vestibules and some passages with `level` alone** (`level=-1`, no `tunnel` or `layer`; #1244):
  513 footway edges, 5.5 km, which stood on the street over them. `tools/street_graph.py` `below` reads it, only where
  bridge, tunnel and layer say nothing: four bridges carry a negative `level`.
- **OSM maps tram tracks that buses use as roads** (`highway=service` or `busway` with `railway=tram` or
  `embedded_rails=tram`; 6.5 km, #1189), and most streets with a footway mapped beside them do not say so
  (`sidewalk=separate` missing). Read as streets one may walk, they put walkers on the rails. `tools/walk_places.py`
  leaves both out where the footways hold together without them.
- **OSM's pedestrian crossings are short ways of their own** (`footway=crossing`, 2026-11 extract, #683): median 8.6 m,
  90 % under 15 m round line 23. A crossing over the tram tracks is often split into several ways: sidewalk to the first
  track, the rails, the refuge between, each 1.4-7 m, joined to the sidewalks by footways of 2-3 m. Their kind: the way's
  `crossing` (traffic_signals, uncontrolled, unmarked, zebra, marked) and `crossing:markings`, else a `highway=crossing`
  node on it; Prague's `uncontrolled` is a zebra (marked, no light). Round line 23, 2286 crossing ways: 910
  uncontrolled, 357 signals, 302 unmarked, 275 zebra, 222 untagged. Many more crossings are a `highway=crossing`
  node on the road alone, the sidewalks being the road's tags: on line 17, 398 of the 1600 crossing nodes in its reach
  have no crossing way within 12 m. The line's roads (`tools/build_line.py`) keep footway, pedestrian and living street
  ways, not `path`, `steps`, passages through buildings under other highways, nor footways in a tunnel as walks:
  round line 23 OSM has 1,600 steps, 300 paths, 400 passages and 18 indoor corridors besides, and a park's paths ended
  10-20 m short of the street they join by steps (line 23 at -650, 620). `tools/network.py` reads them from the extract.
- **The survey has no crossing markings and no lowered kerbs** (`tools/zps_layers.py`, `tools/kerbs.py`), but where a
  sidewalk or paved area runs across a track it is a crossing over it (#146): 2-26 a line under the route's centre
  line, a few with no OSM way (`tools/network.py` survey_crossings, #683).
- **The footway network round a line is a band** (`tools/network.py`, #683; `tools/walk_graph.py`): built from the
  roads within 200 m of the route, it holds together along the route only where walks run on beside the tram. It fell
  apart where OSM's footway runs on across a road or the tracks untagged (the part there cut away), where it is drawn
  on the survey's carriageway beside the sidewalk (Trojská, line 17: 140 m), where a street closed to cars had no
  sidewalks drawn (Trojská by Hercovka), and where a sidewalk ends on the carriageway with its continuation across the
  road (line 9 at Řepy). With those as crossings and walks, the largest piece holds 93-97 % of each line's footway and
  every platform but 1-3 a line is reached. No footway lies within 40 m of the track on line 37 between Krejcárek and
  Palmovka (69 m).
- **OSM has no grassed-track tag on the tram ways**; mappers draw the grass as areas over the track (`landuse=grass`,
  `village_green`, `leisure=park`: 2026-11 extract, #503). Inside the known grass spans (the maintainer's marks and
  prazsketramvaje.cz's list) they cover 3.7 km and stop 2-5 m short of a footway crossing, 5-15 m of a street's edge
  and 3-4 m of a platform: `tools/track_styles.py` `HOLE`. Switches get no hole: open ballast runs through them
  (the Depo Hostivař branch, maintainer, 2026-11-12), and one in a street lies in the street's hole. They miss 6 km of the known grass
  (Sídliště Řepy - Slánská, most of Malý Břevnov - Obora Hvězda), and some lie under our bridges (Střelecký ostrov's
  park under line 22 at Újezd), so OSM's grass outside the facts goes to the maintainer's review (`tools/grass_review.py`).
- **A platform paves both tracks at most stops in grass track**, the two directions' platforms staggered or not
  (#584, 2026-11-14 orthophoto: line 37 at Českomoravská, line 9 at s 15500). Holes on the platform's track alone
  would have drawn 1.3 km of grass on the other one, most of it the grassed-track list's stop-to-stop extent where
  both tracks are paved. Drinopol (line 22) is the exception the maintainer named, the only one they know: each platform is
  also a (replacement) bus stop, so the asphalt runs from the road across the near track to the platform, and the
  far track stays grass. Nothing in the data tells them apart (the survey maps both as `tram` there, OSM's tram ways carry
  no surface), so a track differs only where a mark says so (`trackStyles` with `track`, data `stylesBack`/`liftBack`).
- **OSM's Vltava is one multipolygon of untagged ways, its islands inner rings** (2026-11 extract, #632). The extract's
  index keeps tagged ways only, so `tools/ground_partition.py` `osm_water` reads the members with a pass over the
  extract (~10 s). The line data's `water` (`tools/build_line.py`) keeps outer rings only: Štvanice, Střelecký and
  Slovanský ostrov lie in the river there (line 17: 0.40 km² of land in its water). Weirs, dams and lock gates are
  `waterway=*` ways, most from bank to island, a few in pieces between piers (Štvanice's south channel); Čertovka and
  the side channels pass the weirs with no weir mapped across them, so the weirs close no pool (`WaterLevels`).
- **OSM `maxheight`** under the route gives underpass clearances (`tools/clearances.py`; default 4.2 m
  car roads, 2.5 m footways), applied only where the track is already ≥ 2 m over the road.
- **The city's road and footway graphs from OSM** (`tools/street_graph.py`, #16; extract of 2026-11-04, graph dd3fa0d9):
  the 866 city tiles hold 122,676 highway ways; 40,313 are roads (50,262 nodes, 59,934 edges) and 104,372 are walked or ridden
  (163,169 nodes, 205,015 edges; the cycleways closed to walkers among them for the bikes). Roads tagged `access=no` are still roads: bus and tram-and-bus streets (`psv=yes`,
  `bus=yes`, Milady Horákové's pedestrian part with the trams), so the graph keeps every road and says who drives it
  (`car`, `psv`). `highway=busway` runs on the tram's track in places: its nodes lie on the track, so a road's node
  "touching" a track counts only where a way out of it arrives at an angle (a side street ending on the tram's
  street). OSM shares a node between the road or footway and the tram way at 94 % of the crossings over the track
  (4,730 of 5,033), which keys them; the rest are known by their place. Against `tools/city_placement.py`'s roads over
  the track (its own test: a road's point within 1.2 m) the (way, edge) pairs agree at 5,014; 573 only the graph has
  (283 busways and cycleways, paths, steps it does not read), 365 only city_placement (101 bridges and tunnels, which
  cross nothing at the street's level; 131 footways ending at the track, 133 roads passing within 1.2 m of it). The
  footway graph's largest piece holds 97.8 % of its 6,482 km: the sidewalks OSM tags on the streets join what its own
  footways leave apart (#683's per-line network, from the survey, had 143-397 pieces and a largest of 4-9 %). The
  survey's sidewalks walk 714 km of streets OSM tags none on and place the walkers on 749 km of its sidewalks (both
  sides), without joining more of the graph.
- **The survey's sidewalks along OSM's streets** (#16, `tools/street_graph.py` `survey_sidewalks`, 2026-12-06): probed
  out from the street's line each side every 3 m on the sides OSM speaks of (`sidewalk=*`, or its own footway
  beside), the survey's sidewalk or cycle area within 12 m is found on 85 % of the sides OSM has a sidewalk on and on
  15 % of those it says have none and maps no footway beside; with `paved` 86 % and 24 %, within 20 m 88 % and 43 %.
  From the survey's kerb (the end of its carriageway areas along the probe, network.py's way with a fitted kerb) it is
  worse, 78 % and 32 %: the carriageway runs on into car parks and cross streets. Many sides OSM tags `sidewalk=no`
  have OSM's own footway on them (an older way of tagging a sidewalk mapped apart): 9 % of the left sides' samples and
  15 % of the right's within 12 m, so such a footway, not the tag, says a sidewalk is mapped (COVER).
- **A street's sidewalk the survey gives no place** (#1189's layer for #1192, `tools/tile_network.py` `stand_in_sides`,
  data 2026-12-14): of the 6,319 km the walkers walk, 248 km are sidewalks on a street's line (`on` 1, 101 km tagged on
  the street; 3, 147 km the survey's along it) with no survey sides, and the layer said neither which: their walkers
  walked the street's line, in its car lanes. They now stand 1 m past the outer strip of their street's lanes (the
  lanes file, the road edge of the same OSM way within 2 m of each station), both sides (OSM's side tags are not read):
  239 km; 7.9 km have no road edge of their way with lanes, 1.0 km none within 2 m. The stand-in lies 2.9 / 4.2 /
  6.0 m out (p10 / p50 / p90) where the survey gives 1.5 / 3.7 / 6.8 m. Each run says its `on` and whether its sides
  are the survey's or a stand-in; a tile's layer grows 2-5 % (four tiles at Sídliště Řepy).
- **Where the tram heads stand** (#1035, `tools/city_heads.py`, main's data and the maintainer's answers, 2026-12-06):
  the maintainer's 81 placed heads (#1068's set and #1035's) stand a median 5.5 m past the placement's `at` (where the
  tram stops) and 3.4 m out, on the tram's right but 2. In their words: "signal head on a traffic light pole, hung close
  to tracks. Or placed at pedestrian crossing together with traffic light head for the crossing", the tram's stop line
  "close to road stop sign or before switch" (#1035's comment of 2026-12-06 has the numbers per class: 46 of 54 stop
  lines fit). A traction pole carried a head once in 8 answers. Scored on the 70 answered heads in use, the archive
  survey's signal point on the right nearest that spot (within 4 m) puts the head within 3 m 44 times (median 1.7 m),
  the first try (its point nearest `at`, either side, else a traction pole) 28 (5.4 m). The survey's rule held for all
  23 answered where it had a point; where it had none, a pole at the footway's crossing the head guards (within 15 m on)
  held for 16 of 17, a pole at the 5.5 m spot for 9 of 31.
- **What carries the signal heads** (#1035, `tools/signal_carriers.py`, main's data, 2026-12-27): of 6,305 heads 778 had
  their pole in a roadway or on a track (tram 295 of 598, car 265 of 1,921, walkers' 218 of 3,786). On the orthophoto of
  April 2026 the survey's own signal points in a "road" are real poles on refuges its areas leave out (15 of 16 looked
  at, one gone), and the rule's tram spots over a lane have a real pole at the kerb 5-9 m away, its arm square to the
  track (16 looked at). The survey's 2,629 signal points beside a road stand a median 0.96 m behind its edge (p10 0.73,
  p90 1.41; TSK's rule 0.90-1.25). The maintainer's heads on arms hang up to 7.3 m from their pole. A new pole never
  goes on a paved tram bed: five of nine looked at stood where cars or buses drive. The heads with nothing in reach
  (117) are often those whose stop line lies in the junction's mouth, past the island their real pole stands on: 40 of
  the 100 tram and car heads among them have a signal of the survey's no head uses on their right, a median 7 to 9 m
  before the line (`signal_carriers.py --review`). Of 16 such drawn at random a real pole stands at 15 (all 8 trams', 7 of 8
  cars'; 5 of the cars' are clearly that approach's own, 2026-12-28). The stop lines are corrected first (the maintainer,
  the same day).
- **Stop lines set past their own signal** (#1035, `city_placement.to_signals`, `street_heads.to_signals`, 2026-12-29):
  the rules put a line at the junction's edge, OSM's or the graph's, which can lie in its mouth, past the island the
  signal stands on. All 22 tram heads with no carrier and a signal of the survey's before their line that no tram head stands on have a real pole there
  on the orthophoto (April and summer 2026). The bar painted on the track lies a median 4.1 m before the pole (15
  readable, 2.5-5.9 m); the maintainer's first 54 lines 4.2 m. With their placed heads taken out the rule lands 1.3 to 2.8 m
  from their line at the four places it reaches (9.6 to 18.9 m before), and stands one line 20 m past theirs
  (`6657426215`, their answer decides there). A level crossing tag does not say what crosses: a footway's crossing at
  Balabenka is a `tram_level_crossing` too, so the ways through the node decide. Of the 18 car heads alike 14 are clearly that
  approach's own signal; seven of those stay, their street parted at another junction's node 7 to 25 m back, before the signal.
  A pole often carries heads of several kinds (802 of 2,607), so one of another kind does not rule it out. A walkers' does where
  OSM maps no signal on the approach: `car@1343045353+>1826343255` runs out of its junction, the pole its slip road's walkers'.
  A line does not go back past a facing switch: `1040160447` by Královka would then hold the trams straight on too, whose own
  head stands 28 m past the fork.
  Cars stopped at the approach's place in `city.roads.json`, not at their head's line: 11 of the maintainer's 27 placed car
  lines lay over 3 m from it (most 23.6 m). A lane showed the light of 31 of the 47 car lines placed or moved here, now of 45
  (`city_lanes.lights`, with #1160's rule for the lanes before a junction: 3,001 lanes with a light, 106 heads on none).
  One head has one line: where it moved to the edge before the approach's own, the short lane past it kept its old line
  6 to 18 m on at three places, where a car past the line on green stopped again; that lane's `stops` is now the one line,
  outside its edge. A signal within 0.5 m past a tram's line is level with it (`SIGNAL_LEVEL`): of 237 near a line one lay
  -4 to +2 cm by the route, and its head had two lines 4 m apart; the next stands 0.92 m past.
- **Car heads' poles, the survey against the rule** (#1035, two random samples read on the orthophoto of April 2026,
  2026-12-28; 57 readable): on the survey's signal points 15 of 16 poles are real, also 8 to 10 m from a road line that
  runs in the tram's track; at a kerb (once a mast) the rule chose 14 of 41. Past 8 m from the line 2 of 8 chosen kerbs had one.
  Where the survey has the junction's signals and none at that kerb the pole is mostly not there (5 of 15 real, else 5
  of 6), which `doubt` marks: those 72 are plain posts on their kerb until a photo settles each (the maintainer,
  2026-12-28), but for two heads they hung themselves. A one-way street of one lane has a plain post (8 of 12), more
  lanes an arm (4 of 6).
- **The car and walkers' heads from OSM and the survey** (#1035, `tools/street_heads.py`, 2026-12-06, #16's graphs
  built locally): 866 of #16's 21,595 junctions are signalled (an approach's stop line is OSM's traffic signal, or a
  tram head guards it); their 2,478 car approaches have OSM's signal at the stop line for 1,500, a zebra before it for
  302, nothing for 676 (the head at the junction's node). The survey's nearest signal point on the right stands a
  median 4.6 m past OSM's car stop line and 2.1 m beyond the carriageway's edge (lanes x 3.25 m; 918 of 1,489 with one
  within 15 m): at that spot within 4 m for 871 heads. Of 2,114 signalled crossings (#16's `control` signals), 2,102
  have both ends on the footway graph (2 mirrored), 12 none; 1,804 of their 4,208 walkers' heads have the survey's signal
  point within 2.5 m of their end; OSM tags 1,123 of them `button_operated`. One OSM crossing node can be several of
  #16's crossing records: on 2-4 track edges where the edges meet (177 nodes), over a road and a track at once (100):
  a crossing's key is its kind and node. A tram's level crossing is mostly a node of its own a few metres off the road
  junction's: found along the road within 40 m, the tram heads' controller is the road junction's for 477 of 658.
- **Car stop lines where OSM maps none** (#1035, batch L's data, 2026-12-07): the 1,803 OSM maps at signalled
  junctions (its signal, or a zebra before the line) stand a median 15.7 m before the junction's node (q25-q75
  9.9-20.2): 16.0 m on main roads, 20.0 m on links, 13.2 m on minor streets. The crossing road's width tells no more
  (its lanes are mostly untagged: half its width is 3.2 m at most nodes); one distance for all errs a median 5.1 m, one
  per class 4.8 m. Of the 673 approaches then left at the node, 464 began at a node where OSM only splits the street
  into ways, 189 at another junction: the search for OSM's stop line and zebra now goes back along the street through
  such nodes (`street_graph.approaches`), and a zebra tagged only on its crossing way counts. The rest stand at the
  junction's edge (`EDGE_AT`). In the maintainer's words, the stop line "should be at the edge of the junction and if
  possible in front of zebra crossing when there is one present" (chat, 2026-12-07, relayed by #33's session).
  - Checked on the orthophoto (30 approaches, 10 per rule, 2026-12-07): OSM's lines sit on the painted ones (8 of 9
    readable within 2 m; one bike box 3 m further back). 1.5 m before a zebra was 2-6.5 m too near: OSM's crossing
    node is mid-crosswalk. OSM's own signal stop lines stand a median 5.3 m before the crossing node ahead (801
    approaches), the paint 5.5 m (`ZEBRA_CLEAR`). The junction's edge errs both ways: 5 m of paint against 13-16 m
    where the cross street is narrow; 3 of its 10 were driveways, a parking aisle and a park way meeting the
    junction's node (car heads on service roads now need OSM's signal or zebra). 246 of OSM's "stop lines" lay within
    3 m of the junction's node: OSM tags a signalled junction's node itself (`AT_NODE`).
  - Where the approach's own kerb begins (the survey's sidewalk settling within 1.5 m of its running offset) predicts
    OSM's lines worse than one distance (median error 5.9 m against 4.2 m) and is found for 210 of 667: not used.
  - The maintainer's cards (2026-12-07, 43 answered): where OSM maps the line (car/spot, car/survey) it held within
    1.5 m for 13 of 14 (one 3.7 m); at the junction's edge 7 of 10 moved, by -16 to +5.5 m (two where OSM's node is
    itself at the junction's mouth, the line at the node), 3 had no head (a side lane and a one-way street meeting a
    signalled junction unsignalled): no one distance fits, the answers are facts. All 10 heads on a compound
    junction's inner link had none (`INNER`): no head there. Car heads hang mid-arm over the lane, 2.1-7.3 m from the
    survey's pole on the right (14 answers): the facts keep the head (`arm`) and the pole (`ARM`).
- **One junction is one controller** (#16's cards, 74 answered 2026-12-07, `tools/junction_review.py`): an edge
  between two of OSM's nodes is "one junction" when one set of signals covers both, and a large junction's inner
  link may still carry a stop line (Ohrada's 56-59 m links, Kbelská's 37-51 m, Spojovací's 43 m: the facts' `stop`,
  an approach `inner` of its own junction). One-way or link edges: one junction 14 of 16 up to 20 m, 11 of 12 at
  20-28 m, 0 of 2 at 28-30 m (`JOIN_ONE` 28 m); two-way over 15 m 3 of the sample's 14 (`JOIN` stays 15 m). Of the
  named places Balabenka's edges were two junctions 7 of 8: its side arms are a merge and independent T junctions.
- **How Prague's controllers detect trams** (Pražské tramvaje, "Technika",
  https://preference.prazsketramvaje.cz/showpage.php?name=technika, read 2026-12-08; the maintainer on #33,
  2026-12-08): mostly anonymous contacts on the trolley wire, one pulse per collector: rubber PTK1 (the most common,
  99.5-99.9 % reliable), older spring ones (from the switches' blocking contacts, built for 15 km/h, they bend and
  break), a few double springs, infrared (STOD 1) or inductive sensors. A 2×T3 checks in and out twice; at a stop the
  check-in is at the stop sign, so its second collector checks in only as it leaves (Kobylisy, the maintainer). The
  contact hangs about 6 m before the sign (the maintainer on #1195's PR, 2026-12-10, from a photo of Kobylisy), so the
  first collector, 4.5 m behind the front, is past it while the tram stands (tools/junctions.py IN_BACK). It stands
  there only at the sign: 89 of the city's 598 tram heads stand less than 3 m past a stop's sign (hung at the
  platform's end), and the autopilot, stopping 3 m before a head at stop (0.8 m more short of its point), stood 1-2 m
  short of the sign with its first collector 0.3-0.8 m before the contact. With no call lit the city's page, whose
  driver called by hand only with the doors closed, waited 37 s at Nademlejnská on line 37's route; the line game's
  `held.signal` leaves such a stand out (Checks, below). A tram stops at the sign of its next stop where that lies
  within the 3 m (src/autopilot.js; src/cityTrams.js `_stopShort`, #1195). A driver standing at red with no call lit
  calls by hand after 10 s, the doors open or not, on both pages ("doors open too", the maintainer on #1296,
  2026-12-14; src/lineJunctions.js LOCK). A route that begins at the stop (a trip from it) has its
  check-in before its start: clamped to the start, it was a second contact of the group at the sign, the nearer of
  the two, which `bind` takes and no standing tram reaches (Starý Hloubětín, 26 s); such a route now puts none where
  another runs there (22 contacts of 20 controllers). The
  tram's way is told by the electric switch's setting (EOV outputs: the call goes to the direction the switch is
  locked for, or the lock itself is the check-in) or by a remote radio in the track that hears the tram's switch
  signal earlier (Národní divadlo, 200 m out, since 2011). Track circuits at three junctions of the Barrandov line;
  a contact lock on the pole where the driver turns a square key to call by hand (#1099); car loops, infrared and
  video for cars; walkers' buttons with a "Čekej" lamp lit from the press to their green. Controllers: SBH/Swarco
  on about two thirds (the right bank and Holešovice) in 0.5 s steps, Siemens/Yunex on the rest in 1.0 s steps.
- **A track two directions share** (#1218; the maintainer on #1197, 2026-12-11: one controller that lets a direction
  in only when the common track is empty, "connected to the cycle of junction at Malostranské náměstí"): on the
  city's graph the tracks of opposite directions lie under 2.6 m apart (a T3's width) for 25 m or more at one place,
  Letenská's interlaced track, 75 m (edges 639 and 645; `tools/junctions.py` `shared_sections`). Two more stretches
  of 16 and 17 m are tracks crossing at a flat angle, and one edge the timetable runs both ways is Libuš's stub
  (edge 1446, 85 m), with no head before either end: no controller, listed by the build. Letenská's entry heads are
  OSM's own: the northbound one at Malostranské náměstí's stop (62 m before the tracks close up) and the southbound
  one 1 m before them at the far end; the head of Malostranské náměstí's junction on the southbound way stands at
  the section's end, so a tram held there stands in the section. The build makes the two ends' junctions one
  controller (`j21257748`, of it and `j8399943154`). How the real controller counts trams in the section is not
  known to us; ours counts collectors in at a contact 2 m past each entry head and out 15 m past the far end.
  src/junction.js has the wire contacts (tools/junctions.py places them by default) and the buttons; the switch's
  setting, the radio and car loops are later steps.
- **A tram behind cars on its own track** (#1190, the user's answer to PR #1259's question 6, 2026-12-13): where the
  cars drive on the tram's track before its stop line (Karmelitská before Újezd), the build puts their group in
  conflict with the tram's (j21711417: 5.5 m past the tram's stop line), so the two go in different stages. The tram's
  call then cut the cars' stage to its 8 s minimum each cycle, and its own go came while the cars ahead of it stood at
  red: line 22 seed 4 stood 183 s there. One queue, the cars first (`Junction.flush`, src/game.js): while cars of a car
  group stand on our track between the tram and its head, within the call's 140 m, the controller asks for their stage
  as for a tram's and holds it while they go (30 s at most); the tram's own call waits until they are gone. Line 22's
  five seeds: held by cars 32, 113, 33, 224 and 99 s a run, then 20, 12, 9, 40 and 12; late 117 s at most, then 11.
  The AI trams ahead of ours and the oncoming ones tell their own heads' controllers the same way (the user's word on
  the PR, 2026-12-13: "add the npc trams to consideration as well"; `LineJunctions.queue`).
- **A walk across a street in segments** (#1035, 2026-12-07): of 2,118 signalled crossing records 758 lie in walks of
  2-9 (a carriageway each way, the tracks), and 792 of their ends were the next crossing's node, mid-road. The
  maintainer wants each segment's two heads (a part each way and the tracks, lit apart). The survey's areas
  (data/city.dtm.json) part a walk where an island, median or sidewalk is 1 m deep or more between the carriageway
  and track areas crossed; tracks in the carriageway with no island are one segment with it (no place to wait).
  The maintainer's 29 segment cards (58 heads): the survey's signal point near an end held (0.14 m median, 16 of 18
  within 1.5 m); with none, the head stands past the end on the walk's line, 0.87 m median past the survey's area
  (the survey's own points stand 1.0 m past), 2.26 m past the lanes' guess at the kerb (parking and the gutter lie
  outside it): `BACK` 1.0 and 2.0 m bring them to 0.56 and 1.01 m median. "Sometimes the crossing is off": OSM's
  crossing line beside the painted one, up to 7.5 m (the facts hold those).
- **Bicycles in OSM's Prague** (#16, the flags on the road and footway graphs; the maintainer, 2026-12-06: no graph of
  their own): painted lanes on 114 km of street a way, shared lanes' marks 81 km, shared bus lanes 29 km, contraflow
  lanes 5 km, one-way streets bikes ride both ways 75 km; cycleways 152 km (137 shared with walkers, `foot=designated`),
  paths open to bikes 608 km, tracks 254 km, footways `bicycle=yes` 103 km; roads closed to bikes (motorways,
  `motorroad`, `bicycle=no`) 454 km. Without the plain roads, the ways made for bikes (cycleways, designated ways,
  lanes, tracks, bus lanes) are 297 km in 723 pieces, the largest 13.1 km (4.4 %), 61 of 1 km or more; with every way
  open to bikes, 1,412 km in 3,391 pieces, the largest 64.5 km (4.6 %): a bike's route runs mostly on the streets.
- **A junction is several of OSM's nodes** (#16): nodes of three edges or more joined by an edge of at most 15 m, or
  20 m where it is one-way or a link, give 21,299 junctions in the city, 8 of them over 80 m across (the widest 142 m,
  50.13778, 14.44519); at 25 m for the one-way edges an interchange's ramps chained 27 nodes over 430 m (50.0722,
  14.5431), so a bridge's or a motorway's edge joins none. An edge with a stop line or crossing mapped inside it joins
  none either (a car may stop there): 21,595 junctions, 296 more. OSM maps one on 2-7 % of the main streets' joining
  edges under 10 m, 15 % at 15-20 m, 20 % at 20-25 m (one-way 20 % and 33 %). No source in the snapshot says where a
  junction ends (OSM's signals carry no controller's number: 7 of 4,672 a `ref`; the survey has no road markings);
  the maintainer's known large junctions (Spojovací, Ohrada, Balabenka, Kbelská) have inner edges of 35-59 m on
  primary and secondary streets, which a 15/20 m cap parts: tools/junction_review.py's cards set the cap.

### PID timetable (GTFS)

- **PID GTFS**, service date fixed at 2026-10-21. Line 22 needs `--headsign "Zahradní Město"`. Line 9 is
  built as a 9 → 10 run. Line 37 (a substitute line) has no OSM relation: built from its GTFS shapes,
  which run between the two tracks in places; the matcher prefers the right-hand track (regular
  service always uses it, `data/truth.json`).
- **PID GTFS `route_stops.txt` lists no route at stops only some trips serve** (#407): Pražský hrad and
  Královský letohrádek (lines 22 and 23), Národní divadlo C/D (17, 1, 11) and Brusnice C/D have trams in
  `stop_times.txt` but no route there. Which stops are tram stops comes from the trips of the service date
  (`tools/platform_match.py` `tram_lines`). PID's stop point is where the tram front stops: it can stand past
  the end of the platform OSM drew (Klamovka A on line 9: 38 m), or on the track itself (Pražský hrad B:
  0.6 m off the centre line).
- **PID GTFS `block_id` links through-running trips only** (older notes said it had none): on
  2026-10-21 each of line 9's 427 blocks is one 9 trip and the 10 trip it becomes, and lines 17, 22,
  23 and 37 have no `block_id` at all. `block_id` alone is not a vehicle's day; the file order is (next point).
  A two-line run pairs trips by it, never by time (#96): 195 of 200 line 9 arrivals at Nákladové
  nádraží Žižkov continue as line 10 with a 0 s gap; the old 2–25 min time window had paired 198, none
  in the same block. `tools/audit_run_timetable.py` checks a built run against the GTFS.
- **`trips.txt` lists each vehicle's day in order, across lines** (#985, the user's hint): grouped by line, then day
  type, then run. The tram trips active on a date, cut where time goes back or an inactive trip lies between, are the
  runs (`tools/vehicle_runs.py`): 482 on 2026-10-21 and on 2026-12-02 (a feed with 597 trip IDs and 95 runs changed),
  137 of them on two or three lines (9 ↔ 10 all day, 4 → 98/99 at night). Over every day type of the pinned feed,
  1,500 such segments, none mixing trips active and inactive on a date. #103 had read it per route and found it fails
  on 17 and 9: their vehicles change line. Checks that hold without exception on both feeds: every `block_id` pair
  inside one run on adjacent trips (638), pull-outs and pull-ins only at a run's ends or at 49 midday depot breaks.
  Without the order, chaining by terminus and time names the right successor for only 76 % of the joins and 85 of
  482 runs: at busy termini trams of one line do not leave in the order they arrived.
- **A line's runs in file order are its run numbers** (#985): against the real-time observation of 2026-10-30 (#26,
  `data/truth.json` vehicleRuns), 9/10's 53 runs, 23's 4 and 37's 10 in place, 17's and 22's too once the numbers
  missing from both (17: 18–20; 22: 38–40) are skipped; 140 of 142 depots agree (the other two pull out of Ústřední
  dílny and were seen as Strašnice). Network-wide on 2026-12-02 (tram.mobilnitabla.cz at 08:23 and 17:26, the minutes
  with the most trams listed (the user; its count changes minute by minute), each tram matched to a trip of that day's
  feed by line, destination, next stop and the times less its delay: 445 of 448 and 455 of 466): the depot digit
  agrees for 99 % (440, 449; the rest line 4's Radlická runs, which leave Motol, and replacements), the run number for
  98 % and 96 %, and the observed numbers rise with the file order in 399 of 403 neighbouring pairs both times. Lines 5 and 6 share one sequence, as 9 and 10 do
  (together 1–25). Runs that go on as a night line are filed after the day runs and numbered above them: 37's as 10,
  but 13's and 31's in the 70s in an order the file does not give (31: 70 goes on as 98, 71 as 90, 72 as 92).
  Against 72 h of GTFS realtime (Sun 2026-12-06 to Wed 12-09; each trip's run as the tram reports it), a day read from
  a feed released on its own day type is exact: every day-run trip of Tue 12-08 (6540) and Wed 12-09 has its run's
  number. The weekend's numbers have gaps of their own: on 11, 12, 17, 20 and 21 (17: runs 15–26 are 21–32), the same
  on Saturday (19 readings of the page) and Sunday (realtime). So `observed` holds a weekend list for each of them
  beside the weekday lists, and the list with the feed's count of runs applies (#1200): Sunday's 2307 day-run trips
  all numbered right, against 2164 by order. Night runs report their night line and 50–79 number for the whole run.
- **A run number spans a depot break; the tram does not** (the user, #985: a run that goes in after the morning peak
  and out again in the afternoon may get another tram, at the depot's choice). On 2026-10-21, 73 runs go into a depot
  and out again 3-7.5 h later (42 by op 8 then op 7), 67 at the same depot. Counted as runs of their own they would
  give 9/10 63 runs against the 53 numbers observed, 17 41 against 34, 22 48 against 41. `tools/vehicle_runs.py`
  keeps one number and cuts the run into vehicle stretches at a pull-in, a pull-out or a gap over an hour (an
  unpublished depot visit: line 4 waits 5.5 h at Radlická; 482 runs, 571 stretches). Observed on 2026-12-02 between
  08:23 and 17:26: of the runs that crossed such a cut, 67 were on other cars and 8 on the same; within one stretch
  356 kept their cars and 13 changed them: a broken tram replaced on the way (the user, #985), which no timetable shows.
- **PID `stop_times.txt` `trip_operation_type`** (pid.cz/o-systemu/opendata): 1 regular, 7 pull-out (the rows from
  the depot to the public part), 8 pull-in, 9 a positioning leg before the public part, 10 one after it. A pull-out
  often starts at the first stop outside the depot (Hotel Golf for Motol, Nad Džbánem for Vokovice, Brusnice for
  Střešovice): a depot is placed at its "Vozovna …" stop and a stop within 750 m of it is its gate. A run's depot:
  the pull-out's, else the pull-in's (275 of 482 runs have both rows, 202 more a gate; 7 pull in elsewhere than
  they left). Runs ending at an open terminus (Sídliště Řepy, Lehovec, Spořilov; evening and night runs among them)
  drive in unpublished; there the depot nearest by track is the pull-out's on 111 of 133, in a straight line on 88.
  Reversing inside a depot or right next to it is permitted (the user, 2026-12-02, #985): Motol is entered from the
  west so (Sídliště Řepy → Motol's yard 3.6 km; with no reversing at all the graph's tracks gave 22.4). A run with no
  depot in the feed at either end (5 on 2026-10-21: line 4's at Radlická and a night run) takes the depot nearest by
  track to its platforms (`data/city.depots.json`, tools/stop_depots.py): Motol for line 4, as observed in service on
  2026-12-02. Střešovice serves only line 23 (the user, #26) and is taken for no other line's run.
- **The trams' part of PID's feed is an eighth of it** (#985): every tram route, every day type, shapes kept, 52 MB →
  6.6 MB (`data/tram.gtfs.zip`, tools/tram_feed.py; today's feed of 2026-12-02: 5.0 MB). The page reads its runs in
  0.7-0.9 s, the whole feed's in 2.3-2.7 s (a worker, headless Chromium on the 4-core Linux machine). A zip the player
  loads is kept as such a cut in the browser (src/timetables.js); a day is read from the newest that covers it.
- **A weekend may leave a stop without trams for hours** (#1665): in the feed of 2026-10-21 none leaves Královský
  letohrádek towards the Castle on Saturday 10-24 and Sunday 10-25 between 06:46 and 16:03, nor Pražský hrad in the
  late morning (it looks like a diversion; the feed does not say), and all do on the next weekend. A ride by its
  platforms (the first screen's) therefore takes the first Sunday, then Saturday, on which a tram leaves each of its own
  platforms at its hour (src/timetables.js `pickQuietDay`); `game.quietDay` and F8 say which and what was passed over.
- **Weekends come in pieces** (#985): every-day trips are stored once, inside the weekday run they belong to, so on a
  weekend they are left as pull-out and evening pieces beside the weekend's own runs (Saturday 2026-12-05: 641
  pieces, 215 stitched by terminus and time to 426 runs, 63 left starting at no depot against a weekday's 5). A
  dated trip replacing one of a run is filed apart too (2026-12-14, line 2's pull-out of run 13). The stitching,
  calibrated by cutting a weekday's runs where the service changes, rejoins 81 % of the cuts right; no tram turns at a
  terminus in under 3 min (37 of 6,110 layovers at 3 min, 94 % at 6 or more).
- **Which days are in pieces follows the feed's release day** (#985, #1201): a feed lays out run by run only the day
  type it was released on. The feed of Wed 2026-12-02 has 482 pieces for a Wednesday and 641 for Saturday 12-05; the
  feed of Sat 12-05 has 365 for that Saturday and 780 for Monday 12-07. Against 72 h of GTFS realtime, rule 2's stitches
  are right for about 6 in 10 (Saturday 127 of 215 against the Saturday feed's own runs), and a day read from a feed of
  the other type gets 1 trip in 5 its run number (Tue 12-08 from the Sunday feed: 1270 of 6571). Trip ids stay across
  feeds (12-05 and 12-06 share all of Sunday's 5630; Oct 21 and Dec 5, 6688 of 7286 Tuesday trips), so a day borrows
  the run order of the release day holding the most of its trips (`tools/vehicle_runs.py` `choose_layout`,
  `src/gtfsRuns.js` `chooseLayout`; the orders kept by `tools/timetable.php`): Tue 12-08 and Wed 12-09 from the Sunday
  feed with Wednesday 12-02's order, every day-run trip numbered as the realtime reports (6540, 4019) and 1 join wrong;
  Monday 12-07, 6267 of 6560 (Monday's own 46 trips and its file in pieces even in Wednesday's feed: 560). A weekend
  order holds 12 % of a weekday's trips, so it is never borrowed for one. An order is borrowed only where it holds four
  fifths of the day (#1299): ordinary days find one of 97–100 %, the holiday days of 2026-12 only ones of 16–50 %, which
  gave more wrong joins than the feed's own pieces on each day measured (Sun 12-20: 891 against 214).
- **A night's every-day trips are filed apart from a holiday's own** (#1299): on 2026-12-24 the day trams went over to
  night lines at 17–19:30, and the feed files the night trips of 23:39–05:20 that run every day as 25 pieces of their own, leaving
  holes of 3.5–6.5 h in the runs that drive them. On tram.mobilnitabla.cz 58 trams ran all night; all 58 changeovers
  kept the car and the run number, and 18 of the 25 pieces were seen under the run whose hole they fit (7 not seen, none
  under another). So rule 2b fills the holes first (`tools/vehicle_runs.py` `fill_holes`): 298 runs become 268, a feed's
  ordinary release day has none to fill. One piece of line 99 is split between two runs, which the rule leaves apart. No car
  went from its last night trip straight on to a run of the next service day (55 of 58 not out again by 08:30).
- **How long trams wait at a terminus** (#1299; 72 h of GTFS realtime, Sun 2026-12-06 to Wed 12-09, 19,629 waits of the same
  car and run at one terminus with no depot trip between): median 14 min by the timetable, 90 % within 28, 99 % within 45;
  122 last 45–60 min and 24 longer, most of these beginning after 19:00 (two over 2 h, the next 99 and 94 min).
  So rule 2 joins waits up to 45 min first and only what is left up to 60: 811 inferred joins right and 350 wrong on
  those days, against 800 and 367 with one limit of 60 and 804 and 346 with 45 alone. Beyond 60, runs that end on an
  ordinary weekday begin to be joined.
- **The run numbers of tram.mobilnitabla.cz at another time** (#1299): its `poradi_id` is the depot, the run number
  and the home line (`85125`: digit 8, run 51, line 25), one car each through a day. Its operating day turns at about 04:00:
  asked in the morning for 00:00–03:59 it gives the coming night, and past night readings after 04:00 carry no car numbers.
- **A two-line run's `pathBack` holds both directions** of the streets the run covers twice (9 → 10
  leaves Řepy and returns to it over the same tracks: s 0–8 km and 20–28 km): the closest piece of it can be our own track. Matching
  onto another route takes the heading into account (`Route.nearestOnHeading`); plain `nearest` there
  spawned oncoming trams on our track and made two false 8 km gauntlets on line 9 (28 signals lost).
  A platform there lies as near to the back path as to the route, and goes to the back path by a hair
  about half the time: 15 stops of line 9 had a second, opposite-direction sign beside ours. The game marks
  a platform the route passes on its doors' side as `ours` and draws no other sign there, but keeps it on
  the back path, whose trams stop at it (`src/traffic.js` `backStops`, #22).
- **PID GTFS shapes are OSM's**: line 17's shapes run on the double track's midline and match OSM's midline
  to p50 0.04 m (#20); they cannot judge OSM against DI.
- **A call's transfers are its platform's, by the hour** (#894; `stop_times.stop_icons`: `Ma` `Mb` `Mc` the metro's lines,
  `Ra` `Sb` the trains). Snapshot 2026-12-14a marks the metro at 102 tram platforms and trains at 48. At 115 platforms
  some calls have no mark: those while the metro or the trains do not run, 0:26 to 4:26 and 0:48 to 4:17. A platform's mark
  within its own first and last marked call says what the feed does at 99.73 % of 94,838 metro calls and 99.80 % of 37,973
  train calls; the rest are night trams about 5:00 at weekends. The announcements read that (`notices`,
  `tools/announcements.py`). Bílá labuť has no mark on any line.
- **PID's trains** (#65): the middle part of the trip id is the train's number (`1119_52_251214` is rj 52), points passed are
  calls with no boarding and no alighting (`T…` stops, the national number without its check digit), `platform_code` is
  empty at every stop, a station is one stop point, and the shapes lie between the tracks: a corridor, not a track.
  [Railway operation](research/railway-operation.md).

### DI track geometry

- **DI's railway tracks** (#65, `tools/railway_report.py`): in the same packages, with a height at every point, some of
  them wrong, and with lifted track and double entries. Of two copies the later entry (`DatumVkladu`) is the right one, and
  every height step at a joint is in the entries of 2025-02. OSM alone says what is lifted, but its `disused` can be
  track closed for a year (the Negrelli viaduct). What they hold and what the tram's reader makes of them:
  [research note](research/railways.md).
- **DI track records** (#20): pieces from 0.1 m to a few hundred metres, ending where the next begins
  (19,227 of 20,742 ends exactly, 1,168 more within 0.5 m). Some pieces are there twice under two IDs and
  some have zero length (45 dropped city-wide); counting record ends alone, a straight track looks like a
  fork. OSM differs from DI by p50 0.13 m / p90 0.45 m at line 17's nodes, but draws curves as chords up to
  2–3 m off (Křižovnická, where the orthophoto's rails lie on DI's), switches up to 5 m from DI's forks, and Kobylisy's pair 2.5–3.3 m apart (DI
  3.5 m). DI (state 2026-09-30) lacks the track OSM maps at 50.0502 N 14.4154 E (ways of 2025–26).
- **DI's tracks at junctions** (#197): joined straightest through each fork, the 16 districts' DI is 656 tracks
  with 955 forks and 575 crossings. At a crossing the two tracks' staged heights differ by p50 1.6 cm, p90 7 cm.
  A junction is not one point: a fork's diverging end and its crossing with the through track lie 0.003–1.6 m
  apart, the ends of a junction's short pieces up to 0.5 m apart (on a 4 % grade, 2–4 cm in height), and near
  Ke Stírce a piece lies along another for 30 m under its own records (not caught as a copy: it does not join the
  same two places).
- **DI draws a switch three ways** (#204): records ending together and leaving apart (a fork of record ends);
  a branch ending on the middle of a through record that is not split there (Palackého náměstí, the branch
  19.8 m along it); interlaced track (below), where the switch is the branch's start, not where it leaves. At forks the branches' first points lie up to 0.18 m apart: the fork is their mean. OSM's
  switches lie up to 7.4 m from DI's forks along the track (Jiráskovo náměstí; the maintainer's answers of
  2026-11-03), and OSM and DI can disagree on which leg is the straight one in a curved switch (Křižovnická).
- **DI can be off the rails by more than its class** (#204): Podolská vodárna's north curve (50.0591 N 14.4195 E)
  runs 19-34 cm inside the rails measured on the orthophoto over 14 m and reads 14.6 m over 5 m (16.4 m in the
  state of 2026-09-30, the archive 16.2 m); the rails read 18.3-20.1 m over 6 m. The south curve there agrees with
  its rails within 9 cm. The track there is taken from the photo (`data/truth.json` `photoTracks`).
- **DI's fork is not where the branch leaves** (#1220): DI ends a branch with a straight chord onto the through
  track, 5-18 degrees off it at 56 nodes of the city (1.8 m long at the Hlubočepy loop, at 11.5 degrees). Read off the
  rails of the leaf-off orthophoto (flown 7 and 8 April 2026, 7 cm, asked at 5 cm; a track is two narrow lines one
  gauge apart, followed along each tram's way through the node), 15 branches with a clean curve leave 0.0-3.8 m
  before DI's node, median 1.3 m, at 14-70 m, median 20 m (quartiles 18-27): DI's node is about where the branch's
  own line, run back, meets the through track's, R tan(a/2) past the tangent point. At the Hlubočepy loop the branch
  leaves 2.0 m before the node at 17 m and is 13 cm off the through track at the node, where DI has 0. Past the first
  chord DI's vertices are on the rails (2-4 cm against the photo, the photo itself 0.03-0.4 m off the survey a
  place). The reading sees nothing in the first 1-2 m after the tangent point (the two pairs of rails overlap) and
  failed at 28 of the 56 nodes (the through track under a tram, a roof, trees). A line's own build never met this:
  it fits only its route's edges, as one curve over the node (905 route passes, none over 1 degree).
  **The city's fit** (`tools/track_curve.py` `slide`; maintainer, 2026-12-11: the best fit with under 1 degree at
  the node and 18 m at the least, 20 m preferred, the node moved back until it holds, a review card where it does
  not): the node moves back along the through track in steps of 0.5 m to the first place where the branch, held
  tangent there, turns no more than 0.5 degrees at the node beyond its curve's own turn, bends no tighter than 18 m
  in its first 15 m and moves no point past its class; and on to the first that holds 20 m within 2 m more. Two
  branches at one node (I. P. Pavlova, Palmovka): the node lies at the place furthest back and the other branch runs
  on along the through track to its own. A held direction is the track behind the end (its points held as samples
  of the curve), not a straight first metre: that pin made most of main's 44 places under 18 m. The graph's
  `nodes.xy` is the node as drawn, `nodes.di` the network's place. Four more rules, each from places that stayed
  bent (#1220): a join across a gap in DI's lines is fitted from node to node, not through the gap's own two points
  (`di_network.Drawn`; Ohrada 2.3 degrees -> under 1); a track through a node up to 0.10 m beside its curve ends its
  edges on the curve's nearest point (`OWN_NEAR`; Depo Hostivař's crossing 3.7 degrees -> none); a node of a
  through track whose branches were all fitted before it, with free ends, is not held where they put it: the
  through track is fitted without it, the node takes the curve's point and the branches are fitted again
  (`refitted`, the report's `nodes_released`: 50; Kotlářka's corner 2 m beside its switch); and a node lying
  0.05 m or more beside the parabola through its track's own two points either side is no point of that track
  (`NODE_OFF`, `nodes_off_their_through_track`: 10; Žižkov). On the network of 2026-12-11: ways turning over
  1 degree at a node beyond their curve 154 -> 21 at 16 nodes (`track_graph.pass_kinks`; the reading's noise is
  about 1 degree: Výstaviště's crossing reads 1.2 on a smooth 28 m curve), over 2 degrees 56 -> 3 (Vozovna
  Vokovice, Vozovna Střešovice, Olšanské hřbitovy: switches head to head, 2.1-2.2, kept; maintainer, #1226), over
  5 degrees 25 -> 0; places under 18 m over 5 m, read only where the whole 5 m lies on a way, 30 -> 0; vertices
  turning over 1.5 degrees beyond their neighbours 27 -> 10 (Chotkovy sady's and Kotorská's as on main); 221
  switch points slid, 751 held tangent where they are, 14 left as DI has them. The nodes still over 1 degree are
  cards (`tools/fork_review.py --city`, `reports/review/track-forks-city.json`); a tip the maintainer places stays
  (`switchTips`, the network's `tip`). A line's file keeps DI's fork for its switches' `alt` and `s`, so a facing
  switch's `alt` lies up to the node's move from the graph's (`tools/test_graph_route.py`).
- **DI draws some switches as a section** (#204): both legs as records from the tip to a joint 4-5 m on, where
  the track and the branch go on (48 in the 16 districts, Dvorecký most's of 2026-10-07 among them). The legs are
  apart only beyond the joint, so the fork of record ends lies there; the tip is where both legs start. At
  Dvorecký most the tip has the ZPS survey's switch machine cover (a small rectangle among its traffic-area lines)
  and OSM's switch (the maintainer confirmed both there). Elsewhere OSM marks 29 of the 48 nearer the tip, 19 nearer the joint.
- **The archive draws Dvorce's old connection** (#204): DI (2026-09-30) and the archive (2008-2024) have
  no track onto the new Dvorecký most (opened 04/2026; maintainer, track sources review, 2026-11-03); where OSM's new edges come within 2 m of
  the archive's old track it takes them, as a zigzag with 20° breaks.
- **Every DTM record states its accuracy class** (#204; `data/truth.json` `sourceAccuracy`, the classes of
  vyhláška 393/2020 Sb.): DI's tram axes are class 3 (0.14 m in plan, 0.12 m in height) but 7 of 10,371 in
  class 2; ZPS lines are class 3 in plan (3.2 M) or 4 (0.7 M) and **class 5 in height** (3.2 M lines, 0.35 m),
  class 3 for 0.7 M. The archive states none; DMR 5G guarantees 0.18 m (0.30 m under dense vegetation); IPR's
  1 m terrain and the orthophoto state nothing. Counted 2026-11-03 on the state of 2026-09-30, 16 districts (moved
  here from `truth.json`, #224), class: records in plan / in height:
  - DI axes (`tools/dtmp_tracks.py` `di_data()`): 3: 10,364 / 10,364; 2: 7 / 7.
  - ZPS lines (the `ZPS_KR.gpkg` files): 1: 0 / 1; 2: 1,065 / 1,065; 3: 3,226,053 / 700,785; 4: 701,195 / 21;
    5: 5 / 3,156,921; 9: 52,246 / 121,771.
  - ZPS areas (the `ZPS_OPL.gpkg` files): 2: 149 / 149; 3: 266,689 / 50,249; 4: 193,705 / 0; 5: 6 / 378,988;
    9: 15,863 / 47,026.
- **A connecting curve held at both switches keeps the radius DI gives it** (#204): its ends and directions
  are fixed by the through tracks, so widening the tolerance cannot change it; 24 places on line 17 read
  18.5-19.9 m over 5 m (Dlouhá, Strossmayerovo náměstí, Podolí, Kobylisy), needing the switches 0.5 m off
  to reach 20 m. A bend squeezed into a metre reads much wider over 5 m (10° as 29 m), so the curve fit
  measures its own radius over 2 m.
- **Near a switch the branch is the nearer track for metres** (#204, Strossmayerovo náměstí): a tangential
  branch is 0.09 m off the straight at 3 m, 0.16 m at 4.2 m and 0.5 m at 7.3 m, and DI bends the straight 0.9°
  at the switch, so over 3 m the branch reads straighter than the straight, and a 4.75 m OSM edge between two
  switches lies nearer the branch. Two switches 4.6 m apart on each track there (DI): the west track's to the
  left first, then to the right; the east track's mirrored. OSM puts the westward turn's switch on the
  east-west track 3.8 m past DI's fork, beside another switch 2.1 m away whose branch leaves the other way.
- **A resampled curve reads tighter than it is** (#204): points interpolated on chords lie inside the arc (7 mm
  on a 1 m chord of a 19 m curve, 15 mm on a 1.5 m one), so a circle through them read 19.1 m as 17.4-17.6 m
  (Právnická fakulta), and the game's three-point average with a 1.5 m resample turned a 0.9° joint into 3.7°
  at a short piece's end. Rounded to the centimetre, points 0.4 m apart read a 19 m curve as 15.5 m over 2 m.
  Radii and joins are measured on the build's own points, written to the millimetre.
- **The route the game drives is built** (#477, #276 step 2): the path and the run 60 m past both termini
  (`pathExt`, `tools/route.py`), its points as they are. Resampled every metre (until #477), the chords cut each
  point of a curve drawn every ~1 m by about a quarter of its turn: 1.0-1.1 cm on 23-24 m curves of lines 22 and
  23, 1.9 cm at a 4.5° turn on line 9 (s 15958). Read as built, the speed limits moved 1 km/h in 0-2 bins of our
  route per line and 0-8 of the opposite one, the cant at most 0.16 mm, and placement's junction edges
  (`tools/placement.py` shares the sampling) 0.3-0.5 m at three signals, 2.9 m on line 23 (s 4920) and 15 m on
  line 22 (s 14351), where a conflict sits at the rule's threshold. The run follows the drawn
  chains in the most aligned direction and goes straight on where none continues, also where a chain ends
  exactly at the path's end (it wins the walk's choice and has nothing ahead). Built against the page's walk it lies within 0.65 mm on every line (the
  millimetre rounding). The opposite track's spread to 3 m (`trackfix.js`) went with it: since the DI track it
  moved no point on any line.
- **The route's radius and cant are built** (#478, `tools/cant.py`): the radius at every metre (the heading change
  over 16 m, written as 1e9 / r) for our route and the opposite one, the cant every 2 m for ours (0.01 mm). Against
  the page's own computation the speed limits are identical on every line and the cant within 0.005 mm. At 1e6 / r
  the radius was 0.07 % off near 1500 m and three 5 m bins moved 1 km/h (lines 17 and 23), where a whole km/h sat on
  the edge; 1e9 costs 365 KB on line 9. The page keeps `radiusAt`, `cantAt` and `rollAt` as lookups.
- **DI re-enters records and keeps the old ones** (#209): the state 2026-10-31 has 1,112 records of 2025-01-30
  and 2026-05-27 (30 km) lying on records entered 2026-10-07 under new IDs, within 8.8 cm (median 0-1 cm), some
  split at other places. 967 of the old ones had zero Z, their re-entries have heights (height class 3), equal to
  the old where both had them (median 0, p90 2 cm): DI heights now reach 63-71 % of each line's path (were
  25-47 %). The old records at Podolské nábřeží run on through the new Dvorecký most junction, where the re-entries
  end at its switches. `di_tracks._latest` drops an older record lying on newer ones (1,057 city-wide).
- **Where DI leaves track joined to nothing** (#934, #988's drivable-network check, 2026-12-04; graph 40d6f444, 8 edges
  outside the drivable network, 0 after):
  - A track surveyed again beside its old record: at Nádraží Holešovice the record of 2026-08-31 runs 0.24 m beside
    that of 2026-01-20 for 37 m, its free end 0.44 m off it (the one such end over 0.2 m in the city). The old stretch
    goes and the new joins the old where it comes off (`di_network._resurveyed`): line 17 runs over it. Joined as
    surveyed, the new record's last 5 m closed its 0.27 m offset at the old node: an 18.8 m radius over 5 m in the
    loop's 40 m curve (batch I's lint). Each joint now eases from the old track's line onto the new survey over 25 m
    (`WELD_EASE`, the share's first two derivatives 0 at the joint), so the old track's direction and radius run on
    into it: the tightest radius there 37.8 m, the loop's own, and no other edge of the network moves by 1 cm
    (`tools/graph_diff.py`).
  - A branch DI ends short of its track: at Vysočanská 2.9 m short of the curve. The archive carries it on and OSM's
    ways join there, 8.9 m on; joined along the archive where it runs within 8° of the track (`_branch_gaps`). Of the
    five dead ends the archive closes in the city, OSM joins one; Smíchov's two links are OSM's disused track.
  - Pieces that are no track a tram drives, and track lying there joined to nothing, by DI's record IDs in
    `data/truth.json` `trackSources` (`droppedRecords`, `notInUse`): Vokovice's bogie track with its turntable,
    Ústřední dílny's dual-gauge test track (three axes of one track, 0.14-0.45 m apart; one kept), a 2 m leftover at
    Hloubětín's hall door; Smíchov's disconnected link (the maintainer, #934).
  - OSM has 17.8 km of depot and yard track DI lacks (Hloubětín 3.2 km, Motol 2.8, Pankrác 2.7): #1037.
- **OSM's depot tracks where DI has none** (#1037, `tools/osm_tracks.py`, in the network since graph 5aebb959;
  maintainer, #1037: OSM-only tracks are kept, fitted exactly where they meet, and where the two disagree DI wins
  unless OSM's way is the newer). OSM draws 17.9 km of `railway=tram` farther than 3 m from every edge of the network,
  17.8 km of it `service=yard`.
  - **How far OSM is off where both have a track** (`osm_tracks.py --calibrate`, every way sampled each 2 m, a sample
    within 3 m of the network; the 2026-12 extract against the network without OSM's edges):

    | OSM's kind | km of ways | samples | median | 90 % | 95 % | 99 % |
    |---|---|---|---|---|---|---|
    | street (no `service`) | 311.9 | 158,866 | 0.12 m | 0.42 m | 0.60 m | 1.26 m |
    | yard | 41.5 | 12,567 | 0.16 m | 0.56 m | 0.80 m | 1.98 m |
    | siding | 1.9 | 967 | 0.10 m | 0.31 m | 0.38 m | 0.51 m |

    So a yard track of OSM's is within a rail's gauge of DI's nearly everywhere, and a track 3 m off is another track.
  - **Joined where they meet** (`extend`, 183 edges, 18.26 km, all yard): OSM's ways are cut at the nodes two of them
    share. A segment under 60 % of whose samples lie within 1.5 m of the network, and 6 m of it farther than 3 m, is
    OSM's alone. Its end is put on the network three ways: where it leaves an edge near the edge's dead end it goes on
    from that end (33: DI draws the first metres into a hall, OSM's hall track starts at the door 4 m before DI's
    end; joined at OSM's own node this left 22 stubs of 3.9 m beside the hall tracks); at a node OSM shares with
    track the network has, on the nearest point of the edge within 3 m, the edge split there (6); else at one of
    OSM's own nodes. The end's move onto the network (2.61 m at most) is taken out of the run over 15 m.
  - **A connector that leaves DI's track at a flat angle** is never 3 m from it for 6 m: a segment left out that
    leads to a node of OSM's own track off the network is taken in (33 m: Hloubětín's west hall tracks hung on one of
    13 m, the fan behind the hall on one of 20 m, each leaving a switch nobody passed).
  - **Street track OSM alone has is a disagreement, not a gap** (3 ways, 331 m, listed in the network's report, not
    added): way 30747782 at Geologická runs up to 5.2 m off DI's two tracks for 218 m, way 476039096 in Křižovnická
    3.4 m off for 107 m (each joined as a second edge it cut a DI edge of 214 m out of the drivable network and left a
    107 m dead end), and a 5.5 m way 275 m from any track.
  - **A group OSM joins to nothing stays out** (1: 235 m at Ústřední dílny, way 462566288; no tram gets there).
  - **A switch's branch as OSM draws it** leaves its track at up to 35° over 6 m where DI's leaves within 16° over
    its look: a pass at one of OSM's nodes takes that (`di_network.OSM_TURN`, `OSM_LOOK`), only where one of the two
    edges is OSM's.
  - **The drivable-network check on it** (`tools/graph_drive.py`, graph 5aebb959: 2,582 edges, 364.4 km, 3,001
    passes): 0 edges outside the drivable network, all 358 depot runs with a way to or from a hall, every switch
    connected (the three "OSM switch, no node" findings of the network without OSM's tracks, at Žižkov and Hloubětín,
    are gone); all 574 of the timetable's shapes covered.
- **DI's scatter and joints** (#237): a curve through DI's points within 2 cm reads a 25 m radius over 2 m from scatter
  alone, so a radius is read over 5 m and only a kink over 2 m. Record ends meeting at a fork lie up to 0.5 m apart
  (their mean up to 12 cm off the straight track), some record joints step sideways by up to 26 cm (Čechův most's
  approach, 50.0934 N 14.4168 E), and two records may leave one point the same way, or a whole record copy the track
  it lies on (Kobylisy, Ďáblice, Hloubětín). The rules: [the decision](decisions/2026-11-05-track-network-from-di.md).
- **Interlaced track after a switch** (#204; `data/truth.json` `trackGeometry` `interlaced-switch`): at Čechův
  most, Ke Stírce, Ohrada–Krejcárek, Biskupcova–Ohrada and 15 more places DI draws the branch 9-17 cm (mostly
  12-13 cm) beside the track for 11-87 m from the switch's tip before the tracks part, either from a tongue it
  draws (0 to 12 cm over 8-9 m: Ohrada, Dejvice) or from a record joint already 13 cm off (Čechův most). Where
  both tracks are split into short records, their joints 12 cm apart fall into one cluster of ends. OSM puts
  the switch at the tip (5-7 m from it at Čechův most), the maintainer: "the fork starts and ends well in front
  of/behind the road junction".
- **Interlaced tracks' record ends lie within JOIN of each other** (#368): 10-15 cm apart, where DI splits both tracks
  at the same places (Nádraží Libeň: every 6-27 m over 39 m) or starts or ends the branch beside a record joint of the
  through track (Ke Stírce 11.7 cm, Čechův most 12 cm with the through track's joint 0.6 m apart). Grouped as one place,
  the node lay on the branch and the line stepped 10-12 cm through it, or the through track's records were dropped as
  copies of the branch's (two records between the same two places, within 20 cm) and line 37 ran the branch for 35 m:
  the "sideways jolts" the maintainer reported (2026-11-07). 14 such places in the network, 6 on the lines. `di_tracks._meetings`: an end
  whose track goes on in line does not meet an end beside that track, nor two joints side by side.
- **An interlaced switch splays both tracks** (#368, 2026-11-08): unlike a classic switch's straight track, neither
  leaving track continues the approach (the maintainer, on a street-view photo of Čechův most). DI agrees: 7 m past the tip
  the two tracks lie +4.7 and -8.7 cm off the approach's axis (rms 0.3 cm along it), and DI draws those first 4.6-10 m
  as one straight from the tip (the 18 tips of the network). Fitted as a straight track and a branch, the branch left
  along the through track's tilt and bent 1.2 degrees over 2 m. `track_curve` `approach`: the approach is fitted first,
  both tracks leave along it, the tongue chord's interpolated points are no data.
- **A track end walked back to its node keeps DI's record end** 1.8-2.3 m from the node (`Drawn`, `walk`): it is no
  node and an answer that frees the points around it frees it too (Čechovo náměstí: held, it hooked line 22's track
  3.5 cm in the last 0.76 m before the fork, 3.4 degrees).

### Track heights: the archive, DI and the lidar

- **The archived track heights (the `archive` candidates, 2008 records) under a structure measure what
  lies below it** (#176): at Modřany → Belárie the archive follows the embankment within 0.2 m of the
  lidar ground, then drops 6.4 m in 5 m to the street under the bridge (201.2 → 194.7 m) and climbs back 40 m on; Hodkovičky and Černý kůň are alike, Palackého most
  stays on the river bed (187.3 m) across its whole span, Hlavní nádraží's tunnel climbs 6 m to the
  street above. A track climbs a few per cent: an archive step over 10 % between points ~5 m apart is the
  archive measuring something else (`tools/track_span_evidence.py` `dips`). It starts down before the steep
  drop (Černý kůň: 4–5 % for 14 m, Modřany inbound ~8 % for 50 m), so a dip extends over the descent
  and climb above 4 % around it (#184).
- **The two directions of a line agree in the archive** (#184): over the 9806 archived axes, parallel axes
  2.5–6 m apart differ by p50 0.02, p90 0.09, p99 0.45 m; more than 1 m on 0.4 % of 64,712 samples, mostly
  structures. Where one direction leaves the other there, it measured something else: Hlavní nádraží
  +6.9 m and +6.6 m (the road over the tram), Modřany inbound −6 m (the street under), Brusnice −1.1 m.
- **Archive and DI share their heights where both exist** (#188): where the archive breaks a 500 m vertical
  radius, it equals numeric DI to a median of 3 mm, so DI cannot judge the archive's wiggles. Over 5 m bins,
  1–2 cm of noise already breaks 500 m: the 2023 lidar does so on 19.6 % of paved bins, the archive on 18.3 %
  ([vertical profile](decisions/2026-11-02-vertical-profile.md)).
- **In the tunnels and structures DI added by 2026-11-06, it does not share the archive's heights** (#390):
  numeric DI lies 0.1–0.2 m under the archive along Hlavní nádraží's Seifertova tunnel, 0.45–0.55 m under it
  in Wilsonova's outbound track, and the raw DI the import rejects runs up to 1.5 m under it through
  Malostranské náměstí. A series mixing the two at 1 m spacing steps 12–46 %, so the review answers
  judge the archive's own heights.
- **Where only the archive has a height, the 2023 terrain checks it** (#190): where a ZPS survey confirms
  the archive, the two differ by more than 1 m on 13 of 45,577 samples (0.03 %); without a survey 848 samples
  do (Malovanka 83 m, the Libeň bridge's dips to the streets, Troja's old alignment). Numeric DI agreeing with
  the archive 7 m under the terrain is a structure the terrain cannot see, not an error
  ([height fallback](decisions/2026-10-30-track-height-fallback.md)).
- **The robust smoother runs away where its radius is wrong** (#197): `vertical_profile` stops pulling towards
  points it misses by more than 0.23 m (Tukey). Where the design radius cannot follow a real sag (Malostranská,
  ~300 m, the archive and the terrain agreeing to 2 cm), it drops the whole stretch and runs 1–3 m under the data,
  not 0.3 m. Points at weight 0 do not fix a curve either: across a 40 m hold it sagged 5 cm under the straight
  grade (`tools/line_heights.py` starts held points on that line at weight 0.001).
- **DI can hump on one track alone** (#344): line 9 at Sídliště Řepy, DI's outbound track rose 0.97 m over the lidar for
  90 m while the return track 3 m beside it, the archive and the lidar under both agreed within 0.2 m. Where DI is the
  source, the archive sided with the lidar at every such stretch of the network; on a bridge it does not (the bare-earth
  lidar and the archive both lie under the deck, DI 6-14 m over them: the `structure_hint` flag). `archive_over_di`.
- **A lone height a whole metre off is a wrong digit in the record** (#1510, 2026-12-24, snapshot 2026-12-18a). At Nádražní
  (50.05587 N 14.40901 E) one vertex of the archive's as-built record of 2020 reads 194.95 m on both tracks, its
  neighbours 10 m either side 194.07 and 193.79 m. DI's records (entered 2026-03-08) end at that vertex and run
  straight between their ends' heights, so one wrong point became a hump 1.0 m high and 72 m long, the rail level for
  60 m and then falling at 44 ‰ where the lidar (2023), the survey (2021) and the surface model (2026) have a steady
  14 ‰. Of the 160,098 supplied vertices with a height, 28 points stand 0.5 m and more off the line through their
  neighbours with both the lidar and the surface model against them: 18 within 6 cm of a whole number of metres
  (1, 2, 4 and 100 m), 25 in the archive, 3 in DI alone. DI repeats four of the archive's 25; at nine others it has a
  height of its own, within 6 cm of the neighbours' line at eight (the ninth is a street record over the tunnel DI
  measured, at Kobylisy). `tools/height_vertices.py` leaves them out before the heights are staged; F8 marks them with
  a red ball. Why no ramp, bridge or portal goes with them: their grades join in vertical curves of 500 m and more, on
  a deck or in a tunnel the lidar and the surface model do not both contradict the rail, and the vertices beside a
  rejected one must lie on the ground. Two wrong vertices side by side are not found, nor one in a record newer than
  the lidar's flight where the ground was rebuilt: at the depot Hostivař (7615, -2823) two vertices of a record of 2024
  lie 0.75 m under their neighbours, the surface model with the neighbours, the lidar 0.5 m under those. Left out, they
  would have raised the depot's fan 0.23 m: `held_settled` takes the rail's offset over the lidar from the heights
  within 100 m, and that record's is the rebuilt ground's.
- **The lidar settles most held heights** (#202, 2026-11-08): where the archive and the survey disagree by over 0.3 m and
  DI has a height too, the source the 1 m lidar lies within 10 cm of matched DI at 148 of 155 bins (the archive 137 of
  141, the survey 11 of 14). On ordinary track the rail lies a median +1 cm over the lidar (p10 -7, p90 +18 cm). The
  lidar alone is no height for a funicular: Petřín's, held its whole length, took the hill's bare earth in steps of
  2-6 m. `held_settled`: held stretches over 60 m 81 -> 50 network-wide, 5 -> 0 on the lines' routes.
- **A track leaving or joining another shares its height with it while they share their rails** (#971, 2026-12-02).
  Pinned to the other track at the fork's point alone, each leg carried its own chain's curve from there: of the city
  graph's 1,018 pairs of switch legs, compared every metre while their centres run within 0.4 m of each other (the
  first 5-6 m of a turnout), 198 stood over 2 cm apart, 41 over 5 cm, 11 over 10 cm, the largest 41 cm
  (`tools/bench/switch_legs.py`). `tools/line_heights.py` `alongside` pins the leg at the far end of that stretch too
  (every 10 m back from it on a longer one): 3 pairs over 2 cm (28, 22, 21 mm), none over 5 cm, median 1 mm. What the
  first 22 left over were: an end within reach of two through tracks that met only the nearer (I. P. Pavlova, 11 cm
  between them beside it); a loop's track closing on itself, with no other chain to be pinned to (Výstaviště, Nádraží
  Braník: 7 cm at the fork); two tracks touching within their length without crossing, drawn a millimetre apart
  (Chotkovy sady, 5.6 cm); a stretch shared for 30 m pinned at its ends only. Pins every 2 m held to 5 mm asked for
  curves a little under the floor (381-470 m) and sent 9 junctions to the radius review; one pin at the far end,
  held to 7 mm, leaves 3 (427-469 m against the floor's margin of 475 m).
- **An answer that holds the radius holds the floor of 500 m, not a turnout's design radius** (#971, 2026-12-02; the
  maintainer on those three: 500 m has held so far and stays). The three were short connecting tracks pinned 6 to 8
  times in 45-67 m (Čechův most, Kubánské náměstí, Vozovna Žižkov). Where an answer holds, the solve let the pins near
  give 3 cm but kept the turnout's 1000 m between them, which no curve meets there; the solver, short of it, ended
  under the floor as well (461, 429, 470 m), and the place came back to the review. Solved at the floor round the
  place, the curve is at 500 m with the pins 0.0-0.4 mm off. Where pins alone ask for less (six in 25 m at
  50.0502 N 14.4100 E: 418 m), the pins near weigh 100 against a data point's 1 in that solve, not 1000, within their
  3 cm still: 496 m at once, where the rounds in which the tracks meet half way had gained 10 m each. The network
  after it: no place in the radius review, 3 and 14 places at junctions for review (4 and 25), the switch legs as
  they were (3 pairs over 2 cm, the largest 28 mm).
- **Where an answer discards the outliers, DI's heights that the archive's record and the lidar both contradict go
  first** (#971; `tools/line_heights.py` `DROP_OFF`, `DROP_AGREE`): over 0.2 m from each, where those two lie within
  0.15 m of each other. Left to the rounds that drop the height farthest from that round's curve, the outliers still
  in the curve drew it after them. Dvorce's loop track (three DI heights 0.25-0.5 m under both, 15-28 m from the
  switch) lost two of them and the good height after them, kept the third at its band's edge, and was built with a
  dip of 7 cm (11 cm once its first metres were held to the through track; the lint's `trackLevels` found it 0.35 m
  under the through track 6 m beside it, now 0.14 m). At the junction at 50.0904 N 14.4682 E four tracks stood 14-20
  cm over the lidar and the archive (the build before the rule) after four DI heights 25-51 cm over both; they lie 6-8
  cm over the lidar. The
  robust curve does not find such heights: at Dvorce it ran through the dip's first one and missed the good height
  before it by 24 cm. Of the city's heights 288 m moved over 1 cm, at four places, each at an answer.
- **Where the lidar lies with the survey's street under the track, an older archive record gives way from 0.2 m over
  it and 0.1 m under it** (#971, 2026-12-02; the maintainer: trust the lidar where it is close to the survey, the
  record is old and the track flush with the road). The street: the city survey's paved area at the track
  (`data/city.dtm.json`: road, paved, parking; its tram body only under track known as paved, since it lies under
  grass and ballast too), the lidar within 10 cm of it once its usual 2.4 cm over it is taken off (p10 -8.4, p90
  +14.6 cm on paved track). Calibrated on numeric DI (paved, off structures, the record older than the flight, DI not
  the archive's own height; staged 2026-12-01), DI nearer the lidar than the record:

  | the record against the lidar | the lidar with the street | the street elsewhere or none |
  |---|---|---|
  | 10-15 cm over | 246 of 356 (69 %) | 174 of 267 |
  | 15-20 cm over | 159 of 193 (82 %) | 219 of 321 |
  | 20-30 cm over | 93 of 98 (95 %) | 100 of 161 (62 %) |
  | 30-50 cm over | 26 of 26 | 53 of 53 |
  | 10-15 cm under | 775 of 828 (94 %) | 409 of 462 |
  | 15-20 cm under | 256 of 283 (90 %) | 257 of 283 |
  | 20-30 cm under | 230 of 235 (98 %) | 212 of 253 |

  With a paved area under it a track counts as flush whatever its construction is known as: a depot's yard has none
  (Vozovna Střešovice's leg from the street, records of 1999 up to 0.56 m over the lidar, the tracks 6 m beside it on
  the lidar). On the network 317 bins (1.6 km) more take the lidar, at 30 places. Vozovna Hloubětín keeps its
  archive by a step answer: the 2023 flight has the rebuilt depot's building site, 0.6-1.2 m under rails that lie
  level across the yard within 2 cm (the maintainer, #971: assumed unchanged until newer data). No such rule for
  DI's heights: counted, the lidar and the survey both 20 cm and more off DI on 598 m at 20 places, several of them
  track built about the flight's time or since (Divoká Šárka - Dědina; the maintainer, #971), where DI is the newer.
- **An archive record states its survey year (`ROK`), which says whether it or the 2023 lidar is the newer** (#539,
  2026-11-22): `DAT_VZNIK` is the database's (2008-03-10 on the 1,892 records of 1999, 53.9 km), `ROK` the survey's.
  Records up to 2022 stand over 0.5 m over the lidar on 0-1.1 % of their points (those within 1.5 m of it), records of
  2023 on 4.9 %, of 2024 on 9.1 %: tracks rebuilt since the flight. Line 9 at Bertramka: both tracks' records of 1999
  hump up to 0.83 and 0.92 m over the lidar for 200 m, the survey 0.3-0.4 m over it, the lidar level across the street
  with its kerbs, DI without heights (`NeuplnaData`); the maintainer: the track lies in the asphalt level with the road.
  Where numeric DI can judge (samples off structures, an older record 0.5-1.5 m over the lidar): on paved track DI
  sides with the lidar at 71 of 76 (the 5: one 20 m stretch at (3405, -439), a record of 2006); where the construction
  is unknown at 23 of 52 (a ballast bed on its own body, small bridges nothing marks), so the rule holds on paved
  track only. Under the lidar the same holds with a smaller margin: where an older record lies 0.2-1.5 m under it on
  paved track, DI lies with the lidar at 694 of 725 samples (within 0.1 m of it at 90 %, median -0.1 cm), and at 176 of
  184 even where the survey agrees with the archive; on track of unknown construction DI lies with the lidar too (868 of
  871; over it by a median +5 cm, p90 +23 cm, a ballast bed's height), so under the lidar the rule holds on paved track
  and on track of unknown construction, over it on paved track only.
  `archive_before_lidar`: network-wide the over side moves Bertramka (445 m of track) and one track at Letenské
  náměstí (a record of 2013 on a 1.0 m plateau for 25 m beside a track on the lidar; the maintainer, #539:
  both tracks lie at the same height there, no 1 m step); both sides 1,214 heights of 5 m in 37 places.
  The stretch takes the lidar plus the network's rail offset (+1 cm), not the offset of the heights around it: the
  archive's own are the ones in doubt, and DI's stood 0.2 m over the lidar at Sokolovská's junction (line 37), which
  set the junction's moved tracks 0.15-0.24 m over their neighbours. A track within 7 m of a stretch taken goes with
  it where its own record lies over 0.1 m off the lidar the same way: left behind, three short tracks of that junction
  had their rails 11-15 cm under their neighbours' beds (ground batch D, 2026-11-23).
  Between 0.10 and 0.20 m under the lidar (staged 2026-11-23, 3,797 samples with DI, paved and unknown) DI sides
  with the lidar at 89 %, and the street beside the track does not sharpen it (level with the track's lidar 241 of
  272 paved, falling away across it 1,743 of 1,927): no rule there. Where the survey lies within 5 cm of the record,
  DI sides with the lidar at 668 of 686 paved samples: the survey there is the same old street level, not a second
  witness, and the rule takes that case (`SURVEY_WITH`).
- **Two junctions lie on the ground under 500 m** (#358, 2026-11-08): Královka's loop arms and Malovanka, where the
  maintainer's photos show the paving following the slope. Held at 500 m, Malovanka's curves lay up to 40 cm off the 1 m lidar
  and its junction still needed 355 m (meeting points metres apart). The archive put Královka's arms 15-78 cm above the
  ground: its 12 % ground step had been dropped as steeper than any track. The tracks follow the lidar in the
  maintainer's areas, no tighter than 250 m: unlimited, Malovanka read 131 m, a 2.4 cm lidar bump over 5 m
  (`data/truth.json` radiusAnswers with `area`).
- **The heights read IPR's 1 m raster, and the ground file draws it** (the city mesh, `tools/city_terrain.py`, #276;
  the 2 m fine blocks it replaced lay within mean 0.6-0.9 cm, max 6.4 cm of the raster at the tracks at Královka and
  Malovanka).
- **ZPS track areas on bridges are not rail height by themselves** (#184): on the queue's bridges level-0
  tram areas lie p10 −1.53 / median −0.26 / p90 +0.11 m from the smooth archive. At Černý kůň they and the
  level-1 deck meet the archive within 0.2 m on both sides and carry on across the dip (198.9 → 198.2 m).
- **ZPS track areas on the Modřany embankment lie ~2 m below the archive and the lidar ground** (s 408:
  survey 198.6, archive 200.8, lidar 201.0 m; flagged `track_zps_level_unverified`), which is why the
  drawn rail there is low and wavy. The level-1 tram area over the Modřany underpass carries the
  ground's heights (194.9–195.8 m): the survey has the deck's outline but not its height.
- **Track height checks depend on construction** (#106): paved embedded/panel/setts surfaces can
  describe rail level, including a dedicated raised paved strip. Open-track outlines can describe
  ditches or embankment edges; they neither supply rail Z nor veto the archive. A generic ZPS tram
  area does not identify its material, and the panel drawing default is not evidence of pavement.
  Railway-bridge surfaces can be above the tram and are excluded. Numeric DI calibration, the
  Koh-i-noor – Slavia green-surface sample sites, and the separate drawing/survey height meanings
  are recorded in [the height fallback decision](decisions/2026-10-30-track-height-fallback.md#calibration-and-review-response-2026-11-01).
- **A DI track crossing ours measures the street's tilt there** (#538): its heights where it meets our left and
  right rail, each taken against our own rail profile at that point (on a 30° crossing the two lie 3 m apart
  along ours), differ by the cross level. Where one DI track crosses both of ours the two values agree within 2 mm
  (median), 6 mm (p90). On the five lines' 120 crossings on paved double track this is the only independent check
  of a street's crossfall: the median of IPR's plane, the survey's plane and our two tracks' slope errs 6 mm
  (median), IPR alone 10 mm and with a +7 mm bias, though the three-cornered hat gives IPR the smallest spread
  (0.2 %, the survey 0.8-1.1 %, the tracks 0.4-0.5 %): IPR agrees with the others most and with DI least.
  Sokolovská: DI 2.6-2.9 % over the gauge, IPR 5.2 %. `tools/cross_level.py` takes DI's value where it exists.

### Terrain and the street survey (IPR, ČÚZK, ZPS)

- **Sources per layer** ([decision](decisions/2026-10-30-source-per-layer.md)): the order and dates are in
  `tools/sources.py`; every built file says per list where its features came from (`provenance`, `fb`).
- **The survey's medians** (Dělící pás, 010000001503, #555) carry no surface, and some are mapped twice: of line
  22's 31 within 40 m of the route, 8 lie mostly under a `tram` area (the tram reservation between the
  carriageways), 6 on `road`, 15 alone. Read since #555 as `median` (raised like an island, green where OSM's grass
  covers it: `tools/zps_medians.py`), they fill strips the page drew as sunken terrain: Modřanská's middle (line 17
  s 4370), Bělohorská beside the track (line 22 s 4160). Where OSM maps the divided road as one two-way way, the
  cars' fit took one carriageway and laid the other direction's lane in the gap or the opposite carriageway; it now
  spans both and divides at the median (`src/traffic.js` `_fitRoad`, `laneOffset`).
- **IPR 1 m terrain** (`tools/ipr_dtm.py`): bare earth from the 2023 lidar, one 2 GB BigTIFF (tiled,
  LZW). Its cell centres sit 0.72 m / 0.61 m off the S-JTSK metre grid (sampled bilinear, never copied);
  it states no datum, and measures Bpv (+0.016 m over the ZPS street lines on line 17, ±0.03 m against
  DMR 5G per line, checked on every city mesh build: `dmr5g.datum_check`; a Bpv / EVRF2007 mix-up is 0.13 m). It has
  no covers over passages (underpasses, culverts: bare earth shows the passage). The lines' 2 m fine blocks took DMR
  5G near OSM passages, which kept the covers (the passages rule, gone with them, #510); the city mesh keeps IPR
  (#428): a street or track over a passage is a deck in #276's partition. The rule also took roofs, garages, building
  interiors and proposed tunnels (decision record 2026-11-05, "No passages rule").
- **Terrain under 170 m is no ground** (`sources.TERRAIN_FLOOR`, read by every terrain source; well under
  Prague's lowest point: maintainer, 2026-11-09). IPR's
  image (35,001 x 26,001 cells) holds 660,025,394 cells of 170.73-421.15 m and 250,035,607 of its declared
  no-data, -3.4e38 (GDAL_NODATA tag 42113, `NoDataValue` in `dtm_1m.tif.xml`): the counts of its own statistics
  (`.aux.xml`), no cell of 0.00 m, none under the floor. The 5,739,063 cells of 0.00 m found in #325 are the padding
  of its 128 m tiles past the image's south and east edges (274 x 204 tiles hold 35,072 x 26,112 cells): a reader
  that decodes whole tiles crops them (`IprDtm.cells` checks the bounds, `tools/bench/terrain_city.py` and
  `tools/city_terrain.py` crop). IPR has ground over the whole of Prague (OSM relation 435514, 496.2 km²) and
  164 km² beyond, its no-data no nearer the limits than 47 m (a 10 m sample; 1.5 km in the median): the city
  terrain needs no fallback (#428). DMR 5G has real cells under the floor: line 17's 10 m grid holds 57 cells of
  163.1-169.8 m at Troja (50.1139 N, 14.4290 E, 334 m from the track), a pit in the 2009-2013 lidar (Trojský most
  and the Blanka tunnel were built there 2010-2014), where IPR's 2023 lidar reads 180.1-187.0 m: the floor fills
  them from their neighbours at line 17's next `build_line.py`.
- **IPR's 2023 lidar has pits in the streets** (#867): a few metres across, vertical sides, flat floors 1-14 m down,
  in the survey's level-0 roads and sidewalks, where DMR 5G (2009-2013) has level street: open excavations or shafts
  at the flight, most likely. The scan of 2026-11-26 (the five lines' tiles, data of 2026-11-23): 30 road and sidewalk
  pits the ground showed 0.5 m or more deep (Táboritská 3.7 m, Platnéřská 3.1 m); of the roads' and sidewalks' pits
  2 m or more deep, 30 of 34 are absent from DMR 5G, while the 'paved' areas (yards, forecourts) hold real sunken
  parts too (22 in both lidars). `tools/ipr_pits.py` fills those under the streets from their rim (its docstring has
  the rule; only where DMR 5G is level: the maintainer's answer 1 for the paved ones, every street class since batch E,
  whose first build filled the garage ramp on Na Vápence, one of 20 road, sidewalk and parking pits in both lidars;
  those off the survey stay, answer 2) into `data/ipr.fills.json`, which every `IprDtm` reads (`fill`;
  `city_terrain.read_ipr` too): 252 pits, 3,779 cells on the five lines' survey of 2026-11-27. `dtm.py` and `open_track.py` run before the fills in the
  build and read the raster as it is (`IprDtm(fills=None)`). `tools/bench/street_pits.py` counts what is left: in the raster as read (0), and as holes in the written ground, a
  road's or a sidewalk's pit whose ground lies 0.5 m or more under its rim's plane and under the low side of the
  ground round it (ground batch E, 2026-11-27: 66, none of them a pit the rule fills; off the street 37, stairs or
  a wall 11, the survey's level apart 7, in both lidars 7, a rim on no plane 3, no rim 1). Against the rim's plane
  alone it counted 404, three of them filled pits at a wall's or a slope's foot, where the plane lies between the
  top and the foot and the ground, held to the foot by the survey's wall lines, has no hole. Of the
  scan's 30 and the two at a kerb (Bělohorská 13.9 m, Škrétova 5 x 13 m), 26 fill and 6 stay: five mostly, or deep
  only, off the survey ((-5192, -1347) 12 x 9, (-592, -248) 48 % in the sidewalk, (1202, -8833), (-793, -8952),
  (4886, -3115)), one where the survey's own outline lies 1.2 m under the rim, near the pit's floor ((2005, -2299)). Many
  more street pits stay with their reason in the file's `kept`: a rim on no plane (kerbs, terraces: 547), the survey's
  level apart (185), no rim of their class (114).
- **IPR's raster ramps under a deck's end** (#996): the lidar sees no ground under a deck where it lands, and the
  raster joins the street under it to the ground beyond the deck's end. Slánská's road bridge, line 9 (-8265, -1438):
  from the street's 340.3 m at y -1433 to the approach road's 346.5 m at -1443, 5 m into the road under the bridge,
  where the survey has the road and its sidewalk at 339.3-340.8 m up to the abutment and DMR 5G 339.8-340.1 m; the
  ground followed the raster, a hump in the road (the user's note of 2026-11-22, which #824's rule against the raster
  could not see). Of the survey's level-0 street outline points on the five lines, the raster stands 1 m or more
  over 1.0 % in the open (20,000), 9.5 % under a deck 0.5-2 m in from its edge (504), 7.8 % 2-5 m in (745), 2.1-2.5 %
  deeper. `tools/ipr_pits.py` cuts such ramps on the streets to the level their rim gives, where the survey agrees,
  into the same fills (data of 2026-12-02: 421 class parts under decks, 83 cut, 2,077 cells; kept as the deck's top
  229, a cover or a bridge IPR kept, the share of the street under the deck 1 m or more under it 0.0-0.6 there and
  0.86-1.0 at the ramps; the survey's level apart 77; no rim 32). DMR 5G is no check there: at the 83 cut ramps'
  highest cells it stands 1 m or more over the survey at 39 and within 0.5 m at 23, a ramp in the older lidar too. A
  ramp stays where the raster has the street round it high as well: under the railway bridge at Nádraží Libeň, line 37
  (5959, 688), its rim at 204.0 m and the survey's street at 202.9-203.5 m. `tools/bench/deck_ramps.py` counts what
  is left: on the published ground of 2026-12-02 48 places the rule cuts stood 1 m or more over the survey, up to 9 m.
- **IPR's raster falls away before a deck's end** (#733), the other way round: it has no bridges, and it joins what a
  deck spans to the street beyond its end with a slope that begins up to 9 m out on the street. At Pod Jezerkou,
  (1608, -3558), the street stands at 205.9 m up to the deck over Botič, an upright abutment and wing walls under its
  end, and the raster falls from there to 202.5 m in the last 3-4 m. The survey has both heights at every corner of
  the deck's end: the street's edge (`Hranice dopravní stavby`, `Hranice stavby`, 205.7-206.1 m) and the bank's
  (`Hranice přírodního a polopřírodního`, 202.5 m). Three steps took the lower one, each from the raster: the corner's
  height nearest the raster (`tools/dtm.py` `ring`), the street surface where the raster stood 0.3 m or more off the
  survey (`tools/survey_street.py`), and any street corner within 1.5 m of a deck and 2 m over the raster
  (`tools/ground_mesh.py` `off_the_deck`, right under a deck, #761, #824). IPR's surface model, which has the bridges,
  has the street at the deck's height along 7,994 m of the decks' edges, at 405 ends; the ground drawn on the data of
  2026-12-14 stood more than 1 m under it along 2,260 m, at 244 ends, and more than 2 m along 1,679 m. Now a corner
  whose own ground comes up to the deck stands at it, by the survey's heights (`dtm.landing`) and once more by the
  decks as built (`dtm.meet_decks`: at the ramps onto the viaduct by Florenc the survey's line along the joint has the
  heights of the street under it alone), `tools/ipr_pits.py` fills the fall in the raster (`falls`), and a street that
  comes to the deck at its height keeps it (`ground_mesh.lands`, `ground_mesh.yard_at_deck`): the ground is solid up
  to the deck, its face upright under the deck's end, rather than a deck of ours laid over the slope, and cars,
  walkers and the drawing read the one ground. The bridge models' tops go under it with it: they stay out where the
  ground lies more than 1.5 m under them (`tools/tile_bridges.py`), the jagged pieces at the decks' corners. A fall
  the surface model has too stays, the sunken car ramps by Hlavní nádraží among them.
- **A stream's piece under a deck has the deck's height in the survey** (#733): the survey cuts the water at the deck's
  edges, and the piece between them shares its corners with the deck alone. It was drawn across the street and the
  tracks, by Na Groši over the Hostivař brook 2.4 m up. `dtm.streams_under` gives such a piece the level of the open
  stream it joins. The planters in the deck by Divadlo pod Palmovkou are drawn twice, green at the deck's level and
  water under it: that water is Rokytka's.
- **The survey has a bridge's abutment as a footing** (layer 010000018303 `Patka, deska, monolit, pilíř`, no area of
  the world: a gantry's base in a road too, #548): at Slánská its outline runs along the sidewalk's back edge at the
  street's 339.4-340.8 m and along the deck's end at 346.7-346.9 m, 2.3 m apart, railings on its top at 348.1 m; no
  `Zeď` stands there. `tools/dtm.py` keeps the footings within 6.5 m of a deck as `footings` (line 9: 90, 17: 72,
  22: 64, 23: 38, 37: 114), and `wall_lines.deck_lines` makes the side of one under a bridge's end (within 5 m of the
  edge where the deck lands on ground at its own level) that stands 0.7 m or more under the deck, with the ground
  beside it at its height, a wall line: the ground stands at the street up to it. Not every structure outline: under
  the Magistrála by Hlavní nádraží they made 365 m of stretches and pulled a car park on a wall's top (#788) down to
  IPR's raster under the deck. Nor every footing's side: much of a footing's outline is buried. Of the 1,106 m of
  runs under the five lines' bridge ends, 777 m have IPR's raster 1-2 m out of them within 1 m of their height;
  Krejcárek's south abutment (line 37 (3981, 389)) has its outline 1-3 m under the approach road and the green over
  the lower road, and taken whole it stood as a block 3-4 m high across the road at the bridge (6 of its 71 m stay).
- **ČÚZK DMR 5G**: bare-earth lidar (embankments over underpasses are in it), 2 m TIN raster; the coarse
  10 m grid of a line, and the city mesh's fallback inside the city where IPR has no data.
- **Prague DTM / ZPS survey** (street areas, kerbs, points): every district a line's 80 m corridor touches
  (`tools/dtm_packages.py` `DTM`, `--check` recomputes it from the OSM district boundaries). The hand-made
  lists before #125 covered under half of line 22 (no Praha 1 or 6) and missed line 17's Troja and Libuš,
  with Trojský most. Its vertices are far apart (big river triangles), so terrain is lowered vertex by vertex under surveyed areas.
- **`lineN.dtm.json` areas keep their holes apart** (`r` the outline, `h` the holes: 958 of line 9's 9,336
  areas), and **some outlines cross themselves** (22 on line 9, among them the 27,644 m² carriageway of
  Seifertova). The game triangulates both as they are (`src/terrain.js`); a tool reading them with shapely
  takes the holes and repairs the ring (`make_valid`), or it loses the area: dropped, Seifertova's carriageway
  hid the Vienna-type stop Lipanská A (#22, `tools/placement.py` `Survey`).
- **An outline along a retaining wall takes the wall's top and foot by turns** (#147): the area's
  vertices coincide with the wall's 3D lines (`Hranice stavby`, ground level), whose heights alternate.
  Beside the tram embankment at Belárie (line 17) the tram area's edge read 195.8 / 199.7 / 196.8 /
  200.3 m with the terrain at ~198.5, and two points took a footbridge's 202.7 m, listed on level 0 and 1.
  `dtm.py` `despike`: on surfaces driven or walked on, a point more than 1 m off its neighbours' median
  (and steeper than 1:5) takes the height along the outline, but only where the terrain agrees with the
  median better than with the point: an outline that really runs on two levels (a riverside walk under
  the street wall) keeps the points the terrain confirms. Without the terrain check the rule lifted
  Novoměstská náplavka's walk 6 m to the street. Line 17: 1,595 points, line 22: 693
  (`provenance … vertexHeights.spikes`).
- **The survey's ground level against the lidar** (#446, `tools/bench/survey_ground.py` on main's data of
  2026-11-08r): at the 2 m stations of DI's and DTMP's tracks under open sky in paved level-0 areas, IPR lies within
  0.3 m of the top of rail at 96.8-99.3 % per line, the survey at 81.9-91.8 %. Whole areas steadily off IPR are few but
  can be large: Kabešova's street block on line 37, 14,600 m², 1.75 m under IPR, DMR 5G and DI's rails, from its own
  ZPS lines (#446). `dtm.py` checks level 0 against IPR 1 m inside the outline: the line's coarse 10 m grid read
  Divadelní's deck (192.99 m) over the road 5 m below it and threw that road out. What tells survey from lidar
  (`tools/zps_ground.py`):
  - **Bare earth leaves out small things.** Planters, raised beds, light wells and short flights of steps sit off
    the lidar but are surveyed right: on line 37, 94 of the 158 areas DMR 5G would have moved were under 10 m². Only
    areas of 100 m² or more, with a point 1 m inside at two thirds of their corners, are judged.
  - **The survey's dates say nothing about change**: line 37's areas that fit IPR mostly carry `DatumZmeny` of
    2025 (3,777 of 4,522), from bulk edits. OSM's construction sites (`landuse` / `building` / `highway` =
    `construction`) mark ground that changed since the lidar: three lawns at 50.0906 N 14.4666 E sit 1.5-1.75 m over
    both lidars.
  - **A ground-level outline that shares its lines with a deck carries the deck's heights**: under Divadelní's
    deck the road's corners read 193.2-193.3 m at 11 of 16, the floor's 187.6-187.8 at the rest, both levels on the
    same line; a height an upper level's line has at the same place, over 2 m above the area's ground, is the deck's.
  - **What neither the rails nor DMR 5G decide** (19 areas on the five lines, the maintainer's answers of 2026-11-10 in
    `data/truth.json` `surveyGround`): mostly courtyards, where the orthophoto shows little and there is no street
    view, given to the lidar (13), and greenery outside, raised beds and shrubs, given to the survey (6). Their rule
    (`heldRule`): a courtyard (OSM buildings within 60 m in 12 of 16 directions) to the lidar, greenery outside to the
    survey, paved outside to the lidar; it matches 14 of the 19 answers.
- **The survey's decks take the heights of the lines they share with the ground** (#445, `tools/zps_decks.py`,
  `tools/bench/decks.py`). A level-1 outline that runs along a wall or a portal takes the wall's foot or the
  underpass's floor from the same 3D line: on the Krejcárek viaduct (line 37) 53 % of the level-1 vertices within
  12 m of the route lay over 2 m under the rails, a tram area ran from 208.19 to 228.41 m; at Divadelní five of the nine
  pieces over the underpass sagged to its floor at the portals. Where the rails, Mosty 3D and the survey all exist,
  2 m under the structure parts them: of the vertices within 1.5 m of DI's and DTMP's raised rails (1,033) three lie
  over 2 m under the model's top, of those over 2 m under the rails (612) one lies within 2 m of it. Under the rails
  the deck's own vertices sit -1.0 to +0.5 m (the surveyed bed under the ballast on Krejcárek, 0.73 m), the model's
  top up to 1.7 m over the deck (parapets). A deck's vertex more than 2 m under its structure takes the structure's
  height and the offset the deck's own vertices keep from it. Where no vertex of a deck is on its structure, the area
  lies inside the model with the ground's heights (Výtoň: the railway and its walkway on Železniční most's land span
  carry the street's 192 m under the model's 197.5 m; the maintainer: three levels, the railway and its walkway on top) and
  takes the model's top. Mosty 3D's edges and the survey's outlines part by up to a metre: of the vertices left on the
  ground beside a model's edge on line 37, 223 of 246 lie within 1 m of a face. Under a deck the floor is the lidar's
  (smoother and believable, #445; the survey's level 0 runs 1-2 m under it in a 64 m covered passage on
  line 9, too few cases for a rule). Walkways keep 2.2-2.3 m clear (the maintainer, from street view of the passages).
  One survey area can span several structures: Libeň's railway areas (line 37) lie over separate viaducts side by
  side at about 205.7 and 212 m and sloped 7 m across the gap. Between the nearest vertices of two levels Libeň's
  rise 62-1404 %, a deck sloping along one structure 2-7 % (Most Legií's road: 2.9 m over 139 m, vertices only at
  its ends); over 25 % the area is cut along the model, one piece per deck. Mosty 3D models a slab's top and its
  underside 1.2 m apart, and Libeň's railway areas lie about 1 m under the top: a piece keeps its offset from the top,
  the nearest face flipped between the two.
  The rails, not our track profile, check the decks: `line_heights.py` runs after `dtm.py` and reads its sidecar.
- **Where neither Mosty 3D nor the rails are, IPR's surface model checks the decks, and an outline's runs on another
  storey take the deck's own plane** (#1018 step 3, `tools/zps_decks.py` `Surface`, `storeys`;
  `tools/bench/deck_planes.py`). The surface model (#1052, 0.13 m high) is read 1 m inside the area at each corner,
  under no OSM building, survey roof or register tree (a 4 m crown); it gives a deck within 0.11-0.23 m, so a corner
  within 1 m of it is on it. One further off, under or over, takes it and its deck's offset only where the surface runs
  on from the area's nearest corner on a structure (30 m at most) without a step over 0.5 m in a metre: under a higher
  bridge it climbs that bridge's edge (lifts of 19-27 m without the walk, a sidewalk under the Chotkova ramp at Klárov,
  line 22). The walk starts at a corner the surface sees at its height (within 1 m), and one that comes down walks
  from its area's own level (within 2 m of the area's median): by a bridge's edge on line 17 (-840, -1190) the surface
  reads the quay 1 m inside corners Mosty 3D holds on the deck, and a walk from them brought a notch down 8.9 m.
  Raised rails yield where the surface stands over 1 m above them (Hlavní nádraží's ramp beside the tram's cutting,
  line 9: its edge pinned to the rails at 201.83 m under the ramp's 203.4-204.4 m, a tent across it).
  The surface cannot see a deck under another one: there the outline tells. Neighbouring corners more than 2 m apart
  and steeper than 25 % (the split's GRADE) are a step; runs between steps on one plane are a storey; the longest
  storey along the outline is the area's, and the other runs take its plane. Hlavní nádraží's ramp (road 1258; the
  maintainer, #1018: a smooth ramp to the junction over the tram track, a one-lane connector under the Magistrála's
  bridges) kept two corners on the Magistrála deck's edge at 208.2-208.5 m, 3 m over its own within 2-3 m; they now
  meet the connector's 204.8-205.2 m. A run stays where the move cannot be: down to the storey below (a longest storey
  on the ground with a higher one beside it); more than 2 m under IPR's ground (on line 9 four such lowerings went
  2.3-5.5 m under it, the surface agreeing with the old heights within 0.4-0.6 m; Národní divadlo's bridgehead: a
  sidewalk's two corners on the street at 193.3 m, six by the quay at 188-189 m); over the surface by more than 1 m
  (Výtoň, line 17: rail areas on the 197.5 m deck would have gone up to the truss's 207-210 m, the surface 197-205 m;
  a deck on line 17 9 m up over corners the surface sees on the ground); or where the surface sees the run's heights
  and not the longest storey's. Beside or under another deck the surface sees that one over the run and the area's own
  storey where it is open, and the run moves: the ramp's two corners, Libeň's rail areas whose edge took the next
  viaduct's 210 m. On the five lines (lines 9, 17, 22, 23, 37): the areas whose outline steps between storeys went
  from 26 / 17 / 5 / 5 / 14 to 5 / 12 / 2 / 1 / 8, each one left held for one of those reasons; the surface moved
  108 / 93 / 49 / 21 / 75 corners (the lifts a median 2.4-4.4 m) and kept 224-719 for a step on the way; the runs
  moved 182 corners in 49 areas. Deck corners more than 2 m under the surface in a deck with corners on it went from
  442 / 824 / 499 / 267 / 348 to 390 / 762 / 481 / 264 / 261; of line 9's left, the most are whole areas on one level
  under something the cover misses (a paved area's 16 corners all at 196.5 m by Národní divadlo, the surface
  200-205 m over it) and corners of the decks there beside the theatre, not a storey under their own.
- **A deck the survey does not draw under a car road is invented from the surface model, and a road OSM tags no bridge
  stands on the deck that carries it** (#1018, `tools/zps_decks.py` `invent`, `tools/network.py` `deck_stretches`,
  `src/traffic.js` `_deckFn`; `tools/bench/lanes.js`). Hlavní nádraží's ramp by the station (line 9, OSM's
  primary_link 121249695, no bridge tag; the maintainer, #1018: a smooth ramp to the junction over the tram track):
  along its centre line the surface model sees one slope, 205.0 m 20 m in to 202.7 m 56 m in (5.8 %), the terrain the
  cutting's floor (197.7-198.5 m) from 34 to 48 m. The survey's deck covers it to 40 m; past that it draws the cutting
  under the road, and the cars stood on the ground: a car's drive dropped 7.5 m into the cutting and back. A deck is
  invented where along a car road the surface model stands more than 2.5 m over the terrain and over what the survey
  draws at level 0 for 3 m or more, runs on without a step and meets the terrain within 0.5 m within 4 m of each end
  (the abutment smears over the 1 m cells: 0.61 m over it 2 m past the cutting, 0.05 m 4 m past): the road's width
  there at the surface model's profile, averaged over 3 m either side (its 1 m cells see joints and cars: 4.5 % for
  2 m, then 10 %), shifted by an offset blended straight from the abutment, 4 m before the road leaves the ground, to
  where it comes back: the survey deck's offset there, else the street's (the survey's level 0 where it lies on the
  terrain, else the terrain: the ramp's end has the connector's road drawn 2.9 m under it, going down into the
  cutting). The survey's road deck along it gives up the road's band and its corners over the road within 1 m of the
  profile take it, unless it draws the whole road's deck (Národní by the theatre). At the ramp the survey's deck runs
  0.45 m over the surface model, its street before the bridge 0.35 m, the street after it 0.1 m, while the surface
  model along the lane falls a steady 7-9 %: with the survey's deck as drawn and the offset dropped in its last 5 m a
  car fell 17-22 %, now 10-11 % (the check's 12 %; the sister ramp, on a deck the survey draws whole, 10.4 %). Lines
  9 / 17 / 22 / 23 / 37: survey decks cut 1 / 3 / 0 / 0 / 0, corners moved 5 / 6 / 0 / 0 / 7. Without the level-0
  test it invented 4-10 a line, the surface 0.1-1.5 m over the terrain's median (culverts the survey draws the street
  across); with it 1 / 2 / 4 / 4 / 4 (lines 9, 17, 22, 23, 37: the ramp, 173 m² with the band its survey deck gave up;
  Svatovítská over the railway by Hradčanská on lines 22 and 23). The cars' network then puts a road OSM tags no bridge
  on the deck where the deck stands 0.3 m clear of the road's own surface for 2 m or more and meets it within 1 m
  where the road comes on or leaves (within 6 m of the deck's end), of overlapping decks the one nearest the road's
  level. An end without that join is the road's own end, where a road meeting it runs on over a structure (a bridge,
  or a stretch of its own carried past that end). With 2 m and single samples, line 9 had seven, two of them a deck
  1.9 m over a junction; with 2.5 m clear, the ramp alone, its sister's deck 0.6-1.3 m over a parking area sagging
  under the lidar left on the ground; with 0.3 m and one join, five, Kartouzská by Anděl among them (the viaduct's
  deck comes down to the street along it, 4.4 m over its end, where the street goes on on the ground: the cars
  climbed 22 %); with the neighbour's test three, the two ramps and the road on from the viaduct's bridge to the
  Mrázovka tunnel's portal at Anděl (its first 4 m over the road under it). The page stands
  its cars on the deck nearest the span between those heights, eased onto it over 8 m from each end, a deck near the
  span 10 m past the ends (the road ends where its junction's connector runs on over the deck), and on the span where
  no deck is (never under the street).
- **One structure, one surface: a way over a structure's decks gives all their corners one profile** (#1018,
  `tools/zps_decks.py` `align`, after `invent`; `tools/deck_drive.py` drives every car road and tram track of the city
  over the decks every metre as the page reads them). Each survey area of a structure (carriageway, tram bed, sidewalk,
  edge strip, the bridge's outline) carried its own corners: the pieces of one bridge stood 0.3-1.3 m apart and single
  corners stuck out up to a metre (the Magistrála at Těšnov, the corners 0.3-1.3 m under IPR's surface model unevenly; on
  the Barrandov tram viaduct the tram bed and the strip beside it 0.5-0.9 m apart either way while the surface model has
  them flush). The page's flushDtm lays only our line's OSM bridges within 8-15 m of the route. A track's profile is its
  rails (DI's surveyed axes; a track reads only decks within 1 m of them: Těšnov's tram runs at 185.6 m under the
  Magistrála's flyover at 191.9 m); a car road's is the surface model's lower quarter (its 1 m cells see the traffic),
  smoothed, at the survey's level (a straight line through what the way's own decks keep from the surface: a rolling
  median kept the crumple). Car roads are profiled along chains of ways of one name going on straight (OSM splits the
  Magistrála at Těšnov into ways of 40-120 m, which met 0.63 m apart fitted apart; a link leaving it straight on is not
  it). A corner takes the profile of the nearest way that drives its deck, within 10 m along of where it drives it
  (the deck read, and any within 0.3 m of it, as a bridge's outline under its carriageway): by Hlavní nádraží the
  Magistrála's outline slopes down along its edge to the link leaving it, and took the link's corners 2.2 m up, or
  sank the Magistrála 5 m. A way stays on the deck it is on while that deck stays within 0.5 m. The band of a way where
  no deck of its storey is, over a drop of 2.5 m or more, becomes a deck (`inv` 2). The city's own survey
  (`dtm.py --city`) had no roads, so neither `invent` nor this ran on it before; it now takes the city's OSM roads
  (`city_osm.city_roads`).
- **A bridge's whole surface is fitted from its rails, a road bridge extruded from its ends** (#1018, the maintainer,
  2026-12-07: one owner lays track, road and sidewalk together; `zps_decks.align`, `_extrude`). A track's deck takes
  the solved top of rail (`city.heights.json`, #1105: a stretch the survey has no rails on bridged), not DI's raw
  points: fitted to those, decks stood up to 20 % steep on rails climbing 0.4 %. A car road beside a track on one
  structure (15 m across, its own profile within 0.5 m of the rails: flush, not beside a raised bed) takes the rails'
  height, so the road's and the sidewalk's corners do; a sidewalk stands a kerb (0.15 m) up where the structure
  carries a carriageway, flat on a deck with track alone. A road with no track is extruded from its two ends, as
  `line_heights.py` bridges a hold: the surface model's deck shape where the model sees this deck (within 1 m of it),
  straight across where it does not, at the level the street keeps from the model beside each end. With the survey's
  own level all along, Palackého most's west half lay 0.5 m under its rails and the surface model, which agree
  within 8 cm (the survey's three corners at that end lie flat). Track on a structure with no deck at its rails
  (over 2.5 m above the ground for 3 m or more: 868 m of the city's track in 41 stretches, Libeňský most's east part
  290 m, three tram bridges of 25-75 m) gets its band as a deck at the rails, and OSM's bridge road beside it one at
  the same height. Of the 191 stretches the survey has no rail heights on (3.8 km, 161 under 10 m) none passes under a
  survey deck; the surface model stands 6-13 m over the rails only in the depots' halls. `deck_drive.py` measures a
  track's deck against its rails (`off`, over 0.10 m), not its grade: on a real 6.2 % at Libeň the deck wobbles 8 cm
  round the rails. Batch L's city data against #1105's rails (cars 16.3 km, trams 9.6 km over decks), then with this
  rule (trams 10.5 km): events 7,052 → 593 at 81 → 44 places; track with its deck off the rails 5,475 → 264 m, tram
  tilts 265 → 15, steps 81 → 4; cars: tilts 576 → 215, steep 69 → 38, steps 17 → 6, a deck narrower than the road 535
  → 42. Libeňský most's west part across (every 55 m): road, track and outline 1-8 cm off the rails (20-37 cm before),
  the sidewalk 12 cm up. Edge 1422 on its east part runs up to 3.9 m under its sister track 3 m beside it (a hold
  hung from one archive point); #1105 fixed it (every archive height taken, the ones under the deck peeled off), the
  two tracks' decks there now within 2 cm.
- **The deck fit is a build step of its own, after the rails** (#1018, `tools/deck_fit.py`; the maintainer, #1106:
  "rails have priority, including railway heights when we will implement them. Deck fit should follow after that").
  It runs after `line_heights` and before what reads the decks with the rails (`line_structures`, `edge_structures`,
  `street_profile`), on the survey file `dtm.py` wrote, in place; `dtm.py` keeps `invent` (the city's place has the
  city's OSM roads for it). The rails' staging reads built deck heights (`import_track_heights.py` through
  `track_decks.load_decks`: every `data/line*.dtm.json` area as a candidate, selected for 0 m on the five lines), so an
  area the fit changes keeps the survey's rings as `r0` / `h0` and a deck it makes carries `inv` 2;
  `track_decks.survey_areas` reads the file as the survey left it, and the fit starts from that (`zps_decks.unfit`):
  the rails take no height the decks took from them, and the step run twice writes the same bytes. A line's file
  holds its corridor alone (80 m round its path): given every track of the city, line 9's took 104 decks (25,400 m²)
  on other lines' bridges, 15 (885 m²) with new decks kept inside its corridor. Libeňský most's road ramps from the
  former stop sit on solid ground (the maintainer, #1106): the survey draws them at level 0 and they get no deck.
  The archive (DTMP) in the snapshot holds the track axes and furniture points alone; its service's planimetry layer
  (the track axes' own, MapServer/10) has road edges (71800), sidewalk edges (81800), railings (61530) and bridge
  lines with a height at every vertex: on the main span, where the survey has no deck, 299 road-edge points within
  1 m of the rails' height (median 5 cm over them).
- **The archive's street lines at the bridges are a source** (#1018, `tools/dtmp_lines.py`, `raw/dtmp-lines`,
  `sources.py` `dtmp`; fetched 2026-12-07 on the maintainer's word, #1106). The layer holds 1.56 million lines of the
  ten codes taken (road 71800 606 k, path 81800 857 k, bridge 71425 51 k, railing 61530 37 k, bridge unseen 71430
  11 k) over the city, so they are asked in 185 boxes (4.0 km²) 30 m round the ways OSM tags a bridge (542 of the
  city's roads and footways, 80 tram ways) and the 127 decks the build made: 50,031 lines, 575 km, a height at every
  one of their 175 k points (road 273 km, path 145 km, bridge lines 64 km, railings 34 km, barriers 23 km, walls
  8 km). The label `81800` is "zeleň - chodníky": paths in green, not a street's sidewalk, whose kerb is a road line.
  Of the 70 decks of 20 m² and more the fit makes (9,160 m²), 67 (8,654 m²) have archive lines within 0.6 m of their
  height within 20 m: Libeňský most's main span 920 m of road lines, the tram bridge by Nový Hloubětín its railings
  and bridge lines both sides. Published in snapshot `2026-12-07d`; the fit reads them (next).
- **A made deck's carriageway and sidewalks come from the archive's lines** (#1018, `zps_decks._across`,
  `tools/deck_fit.py`; before, a made deck was its way's band: 3.2 m under a track, OSM's width under a road). Along a
  made band a section is cut every 3 m, 15 m either side: the archive's seen lines within 0.6 m of the way's profile
  and the bands of the runs beside it. The carriageway goes out to the first line 1 m past the last way's axis (the
  kerb), the sidewalk on over the lines within 0.3 m of the kerb's height to the last, or to the first bridge,
  railing, barrier or wall line; corners take each line's own height and the bands' profiles. What the places showed:
  Libeňský most's edges are all `road` lines (kerbs 5.8 and 8.6 m from the first track's axis, the edge 9.0-9.4 and
  11.9-12.3 m), with a line 1.1 m beside each axis (the slab's edge, inside the band: no kerb) and lines of the
  street 4-7 m under it (off the level: not its); its edge line is drawn 5-7 m down for 10-15 m at a time (the
  sidewalk is carried over 30 m at most from the sections either side) and the stairs' treads, 0.16 m each, lie
  within 0.6 m of the deck (so the 0.3 m to the kerb); each of its two tracks made the sidewalk as far as it reached
  and the two stood 0.1-0.4 m apart along 22 m (a side is its outermost made run's alone); by Nový Hloubětín one
  section alone met a line 10 m out, a spike of 40 m² (the middle of three sections' offsets). On #1105's rails and
  batch L's city file: 32 pieces, 2,972 m² (carriageway 1,582, sidewalk 1,295, track bed 95), 2,235 of them
  Libeňský most's east part, where the seams read as the page reads them are 273 m of carriageway to band at 1.8 cm
  at worst and 269 m of carriageway to sidewalk at 2.1 cm; the city's drive 398 -> 397 events at its 36 places (one
  car's edge more by Nový Hloubětín, two samples of track off its deck fewer). **A road with
  no deck of its own takes its kerb lines' height** (`_lined`, before the rails' pull on a road beside a track, which
  leaves such samples alone): by Nový Hloubětín one carriageway's own profile lay within 7 cm of its kerb lines and
  was laid to the rails as flush, 0.26-0.38 m over them; the other's lay 0.53 m under its lines; the seam of road and
  track read 0.75 m, now 0.21 m at the median and 0.33 m at worst (the lines draw a raised bed there), and the new
  sidewalk's seam with the road 1 cm (41 m at 0.58 m before). The kerb is the first road line from the axis each
  side (OSM's width there is 10 m for a carriageway of 6.1 m: the line nearest the band's edge is the sidewalk's far
  edge, 1.1 m down). Only along the run's own length: past its ends the lines are the street's, and laid to them 60
  runs' ends moved by up to 1 m (the city's drive 397 -> 418 events; kept to the run, 5 runs are laid and the drive
  is 397 again). Not yet: a sidewalk slopes from the kerb line to the edge with no kerb step; the page draws a made
  sidewalk as any deck of its class.
- **A deck is level across its way** (maintainer, #1119, 2026-12-07, on the pictures of the two readings: "there
  should be little to no tilt (only to let the water drain)"; the outlying heights "come from lamps, parapets, side
  stairs and such"; a "sidewalk can be fitted at kerb height from road surface"). `zps_decks.align`'s corner stage
  (`WHOLE_SIDE`, `WHOLE_BESIDE`, `WHOLE_FEATURE`): every corner of a deck a way drives takes that way's profile
  where it lies beside the way, up to 30 m across, and a deck no way drives that touches a driven one at its level (a
  sidewalk, an edge strip) is laid with it, 15 m across at most, a kerb over a carriageway. Before, a corner past the
  way's reach (4 m past its edge) or 2.5 m off the profile kept the survey's height. What it must not take, each found
  on the city's drive: a level 0.5-2.5 m off a track's rails (a carriageway beside a raised bed); corners within
  another way's reach (by Hlavní nádraží the Magistrála's bridge outline comes 0-7 m down to its link: laid to the
  Magistrála, 50 car tilts on the link); corners a storey off that follow one another along more than 30 m of outline
  (another level drawn in the outline, not a bay or a stairs' head); and no corners are put along an edge with an end
  laid this way (each took the nearest way's profile, a zigzag: 89 tilts of up to 54 %). On #1105's rails and batch
  L's city file with the archive's lines: 1,804 corners laid by it; the city's drive 382 -> 252 events, 35 -> 32
  places; car tilt 191 -> 85, car grades over 12 % 35 -> 22, track off its deck 86 -> 74 m, tram tilt 15 -> 13; car
  kinks 3 -> 5 and steps 4 -> 5 (three events at (1157, -87), where the link leaves the Magistrála), and at
  (797, -2273) the track off its deck 16 -> 21 m with the car's 17 events there gone. Gone whole: the bridge by
  Chodovská (42 tilts), Barrandovský most (21), Libeňský most's west part (12), (3122, -4074) (17 m of track off).
  Left: Kartouzská's two ramps in one area (45 tilts) and the ramp by K Barrandovu (28), their corners' own.
  **One more pass, and where two roads meet** (maintainer, #1119, on the pictures after: Barrandovský most "still
  has some high features at the edge"). A short piece of outline no way's stretch reaches, 30 m at most between two
  laid corners, lies straight between them: the corners across a deck's end past where its way ends, the tip of an
  end askew (1.4 m over the deck on the ramps by Modřanská), a tab on the edge; 393 corners. And a car run that ends
  within 3 m of a longer run of its storey takes that run's height there, eased over 15 m back along itself
  (`JOIN_NEAR`, `JOIN_EASE`): each road's profile is its own estimate, and where a lane joins Barrandovský most's
  carriageway its end stood 0.28 m over the carriageway's, a band of corners across the deck that much up; 25 run
  ends in the city. The drive with the pass: 252 -> 223 events, 32 -> 29 places; track off its deck 74 -> 57 m, tram
  tilt 13 -> 9, tram steps 2 -> 0, car grades over 12 % 22 -> 19, car tilt 85 -> 82 (Libeňský most's tracks at
  (3438, 1331) and (3604, 1312) gone, 23 events; two car grades more at (1157, -87)). The joins leave its counts as
  they are.
- **A railway bridge the survey draws at the street's height is lifted to the surface model** (#1018,
  `zps_decks.lift`, in `tools/dtm.py` after `storeys`). A level-1 `deck` or `rail` area that lies on the ground
  (under 2.5 m over IPR's terrain over 60 % of its inside), with the survey's own street under half of it and the
  surface model 2.5 m or more over it over 60 %, takes the median of the surface there. Bělehradská (797, -2273; the
  maintainer's photograph from the cab, #1119): one outline as `deck` and `rail`, 408 m², corners at 201.45-203.37 m,
  the surface model at 206-208 m; under it the street is surveyed and level (road 201.28 and 201.33 m at its edges
  7.5 m apart, the two tracks' rails 2-4 cm apart, the lidar within 10 cm). The page drew the bridge as a crumpled
  deck at the tram's height: 21 m of track off its deck, 4 tram tilts. Lifted (202.5 -> 206.8 m), with a `rail` area
  by Výtoň (-294, -2296; 192.9 -> 196.4 m, the viaduct's deck). Of every level-1 class the rule took 30 more areas,
  26 of them `paved` under a roof or overhang the cover does not mask, up to 37 m up: the two structure classes
  alone. Applied to the built city file before the fit (not a rebuild: the rails there were solved with the bridge
  down), the drive: 223 -> 198 events at 29 places, track off its deck 57 -> 36 m, tram tilt 9 -> 5; three car events
  new at the place (a step, a kink, a grade).
- **A short road on a deck the survey draws even takes the survey's line** (#1018, `SHORT_RUN`, `SHORT_EVEN`). A car
  run of 30 m or less whose driven decks' surveyed corners beside it lie within 0.1 m of one line along it takes that
  line: over so short a way the surface model gives a profile little to go on. The deck over Divadelní by the
  National Theatre (-623, -580; maintainer, #1119: "it should lie flush with the street, not stick out"): the
  survey's corners at 193.2-193.3 m, flush; the 9 m run's own profile fell 1.37 m along it, and the corners laid to
  it stood 0.6 m out of the street. 19 runs in the city; the drive 198 -> 187 events, 29 -> 28 places (that place's
  11 events gone, 4 of them tram tilts; nothing else moved): tram tilt 5 -> 1, track off its deck 36 -> 33 m.
- **The two readings of a deck, driven over the whole city** (#1018, night of 2026-12-07, the fit's city file with
  every rule above; the drive with `PageDecks.z_at` and `candidates` read from the constrained Delaunay triangles of
  the outline's points). At the drive's limits: as the page reads 187 events at 28 places (car tilt 79, grades 17,
  kinks 5, steps 6; track off its deck 33 m, tram tilt 1); from triangles 270 at 28 (car tilt 139, grades 31, kinks
  19, steps 19; track off 15 m, tram tilt 0). At half the limits (5 cm off, 4 % tilt, 4 % a metre): page 659 at 54
  (track off 202 m, tram tilt 82, car tilt 216, kinks 28, steps 12); triangles 535 at 41 (track off 106 m, tram tilt
  15, car tilt 246, kinks 38, steps 35). So triangles are smoother under a track (on Krejcárek's 6 % ramp 133 fine
  events -> 15: every weighted point up or down the slope pulls the page's reading, 5-10 cm and 4-7 % across) and
  rougher under a car: flat facets meet in kinks and steps and show each corner's own error, which the weighting
  smooths. Neither reading is the better for both.
- **A track lays a deck from 2 m along it** (`TRAM_MIN`; a road's run needs 6 m, `ALIGN_MIN`): a deck within 1 m of
  a track's rails is its, however short. A culvert's slab by Modřany (-2488, -8570), 61 m², stood 0.69 m off the
  rails with no run to lay it, the worst offset left. 20 runs more; the drive 187 -> 179 events, 28 -> 26 places,
  track off its deck 33 -> 25 m; 13 short made decks more (200 m²). At 3 m the slab over Motolský potok (-5203,
  -1428), 2.8 m along the tracks (three samples, 2 m from first to last), stayed 0.22 m under the rails; at 2 m it is
  laid and nothing else in the city moves (179 -> 177 events, 26 -> 25 places).
- **A fork's arm is its own way's** (`DRIVE_OWN`, #1018, measured 2026-12-08): a deck was only the runs' that drive
  it at least 0.3 as much as the one driving it most (`DRIVE_SHARE`). The ramps by Kartouzská (-1752, -1418) are one
  outline of 8,105 m², a trunk and two arms; the south arm's way, 50 m against the trunk's 190, did not count, and
  the arm kept the survey's corners, one of them 1.5 m under the ramp where the outline meets the next (a doubled
  vertex): 25 % across, 45 car tilts. A run on a deck along 0.6 of its own length drives it too, if it is longer
  than `SHORT_RUN`: the 3 and 7 m of track past Dvorecký most's east end fall 0.38 m in 3 m, and the end's corners
  laid to them put 7 m of track 0.16 m off its deck. The drive 177 -> 133 events, car tilt 79 -> 29.
- **Corners at the height of the bridge over a ramp** (#1018, measured 2026-12-08): the ramp by K Barrandovu
  (-1879, -5066) has four corners of its bridge's outline, 9.5 m of it between edges of 6 and 31 m, at 208.3-208.5 m
  where its carriageway lies at 204.9: the height of the bridge over it. The page's reading of the outline rose up
  to 2.5 m towards them, so the way read the outline off (over `DRIVE_ON`) along 89 m, did not count as driving it
  there, and that stretch's corners kept the survey's heights: 28 car tilts of up to 46 %. Two rules: a deck a run
  drives before and after a stretch where it still lies under the run within `ALIGN_JOIN` is driven along the
  stretch (each corner still laid only within a storey of the profile); and corners a storey off are another level
  by their own length along the outline (`WHOLE_FEATURE`), not by the edges beside them, so a short group between
  long edges is a feature and is laid. The drive 133 -> 98 events, 25 -> 23 places, car tilt 29 -> 1.
- **Two decks that touch, each its own road's, meet at one height** (`seamed`, #1018, measured 2026-12-08): where
  the links leave and join the Magistrála by Hlavní nádraží, (1157, -87) and (1187, -93), the seams' shared corners
  stood 0.25 and 0.35 m apart in the two decks: a step, two kinks and a grade of 13-18 % each. One link's deck
  begins 5 m from the Magistrála's axis, past `JOIN_NEAR`; the other link crosses its seam mid-run. The shorter road
  takes the longer's height at the seam (the middle of the corners the two outlines share), eased over `JOIN_EASE`
  either way along itself; not a sidewalk's seam (its kerb), not over 1 m. 3 seams in the city; the drive 98 -> 85
  events, 23 -> 21 places (car kinks 5 -> 1, steps 6 -> 2, grades 16 -> 12, no car tilt left). What is left: 43 car
  edges (a deck narrower than its way's width, Barrandov's ramps 30 of them), 12 grades (9 on the 19 m bridge over
  the railway at (-1550, -4123), 12-14 % in the survey too), 23 m of track off its deck.
- **The track's 23 m off its deck are the page's reading; triangles on the decks a track drives take 19 of them**
  (#1018, measured 2026-12-08 on the same file). Svatovítská's slab over the railway (-1663, 1237), a road area of
  30 x 15 m falling 4.2 % along the tracks: every corner within 6 cm of the rails, yet the reading 4 m from the upper
  edge stands 12-14 cm over the slab's plane and 4 m from the lower as far under it (the near edge's points outweigh
  the far ones), 13 m. Trojský most's south end, 9 m at the seam of two tram decks, the same. Read from triangles
  only on the decks a track's run drives (the fit's trace), the page's reading elsewhere: 65 events at 20 places,
  track off its deck 4 m, no tram tilt, the cars' counts the same; on tram-class decks only 75 at 19, 14 m (not
  Svatovítská's road slab). At half the limits: page 466 at 46 (track off 171 m, tram tilt 75, car tilt 81); tram
  decks 331 at 44 (98, 17, 81); decks a track drives 289 at 37 (80, 8, 70). Triangles on every deck a track crosses
  in plan made the cars worse (267 events: the Magistrála over Bolzanova is crossed by the track under it).
- **A track's strip of a deck is a deck of its own** (`zps_decks._strips`, `STRIP_HW` 1.8 m either side; #1018,
  measured 2026-12-08, the maintainer's go-ahead in #1119's session): a deck's surface is read from its outline
  alone, so corners on the rails do not put a slab's inside on them. Measured on every metre of track on a deck
  (10.5 km, deck against top of rail at the axis; the drawn rail head stands 1.2 cm over it, `src/heights.js`):
  290 m of deck more than 2 cm over the rails (51 m over 5 cm, 10 m over 10 cm, worst 14 cm) and 474 m as far under.
  Each deck a track drives flush with its rails is cut along the track: the strip (`inv` 2, `trk` 1, the area's
  class) has a corner on the rails every 3 m, what is left takes the same corners along the cut; tracks whose
  strips meet share one; of two decks one over the other in plan the second gets none; a deck the strip is 0.9 of
  (a track's own body) is left. 64 strips, 27,245 m2, the city file 0.2 MB more. After: 152 m over 2 cm (27 m over
  5 cm, none over 10 cm) and 175 m under; the drive 85 events at 21 places -> 62 at 18, track off its deck 23 m ->
  1 m (the rail solve's dip at (7694, -2713)), tram tilt 1 -> 0, the cars' counts unchanged. What is left is the
  reading at a deck's end on a grade: within 2 m of an end the end's points outweigh the sides', off by the grade
  times the distance (Libeňský most's track decks, 6.2 %: 7 cm either way at each joint, more than half of the 327 m).
  Triangles on these decks and a draw-time limit under the rails are the page's part (#1134).
- **A track's deck is read in triangles that hold its rails** (#1134, measured 2026-12-08 on batch M's city file,
  the fit run again). Every deck a track drives is marked `trk`: its strips, its own body decks of the survey (the
  strip 0.9 of the deck) and the bands the fit makes where a track had no deck; 136 decks. The fit writes each one's
  constrained Delaunay triangles (`tri`, `zps_decks.deck_tris`; the page's own triangulation drops a corner on a
  line between its neighbours, which a strip's corners every 3 m are), and the page (`src/terrain.js`) and
  `PageDecks` read and draw it linear in them. Of the corners alone that was not enough: deck more than 2 cm over
  the rails 181 m -> 196 m (over 5 cm 36 -> 15 m), since two tracks of one strip differ by up to 8 cm and the plane
  between the strip's edges misses both, and a body deck has no corner at the axis. So the deck is parted along
  each track's axis and gets a point on the rails every 3 m of it (`p`, 10,949 points; where an axis crosses the
  outline the point takes the outline's height): over 2 cm 181 -> 32 m (over 5 cm 36 -> 8 m), under 2 cm 189 -> 24 m,
  of 10.5 km; the drive's events 81 -> 80, the cars' unchanged (43 edge, 4 kink, 18 steep, 1 step, 4 tilt); the
  file 70.3 MB (batch M's, before the strips) -> 71.2 MB. Of the 32 m, 11 are Bělehradská's railway bridge (the survey build's lift, a rebuild's), 7
  two survey decks at (-2527, -9065) the fit does not take as the track's, the rest a strip's last 3 m where two
  tracks share its end. `tools/deck_drive.py` prints the count and its places (`rails`). In the page a deck vertex
  within 1.85 m of a drawn track that stands over the level a street beside it is stored at is laid there
  (`src/groundDraw.js` `capDecks`: a track's deck whole, another only up to 12 cm over, which leaves a kerb
  standing), so what a rule misses is a dip. The city page draws no survey decks: this is the line pages'.
- **Three car tilts in five on a deck are the page's reading of it, not its corners** (#1018, measured 2026-12-07 on
  the fit's city file with the archive's lines). The page reads a deck's inside from every point of its outline,
  each weighted by its distance to the fourth power (`src/terrain.js` `ringZ`, `zps_decks.PageDecks.z_at`): on a deck
  with two arms side by side at different heights, or wider than it is evenly sloped, the far outline pulls. At the
  drive's 11 places with a car tilt, 1,129 samples across a car way: over 8 % at 256 as the page reads, at 102 read
  from the constrained Delaunay triangles of the same outline (linear in each), at 266 read from the outline's points
  near alone (within twice the nearest's distance + 2 m: no gain). By place, page -> triangles: (-1691, -5344) 77 -> 0,
  (3374, -4437) 44 -> 8, (-1772, -5156) 16 -> 5, (3058, 1369) 6 -> 0, (-1879, -5066) 28 -> 16, (-1752, -1418) 44 ->
  32 (one area of 8,105 m² over two ramps 5 m apart: its corners too). Trojský most's south end (the track 10-14 cm
  off its deck on 6.5 % with every corner at the rails) is the same reading. The city file has 1,478 decks with
  60,532 corners and 125,741 outline points at 2 m: their triangles would add about 2.5 MB to its 70 MB. Not
  changed: the reading is the page's and the build's together (a question in #1119). With the decks level across
  their ways (above) the reading matters less: of 424 samples at the places left, 78 over 8 % as the page reads, 50
  from the triangles.
- **A bridge's end askew to its way by more than 4 m** (#1018, `END_SKEW`, `SKEW_WITNESS`): a run's reach past its
  end follows the deck the way reads there, as far as that deck's corners beside the way, 10 m at most (`DRIVE_NEAR`),
  where the deck ends there and the surface model stands 0.3 m nearer the way's level than the deck's outline does.
  Povltavská's bridge over the tracks by Trojská (4022, 2095): its end lies 10.5 m askew, and the corner at its tip,
  6.7 m past where the way leaves the deck, stayed the survey's 200.1 m, 1.87 m under the rest (the surface model
  202.3 m): 15 car tilts of up to 21 %, none after. Without the witness the reach also took three corners on an askew
  end by Barrandovský most (-1782, -5041) down 0.38 m, 10 car tilts more: the surface model there, 200.87 m, stands
  with the survey's 200.74-200.92 m. The city's drive with it: 397 -> 382 events, 36 -> 35 places.
- **Four rules of the fit found on the places left** (#1018, `zps_decks.align`; the city's drive after them: 590 →
  398 events at 44 → 36 places, track with its deck over 10 cm off its rails 267 → 88 m, no kind worse):
  - *A track lays every deck within 1 m of its rails, not only the one it reads.* On Trojský most the survey draws
    the bridge's outline at the rails and the tram's body in it 0.3-0.6 m under them for 250 m; the track read the
    outline and the body stayed.
  - *A run's reach goes 4 m past its ends* (`END_PAST`), straight on at the end's grade where the way itself ends
    there, as OSM's bridge way does at the bridge's end: a deck's end lies askew to its way. Trojský most's aprons'
    end corners stayed the survey's 0.3-0.7 m under the run 3 cm outside its reach, 20 % steep for 4 m. Not where
    the way goes on over another deck of its storey: that end is a seam (the link leaving the Magistrála by Hlavní
    nádraží took the seam's corners 0.3-0.6 m over the Magistrála's, a step of 0.38 m).
  - *The corners added along an edge between two runs' corners take the run a corner there would take.* Left
    straight between them, the edge ignored a profile's curve where one track edge ends and the next begins.
  - *A track's own deck with no car road takes the rails out to 15 m across* where its corners lie within 0.5 m of
    them. Dvorecký most carries trams and buses and no car road; its deck widens to 23 m at its east end, the
    corners 7-10 m from the tracks stayed 0.17-0.27 m over the rails, and the page's surface between them buried
    25 m of each track (46 → 2 samples off; (5635, 1697), 23 → 0).
  What the page's rule cannot do: a deck's surface comes from its outline alone, so within a half-width of an end
  edge it is drawn towards the end's height. On Trojský most's south end (6.5 %, the tram's body 13 m wide) the track
  reads 10-14 cm off its deck for 9 m with every corner at the rails.
- **Two tracks side by side lie at one height; where they do not, it is a fault in the heights four times of five**
  (#1018, measured on #1105's `city.heights.json`; the rules are the rail solve's and not written yet). 98,845
  samples of one track beside another 2-5.5 m off, running the same way: the two differ by a median 2 cm, 7 cm at
  the 90th percentile, 18 cm at the 99th; over 0.4 m at 173 samples in 15 stretches, 326 m, at 8 places. Where both
  heights are DI's: 57 of 51,558 samples, at two places. By cause:
  - *An archive height standing 0.5-2 m over both the lidar's ground (2023) and the surface model (2026) with no
    structure there, the track beside it on the ground*: 10 stretches, 142 m. Nádraží Podbaba (7; edges 478, 484,
    488-490: the same records thrown out on one edge and kept on the next), Smíchovské nádraží (2; edge 583 0.6-0.8 m
    up for 50 m), Park Maxe van der Stoela (edge 285: one archive point 1.05 m over the ground lifts a 30 m curve).
    `archive_before_lidar` takes such a record only on paved track and with a year before the flight.
  - *Really apart*: 3 stretches, 58 m. Ústřední dílny's yard (0.40 m, the surface model with each track), Pobřežní
    cesta (0.46 m, DI on both, the ground 0.23 m apart).
  - *DI's straight line through an underpass*: Třebenická, 76 m, up to 1.17 m. Edge 1605 dips in a measured curve
    (290.24, 290.10, 290.06, 290.10, 290.22 … 291.98); edge 1608, 3.2 m beside it under the same 70 m of structure,
    climbs 0.17-0.18 m every 8 m without a break.
  - *A depot hall with no heights*: Vozovna Vokovice, 50 m, 1.0 m. Edge 73 is bridged by a curve between its ends;
    edge 30 takes the terrain model, which under the hall's roof stands a metre over both tracks' ends. (The same
    terrain makes Pankrác's and Hloubětín's hall tracks look 1.4-2 m sunk: there the rails are the archive's.)
- **The cars' lanes on the drawn street** (#1018, `tools/bench/lanes.js`, `headless.py --checks lanes`): every lane and
  connector driven every metre, a car standing on it as the traffic stands it; steps over 0.15 m beyond the grade
  either side, grades over 12 %, rolls over 8 %, grade changes over 8 % a metre, a place per 5 m cell. Main's data
  (2026-12-04a), lines 9 / 17 / 22 / 23 / 37: steps 157 / 298 / 169 / 102 / 83, steep 742 / 934 / 579 / 260 / 192,
  tilted 2043 / 2865 / 1836 / 777 / 1259, kinks 256 / 428 / 247 / 153 / 150 (grades p99 9-13 %, rolls p99 10-18 %:
  not judged until calibrated; `drive()` profiles one car's way through a place).
- **The contact wire comes down under a low structure** (#71, `src/wire.js`, the lint `wireUnderStructures`). What of the
  bridge models stands within 1.0 m of a drawn track's axis from 3.6 m over its rails is over the collector; the wire
  passes 0.15 m under the lowest of it, never lower than 3.9 m (the T3's collector reaches down to 3.89 m,
  `assets/t3h/rig.json`), and rises back at 1 in 250 (Yarra Trams' CE-019-ST-0032, 4.11.4: at most 1 in 5 x the speed in
  km/h, at 50 km/h). Every wire within reach on the same level comes down with it (the maintainer, #71: at Výtoň "the
  whole overhead network gets noticeably low"). The collectors follow the wire, the span wires and poles are left out
  under a structure, and the trams' space cut out of a model ends at the wire, so a low bridge is whole. A structure
  lower than a collector reaches is no evidence of a low wire: the wire stays, the model is cut for the collector,
  and the lint lists the place.
- **A bridge model too low over a track has its underside lifted to the clearance** (#71, `src/wire.js` `CLEARANCE`,
  `src/buildings.js` `LIFT_FROM`; the maintainer, #71: the rule of the survey's decks at Divadelní, #445, for the
  models). The models are coarse blocks (20 to 70 triangles a bridge) from photogrammetry of 2001-2008 with a nominal
  depth, and streets under them were rebuilt since. A model that leaves less than the clearance posted for the way
  under it, 0.1 m and the wire's gap (0.15 m) comes up to that, as far as 0.3 m of slab stay under its own top there;
  the wire then passes under what is left, 0.1 m or more over the sign's height. A sign under tram wires shows
  noticeably less than the wires' height, so that no vehicle comes near them (the maintainer, #71); by how much is
  not recorded, so 0.1 m is the least and the posted number a lower bound. The clearance is one for a structure: the highest OSM `maxheight` among the car roads and tram
  tracks within 20 m of its points over the tracks (the line's `headroom`, `tools/headroom.py` in the build's
  `clearances` step: numeric values of ways not on a bridge and not under the ground), else the legal 4.2 m, for a
  track as for a road. The highest, because a sign says the structures on its way are no lower, and OSM tags whole
  ways: U Výstaviště carries its 3.2 m past the bridge in Dukelských hrdinů, whose own tagged way (4.3 m) ends 5 m
  before the bridge's face, 13 m from the first point over a track. A sign lower than a collector reaches (3.1 m under Výtoň's bridge, 3.2 m in U
  Výstaviště: streets under low wires) asks for the lowest wire and its gap, 4.05 m.
  The corners lifted are the model's from 3.0 m over the rails within 12 m of a lifted point over a track; a corner
  of the model's top stays, so stairs and ramps keep their surface. The lint lists the places as `lifts`.
  The survey's own slabs over a track are thinned to the wire as one piece, sides with them (their thickness is ours).
  Within 6 m of a low point the wire keeps its height, not its height over the rails (a street that comes down to a
  bridge). **The models' undersides are nominal and the models old:** Mosty 3D is photogrammetry of 2001-2008, and its
  slabs run 0.5-1.0 m under a measured top (Výtoň's railway bridge: top 5.3 m, underside 4.3 m over the rails). The two
  bridges after Výstaviště on line 17 stand over track heights of 2023 (numeric DI, the archive's records of 2023 and the
  lidar agree): the one at s 16900-17000 was rebuilt since (its model: top 4.7 m, underside 4.14 m over today's rails),
  under the one at s 17400-17450 the street may have been lowered (the maintainer, #71). OSM's `maxheight` under them:
  4.3 and 3.2 m; under Výtoň's 3.1 m.
- **A bridge's outline in the survey (class `deck`) is no surface** (#13, `src/groundDraw.js` `buildDtm`, the lint
  `outlineOverStreets`). It is one coarse area under everything the bridge carries, with heights only along its edges
  (the parapet's or the kerb's), and the page laid it with an offset of its own. Drawn as a slab like the streets on
  it, it stood 0.02-0.5 m over the carriageway and the sidewalks on 5,732 of its 8,940 m2 on Trojský most and within
  1.5 cm of them on 1,059 m2 more, in soft-edged patches; on Čechův most over the sidewalks along both edges (line 17,
  the maintainer's notes of 2026-11-27). Its top is not drawn where another area of a structure but a roof lies within
  3 m of it in height: of the outlines' area 71,545 of 79,379 m2 is cut on line 17, 41,192 of 42,950 on line 9. What is
  left is the bridge's body where the survey has no street: the strips past the sidewalks, the gaps between areas. The
  check counts places on our bridges where the outline is the first surface over a street: 50, 46, 33, 31 and 3 on
  lines 9, 17, 22, 23 and 37 before, none after.
- **Along a kerb the survey and IPR's lidar are equally noisy** (#470, `tools/bench/street_scatter.py` on the five lines'
  data of 2026-11-12). Straight street outline over 8 cm off its 21 m mean, survey / IPR read 1 m inside the area:
  road 1.8-2.7 / 1.6-2.3 %, tram 1.7-3.3 / 0.4-2.1 %, sidewalk 4.0-5.1 / 3.6-5.9 %, parking 1.5-4.3 / 4.5-9.6 %, paved
  6-11 / 22-33 % (IPR read on the outline itself, or 0.5 m in, rounds the kerb and is worse). Against DI's rails the
  noise left in each is alike: median 1.5 cm, 90th percentile 5-10 cm. Of the road samples over 15 cm off, 0.4-0.7 %
  are the survey's alone, as many IPR's alone, 0.1 % both. So IPR does not replace the survey's heights; the survey's
  own large errors are runs of vertices on another line's height (a road edge on a wall's top line, a sawtooth of
  1.2 m by Jižní spojka on line 22; Náhorní's sidewalk 1.40 m low on line 17, #315) and lone vertices off their kerb.
  `tools/zps_outline.py` moves those where IPR runs calm, on road, tram and sidewalk, a run of them whole or not at all
  (moved in part, a stretch 1-3 m off became a sawtooth): over 0.3 m off, 1,135-3,540 vertices per line → 90-260; over
  8 cm off the mean, roads 1.8-2.7 → 1.3-1.6 %, sidewalks 4.0-5.1 → 3.1-4.0 %. A vertex one outline agrees with IPR
  at and another not is a step (a track bed under its kerb on line 9), not an error. 79 % of straight street outline lies in
  gaps over 5 m between vertices (line 22). A platform's edge shared with the tram area is its top (#21), not the
  tram's foot: its vertices stay out of the rule.
- **Railway yards, lawns and paved yards have heights only on their outline** (#444, `tools/zps_inside.py`,
  `tools/bench/ground_inside.py`). A street is dense with surveyed lines; these are not, and the linear sheet between
  their outline vertices left 5-53 % of `rail`'s inside, 7-19 % of `paved`'s and 22-29 % of `green`'s more than 1 m off
  IPR (the street classes 0-4 %). Those lying open on IPR's ground (#446's verdict within 0.5 m, moved there, or off
  it unevenly along walls and slopes) take the lidar inside: the page drapes them on its terrain, 5 m triangles (10 m
  left `green`'s p95 at 0.38-0.44 m, 5 m at 0.13-0.18 m). For the uneven ones a sheet left 30-54 % of the inside
  beyond 1 m, draped 2-17 %; the small ones (planters, raised beds), the covered ones and those held off IPR keep
  their sheet. Cut from the city
  mesh and written as triangles, line 37's were 750,000 triangles, 24 MB more JSON: prebuilt, they wait for #276's
  ground format. Under the decks IPR is not the floor everywhere: of 14,235 ground-level outline vertices under level-1
  areas the middle half lie within -0.25 / +0.12 m of it. Hlavní nádraží has three levels:
  - the tram in its tunnel (s 11801-11867 on line 9) at 197.4-199 m, which is where IPR lies;
  - the forecourt's paving at 205 m, at level 0, over the tunnel;
  - the deck at 208.7 m.

  The survey's tram area there shares the forecourt's line along the tunnel's side, so its sheet stands 1.5-3 m over
  the track. On line 17, IPR reads a deck's cover over stairs going down. In an opening whose floor IPR shows, only the
  vertices of the passage's own street that stand at the deck move: those within 0.5 m under its underside (top less
  slab) or higher. Divadelní's west kerb at 193.3 m goes to the floor at 187.7 m. At Modřany the pair 0.1 m apart, 0.98
  and 1.03 m under the deck's top, moves together, where a fixed 1 m under the top had split it. A level between the
  floor and the deck stays (the forecourt over the tram's tunnel, #449), and so does an area across the way: the tram
  over a footway's underpass at line 37's east end lies at its rails' top, IPR 2.3-4.2 m under them.
- **The survey's planes against the lidar on solid ground** (#1018, `tools/bench/survey_planes.py` on main 0475e65's
  data, 2026-12-04; 4 min for the five lines). Each level-0 street area as built is read on IPR's 1 m cells inside it,
  open ground only: no level-1 area, OSM building, bridge or covered way within 1 m, no tree crown (4 m), no pit or
  ramp fill, no construction site (lines 9 / 17 / 22 / 23 / 37: 2.5 / 2.2 / 2.2 / 1.0 / 1.3 million cells). The
  survey's surface two ways: the outline triangulated (the page before #512) and a membrane through it (Laplace on the
  cells, the outline's heights round them). On the cells the two differ by under 1 point in the shares of the street
  classes together, by up to 3 on parking and paved (the triangulated outline closer), so the table is the membrane's,
  survey − IPR. "Within" is the share of cells, "spread" the 80th percentile off the median, the
  last column the areas whose own median is more than 0.3 m off:

  | class | within 10 cm | within 20 cm | spread | median | rms < 5 m / 5-21 m / > 21 m | areas over 0.3 m |
  |---|---|---|---|---|---|---|
  | road | 71-75 % | 92-94 % | 11-13 cm | -1.5 to +0.3 cm | 4-5 / 6-9 / 10-20 cm | 1-11 of 130-339 |
  | tram | 43-67 % | 71-93 % | 14-22 cm | -1 to +5 cm | 3-9 / 3-14 / 6-27 cm | 0-3 of 18-64 |
  | parking | 50-62 % | 73-86 % | 16-25 cm | -3 to +4 cm | 3-8 / 7-13 / 9-26 cm | 3-19 of 53-259 |
  | sidewalk | 60-68 % | 82-86 % | 15-18 cm | -3 to 0 cm | 10-15 / 11-13 / 17-26 cm | 17-70 of 403-1053 |
  | all street classes | 66-71 % | 88-90 % | 13-15 cm | -2 to 0 cm | 6-9 / 8-11 / 13-21 cm | 21-98 of 658-1805 |
  | paved (yards) | 24-36 % | 41-58 % | 44-82 cm | -6 to 0 cm | 12-19 / 20-34 / 27-52 cm | 220-856 of 834-2028 |

  - **The road's crown is not in the outline.** The road's offset by distance in from its outline: -1.3 to +1.1 cm
    within 3 m, -2.4 to -0.5 cm at 3-6 m, -7.9 to -4.4 cm beyond 6 m (the lidar higher). Against DI's and DTMP's top
    of rail (1 m stations on solid street cells, 42-102 thousand a line) the membrane lies 2.0-5.4 cm under it, within
    10 cm at 62-78 %; IPR -0.4 to -2.5 cm, 64-90 %; the street as built -0.2 to -1.5 cm, 68-91 %. A surface through
    the kerbs needs the crown from the rails or the lidar.
  - **Where the waves come from.** lint.js streetWaviness read the same way on each source, on solid samples only
    (15-93 thousand a line), over 8 cm off the 21 m mean: IPR 160-1220, the triangulated outline 196-1644, the membrane
    89-1271, the street as built 89-1087. On roads the triangulated outline has 1.5-7.5x IPR's (its facets' kinks),
    the membrane 0.6-1.5x. On sidewalks every source has them (line 17: IPR 854, membrane 876, built 753):
    they are the ground's own relief where the lint's lines cross entrances and crossings, not an artifact of one
    source. Along the rails (the source − top of rail, the same 21 m mean) the membrane and the street as built wave at
    0.4-0.8 %, IPR at 0.8-1.6 %, the triangulated outline at 1.2-1.7 %.
  - **The places over 0.3 m** (membrane − IPR, 4 cells or more), on the street classes (paved apart), count / m2 for
    lines 9 / 17 / 22 / 23 / 37:
    - a whole area off: 90 / 98 / 60 / 21 / 64, 6-43 thousand m2;
    - at the outline with no step in IPR (an outline vertex off): 857 / 479 / 874 / 291 / 356, 19-63 thousand m2;
    - at the outline where IPR steps (a wall or a kerb the outline has at its other level): 996 / 711 / 826 / 362 / 329,
      8-28 thousand m2;
    - inside with the lidar higher: 112 / 105 / 97 / 42 / 77; with it lower: 92 / 80 / 57 / 29 / 42 (1-9 thousand m2
      each).
    The paved yards have 941-2198 places a line, 73-212 thousand m2. The causes are the bench's geometric rules; they
    are not yet checked on pictures.
  - **Where the tracks meet the road.** Of the surveyed track's 1 m stations within 15 m of a level-0 area, a road area
    holds 49-74 % (no tram area drawn: embedded) and a tram area 12-44 % (lines 37 / 17 the most). A tram area's edge
    within 6 m of a track, by the class across it, IPR's step 1 m out less 1 m in with the slope out to 3 m taken out
    (a crossfall is no kerb):
    - **tram | road** (1.9-11.2 km a line): flush within 3 cm on 18-59 %, the road 8 cm or more lower on 19-43 %
      (medians -7.2 cm on line 37, -6.0 on 22, -2.8 on 9, -1.4 on 23, -0.1 on 17). The survey's shared line has one
      height there on every line (a step of 8 cm or more on 0-0.2 %): it does not say whether the belt is raised;
      IPR does.
    - **tram | median, island, sidewalk** (a kerb by its class; the build stands the strip 0.10 m over the survey's
      line on 69-100 %): IPR's median step +0.06 to +0.32 m.
    - **tram | green**: +0.09 to +0.14 m on lines 9, 17, 22, 23 (the grass over the bed); -0.04 on line 37.
    So the road's crossfall comes from the rails only where the track lies in the road area or in a tram area IPR
    reads flush with it; beside a raised belt the road has its own, from IPR (maintainer, #1039). The raised edges are
    not yet checked on pictures.
- **The streets are fitted to the survey's surface** (#1018, `tools/survey_street.py`, whose text holds the rule;
  measured 2026-12-04 on main 0475e65's data). `street_profile.py` fits the road's profiles, crossfalls and junction
  fill, and the sidewalks' walkways and fill, to it where IPR's raster was the target. The raised bed is still read
  from IPR, whose step the survey's line between the tracks and the road does not carry. What shaped the rule:
  - **A line drawn across a street holds no height.** Two of a street's areas meet along a line drawn straight from
    kerb to kerb, under the crown. Held there, the crown cut a trough of 0.25 m across the road by Libeň, line 37
    (6032, 808): 37 of 889 route samples were over 8 cm off their 21 m mean, where IPR had none. Each area's own
    membrane through such a line dips along it, so the street's membrane is solved over its areas together. A line
    between two of them holds no height, unless their own membranes differ across it by more than 0.3 m (a wall
    between two levels).
  - **An outline vertex off IPR leaves its segments free.** Interpolated along its ring instead, the run of a block's
    hole along Plzeňská on Bertramka's hill (line 9, road 4761) took the hill's 213-219 m beside the road's 208.4 m. The
    membrane there bulged 5 m, and line 9 had 92 route samples over 8 cm off their mean at (-2338, -1381).
  - **The sidewalks read it too.** Under Libeň's railway deck the road on the survey's level lay 1.2 m under IPR. With
    the road alone on it, the sidewalks beside it stood on IPR, and the street's largest step across was 3.32 m. With
    the sidewalks on it too, the step was 0.14 m, a kerb (batch I's written file: 2.18 m).
  - **The crown's smoothing** (CROWN_WAVE), on lines 37 / 17, by the share of the top of rail within 10 cm and the
    lint's waves on roads (IPR 67.7 / 63.7 % and 33 / 285; the street as built 71.6 / 68.4 % and 107 / 113):

    | smoothing | 5 m | 10 m | 20 m | 40 m |
    |---|---|---|---|---|
    | top of rail within 10 cm | 71.6 / 65.6 % | 74.1 / 70.5 % | 74.6 / 71.4 % | 64.2 / 67.8 % |
    | waves on roads | 28 / 114 | 30 / 92 | 17 / 78 | 15 / 89 |

    At 40 m the crown flattens, and the rails fall towards the membrane's 61.6 / 65.1 %. 20 m keeps most of a crown
    14 m across (more than half in the test), not all of it.
  - **The rule's surface on the five lines** (lines 9 / 17 / 22 / 23 / 37; the bench's `rule` source, the target the
    streets are fitted to, not the built street):

    | | rule | IPR | street as built (batch I) |
    |---|---|---|---|
    | top of rail within 10 cm | 75.7 / 72.2 / 82.4 / 88.3 / 73.1 % | 76.6 / 63.7 / 85.0 / 89.7 / 67.7 % | 78.8 / 68.4 / 86.7 / 90.8 / 71.6 % |
    | median under the top of rail | 1.6-4.4 cm | 0.4-2.5 cm | 0.2-1.5 cm |
    | waves on roads | 80 / 90 / 123 / 33 / 29 | 104 / 285 / 103 / 60 / 33 | 75 / 113 / 140 / 54 / 107 |
    | waves on sidewalks | 156 / 482 / 187 / 25 / 94 | 439 / 776 / 277 / 66 / 117 | 217 / 634 / 185 / 28 / 115 |

    Its open cells lie within 10 cm of IPR on 85-87 % of the roads and 73-80 % of the sidewalks (the membrane alone:
    71-75 % and 60-68 %). Before open ground far off the membrane took IPR (below), its waves were fewer: on roads
    55 / 68 / 132 / 38 / 22, on sidewalks 82 / 407 / 94 / 32 / 44. The regions bring IPR's own relief back, with
    a slope over their 3 m blend.
  - **Open ground far off the membrane takes IPR.** A sidewalk's outline can carry a level its inside does not have.
    The ramp to an underpass at line 22 (-2780, 169) runs 2.4 m under the sidewalks' level its outline carries. Its
    vertices off IPR were dropped and left free, and the membrane came out flat at that level, its floor's 1.85 m rise
    gone. Four more walkway places broke a section the written file held. On open ground where IPR stands more than
    0.3 m off the membrane over 20 m2 or more, IPR is the street, blended over 3 m.
    - **The exception:** a region that touches a structure keeps the survey only where IPR stands over it, IPR's ramp
      up to a deck's end (#996).
    - **Under the survey, IPR is the ground.** The arm of Divadelní's road into the underpass by Národní divadlo, line 9
      (-624, -562), has its line on a wall's top, its membrane 0.9 m over the floor IPR reads.
  - **IPR as street_profile reads it, with the covers over passages** (covers.py, #783). Read bare, the passage's floor
    under line 17's street over an underpass (-1446, -9086), and at (-2476, -7884), stood 1 m down as open ground off
    the survey and became the street. That was 139 of line 17's 259 route samples over 8 cm off their mean; with the
    covers, line 17's road waves fell from 229 to 90.
  - **A sidewalk is flat across.** Under Libeň's railway deck, line 37 (5944, 697), the back of sidewalk 3090 stands
    1.1-1.3 m over its kerb 4 m away, and IPR cannot read the walk there. The membrane climbed 30 % across it. The
    user's photographs show a square underpass with level sidewalks and upright walls behind them (#1039). A
    sidewalk's vertex within 5 m of its kerb more than 0.10 m + 6 % of its distance off the kerb's height loses its
    height (`sidewalk-crossfall`, 0.5-2 %, with room for a street's grade): 983 of line 37's 40,560 sidewalk vertices,
    2,555 of line 9's 102,217. Across Libeň's street under the deck: sloping 4.5 -> 0.5 m, off the chord 0.97 ->
    0.21 m; the sidewalks now meet the ground behind them at a wall.
  - **On the places** (`ground_place.py --rule survey-streets,walkways`, 27 places with their street squares rebuilt,
    against batch I's written file):
    - **Sections:** the written file breaks 4 (Libeň's two, Slánská's two), the rule 1. That one is the ramp down to
      an underpass, line 22 (-5875, -212): across its floor 0.17 m off the chord for 0.15 (written 0.08), IPR's smear
      of the west wall lifting the floor's edge 0.2 m.
    - **Walls and faces:** walls over 0.3 m 3,392 -> 3,691 m, over 1 m 2,048 -> 2,184 m; steep faces that are no wall
      1,289 -> 1,176 m2.
    - **Libeň** (walls over 0.3 m 229 -> 380 m): the road and sidewalks under the deck moved down 0.97 m (median,
      1,710 m2, on 0.5 m cells). The new walls stand at the railway embankment (59 m) and behind the level sidewalks
      (169 m), upright as the user's photographs show the underpass; 166 m of the written file's are gone. West of the
      deck, the station's platforms (sidewalk areas between the tracks) rose 0.1 m, their edges 0.37 m over the
      track area for 0.26 m, over the measure's 0.3 m.
    - **Braník** (284 -> 325 m): the ramps up to the platform, on the survey's level within 0.1 m of IPR, stand 0.43 m
      over the tram's bed beside them, which lies 0.15 m under IPR. IPR's own step there is 0.29 m, smeared over its
      1 m cells. Not yet checked on pictures.
    - **Slánská** (158 -> 199 m) **and Hlavní nádraží** (276 -> 294 m): the streets under the decks moved down to the
      survey (medians 1.01 and 0.73 m, 269 and 495 m2). On 0.5 m cells more rises over 0.3 m went than came there (184
      and 196 m gone, 93 and 169 m new); the mesh's own measure counts more.
    - **Národní divadlo** (143 -> 131 m): the street over the underpass stays the cover's.
    - **Kerbs over 0.3 m:** the wall above a lower walkway (50 -> 77 m) has nothing moved more than 0.15 m, and its
      walls over 1 m are the same. Kerbs of 0.2-0.3 m rose over the measure's 0.3 m. At Vinohradská's crossing, walls
      over 0.1 m grew from 438 to 562 m: the kerbs IPR's raster rounded away stand again.
  - **Areas on the lidar:** an area off IPR by more than 0.3 m as a whole, or with more than half its vertices off.
    Carriageway areas: 22 / 25 / 8 / 7 / 19 of 590 / 699 / 583 / 209 / 468. Sidewalks: 59 / 65 / 57 / 23 / 53 of
    1236 / 1154 / 1064 / 448 / 736. Vertices off by more than 0.3 m: 3-4.5 % on the carriageway, 7-9 % on the sidewalks.
    The streets file's `.json` lists them under `survey`.
- **A street leaving a deck that carries it is held at the deck's edge; a multi-lane road has no sudden bumps; a deck
  is filled from its outline** (#1018 step 4, `tools/street_profile.py` `deck_joints`, `MULTI_FLOOR`; `src/terrain.js`
  `ringZ`; `tools/bench/lanes.js` `drive()`). Hlavní nádraží's ramp, line 9: past the bridge over the tram's cutting
  the survey's road area runs along the cutting's wall, its outline on the wall's foot (197.8 m) and top (203 m), and
  its surface sagged 2.7 m under the lidar (199.8 m where IPR has 202.5 m). Step 2's region rule keeps the survey
  there, a region touching a deck with IPR over it (#996), and the street's fit, loosened round where it stayed off
  its target, followed: in a car's drive a hump of 1 m and a fall of 14 %. The maintainer, #1018: for multi-lane
  highways we can expect no sudden bumps. So a street's piece that leaves a deck is pinned at the deck's edge where
  IPR sees open ground within 4 m of it (its terrain and the surface model within 0.3 m; 0.61 m apart at the
  abutment's edge, 0.05 m 2 m on) and the deck lies within 1 m of that terrain (a deck over a street stands a storey
  up); and a road of two lanes or more one way is loosened no further than ČSN 73 6110's least sag radius at 40 km/h,
  350 m (at its class's 500 m, the junction's real dip of 0.35 m past the ramp was held flat). Fitted to the lidar's
  open ground and the decks alone at 490 m, the ramp's profile is the one the drawn street takes now, within 0.06-0.08
  m. A deck's inside took its heights from its corners alone, by inverse distance to the fourth power: the
  Magistrála's ramp by Hlavní nádraží (road 66, 149 m, corners 11.5 m apart) climbed in steps, its grade 0-12 % every
  13 m; from its outline every 2 m, linear along each edge, it climbs at 4-6 %. Its foot, the two-lane link up from
  the junction (line 9 (1068, -305)), had its lanes laid 5 m off it: the network's kerb fit took the road in the
  tram's cutting 3 m below as its carriageway, joined by a parking strip, and cars rolled 150 % on the cutting's rim.
  A carriageway more than 1 m off the survey's height at the road's centre is no longer its own (`network.py`
  `FIT_LEVEL`; line 9: 1743 -> 1745 roads fitted); its lanes are on the ramp, 3.3 and 3.7 m either side.
- **A kerb is one 3D line in the ZPS survey**, with one height, shared by the road's and the sidewalk's
  outlines (`Hranice dopravní stavby nebo plochy`; a second line one kerb higher lies within 0.6 m at 4 %
  of them). Measured with IPR 1.5 m to either side (#21): along sidewalks it is the kerb's **foot**
  (road −0.005 / +0.006 m, sidewalk +0.095 / +0.109 m on lines 17 / 22); along line 17's platforms the
  **top** (+0.17 m over the road). The sidewalks' far edges lie +0.100 m over the foot: sidewalks are
  nearly flat across (a 2 % crossfall would leave 2–3 cm kerbs).
- **OSM's lowered kerbs show in the terrain at about half a kerb** (IPR 1 m into the raised area minus 1 m into the
  road, medians on lines 17 / 22): `kerb=lowered` +5.9 / +6.3 cm, `flush` +6.1 / +5.8 cm, `raised` +11.1 / +11.8 cm,
  no lowered or flush node within 10 m +11.4 / +11.0 cm. A `kerb=*` node lies within 1.5 m of only 33 % / 48 % of the
  crossing ends on a survey kerb, so a rule that lowers only tagged kerbs leaves most raised (#303). The kerb review
  list is not enriched in them (16 % / 33 % of listed areas, 18 % / 36 % of all kerbed areas), so its cards name them
  and they change no list (#142).
- **The survey does not show a lowered kerb; untagged crossing ends read lowered** (#303, lines 17 / 22, the survey's
  traffic-area edges against OSM's nodes on a kerbed edge): the kerb line at `kerb=lowered` nodes carries the same code
  (`TypDopravniStavbyNeboPlochy` 1, as 88-91 % of them) and sits level with its neighbours (its height against a line
  fitted 2-10 m either way: median 0.000 / -0.004 m, plain kerb 0.000 / +0.001 m); no inner-division line or second edge
  marks the crossing. IPR's step at crossing ends with no `kerb=*` tag, +5.7 / +6.3 cm, is the lowered kerbs' (+5.8 /
  +6.2 cm), not plain kerb's (+12.0 / +11.0 cm). So `tools/kerbs.py` lowers every crossing end to ČSN 73 6110's 2 cm
  unless OSM tags it otherwise (`data/truth.json` kerbFacts.crossing).
- **The lowered stretches live in the survey file's kerb report** (`provenance` … `checks.kerbs.lowered`), which
  `ground_mesh.lowered_kerbs` reads. A city tile's ground held the survey's areas alone until #1145 (2026-12-09), so
  from the tiles' first ground (#1010) every kerb at a crossing stood at its plain height there: the city's survey
  holds 9,989 stretches with a height. A tile now takes those within 6 m of its box (`city_tile.survey_of`). Tile
  e-1484_n-2084 against line 17's ground: 1,518 → 1,280 points over 5 cm apart, 4,552 → 4,110 of them from the street.
- **Street surfaces from the survey**: smoothing fits through the outline vertices (on straight kerbs only
  the corners, tens of metres apart) wave by ±0.5–1 m over 15–30 m; linear between the surveyed vertices
  is the smoothest surface (line 17: 3.6 % of samples over 8 cm against 7.3 % for the old street
  model, #21).
- **Regional DTM ZPS packages: what our tools rely on** (`tools/dtm.py`, `tools/gpkg.py`,
  `tools/registration.py`; audit of the 16 pinned packages of 2026-09-30, #63). What to compare after a
  format change (JVF 1.5.0.2 from 18 Nov 2026; refresh steps in DATA.md):
  - Files: each ZIP holds exactly `ZPS_OPL.gpkg` or `ZPS_KR.gpkg`; `fetch` unzips into the archive's
    name without `.zip`. `tools/dtm_packages.py` selects one OPL/KR month per district for the import,
    registration and rebuild: CURRENT's `dtm` group wins; unpinned districts use the newest local date
    with a warning when several are present. If the pinned pair is unavailable, a newer local month
    may be used with a snapshot/month warning for rebuild-before-publish refreshes; incomplete pairs fail.
  - Layers: classified by the type code, `table.split('#')[-1].split('_')[0]` (the codes in `dtm.py`'s
    table; registration matches a table ending in the code or containing `#<code>_`). Full names matter
    too: height lines need `Hranice` in the name. (The ground-height cloud built from the
    `Hranice_dopravní_stavby_nebo_plochy` … `Terénní_hrana` lines was retired in #21: surfaces are
    linear between their surveyed vertices.)
  - Attributes: only `UrovenUmisteniObjektuZPS` (nullable INTEGER on 981 of the 1,062 layers, absent on
    81; absent or null = level 0). The geometry column is found from `gpkg_geometry_columns` (now
    `shape`).
  - Geometry: OPL polygons / multipolygons (XY); KR line strings with Z (boundary heights) and points
    (registration). `gpkg.py`'s WKB reader takes base types 1–7 with ISO / EWKB Z and M (M dropped) and
    envelope codes 0–4: curved types would need work. The blobs carry no envelope (flags 0) and the packages
    no R-tree index, so a reader that wants only the features near the line reads every box through GEOS
    (`gpkg.features(keep=)`, #517): of line 17's districts' 1 891 580 line and 199 246 area features, 8.7 % and
    9.4 % have a box that reaches its corridor's 40 m cells.
  - CRS: everything is EPSG:5514 metres, M = 0, and no tool reprojects or rejects another CRS.
  - Per district (OPL polygon / KR line / KR point layers): Praha 1 50/28/61, 2 43/26/52, 4 49/28/60,
    7 45/28/56, 8 53/29/63, 10 49/27/62, 12 50/29/58, 17 43/26/47.
  - Versions: the GPKG `user_version` 10301 is GeoPackage 1.3.1, not the JVF version. The GPKG ZIPs
    carry no JVF header; the matching Praha 2 JVF packages say `VerzeJVFDTM=1.4.3`,
    `DatumZapisu=2026-10-01` (OPL SHA-256 `ba86e8f6…`, KR `3384bf02…`; not in the snapshot).
- **The survey under the track beds** (#547, #548, 2026-11-13):
  - Beds are as wide as the survey's area of their style (tram, green, rail), else the style's median width
    measured there: embedded 1.7, panels 1.9, grass 2.0, ballast 2.5 m (`tools/track_beds.py --calibrate`).
  - The survey's raised areas (platforms, sidewalks, islands) lie inside the bed outlines over 1 800-4 200 m² per
    line. Laid under the beds with the street, they flattened 4-5 times the kerbs (line 9 345 → 1 571 flat kerbs).
    They keep their height: a sidewalk inside a bed's outline means the bed is too wide there, and the raised area
    is drawn over it anyway.
  - The survey's street triangles, split to 5 m, rose over a bed between their corners even with every corner
    laid under it (Spojovací's loop, line 17 s 2350). Near every drawn track they are meshed to 2 m
    (`terrain.js` `nearTracks`); each 4 m outline piece is split by its own midpoint, the same for both
    neighbours, so no shared edge gains a point on one side only.
  - Where the band past a bed's edge caps one area's vertices and its neighbour meets it along a longer edge with
    no vertex there, a 3.3 cm seam opens (line 23 s 2332-2460, a track 2.4 m away): +18 and +20 `seams3` on lines
    22 and 23.
- **The survey on our bridges** (#549, the maintainer's photos and Street View):
  - Level-1 walkway areas sometimes carry the parapet's top as their surface: Krejcárek's tram areas 0.9-1.3 m over
    the rails, the strip at Modřanská škola (line 17) 0.61 m, Čechův most's sidewalks 0.66-0.73 m (really a kerb
    over the road). `flushDtm` lays them; a flat deck takes its parapets from them.
  - A level-1 street's kerb line is its foot, as on the ground (#979): on Čechův most (line 17 s 12988-13175 since the
    route of #950) it lies at the rails' and the road's height on all 11 sections every 15 m (-21 to +6 cm), and the
    sidewalk's back edge, its only other height, is the parapet's plinth over the south third (+0.28 to +0.68 m over
    the kerb line), +0.00 to +0.24 m elsewhere. Until #979 `tools/kerbs.py` passed over every area off level 0, so no
    deck sidewalk had a step: it rose from the road's level to the parapet's. `kerbs.decks` gives them the kerb and lays
    a point 0.3-1.3 m over its kerb to it (higher is a stair or another structure, kept): on the built data of
    2026-12-02, 133 raised areas on decks (lines 9 / 17 / 22 / 23 / 37: 22 / 46 / 10 / 11 / 43) and 134 points laid,
    123 of them on line 17; Čechův's sidewalks then stand +0.03 m over the rails at the kerb (-0.07 before) and +0.22 at
    most at the back (+0.79).
  - The kerb's step is counted from the carriageway's height at the shared point, not from the raised area's own:
    the decks' pass (`tools/zps_decks.py`) lays each area's points on its bridge's model by itself, and the two part.
    At Krejcárek (line 37) the sidewalks' points lay -0.30 to +0.25 m off the road's, so own height + KERB left 121 of
    the line's 235 deck kerb points off the step, 26 of them under the road (the data of 2026-12-03). With the road's
    height + KERB, 229 of 235 stand 10 cm over it (lines 9 / 17 / 22 / 23: 152 of 154, 440 of 441, 56 of 56, 86 of
    86). A point more than 0.3 m from the carriageway's (`DECK_SAME`; 9 points on the five lines, up to 2.8 m) is
    another structure's edge at the same place: it keeps its height and is no kerb.
  - A span from OSM's bridge or the survey's level-1 bed includes the walled ramps up to the bridge: IPR's bare
    earth lies 0.0-0.4 m under the rails there and 2.3-14 m under the spans' bridges (`line_structures.py`
    `ramps`). The ramps stay spans: off a span, the street flush pulls the street beside a walled ramp up to the
    track (Modřanská, 40 kerbs).
  - The bed on the ground ends at the deck's end (`ground_partition.py` `bed_pieces`, #594): near a span the route's
    decks (spans less ramps) decide, not the lidar's 2.5 m test; the two parted by one 2 m bed sample at every deck end,
    and the bed stopped up to 2 m short, a terrain or survey triangle falling under the rails (line 17 s 4062, 5076:
    1.07 and 1.67 m under the bed top). A deck's walkways where the survey has no deck under our track (Krejcárek's
    north end) are laid all the same (`flushDtm`).
- **Open track from the lidar** (#591): the rail top stands 0.14-0.18 m over IPR's bare earth on open track
  (ballast or grass) and -0.02 to +0.02 m on paved track (DI heights only; where our heights come from the lidar the
  measure is circular). It does not tell ballast from grass.
- **What a track is laid in where nobody has looked: IPR's network scheme** (#1112, `tools/ipr_track_scheme.py`,
  `data/city.scheme.json`; the measurements: [research note](research/track-surface-sources.md)). The scheme in IPR's
  track standards names one of eleven surfaces for 320 of the graph's 346 km (the rest depots and yards). It is the
  styles' baseline under every source that looked at the place:
  - Against the lidar its open track stands a median 0.18 m over the ground and its paved classes 0.00-0.02 m; it
    agrees with 15 of the maintainer's 17 surface answers; on the orthophoto the list and the lidar were right against
    it at 10 of 10 places and it was right against the default at 4 of 4.
  - **Its borders lie a median 45 m off along the track** (a quarter within 15 m, three quarters within 125 m), and
    whole stretches are shifted: on Evropská its stops' asphalt lies about 90 m from the platforms' holes. So a
    short piece of its open track or grass beside a section whose source saw the border is not laid
    (`SCHEME_BORDER`), and the exact borders are the maintainer's, piece by piece (#1114).
  - **"Open" is not always ballast:** sleepers in ballast at Kotorská, Ládví, Říčanova, Dědina and on the Hlubočepy
    viaduct, a bare concrete slab on Trojský most (the orthophoto, 2026-12-07). Its open track is not laid on a
    bridge or in a tunnel.
  - The scheme draws grass through some stops and asphalt between them; a platform's hole in grass takes the
    scheme's paved class only where the scheme has one there.
  - Concrete pavers (5.6 km) have no style yet and are laid as panels; the rails' profile it also draws (49E1 on
    79 km) is kept in the file and read by nothing.
- **The ground partition on the five lines** (`tools/ground_partition.py`, #507, 2026-11-16): the survey covers 6-14 %
  of a line's box and holds almost every bed: the bed class (outside the survey) is 0.013-0.023 km² a line, 20-46
  pieces. A bed sample is on a structure where its ground lies over 2.5 m from IPR's: of the samples along the route,
  the test agrees with the route's spans and tunnels on 1,255 of 1,582 there and calls 22 elsewhere structures; the
  ones it keeps on spans are span ends and low decks. OSM's footprints lie up to a metre off the survey's outlines of
  the same walls: 3,400-11,400 strips under 1 m wide a line (6,300-16,100 m²) lay between them, joined to the plots.
  The city mesh's triangles in a box dropped under the classes above: 11-29 % (line 22 11 %, 17 13 %, 23 18 %, 9 24 %,
  37 29 %); the cut ones' remains roughly double their count.
- **Raised survey areas over the rails** (#508, 2026-11-16): a raised area (sidewalk, island, median, platform) over a
  rail almost always crosses the track, its axis in it: line 37 11 of 11, line 17 32 of 35 (699 of 712 m of rail under
  them). They are pedestrian crossings over a reservation at its stops, classed sidewalk (line 37 U Elektry – Sídliště
  Hloubětín), and the survey's platforms or sidewalks lying over a track. #512's sidewalk profile raises them 8-32 cm
  over the rails, where the page keeps the survey's own heights under the rail heads; the ground mesh lays one across a
  track flush with the rails within the beds' outline. Bridge tracks (`b`) have no ground bed (the page's `bedsNear`
  skips them): their ends on the ground had made bed pieces without a bed surface, 961 corners on line 17. Where one
  DI track ends and the next begins, their rail points lie 1-3 mm apart and their beds' quads leave a sliver between
  them; a mesh point on the 1 mm grid there took the nearest quad's plane, up to 15 mm off the rail on line 37: the
  ground takes the rail's own height at a point on a rail (`ground_mesh.on_rails`). What reaches a rail without crossing
  the track lies at the bed's height within 5 cm of it (`ground_mesh.rail_band`): line 17 s 17128's stop island, classed
  sidewalk, lies along the outer rail (9.5 cm over it before), line 9's depot hall (a plot) over its tracks' ends.
- **Geoportál's retaining walls and the walls the page drew** (#765, measured 2026-11-19). The page drew two kinds of
  wall on top of the ground until #765. Invented ones (`corridorWalls`): where the 10 m terrain grid rose 1.5 m over
  the track 8-15 m beside it, a face 7 m from the track; 1-4 runs a line, 15-126 m, 21.5 m tall at the Vyšehrad
  tunnel's mouths. And Geoportál's retaining walls (`data/city.geo.json`: a line and one height a wall, 5-9 a line,
  593-1,641 m) as slabs. Against the survey: 54-75 % of Geoportál's length lies within 2 m of a survey wall line or
  wall area, and with the paved strips up to 1 m across 85-95 %: the survey has many a wall's face as a paved strip
  (under Letná, line 17 area 4166: 0.44 m across and 290 m long, its foot's line along the road and its top's behind
  it). What is left, 35-318 m a line, are walls of the ground from Geoportál's line and height (`wall_lines.retained`):
  such a line lies a metre or so off the raster's rise, and under a steep bank the raster has no step to fit (a
  side's fit read back to the line gave the top anywhere between 191.3 and 195.3 m within 30 m of wall), so the top
  is the foot plus the height, no higher than the ground 4 m behind. A strip that is a wall's face: its outline has
  the foot one side and the top the other without two neighbouring points climbing (`ground_mesh.two_sided`: 10-87
  such strips a line beside the 52-155 that climb); triangulated on its outline it stood as teeth 10 m wide, hidden
  behind the page's slab. The slab was 3.9 m all along; the survey's top steps between 1 and 4 m.
- **A street in a rock tunnel** (#771, measured 2026-11-20). The mirror of a street under a deck: in the Vyšehrad
  tunnel (line 17 s 11385.8-11424.0, the only tunnel through rock on the five lines; lines 9, 22 and 23 have covered
  stretches the lidar is not 8 m over) the lidar is the hill over the vault, and the survey's level-0 areas inside
  (the road beside the tracks, a wall area at each mouth) took the street surface or their outline, which rise with
  it at the mouths: the road stood 4.3 m over the track 1.9 m beside the axis at s 11388.8, a dark spike in the south
  portal, and two slabs in the north one. The page leaves out the terrain in the corridor and nothing else
  (`src/groundDraw.js` attachGround). OSM's tunnel starts 3 m before the lidar's cliff there (s 11385.8 against
  11388.5). In the corridor (8.5 m either side, the page's vault) a survey corner 0.5 m or more over the rails lies
  at the rails' level, and no wall stretch holds it (`ground_mesh.off_the_hill`). The north gate's own masonry is in the survey as one
  wall-like strip 0.64 m across (area 1237): the arch's line across the road and, as a sliver, the wing wall along the
  sidewalk from the pier (197.22 m at s 11424.8) to a point on the ground 12 m on. Stood up as a wall its top fell
  with that line, a grey cone 4 m tall by the road seen from inside the tunnel. A wall-like area with a corner on the
  hill inside the corridor is the portal's masonry: within 15 m of the corridor all of it lies at the rails' level
  (`ground_mesh.portal_masonry`). Street View of September 2025 (the maintainer's links): a flat road, kerbs
  and sidewalks, a stone gate and a wing wall about 6 m tall; nothing draws a portal's masonry yet.
- **Tunnels by rule** (#1152, measured 2026-12-08 on batch M's data; `tools/tile_tunnels.py`, `tools/graph_structures.py`).
  - *What OSM's tags say.* Of the city's tram ways in a tunnel by the old rule (`tunnel`, `covered`, a layer under 0),
    21 are `tunnel=yes` (1,540 m), 87 `covered=yes` (8.6 km) and 86 `tunnel=covered` or `building_passage` (8.1 km):
    the depots' halls; and 7 have a layer alone (530 m), all of them Barrandov's cuttings (`cutting=right`,
    `layer=-1`), the stop Chaplinovo náměstí in one. `tunnel_kinds` names each run `tube` or `hall`; a layer under 0
    on a cutting is no tunnel. On the graph: 25 tube runs, 1,406 m; 37 hall runs, 1,416 m.
  - *OSM's ways lie 3-5 m off the graph's tracks underground* (drawn with no picture; `graph_structures` matches within
    2 m): the runs break (2-3 m apart at edge 229's 1066-1069 and 1163-1165) and edge 230 has none for 103 m under
    Barrandov's roundabout. A tunnel is its runs joined (6 m) and the stretches beside its longest (8 m).
  - *OSM's portals are right, the survey's and the lidar's steps are not.* At the west tunnel's two mouths the
    orthophoto has the track going under at OSM's ends within 2 m (edge 229 s 638.7 and 797.8); the survey's
    underground area ends at 635.0 and 789.2, the tiles' ground stepped at 803.5 at the east one and sloped over 6 m
    (s 644-650) at the west one.
  - *The survey tells a tunnel from an underpass.* The 9 structures: 4 have the survey's floor under them (level -1,
    over 86-100 % of their length) and no deck over: Barrandov's two (214 m and 163 m; the tram's area with a walkway
    either side, 11.4 and 12.1 m across), Třebenická (90 m under the roundabout of Střelničná, 8.3 m) and Vyšehrad
    (38 m, 8.7 m); 5 have a deck over 91-100 % of them and the ground's floor under: Těšnov and Hlavní nádraží under
    Wilsonova, Seifertova under the railway, Na Veselí under 5. května, Nádraží Zahradní Město. Those are underpasses,
    a bridge's to roof (#449).
  - *A street over them is untagged* (#449, measured 2026-12-24, extract of 2026-11-04). OSM gives the ways over a
    track's tunnel no bridge, tunnel or layer, so each was a level crossing with the track below: 26 records of 13 road
    ways and 38 of footways (Barrandov 28, Třebenická 14, Zahradní Město 10, Těšnov, Hlavní nádraží and Na Veselí 4
    each). Read on the leaf-off orthophoto every one passes on top; none runs in the tunnel, none shares a node with
    the tram way. `covered=yes` is no sign of the lower level: Zahradní Město's covered footways are the platforms of
    the railway, on the deck. `tools/street_graph.py` `track_crossings` records none of them and `deck_stretches` lifts
    the roads on a survey's deck; the roads file's `over` lists every place (F8). One more street ends 0.5 m from the
    track over Barrandov's tunnel (way 1484635509) and is no `touch` of it: one decision, `OverTunnels`, for both. An
    exception is a fact at its place (`tunnelRoads`), or OSM's node shared with a tram way of the tunnel: 12 ways have
    one, the busways and the service road in the underpasses, tagged tunnels or meeting them at a portal, along the
    track. `streets_diff.py
    OLD NEW --over` holds the count: 64 went at 64 places, none came (2026-12-27).
  - *A break in a tunnel is false where OSM's nearest tram way is still the tunnel's* (`graph_structures.py` `whole`,
    measured 2026-12-27): along all 7 false breaks (six of 2-3 m, one of 103 m) the nearest way lies 0.4-4.9 m off and
    is a tunnel's at every metre; along the 4 true ones (83-219 m) it is open track within 0.9 m. Every tunnel way
    says `tunnel=yes`; none is one by its layer alone.
  - *A deck's edge in the tiles' ground is a slope*: the cutting's wall is spread over 1-5 m past the survey's deck, so
    a span whose ends stand on the ground there hung up to 5 m under its deck (Zahradní Město). `ABUT` puts them 5 m out.
    A footway's stations took their deck by the ground next to it (`onto_decks`), which is that slope: over the
    tunnels 49 of 111 stood on the cutting's floor (2026-12-27). `tools/tile_network.py` `over_decks` follows the deck
    from the place in `over` instead: 84 of 85 on it, the other a gap in the survey at Zahradní Město.
  - *The shape.* No source has it. The rule: `round` under 12 m of ground or more at the middle of its length
    (Vyšehrad: 20 m), else `square` (Barrandov 6-8 m, Třebenická 6.6 m); the ground over the cut and covered ones
    reaches 11 m, so the old 8 m took the 94 m under Barrandov's roundabout for rock. Whether Barrandov's and
    Třebenická's tubes are boxes is the rule's guess, not a fact.
  - *The ground.* The tiles' ground over a tunnel is the street over it. Before: the rock tunnel's rule
    (`ground_mesh.off_the_hill`) laid the survey's corners 8.5 m either side of that 94 m at the rails' level, a
    trench where the roundabout is (4,573 corners of tile e-1493_n-2097), and the ground sloped into the mouths. With
    `ground_mesh.tube_ground` (square tubes; Vyšehrad keeps the rock tunnel's rules) the metres of track with ground
    inside a tube, read across the tram's width (`tile_tunnels.measure`): Barrandov east 135.4 -> 0, west 41.0 -> 0,
    Třebenická 16.6 -> 0 (five tiles built locally; Vyšehrad's 3.8 m as before).
  - *Vyšehrad's mouths* (measured 2026-12-15 on data 2026-12-14a, tile e-1488_n-2092 built locally). The rock tunnel's
    rules read a corridor, not a tube: the line page cuts its own hole in the hill there (`src/world.js` attachGround),
    and the tiles have none, so the raster's cliff stood in both mouths. 3.8 m of track had ground under the vault,
    and from the road at the south mouth the vault did not show at all. With the round tube under `tube_ground` too
    (the hill over it, the approach at the rails, the mouth open): 0 m inside and 0 m over the rails within 30 m
    outside. The survey reaches past a mouth into the hill: the road (area 4609) 3 m, the grass strip east of the
    track (6894) 2 m. At its own heights, 13 m under the hill, that left a slot whose step stood in the vault's wall, a
    green band inside the south mouth. Over the tube and beside it between the mouths the ground is now no lower than
    the raster (`ground_mesh.beside_tubes`); in front of the mouths the corridor's rules hold as before (the road at the
    rails, the north gate's strip). The rock's side of each mouth: the north one has the sidewalk at the rails for
    1 m and the rock 7.5 m over the rails 2 m out; the south one the cliff from the cut's edge (1.0 m over the rails
    0.5 m out, 3.6 m at 1 m). So a wing wall stands at the south mouth's east side (5 m long, falling with the cliff)
    and none at the north. The real north gate (the place `vysehrad-tunnel-mouths`, Street View) has battlements and a
    wing wall 6 m tall along the sidewalk: drawn from a fact, a later step.
  - *The overhead line.* The rule stood 44 poles inside Barrandov's two plans, on the street over them; in a tube it
    stands none now. Třebenická's 9 and Vyšehrad's 4 rosettes are the archive's, on the walls. At 5.34 m the wire ran
    over Třebenická's roof, where the street leaves 4.6 m; under a box it now hangs under the roof
    (`tools/edge_wire.py` reads `tile_tunnels.roof`): 5.2-5.34 m in Barrandov's west tunnel, 4.6-5.34 m in the east
    one, 4.4-4.7 m under Třebenická's roundabout. Vyšehrad's vault is left as it was.
  - *The top of rail in a tube* (measured 2026-12-09 on `data/city.heights.json` of graph dd3fa0d9: 606 samples every
    2 m on the survey's 52 underground areas, the floor filled from its corners' heights). The rails lie within
    -0.18 ... +0.29 m of their floor in Barrandov's two tunnels and Vyšehrad's and on one of Třebenická's tracks (edge
    1608: DI's even 2 %, 290.47 -> 292.25 m). The other (edge 1605, DI alone; the six records' accuracy classes alike)
    sagged to 290.06 m, up to 1.09 m under the floor over 85 m, the two tracks agreeing within 2 cm at both mouths:
    the maintainer saw them at two heights in the tube. `height_answers.snap_to_neighbour` did not see it (the sag
    is longer than `SMOOTH_WAVELENGTH`); `off_the_floor` gives such a stretch the neighbour's heights where the
    neighbour keeps to the floor (14 bins of 5 m, all at Třebenická; after: -0.15 ... -0.01 m). The floor's last
    corners at a mouth carry the street's height (1.8-2.4 m over both tracks) and two lone samples lie 0.55-0.70 m
    off elsewhere: the rule leaves them.
  - *The mouths' openings* (measured 2026-12-09 on graph 5aebb959; `tile_tunnels.opened`). Barrandov's four mouths
    open along a wall round the cutting's end, a U in plan (the maintainer's marked orthophotos, #1152), not on a line
    across. The survey has that wall as a line (level 0) at the east tunnel's two mouths: closed by the line across
    its two ends 12 m out, it holds 110 and 127 m². At the west tunnel's its walls end 9 m or more short of the
    mouth; the U is traced from the orthophoto along the parapet's outer edge, where the survey draws it (data/truth.json
    `tunnels`, 134 and 157 m²; traced the same way at the east tunnel's west mouth, the line lies within 0.3 m of the
    survey's). The U's rounded end crosses the tracks up to 2 m inside OSM's portal: it is the roof's edge over them.
    At three mouths its sides stand 0.5-1.1 m from a track on the portal's line, where a wall down to the rails would
    stand in the tram's way; the box reaches 2.0, 1.0 and 2.5 m further out under it, to where they stand `CLEAR`
    (1.7 m) or more off every track, and only from there out are they the cutting's walls. Třebenická's survey has no
    wall across a track by its mouths; they stay lines across.
- **A street under a deck** (#761, measured 2026-11-20 on the batch's first build). The street surface follows the
  tracks onto a deck, so under the deck it has the deck's level. A level-0 street area on a span keeps its own
  outline for that reason, but one whose outline lies on two levels (`climbs`) cannot, and since #762 took the street
  surface whole: the road under the Modřany viaduct (line 17 (-2428, -9241), area 7120, 1.4 ha with the ramp's
  roadside in one outline) stood at 205.3 m where the lidar has 197.6 m, a slab in the viaduct 1.04 m over the
  deck's underside. The lines' check `groundUnderDecks` found it (0 → 2 places), not the place's sections, which
  lay beside the ramp. Such an area's corners under a span that the street surface puts 2 m or more over the lidar lie
  on the lidar (`ground_mesh.off_the_deck`); the place's steep faces fell from 75.9 to 4.8 m².
- **Under decks that are not ours** (#824, measured 2026-11-26 on places, main e040f22's build against the branch's).
  The maintainer's notes on line 9, from batch C. Since then:
  - A bridge's parapets are wall lines at level 1 or 2, and IPR has no bridge in it: by Motol (line 9 (-6430,
    -1326), deck 5881 at level 2, 285.9 m) the raster is Plzeňská 7 m down on both sides of each parapet. The strip
    between a parapet's two faces reads the line's own height, and the step to the road made upright faces from the
    road to the deck along both of the deck's edges. A wall line of level 1 or above standing 0.7 m or more over the
    raster on both sides (read 2.5-4 m off) makes no stretch (`wall_lines.over_open_ground`); a walled ramp's side has
    the ramp's top beside it and keeps its stretch. Motol's walls over 0.3 m: 358.2 → 78.1 m, the largest step
    along the road under the deck 7.58 → 0.01 m.
  - A street under any of the survey's areas of level 1 and above but a roof, or within 1.5 m of one, goes through
    `off_the_deck` as under our spans (`ground_mesh.under_decks`). The hump under Slánská's road bridge (line 9
    (-8253, -1375), deck 9317) is gone in batch D's file already; there the parapet's stretch had held the ground at
    the deck's south-west corner, and without it the street surface stood 3.7 m over the raster 0.5 m outside the
    deck. Within 1.5 m (a wall's hold) it lies on the raster again.
  - A car on a road that is no bridge stands on the ground file's own surface (`src/terrain.js` `at`, the file's
    lookup), so the car under Slánská's bridge stood on the hump.
- **Abutments: the wall the survey does not have** (#763, measured 2026-11-19). Where a deck lands, the survey's wing
  walls along the ramp are wall lines; the abutment's face under the deck is not. At the Modřany viaduct (line 17
  (-2393, -9247)) the two wing walls' lines turn by 0.5 m at the face's corners and run on along the street at its
  level; without a line across, the ramp's side strips fell 4.5 m in their last metre. The bed's end is not the face:
  the bed reaches the deck's end (#594) and overhangs the abutment, by 1.3 m there. Nor is a span's end: the route's
  span runs s 3971-4152, the ramp included. `ground_mesh.abutments` finds the face behind the bed's end where IPR's
  raster crosses the middle between the ground the deck leaves and the ramp's top; its ends are the wing walls' points
  there that stand over that ground, else the first wall line across, else the bed's edges. Walls that meet: a corner
  past a stretch's free end is left (the ground has no step there), but where two stretches meet (a wing wall and the
  face, a wall's turn) the wedge outside the corner is past both and stood as leaning faces; an end within `WALL_JOIN`
  of another stretch is not free, and a corner at or past such an end reads the wall its triangle's centre lies by.
  No step in the raster, no wall: at Krejcárek (line 37 (3954, 380)) the embankment and a stone cone run under the
  deck's end and the line makes no stretch; that abutment is the structure's (the bridge model, #742).
- **Terraces: where the lidar's ground is not the ground** (#663, measured 2026-11-19). A lawn or a yard on the lidar
  (`g`) lies on the city mesh inside (#444). 38-108 of them a line (of 1,375-3,663) have an outline over 1 m above
  IPR's raster (its points' median); 4-70 lie over 1 m under it. Those over it are of three kinds: terraces inside
  walls as high (a raised courtyard, line 37 (7590, 743): six beds 2.1-3.7 m over the raster, their walls 2.2-4.2 m),
  areas on a deck or a roof, where the raster is the ground under the structure, and outlines that are off. A
  terrace keeps its own outline's surface (`ground_mesh.terraces`: over 1 m, and touching a wall whose outline stands
  as far over the raster): 2-10 areas a line, 18-3,628 m²; the others, 28-105 a line and 0.7-4.0 ha, stay on the
  lidar. The median keeps the raster's smear out: a lawn along a retaining wall's top has only that edge over it. A
  footpath that touches a terrace and has a quarter of its outline's points over 1 m above the raster runs onto it
  and keeps its own outline too (`beside`: 0-5 a line); a street's sidewalk along a terrace's foot touches it with
  none of its points over (2-3 a line, up to 2.3 ha) and stays on the street surface. Not solved: one area on both
  levels (line 37 green 4451, 8,164 m², 37 % of its points over): its strip between a wall and the footpath is a
  pit.
- **Fine cells only by a wall** (#770, measured 2026-11-20). #762 cut every street and lidar-ground cell that bends
  by 0.5 m to 1 m cells, so that the ground beside a wall could carry its two levels. On the lidar's ground away from
  any wall the fine cells draw the raster's bumps: the sides of line 37's cutting at s 2340 as lumps with a spike
  (walls the build had no line of: the next entry). The batch's seams of 10 cm (441 -> 536 on line 37, mostly
  paved / paved and not at a wall) come from there. A lidar-ground cell is cut finer only within 5 m of a wall
  stretch: every place's section holds as before (Chotkova's terraces need the fine cells: without any, 2.25 m of its
  section slope against 1.75), and the steep faces that are no wall fall at four places (Žižkov's depot 41.6 -> 21.9
  m², Krejcárek's abutment 88.5 -> 70.3, Letná 149.0 -> 125.0, Chotkova 498.2 -> 482.2). The price: the ground lies
  farther from the raster where the raster bumps (4.5 m of a 24 m section along that bank more than 0.5 m off, none
  before). Streets keep their fine cells.
- **A long outline edge is a chord over a crest** (#638, measured 2026-11-27 on ground batch E). A median, an
  island, a parking strip or a cycle path off the lidar keeps its own outline's surface (`SurveySurface`), and the
  survey has its heights at the outline's points only: a kerb along a street runs 10-60 m between two of them (per
  line 149-652 such parking edges, 13-179 median edges, 8-493 of cycle paths). Triangulated, the edge is a chord,
  while the street and the beds beside it follow the lidar over a crest or through a dip. Mariánské hradby, lines
  22 and 23 (-1040, 920): the median between the tracks, its south edge two points 27.6 m apart (243.92 and
  242.35 m) over the hill's crest, lay 0.17-0.22 m under the upper track's bed for 28 m, 13 sunk kerb samples.
  `ground_mesh.bent` lays a point every 2.5 m along an edge of 10 m or more: the chord's height plus the lidar's
  offsets from its own chord, fitted by t (1 - t) (a + b t), so the surveyed heights stay and what the raster
  reads at a kerb cancels. Half the long edges leave their chord by a median 0.05 m (the raster's noise at a
  kerb): only a curve of 0.08 m or more is taken, on 30-112 edges a line (0.9-2.6 km; a median 0.10 m, at most
  0.43 m), and none where the lidar leaves its chord by over 0.5 m or steps 0.15 m between two points (a wall's
  foot, a bank). At the median the step from the track's bed is 0.20 -> 0.10 m; the rest is the survey's own
  level at its points, 0.11-0.15 m under the lidar there, beside a track the lidar rule moved off its record
  (#825): no rule yet. Paved yards are left out: #750 moves them whole to their raised neighbours.
- **A paved yard whose sheet misses the ground** (#638, measured 2026-11-20). A paved yard has surveyed heights on
  its outline only, and inside it is a sheet between them unless that sheet misses IPR's raster by more than 0.5 m
  at the 95th percentile (`zps_inside.MISS`), when it lies on the lidar. Under that limit a yard can still be far
  off at one side: line 23 s 557 (-2564, 434), area 3398 (2,031 m², 0.43 m at p95), lay 0.5-0.9 m under the raster
  beside the sidewalk that cuts through it and 0.29-0.37 m under that sidewalk: a step with its wall, over the
  0.3 m `ground_mesh.meet_raised` closes. Of line 23's 707 paved areas kept as sheets, 215 (2.4 ha) are within
  0.2 m of the raster, 308 (6.5 ha) 0.2-0.5 m off and 184 (1.2 ha) farther (held off the lidar: covered, small,
  the maintainer's or the rails' verdict). A paved yard's limit is 0.3 m (`MISS_PAVED`, the step that can be closed): 107-286
  more paved areas a line lie on the lidar (line 9: 706 -> 958, 44.6 -> 50.6 ha; 17: 409 -> 673; 22: 595 -> 881;
  23: 286 -> 464; 37: 221 -> 328), and nothing else in the survey file changes. At the place the step is 0.06 m
  (0.29) and the walls over 0.3 m in its 80 m square fall from 99.2 to 40.3 m. The old limit's reason was the
  page's drape (a yard on its 2 m terrain in 5 m triangles: 8 cm waves the street check read); the ground file lays
  lidar ground in 5 m cells of the city mesh, and the lines' `streetWaviness` comes with the batch.
- **A lawn at a sidewalk's edge is no kerb** (#770, measured 2026-11-26 on the published ground of batch D). A lawn
  or a yard on the lidar and a sidewalk on its street surface part by 0.05-0.3 m at their shared edge, and the weld
  took the pair for a road at a kerb (`STEP`'s 3 cm): an upright face along the edge, a dark line at a grazing angle
  (the maintainer's note from Královka, line 23, also in the grass). Within 45 m of (-2890, 140): 234 m of such faces of 3-30 cm between grass and sidewalk,
  100 m between grass and the tram's area, 83 m between sidewalk and the tram's area. IPR has the same difference
  a metre either side (12 of 13 faces within 5 cm) and, at 1 m a cell, cannot tell a kerb from a bank; the maintainer:
  only the stop platforms there have a kerb over the track, the green patches rise in a smoother slope. The weld now lets a lidar corner within `MEET_STEP` of a raised top corner take
  the edge's height (`ground_mesh.weld`); its face rises to the lawn's own ground from there. In the 1.5 km square
  round the loop 13,299 lidar corners stood over 3 cm off a raised edge and meet it (5,454 over 10 cm). What stays:
  a difference over 0.3 m; the faces between grass and the tram's area, which are the bed 0.10-0.18 m under the
  street surface on the loop's other tracks (#539's kind); a branch track's bed against the route's in a switch
  (#732).
  - **The shift fades into the lawn** (`ground_mesh.meet_lidar`, over `MEET_FADE`, an area's corners from its own
    edge corners). Moved at its edge corner alone, a lawn stood as a sliver wherever one of its 5 m lattice corners
    lay near the border: at (-2889.000, 144.000), 4.6 cm inside the border corner welded to the tram's area, 7 cm
    over it, two slivers at 57-67 degrees running out along the lattice's lines for 3.7 and 4.7 m. The page draws
    the ground double-sided, and such a sliver's back side shows as a dotted dark line at a grazing angle (the
    maintainer's second picture, the grass strip from the cab; the drawing side is on #734). A section across it: a
    largest step of 0.09 m on the published ground, 0.03 m faded.
- **A parking area is such a yard** (#800, measured 2026-11-21 on ground batch C). It has heights on its outline only,
  from the survey's lines in height class 5 (a mean error of 0.35 m). The bay along Vinohradská's north carriageway
  (line 9 s 15360-15420, area 3091, 822 m², 0.42 m at p95) shares one such line with the sidewalk behind it; one
  point of it, (3214.13, -1444.59), stands 0.38 m over IPR between points 31 and 35 m away, and the bay, a sheet
  up to it, stood 0.18 m over the sidewalk where IPR has it 0.2 m under: 15 sunk kerb samples. Held to `MISS_PAVED`
  as paved yards are, 41 / 44 / 29 / 9 / 37 parking areas lie on the lidar (lines 9 / 17 / 22 / 23 / 37; 18.1 ha of
  the 41 ha of parking), the large lots most of all. One with over a third of its inside under a cover keeps its
  sheet (`zps_inside.UNDER_COVER`): `zps_ground.judge` calls an area covered only when it is off IPR at its outline,
  and the two car parks under the Magistrála's bridges at Hlavní nádraží (areas 232 and 233, 50 % and 93 % under
  level-1 areas) fit there while IPR inside them is the bridges: on the lidar they raised the place's steep faces
  from 379 to 640 m². Paved yards under a cover are judged as before (34 on the five lines lie on the lidar with
  over a third under a level-1 area, 0.8 ha).
- **A parking area is the road's to a kerb** (#800, measured 2026-11-23 on ground batch D). The street surface covered
  the road and tram areas only, so beside a parking area the sidewalk's kerb had no plane: its walkway lay on the fill
  to IPR, which rounds the kerb away, and the bay on its outline, 6-8 cm over IPR at line 9 (-8655, -1214), met it
  level. 138 of batch D's flat kerb samples drawn from an outline lay between a sidewalk and a parking area, and 72
  more spread into a ramp. The road's fill now takes the parking areas as it takes a junction's middle
  (`street_profile.parking_area`; a car park over a third under a cover keeps its sheet), and the sidewalk stands a
  kerb over a bay as over a road, unless IPR reads the two flush. IPR's step from 1 m out to 1 m in, its median over
  ±1 m along the edge, is under 0.03 m at 26 % of the 25.6 km of sidewalk kerb beside parking on the five lines and
  at 10 % beside a road or tram area (medians +0.092 and +0.114 m). The excess beside parking is 16-17 points at
  every threshold from 0.03 to 0.07 m, so the flush bays read under 0.03 (`PARK_FLUSH`). Read less the ground's slope
  1.5-2.5 m either side, the step tells them apart worse (26 % of the road's kerbs under 0.03): the road's camber and
  the sidewalk's crossfall enter it. Built so on the five lines, the parking cells lie within 1.1-1.2 cm of IPR at the
  median, p90 4-5.5 cm (batch D's ground at the same cells: 4-5.5 cm, p90 15-19 cm). Where a walkway is wide enough
  to read past the kerb's smear (1.5 m in to 1 m short of its far side: 41 % of the kerb beside parking), IPR's mean
  over it less the kerb's plane there has a median of -0.013 m beside a bay the step calls a kerb and -0.005 beside a
  road (p10 -0.083 and -0.088, p90 +0.079 and +0.074): the plane fits as well beside a bay as beside a road. Beside a
  bay the step calls flush it is -0.156 (95 % under -0.07). The step misses a flush bay on the low side of a sloping
  walk: at line 17 (1171, 1913) the walk falls 2 % to the bay, the step reads 3-4 cm, and the walk stands 8-9 cm over
  IPR across its width (the fit reads -0.08). Such bays are about 2 % of the kerb beside parking (the fit under -0.07
  at 17 % beside bays the step calls kerbs, 15 % beside roads); calling every walkway under -0.07 flush would take
  15 % of the real kerbs with them. A walkway beside a bay can now be a wall's top (`wall_tops`): by the car park sunk
  6 m at line 37 (5568, -221) it keeps its level to the edge, where the fill to IPR had sunk it 3 m down the wall.
- **A wall the survey has only as a strip** (#770, measured 2026-11-20). The tram's cutting north of Ohrada (line 37
  (3400, 1)) runs between two upright concrete walls of 4.7 and 5.8 m with a ledge at each foot (the maintainer's photos
  from the footbridge). The survey has no `Zeď` line, no wall area and Geoportál no wall there: only a
  paved strip in plan for each, inside paved ground on the lidar. The west wall's top is area 1847 (0.32 m across,
  with heights); the east wall area 1818 (0.53 m across, on the lidar's ground: its outline's heights are neither the
  foot's nor the top's). The raster spreads each wall over 2.5 m, and the ground was a bank. A paved strip up to 1 m
  across is a wall line (`wall_lines.strip_lines`) where the survey has no wall line within 2 m: one with heights by
  its outline (the strip keeps its own level, the ground outside it is held at the raster's level 2.5-4 m off), one
  on the lidar by its low side's edge alone. Such stretches hold the lidar's ground and the terrain, not a street,
  which has its own surface up to the strip. The five lines have 503-1,505 strips with heights and 3-18 on the lidar;
  they make 280-1,014 stretches a line (2.2-7.4 km, the step 1.1-1.4 m at the median, most under 5 m long: parapets,
  edgings, low walls) and the lines' stretches go from 326-610 to 628-1,622. Three things came with it:
  - the weld let a lidar corner on the wall's line, held at the foot, take the strip's top wherever the area's own
    outline there was near the top (one area runs behind the wall's top and along its foot): a spike on the ledge
    every 2 m. A lidar corner a wall holds keeps the wall's level where that is over 0.5 m off the edge it yielded
    to, whatever that edge's rank (`ground_mesh.weld`);
  - past a strip's corner the wedge outside it is outside the strip, whichever side of the last segment's line the
    triangle's centre lies on (`out` of a strip's stretches, `ground_mesh.hold_at_walls`);
  - tried and not taken: wall lines traced along the raster's own faces inside paved lidar ground (a rise of 1.5 m in
    a metre, marching squares): 2.6 km on line 9 in 679 stretches, 532 of them under 5 m, and no place needs them.
  On the place the steep faces that are no wall fall from 220.7 to 41.4 m² and its three sections, which the written
  file fails (3.25, 1.82 and 8.84 m sloping), hold (0.5, 0.78, 0.0).
- **A slot between two wall lines ends with them** (#770, measured 2026-11-20). The survey has many a wall as two
  `Zeď` lines half a metre apart, and `wall_lines._side` gives the strip between them the lower line's surveyed
  height. Between a terrace's foot line and top line that is the lower ground's level. Between a stairwell's two
  walls it lies under the ground on both sides: by the house at line 23 (-2329.4, 571.3) one line is surveyed at
  271.18 m and the other at 272.93 m, the ground at 272.6 m on IPR either side. `ground_mesh.hold_at_walls` held
  every corner within 1.5 m on the strip's side at its level, also past the lines' end: the footpath and the lawn
  passing the end lay in a trench 1.3 m deep, a step of 0.96 m inside one sidewalk in the `surfaces` check. A
  stretch's side that is such a slot (the strip's level 0.7 m or more under the stretch's other side and under IPR
  past the next line) is marked (`sl`, `sr`; 100 of line 23's 618 stretches) and holds nothing past the stretch's
  end, unless another stretch runs on from that end (a wall cut at a turn). Whether a corner is past the end is asked
  of its nearest segment of that stretch: 1 m beyond the end it is still within 1.5 m of the stretch's second
  segment, which has no end to be past. Tried first for every strip between two lines (479 of the 618): it moved
  corners by up to 4 m at the ends of Chotkova's terrace walls and Ohrada's, the places' steep faces up, and put
  teeth of 0.7-0.9 m into the low wall under the park by Krejcárek at a joint of two stretches. (A free end has the
  same gap: a corner up to about 1 m past it is held by the second segment. Left as it is: no place shows it.)
- **A road sunk between walls** (#779, measured 2026-11-20). A garage ramp is a road area in the survey, its outline
  surveyed at the top of its walls, and a wall area stands on some of its sides only: on Na Vápence by the Žižkov
  depot (line 37 (3871, -24), road 22: 259.7 m at the street, 257.8 m at the door) the walls over the door and on
  the east side are area 1419 (0.26 m across, its top alone), the side along the sidewalk has none. Two rules read
  such a road as any other:
  - the sidewalks' surface is tied at a kerb edge to the road 0.5 m beyond plus a kerb (`street_profile.sidewalks`):
    here the ramp, and the walkway's last 1.25 m fell 2.2 m. A kerb edge whose own surveyed height stands 0.3 m or
    more over a kerb on that road, along an edge that stands 0.7 m over it somewhere, is a wall's top and is held at
    its own height as a survey wall's edge is (`wall_tops`), where that height is the walkway's: within 0.5 m of IPR
    1.5 m in. A sidewalk's outline along a parapet on its kerb carries the parapet's top (by the Modřany viaduct,
    line 17 (-2396, -9241): 199.24 m over a walkway at 198.1 m), and without that check 242-1,343 m of kerb a line
    counted; with it 25-256 m (4-35 edges a line, of 47-145 km of kerb). The mirror case (#770): a sidewalk at the
    foot of a road's wall has its kerb edge surveyed at the wall's top (line 22 (1897.5, -2212): the walkway at
    221.2 m, the road at 223.8 m), so the edge is a wall's either way, held at IPR's level 1.5 m in where the
    sidewalk reaches that far. A walkway on a quay wall's top has the drop within those 1.5 m (Rašínovo nábřeží,
    line 17 (-761.2, -1704.8): edge 191.90 m, road 191.87 m, IPR 191.99 m 1 m in and 190.17 m 1.5 m in): read at
    1.5 m alone, its edge was held 1.6 m under the road, 57 such kerb sites in the surfaces check of ground batch B
    against 18 at a wall's foot. The edge's own height is the walkway's also where it is a plain kerb's (within 0.3 m of the
    road plus a kerb) and IPR 0.5, 0.75 or 1 m in comes within 0.3 m of it (`KERB_NEAR`): wall edges 1,215 to 875 m (line 9), 1,519 to 1,040 (17), 624 to 515 (22), 352
    to 280 (23), 386 to 309 (37), the ones lost with their own height -0.16 to +0.23 m off the road (10th-90th
    percentile), plain kerbs;
  - the road's surface follows IPR, whose raster spreads a wall's face over 1-1.5 m: the ramp rose 0.76 m in its last
    metre before the door's wall and the road behind the wall fell 1.6 m towards it. A road's corner within 1.5 m of
    a survey wall area up to 2.5 m across (`WALL_WIDE`, since #653; up to 1 m in #779: 101-231 a line, 7.5-22 km of
    outline), or of a kerb edge that is a wall's
    top, takes the road's own surface 1.5 m out, carried on at its grade there (`ground_mesh.off_the_smear`), unless
    that surface lies 1 m or more off IPR there (under a deck the street surface has the deck's level). The
    raster is not asked whether it steps across the wall: read 2.5 m past a wall's end beside another wall it showed
    no step. In a corner of two walls the point out from one lies in the other's smear and is moved clear of both; at
    a wall's end the short edge across it points through the wall, and the edge taken is the nearest whose point out
    the corner's triangle sees.
  The place's three sections fail on the written file (1.57 m sloping at the sidewalk's edge, the ramp 0.67 m off
  its line, 2.75 m sloping at the door's wall) and hold on the build (0.0, 0.14, 0.0). Seen there and not fixed: the
  generated road east of the ramp lies up to 0.56 m over IPR (#780).
- **A street over a pedestrian underpass** (#783, measured 2026-11-20). IPR's raster is bare earth with the bridges
  taken out, and it takes out the cover of an underpass too: where a street crosses one at grade it shows the
  passage's floor in a slot as long as the passage and 1-2.5 m wider. The survey has the street's areas at level 0
  right across, their outlines at the street's level, and (not always) the passage as areas at level -1. South of
  Čechova čtvrť (line 17 s 3084, (-1453, -9105)) the outlines stand at 214.7-215.4 m and the raster has 211.2 m:
  the verges on the lidar fell 3.6 m, the generated roads up to 1.8 m, a trench across the street that the layered
  ground of `alpha-4` did not have. `tools/covers.py` finds such slots and gives the level-0 areas' own outline
  surface there; the ground build and the street surface read IPR through it (`Covers.over`, `CoveredIpr`). What
  makes a slot a cover:
  - it lies over a passage (half of it or more): a survey area at level -1, or an OSM way in a tunnel of layer -1
    or above from the local extract (not a building's passage, not the metro). The survey's areas alone find 12
    of the five lines' 30 covers (line 17: 7 of 12, 720 of 1,039 m2). A slot that only touches the passage's end
    is the open ramp or the stairs down to it, which the survey outlines at their rim (Nádraží Braník, line 17
    (-2034, -6277)); where such a ramp joins a slot, the cover ends 2.5 m from the passage.
    Without that key 55 more spots on line 17 qualify, mostly sidewalks whose outline carries a wall's top, and the
    garage ramp of #779;
  - a level-0 area's outline triangle stands 2 m or more over the raster there (a walkway's clearance and slab). A
    triangle steeper than 15 % that rises over 1 m joins the cover with the floor (a stair well drawn as one area
    with the sidewalk above) and is no surface; stairs and walls are not covers;
  - it closes within 15 m of the passage. Nádraží Holešovice (line 17 (1512, 1330)) stands on a structure 55 m
    across that the raster leaves out whole: its two underpasses' covers alone stood as blocks 7 m high in it.
  Covers per line (the raster cut out under them): 9: 6 (123 m2), 17: 12 (1,039 m2), 22: 6 (494 m2), 23: 2
  (278 m2), 37: 4 (97 m2); `python -P -E tools/covers.py LINE` lists them. Looked at on plans, all 30 (24 places,
  six of them on two lines): 10 are slots across a street (line 17's six hold 970 m2, lines 22 and 37 two each),
  the rest strips of 4-50 m2 where the raster smears a wall's or a well's face into the street above it, and four
  wells of an underground entrance that the survey has no stairs for (the largest by lines 9 and 22, (-309,
  -1236), 43 m2: level with the sidewalk now, a pit 6 m deep before). Not covered: a
  street the survey has at level 1 (#1638), and the ramps and stairs' wells beside a passage (#786, #447).
- **A level-1 street over a passage** (#824, #1638). Where the passage is at grade with the streets it leads to, the
  survey has the street over it at level 1 and the passage at level 0, their outlines one point for point: Národní
  divadlo's bridgehead (line 9 (-625, -585), road 24 and sidewalks 151-156 at 193.2 m) over Divadelní's underpass
  (OSM's tunnel, maxheight 4.4; its roads 18, 16, 17 at 187.6-188 m). The ground is the passage's floor, and the street
  over it is the survey's deck (`tools/tile_decks.py`). From ground batch E (2026-11-27) until #1638 such a street was a
  cover too, a stop-gap for want of that deck: the passage's own areas were raised to the street's level and kept
  their class, and the decks' layer left out the street the ground "held". So a lower road and its sidewalks lay across
  the street, the track or the railway over them, and the passage was closed. `tools/bench/street_over_decks.py`
  counts it: a tile's deck hidden within 0.6 m under the ground of another street that is 1.5 m or more over the lidar and whose own
  outline is not at that height. Data 2026-12-28a: 1,852 m2, 1,795 of them at 12 passages, the most
  at Nádraží Modřany (line 17 (-2540, -9066), U Kina's road, whose floor is 191.5 m, drawn at the tram's 197 m, 392 m2);
  Národní divadlo 93 m2.
  - **A street that ends at the passage's wall.** The survey's deck reaches past the passage's walls, and the street
    beside it ends under the deck, at the wall: Modřanská by Generála Šišky (line 17 (-2470, -8569)), 1.5 m in. Laid on the
    lidar as what is under a deck, that end drew the lane down 1.3 m before the deck. `ground_mesh.lands_inside` keeps
    it at its height: at a side of the deck within 3 m, where the same area goes on off the deck and the lidar there
    has its level, and the lowest of the area's own surveyed points round it is not nearer the lidar under the deck. Without the last it raised
    the road under Wilsonova by Hlavní nádraží, (1099.6, -323.1), from 198.4 to 202.5 m, and the one under Libeňský most,
    (3425.7, 1333.4), from 189.0 to 192.0 m: the embankment beside both bridges is at the deck's level. (Its points, not the height between
    them: at (1090, -324.5) the outline runs from the foot of the embankment's face, 197.8 m, to its top, 203.3 m. The price is Voctářova's bridge, (3617.9, 1309.0): one outline point of its east approach lies on the
    passage's floor, 183.7 m, and the approach has the pit at the deck's edge there that the data had before.)
  - **What stands in a passage.** The survey's points carry no level. The lamps on the outlines of Generála Šišky's and
    Nádraží Modřany's passages lie in the driving lanes over them on the orthophoto, where nothing stands: they are the
    passage's, and `tile_features.on_decks` leaves them on its floor. The manholes and valve caps between Divadelní
    and Národní may be either's.
  - **A walk that lies on the deck alone.** 2 m of footway join Národní's sidewalk to the steps down to Divadelní, all
    of it under the survey's deck: no station beside a deck gives its level, `tile_network.join_decks` takes it from the
    walk it meets.
  - **A corner on the deck's edge.** The street and the passage end on one line there, metres apart, and the street
    surface between their cells is halfway: by the stairs at line 37's east end, (9265.5, 958.1), the sidewalk of
    239.7 m ended at 237.2 m. `ground_mesh.off_the_edge` gives such a corner its street's surface 0.75 m out on its own
    side, where the two differ by 0.5 m or more, that is nearer the survey's own height and that the lidar, or the
    survey within 0.5 m, has there too: by those stairs the lidar's well lies over the sidewalk. (Before Divadelní's
    passage, (-625, -601), the lidar has 193.2 m over a road the survey has at 187.9 m: a hump in the road, as before.)
    Inside the deck's edge the passage's floor is halfway too: a lip of 193.0 m across U Kina's road at (-2497, -9066),
    191.8 m in the survey and the lidar. `ground_mesh.off_the_deck` lays such a corner on the lidar from 0.5 m on where
    the survey's height is nearer the lidar; without the survey's word it takes 2 m. One of the survey's own points there
    is on the bridge's top, (-2495.6, -9064.9) at 196.6 m, which two other areas have at 191.7-191.9 m
    (`ground_mesh.off_the_tops`).
  - **A street beside a passage runs down to its floor.** The street surface is one level a place, so its fill joins
    the street to the floor beside it over some 4 m, not only on the deck's edge: by Divadelní the sidewalk of 193.3 m
    lay at 191.0 m a metre and more away from the deck, Legerova, (517, -1151), a metre too low.
    `ground_mesh.off_the_floor` holds a street's corner within 4 m of a deck, of a triangle beside it, to the lower of
    the survey's own height and the lidar; the lidar 2.5 m out from the deck counts too where it has the survey's height
    within 0.3 m, there and a metre further, since its own cells at the edge are half the floor's. Neither source alone
    will do: by many decks the survey's outline takes the deck's top, 1-8 m over the street that is there, and before a
    passage the lidar can lie over a road surveyed on its floor. Both can be wrong, so nothing is raised where the lidar
    a step on, 1-3 m out from the deck or 1-2 m into the triangle, is nearer the height it has: Divadelní's lane at a
    wall's foot, (-624, -646), at 189.1 m, has 190.9 m by its outline and 192.9 m in the wall's cells, and the far kerb
    of the low walk across the underpass's mouth by line 17, (-2490, -7875), has the street behind it in both. (Into the
    triangle back towards the deck the lidar is asked only 2 m or more off it: nearer, its cells can be the floor's.)
    What stops one triangle at a corner stops all that meet there, a road's and its sidewalk's a kerb apart too, and one
    across the deck's edge goes with the corner outside it, or the street would tear: decided one by one, 227 corners
    by the decks tore anew, 56 now, on the deck's edge or at a step the survey has. Only areas the survey has more
    than 0.3 m apart there decide for themselves: a step.
    Under a deck both are wrong too: by the railway's edge at Hlavní nádraží, (1291, -226), the walk's outline and the
    raster run up its wall. `street_over_decks.py --beside` counts what lies 0.4 m or more under both, and the humps,
    what lies that much over the lidar 1, 2 and 3 m further out: 626 m2 at 113 places and 4,331 m2 before the rule,
    424 at 108 and 4,333 with it (2026-12-31).
  - Left for #449: a level-0 street over a passage beside the deck, which no survey deck carries (Modřany's 3 m between
    the tram's and the road's deck (-2521, -9065), the end of Generála Šišky's east mouth (-2462, -8568)), stays closed.
- **A street corner at a wall, against its own street** (#653, measured 2026-11-27 on batch E's ground). A wall's
  outline carries its top along the foot too, and so does a street's outline where it runs along the top's line
  (Hořejší nábřeží, line 9 (-1029, -533): the street at the foot, 187.5 m; both outlines 193.8 m), so a street
  corner judged against the outline's height counted wrongly where it lay at the foot. `tools/bench/street_at_walls.py`
  judges each against its own street 0.5 m in and its own outline's height: off both by over 0.3 m on line 9 121,
  17 345, 22 107, 23 101, 37 32 of 4,940-16,406 corners on such outlines. Krejcárek's ramp (the issue's case) has
  none. The count cannot see a step a street's own outline heights make between its corners (it takes a corner at
  its own outline's height as right), so a rule is judged on places' sections, not on it alone. What was off:
  - *A deck's edge took a stair well's rim*: #824's 1.5 m round any level-1 area reached round a cover over a
    passage and put the rim of the stairs' well beside it on the raster's well, line 37 (9264.8, 957.8), 3.4 m down;
    a corner on a level-0 stairs' outline is under no edge, the stairs' rules hold it (`ground_mesh.under_decks`).
    Place `stairs-well-beside-a-cover`: the largest step along the rim 2.33 → 0.31 m. The edge stays round every
    other level-1 area: kept to a survey `deck`'s alone, the portals of passages under covers stood 2.4-3.7 m over
    their floors (Národní divadlo, line 9 (-623.0, -570.9), 190.9 m over 188.25; U Kina, line 17 (-2510, -9057)),
    where the street surface runs smoothly from the cover down to the floor. Of the walls and structures rules' 25
    places 22 are the same as main's build; at Letná (276.8, 796.0) and above Mánes's bridgehead (-567.5, -49.7) a
    stairs' foot no longer drops into the raster 1.9-5 m under the stairs.
  - *A road at the foot of a wall over 1 m across*: of the count's road corners over their road, 144 stood at walls
    1-2.5 m across (90 on line 17, 27 on each of 22 and 23) and 2 at walls up to 1 m, the only ones `off_the_smear` read;
    the raster smears a wall's face whatever its thickness. It reads every wall up to `WALL_WIDE` now. Along wall
    1997 under Vyšehrad's rock, line 17 (-594.7, -2879.0), 67 → 0 corners off (place `road-at-a-walls-foot`: off the
    chord square to the foot 1.09 → 0.01 m, steep faces 8.7 → 0 m²); along wall 857, line 23 (-2197.4, 767.0), 26 → 0,
    the road level at 251.7 m to the foot where it had risen 3.1 m in 0.5 m. Of the walls and structures rules'
    places 22 of 25 are the same; at lattice-cell, wall-end-in-a-path and vysehrad-tunnel-mouths only road corners
    at such walls moved (up to 3.35 m); the locality set is 8 of 8 the same.
  - Tried and not taken: a corner on a wall's or stairs' outline at its own area's outline height where its street
    2 m in (past the smear) agrees within 0.3 m (`own_side` reads 0.75 m out, inside a tall wall's smear). The count
    fell (line 22 (-2197, 767) 20 → 0, line 17 (-1666, -9080) 13 → 0), but the sections along those two roads grew
    worse (largest step 0.87 → 1.57 m, 0.69 → 1.14 m) and points moved at 26 of the walls and structures rules' 27
    places, up to 6 m: a street's outline along a wall mixes the foot's heights and the top's.
  - Left: a sidewalk the survey draws down a quay wall's face as a sliver, its edge sloping from the top to the foot
    (Palackého most, line 17 (-725.3, -1255.0), sidewalk 843 from 194.84 to 188.48 m over 4.8 m): its corners take
    the smeared street surface, a ledge 0.2 m wide at 190.7 m between two steps (12 corners of the count in strips
    under 0.5 m wide, 4 places); a sidewalk at the foot of a wall over 1 m across: `own_side` reads its surface
    0.75 m out, still in the smear (Vyšehrad, line 17 (-576.1, -2318.0), wall 1097: 219.44 → 218.51 m, the ground
    217.70 m 0.5 m in; 129 corners on line 17); a wall's end whose edge climbs from the foot to the top in 0.5 m,
    the street past it sharing an outline with the one on the top (Smíchov, line 9 (-1035.2, -459.0), wall 325, up
    to 6 m); stair wells to underpasses (line 37 (9260, 966)) and the sidewalk round them (line 9 (-1035, -455)).
  - *A road beside a stair well* (2026-11-28): of the count's 271 corners off at stairs on batch E's ground, 37 were
    road or tram corners (lines 9, 17, 37) and 234 sidewalk corners. IPR's raster smears a well over the road's last
    1.5 m as it smears a wall's face. `off_the_smear` reads a stairs outline's edges where IPR 0.5 m inside lies 0.7 m
    or more under IPR 1.5 m outside (`stairs_edges`: 512-2,482 m a line, 9-18 % of the stairs' outlines), and leaves a
    corner whose road out there is steeper than `ROAD_GRADE` (`steep=False`). Built by the branch's tools: stairs 7778,
    line 17 (-1665.6, -9080.4), 13 → 4 road corners off (worst 1.67 → 1.46 m; place `road-at-a-stair-well`: off the
    chord square to the rim 1.6 → 0.04 m); stairs 5763, line 9 (-3699, -1334), 10 → 2 (0.62 → 0.56 m). Tram corners
    on such a rim keep the tram's level: under the Modřany viaduct, line 17 (-2524.7, -9048.3), 196.05 → 196.53 m (IPR
    196.42 m on the tram); over the passage at line 37 (9285, 917), whose bridge the ground model leaves out, 235.67 →
    238.6 m. Every edge of the stairs read, roads on slopes beside flights moved wrongly: a corner at a flight's foot,
    line 9 (-2813.07, -1401.87), 222.47 m where IPR reads 222.95 m (place `stairs-beside-a-building` failed); a parking
    area on a bank, line 22 (1857.9, -2311.0), 1.86 m. The 32 places of the walls, stairs and structures rules' sections
    are as before, the locality set 8 of 8 the same.
  - Left at stairs: the sidewalks' corners. The street surface holds them (`street_profile.sidewalks`), and a sidewalk
    round a well whose outline carries the steps' heights wedges down to them (the review's stairs cards). Reading
    their surface past the smear too (`off_the_smear` after `own_side`) moved them both ways: line 22 (-1350, 83)
    15 → 19 corners off, line 37's well worst 1.5 → 3.2 m.
  - *The street surface's hold at a wall* (`tools/sidewalk_walls_review.py`, 2026-11-28): of the sidewalk edges on
    walls, stairs and strips that are a wall's face, where the sidewalk runs 2 m in, those whose own height and the
    wall's top and foot near them all lie over 1 m off IPR 1.5 m in: line 9 616 of 6,602 m, 17 1,668 of 13,542, 22 660
    of 6,909, 23 382 of 4,724, 37 172 of 3,332. 1.8 km lie all over IPR, 0.8 km all under it, 16 m with IPR between
    the foot and the top. The longest is Rašínovo nábřeží's quay, lines 9 and 17 (-761.3, -1655.5), wall 2104: 222 m
    at 192.9 m over IPR's 188.0 m. At Vyšehrad (wall 1097, 102 m at 220.9 m over 214.4 m) the lidar is right: a path
    runs at the wall's foot and a walkway on its top (maintainer, #899). Which is right elsewhere waits for the review
    (`reports/review/sidewalk-walls-N.json`, 15 stretches by kind), before a rule overrules the survey there.
  - *The review's answers* (data/truth.json `sidewalkWallsReview`, read against IPR's orthophoto and a profile across
    each wall, 2026-11-28): at 12 of the 15 the walkway runs level to an upright wall, at the foot or on the top, or a
    ramp or stairs go down between walls to an underpass, and IPR clear of the wall's smear is that walkway. Under a
    building's concrete slab on line 9 (-8590.7, -1268.9) the survey is right and IPR reads 1.4 m over it. The review's
    pins carry the right heights, but review mode draws them on the built ground, the wedge being asked about.
  - *The walkway's own level at a wall* (`street_profile.walkway_level`): going in from the wall, the first IPR reading
    whose half metre on lies within 0.1 m; where every survey height at the edge lies 1 m or more off it, the walkway
    lies at it from the wall to where it was read. Only on a sidewalk whose outline away from walls lies on IPR (its
    median within 0.3 m) and not under IPR's LOD2 building (`TrustedWalks`). Built on places with their street
    squares (`ground_place.py --streets`), the cards' sections: the quay 0.72 → 0.01 m off its chord, a walkway on a
    quay wall's top 0.17 → 0.00, the sidewalk under a track wall 0.30 → 0.07, a garden footpath at a wall 0.60 → 0.02,
    a ramp's floor 4.8 m over IPR → on it; the walkway under the slab as before. The walls, stairs and structures
    rules' places, their street squares built: every section as before, steep faces at sidewalk-on-a-quay-wall 52.7 →
    2.9 m². What it was not: at 0.5 m instead of 1 m an edge along Braník's upper ramp, 0.4-0.8 m off the survey,
    switched between the two and stepped 0.7 m; the two ends of the half metre alone matched across the bottom of a
    V by line 37's stair well (a 2 m step along its rim); held at the edge alone, a footpath under a 5.6 m wall dipped
    0.3 m into the smear 1.5-2 m in; OSM's footprint stops 1.2 m short of the slab; a sidewalk's outline points near
    the reading did not tell the slab from a ramp, whose outline carries the top's level 0.6-1 m off IPR.
  - *Stairs at one level* (`tools/stairs_levels_review.py`, batch G's ground, 2026-11-29): four of the review's cards
    the maintainer answered unsure (ramps and stairs down to underpasses) are stairs whose own outline carries the level
    of what they meet, at the flight's top or its foot, while IPR inside them falls as one plane: by the ramp at line 17
    (-407, -9170), stairs 7675 at 280.5-280.7 m on 58 of its 60 points over a flight 280.7 → 276.9 m, drawn flat and
    ending in a 3 m drop. `StairsHeights` keeps a point on the stairs' own boundary (the raster does not see a narrow
    flight, maintainer, 2026-11-23). Of the level-0 stairs off IPR (a fifth of their inside 1 m or more off): line 9
    155 of 652 areas, 17 96 of 525, 22 118 of 675, 23 28 of 222, 37 35 of 282; flights at one level (80 % of the
    outline within 0.5 m of its median, IPR a plane falling 1.5 m or more within 0.35 m), the lines merged, 39 under
    2 m across (359 m²) and 33 wider (879 m²). The review's 13 answers (`stairsLevelsReview`, 2026-11-29): 10 as IPR
    has them, 4 of them 1-1.5 m across, 3 unsure (private grounds), none at the survey's level. `level_flight` takes
    IPR's flight there; one 6 m long and 2 m across or more down IPR's profile with its landings (stairs 7675: two
    flights and a landing at 278.8 m, which a plane cut by 0.3 m). The 1 m raster shows a landing 1.5 m long as some
    2.5 m at a sixth of the flight's grade, and line 9's stairs 5615 (#447's reversed ramp) has two such stretches.
    Built on the places: the five cards' flights 5.5-19.8 m off IPR → nowhere, 111 of 112 sections, locality 8 of 8.
  - *The survey's steps* (2026-11-30; the maintainer found them on IPR's Atlas): the survey's layer
    `Vnitřní_členění_budov_a_staveb` (the internal division of buildings and structures, in the same ZPS KR package)
    holds a stairs' step edges, each a line across the flight, surveyed in plan (position class 3) but with no step
    height (height class 5: line 9's stairs 5615 climb 6 m, its step lines 241.4-242.3 m). Their spacing shows the
    flights and the landings: 5615 has 8, 8 and 16 steps with two landings of 1.9 m; the underpasses at Sídliště
    Modřany and Modřanská rokle (line 17) have two flights and a landing of 1.1-2.25 m on each stairs. The layer holds
    the buildings' inner lines too (18,000 near line 9's stairs); inside a level-0 stairs area, 3 or more step lines
    across it: line 9 318 of 940 stairs (67 with a landing), 17 282 of 757 (64), 22 372 of 1,016 (72), 23 126 of 283
    (34), 37 187 of 444 (25). `zps_source.py` keeps those inside the stairs; `StairsHeights.stepped` builds the flight
    on them, its ends' heights the flight's it had (IPR's where the outline lies at one level, or where it has no
    flight and IPR falls along the steps; else the outline's). Covered stairs 7666 by Modřanská rokle: IPR reads the
    cover, level at 263-264 m, over 30 steps falling 3.3 m in the survey.
    The even rise on the lines is no flight everywhere: some areas hold flights in several directions (line 9's 5701,
    13 m of rise), some lines are no steps, some edges are drawn twice 0.02-0.04 m apart (Dobeška's 1962, line 17),
    and a flight's lines can cover part of it (1962's lower 13 m has none). Of 978 areas with step lines on the five
    lines, IPR sees 794 uncovered: the profile lay within 0.5 m of IPR (90th percentile) on 525, over 1 m off on 136;
    where the stairs had a plane before, it was nearer IPR on 18 of 369 and farther on 51. So a stepped flight is kept
    only where it holds against a height it was not made from (`steps_hold`): IPR within 0.5 m where IPR sees the
    stairs, the outline's points within 0.5 m where IPR reads a cover (its median 1 m or more over the flight) or sees
    nothing (139 of 184). Kept: 664, every place's stairs among them. Two lines within 0.1 m are one edge, and past
    the step lines the flight goes on as before. In the mesh a stepped flight has lines across it where its grade
    changes (`profile_lines`: the faces spanned 5615's landings, 0.55 and 0.38 m of rise across them), and its corners
    are welded apart from the ground beside where that lies 0.15 m or more off (`flight_apart`, a group of its own:
    7676's foot took the paved strips' 280.1 m, 3 m over its 277.2 m).
- **A paved strip is a wall for the sidewalk beside it** (#786, measured 2026-11-21). The survey has many a
  retaining wall and parapet as a paved area 0.2-0.5 m across and nothing else: no wall area, no `Zeď` line. What
  kept a sidewalk off IPR's smear at a wall (#653: the cells along a wall held at its level, a street corner on its
  outline snapped to it) knew the wall and stairs areas alone. Sidewalk edges on walls and stairs / on strips that
  are a wall's face in plan (`ground_mesh.wall_like`) / on strips the ground steps across by 0.7 m or more: line 9:
  6,086 / 1,750 / 720 m; 17: 10,885 / 5,838 / 1,124 m; 22: 6,822 / 1,191 / 543 m; 23: 4,856 / 705 / 294 m; 37:
  3,271 / 650 / 93 m. Platforms with 5 m or more of such an edge on their side: 1 of 97 (line 9), 12 of 88 (17:
  Belárie, Přístaviště, Nádraží Braník, Pobřežní cesta, Sídliště Modřany, Modřanská rokle, Modřanská škola, Černý
  kůň), 1 of 88 (22), 1 of 47 (23), 2 of 42 (37): the Modřany line runs on walls. Five things went wrong at them,
  each with its rule:
  - *The strip is a wall's face* (its foot's line one side, its top's the other: Nádraží Braník, line 17 (-2040,
    -6262), `paved` 2605, 0.18 m across, 197.43 and 194.84 m). The platform on its top lay on the raster's smear,
    196.35 m at its edge. Such a strip is a wall area for the sidewalks' surface and for the snap
    (`ground_mesh.wall_areas`).
  - *The strip's heights are neither side's ground* (Modřanská škola, line 17 (-2479.7, -8440), `paved` 7924:
    198.7 and 198.3 m between a platform at 199.6 m and a road at 196.4 m; the parapet of the ramp from the bus
    stop). `street_profile.strip_edges` takes a strip's side as a wall edge where the ground steps across the strip:
    the walkway's level against IPR 1.5 m past the strip's other side. The walkway's level is IPR 1.5 m in, or
    halfway across a walkway narrower than 3 m: the ramp north of that stop is 2.15 m wide between two strips, and
    the raster has it at its middle alone (197.5 to 199.9 m in 36 m), the track's 200 m and the road's 196.1 m a
    metre either side. Across such a walkway nothing pulls the surface to IPR. A walkway under 1.5 m across has no
    reading at all and stands a kerb over the road past it (the sidewalk 0.6 m wide between the parapet and the
    road). `wall_lines.stretches` is not used for it: it reads a side 2.5-4 m off, past the ramp, or between two
    wall lines takes one line's own height, the wall's top for the ramp. A run of such edges is cut where the
    strip's outline turns a corner, and a side under 2 m is none: a paved block 2.0 x 1.1 m at the foot of Rašínovo
    quay's wall (line 17 (-746.4, -1445.8), `paved` 1231), one run round it, held the lower quay at the mean of both
    its sides' levels, up to 2 m over the raster.
  - *The surface is read between cells* (`ground_mesh.Streets.at`, cells of 0.5 m), and across a strip thinner than
    a cell the sidewalk on the other side is among them: the platform's corners on Braník's wall read 195.8-196.5 m
    for 197.4 m, teeth. A sidewalk's corner within 0.75 m of a wall's outline reads the surface 0.75 m out on its
    triangle's side (`ground_mesh.own_side`).
  - *Samples every 0.25 m step over a strip 0.2 m across.* The kerb's walkway plane ran from the roadside sidewalk
    over the parapet onto the ramp, and the kerb-wall rule (#779) took IPR 1.5 m in from that sidewalk's kerb, the
    platform's 199.7 m, for its walkway and held the kerb 3.2 m over the road. Both now ask whether the sidewalk
    runs unbroken that far (`street_profile.runs_in`), and a plane cut at a break fills only cells before it.
  - *A strip's own surface, triangulated* (0.2 m across, 194 m long, 15 points a side), gave corners on one side the
    other side's height by turns: a paved area up to 1 m across takes its heights between its two sides
    (`across_outline`). Where its sides' outlines have few points it stands tilted across instead: the coping of
    Ohrada's cutting wall (line 37, `paved` 1847: 0.32 m across, 92 m long, 8 points) by up to 0.3 m for 25 m.
  Three places (`branik-platform-ramps`, `modranska-skola-ramp`, `cerny-kun-platform-wall`): 9 sections fail on the
  written file of 2026-11-20 and hold on the build; steep faces 105.7 to 50.5 m2, 137.1 to 62.1 m2, 153.8 to
  109.4 m2. Not done: Černý kůň's ramps are level-1 areas (the footbridge's), not the ground (#449); a ramp of two
  flights side by side in one area (Braník's lower flights) is one surface between its walls; the platforms stand
  where the kerb rule puts them (#776).
- **A stop's platform is a plane at the top of its corners** (#776, measured 2026-11-20). The survey has a platform
  as a sidewalk, and its street surface runs from one kerb's top to the other's and follows the raster between: at
  Krejcárek (line 37 s 2904-2974) +0.01 to +0.41 m over the rail top 0.6 m behind the edge. `platform_planes` lays
  the corners in a platform's band on one plane over the rail top (one height, one crossfall up to 2 %). Fitted to
  the corners' middle, the plane lay under the kerb tops wherever the road climbs against the rails along the stop
  or the platform tilts more than 2 %: Motol's platform B (line 9 s 25524-25592, an island 2.9 m across between the track and Plzeňská)
  came down 0.08 m at the road, flush with it, and ground batch B's surfaces check counted new flat kerbs at 23 /
  21 / 13 / 5 / 12 platforms (lines 9, 17, 22, 23, 37; on line 9, 176 of its 180 more flat kerb sites). On the street surface's 0.5 m cells, the kerb cells under
  5 cm in the platforms' bands:

  | line | before any plane | plane at the middle | at the 75th percentile | at the 90th | anchored at the high side |
  |---|---|---|---|---|---|
  | 9 | 287 | 1,151 | 501 | 226 | 589 |
  | 17 | 177 | 1,218 | 432 | 171 | 1,071 |
  | 22 | 201 | 680 | 226 | 31 | 529 |
  | 23 | 64 | 157 | 43 | 14 | 40 |
  | 37 | 73 | 599 | 212 | 63 | 324 |

  The plane lies at the 90th percentile of the corners it fits (`PLATFORM_TOP`); the platforms' edges stand a
  median 0.11 m over the rail top (0.10 m at the middle; Krejcárek's 0.34 for 0.30). A bed laid flush with the
  platform's sidewalk (`pits`) follows the plane: the grassy patch behind Krejcárek's shelter stayed 5 cm under it.
  No fact gives a platform's height over the rail top yet.

  Where the survey has the platform as an area of its own (class `platform`: 14 / 14 / 28 / 12 / 4 of the lines'
  platforms, their back edge a median 4.1-5.1 m from the axis, up to 6.3 m) it is drawn by its outline alone, and
  the band of 4 m left its back edge at the survey's few points. In ground batch B, 0.5 m inside the back edge, 10 /
  3 / 15 / 10 / 2 of them strayed over 5 cm from a straight line along the track and 7 / 1 / 5 / 2 / 2 over 10 cm
  (at their edge 0.7 m behind the rails: 2 / 0 / 3 / 1 / 2 over 5 cm); Hlušičkova's two (line 9, 68 m, 12 and 14
  outline points) by 0.30 and 0.43 m, the kerb to Plzeňská from 0.16 m over the road to 0.05 m under it. In such an area
  the plane holds right across (`PLATFORM_WIDE`), and corners fitted at one distance from the axis tell no
  crossfall (`PLATFORM_SPREAD`): IPR has Hlušičkova's level across, +0.21 and +0.22 m over the rail top 0.7 and 2 m
  behind the edge. The sidewalk islands (43-49 platforms on lines 9, 17, 22 whose sidewalk ends within 6.5 m of
  the axis) stray at the back at 13 / 21 / 12 / 4 / 4 over 5 cm; on line 17 most of those stand on the Modřany
  line's walls (#786). They keep the band.
- **How fine the ground is** (measured on line 23's written file, 2026-11-19). The terrain outside the survey's areas
  is the city mesh: IPR's 1 m raster thinned to triangles that keep it within 10 cm up to 120 m from a track
  (`city_terrain.py`; 80 % of the line's box, a triangle's edge 2.5 m at the median). Inside a survey area nothing of
  that mesh is left: the area's outline (the survey's points, a few metres apart) and lattice lines every 5 m make its
  faces, and each corner reads a surface there: the street surface on roads, tram areas and sidewalks (0.5 m cells,
  `street_profile.py`), the city mesh under green and yards on the lidar, the outline's own heights elsewhere. So
  between a street's kerbs and inside a lawn the ground is a 5 m grid of readings, each right to centimetres, with
  straight triangles between them: a step the survey has no area for crossed a cell as one slope (the quay, Chotkova's
  terraces). Since #697 a cell whose surface leaves its plane by over 0.5 m is cut to 1 m, and a surveyed wall line is
  an edge of the faces with a height on either side. Built whole (2026-11-19, 610c3e7, without writing), that costs
  4.2-7.8 % more triangles a line (18.25 M -> 19.28 M on the five) and the ground lies a little nearer the raster:
  within 10 m of a track its mean distance 3.98-5.66 -> 3.94-5.33 cm, the p99 27.9-54.9 -> 27.0-41.4 cm. At the
  places picked for their walls the cost is 2-28 %.
- **What a tile's ground reads** (#812, measured 2026-11-22). A tile's ground is built from the tile and its ring of
  tiles (`ground_place.py --rings` builds it with one ring and with two and compares the middle tile). On main
  lattice-cell's middle tile had 220 triangles in one build only, modrany-viaduct-ramps' 10. What read past the ring,
  or took what the box held into account:
  - The water levels (`ground_partition.WaterLevels`): the sight raster started at the box's corner, the banks were
    sampled evenly from wherever each ring starts, and banks up to 1,000 m off were read. Now the raster is on the
    S-JTSK grid, the banks are sampled where they cross a 10 m grid, and no bank is read farther than a tile's side.
    A sight line's cells are counted from the point's S-JTSK coordinates: from the local point less the raster's
    origin, the float noise of a line along a cell's edge went by the box (rasinovo-quay's pool: 10 banks seen or 9,
    186.28 or 186.00 m). The raster's cells were drawn as polygons, an outer ring's fill taking its boundary's cells and
    a hole's fill taking them back. Císařská louka, an island 1.5 km long, was a hole in the Vltava with two rings of
    tiles round vysehrad-wall-over-the-ramp and a bay cut open by the raster's extent with one: its bank's cells went
    wet or dry, a point by it saw 91 banks or 67, and its level was 187.31 or 187.65 m. A cell is wet by its centre in
    the water now (`wet_cells`). OSM's water and weirs were looked up in lat/lon from the box's two corners, which
    leave out the frame's other corners (turned ~8°): a pond 174 m from one was in the next ring's build only. They
    are looked up round the corners and the edges' middles now (`Frame.bbox`).
  - Float noise of the box-wide overlays: the cover's union left needles 9 m long and 1e-13 m wide, and GEOS's buffer
    of the whole box's terrain (the thin strips by a plot) put a vertex 0.2 mm apart, 1 mm on the ground file's grid.
    The pieces go on the 1 mm grid before they are united; the strips are opened per tile with a 4 m margin. United on
    the grid, the cover is no more local: which pieces are united first goes by everything in the box, and with it
    whether a wedge a fraction of a mm wide between two pieces stays open, and whether a crossing's node stays as a
    vertex on an edge (modranska-skola-ramp: needles 1.9-7.8 m long and 0.2-0.3 mm wide cut from the terrain's
    triangles along a building in one box only; yard-at-a-sidewalk: a vertex on a building's edge). The terrain's cut
    unites its cover per world tile from the pieces near it, in an order by place, and a remain thinner than the grid
    is none.
  - Ties broken by an STRtree's order: its hits come in the order of its traversal, which every geometry in the
    tree moves, and `query_nearest(all_matches=False)` takes the first of the equally near. A sidewalk corner on
    the vertex two wall edges share read the surface on one side or the other, 230.21 or 230.37 m; a lidar corner
    0.343 m from two stretches laid over one wall in opposite directions 228.78 or 228.81 m. Ten picks settle a tie
    by place now (`tools/ties.py`), the wall rules first by meaning: of edges as near, the one whose line runs
    nearest the corner's triangle. Settled by place, two ties showed defects that main's tree order had happened to
    step round, settled in their rules by meaning:
    - At a turn `wall_lines` ends the piece before on the point beside the turn and starts the piece after on the
      turn's own reading, taken along the wall before it: by street-over-an-underpass a stairwell's floor 216.76 m
      for 210.50. A corner 0.77 m past both, as near each, took the piece after by its line, 216.20 m (main's tree
      order: 211.56). Of stretches as near, `hold_at_walls` takes one starting there last now, with the distances to
      1 µm (the float noise of a segment's end at t = 1 had chosen). Copying the point beside the turn onto the
      piece after's start (tried) took the low side round turns into ground 3-5 m higher (line 37 (3940.7, 812.1))
      and moved 1-6 m at seven places: the turn's readings want a rule of their own.
    - Past a wall's corner, `own_side` and `off_the_smear` read square to one of the two edges at the vertex. A
      sidewalk corner under Letná's wall read the sidewalk on the wall's top that way, 6.8 m up. They read from the
      vertex towards the corner now where the outline turns there (`out_of`, `turning`). Past a line's open end, at a
      straight run's vertex and for a corner on the outline the read stays square: from such an end towards the
      corner the point out ran along the line (notches of 1.8 m at yard-at-a-sidewalk, 0.7 m at belohorska-median),
      and towards its triangle a corner on the outline read beside it (teeth of 7 cm at modranska-skola-ramp).
  - A lowered kerb's corner stood its stretch's height over the road corner at its point taken first by the
    corners' order (`np.unique`'s first index), which the box sets: where two road areas meet at the point at another
    height, 225.809 or 225.826 m at sidewalk-under-a-road-wall (1890.79, -2067.04), and the platform's plane fitted
    over it moved the corners 1 mm on the grid. It takes the lowest road corner there (`lowest_at`).
  - `meet_raised` weighed the edge per corner: its 8 nearest were copies of one point (12 corners, 1 mm apart),
    which by the KD tree's order. It weighs points now.
  - GEOS keeps a geometry's grid (`set_precision`, `grid_size`), which its WKB does not carry, and an overlay with
    such an input snap-rounds to it. The thin strips, on the 1 mm grid, gave it to the plots they joined, and the union
    of the classes over the water bent a survey edge to a plot's vertex 0.4 mm off it in the box where its pairing
    took the plot first: line 22's river edge crossed that edge at (-928.0614, 105.3350) or 0.38 mm east. On the grid
    a chunk of terrain also opened by where its rings start, which float noise 300 m off chose: a needle 6 m long and
    0.5 mm wide along a plot's edge at stairs-beside-a-building in one box. The strips are opened in a normal form
    without the grid, and come out on it without one. Where a ring starts goes by the box too, and a union keeps
    that start as a node: a bed's edge cut back from the beds' outline (`bed_edges`) by a buffer with coarse caps at
    the node ended 0.25 mm apart at rasinovo-quay, where a small ring started at the corner 5 cm off the edge in the
    larger box. The lines it is cut back from are merged where only two meet (`cut_back`). And a vertex at exactly
    half a mm, as an intersection of the data's own mm can lie, went to the mm on either side by the sign of its
    float noise: hlavni-nadrazi's plot at x 1051.2025000000003 and stairs-not-there's at y 1242.4725000000017 held a
    vertex 1 mm off its neighbour in one box only. Everything goes on the grid through the µm now
    (`ground_partition.on_grid`). Not tile_faces' lines: there a segment passing a hot pixel's edge within a µm snapped
    through it or not by that rounding, and ohrada-cutting-walls had 23,748 triangles cut another than the written
    file's for 8,441.
  - A ray from a wall line to the next wall crossing two of its segments at one point took the first by the tree's
    order: under the Magistrála a wall's top and foot lines lie over each other, and the strip beside hlavni-nadrazi's
    wall read 198.57 m in one box and 198.02 m in another (`wall_lines._side`). Of the heights crossed as near, the
    strip takes the one its middle's raster stands nearest, as it chooses between the line's own and the next's.
  - The covers over passages (`covers.Covers`) looked for the raster's cut on a lattice from the passages' bounds, and
    a passage merges with those the box holds (lattice-cell's one ring held one cover of 153 m², its two rings three of
    273 m²): with a passage joining from a larger box the lattice moved, and the cut with it. The lattice is on STEP's
    grid now. A cut connected along a passage was labelled whole, so a passage only a larger box holds could join it
    and decide whether it is a slot. Each world tile's points are judged by the cut's parts within 30 m of the tile now
    (`covers.WINDOW`, twice LIMIT); the five lines' covers are the same as before (5, 11, 5, 2 and 4, 115-1028 m²).
  - What a tile may read, then: the tile and its ring of tiles (the build's box, which `ground_place.py --rings` widens
    by a ring) and inputs computed once for the whole line or city (the city terrain mesh, the street surface
    `lineN.streets.*`, the survey, OSM, IPR's raster). Rules reach into the ring by at most: a tile's side for the water
    levels' banks, 30 m for the covers' cut, 4 m for the thin strips, 18 m (LIMIT + NEAR) for the passages a cover
    looks at, a platform's length for its plane. Ties are settled by place or by meaning, never by an order the box
    sets, and every snap to the grid goes through the µm.
- **A tile's ground from the city: its margin, blocks, what a process reads** (#715, measured 2026-12-03 and 04 with
  `tools/city_ground.py` on the 561 tiles the five lines list; the numbers are in PR #1010).
  - **200 m round a tile stand for the ring of tiles.** A tile built from 200 m round it was the same as from the
    ring on 539 of 558 tiles; from 100 m on 32 of 34, from 50 m on 20 of 34 (84 cm at the most: a wall's two sides).
    What reads farther is named and guarded: a level's banks (`WATER_FAR`, 500 m: a box's water is read that far past
    it, or a pond drawn as two areas had half its banks and stood 58 cm off). The others differ by a vertex or two,
    1 mm to a few cm apart, 4.6 cm in height at the most; their cause is not found (not the lattice lines' ends, not
    the grid of the pieces the rows are cut by: both tried on those tiles).
  - **Blocks.** N x N tiles built as one box with the margin round the block give the same tiles as each built alone
    (3 x 3 at Anděl: 9 of 9) for less work: the box built is 3.2 times a tile's kept area alone, 1.6 times for 3 x 3.
    A block's time went with the square of what it holds in four steps until 2026-12-04 (a tree of every wall
    segment made per line, the covers' places gone through per asking, a mask over every corner per survey area, each
    bed row cut by the whole beds' outline): a 6 x 6 block took 66 s a tile against 38 s for 3 x 3. Memory does not
    limit a block: 11.6 GB at the most for 6 x 6 (11.6 km²).
  - **A line cut by a piece is cut without the piece's grid** (`ground_mesh.free`). GEOS keeps a geometry's mm grid
    and, cutting a line by it, adds points along the line by the whole geometry, its far parts too: of 1,477 lines cut
    by an area 1.2 km long, 33 came out another way once the area was cut 100 m from the nearest of them, up to 4 cm
    apart. Without the grid, and rounded to the µm, none.
  - **What a build's process read of the whole city**, whatever its box: the terrain's cache key hashed 5 GB of
    rasters (11-13 s; kept by size and time of change now), the water's rule read 139 untagged ways of the extract's
    multipolygons by two passes over it (15-16 s; kept beside the index), `city.dtm.json` and `city.zps.json` were
    parsed whole (1.0 GB, 13 s; read by box, `tools/boxed.py`), every roof of `city.bld.bin` went into a tree (0.5 GB;
    those over the build's areas). A tile from 200 m: 39.9 -> 8.6 s on a quiet tile, 2.9 -> 1.9 GB held at Anděl.
  - **A tile's key** (`tools/tile_keys.py`, 2026-12-04): what the block's process read, traced as a rebuild step's
    (38 modules and 9 files besides the city's own at Anděl), and the city's files by place: each record hashed
    without its index, a tile's sum of those within 200 m. An edge added renumbers the edges after it and leaves their
    tiles' keys as they were; a change in a module the build imported, in the raster or in a section of `truth.json`
    it read makes every tile stale. Proven on batch H's data against batch I's (#1044; 2026-12-04, the city's 866
    tiles built on both): a tile whose key held kept its mesh, every one. Over-built at first: 338 stale tiles came
    out the same against 51 that changed. A tile now takes of an edge only its stretch within its reach (grown to the
    known heights either side, a gap in them is filled between its ends), and of the pits' fills only the cells the
    raster takes: 232 against 51, 583 held, 48 s for the 866. Two narrowings were wrong and are not in it:
    - an outline clipped to its sides near the tile (an area round the whole reach has none, its heights come from all
      of it);
    - a platform's rail clipped without its edges' whole lines (the rail is whole edges, 2.4 km at e-1474_n-2096,
      read every 2 m from the chain's start: a far vertex moved by a mm moved the plane).

    Each left two tiles with a held key and a changed mesh. The over-build left is survey areas changed within 200 m,
    most of them batch I's new footings at decks.
  - **The seams.** A wall standing on the tiles' line belongs to one tile (its triangles' centres): 99 of 904 shared
    sides hold one height more in one tile, in the lines' published tiles as well. The ground's extent is the city's
    tiles (`city_tiles.REACH` from a track), each whole: taken from the tracks in a slice's own box, two neighbours
    at the city's edge ended at different places.
- **Where walls stand** (#697, measured 2026-11-19 on the five lines; asked by the maintainer: where the open data
  puts real walls rather than blends between heights). Four sources, best first:
  - *The survey's wall areas* (`lineN.dtm.json` class `wall`): used since #653. They lie under only 2-5 % of the
    survey's wall lines.
    An area's outline has its foot's side at the foot's height and its top's side at the top's. Where they part by
    0.7 m or more and the area is a wall's thickness across (twice its area over its outline's length up to 2.5 m:
    95 % of lines 23's and 37's wall areas are under 2.1 m), it stands upright, its top level at the higher side's
    height and its face on its foot's outline (`ground_mesh.wall_face`): Chotkova's road wall, 3.2 m tall and 1.7 m
    across, leaned as a ramp between its sides. A wider one is a battered face and keeps the ramp: the bastion at
    Strahov (line 23, area 860), 16.5 m up over 5 m.
  - *The survey's wall lines* (`lineN.zps.json` kind `Zeď`: a wall too thin to be an area, with heights at its points;
    at level 0 and on structures, a walled ramp's sides being level 1): 7.3-14.0 km a line, to the survey's
    centimetres. IPR's raster steps by 0.7 m or more across 3.7-7.5 km of them (`tools/wall_lines.py` prints the
    table: 368-579 stretches a line; over 4 m on 0.5-1.9 km). The line's own height is the foot
    on about a third of the stepped length, the top on a third and neither on the rest, so the two sides' levels are
    read from the raster 2.5-4 m off the line (past its smear of the step, 2 m at an 8 m wall) as a level and a slope,
    and the line's height replaces a side's where it is within 0.5 m of it. Rašínovo nábřeží's quay wall is such a
    line, 7 cm from the two sidewalk areas' shared edge; no wall area crosses there.
    A side is read up to the next wall only: 28-38 % of the wall lines' sides have another wall line or a wall area's
    outline within the readings' 4 m, 25-30 % within 1 m (a wall's two faces, at one height; or its face's foot and
    top lines, 0.15 m apart under Chotkova at 208.6 and 211.6 m). There the survey's own heights are the levels: the
    raster 2.5-4 m off lies on another terrace. Under Chotkova (line 23 (-896, 720)) the road at 205.3 m, a wall, a
    footpath at 208.5, a wall to 211.5, a terrace, a wall to 214.0 stand within 9 m; the raster is one slope through
    them, and read past the next wall it gave walls of 1.5-2.5 m with wavy tops. With the lines' own heights the
    section is the survey's staircase to 0.1 m. So read, the line's own height is a side's level on 68-74 % of the
    wall lines' length, and 3.0-6.6 km a line are stretches.
  - *OSM `barrier=retaining_wall`*: 12.7-41.5 km a line inside the 1,200 m corridor, 73-78 % of it across a raster
    step of 0.7 m or more (the same reading as for the survey's lines), so its positions are good enough to find the
    step. Most of that (7-27 km a line) lies outside the survey's areas, on the terrain; inside them, 1.5-3.8 km a
    line has neither a survey wall stretch nor a wall area within 2 m. Not used yet: its position is to a metre or
    two and it has no heights.
  - *Geoportál's retaining walls* (`city.geo.json` `walls`, with a height): 0.6-1.6 km a line. Not used by the
    ground.
  - *A survey area's own outline* can hold a wall too: two points next to each other on it within 1 m and 1 m or more
    apart in height (`ground_mesh.climbs`). 27-97 sidewalks and 9-30 roads a line have one, and 91-291 paved and
    104-249 green areas. Such an area lies on two levels and its outline's heights, triangulated, are no surface. On
    a span, where a street keeps its own outline, it now takes the street surface (#761: the Modřany abutment's
    sidewalk, area 7214, rose 3.4 m in 12 m under the bridge, where the raster and the street surface are level to
    0.1 m). The paved areas off the lidar still triangulate their outline: not measured yet.
  - *Paved strips*: parapets, edgings and low walls are often surveyed as paved areas half a metre across. Of the
    58-174 paved areas a line off the lidar whose outline climbs a wall, 46-128 are under 1 m across and 6-35 more up
    to 2.5 m; 7-24 % of their area, triangulated on the outline, is steeper than 1:1 (1-2 % of the other paved
    areas'). They take a wall's heights (`ground_mesh.wall_like`): a terraced garden's edgings, line 23 (-1117, 806),
    stood as fins up to 2 m across its lawns. The wider ones (6-23 a line, 0.25-0.53 ha) keep their outline.
  - *Stairs' sides* (#447): the survey's stairs outline shares its points and heights with the areas beside it, so
    where the ground beside stands lower or higher, the weld drew a slope through the stairs' edge: by the Belvedere
    (line 22 (-1051, 823)) the flight's side was pulled up 2.6 m to the raster's smear of a 5 m wall. Read as wall
    lines at the stairs' own heights (`ground_mesh.stairs_sides`), IPR's raster steps by 0.7 m or more beside
    140-1,030 m of stairs side a line, three quarters of it with the stairs sunk under the ground beside (lawns on the
    lidar, front gardens' cellar stairs). Two checks keep the raster honest: stairs 0.75 m or more over the raster
    inside them are in the air, a structure (line 23 (-2255, 641): 3 m over it); and the raster 1 m out must already
    hold half the step, else the step read 2.5-4 m out and carried back is a bank beginning a metre off (Dobeška,
    line 17 (-1203, -4790): 1.1 m read, 0.05 m there).
  The survey also has 65 km of `Terénní_hrana` (the tops and feet of slopes) on line 17, not read by the ground, and
  8.4 km of `Hranice_schodiště`, which tells the stairs' own boundary from another feature's
  (`ground_mesh.StairsHeights`, #447).

### What the orthophoto tells of the overhead line's supports

- **Two readers find the same masts** (#1545, `tools/pole_review.py --photo`, 2026-12-24): at the 87 squares where no source has a
  support, 440 masts and gate feet seen by two readers apart within 1 m of each other, half of them within 0.1 m. 224 of the 314
  new ones stand within 1 m of a standing point of the archive (a lamp post or a pole) that the readers were not shown: the
  archive has the post and not that it carries the wire. The track with no support known fell from 8.8 to 1.5 km.

### What the orthophoto tells of the track's surface

- **Read by eye on the leaf-off flight of 7 and 8 April 2026** (#1114, `tools/style_reading.py`, 2026-12-23; 7 cm a
  pixel, all 181 km of way, the built style not shown to the reader): 71 % told for sure, 8 % likely, the rest hidden.
  Against 121 of the maintainer's answers the readers had not been shown (`--figures`; a stretch is sure where 90 % of
  its metres are). The answers are few and near each other: panels' come from 4 squares of 500 m, ballast's from 4.
  - **Open ballast and grass are near certain** (all 7 and all 6 read so for sure were): sleepers or green between the
    rails. Thin or brown grass, red sedum and a grown-over bed are the hard ones. A short pit of ballast at a grass end
    is common.
  - **Panels show by their joints** (12 of 13): lines square across every 1.2-6 m, both tracks alike. Two seams far
    apart are not enough. Lines every 0.6-0.8 m between the rails alone are cracks over the sleepers or narrow slabs,
    not told apart: they are kept as paved. Cast concrete without joints reads as asphalt.
  - **Setts read for sure are setts** (20 of 20), by their grain. The other way fails: **what reads as asphalt may be
    closely laid setts** (of 12 read as asphalt for sure 9 were, 2 were setts and 1 grass; Štefánikova, 50.0726 N
    14.4040 E; read as likely asphalt 2 of 7 were). What is built there does not help where a rule or the default laid
    it, so asphalt is never offered as an answer.
  - **In a building's deep shade only that the track is paved is seen** (20 km): enough against grass or ballast.
    Trams, roofs (the depots' halls), bridges, crowns and works hide 18 km.
  - **A border that is seen is read within about half a metre**: 18 of the 21 ends the maintainer placed on the photo
    have a read border, the farthest 0.53 m off (one street, 50.105 N 14.53 E on, most of them ballast's edge, 7 in
    squares that may have taught the readers), and two blind readings agree within 0.3 m on nine in ten of the borders
    both have. One in seven of the second reading's borders was not in the first, and of 11 answered changes of surface
    4 were read, 4 were read as no change and 3 were hidden: no border read does not mean none is there.
  - **The build lays what is read only where nothing but the default panels lies** (the maintainer, 2026-12-24;
    `tools/style_reading.py` `settled`, `photo` in `data/city.styles.json`): ballast, grass and setts read for sure, on
    whole pieces of 10 m and more, and on a track beside the one read only where it was looked at itself. 51 pieces,
    4.1 km of track (ballast 3.0, setts 1.0, grass 0.06). Read again blind on every one of their tracks (2026-12-24),
    the readable metres agreed on 99 %. The one place that did not, 39 m at Belárie (50.0127 N 14.4018 E), was a
    building site on the day of the flight: **a photo shows a day**, and fresh gravel or bare sleepers in a slab are works.
    An exact piece of panels inside such a piece (`trackPieces`) takes only its own metres (`defaults`): a crossing's 3.5 m
    of it at Nádraží Modřany had taken the ballast off the 160 m of track round it (#1545, the batch of 2026-12-30).
  - **The two tracks can differ** (a rebuilt track beside an old one): a reading is of the track its strip follows. Of
    208 stretches of double track looked at for the other one, 169 have it the same, 5 not, on 34 it cannot be told.
- **Two readings that agree are nearly the maintainer's own answer, but not in asphalt** (#1545, `tools/style_second.py`,
  2026-12-24: 101 km read again, apart, on the flights of April and August 2026; `--figures`). Where both say the same, the
  maintainer's answer is that in 14 of 14 for ballast, 12 of 12 for grass, 24 of 24 for panels, 42 of 43 for setts, and 17 of 22
  for asphalt (four of the other five are setts). A blind third reading of a fifth (31 km) said the same of 197 of 199 pieces.
- **A third and fourth reading settle little of what two could not** (#1545, 2026-12-30: the 235 track cards still waiting, 45 km of track, each
  track by itself with the flight of April 2024 beside those of 2026). 26 settle, 7 as built and 19 otherwise. Of the rest most are smooth paving, which
  nobody can name for sure: asphalt and slabs without visible joints look alike. Of 37 of the maintainer's answers hidden among them each reader named 31. Both
  were sure of asphalt on 4, and one of those is panels: so asphalt waits. **Read along the piece's own tracks**: a card's `ends` hold about three points a track,
  and a line through them lay over 1 m beside the rails on 15 of 45 km. [What was laid, on April 2024 above
  and April 2026 below](reviews/issue1545-wave-1.jpg).
- **Which flight shows the grain of setts** (#1545, 2026-12-25). 37 places the maintainer answered, 20 setts and 17 asphalt, 18 m of each
  as one strip 6 m wide at 40 px a metre, on every flight, mixed; two readers apart, who knew neither place nor flight. Setts
  named as setts, of 20 (first, second reader), then setts taken for asphalt:

  | IPR flight | seen as setts | taken for asphalt |
  |---|---|---|
  | leaf-off 2021, 2022 (each) | 15, 15 | 0, 0 |
  | leaf-off 2023 | 18, 17 | 0, 0 |
  | leaf-off 2024 | 17, 17 | 0, 0 |
  | March 2025 | 12, 12 | 0, 1 |
  | April 2026 | 9, 9 | 1, 1 |
  | August 2026 | 6, 8 | 2, 0 |

  The rest is "cannot tell": shade, a tram, no grain to be seen. Nobody took asphalt for setts on any flight. The flights of 2021 to 2025
  show single rows, those of 2026 a speckle at best. **So start a paved track on 2024 and 2023, and use 2026 only to see that nothing was
  rebuilt since.** Without rows on 2026 it is not asphalt yet. The archive: `ort/ort_hist_<year>_mimoveget`, `older2021` to `older2025` in `tools/lane_marks.py`.
- **Readers who agree can share a mistake** (#1545, seven places read "sure" on the flights of 2026 against an answer of the maintainer, looked
  at once more on March 2025, 2026-12-24): worn setts were read as asphalt (50.08631 N, 14.41449 E; most likely 50.07312 N, 14.40381 E, where a joint
  crosses the track at the metre the answer names), and at Klapkova's junction (50.12250 N, 14.45590 E) the panels of one track as
  the setts of the other: the eastern track has panels from a sharp edge 7 m along it, the western one setts past the interlaced switch
  and panels only after it ([both flights](reviews/issue1545-klapkova.jpg), 2026-12-29). At three more only the end of the answer's stretch was off, by 6 m, 13 m and a stop's length; at one the answer was the other track's.
- **A reading of the track beside is no reading of this one** (#1545, 2026-12-29). A strip shows both tracks, but its words are of the one it
  follows. 87 pieces had been settled or were to be settled by their neighbour's reading; two new readers saw each such track by itself (5.2 km,
  strips 3.8 m wide). Of the 63 facts the review of PR #1553 named, 21 were laid again, 4 were as built, 38 could not be told. Of 30 answers of the
  maintainer hidden among them the readers named 25 and 26 and met 24 and 25 (the miss, 50.10489 N, 14.53125 E: both saw panels, the answer is asphalt).
- **OSM's `surface` on the tram ways agrees where it exists** (metres, extract of `raw/`): of the setts read for sure
  1,520 of 1,710 are `sett` or `cobblestone`, of the panels 535 of 630 `concrete`. Asphalt and cast concrete are
  not told apart in it either (2,460 and 290 m of the asphalt read).

### Placed objects: the feature layer (#14)

- **One record per object** in `data/city.features.json` (`tools/features.py --city`, `src/features.js`; the tiles' feature layer cuts it per tile): the fields and
  the reasons are in `docs/decisions/2026-11-28-feature-layer.md`.
- **The archive survey's points** (`DTMP_CUR_TMISZNAK_B`, state 2024-06-30) carry an object number, kept as the id
  (`dtmp:<number>`): of 76,142 objects along lines 9, 17, 22, 23 and 37, 11,775 lie along more than one line and
  have one id on each. They have no height and no heading.
- **One shaft is often recorded twice,** under two networks' codes: of a ground cover's kind, one record per 0.3 m
  each way is kept (304-658 dropped a line).
- **A grate has no heading in the survey:** it takes the nearest carriageway segment's. 317-652 grates a line have
  no carriageway within the 20 m cells around them (courtyards, parks, squares) and lie unturned.
- **A shelter's footprint** (#523) says which way its long side runs, not which side is its front: the front is
  taken to face the nearer track of the line. Dvorce's two face each other across the tracks (117° and 297°).
  The nearest point on the track's segments, not its nearest vertex (#1399: Kubánské náměstí A, its track 3.9 m before
  it, the road's centre line 3.3 m behind). That holds within 3 m of a tram platform. Any other shelter faces the
  nearest road within 20 m, streets closed to cars but not to buses included (`tools/features.py` `shelters`,
  `transit`, #889). A track or a tram platform's name nearby says nothing about it: Bílá Hora E and Černý kůň C carry
  the tram platform's name and stood with their backs to their buses. The 3 m does not part tram shelters from bus
  ones: some named by a tram platform stand 3.6 to 6.6 m from its outline (U997Z2P, U529Z1P), Černý kůň C 5.1 m. Those
  are right because the road by them lies on the track's side or none is within reach. Nor does facing away from the
  nearest track mean a fault: 17 of the 297 do (12 of 298 before #889, whose rule turned bus shelters to their roads).
  Read on the leaf-off orthophoto at 53 shelters (49 readable), the rule before had 6 wrong and this one none.
- **OSM's benches** mostly have no `direction` (676 of 19,640 in Prague's extract, 52 along the five lines). Facing
  the nearest footway or carriageway within 15 m gives 36 of those 52 within 30° of their tag and turns 5 away from
  it; why the rest miss is not measured. 8-23 % of a line's benches have no way within reach (the line's roads
  cover only its streets) and stay unturned.

### Street design: ČSN 73 6110 (2006, amendment Z1 2010)

The norm for city streets is public: ÚNMZ publishes it with the ministry's consent (`raw/reference/norms/`, with
its text; the maintainer's link and upload, #512). Its minima are for new design; Prague's streets are older.
Grades and vertical curves of streets with a tram in the carriageway follow ČSN 73 6405 instead (not public).

- **Design speed** (table 2): A (rychlostní) 80 km/h, 60 in difficult conditions; B (sběrné) 50, 40;
  C (obslužné) 30–50, 30; D1 (obytné zóny) 20 (the tables' lowest column).
- **Vertical curves** (tables 13 and 14), the least crest / sag radius by design speed: 80 km/h 4,000 / 2,100 m;
  60 1,800 / 1,000; 50 1,000 / 700; 40 450 / 350; 30 200 / 180; 20 100 / 110. Measured on the clean
  streets (#512 calibration, p5): primary 490, trunk 350, secondary and tertiary 300, residential 150,
  living street 100 m. So Prague's streets reach the minima of the difficult-conditions speed (40 km/h on the
  main streets, 20–30 on residential ones); their p25 (700–1,000 m on main streets) is at the 50 km/h minima.
- **Crossfall** (9.5): 2.5 % (2.0 % only in reconstructions), crowned or one-sided on an undivided street,
  one-sided per carriageway on a divided one; sidewalks 0.5–2.0 % falling to the kerb. The change of
  crossfall rises along the edge at most 1.2 % (design speed ≤ 50 km/h). The resulting slope
  √(grade² + crossfall²) is at most 9 % (A, B) or 15 % (C), and at least 0.5 %.
- **Grades** (table 12): B 6 %, 8 % where justified, 9 % over at most 150 m; C 9 %, 12 %, 15 % over at most 50 m;
  D1 5 %, 8.33 %, 12.5 %. At least 0.5 %. Measured p99: primary 6.4 %, residential 12 %, living street 14 %.
- **The tram belt** (3.1.18, 7.3, figures 2–4, 13):
  - a belt raised at most 7 cm counts as unraised;
  - the separating kerb (tvarovka) stands at most 9 cm over the carriageway, its inner edge 1.50 m from the
    track's axis (1.30 m in reconstructions);
  - the clearance edge, and so a raised kerb, is 1.75 m from the axis (ČSN 28 0318); a platform's, an island's or a stop
    cape's kerb 1.30 m (table 4, p. 24), in Prague 1.35 m (IPR);
  - the belt is 7.00 m wide (6.00 m in reconstructions, 5.70 m where tight; 8.00 m with a mast between the
    tracks); the track centres move to 3.50 m apart with buses on the belt, 4.00 m with a mast between them
    (the base distance is drawn in the figures only: 3.00 m, p. 33–34).
- **Kerbs** (Z1): a lowered kerb is under 80 mm; at driveways 2–5 cm (7 cm where justified).
- **Prague's sidewalks in IPR** (`street_profile.py --sidewalks`, 2026-11-15, the five lines' level-0 sidewalks,
  every 2 m along their kerbs):
  - **IPR's raster smears the kerb** 1–1.5 m into the sidewalk: at Hartigova IPR rises 7–9 cm in the first 1.5 m,
    then 1–1.5 % across. A survey "sidewalk" can also be a wider area: at Hartigova (3687, −70) the first 5 m rise
    1.2 %, the 10 m behind them 0.8 m (a forecourt or a slope).
  - **Crossfall across the walkway** (a line through IPR from 1.5 m off the kerb to 1 m before the far side or 5 m
    from the kerb, 94,689 samples): the median rises 2.3 %, p25–p75 0.9–3.7 %; 24 % are within the norm's 0.5–2 %.
    Hartigova reads 1.8 %. (A first read from 1 m off the kerb across the whole width gave 2.5 %.)
  - **The kerb step** (IPR 1 m into the sidewalk less 1.5 m into the road): p25/50/75 5.9 / 10.4 / 14.8 cm, the
    median `tools/kerbs.py`'s `KERB` 0.10 m.
  - **The maintainer** (#512): Hartigova's sidewalks are pretty flat overall; a small crossfall drains the water but
    should not be noticeable. So the generated
    walkway takes IPR's crossfall held to the norm's 0.5–2 % (data/truth.json `sidewalk-crossfall`); IPR reads the
    sidewalks steeper than they are.
  - **Today's survey surface at Hartigova falls away from the kerb** (median −2.2 %): `kerbs.py`'s +0.10 m may land on
    a line that is already the kerb's top there.
  - **A kerb drawn in short edges** (#800, measured 2026-11-23). Round a corner or along a bend the survey draws a
    kerb in edges of 0.2-1.5 m. Until #800 an edge 3 m or longer was a kerb and a shorter one none, its walkway on
    the fill following IPR, whose raster rounds the kerb away: 182 of the 202 sidewalk|road samples with a flat kerb
    on ground batch D lay on such an edge. A run of consecutive kerb edges 0.5 m or longer is now sampled every
    0.25 m, its normals read over 0.5 m either way along it (`street_profile.kerb_edges`). An edge under 3 m is no
    wall's top (`WALL_EDGE_MIN`): read as one, a 2 m edge at the road's level by Palackého náměstí (line 9 (-708.4,
    -1186.4)) held its sidewalk 1.9 m under the road, the quay 1.5 m behind. Against batch D's street surfaces on the
    five lines: within 0.75 m of a kerb the walkway lies +0.046 m over IPR (median), 1.5-3 m in -0.002 m; of the
    sidewalk cells that moved 0.3 m or more, 2,023 came nearer IPR and 1,172 went from it (1 m or more: 470 and 196).
    Those that went from it lie where a sidewalk spans two levels and a few seeds (a kerb's plane, a wall's hold)
    set it. The wall test reads across each point's own edge, not along the run's normal: at Výtoň (line 17
    (-763.3, -2212.2)), a wedge at the foot of a wall whose hold is its top, 192.38 m, the corner's normal turned 30°
    read IPR into the wall's smear, and the wedge, 188.7 m at the kerb, filled at 192.4 m.
  - **A kerb at the road's level under a rise is a wall's foot** (#800, maintainer). On about 520 m of
    kerb on the five lines the survey has the edge at the road's level plus a kerb and IPR rises 0.8-4 m within
    1.5 m behind it; `wall_tops` holds the walkway there at IPR's level 1.5 m in, a wall at the kerb. Asked at three
    such places, the maintainer found a wall between the road (or a ramp) and a raised sidewalk at each: straight up
    (Motol, line 9 (-6418.8, -1518.4)); steep but not vertical, from street level down to the ramp towards the river
    (under Vyšehrad, line 17 (-764.1, -2356.4)); beside the sidewalk (Žižkov, line 9 (2217.7, -671.0)). A rule taking such an edge's own height as the walkway's was tried
    and dropped; the three are places in `data/truth.json`.
  - **A wall at a kerb edge is one IPR sees** (#800, maintainer). By a car park on line 22 (3449, -2602)
    the verge's edge is surveyed at 211.38 m, 0.41 m off IPR 1.5 m in, and the test held it 0.66 m under the car
    park. IPR has the verge at the car park's level at the edge, falling 0.2 m a metre towards the road, and the maintainer
    sees grass and bushes where a sidewalk would be and the car park on a lower level overall.
    A wall's edge now needs IPR 1 m in to stand off the road's surface beyond by `WALL_SEEN` (0.5) of the step, the
    median within 1 m along the edge. The three walls above bear 0.59-1.01 at every point, the verge 0.15-0.44; DMR
    5G (2009-2013) bears half of the step within 2 m at all the three walls' points and at 3-8 % of the verge's. The
    walls' edges of 3 m or more went from 832 / 958 / 539 / 280 / 372 m to 708 / 837 / 381 / 190 / 305 m (lines 9 /
    17 / 22 / 23 / 37). By IPR's profile those cut are a walkway at the road's level with a drop 1-3 m behind it
    (line 37 (9065, 1055); lines 22/23 (-885, 1105)), or a slope rising from a plain kerb (Bělohorská, line 22
    (-4170, 145): IPR and DMR 5G +0.07 m at the kerb, the survey's edge +0.48 m). IPR 1 m out is no witness of the
    road: under a deck it reads the ground. Read as one, it took the walls of short edges under Modřanská's deck,
    line 17 (-2495, -8295), and their kerbs' planes lifted the walkway 3.5 m, 194.75 m to 198.23 m.
    The maintainer on four of the cut places (#834): Bělohorská is a plain street with a sidewalk kerb; at lines
    22/23 (-885, 1105) a wall, with a park and footpaths on the lower level (the survey's sidewalk is
    1.6 m wide, a survey wall area 1.6-2.7 m in, a footpath 2.5 m lower from 5.7 m); line 37 (9065, 1055) could not be
    seen; and at line 17 (-360, 30) the street has a wall and a lower sidewalk by the building. There the survey's
    sidewalk runs 3.8 m to the building with no line at the step, IPR drops 1.8 m between 0.5 and 1.5 m in, and IPR
    1 m in bears 0.28-0.82 of it along its 82 m. The places the maintainer found no wall at the kerb all take the walkway's
    level from the edge's own height; the four walls take it from IPR 1.5 m in. So where the level is IPR's, IPR 1 m in
    needs only `WALL_SEEN_RUN` (0.25) of the step, and IPR 0.5 m in must not lie STEP_CUT past the road the other way
    (at 0.35 the wall's weakest metres were kerbs, and the walkway rose between them to 0.3 m under the road): by
    Bělohorská, line 22 (-4157, 149), IPR has a pit some 11 m deep at the kerb, and the road's surface sinks 5 m into
    it (on main too: on #732). The survey has no wall line (`Zeď`, `Hranice_zdi`, `Terénní_hrana`) within 3 m behind
    the kerb at any of these places, the four walls included.
- **Hartigova (line 37) has its tram corridor in the middle, on top of a kerb; roads crossing it come up to the
  track's level** (maintainer, #512). The raised belt keeps its kerb along the
  street; a crossing street ramps up to the bed.
  - **The surfaces check counts that kerb apart** (`bedKerbs`, #770, 2026-11-26): until then it was a seam, and
    batch C's kerbs (#606) put `seams10` over W3's on four lines (road beside tram 994 -> 1,454 samples over the five
    lines, every other pair falling). The band and its calibration against IPR are in `tools/bench/surfaces.js`.
    What stays a seam there: a step over 0.30 m and a road standing over the tram's surface (157 on batch D). The
    band ended at 0.25 m until #876 (2026-11-27): batch E's 205 steps over that were Vinohradská's corridor (98,
    the lidar having a third of what is built: its heights) and 96 kerbs of 0.25-0.30 m on the other lines that
    the lidar has too (a median 0.22 m, read 2 m either side).
- **A street's crown ends where a side street leaves it downhill** (#780, measured 2026-11-20). A street's surface
  is its centreline's profile and a crossfall either side, the crossfall smoothed along the street. Its road area
  runs on into a side street's mouth, and there the smooth is not the ground: on Nad Ohradou (line 37 (3877, -10))
  the mouth of Na Vápence falls 6.5 % where the smoothed crossfall is 1.3 %, the crown lay 0.55 m over IPR 9 m
  out, Na Vápence was pinned to it and 69 m2 of road stood 0.3-0.6 m up beside the garage ramp. A side's width
  now ends where its crown still lies within 0.05 m of IPR before it leaves it by 0.15 m for a metre
  (`street_profile.crossfall`), no further than its neighbours' 3 m along the street, and never under 3 m; past
  it the road is the junctions' fill. The least width decides whether that helps: left 1.5 m, the drive lines
  (1.75 m from the centreline) ran on the fill, which meets a street across a step, and line 23's jumps went
  from 45 to 75; at 3 m they go to 31. Road patches of 20 m2 or more standing 0.3-1.5 m off IPR, published ->
  with the rule: line 37 8 -> 2, 23 11 -> 6, 22 43 -> 20, 17 36 -> 19, 9 39 -> 21.
- **The generated street surface on the five lines** (`street_profile.py --wide 300`, #512, 2026-11-15):
  - **Inside the road** (1 m in from its edge) it lies within 0.18-0.25 m of IPR at p99, the survey's surface within
    0.47-0.83 m; sidewalks 0.18-0.21 m against 1.4-2.1 m.
  - **Along the survey's straight outlines** (#470's statistic, 0.3 m inside) it scatters more than the survey's
    outline and less than IPR: roads over 8 cm off their 21 m mean 1.7-2.7 % against the survey's 1.2-1.6 % and
    IPR's 1.9-3.4 %. At the edge it follows what the lidar sees there (walls, ramps, the bed's edge): of Palmovka's
    157 samples over 8 cm, 102 have IPR over 8 cm too.
  - **Triangles** (pydelatin on a 0.5 m raster, both filled off the streets from their nearest street cell): at 2 cm
    22-31 % fewer than IPR's own raster; at 5 cm 6-24 % more, its kerbs kept as 10 cm steps where IPR rounds them.
    The survey's outline triangulation has a tenth as many, linear between noisy vertices. With the terrain beside
    the streets in the raster, the edge between the two drew most of the triangles.

### Tram stops: ČSN 73 6425-1 (2007)

The stops norm (bus, trolleybus and tram stops, part 1: design; `raw/reference/norms/`, the maintainer's upload, #512).
Chapter 7 is the tram's; the platform surface and the bus clauses in 6.2.2 apply to it too.

- **Kinds beside an unraised belt** (7.1.1): a boarding island; a raised carriageway, the lane lifted to the
  sidewalk's level less 20 mm, which cars drive over (pojížděný mys); a stop peninsula (mys), with the cars led
  over the tracks in a lane at least 3.50 m wide. On C and D1 streets in reconstructions the stop may be at
  the carriageway's level, guarded by a signal (časový ostrůvek) or humps (7.1.2).
- **Where** (7.2): after a junction by preference; on grades up to 5 %; not on a curve's outer side
  unless the driver sees every door; opposite stops facing each other between junctions.
- **The edge** (7.3.1–7.3.3): the platform runs 0.50 m beyond its boarding edge at either end; the edge is
  as long as the two longest trains plus 1 m, at most 67 m, or one train where one line stops or at 12 trams
  an hour or fewer.
- **Surface** (6.2.2.3, 7.3.4): crossfall 0.5–2 %, the resulting slope at most 5 %; where trams lay over, the
  track's grade is at most 0.25 %.
- **Width** (7.3.5): free width 2.20 m (2.50 m recommended), where tight 1.70 m (2.00 m); a shelter's side
  wall may take 0.50 m of it.
- **Height** (7.3.6): above the top of rail, to suit the fleet, at most 160 mm under a low floor (a bus edge
  stands 200 mm over the road, 160 mm in reconstructions, 6.2.2.4).
- **Furniture on a Prague platform** (IPR to the maintainer, 2026-11-27, #252): no fixed obstacle (a bench, a
  shelter or its side wall, a bin) stands where it would leave less than 1.70 m of free passage between itself and
  the boarding edge. A narrow island therefore has no bench (IPR's example: Palackého náměstí). The benches at stops
  are the four-legged bench with a backrest and no armrests, now and then the four-legged one without a backrest. IPR
  knows of no orders of the bench with armrests so far.
  - For placement: a platform narrower than 1.70 m + the object's depth gets no such object.
  - IPR's bench is 0.658 m deep. IPR's bench rules (2022) put it 0.50 m off a kerb behind it (after ČSN 73 6110),
    or 0.25 m off a wall or railing. A bench therefore needs a platform of about 2.9 m, or 2.6 m against a railing.

### Buildings and structures (Geoportál, Mosty 3D)

- **IPR Geoportál** (CC BY 4.0): LOD2 buildings (untextured, gzipped I3S, we read the non-Draco buffer:
  breaks if IPR goes Draco-only), retaining walls with `vyska` (which side is retained is not in the
  data), tree register (multipoint) and tree rows.
- **The LOD2 walls stand under the roof's edge, not on the building** (#984): IPR's models are roofs with their walls
  dropped to the street, so a wall stands as far into the sidewalk as its cornice hangs out. The survey's `Budova`
  (OPL 010000000103) has the building at the ground, its walls 0.04-0.10 m from the models' where nothing hangs over.
  `tools/tile_walls.py` sets each facade back to it up to 0.5 m under the eaves. In data 2026-12-28, 23,536 of 37,287
  models with a surveyed building stood over a street by it, on 153,000 m² of sidewalk; 20,410 are set back.
  - `UrovenUmisteniObjektuZPS` 1 is a building over the ground: an upper floor over an arcade or a passage (329 models
    over a street). Only its cornice goes back.
  - Where the outline lies more than 2.5 m behind a facade (3,557 pieces) it is no cornice: a wing taken down since
    IPR's flight, an arcade drawn on level 0, a yard. Those stay.
  - 3,414 models have no surveyed building under them, or lie outside the survey: they stay.
  - A few models have the overhang themselves, a ground floor set back (185 pieces): they stay.
  - A turret or an oriel hangs over the sidewalk as a cornice does, and no source says at which floor it starts. A side
    up to 6 m long that stands out 0.6 m more than the house's cornice (1,785 sides) loses its ground floor alone.
- **Budovy 3D, the whole layer** (`tools/budovy3d.py`, snapshot 2026-12-05b, #715): 1,525 nodes, 1,007 leaf meshes,
  972 MB, 199,312 buildings, 8.97 M triangles. Its alias `BD3_2020_mp` dates the model to 2020 (cached 2023-08-03); IPR's
  surface model is of spring 2026. #610's landmark rule over it (`tools/city_landmarks.py`), "high ground" over the
  ground's median along every track (227 m; the page takes its line's route, src/buildings.js): 1,872 buildings, all
  but 2 within 4.75 km of a track (the landmarks' haze's end until 2026-12-06; 7.6 km since), 232,000 triangles. The
  page's file (`data/tiles/landmarks.bin`, with the review's answers): 1,894 landmarks, 2.48 MB, 1.1 MB with brotli.
  Over the city's median ground instead (260 m, the far
  file's) it would be 1,293. Their heights against the surface model (its highest 8 m block over the outline less the
  terrain): 99 % within 6 m below the model's, median +0.5 m, p90 +3.1; 10 features of 7 buildings stand 10 m or more
  lower there, under 30 m (on the review, below). Petřín's lookout tower is in the model (56 m) and the rule picks it.
- **Tall things the LOD2 lacks:** of the surface model's 1,315 structures 40 m over the terrain within 4.75 km of a
  track, 358 have no building of the model near that reaches within 10 m of their top (the first count, any 30 m
  building near, was 393 and hid towers beside lower halls); 39 are 80 m tall or cover 500-5,000 m² at 40 m. Among
  them: masts, cranes (60-80 m, a cluster on Smíchov's building site), towers built after 2020 (Pankrác, 121 m), and the
  terrain changed between the 2023 lidar and the 2026 flight (a 10,000 m² block in the south-west's quarries). The
  review set `reports/review/city-landmarks.json` asked both kinds (46 cards, #715); the maintainer's answers
  (2026-12-06): 22 buildings the 2020 layer lacks or has lower (older ones among them), 7 towers, masts and spires (several
  on buildings the model has), 5 cranes or trees; of the 7 buildings the surface misses, 5 gone (masts, a building, a
  model error) and one standing, and the gone chimney kept (Michle's 120 m one, beside the 140 m one).
- **The landmarks' haze** (src/landmarks.js LANDMARK_STRETCH): ends 8 times the fog's end, 7.6 km in dry weather. At 5
  (4.75 km) St Vitus, 3.8 km down Seifertova from Lipanská, stood 90 % in it, where the maintainer's photo from there
  shows it about half (2026-12-06).
- **Mosty 3D**: photogrammetry 2001–2008, ±0.5 m, blocks from the highest surface seen from the air
  (parapets) down; can predate rebuilds. **The survey deck wins wherever it exists**; the model gives
  sides, piers and spans elsewhere, and is trimmed over surveyed decks. The whole layer is small (49 meshes,
  672 bridges, 7.7 MB): the height import reads it city-wide (`tools/mosty3d.py`). Its top at a tram bridge's
  end is within 1.05 m of the rail (p50 0.13 m); a bridge over a tram is 3.3 m or more above it (#192). Its
footprints include abutments on land (top within 1.5 m of the lidar terrain): 10 % of the tram bridges' track. Spans
  are flat blocks: Libeňský most's 1.1 % approach is 0.3–1.2 m steps. Where a track climbs onto a viaduct its top
  parts from the rails: at Krejcárek's north end (line 37 s 3470-3496) the track climbs 6.2 % (numeric DI of 2023 and
  the archive alike) and the model's top falls 2 %, 0.06-0.19 m into the ballast; `src/buildings.js` brings the
  model's corners in the trams' sweep, both tracks', under the bed top (#742). It has gaps: no bridge between the Libeň
  river bridge and its viaduct (14.4624–14.4660 E).
- **IPR's surface model** (DSM 1 m, `tools/ipr_dsm.py`, #1052): photogrammetry of the 2026 spring flight, the
  terrain with what stands on it. Measured on the five lines by `tools/bench/ipr_dsm.py` (2 m grid, 1.5 m inside
  each survey area; the peak is the most common difference):
  - **It lies 0.13 m high.** On open street (the survey's road, tram and parking areas on the ground) it peaks at
    +0.13 m over IPR's terrain on every line, and +0.13 to +0.17 m over the survey. The terrain and the survey agree
    within 0.01–0.03 m. Whether the photogrammetry or its stated datum ("Baltic 1977 height", the terrain's is Bpv)
    makes it is not known.
  - **What stands on a street lifts it:** 27–37 % of open-street points lie over 1 m above the terrain (cars,
    trees, lamps), so a single cell is no street height. Even its lowest tenth lies 0.09–0.11 m over the terrain.
  - **Decks:** it gives the deck's top where the terrain has the ground 7–9 m below. On the survey's deck-level areas
    it peaks 0.11–0.23 m over the survey (line 22's few points, many under trees: −0.03 m), and within 0.09 m of
    Mosty 3D's top (median, lines 9, 17, 22, 23; line 37 +0.31 m, where Mosty 3D sinks under the survey at
    Krejcárek). Mosty 3D covers 56–92 % of the deck points. A deck's top read from it needs the 0.13 m off.
  - **Its age against IPR's LOD2 buildings** (within 60 m of each route): 91–98 % of the models stand at least
    2.5 m over the terrain in it, and its roofs lie a median 0.36–0.68 m over the models'. 13–119 a line do not
    stand (built over or gone since; line 17's largest: 10,137 m² at (-2552, -7726), level with the terrain). Smooth
    roofs at least 3 m high outside every model, bridge and street area: 11–48 a line, 809–5,349 m² (line 17's
    largest near Holešovice, 679 m² at (1090, 1779)): buildings newer than the models (#986), or vehicles and
    structures off the streets.
  - **Poles and lamps are mostly lost in it** (#277, `tools/dsm_spikes.py`, 2026-12-06). A spike 2 m over the
    75th percentile of the heights 2.5–4.5 m round it, at most 6 cells wide, lies within 2 m of 17 % of DPP's tram
    poles the TI map service places, 10 % of the trolleybus's, 16 % of the 213 poles the maintainer clicked on the
    pole cards, 41 % of Správa železnic's masts, 33 % of the service's lamps and 17 % of the archive's, 5 % of CETIN's
    poles, and 1–2 % of points on and beside the tracks with nothing known there. Its rule for a pole-like spike
    (narrow, alone: no row of trees, crown or crowded square round it) keeps 2,442 along the city's tracks, 55 % on a
    support, a lamp or a sign some source has; on the maintainer's 13 cards, where every pole was clicked, 13 of the
    20 that no source explains stand on a clicked pole, and 12 of the 213 poles have one. A spike is a hint to look
    at, never a pole: the pole cards show those no source explains (90 on 43 of the 87 open cards).
  - **What is long, thin and high shows well** (`tools/dsm_bars.py`): the railway's portals (north of Hlavní nádraží
    30–38 m long, 8.2 m high: 16 of 16 sampled are portals), the traffic lights' arms over a road (6 m), sign
    gantries, and the tram's brackets: a pole's arm over the track or a span's hangers, 5.3–7.2 m high. Of the 190
    bars over a tram track 60 start at a support a source has, 1 at a lamp, and 71 of the other 129 have a support on
    their line across the street (15 when moved 12 m along it). A bar must stand 2 m over what is 2–3 m beside it:
    roofs' edges and crowns' branches otherwise make most bars. Within 25 m of the tram tracks and 15 m of the
    railways: 1,690 bars, 757 portals, 190 brackets, 19 arms by a light of the archive's, 724 others. The railway's
    portals stand 8.2 m over the terrain (p10–p90 7.9–8.6) and grow about 5 m a track: over 1 track 7.6 m long
    (median), 2 tracks 10.2, 3 tracks 16.2, 4 tracks 21.2, 6 tracks 32.1.
  - **From the rails** (`tools/dsm_corridor.py`): the surface less the top of rail at the nearest track point
    (data/city.heights.json), so a deck reads 0 and what stands on it its own height. Barrandov's viaducts: portals
    over both tracks 8–11 m long, 6.9 m over the rail (p10–p90 6.5–7.0), the top level for about 6 m (a half circle
    and a frame are hard to tell apart at 1 m), off centre: 1.2–2.9 m past one track's axis and 3.4–5.5 m past the
    other's, the axes 3.0 m apart; 18 seen on the viaducts, 44–48 m apart (p10–p50) where consecutive ones are seen.
    Across a street at the wire's height (5.2–5.9 m) a piece passing both sides is a span: of 69 in a first pass, 49
    have a known support on their line across the street (7 when moved 12 m). Over the tracks alone it is a tram, a
    pantograph or a branch (17 of 189 on a support's line, 38 moved): left out, as is a piece with a road's deck
    beside it. Along every tram track: 472 pieces, 31 portals (18 on bridges), 37 spans, 404 brackets (3.0–7.3 m
    long, 5.3–6.5 m over the rail). Krejcárek's viaduct reads flat: its poles' arms are too thin. The city's rail
    heights miss 7,918 points of 747,095 (half Libeňský most's): read from the surface along the axis there.
  - **The river bridges' poles** (the lamp posts that carry the wire, and the supports some source has, 1.5–12 m from
    a track): the old bridges' ornamental posts show, the slim modern poles do not. With a spike within 2 m:
    Čechův most 19 of 21 lamp posts (in pairs on both edges, the deck between clean), Libeňský most 12 of 13,
    Mánesův most 6 of 6; Trojský most 3 of 48 lamp posts and 3 of 30 supports; 58 of 160 on ten bridges. The
    pole-like rule keeps 20 of the 58: a deck's railing and its posts make a spike's ring busy.
  - **Not measured yet:** its edges (walls, kerbs: the 1 m cells straddle them), water, and under trees.
- **A wall of the LOD2 is many triangles, and none of them knows its direction** (#732, data 2026-12-28): on the tiles'
  5 cm grid a face 1 m long is turned by up to 4 degrees. Windows laid along each face's own direction from the tile's
  middle were over 0.5 m apart at 142,569 of the 884,765 edges two faces of a wall share, and 24,831 of 41,695
  buildings had torn windows. One direction and one origin for a wall (`src/wallRuns.js`) leaves 293, where a ring of
  faces closes on itself (round towers, spires). About one edge in fifteen has its two faces wound opposite ways, so a
  face's normal does not say which side is out: the wall's larger part does. `tools/test_wall_windows.py --count` measures it.
- **A building's ground height** (#507, `ground_partition.py --calibrate`): the survey's 3D building outlines (ZPS KR
  `Hranice_budovy`) against IPR's ground 0.5 m outside the OSM footprint, 17,240 buildings on the five lines: IPR's
  median along the footprint is off by 0.29 m (median |error|, p90 1.42 m, mean +0.08 m); its 10th percentile 0.49 /
  2.13 m, its lowest 0.67 / 2.48 m (both biased low: a cellar ramp, a yard). The p90 is the buildings on slopes,
  where one flat height cannot match the whole outline.

## The T3 and the network it runs on

- Tatra T3 figures (ČKD pamphlet, unverified): 16 t empty, 4 × 40 kW, ~39 kN, 1.8 m/s² service accel and
  brake, 5 m/s² emergency, 24 seated + 86 standing.
- **The trams run on the city's track graph** (#32; `src/trackGraph.js`, `src/graphRoute.js`, `src/trackPlace.js`): a
  tram's place is an edge of `data/city.graph.json`, the metres along it and its direction, on its route's pieces (the
  line file's `route`); `s` is its view, so the game, the autopilot and the panel read `s` as before. `s` is added up
  from the metres driven, as before: recomputed from the edge's metres it was ~1e-12 m off, which flipped a threshold a
  frame early and moved line 17's seeds 4 and 5 (inside main's spread); added up, they equal main's. At a node the tram
  takes the leg the switch lies in (one against the route stops it at the tip: the wrong switch), and pushes a switch it
  trails through over to its own leg. A switch is keyed by its trunk (an edge end with two or more passes); a route
  request (the contact, IRC, an AI tram within 80 m) sets it unless a tram stands over it. The facing and trailing
  switches and the crossings along a route are read from the graph's nodes and passes: the line files' on all five
  lines (`tools/test_graph_route.py`). A line's two routes share no switch on the five lines, so only the AI trams ahead
  of ours set the switches it meets. Signals, stops and road crossings still come from the line file at `s`: the graph's
  stop points are not the stop rules' (a few metres apart, up to 85 m at Hercovka).
- **A tram's route is its timetable shape's** (#32 step 3; `src/routeFile.js`): `data/city.routes.json`'s edges for the
  GTFS shapes the line's drawn route was made from (lines 17, 22, 23, 37 one shape each way; line 9 a run, L9V2 then L10V3,
  back L10V2 then L9V1, each next shape starting on the edge the last ends on). Their edges are the line file's
  `route` pieces, the metres to 5 mm (the route file rounds to 0.01 m); added up they stay within 0.07 m of the drawn `s`,
  so each piece takes the drawn route's `s` (the world is drawn along it until #31). A shape that runs along part of it
  (L9V2 alone: the first 34 of 83 edges) is driven there; one that leaves it says where, and the run picker lists its
  trips as leaving the built track: in the pinned feed (all its days) 2 trips of line 17 (L17V35), 5 of line 22 and 1 of
  line 23 have a timetable row's first stop and departure but another shape.
- **PID numbers its shapes anew in nearly every timetable; a shape's stops name its way, its ID does not** (#1017, #1183).
  `L10V11` was a 1.9 km pull-out ending at Nákladové nádraží Žižkov in the pinned feed (21 Oct – 3 Nov 2026), runs
  Řepy → Ďáblice in the feed of 17 December and is `L10V2` in the feed of 19 December: of 19 December's 5,254 trips the
  two feeds give 2,019 the same ID, all of them the same stops. Taken by ID, 95,132 of the 192,345 tram trips the alpha
  host's pack gives for 2 December – 1 January drove another route than their own and 26,673 had none. No two of the pinned
  feed's 574 shapes have the same stops, and each of the pack's 376 shapes (of 619) with a pinned shape's stops runs its
  line within 0.7 m, the pack's rounding. So `src/dayRoutes.js` gives a shape the file route of its line with its stops,
  under whatever ID (172,207 of those trips, without the new keys of `data/city.routes.json` too), where the shape's
  points run its way (`sameWay`), and matches every other shape over the graph in the page (`src/routeMatch.js`, a port of
  `tools/graph_routes.py` and its `di_network.py` Match, in a worker): all 192,345 get a route, 12-112 shapes a day
  matched, a day's first reading 0.3-1.4 s. Against `tools/graph_routes.py` run on three of those days alone, the 209
  routes matched in the page are the tool's. On the pinned feed the port gives all 574 routes as the file has them, turns
  and loop legs included; from lat/lon through the file's `frame` 23 of them end 0.1 m off, a stop's s rounding to the
  next decimetre (`tools/test_route_match.py`; 20 ms a shape at the median, the tool 0.5 s).
- **Every tram trip PID gives has a shape** (2026-12-19): none of 16,252 in the pinned feed is without one, nor any of the
  127,932 trips of every mode in the alpha host's pack of 2 December – 1 January. A feed a player loads may leave one out,
  or draw one where the city has no track: such a trip takes the file route of its line with its stops, else one made from
  their order (`src/routeMatch.js` `stopsRoute`, #1017), the shortest way trams run over each stop's track. From the order
  alone 550 of the pinned feed's 574 shapes and 599 of the pack's 619 come out on their known route's edges, and every other
  on them up to another loop or platform track at an end (241 m at Ústřední dílny, 92 m at Olšanské hřbitovy, 12 m at
  Libuš, 3 m at Vysočanská). A stop's sign (`city.routes.json` `signs`) is preferred, not binding: at Kubánské náměstí,
  Lazarská and Březiněveská it lies on a track with no way to the next stop, which left 22 and 15 of them without a route.
- **The T3's electric system** (#351): `src/tr37.js`, `src/electric.js`, read from ČKD's manuals in
  `docs/research/prazsketramvaje/t3-accelerator.md` § 9. Nothing but the pilot motor moves the accelerator, the relay in
  every mode. The wire's resistances and no-load voltage are assumed; nothing found measures them.
- **How the autopilot drives it** (#351): to a stop or signal it drives until coasting 8 s meets the braking curve, then one curve to the
  point at 0.85 of what step 5 gives, at most 1.0 m/s² (on wet leaves half the grip, 0.74 on the level, less half a downhill's pull;
  to a lower limit less the whole pull, as nothing takes a slide there that the track brakes take at a point), with the steepest downhill to it counted, for
  the coast as for the curve; no crawl and no drive pedal once braking or while coasting in over the drive's target (`tools/headless.py
  --checks stops`, `tools/test_drives.py`). Every lower limit ahead has its own curve: the one that binds first at 0.7 m/s², which the
  desk shows, hid a 48 km/h limit behind a 10 km/h switch past it, and it came in 3-5 km/h too fast (#733, `limitsAhead`). The pedal to the floor only past what step 5 and the gradient make. It pulls away at up to
  1.0 m/s², on step 3 below 20 km/h on the level unless step 3 cannot make it (a full car), and at up to 1.2 m/s² above 20 km/h (step 4).
  Once it let go it coasts down 1 m/s under the speed it holds before pressing again (a fifth of the speed in slow streets, #502;
  0.35 m/s on a climb). A turn the drive pedal must make before a point is a limit of its own, from which the 1.5 s without the brake still leaves the
  point on its curve; only where the limits have it pass the contact faster than the button works coasting (≈19 km/h).
  Smoothness costs the timetable quickly: 4 % slower took line 22's late penalty from 17 to 509, so `stops` counts it too. The button works only
  below ≈19 km/h, so a turn under a contact just before a stop or inside a switch's braking is a limit of its own, 15 km/h, or the tram goes the wrong way.
  A light brake step lifts the accelerator (29 → 34 at 19 km/h, step 1), so holding a limit, or up to 0.6 m/s under it where a lower
  limit's curve begins, it coasts through a diverging contact rather than brake for less than 0.6 m/s over it: at Anděl that brake step had
  the drive pedal make the turn 22 m before the stop, 7.8 m short on the track brakes; the switch's 15 km/h just past the stop begins 2 m
  before the contact.
  **A contact to coast under on a climb** (#1623). Up 68 ‰ a coasting tram loses ≈0.7 m/s each second, so from a slow start it
  stalls before the contact if the drive comes off as early as on the level, and the drive that then comes back throws the switch.
  The drive comes off only once the tram rolls past the contact from there; a curve counts, R 20 m holding it as 15 ‰ do. Behind
  something that moves it stands far enough before the contact to gather that speed (≈4 m up 68 ‰, ≈2 m on the level), also where it
  could close up to 6 m past the contact but would come to it on the crawl. Stood closer, it cannot coast through: it stops before
  the switch, or at the stop between (63 of the routes' 266 contacts have one), and sets it back with the switch iron, and the run
  goes on. Held further back by a tram or a red signal, it draws up first
  (`src/cityStep.js` `_work`).
  The crawl on main was held by drive pulses 1–2 m short. Behind something that moves it may drive and crawl, under that curve
  all the same: a car crossing just past a stop puts its stopping point 6 m short of the stop, and forgetting the stop for that
  second brought the drive pedal back uphill.
  **One brake press into a stop** (#502). The fade below ≈9 km/h
  (steps 1–2 to nothing, step 5 handing over to the shoes) was handled by the last metres' rule, but only while the pedal was down.
  Where the plan found it would roll in by itself it asked to coast, and the foot came off: 2–3 m out at 3–6 km/h and on again to
  stand, or off at 11–12 km/h after step 5 and on again 6 m out. Now, braking with a stop or a signal ahead, where it would only
  coast, the foot stays on step 1 (spent below 9 km/h, so it rolls as if coasting), where step 1 does not stand it short and the stop's
  braking begins within ≈3 s. The brake let off and pressed again inside an approach (`stops` pulses, seeds 1–5, against main at
  609a4bc): line 9 15 → 2.6, 17 9 → 1.6, 22 10 → 1, 23 1.8 → 0.6, 37 7 → 1, the stops as precise. A separate braking for a tram, a car
  or a lower limit 75–150 m out, then a coast, stays: the drivers coast there too.
  So does a separate braking for the switch button before a turn's contact close to a stop (#627, PR #631): from the 20 km/h street
  the first brake step lifts the accelerator over the button's 30 (step 1 holds it at 30 only up to 17 km/h), so the tram slows to
  15 km/h 2 s before the contact, coasts through on the button and brakes again for the stop; at Anděl one press more in four of five
  seeds (accepted as fair use for the switch contact, easier with radio-controlled switches: maintainer, #627).
- **Real rides, and how far to follow them** (#351, PR #363): GPS of four rides on line 23 from the maintainer, read from the speed with the
  gradient and the running resistance taken out: car 6921 Lazarská to Královka and car 6312 Královka to Bílá labuť on 2026-10-31,
  T2R 6004 and T3SUCS 7290 on the diverted route on 2026-11-07, the last with a phone's accelerometer for 11 minutes. The drivers
  coasted 38–48 % of the distance; before a stop the drive came off 81–124 m out at 28–35 km/h and they braked the last 22–43 m from
  21–25 km/h at 0.67–0.86 m/s² (p90 0.9–1.1). The accelerometer counts ≈ 6 presses of the drive pedal a km, each ≈ 6 s at ≈ 1 m/s²
  (peaks 1.3, p90 1.7), braking at 0.7 (peaks 1.0, p90 1.6); the GPS reading of the same 3.3 km counts 7.3 a km. The phone's Y axis
  reads the tram's acceleration 1:1 once its zero is taken at each stand (it sat 0.15–0.34 g from the tilt and the stop's
  gradient); its file is named when it was saved, not started. Pulling away on the level the autopilot is about as quick (0.91 m/s² net
  to 30 km/h against 0.51–0.80 on the October rides, the T2R 1.05); where it reached 25 km/h later it was holding a limit on the way. Moving, the rides were up to 10 %
  quicker than the autopilot, a third of that on the climb to Královský letohrádek, where our limits end later after each slow
  spot (#211). The maintainer (#351): the drivers went a bit milder on a heritage ride, erring towards delay over keeping the
  timetable, and our speed limits are inexact and held longer after each curve, so the comparison is rough and the autopilot
  may lean a bit faster where it makes sense, braking later as a real driver does. Driving with the zrychlovač is about wasting
  little power: few našlápnutí, each used hard so that little burns in the resistors and momentum is kept, and time saved by
  coasting under the limit.
- **Which steps the drivers use** (#351): the phone on T3SUCS 7290, zeroed at a stand, reads the traction's acceleration whatever the
  gradient, as the model's on the level. With 40 passengers the model's drive steps 1–5 give 0.51 / 0.75 / 1.01 / 1.29 / 1.59 m/s² up to
  30 km/h (falling above as the field weakens: 0.89 / 1.12 / 1.30 on steps 3–5 at 35 km/h) and the brake steps 0.33 / 0.59 / 0.77 /
  0.93 / 1.11. The phone read 0.95–0.99 pulling away to 20 km/h (step 3), 1.21–1.29 from 20 to 40 km/h (steps 4–5), and braking
  0.81–0.85 below 30 km/h, 1.06 from 30–40 (steps 3–5); whole stops from 20–40 km/h averaged 0.95–1.10 on the phone and the GPS.
  All the recorded cars have the same TR37, differing mostly by tuning and wear between depot servicing (maintainer, #351).
- **The ride of 2026-11-08, and the presses per stretch** (#396): GPS of T3SUCS 7122 westbound from Jindřišská to Pražský hrad and of
  T3 6921 eastbound from Pražský hrad to Bílá labuť (then on a diversion), and on 6921 a phone held in the hand for two parts (down
  Chotkova from Královský letohrádek; Národní třída to Vodičkova). They approach the stops as rides 1–4: coasting 36–45 % of the distance,
  the drive off 110–124 m out at 29–35 km/h, the last 32–55 m braked from 24–25 km/h at 0.71–0.72 m/s². The maintainer counted 7122's presses
  from zero, drive + brake: 38 + 19 to Pražský hrad, 2–3 + 1–2 a stretch on the level, 12–13 + 2 up the climb to Královský letohrádek
  (the maintainer: an experienced driver knows where to drive to get the most of each press between stops; only traffic adds
  presses). The GPS estimator reads 44 + 25 there: about a press a stretch too many, and fewer
  up the climb, where a press that only holds the speed does not show. A hand-held phone's zero drifts by 0.4–0.6 m/s² between stands,
  so its levels are taken from the GPS and the gradient, and it shows the shape within a second: a drive from 0.8 m/s² or more ends with
  a drop to coasting within 0.1–0.2 s (5.4–8.3 m/s³), where the model's falls at 1.5–2.4 m/s³ over 0.3–0.7 s, the autopilot stepping
  back through step 1 (T3SU-03 p. 4; the maintainer: some zrychlovače jerk harder at the end of the drive). The model's car has the sharp
  end too: let go at once, the damping resistors come back in over 2 × 0.1 s and the line contactor opens (`src/tr37.js` `dampStep`,
  assumed), and coasting holds the preparation current (40–90 A on a T3SU, DPP's accelerator exam). So the drivers lift off a high step
  at once, against the manual's step back (the driver rather than the tram, the maintainer suspects); the autopilot keeps the
  manual's way. The DPP textbook and the web say nothing more. The recordings: `raw/reference/rides/` (snapshot 2026-11-09r). The autopilot on the same
  stretches (line 23 built westbound for 7122, seeds 1–3) pressed 63 + 45 westbound and 80 + 59 eastbound, where 6921's GPS reads 46 +
  39; besides traffic, from holding a speed on gradients and driving down descents.
  With #396 (a switch contact far ahead no longer hides nearer limits from the drive's target; coasting into a lower limit as into a
  point; no drive pedal down a descent where coasting gets there; brake step 1 held down a descent where it barely slows): down
  Chotkova 4.7 + 10 (main 8.3 + 17). On the five lines, dry, seeds 1–5: drive presses −4 %, brake applications −13 %, the wire's
  energy −4 to −10 %; the mean delay +18–28 s on lines 17, 22 and 23 (inside main's seed spread), the late penalty outside it on
  lines 17 and 23 (19 → 78, 7 → 25). Holding a drive step to 0.6 m/s over up a climb pressed more and ran later; holding brake step 1
  down every descent to 1 m/s under ran line 23 40 s later. On W2's data (73c2a32): brake applications −6 to −18 %, the wire's energy
  −4 to −11 %, the late penalty outside main's spread only on line 23 (11 → 63); the maintainer took the fewer presses for that,
  the timetable's part being #242.
- **The rides of 2026-11-11** (#500; `raw/reference/rides/`, snapshot 2026-11-12r):
  - **The recordings:**
    - T2R 6003 (5.7 km) and T2R 6004 (5.1 km), TR37, on line 23's diverted loop (Václavské náměstí, Masarykovo nádraží, Těšnov,
      Vltavská, Dlouhá třída), each with a phone lying still for the whole ride.
    - T3M 8088 on line 37 from Strážní toward Palmovka, the phone in the second car.
  - **Reading the phone:**
    - The phone's clock is the file's save time less its length; the GPS acceleration fits it within 3–13 s.
    - The forward axis is fitted per part where the gravity vector holds still, which catches the phone moved once mid ride
      (r 0.80–0.97 against the GPS; 6003's first 207 s 0.44, left out). The zero is taken at each stand.
    - Phases: drive over 0.20 m/s², brake under −0.25, for 1.5 s or more.
  - **The two T2R drivers** (6003 / 6004):
    - presses: 5.8 / 7.6 a km;
    - coasting: 67 / 54 % of the distance;
    - drive level up to 30 km/h: 1.0 / 1.2–1.3 m/s² (the model's steps 3 / 4 with 40 passengers);
    - braking below 20 km/h: 0.5 / 0.9 m/s² (steps 2 / 4);
    - approach to a stop (medians):
      - the drive off 163 / 97 m out, at 26 / 27 km/h;
      - the last braking 30 / 54 m from 21 / 32 km/h, at 0.54 / 0.68 m/s² (GPS).
    - A drive of 0.8 m/s² or more ends within 0.25–0.3 s at this 0.5 s smoothing, as in #396.
  - **Against the autopilot on the four stretches line 23 shares, Vodičkova to Bílá labuť** (dry, seeds 1–3):

    | | 6004's run, presses (drive + brake) | autopilot's |
    |---|---|---|
    | Vodičkova to Václavské náměstí | 67 s, 1 + 2 | 39–70 s, 2–4 + 1–4 |
    | to Jindřišská | 94 s, 2 + 2 | 55–60 s, 1–4 + 1–3 |
    | Jindřišská to Masarykovo nádraží | 76 s, 4 + 4 | 91–155 s, 8–9 + 3–4 |
    | to Bílá labuť | 95 s, 4 + 4 (6003: 81 s, 1 + 3) | 73–79 s, 6–7 + 4–5 |
  - **Jindřišská to Masarykovo nádraží, traced** (#502, seeds 1–3 on main at 609a4bc): our limits allow 74 s. The time
    over that is a red at the junction 237 m out (21–27 s held in two seeds of three) and the timetable's 180 s stop to stop:
    with 110–165 s in hand, the mild driving took the 15 km/h limit after the stop to 9 km/h and the 20 before Masarykovo to 15.
    The presses came from holding those speeds up 5–13 ‰: a press each time it sagged 0.35–0.5 m/s, 3–4 in each zone. 6004
    pressed once in each and let 15 sag to 12 and 20 to 16. Since #502 the mild driving keeps 20 km/h (a lower limit its own
    target) and the hold sags a fifth of the speed (0.35–1 m/s): 6–7 presses there where traffic leaves it alone, and a car on
    the track or a stand at the red adds a press each.
  - **The T3M on line 37** (front 23 m ahead of the phone):
    - **The trip:** it left Vozovna Žižkov 50 s after the game timetable's 08:20 (trip 17; the maintainer: assume the same trip or a
      delayed one, never an earlier one), Ohrada +107 s, Krejcárek +171 s.
    - **Running times:** 84 s to Ohrada (timetable 60, the autopilot 60–62). To Krejcárek 164 s, 68 of them standing at the
      junction past Ohrada (timetable 120, the autopilot 103–110 with 7–8 brake applications).
    - **Over our limits:**
      - 19.7 km/h over Ohrada's crossings (15; 1.31 times, under the derailment's 1.5);
      - 46.9 in a 43 curve;
      - 54–58 where 50 is posted and 63–67 where 60 is posted, about 200 m down toward Krejcárek;
      - 29.4 where 25 is posted before Palmovka.
  - **T3M 8088 again on 2026-11-12** (the phone at the end of the second car, the front 31 m ahead; snapshot 2026-11-12s), to compare:
    - **The trip:** the same one (trip 17): +50 s at Vozovna Žižkov, +110 s at Ohrada, +201 s at Krejcárek. To Krejcárek 197 s, 87 of
      them standing at the junction past Ohrada.
    - **Down toward Krejcárek the sign says 65, not OSM's 60** (the maintainer, with a photo of the sign, 2026-11-15:
      at the place of OSM's 60). OSM tags this track
      (way 412908226) 60 and the other direction (way 334167230) 65. This ride's top was 60.7 km/h; the day before's 63–67 was
      within the 65 but for 67.2. The game posts 65 there from `data/truth.json` `postedSpeeds` (#612): `tools/osm_speeds.py`
      reads a way's posted speed there over its `maxspeed`, and says when an extract tags the same (the maintainer changed the
      tag in OSM on 2026-11-15; the snapshot's extract is of 2026-11-04).
    - **Where the limit rises from 50:** both rides ran 53–57 km/h (medians 53–54) 50–100 m before the sign, where 50 still holds:
      the drivers pick up speed as the sign comes into view.
    - **The rest:** 21.4 km/h over Ohrada's crossings (our 15; 1.43×, under the derailment's 1.5×), 46.4 in the 43 curve, 28 where 25
      is posted before Palmovka, and 18.4 over the 15 restriction 38 m before Palmovka.
- **Driving to the timetable** (#242): the time in hand to the next stop sets how it drives. That is the stop's timetable
  time, less now, less 1.3 times the quickest run there at the limits, less a 15 s dwell.
  - **Up to 10 s in hand it catches up.** The target is 0.2 m/s under the limit, and brake step 1 holds down a descent only to
    0.6 m/s under. At a 15 km/h limit, 0.4 and 1 m/s held it at 10-14.5 km/h, where the drivers of two line 23 rides held 14-16
    down Chotkova (#431). Within reach of a turn's contact the target keeps 0.4: 0.2 under Anděl's 20 km/h put the accelerator
    at 31 coasting, over the switch button's 30.
  - **Over the next 30 s it grows milder:** curves as at 0.8 m/s², 0.4 under the limit, the 1 m/s hold, the target up to
    10 km/h under but never under 20 km/h (#502), coasting up to twice as long, braking a quarter softer, saving power (maintainer, #242).
  - **Against main at 973726c** (with #451's curves; stops check, seeds 1-5):

    | line | arrivals within ±30 s | mean delay | drive presses |
    |---|---|---|---|
    | 9 | 40 → 47 % | 52 → 44 s | +7 % |
    | 17 | 6 % → unchanged | 116 → 96 s | −7 % |
    | 22 | 4 → 29 % | 160 → 75 s | −6 % |
    | 23 | 8 → 19 % | 116 → 74 s | −15 % |
    | 37 | 54 → 61 % | 44 → 37 s | unchanged |

    Energy from the wire is 0-2 % lower on every line.
  - **In other weathers** (`--checks autumn,rain,winter`): wheel spin, slides and sand stay within a few per cent of main's,
    and the delay falls in all three.
- **Where line 17 loses its time** (#460; the `stops` check, seeds 1-5, main at f4d03d2; per stretch `arr`, `dep` and the run's
  `depOnTime`): it departs 93 s after the timetable on average, within ±30 s of it at 8 % of the stops. The delay is the timetable's:
  - **The GTFS has whole minutes only** (all 40,116 departures of 2026-10-21 at :00). Levského and Sídliště Modřany, 258 m apart, share
    a minute in all 77 trips, so the run is 43 s late at its second stop and leaves it 50 s late. That is on purpose, to leave as
    soon as possible and catch up at later stops (maintainer, #621): left as it is.
  - **Sídliště Modřany to Přístaviště is 60 s a stretch**: twelve stretches of 286-733 m at 50-65 km/h (65 where OSM has 70), eleven of
    60 s and Nádraží Modřany's 120, 780 s in all, where the quickest run at our limits takes 665 s before any dwell. A 700 m stretch
    from stand to stand takes a T3 ≈57 s at 1.2 m/s² up and 1.1 down. The departure delay grows from 44 s at Modřanská rokle to 158 s
    at Dvorce, and Hercovka's 60 s for 888 m adds 64 s more.
  - **The centre gives it back**: 120 s for 420-470 m from Jiráskovo náměstí to Právnická fakulta and 240 s to Strossmayerovo náměstí.
  - **Our run against the quickest at the limits** (seed 1, 3312 against 2351 s): 407 s standing at stops, 88 s standing for trams,
    signals, obstacles and cars, 170 s braking more gently than the quickest's 0.9 m/s², 257 s over 2 m/s under the limit (most of it
    the last 20-90 m into stops, rolling in at 13-15 km/h after a switch's limit), less 80 s pulling away harder than its 0.8. Rolling in
    only within `coastT` instead of 15 s moved nothing: 93 → 97 s, inside the seeds' spread.
  - **By D 1/2's window** (§ 16, PPS Q51: 0-59 s late from the first stop, 0-179 s from the others, `depOnTime`) the departures are on
    time at 97 % of the stops on line 9, 94 % on 17, 91 % on 22 and 100 % on 23 and 37. Within ±30 s of the timetable (`arrOnTime`,
    #242's measure): 44, 8, 21, 21 and 48 %.
  - **The autopilot keeps catching up to the timetable's minute; D 1/2's window is for the score only** (maintainer, #621).
    Real timetables are tight; signals, their placement and the controller's tuning can improve the game's timing in later
    milestones.
- **Running resistance** (`src/tram.js`): 650 N a car, 28 N a car per m/s and 4.2 (0.7 + 0.3 × cars) v² N of air, plus a curve's; gravity
  m g sin θ on the mass alone, the turning parts (2.4 t a car) only in the inertia. Coasting with the preparation current, one car with 40
  passengers slows at 0.067 / 0.077 / 0.090 / 0.110 m/s² at 15 / 25 / 35 / 47 km/h on the level; the phone on 7290 read 0.090 / 0.100 /
  0.089 / 0.090 coasting (p25–p75 0.05–0.15), so the totals agree and the model's rise with speed is not settled by one ride.
- **The track brakes** (#351, `src/tr37.js` `trackPull`, `trackMu`): four ČKD FC33 magnets a car, two a bogie, 60 kN attraction each, fed
  from the battery (T3SU-22 p. 1, T3SU-02 p. 1, T3SU-13 p. 1). The rear bogie's come on at the pedal's first stage past parking, both bogies'
  with the pedal on the floor (the DPP T3 textbook p. 5). Their friction on the rail rises as the speed falls: 0.10 at 70 km/h, 0.12 at 40,
  0.16 at 20, 0.20 at 10 (a tram's curve, TU Dresden's braking lecture 2020/21, slide 97). The pedal on the floor then stops an empty car
  from 42 and 50 km/h at 2.6 m/s² and one with 40 passengers at 2.35, from 2.2 m/s² at 40 km/h to 3 below 15 (4.2 at the end, empty).
  A T3 measured at VUT Brno stopped at 2.85 and 2.65 m/s² from 42 and 50 km/h (Krychtálek 2010 p. 26, the load not given); ČKD's
  informative figure is 2.3 (T3SU-26 p. 5). With a flat friction of 0.1 it had been 2.24 at every speed. They are for danger only
  (D 1/2 § 34.4: when service braking cannot avert it; the textbook: "jen v případě nebezpečí"; the maintainer: in an emergency only, a
  walker or a car appearing in front of the tram, or wet rail where it cannot stop otherwise). The autopilot
  takes them only for a walker, a car or an obstacle in the way, or where the grip is under 0.25 or the wheels slide. A stop, a
  signal, a junction or a tram ahead on dry rail gets step 5 at most.
- **The load** (#351, `tools/headless.py --checks load10,load90`: the stops run with the passengers held at 10 % and 90 % of the
  capacity): a full car's plan brakes gentler and longer, as step 5 gives less over the mass (since #249 the hold moves the mass only:
  the exchanges at the stops are the passengers' own, with their own count; before it boarding slowed over 75 %). A full car
  pulls away on step 4 where step 3 cannot make 1.0 m/s² (on step 3 it made 0.8). At 90 % against 10 %, lines 9, 17, 22, 23 and 37
  (seed 1, line 23 seed 2): +79, +320, +302, +206 and +142 s to the terminus (main +4, +263, +240, +46, +50 s); the departures' mean
  delay 99, 308, 251, 214 and 91 s at 90 %. The full car ends within 30 s of main's on four lines, the empty one 3–63 s ahead of
  main's. Line 23's full car came down Chotkova 16 s behind main's and waited a whole cycle (108 s) at the signal main's passed. A
  run's length also moves 35–223 s from seed to seed, as the traffic reshuffles.
- **The passengers at a stop** (#249 step 2, `src/passengers/consist.js`): each car runs the passenger lab's boarding controller
  (`src/passengers/boarding-state.js`) on the T3's saloon (`assets/passengers/t3-saloon.json` from `tools/saloon.py --game`: 24 seats
  and 81 standing places, 105 shown a car, the maintainer's choice; the floor behind the cab's partition by the front door
  is open floor, by the maintainer too: the lab took the cab's control panel by its box for a fixture there, and the front door
  keeps both its streams both ways), and the game's counts are theirs. A passenger is
  aboard from the head of the entry steps in to their foot out; the counts, the score and `st.waiting` / `st.alight` change
  there; the autopilot closes the doors once the doorway is clear (#942, below *No dead time at the doors*; until 2026-11-30 once
  the last one was across). How many alight is drawn as before (`alightFrac`);
  who alights is the nearest to a door by walking (the maintainer's rule), the counted ones (above the 105, up to the crush load of
  160) first, from the doorways. Those waiting go to a door near where they stand and wait beside it (below, *Beside the
  doors*; before 2026-11-29 the queue formed in front of the doors of the car with the most room), two streams a door, those
  alighting first at each door. About one boarder in five wishes to stand though seats are free (`STAND_SHARE`, from the
  passengers' own seeded stream: the rules' and the traffic's draws are as they were); a seat freed by a door whose exchange is
  over goes to the nearest standing passenger who wants to sit, at 0.8 m/s round the others, also while driving. Doors closed
  during the exchange: who is on the steps finishes the way, the rest of the queue waits at the doors and gets on when they open
  again (since #869; before, it was dropped from the stop and never got on), 15 points off each, once a person (`leftBehind`,
  `pax.outside`), and goes home if the tram leaves (`_finishStop`); those not yet on the steps out get off at the next stop
  (`cantAlight`, as before). The exchange took 3.3 people a second a car before
  (a 15 out / 20 in two-car exchange in about 5 s); now its time is the queues': on line 22 (seed 1, 38 stops) 2.6–15.8 s, mean
  10.3 s (line 17: 10.0 s, at most 14.9 s), with the doors' 2 s to open and 3 s to close about 15 s a stop. Their cost on line
  17's drive (seed 1, 102 748 steps): 1.1 s in all, 0.011 ms a step, 0.1 ms at the 99th percentile, 5.3 ms at most (one step).
  The departures' mean delay (seeds 1–5, against main at 573d129): line 9 45 → 71 s, 17 117 → 186 s, 22 92 → 187 s (on time by
  D 1/2 0.91 → 0.50), 37 41 → 82 s; line 23 inside main's spread (its exchanges 16.5 s on average). The maintainer: keep the
  queues' time; the drive between the stops is its own matter (most of the delay is there on arrival).
- **Ready at the doors** (#249 step 4; the maintainer: those getting off are often ready to go once the doors open, and
  boarding often starts before the others are out). Before,
  those alighting stood up when the doors opened: on line 17 (seed 1) a door's last alighter was out 5.7 s after the doors
  opened (median 5.7), and its boarders went up from 5.3 s; a door where nobody alighted boarded at once, so in 48 of 133
  boardings the car's other doors still had alighters walking to them (a door's own boarders never began before its
  alighters were out). Now, 100 m (120 m until 2026-11-29, below) before a stop the tram drives towards (`READY_DIST`, moving), the alighters are chosen as
  arrival would choose them (`consist.ready`; the same ones alight there) and go to free doorway places of the doors they will
  leave by, one a door every 0.8 s at 0.8 m/s, round the others; from a seat they stand up first. A doorway place is its
  door's, so they go out through it and first; boarders at that door wait for them. Those with no free doorway place or no way
  stay where they are; one still on the way when the tram stops alights from where they get to. The 120 m, measured as the maintainer
  asked (how far out they must start moving with the tram braking on the highest step from 50 km/h): getting ready takes up to about 10 s (two cars, 38 % alighting, the most `alightFrac` draws, seeds 1–5: 4.3–5.8 s
  at 30 aboard, 8.0–8.3 s at 60, 8.2–9.9 s at 100, 8.1–9.3 s at 140; at 180 and more the doorway places are taken by those
  standing, and fewer or none go); the set braking on step 5 from 50 km/h stands after 9.0–11.1 s and 70–84 m (full to empty),
  and covers 69–84 m in its last 10 s, 97–112 m in its last 12 s. With the autopilot on lines 17 and 22 (seed 1, 69 stops) the
  tram stood 15.9 s after the start at the soonest (median 20.5 s), the last one at the door after 8.1 s at most (median 5.7 s),
  nobody still on the way. Line 17 (seed 1): a door's last
  alighter out at 3.3 s on average (median 2.5 s: the 2.2 s down the steps), its first boarder up at 3.6 s; the boardings
  begun with alighters at the car's other doors 60 of 134 (those doors' alighters still on the steps). In `tools/test_consist.py`
  (50 aboard, 15 off, 20 on): out 2.3 s to 6.9 s after the doors open against 3.5 s to 8.3 s from their places, the first
  boarder in at 6.7 s against 8.5 s. Every line, seeds 1–5, against main (f8d8453): the exchange mean 10–11 s → 8.4–9.4 s
  (line 23, one car, 16.4 → 15.9 s), lateness inside main's spread: part of the time is spent at the next signal, whose tram
  call comes 140 m before it (`_runController`), so at a stop before a junction it comes on arrival and the cross street's
  8 s and change-over can outlast a shorter exchange (held at signals: line 9 seed 1 178 → 233 s, seed 2 126 → 180 s, line 17
  seed 4 31 → 72 s; so more brake applies and pedal changes). Ready turned off, the branch repeats main's run exactly.
  100 m since 2026-11-29 (the maintainer: "to go to the doors at 100 meters before the stop"): with the autopilot on every
  stop of lines 17 and 22 (seed 1, 70 readied) the tram stood 9.2 s after it at the soonest (medians 18.9 and 18.2 s), getting
  ready took 10.1 s at most (medians 5.3 and 5.7 s), everyone at least 7.2 s before the tram stood; nobody still on the way.
- **Beside the doors, out straight, along the platform** (#249; the maintainer, 2026-11-29: those getting off went too far,
  "often going to the road", and came back; "they should keep walking within the platform or sidewalk area, cross the road
  only when getting off at vienna/street level type of stop"; those boarding "come to the doors as soon as the tram stops and
  stand aside the door, making room for passengers getting off first"; those getting off "go straight out for couple steps").
  A stop's band (`stop.band`, `src/platformRules.js` stopOf, m right of the track): our OSM platform from its inner edge to the
  survey's outer one, a Vienna-type stop's sidewalk 2 m from its kerb, a stand-in's 1.5-4.1 m, else 1.5-3.9 m (the survey's
  platform; OSM's narrowest width); `stopWalk` gives the lane those off walk along (on the platform 1.4-2.2 m in from its inner
  edge and 0.55 m short of the outer; 0.9 m past a Vienna-type kerb) and the deepest row of those waiting (0.35 m short of the
  outer edge and 0.45 m short of the lane; on a Vienna-type stop's road 0.5 m short of the kerb). The stop's crowd stands in
  the band (`crowdPlaces`, the same draws: it stood 2.4-4 m off the track at every stop, on the road at a Vienna-type one and
  past a narrow platform's edge). When the tram stands, each of them boarding goes to the door nearest where they stand, or the
  next where its queue is longer (`_boardCrowd`, `DOOR_PICK`: 1/1.3 s a metre against 1.5 s a person bound for it before them;
  before, the car with the most room, and the figure ran up to 19 m from its place to a door it did not choose and jumped onto
  the steps), from that place at 1.3 m/s, to their side of it (`sideChannel`), and waits beside it (`ASIDE`): rows 0.57, 1.17
  and 1.77 m from the platform's edge as deep as the band allows, from 0.95 m beside the door's middle every 0.6 m, at most
  halfway to the car's next door, facing the door; in turn each steps in front of their stream, 2.0 m out, and up. Those off go
  straight out of the door (`GAME_PACE.out`: to 2.72 m from the car's middle, the egress the boarders wait for, as many planner
  steps as the lab's sidestep, then 3.1 m), then along the lane to the platform's nearer end, gone there; at a Vienna-type stop
  across the car lane and along the sidewalk 2 m past it. Measured with the autopilot (seed 7, 31 stops of lines 9, 17, 22, 23
  and 37 sampled every 0.2 s), main → branch: boarders standing within 0.75 m of a door's middle 11-531 samples a stop → 0;
  the alighters' farthest point up to 2.3 m past the platform's outer edge → at least 0.39 m inside it, all of them walking back
  over 0.5 m → none; at Vienna-type stops (Orionka, Vinohradská vodárna) they end on the sidewalk (5.6 and 4.8 m off the track)
  where none reached it before; a boarder's jump onto the steps up to 19 m → 0.16 m; the exchange (arrival to the last one
  across) 0.6 s longer on average (-4.2 to +4.3 s): longer where a boarder walks from their place (one waiting at Chmelnice:
  3.3 → 7.6 s), shorter where one now goes to a door with nobody getting off (Ohrada, Palmovka 8.7-8.8 → 4.6 s). They walk to
  the door's front at 1.3 m/s, as to their place (the lab's boarders walk to the steps at 0.95 m/s): the every-line compare
  found an exchange of 47.6 s at Černý kůň (line 17 seed 2), where our tram stood 34.6 m short of the sign behind another
  and the 23 waiting by the sign walked 8-32 m back to it; 38.3 s at 1.3 m/s (on main 13 s: their figures jumped there).
- **The first stop and those waiting for other lines** (#249, maintainer). A run from the line's first stop, its
  terminus, starts empty and nobody alights there; from any other stop it starts with 10-35
  aboard by the time of day, as before. Where the run continues as its next line (line 9 as 10 at Nákladové nádraží
  Žižkov), those aboard may stay: the stop's share
  alights as anywhere, where before everybody did. Those waiting for other lines (`ambient`, drawn only, they stay when we leave) stand only where other lines stop:
  the draw times the other lines (the platform's `lines` less the run's own) times 3 (6 in the centre) times the demand;
  none at a stop of our line only (line 9 with its 10: 6 of 60 stops, 17: 6 of 37, 22: 4 of 39, 23: 4 of 18, 37: 0 of 20),
  the mean at demand 1 5.4 → 5.2, 4.8 → 3.0, 5.7 → 5.8, 5.8 → 8.5, 5.0 → 2.9. The platforms' `lines` come from the
  timetable's `route_stops.txt` (`tools/build_line.py`), which lists each line's pattern in the feed's two weeks (2026-10-21
  to 11-03) with that time's diversions: lines 22 and 23 skip Pražský hrad and Královský letohrádek there (23 also Pohořelec,
  via Hládkov), line 17 runs by Myslíkova, so those stops list only the line file's own line (our line is always added).
- **Those coming while the tram stands, and one figure from the run to the seat** (#249, maintainer: waiting for the
  departure time then shows more people getting on; no waiting for walkers past it; the runner keeps one figure). From the
  tram's arrival at a stop until it leaves, people come at the rate of those who wait for a tram on the mean (`stop.come`:
  4, in the centre 11, at request stops 0.45 of it, times the demand by the time of day) over the line's headway at that stop
  (`_comeTo`: the trip before ours in the timetable, else the one after, held to 3-30 min; the timetables' gaps run 4-20 min
  on lines 9, 17, 22 and 37, 24-60 on 23), as a Poisson stream from a seeded stream of their own (`comeRand`, seed ^ 0x249c),
  so the passengers', the rules' and the traffic's draws stay. Each walks in at 1.2-1.5 m/s from the platform's back or front
  end (`platformEnds`: the OSM platform, else the crowd's 26 m behind the stop point to 2 m past it) to the door nearest that
  end, along the stop's walking lane (`stopWalk` `lane` ± 0.2 m, behind the rows of those waiting, where those off walk; at a
  Vienna-type stop along its sidewalk; #942, until 2026-11-30 along the edge, 1.9-2.3 m right of the track, through the first
  waiting row). Once within 2.5 m of their door along the platform with its doors passable (`JOIN_D`) they join its queue from
  where they are (below, *No dead time at the doors*); with the doors shut they walk on to the door and wait there.
  One who sees that a walk would not reach the door 2 s before the departure time (the tram past it: now) but a run at 3.4-4
  m/s would by 8 s after it runs (the maintainer: runners are those who see the tram and have time to catch it, not ones
  appearing out of nowhere); the late runners drawn per stop (C14, 0-3 at
  35 % of the stops, a penalty of 15 each left behind) are drawn no more, their draws kept so the stream stays. The tram ready
  to leave (`st.readyAt`: its time come, nobody at the doors, the doors open), those running then are waited for: the
  autopilot keeps the doors open for them (`runnersFor`), not for those walking or setting off later, and each who gets on is
  5 points (`WAITED_FOR`, at the stop's end) against the departure's lateness, a trade-off for the player; the lateness scores a band (0-60 s late +40,
  to 180 s +10, then -1 per 6 s). One the tram leaves walks on to where their door was and waits there, without a penalty
  (some really do run and miss it, and the driver is right to leave). A walker or runner keeps
  their look (`look`, the figure's person number; `model`, the box figure's shirt) into the passenger core: the core's boarder
  carries `who`, queued at once (`board`), and its figure
  (`src/passengerView.js`) has their key, number and shirt and walks on from where they stood. Before, the boarder was a new
  person at the queue (a number from the car and its index, a shirt by it). Those who alight walk off along the platform
  (above; before 2026-11-29 from about 6 m off the track back to a lane 2.3-2.6 m off it, to 1.5 m past the platform's end).
- **No dead time at the doors** (#942; the maintainer, 2026-11-30). Measured before on autopilot runs of lines 17 and 22 (seed 1;
  every crossing timed, each open door classified every step: busy, free, or idle with people still to cross): the first alighter's
  foot off the steps 2.4 s after the doors were open (median at 144 doors: the exit flow's clock ran only with them fully open, the
  2.2 s down the steps after a 0.2 s walk to the landing); at a door with both flows the first boarder's head of the steps 4.4 s after
  the last alighter's foot off (84 and 112 doors, all 4.3-4.5 s: 0.73 s to the egress point 2.72 m out, 0.74 s from the aside place
  to the door's front, 0.44 s to the step foot, 2.56 s up); the doors closing once the last boarder was on the floor; a door
  needed stood idle 22-23 % of that time (boarders approaching 34-38 %, waiting for the egress 29-30 %, alighters walking inside
  24-30 %). A walker reached exactly their door's middle along the edge and was queued without a position, so the core put them
  at the first aside place 0.95 m to the side: the drawn figure walked on the spot for 0.47 s (0.18 m/s under a Walk striding
  1.2 m, the heading swinging 90° to 188° and back), then caught up at 1.6 m/s. Now (`src/passengers/boarding-state.js`, with
  `aside`): a door's boarders are admitted once its last alighter's foot is off the steps (`outbound`: `outsideAt`; the lab's
  scenarios keep the egress) and walk from where they wait straight to the step foot (`toSteps`, at `a.approach` or the aside
  option's 1.3 m/s); the doors are passable from 80 % open (`src/game.js` `DOOR_PASSABLE`, `_paxDoors`), and while they open
  (`doorsOpening`, `consist.js` `update`) the exit flow's clock runs until one would step onto the stairs (`exit-flow.js`
  `update`), so those in the doorway places stand at the landing when the leaves are there; the doors may start closing once the
  doorway is clear (`consist.js` `clear`, `src/game.js` `doorwayClear`: every boarder past the leaves' line, the lowest step's
  inner edge, `entryLevels[0].zMin` 0.85 m from the car's middle, every alighter past the platform's edge outward; the
  autopilot, the HUD's and the panel's ready lamp; those on the steps finish while the doors close; closing on someone not yet
  past the line costs as before, `shutOn`; the counts stay at the head of the steps and the foot; on a low-floor car they would
  be on the saloon floor at once, the maintainer); one walking or running in joins from where they stand (`_updateRunners`: x
  along the car, z right of it, into the queue) at their own pace (`approach`: a runner's run, drawn running over 2.2 m/s,
  `src/passengerView.js`), with nobody at the door straight to the step foot, else to the next aside place as the crowd does.
  Measured after, the same runs (the branch's traffic diverges from the earlier departures): the first alighter out 2.0 / 1.9 s
  after the doors open; the hand-over median 3.1 s on both lines (the climb's 2.56 s and a 0.53 m diagonal); the first boarder's
  head of the steps 4.4 / 4.3 s after open (5.6 / 5.3); closing starts 1.8 / 2.4 s sooner; the standing per stop 16.1 → 14.4 s
  and 17.0 → 14.5 s (36 and 38 stops; 580 → 534 s and 647 → 564 s in all); the departures' mean delay 148 → 128 s and 132 → 78
  s; a needed door idle 17 % and 12 % of its time (line 17's rest at Pobřežní cesta, where the tram stood away from the crowd
  and 18 walked up to it: the crowd walking in as the tram comes is not done). A walker joins 2.4 m before the door, the core
  creates them where they stand (the drawn offset 0.06 m), and the figure walks one straight diagonal at its own 1.45 m/s to the
  step foot, heading constant, the drawn speed the core's. `tools/test_consist.py`: the ready exchange's first boarder in at
  5.5 s after the doors open (6.7 before).
- **The crowd comes to meet the tram, on the platform** (`src/crowdWalk.js`; #945, #1203; the maintainer, 2026-11-30 and
  2026-12-19). As the tram rolls in (at most 4 m/s, within 60 m of the sign) each picks the door where they would be up soonest
  (`pickDoors`: their walk at their pace, or the door busy with those chosen before them, whichever is later, then `DOOR_SERVE`
  0.85 s; the nearest of all choose first), of the doors that will stand along the platform, and walks there at a pace by the way
  (`comePace`: 1.3 m/s to 6 m, rising to 2.6 m/s, a jog, from 20 m). Its front will stand at the sign, or 2 m behind a tram standing
  before it where our doors are at the stop too; should that change by 4 m, they pick again from where they are. Their places are
  measured along the platform and across it, never from the tram, and the passenger core takes each over only beside their door
  with the tram standing. From #945 to #1203 the core had them from the start, in the frame of the car still on its way: where the
  track bends there they were drawn on the road and slid to the platform with it (by the geometry 138 of 596 stops over 1 m off
  their place, 70 over 5 m, Staroměstská 52 m). At a stop on the roadway they walk along behind the kerb, and cross once the tram
  stands and no car is on their way or coming within 4 s (`src/traffic.js` `wayClear`; a car standing there holds them 10 s at
  most).
- **The front door alone, Dveře I** (#249; the maintainer: the first car's front door alone is opened mostly for the driver,
  as for a switch, or for someone running from the front; those waiting walk to it and get on, those to alight leave through
  it; using it is the player's choice, no points). `U` (the panel's DVEŘE
  I; not Shift+D: the dead-man pedal is a held Shift) opens the first car's front door with the others shut, or closes it; `D`
  (DVEŘE II) then opens the others, it staying open. With it alone open the passenger core sends everyone bound for another door
  to it (`src/passengers/consist.js` `onlyDoor`, `gather`; `boarding-state.js` `redirect`): in the first car the boarders not
  yet on the steps join its queue (keeping the places they reserved) and the alighters not yet set off are planned out through
  it (`exit-flow.js` `drop`: their plans taken from the other doors, whose reservations are rebuilt); the second car's boarders
  are handed to the first car where they stand (x less the 15.04 m between the cars' middles, CAR_PITCH, on a straight platform)
  and walk there as its queue moves up, the same figure (`from`, `src/passengerView.js`); its alighters stay aboard (no way
  through between the cars) until all the doors open or the next stop, and those still aboard when the tram leaves cost 10 each
  as before. Those walking in go to it. Its closing lets go of the rule: those at it wait there. The driver gets out with the
  switch iron by it: shut, it opens by itself (alone), the driver sets off once it is open, and it shuts behind them unless
  somebody waits at it. The
  detailed model draws the first car's front door apart (`src/rigged.js` `poseRigged`'s `front`), as does the cab's frame. The
  autopilot opens all the doors at a stop where it finds the front one alone open. Measured (`tools/test_consist.py`, two cars,
  60 aboard): 24 queued at both cars' shut doors and the first car's 10 alighters through the front door alone in 40.4 s, the
  hand-over between the cars 0.03 m; on line 17 (`tools/test_people.py`) six at the shut doors walk to it, at most 0.11 m
  between drawn steps.
- **The passengers drawn** (#249 step 3, `src/passengerView.js`, `src/people.js`; the detailed model only, whose saloon the core's
  is): a passenger on a car (its floor or entry steps, car-local z under the platform's edge, 1.33 m) is a child of the car's
  model node, in the saloon's frame (+X forward, the figure scaled to the saloon's fit, 0.88 × 1 × 0.84), so they sway with the body
  and are hidden with it in the cab view and drawn with it in the mirror; on the platform they are in the world on the car's frame
  without its lean. The lab's clips at the core's phase (Sit, TramStepUp, TramStepDown, sitting down blended from Idle) and on the
  steps its two-bone legs (thigh 0.43 m, shin 0.41 m). The distant ones on a car in its own batches, standing and seated
  (`person-seated-far.glb`). A boarder walks to the queue at 1.3 m/s from the nearest place of the stop crowd, which then stays
  empty (the core has them queued at once: drawn only); an alighter walks on 3 s after the core lets them go. The saloon's
  platform is the game's, 0.18 m over the rail (`tools/saloon.py --game`). A run counts the same with and without the figures
  (`tools/test_people.py`).
- **Where the traction's energy goes** (#351, `--checks stops`: lineKWh, wasteKWh, brakeKWh; `tools/test_drives.py` in Wh): the
  starting resistors take 36 % of what the wire gives on a level test drive and 78 % holding 15 km/h in a slow street, almost all
  of it pulling away. Coasting 1 m/s under the limit before pressing again on step 3 (the drivers' "few presses, hard") cut the
  test drives' presses by 10 % and the waste by 1 %, cost 0.7 % in time and 13 % more pedal steps, and slipped on leaves up a climb:
  not kept. Steps 4–5 from a stand on the level (T3SU-03 p. 4 says 1–3) waste 4–10 % less with a full load, nothing empty.
- **Wet leaves and sand** (#351): the box holds 25 minutes of sanding a shift and is not refilled (`src/tram.js` `sandSecs`; the maintainer:
  minutes, if not more). That is a tram box's least, 17 dm³ by ČSN 28 1300, at a sander's 400–500 g per 30 s (Matečka 2015, VUT Brno,
  `raw/reference/adhesion/`, #266); the T3's own box is not known. 90 s ran dry on every line 9 run; the
  track brakes sand too. On a leaf patch (0.06) every step slips from a stand (step 1 pulls 0.60 m/s², the grip is 0.59), and
  slipping wheels pull 0.7 of the grip, 0.41 m/s² (main's on/off model; #265's creep curve, half the grip): with the box empty a patch up more than ≈ 38 ‰ cannot be left (line 17 s 18663
  at 58 ‰ and line 9 after Bertramka, on main as with #351's autopilot). With 90 s, sanding at every slip and slide ran the box dry half way
  along lines 9, 17 and 22; sanding only where it decides something, it still ran dry there, while 23 and 37 kept a third to two
  thirds. Pulling away the autopilot sands only where slipping wheels would not climb with 0.15 m/s² to spare, then up to 3 m/s;
  braking, on every slide: an autumn run uses 34–203 s of the box. Rationed to a stop point near ahead, it slid braking for Chotkova's
  20 km/h down 55 ‰ without sand and came in at 35; the autumn runs' speed penalty was 495, main's 53, and 38 with sand on every slide
  and the plan less the downhill's pull (`--checks autumn`, all lines, seeds 1–5). With the box empty the track brakes take a slide toward a
  point and let go once the rail under the tram gives what is still needed: held past a patch's end they stood the tram 13 m short
  of Mezi Hřbitovy up 25 ‰. How it reacts to a spin and a slide on the wheels' own speed: the next entry. A slide over 1.2 s above
  3 m/s costs the flats penalty (`src/game.js`).
- **Driving on slippery rail, the wheels turning on their own** (#265; `--checks autumn,rain,winter`, all lines, seeds 1–5, against
  main's on/off model):
  - **A step's force is fixed by its current** and does not fall with speed until the accelerator has run out
    (`TR37.driveForceAt`). On a two-car set it is 23, 34, 46 and 59 kN on steps 1–4, up to 20 km/h. At 40 km/h steps 3 and 4 pull
    35 and 41 kN.
  - **Snow's 0.12 holds 42 kN standing and 32 kN at 40 km/h** (Curtius–Kniffler, `muSpeed`). Step 3 never stays within it.
    - Let back onto step 3 every 4 s after a spin, it spun again: 270 spins on line 9 in snow.
    - Capped at the grip at the speed, slipping fell to 0–4 s a run (main 29–125 s), and the presses and comfort came to about main's.
    - The cap stops at the lowest step that still climbs the grade. Up Trojská's 80 ‰ in snow that step is at the grip, and only
      sand holds it.
  - **A locked wheel stays locked:**
    - it gets half the grip;
    - the equipment sees it standing, so the shoes come in.
    Stepping off one step at a time, it slid 5–8 s from 25 km/h. Released at once, it grips again within a second.
  - **At 57 km/h down Modřanská rokle in snow the rail gives 0.25 m/s²** after the descent's pull. A signal 272 m ahead then took the
    tram over three limits. Down a descent it now keeps to what stops within 200 m.
  - **Any step spins on a leaf patch (0.06).**
    - Each spin is the pedal off and a press again: autumn's presses were 1.2–1.4 times main's.
    - Sanding while the first axle crosses a patch on the drive pedal brings them within a few per cent of main's, at 2.5–3 times
      main's sand: 270–400 s of the 25-minute box per run (#265's PR).
  - **The trade-offs kept, to re-evaluate once the leaf patches' amount is tuned** (maintainer, PR #426).
    `--checks autumn,rain,winter`, all lines, seeds 1–5, against main's on/off model at 96537a5:
    - **Speed.** It drives within the grip, and it slows only down a descent, to what stops within 200 m; on the level it keeps the limit.
      Autumn runs 3 % longer: line 17's mean delay 170 → 239 s, spread 5–11 s over each stretch, where main spun 139 s a run. Snow's
      delay stays within main's seed spread except line 37's late penalty (36 → 67).
    - **Sand only where the grip is needed:**
      - pulling away over a patch (under 6 m/s);
      - a patch up a climb over 20 ‰, or a climb the bare rail cannot take;
      - before the track brakes where the rail cannot give a stop;
      - on a slide.
      At speed it eases off over a patch instead.

      In autumn this is about twice main's sand: 93–329 s a run, 6–22 % of the box. Rain uses 1–2 %, snow 2–11 %, and the box is
      refilled at each terminus (`data/truth.json` t3-sand-refill).

      The alternatives measured on line 9, 17 and 22, seed 1:

      | patch rule | sand a run | presses | line 9's mean delay |
      |---|---|---|---|
      | sand over every patch it drives onto | 270–400 s | within 5 % of main's | 63 s |
      | ease off over every patch, pulling away too | | | 302 s: it rolled to a stand on the patch and drove again |
    - **Presses** in autumn are 7–33 % over main's: a spin on a patch it did not see coming, or a press after easing off over one.
    - **Slides last longer than main's** (autumn 4–15 s a run, snow 8–32 s, main 1–6 s): on the creep curve a slide lasts until the brake
      is eased, where main's model cut it at once. Most of it is emergency stops for walkers and cars on step 6 with the track brakes.
      Slides begun within 30 m of a stop: line 17 in autumn 17.8 → 4 a run, in snow 9.2 → 4.6.
- T3s can meet anywhere in the Prague network, tight curves included (maintainer, 2026-10-30): a tram/tram
  overlap between T3s is a geometry error (track spacing), not a place where they must not meet. A few
  tight places forbid KT8 and T3R.PLF from meeting; that matters once those models exist.
- Prague signals: 4 white lamps on a white plate (stop = outer two), call box with three orange LED bars,
  distant signal with a yellow "P"; switch indicator a red LED chevron on the span wire.
- **The T3's outline** (#427, `src/t3simple.js`): drawingdatabase.com's general arrangement (`Tatra-T3-1.gif`, side and
  plan, dimensioned at 20 mm a pixel) and its colour elevation (`trams_t3_01.png`, 12.66 mm a pixel) agree with each other
  and with Dynybyl's table 3, Wikipedia and the 1977 Soviet manual: body 14 000 × 2 500 mm, 3 060 mm high, pivots 3 800 / 6 400
  / 3 800 mm. In plan the ends taper from the doors (4.5 m ahead of and 4.8 m behind the centre); the front and rear doors
  stand on the taper. The drawing's plan view ends in corners 0.73–0.78 m off the centreline, too narrow against the maintainer's
  head-on photos of 6892 (below): the model's corners are 1.0 m off it, rounded with 0.32 m, the face bulging 0.21 m
  (widened at the maintainer's word); from above its ends are ±0.97 m wide, the hybrid's ±1.0 m, conflig's ±0.88 m. The
  plan view on p. 10 of Dynybyl's thesis is narrower still (more like a T1 or an early prototype than
  a T3, the maintainer judged). Laid over the colour elevation at its scale, the built model's windows, doors, bands and ends fall on
  its lines, except the brows over the windscreen and the rear window: the side view leans them back 0.17 and 0.12 m, the
  photo of 7290 has them upright to 2.86 m, then rolling into the roof over 0.5 m (the maintainer: less slanted or upright,
  front and back alike, and a bit thinner), the route box low on the front one, 3 cm over its lower edge. The windows wrapping round
  the ends meet the sides in upright edges with rounded corners; the livery's u follows the outline's points, which move
  back with the leaning end, so those edges are drawn through each height's own u (`ringU`), not straight in the texture.
- **The T3's driver's seat** (#246, `src/cabframe.js` `EYE`): the general arrangement's plan view has it 0.32 m left of the
  centre line (its middle at 563.5 px against the centre line's 579.5), the backrest 1.44 m and the front edge 0.96 m behind
  the nose; the desk in front of it is centred on the centre line, 0.46–0.88 m behind the nose. The cab view's eye stands
  over the seat's middle, 1.2 m behind the nose. The cab's rear wall is 1.62 m behind the nose, across the first left
  window (1.05–2.35 m behind the nose), so the cab has the window's front 0.57 m; a partition runs from it diagonally to
  the front door's front jamb (the cab view leaves that one out: the user sees the door from the seat).
- **The T3's details in Prague** (the maintainer's photos of 6892, 6921, 7122, 8080 and 8088, #427): the red starts lower
  round the cab than along the saloon, under a cream band with a flap; the route plate hangs on the mirror's arm, which drops
  from the cab's roof; rectangular lamp units (indicator over a lamp) by the corners; a side indicator on the pillar between
  the first and second windows on the right, the second and third on the left; fleet numbers golden yellow (#e3b625) in
  bold Arial on both models (the new model had Bahnschrift, unlike the hybrid model and the photos), their digits 0.14 m
  tall on every side (the same size on all sides; on the photos 0.13–0.15 m against the red band's heights, conflig's
  model 0.13–0.146 m; the hybrid's quads were 0.19 m tall on the ends and 0.23 m on the sides under one texture, so 0.106
  and 0.13 m digits): on the front centred on the headlights, on the rear over the white lamp just above the lamps, on the
  sides 1.36–1.50 m up and 4.17 m ahead of the centre (behind the front door on the right, behind the cab window on the left).
- **The T3 head on** (the maintainer's photo of 6892, 2026-11-10, a telephoto from about 25 m): scaled by the skirt's foot (0.35 m),
  the red's top (1.48 m) and the roof (3.02 m), which agree to 3 %, the headlights' centres are 1.11 m up and 1.11 m apart
  (the colour elevation: 1.03 m, 1.06 m apart; the model has them 1.08 m apart, the maintainer finding 1.11 m a tad too
  far apart), pointing straight ahead in black rubber surrounds with a chrome rim; the bumper 0.76–0.86 m (the elevation:
  0.70–0.80), the corner units 0.98–1.30 m with the clear lamp's centre (1.06 m) just under the headlights' line, round the
  corners ±0.93–0.99 m off the centreline (the rear's ±0.96 m), the windscreen's posts ±0.71 m, the route box 0.49 × 0.30 m
  with its top 7 cm under the roof's. The ends are open under the bumper between the skirt's corners, which reach in to the
  headlights' outer edges, ±0.65 m (front and rear, "front and back is open under the bumper").
- **The T3's bogie from the side** (the maintainer's photo, 2026-11-10; one over the pit, 2026-11-09): the skirt is cut out in arches
  over the wheels, hugging their treads and level with their tops between them (the colour elevation and conflig's model have
  a lower, square cutout); grey wheel discs with a big hex nut on the hub inside rust-brown tyres; a curved guard inside each
  wheel; the track-brake shoe over the rail with a row of nuts on its upper bar; the ribbed rubber spring in the middle up to
  the skirt with the gearbox's housing beside it, coil springs by the wheels; everything a dusty warm grey. The coupler (the
  maintainer's picture, only dark): a round bar from the yoke's pin to a clamp, the cast head with two jaws, the coupling pin
  down through them with its handle on top. Its height over the rail is the other models': conflig's classic has the bar
  at 0.594 m (0.563-0.625), the hybrid at 0.584 m (bar and head 0.527-0.641), so the built-in car's is 0.59 m (the maintainer,
  2026-11-10: no known figure, so taken from the others; it was 0.552 m, no source).
- **The three T3 types in Prague** (maintainer, 2026-11-10): the T3, fleet numbers 6400–6992, a silver bumper with two thin
  red stripes (6892: 12 mm, a quarter of the bumper in from its edges), the route box square; the T3SUCS, 7001–7292, the
  bumper brown, the route box with rounded corners; the T3M, 8005–8106, as the T3SUCS with the resistors' box on the roof
  towards the rear, short but wide (the T3M alone has it, and a green top number plate), and green dot-matrix
  displays: the route on the front in the rounded box, and inside the right side's second window the route with the
  destination and the next stop. AI sets take each type as often as its range is long, roughly its share in service:
  60, 30 and 10 %.
- **A T3's lamps in service** (#436, #640). The shift starts with dipped beams and tails even by
  day (maintainer, #436). The day setting removes position and tail lighting. The corner reds below
  the indicators brighten at BK10, including with the brake pedal parked, or through K2. The inner
  reds follow K1 on wire 268, so they stay dark at the rear-only track brake stage and light with
  both bogies or rescue. The white centre follows reverse selection. See ČKD 1-38-370444 F,
  T-50413 §7.5 and DPP pp. 4–7 in [the cab notes](research/prazsketramvaje/t3-cab.md).
  The player and autopilot use the contacts. Other trams approximate ordinary braking from motion.
  The leading car shows the front lights, every car the red rear lights and indicators (maintainer,
  #436). Indicators blink at 1.5 Hz, including right at a street-level stop across a car lane
  from braking until departure. The hybrid's indicator and brake glows are stored at scale zero.
  Copying them by decomposing their matrices gave NaN rotations.

## Heuristics that stand in for missing data

Review these when realism matters; most move into the build in M2.
- **Junction turns** (`src/indicators.js`, #436), where the autopilot and AI trams indicate: a switch on the route after
  which the route's heading turns more than 30° within 40 m (a crossover's S-bend comes back); on from 50 m before the
  switch until the heading has turned 80 % of the way. On the five lines: 12 on line 9 (Anděl, Újezd, Lazarská, Flora,
  Karlovo náměstí …), 3 on 17 (Výstaviště, Ke Stírce, Vozovna Kobylisy), 6 on 22, 8 on 23, 3 on 37; two switches of
  one junction a few metres apart make overlapping turns. `game.lamps.turns` lists them.
- **The switch lamps in the city** (`src/cityLamps.js`, #1252): each facing switch's leg named by where it leads 14 m on
  (the leg most in line straight, the others left or right of it, as the free ride names a corner's ways). On graph
  build e0fb3335, 31 of the 694 lamps name their legs otherwise read 4 m on (the legs nearly coincide for their first
  metres), and 46 two-leg switches have their legs on opposite sides 14 m on, each at least 3° off the way in (61 at
  2°, 35 at 4°): Y switches, where this rule shows one leg as straight. A lamp shows the middle dot for 0.5 s while
  its switch moves to another leg, then blinks while the switch is locked: from a tram's front at the radio's receiver
  until its rear has left the frog (below, #1254; 8 m before the switch until no tram was over it, #1252). In the cab's view (62° high, pitched 2° down, the
  screen's top 7 % the roof) a lamp at 6.15 m leaves the view about 8 m ahead of the eye. **Where it hangs**
  (`tools/city_placement.py` hang_lamps; the maintainer, #1252: past the switch, on the closest pole on the right the
  cab sees): on graph build 0e9adf6d's 715 facing switches, 415 on a pole and 31 on a wall's rosette 0–30 m past the
  switch, at most 10 m right of the way in and 40° off ahead from the eye with the front at the switch; 269 have none
  (200 of the 326 short at 8 m had their right supports further off: the rule's poles stand at the kerb) and hang
  from the wire over the rightmost way 8 m past. The lamp 8.0 m from its switch at the median (p90 19.6 m).
  **Beside the track, never two in a place nor in a building** (the maintainer, 2026-12-14, on the alpha-7 pack:
  "switch lamp overlapping and hanging directly overhead - put them on side, and make sure they're not placed inside
  buildings"): on the pack's graph dc3f5662 the rule of above put 268 of 713 lamps over the track, 171 on a place
  another lamp had (112 pairs: a pole two switches share, 145 of them) and 24 inside a building (20 on a wall's
  rosette, which stands on the wall: IPR's LOD2 and OSM's outlines). Now a lamp keeps 1.5 m from every track's axis,
  0.3 m out of both buildings' outlines and 0.8 m from every lamp hung before it (the switches in turn); where no
  support serves it hangs from the wire 2–3 m (1.5 m last) right of the outermost way 4–20 m past the switch, never
  over the track and on no post of its own (the maintainer, 2026-12-14: "put the lamps on existing pole or hang it
  from a wire after a switch, just not directly overhead"): 356 on a pole, 9 on a wall, 343 from the wire beside the
  track (median 2.0 m from the nearest axis, none under 1.5 m; 13 left of the ways: the right full, depots' fans
  mostly), 5 with no lamp (their track in a depot's hall).
  **Close switches' lamps side by side** (`lamps_beside`; the maintainer, 2026-12-18: "place them side by side when
  it makes sense for nearby switches so they don't get hidden one behind another", 685P and 685L at Národní
  divadlo): two forks 4.16 m apart are two switch records, each hanging its lamp right of its ways, so 685L's hung
  2.55 m from 685P's, 0.23–0.30° apart as the tram comes and two thirds behind it at 30 m. Only on the timetable's
  track: a depot's switches are mostly thrown by hand and need no grouping (the maintainer, 2026-12-18), so both
  switches' ways in must be edges the timetable's routes run on (data/city.routes.json, as src/freeRide.js
  depotEdges reads them). On graph dc3f5662 19 such pairs have the next facing switch on a leg within 20 m; one lamp
  covered more than 75 % of the other's box from 15–60 m back at 8 of them (more than 25 % at 9). Now a pair within
  15 m whose lamps cover a quarter of one hangs side by side at the place of the lamp that stays, both facing the
  first fork's way in (`lampFaces`, 15 m back over a short trunk; the page took the trunk alone, so 685L's faced
  685P's fork): a P and an L on either side of the ways, or, where a parallel track leaves no room on the left (the
  other way's track 3 m off, as at 685), L at P's place and P 1 m farther right; two turning one way 1 m apart, the
  switch met first nearer the track (the maintainer, 2026-12-18). A lamp moved off a pole's place holds on by an arm
  to the other (`lampArm`). 12 lamps of 9 pairs moved (5 on either side, 3 both right, 1 one side; 2 on an arm), none
  left without room; covered more than 25 %: none. 48 pairs off the timetable's track stay as hang_lamps hangs them.
  The measure is in plan, from the trunk's own edge: three depot pairs 15.9–19.1 m apart it counted (Střešovice,
  Motol, Hloubětín) were 25–108 px apart in the cab's view at 30–50 m.
  **The way shown where the ways part to both sides** (`tools/switch_lamps_review.py`, `reports/review/switch-lamps.json`):
  48 of the 715 facing switches have two ways at least 3° off the way in on opposite sides (the smaller 3–9°); the
  maintainer's answers (left and right with no straight, the other way straight, or no lamp: worked by hand, as a
  depot's fan often is) go to data/truth.json `switchLamps`, which hang_lamps writes as the record's `lampShows`.
  The maintainer answered all 48 (2026-12-13): 29 left and right, 12 no lamp (3 of them noted as merging switches),
  6 the rule's straight, 1 the other way; the two answered unsure were one fork reached by two ways in 2° apart, noted
  "it would be left and right". A fact holds for every switch record of its fork (within 3 m, the way in within 30°):
  on graph dc3f5662, 48 records, so 32 lamps show left and right, 1 the other way straight, 15 none. **The signals
  before them** (the maintainer, 2026-12-14: "Tram signals should follow that too if possible"; city_placement
  signal_ways, updated in #1415): use the reviewed leg even on a bend when there is one facing switch from the earlier
  of the approach anchor and stop line to 30 m past the conflict. Where one_head joins heads on the outgoing legs,
  name each leg before merging. At Biskupcova the switch is well before the signal. Switch 626 shows straight to
  Krejcárek and right to Ohrada (maintainer, 2026-12-19). The shared face reads the active track's signal group.
  In the first review on dc3f5662 it changed no head. In all 281 walks' cases the route already turns
  over 0.45 rad there and the rule shows the side the lamp names (the left-and-right forks are branches into a street
  that goes both ways, which turn hard soon past the fork); 20 of the 33 left-and-right and other-way switches have
  no signal on the way into them within 150 m. The ride's switch chip and Tab name an answered switch's two ways as
  its lamp does (src/freeRide.js nextSwitch, the placement's `lampShows`; tools/test_city_lamps.py at Újezd).
  **The rule ahead** (the maintainer, 2026-12-14: "the signals were right all along, that points to changing the
  switch aspect rule to read the same way ahead like the signals already do"; city_placement ways_ahead, sides_ahead):
  a switch whose two ways turn over 0.45 rad to opposite sides 30 m on (each followed straight on through further
  forks, its heading over the last 8 m) shows left and right. Against the answers on dc3f5662: all 32 left-and-right
  records so, none of the 7 straight-as-marked; it differs on the 1 other-way answer and on 5 no-lamp ones (the
  answers hold). Read 20 m on it gives 10 of the 32; 40 m adds switches and mends none. It shows 22 unanswered
  switches left and right too (at 14 m one way 0–3° off, the other 8–18°: T branches the first cards missed), so 54
  in all. The review set keeps a card only where the rule cannot tell or does not give the answer: 19 of 48.
  **Its number** on a plate under the lamp (the maintainer, 2026-12-14, a photo of switch 663's; city_placement
  number_switches): OSM's `ref` of the switch node at the fork, within 4 m, where the nodes within 1.5 m as near agree
  (a crossover's trailing switch lies a few metres off; one switch is often a node on both tracks' ways), written as the
  plate and the register write it (OSM's "647.L" is 647L). On dc3f5662: 206 of 715 numbered, 398 at an OSM node with
  no `ref`, 92 with no OSM switch node within 4 m, 19 with other refs as near. The site's register of radio-controlled
  switches (raw/reference/web/prazsketramvaje/2006041262.html, 307 rows; 7 marked cancelled, 13 new) names 180 of the
  206 numbers. Its other 121 live rows give a place and the way in ("Palackého náměstí od Výtoně"; L and P the left-
  and right-turning switch of a pair, L1/L2 or a trailing 1/2 their order along the way): matched to the forks by the
  stops and streets the way in passes and where the ways lead (Claude, 2026-12-14), 70 clear or likely, recorded in
  data/truth.json `switchNumbers` with each row's reason. With those 70 facts, 282 of 715 facing switch records
  carried a number. The 2026-12-16 review (#1252) matched 34 of 35 answers on 38 cards. Those answers and the two
  Nádraží Hostivař corrections add 33 place and heading facts covering 36 records (506, 507 and 767 each have two approaches to one fork), taking the total to 310.
  A fact takes precedence over OSM. At Palmovka (544P and 544L) and Tylovo náměstí (723P and 723L) one graph
  fork represents two switches. Each lamp has its own plate with one letter (maintainer, 2026-12-16). The
  placement records them as `number` and `secondNumber`. At Průběžná the maintainer's photo suggests R05
  replaced 605. The fact's `rows` tells the review tool which entries this covers. R07 and R09 already have their own
  speed switch plates ahead of the fork. Three cards remain in reports/review/switch-numbers.json and 12 rows
  have no open candidate. At Nádraží Hostivař, 793P and 793L lead into the loop and 794 lies farther in
  (maintainer, 2026-12-16). OSM has 739.P and 739.L on entry. At Vozovna Strašnice the indicated left into the depot carries OSM ref 752. The register
  also lists 576 for the same approach.
- **Switches worked at the radio's receiver** (`src/switchRadio.js`, #1254; the maintainer on #1254, 2026-12-14): a
  tram's front passing a facing switch's receiver, RECEIVER 20 m before its tip, asks for its way; the switch moves
  (0.5 s, none where it lies so; a tram stands at the tip meanwhile) and is locked for that tram until its rear has
  left the frog (where the legs lie a gauge apart, 5-25 m on; 11.5 m where none is found). A tram does not pass the
  receiver while another holds the switch or stands over it, whichever way it lies (D 1/2 § 29.14-16): it stands
  before it, and with its whole length on its next stop's platform serves the stop there (the maintainer: "the
  following tram can still let passenger out and in while waiting"). A tram at a stop past the receiver holds the
  switch while it stands. Where the receiver lands, on graph dc3f5662's 715 facing switches (#1254's comment): at
  8/15/20/25/30 m a stop point lies between receiver and tip at 45/69/75/84/86 switches, another facing switch at
  17/39/48/58/63 and a join at 15/47/59/80/101; at 20 m a tram waiting at the receiver stands 10-20 m short of its stop
  point at 52 of the 75, its front along the platform at 73. Practice puts the receiver 25-35 m before
  (data/truth.json `radio-switch-distances`). The site's register lists no contact in the wire at 297 of its 307
  radio switches (207 never, 91 removed); the game's contacts (city_placement CONTACT_BACK 22 m, out of the stops'
  and signals' standing zones) are the menu's other mode, which keeps its own way of setting a switch; the city's
  trams use the receiver in both. On the radio the player's switch key picks the way out of the corner ahead (the
  route's by default) until its receiver sends it, the minimap drawing the way picked (src/rideGame.js _choose).
- **The carriageway's division** (`tools/carriageway.py`, #556; rules of `docs/research/profily-ulic/rules.md`):
  what a street's width is used for is not surveyed, so it is divided by rule at stations every 10 m of the city's
  road edges. Measured on the city (main `27342369`, data 2026-12-09a; 54,379 edges, 307,261 stations, 3,044 km):
  - **994 km have the survey's carriageway under them** (the street surface's road cells); 552 km lie on the surface
    with no road cell within 3 m of OSM's line, 1,360 km outside the surface (it reaches round the tracks only), 71 km
    on bridges and in tunnels, 66 km inside junctions. Those keep OSM's line, its lanes and the class's width.
  - **The tram's kind** on the surveyed 994 km: a separate bed beside the carriageway 66 km, reserved (every counted
    lane fits beside the axis ± 1.75 m at 2.5 m) 59 km, shared (a lane on the rails) 52 km. A strip of road cells
    narrower than a lane along a track is a road on the bed (a busway on the rails): the tram's space is the road and
    its lane lies on the rails, 3 m (503 stations; before, a lane of 1.4 to 1.6 m beside them).
  - **A narrow lane beside the rails** (BESIDE_MIN 2.0 m; the maintainer, 2026-12-13: Zborovská has two narrow car
    lanes beside the tracks in the middle, where the division put them on the rails for the last 50 m before the
    junction, 2.1 to 2.25 m left beside the ± 1.75 m space). One lane fits beside the tram's space from 2.0 m: the
    space holds the tram's own clearance and a car is 1.8 m wide. Measured 2026-12-13 on main's batch 0e9adf6d: 360
    stations on 159 edges moved off the rails, most of them a single station at a junction's mouth; shared 53.7 km to
    50.2, lanes on the rails 69.9 km to 64.7, stations with a lane under 2.5 m 2,711 to 3,147.
  - **Parking strips, 537 km:** TSK's sections and reserved stalls 415 km, the survey's parking areas 81 km, OSM's
    parking areas 18 km and tags 23 km. A row of TSK's stalls between two of OSM's lines is shared by both. **No
    source states how the cars stand**: TSK's layers carry the stall count, the tariff and the zone, not the
    orientation. It is derived (`orient_tsk`: a polygon 4.9 m deep or more is perpendicular, under 3 m parallel,
    between them by the section's metres a stall), from OSM's `orientation` tag, or from the strip's depth: 373 km
    parallel, 114 km perpendicular, 50 km angled, stored per strip. Cars angled half on the kerb read as parallel
    (TSK's polygon there is 2.3 m deep at 6 m a stall; two of ten sampled TSK strips).
  - **The § 25 estimate is written and not applied** (`ESTIMATE_HOLDS`): of its ten sampled stations two were right
    on the orthophoto, six wrong (a junction's mouth, the other kerb's cars, a turning lane). It had made 18 km.
    OSM's tag makes no strip within 8 m of a junction's end of its edge (two of ten sampled lay across a mouth).
  - **A car park's aisle** (the edge's line inside one of the survey's parking areas, or OSM's
    `service=parking_aisle`; 3,067 surveyed stations): a lane of 3 m at most, and what is left beside the lanes is
    stalls. Before, its stalls were shoulders or the lanes took 9 m of a 15 m car park.
  - **Lanes:** one a direction on 4,252 km of edge and direction, two on 346, three or more on 107; **one lane used
    both ways on 92 km** (a two-way carriageway with under 5 m to drive on and no track: direction 0 in the file; all
    ten sampled stations of the earlier rule, a lane of 1.2 to 2.4 m each way, were one-lane roads). An edge has one
    shape, its stations' most common. 974 lanes OSM counts have no place at 858 stations; a lane is under 2.5 m at
    2,013 stations (4,564 before). 457 km of shoulder (the width left over the class's cap), 58 km of cycle lane (a
    shoulder lies outside it, at the kerb), 43 km of bus lane, 10 km of it open to taxis (`taxi:lanes`).
  - **A junction's mouth:** 13,189 kerb readings over 1.5 m from their five neighbours' median took the median.
    A lone station where a lane would go onto the rails between two where it fits beside them takes its
    neighbours' limits (23 stations).
  - It reads the kerbs in 73 to 103 s of its 117 to 149 s (1.4 GB at its peak); the file is 15.8 MB, 1.4 MB brotli.
  - **Read on the orthophoto, then answered by the maintainer** (2026-12-10; `reports/review/carriageway.json`
    `read`, each reading tied to the division it was read of; a station that could not be read, in shadow or in a
    yard, was passed over for the class's next). Right of those judged, ten or more a class: lanes OSM counts 10/10,
    tram shared 10/10, tram reserved 9/10, tram bed 9/10, one lane both ways 9/10, parking by OSM's area 9/10 and tag
    9/10, by the survey 8/10, by TSK 7/10 (two angled half on the kerb, one street with cars at both kerbs and one
    side's section), OSM's line 8/10, shoulders 6/10 and lanes OSM does not count 5/10 (cars parked where no source
    has parking: 8 of those 9), lanes that do not fit 4/10 (a one-lane street of a wider edge, a carriageway shared
    with a joining road's lanes, a road on another level), car parks 5/11 (the aisle's line on a row of stalls). The
    32 cards left were the stations read as wrong, each saying what was seen. Known besides: a kerb is read to 0.25 m
    (half a cell of the surface). One sampled lane read as lying on a railway's ballast: the photo there shows a
    bridge's deck over the street, not a fault of the road under it (the last point below).
  - **The maintainer's answers to the 32 cards** (2026-12-11, PR #1196; `--score`): none right. The 25 judged name
    the fault the reading named (parking wrong 20, width off 5); 7 are unsure, with a note of what is there. Those
    seven were read again on close-ups with the lanes outlined in magenta, not white, so that the painted marks show
    (the maintainer: "when unsure you can read them again close up with different color highlight to see the white
    road marks"), and all seven stay wrong: three painted lanes and a cycle lane where two lanes and a shoulder are
    given, four one-lane roads given a lane each way, three lanes of 2.4 m where the painted ones are 3.3 m, a car
    park's lane on its marked stalls. An unsure answer leaves the reading standing, so every class's share is as
    read. The notes name what the rules lack: a narrow two-way street with parking is "parking plus one lane for both
    directions" (the rule gives one lane both ways only where there is no parking, so such a street has a lane each
    way under 2.5 m), a narrow stretch of a wider edge is a "single lane bidirectional street with one direction
    priority" (the edge's lane count holds at every station), a service road to garages is "used for both
    direction". The lane marks that looked off on four cards are the division's: a lane's edges jump from station to
    station where a kerb reading does (a junction's mouth, a gore, a car park). A reading of "right" was shown on
    no card, so those are not checked by the answers.
  - **The paint is only in the orthophoto, and is read from it** (`tools/lane_marks.py`; the maintainer, 2026-12-11:
    lane sizes, position and count "from ortophoto where available", the main streets and the tracks' streets
    first). At each station the street is straightened (10 m along, 0.05 m a pixel: at 0.1 m a quarter of the marks
    are lost, 166 of 217 found again) and a painted line is a narrow ridge of white on the road cells, recurring
    along the stretch. What reads as a line and is none, each seen on the pictures and passed over:
    - **an arrow**: its shaft is a line 3 m long in the middle of its lane, so two arrows read as two lines half a
      lane from the kerbs; its head, wider than a line, tells it (`BLOB`; so are a word's letters and a crossing's bars);
    - **hatching and a crossing's bars along the street**: three or more marks under 0.9 m apart;
    - **rails and kerb stones**: marks like the others, which the division passes over by where its rails and kerbs are;
    - **a mark at one station alone**: a line counts from two stations in a row, a faint one from more (`PAINT_STRONG`).
    **Shade** (the leaf-off flight's low sun: 27 % of the trial district's read stations lie mostly in it): the lit
    sections are read by default, and an offset mostly in shade is read there with the shade's black taken off and the
    contrast up (the maintainer, 2026-12-11: "measure in lit sections by default. Fo shadows you can up the contrast
    and lift brightness a bit"); 599 of those 839 stations then have a line.
    Measured on a trial district (2.2 km square round the centre, the main streets and the tracks' streets: 253
    tiles of 100 m, 174 MB, 7 min to fetch, 90 s to read): 3,126 stations read, 2,026 with a line seen at two
    stations or more, 1,368 marks passed over as arrows or words, 378 as hatching.
  - **How the paint moves the division** (`repaint`): it moves the lanes' edges and does not take a lane away. The
    lanes of the rules lie in bands between the kerbs, the parking strips, the cycle lanes and the tram's space; the
    lines inside a band part it into gaps, each lane goes to the gap its middle lies in, and a strip's edge within
    0.7 m of a line is that line (a lane is cut back from the tram's space, never widened into it). A gap with a
    line on both sides and no lane of the rules is a lane more. Where the gaps have no room for the rules' lanes, or
    two lines lie under 2.3 m apart, the band keeps the rules: an earlier version let the paint drop lanes, and on
    the district's pictures every such station was an arrow pair, a crossing or lanes narrower than 2.3 m. On the
    district 633 stations have their lanes on the paint (6.3 km: secondary 2.4, tertiary 2.2, primary 1.2), their
    lanes' centres moved by a median 0.2 m, a tenth of them over 1.3 m.
  - **The paint on the city's main and tram streets** (read 2026-12-11/12: 3,044 tiles fetched in 113 min, 3,357
    with the trial's, 2.25 GB; 45,517 stations read, 33,896 with a line seen at two stations or more). Taken a station
    at a time it made the lanes less steady than the rules alone: lane steps of 10 m over 1 m across rose from 3.4 %
    to 4.7 % of 127,400 (over 2 m from 1.4 % to 2.3 %; all figures here on the roads build 19a4ed90). Read on the
    photo, the jumps were the station deciding alone which boundary of its lanes a line is, by where the rules' lanes
    lie there, and they lie by its kerbs: at a bay, a mouth or hatching the centre line of one station was a lane's
    edge at the next and both lanes a lane aside.
    What holds it now (`line_roles`, `repaint`, `settle`):
    - a line is the same line along the edge (within 1 m of where it was last seen, five stations unseen at most) and
      takes one boundary over all its stations; two lines a lane apart take two (2,402 lines took a boundary their
      own station had not);
    - a line seen at one station alone between two read is not read (1,257: a word, a patch, a kerb's line), nor one
      over 1.9 m outside the rules' lanes along the edge (251: a row of parking boxes' far side, a bay's);
    - a lane is not laid across a line to where a cycle lane or a parking strip leaves it no room;
    - the painted lanes are carried five stations past the paint and eased into the rules' over four more.
    Now 3.9 % of the steps move over 1 m (1.6 % over 2 m), 81.6 % under 0.25 m; of the 927 jumps the paint still adds,
    481 lie between a painted station and one not, 247 where a painted stretch ends. A sample of 18 painted stations
    before the last three rules, read on the photo: 12 right, 1 width off, 3 wrong (a solid edge line taken for the
    divider of two lanes whose arrows lay both left of it; a row of parking boxes' line taken for a lane's edge; a
    hatched island), 2 not readable in shade; of the review set's 10 painted stations read on close-ups, 9 right. The
    reading keeps the places of what it passes over as arrows and words, and of the hatching (`format` 2), and the
    division can take an arrow as a lane beside its line (`lanes_beside`); it does not (`ARROWS_READ`): those marks
    are mostly no arrows. Of 10 such marks at 12 random
    stations, read on the photo, 2 were a symbol of paint (an arrow, a give-way triangle), the others pale cars, a
    lorry, hatching's bars, a lamp's light; at a station with three arrows it found one. Against the lanes, 21 % of
    them lie within 0.5 m of a driving lane's middle and 35 % in none on the rules' division, 20 % and 38 % on the
    painted.
  - **An edge between two nodes of one junction of 25 m and more is a street's piece** (`inner_edge`): the roads
    file's junctions hold the forks' nodes for their signals, so the approach between a fork and its stop line, a
    slip road, kept OSM's line at the rules' width. Kbelská's west approach (8030, 850, 37 m) lay 1.2 m south of its
    lanes' paint; measured from its kerbs its three lanes lie on the three rows of queued cars. 256 such edges held a
    driving lane of 15 m and more; 14.4 km of the city's 66.3 km on OSM's line inside a junction are measured now.
  - **A lane keeps its place along its edge** (`settle`, `ride_along`, the open side in `build`). Before, 15 % of the
    city's lane steps from one station to the next moved over 1 m sideways (7.7 % over 2 m, of 126,766): an even
    share of the width moved every lane with each kerb reading, an edge's first and last station (a junction's mouth)
    stood for itself in its neighbours' median, a side with no kerb within 20 m (a mouth wider than the cast, a
    square) kept the cast's end, and a band beside the rails a cell either side of 2.5 m put a lane on the rails at
    every other station. Now a run of stations with the same lanes is laid along the edge (a painted station's lanes
    stand and are carried five stations either way; elsewhere the median of five stations, the ends of those there
    are), an open side takes the edge's kerb, and a direction's lane is on the rails or beside them as most of the
    stations within three of it. On the district: 5 % of the steps over 1 m (2.5 % over 2 m), 82 % under 0.25 m
    (62 % before). What still jumps there: the share's limit where another road's line enters the carriageway (62
    steps), lanes on the rails changing track (60), a lane more or fewer (52), parking beginning (30). A strip a laid
    lane reaches into gives way to it; where a source's parking strip or cycle lane would be left under PARK_MIN the
    station keeps its own lanes. Before, a strip with a shoulder between it and the lanes stayed and the lane lay over
    it (268 stations of the city, 0.05 to 1.4 m); now 3 stations have a lane over a strip, in car parks, from another
    step. A strip beside a lane that follows it and is left too narrow is dropped as before: keeping the station's own
    lanes there instead put a lone station's lanes out of the run and back at 376 places (206 more steps over 1 m).
  - **Under a level over the road the photo shows that level** (the maintainer, 2026-12-11, of the lane read as on a
    railway's ballast: "was different level in the ortophoto, not a real defect of the road underneath, similar to
    other bridges"). The survey's areas of level 1 and up (decks, the rails and roads on them) are that level: the
    offsets under one are not read for paint, and a station under one is in no class of the sample (`under`).
- **The lanes through a junction** (`tools/city_lanes.py`, #1188; measured 2026-12-11 on the city's division without
  the photo's paint, roads build 7465eb37; places in the city's frame, m):
  - *A junction is not the roads file's.* The lanes end at each edge's mouth (where its kerbs clear the crossing
    streets' kerbs), and an edge its two mouths leave under 6 m of is the junction's inside: 9,569 edges hold no
    lane, and 5,397 of the 21,815 junctions are of several nodes. A street of four parallel ways (two carriageways,
    two busways of the track) crosses another at four nodes 3 m apart: one junction (-1145, -1509).
  - *A stub reads its junction, not its street.* An edge of 2 m between a side street and the node on the main
    street's line has one station, in the middle of the main street: its kerbs read 20 m either way. Taken as the
    side street's half width it cut the main street's lanes back 20 m at every side street and made 140 m of it one
    junction (-1389, -1052). An edge under 25 m takes its street's next longer edge's width; an
    end's width is held within two thirds and one and a half of the whole edge's.
  - *A fork is no crossing.* A slip road leaving at 15 to 30 degrees gave (w + h cos t) / sin t of 30 m and more
    (-1410, -1830): four lanes ended 30 m early and the paths ran over a block. An edge at under 30
    degrees cuts no mouth; the two branches' lanes run on from the node.
  - *The turn starts at the stop line* (the maintainer, 2026-12-11: after the stop line, sometimes at or after the
    crossing, not much further where there is road). A direction's lanes end at the roads file's stop where it is
    OSM's stop line or the crossing before the junction (6,891 approaches; the 46,868 with `src` `edge` are a rule's
    13 m, no evidence: those end at the mouth), and the edges between that stop and the junction are its inside
    (`before_stop`). Before this the lanes of Švandovo divadlo's junction (-1348, -781) ended up to 12 m before
    their crossings on one arm and ran 15 m past the stop line on another, and the paths crowded its north side.
  - *A light belongs to the lanes that come to its stop line, not to the approach's own edge* (`city_lanes.lights`,
    `arriving`, #1160; 2026-12-29). The edges between a stop line and its junction became the junction's inside with the
    rule above and lost their lanes, but the lights still looked for the lanes there: of 1,921 car heads 504 were on no
    lane, 273 of them at the 172 junctions with a tram's signal among theirs. Their cars had no light at all: they gave way to the cross
    street and stood on the track at the tram's go (Pankrác, line 19, (723, -4046): 93 s). The lanes now are those of the
    stop line's edge (308 heads), else of the first edge back that has any, where the driver has one way there (88).
    Lanes with a light 2,386 → 3,000, none of the 2,386 changed. 108 heads stay on no lane: two streets come together
    before their stop line, or none with a lane leads to it (the count is in the build's `lights`).
  - *The curves*, of 112,761 paths: 71,465 arcs inside their two headings, 36,422 shifts across, 4,255 (3.8 %) with
    no room for either (the next lane starts beside or behind the lane's end: short edges in a junction's middle,
    lanes the division set apart on two edges), 84 ways back (72 approaches have no other way out; 5,412 ways back
    left out). Counted as suspicious, not judged: 6,366 sharp turns (under 6 m, not a turn right from the right
    lane), 9,087 ways straight on moving over 1.5 m across, 3,544 paths over 40 m, and 27,877 paths with a point on
    no road cell of the street surface (29,252 before a curve over a kerb is tried with shorter and longer handles;
    not calibrated: the tram's own body in a junction is no road cell, and half the stations have no square). The
    file is 9.1 MB, 2.5 MB as brotli; the build 58 s.
- **A junction as an area with arms** (`tools/junction_areas.py`, `city_lanes.py --areas`, #1188; the rules are in
  the tool's head, the maintainer's notes behind each in #1188's comments of 2026-12-11; measured on the same
  division with `turn:lanes`' counts: 18,568 junctions, 2,692 of several nodes, 58,760 arms, 9,651 edges inside):
  - *OSM's nodes are no junction's shape.* Lanes ended by each node's own mouth left stubs in a big junction's
    middle, missed the links across a median and ran paths through two junctions as one (Spojovací 5530, -260;
    Ohrada 3370, -125; Balabenka 4610, 1300; Kbelská 8040, 890). An arm is a street's edges side by side, its throat
    one line across them: OSM's stop line, else the far edge of the crossing by the junction, else the kerbs'
    corner and 6 m.
  - *A stop the roads file sets before a crossing is not always that junction's.* Its `src` `zebra` stops include
    one 0.5 m after Spojovací's main junction, for the crossing of its own exit; read as the next junction's stop
    line it made the two one. Such a stop counts only for the junction nearer to it along the edge; OSM's own line
    (`src` `osm`) always.
  - *A driveway's node breaks no lane.* A node where a street goes straight on and only service roads leave is in no
    junction's reach; the street's lanes run through it. At Ohrada's west arm a building site's road had pulled the
    throat 59 m out.
  - *Neighbours share the road between them.* What each throat must have (its stop line or crossing) comes first;
    the kerbs' corners take what is left over a car's length. Two junctions are one only where even the first does
    not fit: 1,636 joined so. Zenklova x Vojenova (3929, 1438), two side streets 20 m apart, stays two.
  - *OSM's turn restrictions* (2,661 relations of type `restriction`; 2,577 read, the conditional ones and those
    not from one way to one way left out) close 964 ways through a junction.
  - *A fork is where lanes part, by their side.* Lanes led by their number into every branch gave the middle lane
    both the slip road and the far through lane and the outer lanes nothing (Ohrada's east arm, Spojovací's north,
    Kbelská's west). The left branch takes the lanes from the left on, the right one up to the right lane
    (1,389 approaches, 1,295 edges merged into).
  - *OSM draws a slip road's first metres across the street it leaves*: its line starts at the node on the
    street's line and reaches its own carriageway 15 to 30 m on. The branch's lane begins where its line is clear
    of the other's carriageway, never past its own stop line or crossing (51 signalled approaches lost their head
    when it did).
  - *A slip road is its junction's* (the maintainer, 2026-12-11: the connector lanes belong to the junction and
    stand under its signal). One-way edges from a fork on one arm to a fork on another, the arms a turn apart: 167,
    of which 79 are link roads by class; the rest are a triangle's legs and streets round a green. A link road's
    turn is not driven through the junction's middle: 102 turns closed, 54 of them by OSM's own restriction too.
    A trunk road's carriageway passing a junction by is none (the arms are one line), nor is its way straight on
    closed. The roads file's junctions (the signals' plan) already hold these forks, which is why the division
    measures no kerb on the edge between a fork and its junction (`src` `j`).
  - *`lanes` and `turn:lanes` disagree.* Kbelská's west approach after its fork is tagged `lanes=2` with
    `turn:lanes=left|through|through`: the division laid two lanes where three are, and the four lanes before the
    fork shifted one across (the maintainer, 2026-12-11: "one is missing"). `turn:lanes` names each lane, so it
    counts where it lists more (`carriageway.more_lanes`): 123 edges of the city, 75 driving lanes more. The piece
    itself still has lanes of the rules' width about OSM's line (about 1 m off the paint there).
  - *The curves*, of 107,379 paths: 66,147 arcs, 32,427 shifts, 6,980 with no room (8,150 before the forks' rules),
    836 from or to a lane left with no length, 148 ways back; 6,663 over 40 m (12,233 by the nodes' own mouths).
  - *A path fitted in its junction* (step 4 of the plan; `city_lanes.fit`, measured 2026-12-13 on main's batch
    0e9adf6d). Judged only where both its ends lie on the survey's road: 29,482 of 107,343 paths (the others are
    outside the survey or start from a lane the division put on a kerb, and are left). Of these, 5,936 had a point
    over a sidewalk (2,407), an island or green (2,585), another lane's strip (oncoming 807, beside 860, across
    663), parking (172) or a cycle lane (22); a track's body (72) is none, since a path crosses the rails. Tried
    with each handle 0.35 to 2.8 times as long, never sharper than 4.5 m nor turning both ways, 3,066 are left:
    sidewalk 783, island 944, oncoming 581, beside 676, across 601, parking 125. A lane on another level (the
    roads file's `level`) is none: 200 paths under a bridge's lanes were counted before. What is left is mostly
    the lanes' own: a stub in a junction's middle with a knot of paths round it (the bridgehead at 1273, 977), a
    car park's aisle whose paths cross its rows' islands (3221, -3832), a lane the division laid on the kerb.
  - *Straight on is not straight across* (counted, not judged): 12,803 ways straight on move over 0.5 m across
    their two lanes' mean heading, 7,703 over 1.5 m; on the photo mostly a street's own shift (a split carriageway
    joining at -3027, 143) or a lane count that differs either side (-5932, 740), the division's, not the path's.
  - *A car park's lanes are for its own places* (step 5): OSM's service=parking_aisle (4,586 lanes), driveway
    (3,569), drive-through, fuel and yard, and 2,139 lanes of plain service roads inside an amenity=parking area
    are `local`. An aisle has one lane a way everywhere already, so no lane on a car park's stalls is a driving
    lane by count; where it lies over them is the division's place (#556's review set).
  - *A lane's corners and its steps at a node* (#1259's question 4: a van's box swung into a passing tram; measured
    2026-12-13 on main's batch 0e9adf6d). OSM's line turns at its points: of 46,954 driving lanes of several
    points, 7,067 turned over 30 degrees within 2 m. A car drives the lane's line smoothed as the line network's car
    paths were (`drive_line`, the lanes' `smooth`: every 3 m over 6 m), 2,359; it leaves the raw line by 0.1 m at
    the median, 0.9 m at the 90th percentile, 2.7 m at most (a sharp corner cut). At a node of two edges a lane's
    middle steps across where the division differs either side, and a street bends: the join was held to IN_ROOM
    before it as before a junction, and a short edge after it gave nothing. As a street's own bend (R_BEND, the
    lane before it free to move back) and with a shift's room asked of the other lane where one has none, the joins
    turning over 30 degrees within 2 m went from 1,616 to 794 of 16,861, the steps shorter than TAPER from 4,655 to
    1,894 (line 37 at 7918, 831: 2.7 m across over 3.2 m, now 1.3 over 12). What is left is mostly a short edge
    beside a junction (line 9 at -8668, -1222: 3.9 m over 5.6 m, the edge before keeping SPAN).
  - *A street's line laid on its carriageway* (`tools/street_lay.py`, the division's last stage; the maintainer,
    2026-12-13: OSM's line fitted on the road surface by our lane reading and the road's width, tied to OSM loosely,
    the road network's edges fitting at each end as the track's do). OSM's line runs a few metres off the
    carriageway's middle and jogs at its points; the lanes, as offsets across it, took its jogs. Measured 2026-12-13
    on main's batch 0e9adf6d: 16,227 streets (edges that go on at their nodes), 10,479 laid, 46,892 edges; the laid
    line lies 0.21 m from OSM's at the median station, 1.0 m at the 90th percentile, 11 m at most, 13 stations over
    8 m. What the fit needed, each found on a place:
    - OSM's line weighs as a surveyed station where it is all there is (at 0.1 the stiff line cut unsurveyed service
      roads' bends by 20 to 40 m, 4,458 stations over 8 m).
    - A station read far wider than its street (a square, a car park) gives its weight to OSM's line, not to nothing
      (a U-shaped street ran 124 m straight out past its bend).
    - A trusted station the line misses by over 1 m pulls harder, up to 100 times; trusted by what it is, not by its
      weight (weighed by the street it stands for, a station of a 9 m spacing fell under the test and the line cut
      every bend: kinks 9,514).
    - A street never comes back to a node of its own; a node of two edges always goes on (768 had split two streets,
      their ends 1.85 m apart); its ends at a junction are pinned to the node's one place, a street running through it
      or the ends' mean (9,471 streets: a free end had stopped 2.6 m short of Újezd's fork, the lane on into it
      beginning 0.76 m behind its own end).
    - A lane's two edges are smoothed along its street (LANE_LAM) between the nodes where a direction's count of
      lanes changes (24,097 lanes; through any junction a turn lane's numbering pulled Kbelská's exit lanes 2 to 3 m
      across, parted at every junction kinks rose 3,437 to 5,945); a station weighs by the street it stands for and
      less on a second pass when over 1 m off (a 1.2 m edge in Újezd's junction read a lane 15.6 m off and pulled the
      side street's lane 5 m outside its kerbs).
    - On a laid edge a lane goes on past its first and last station as through its two nearest (held there, joins
      stepped 16 cm at the median of 3,616); two lanes in line under SHIFT apart meet as they are (`curve` as `room`;
      1,637 such joins were counted cramped before the laying).
    - A driving or bus lane whose strip holds a track's axis running its way lies on the track's own line
      (`onto_rails`; the maintainer, 2026-12-13, Zborovská: the track is built precise and smooth): 7,615 stations.
      Drawn in part from within ON_RAILS of its middle instead, a bus lane the division had put 1.4 m off its track
      bowed 1 m along 30 m.

    On the lanes (before → after): ways straight on moving over 1.5 m across 7,683 → 5,654, over 0.5 m 12,774 →
    10,964; kinks 5,260 → 3,104; narrow 2,484 → 1,636; sharp turns 4,581 → 4,343; cramped joins 2,257 → 323; lane km
    on the rails 65.9 → 60.9. The lanes file grows 2.47 → 4.65 MB brotli (the laid lines of the lanes' edges, 1.7 MB,
    and offsets a station). Doubled lanes 2,562 → 2,681: not yet looked into. The division's laying takes 138 s of its
    286 (a second fit for the pinned streets).
  - *A turn's room and a car's turning circle* (the user, 2026-12-13: the junction's area too narrow for a smooth
    turn). A small car's turning circle is about 10 m kerb to kerb, its middle's path at full lock about 4.5 m
    (R_MIN); a turn is given room for R_TURN 6 m. Measured on the laid lanes: 14,694 turns under 5.5 m, half of them
    under 3 m. An entering lane with no stop line moved back at most 3 m (IN_ROOM) for 9,261 of them; allowed 12, it
    moves as far as its turn asks (269 left wanting more), and yet the radii did not change: a turn's tightest radius
    is its shorter leg's, and 13,123 of the 14,694 go into or out of a service road whose edge is too short to give
    it. Between streets 1,571 are under 5.5 m, 952 under 4.5 m: mostly junctions of several nodes (line 9 at -8668,
    -1222: the short edge across the tram reservation keeps lanes of its own).
  - *A way back round an island's end* (`u_turns`; the user, 2026-12-13, Smíchovské nádraží's bus terminus: the U-turn
    should turn at the median kerb's end, where OSM's two ways meet some 19 m short of it). A way back over a kerb or
    an island runs straight on until it clears them, half circles across the lanes' gap and runs back, through knots
    (`k`): a single cubic reaching that far has a tip under 1 m. Judged on N_FIT points a median under a metre wide
    went unseen: on 96, 51 of 157 ways back cross one, 7 run round its end with a car's width clear (2 m on at the
    median, 19 at the terminus); the rest find no clear way within 24 m.
  - *A crossing of a median is one junction whatever crosses it* (`junction_areas`; the user, 2026-12-13, line 9 at
    -8668, -1222). A service road across the tram reservation between a dual carriageway's two one-way halves made
    each half's node a driveway's, which joins no junction: the two throats shared the 16.5 m across, a lane 1.1 m
    long was left over the tracks and the paths looped into it. Joined by `median_link` whatever their kind: 121 more
    junctions of several nodes, sharp turns 4,343 → 3,995, paths left on a fault 3,177 → 3,094. A driveway's node
    joins so only by the driveway: the street's own edge between a parking's way in and way out is no link across one.
  - *A driveway stays apart from a junction* (`junction_areas` `HOLD`; the user, 2026-12-13: "I would not join
    further side streets"). At Blatiny (line 9, -8668, -1222) an arm's one throat across both carriageways, set by the
    south carriageway's crosswalk 18 m out, passed a parking's way in on the north carriageway (17.5 m out, past that
    carriageway's own zebra at 12.7 m): the parking was joined, its paths ran across the tracks, and once held behind
    the zebra its turn in began past its mouth and crossed the kerb. At Ohrada's western arm (3318, -132) a parking
    lies between the stop line and the junction and had paths to every arm. A driveway's node now joins only within
    HOLD and SHARED (9 m) of the junction's node; further out the edge's lanes end HOLD 7 m before it, whatever stop
    line, crossing or kerbs lie past or by it (Blatiny's at the zebra's near edge, as the user drew it). The kerbs'
    clearing is no measure for it: on Ohrada's arm, streets meeting at a slant, it is MOUTH_MAX 30 m. A car's stop
    stays the stop line's (`lights`). 170 driveways; junctions joined for the lane left between them 1,790 → 1,077.
  - *A lane is not run on past its measured stations, nor smoothed from a two-way street into a one-way one*
    (`street_lay.smooth_lanes`; the user, 2026-12-13). The smoothed lane ran on along its slope over the stations
    with no measure (a junction's mouth, `src` j): Blatiny's parking way in, a one-way edge of two such stations
    before a two-way aisle whose right lane drifted 0.1 m a metre, lay 3.2 m right of its line and over the kerb;
    on Ohrada's western arm the lane against lay on the lane along for 40 m. Such a station now keeps the lane's
    place at the last measured one, and a stretch ends where the lanes against begin or end (2,384 stretches more).
    Kinks 3,280 → 3,392, ways straight on moving over 1.5 m 5,274 → 5,589: a one-way street's lane about its line
    meets a two-way one's right of it with a step that the smoothing had spread out.
  - *Ohrada's western arm is the division's, not the laying's* (3270, -141; the maintainer, PR #1223, 2026-12-13:
    "There's bus bay, one wide unmarked lane for junction exit, then three entry lanes across the bus bay: one for
    left, one for straight, one for right direction"). OSM tags 2 lanes (1 + 1; ways 1249721530, 142147147,
    1530947386) and draws the way in the carriageway's middle, the survey's kerbs 19 m apart; the right turn's link
    (way 30980038) leaves only at the junction. The division lays 1 + 1 about the line: its lane out on the entry's
    left-turn lane, its lane in on the straight one, 8 m of shoulder north of them where the exit lane and the bay
    are. The paint is in shade and unread there. Not fixed: a fact over OSM's count needs a reader that also places
    the directions' divider (here a lane north of OSM's line), #732's list.
  - *Opposite left turns keep out of each other's way where the junction has room* (`city_lanes.apart`; the
    maintainer, PR #1223, 2026-12-13: "opposing left turns should avoid collision paths if there's enough space,
    otherwise keep what fits the junction"). Of 1,836 pairs of left turns from opposite ways, 672 crossed (320) or
    passed under a car's width apart (1.8 m). Each such pair is tried with other handles; the least change that puts
    them 1.8 m apart is kept if no point more is on a fault, no curve gets sharper than 4.5 m and no other opposite
    left turn comes nearer: 326 pairs parted, each turning before the middle, in front of the other. 335 keep their
    curves (247 crossing). By the two turns' span (their four ends' furthest two), in the way before → now:
    under 15 m 62 → 43 of 73, 15 to 25 m 163 → 63 of 575, 25 to 40 m 165 → 60 of 503, over 40 m 282 → 169 of 685.
    Read on pictures: Kbelská (8040, 890) and a plain cross (2209, -3772) parted; a cross 8 m wide (-9262, -754) one
    pair parted and one kept 0.5 m apart; the large ones kept are compound junctions whose two turns lead to other
    streets and cross by their ways (1783, -4210).
  - *A turn into a driveway takes its room before the node* (`city_lanes`; the user, Starý Hloubětín 7905, 845). The
    street's lanes through a driveway's node had their ends held as at a stop line, so the right turn in began at the
    node and reached back; they are now moved back for it like a fork's. An edge whose lane goes on through a join
    keeps JOIN_SPAN 1 m of it, not SPAN 6 m (the turn's edge was 8.9 m). With the above: sharp turns 3,996 → 2,347,
    cramped paths 6,512 → 3,355, paths on a fault by the first curve 9,212 → 8,175.
  - *A cycle lane goes on straight through its junction* (`cycle_paths`; the user, same place): where a driving lane's
    path goes on within 30 degrees, the edge's cycle lanes running its way to the next edge's; 345 paths.
  - *A path keeps a car's width off a kerb* (`faults`: the path and CAR_HALF 0.9 m either side; the user, Smíchovské
    nádraží: the bus bay's exit, its middle on the road all along, ran 0.3 m off the kerb). Paths seen on a fault by
    the first curve 6,092 → 9,212, refitted clear 3,914 of the new ones; 5,298 left on a fault.
  - *A lane lies on a track only where its trams run the lane's way* (`city_lanes.onto_rails`, `on_rails`, #1188;
    measured 2026-12-14 on main's data 407bed3d). The track graph has no running direction; the timetable's routes
    give it per edge (`track_ways`, data/city.routes.json), and the structures file the track's level
    (`track_level`). The snap onto the rails took the nearer of a street's two tracks whichever way it ran, and a
    road in a tunnel counted as on the track above it: of 1,159 stretches of lane on the rails 85 (1.77 km) lay
    against the track's trams, 33 of them (0.83 km) on another level (the tunnel under Letná, 296 m), and a car on
    one met a tram head on (line 17 in rain, Modřany). Four rules, in the order they were measured: a track against
    the lane draws none, and a road on another level is not on the rails (85 → 32 stretches, 0.31 km); a lane the
    division put along the wrong track of the two takes the line of the one within PAIR 4.5 m running its way,
    also where that one only reaches its strip's edge (133 stations; a bus lane 350 m along a tram body, now on its
    track all along); a lane a track crosses keeps its line, whichever way the trams run (319 stations; its sides
    CROSS_REACH 15 m and CROSS_FAR 40 m before and after tell a crossing from a lane weaving about a track). Now 22
    stretches, 142 m, none over 13 m: 14 are carriageways a track swings across (97 m, a car gives way there), 7 a
    lane's last metres at its node (32 m), 1 a 13 m stretch with no track beside it (lane 64969). Lane stations
    drawn onto a track 7,628 → 7,058, kinks 3,392 → 3,196, lanes doubled on one strip 2,732 → 2,757 (a lane moved
    onto the track where a bus lane already lay). 87 stretches (1.31 km) lie on a track no route runs: left as they
    were.
  - *A lane coming onto a track ends clear of a tram's body* (`city_lanes.clear_of_track`, #1188; 2026-12-14). A
    driven lane 5 to 30 degrees off a track's direction whose end lies within CLEAR 2.3 m of its axis (a tram's half
    width 1.25 m and a car's 0.9 m) is ended back along itself where its middle is that far, no more than ROOM 12 m
    and leaving JOIN_SPAN of lane: 75 lanes. Lane 61798 (line 17, (-733, -2560)) came to the rails at 15 degrees and
    ended 1.5 m from the axis, the path on 3.8 m long; a car moving on that path touched our tram (0.19 m, seed 5).
    It now ends 5 m earlier, the path on 9 m long. The cars wait 1.5 m before the place their way comes within 2.6 m
    of a track's centre (`src/traffic.js` BAND, YIELD_GAP; the cars' session, 2026-12-14): with the lane's end clear
    that place is on the lane. 1,034 driven lanes ended within 2.3 m of an axis off the rails: 399 under 5 degrees
    (on the rails in all but the record), 227 at 5 to 30 (170 after: 105 end under 1.25 m, which no 12 m clears, 71
    are under 3 m long), 408 over 30 degrees (crossings: a stop line's place, not this rule's).
  - *A way's lanes by the maintainer's word* (`carriageway.lane_facts`, data/truth.json `roadLanes`, #1188): OSM's
    own keys over the way's tags, read by the division (`turn_counts`: the lanes each way) and the lanes
    (`city_lanes.turn_tags`: each lane's turns). The first fact is Ohrada's western arm (Hartigova, way 1249721530):
    three lanes towards the junction where OSM counts one. Built in a box there (2026-12-14) the three lie on the
    photo's three; the lane from the junction lies 3.5 m too far towards the kerb, in the bus bay's strip: the
    division knows no bus bay (OSM tags `bus_bay` on 21 ways of the city; this one has none).
  - *A bus bay is a strip at its kerb* (`carriageway.with_bays`, `bus_stops`, `stops_on_edges`, #1298; measured
    2026-12-14 on the pack's data acc3ef46). Neither the survey nor TSK draws a bay (Ohrada's is plain road in both)
    and OSM tags `bus_bay` on 21 ways, so the source is the timetable: the posts of the stops buses and trolleybuses
    call at (16,060 in raw/PID_GTFS.zip), each on its nearest road edge at the kerb it stands by. A post alone does
    not say bay: of 12 sampled stops with room beside lanes of 3.25 m, read on the orthophoto, the 7 where the
    division had a shoulder were bays or kerbside stop areas and the 5 with a lane at the kerb were stops in the
    lane. So a bay is laid only where the carriageway leaves BAY_ROOM 2.5 m beside its lanes at their widest (the
    class's cap), BAY 3 m wide, the lanes keeping BAY_LANE 3.25 m, at the stations 30 m before the post and 10 m
    past it the way its buses run. Over the city: 2,001 stations at a bus stop's kerb, 581 with a bay (5.8 km, 218
    bays on 211 edges; shoulders 412.4 → 406.3 km); a seeded sample of 12 bays on the orthophoto: 7 on a marked bay
    or stop area, 5 not told (shadow, a roof, no paint), none in a driven lane. At Ohrada's western arm the lane
    from the junction lies 8.0 to 3.6 m left of the road's line (8 to 3.5 m on the photo; 11.4 to 8.3 m before).
    The lanes on that division against the pack's: kinks 3,205 → 3,195, sharp turns the same, lanes off the road
    104,321 → 104,323, opposite left turns in each other's way 334 → 332. A bay is a `parking` strip whose source is
    `bus stop`: nobody drives on it, and nothing stops a bus there yet.
  - *Doubled lanes are counted where a car drives* (`city_lanes.realistic`, #1188; 2026-12-14). Of the 2,757
    stations counted as doubled (another edge's lane the same way within 2.2 m) 1,841 lay outside their lane's span
    (in a junction's mouth: no lane), 334 on two levels (a bridge over a street), 456 were two edges meeting at a
    node (a fork, a merge), and 126 edges apart: 82 on the rails (OSM draws a tram track buses may use as its own
    `highway=service` way beside the street's, and both ways' lanes take the track's line), 44 two ways side by
    side. The check counts the stations within their spans on one level (580), and those of edges apart by
    themselves (108).
  - *Why opposite left turns stay in each other's way* (`city_lanes.apart`, `left_why`, #1188; 2026-12-14): of the
    333 pairs no curves parted, 94 cross by their ends (the lines from end to end cross: turns of a staggered or
    compound junction that lead across each other, which no curve parts), 198 are parted only by curves more on a
    fault (a kerb, an island, another lane), sharper than R_MIN or turning two ways (kept: what fits the junction),
    39 by no curve of the handles tried, 2 only by coming nearer another opposite left turn.
- **Cars on the city's lanes** (`src/traffic.js` `_loadCityLanes`, `_cityLights`, #1190; the record's §8 step 4;
  measured 2026-12-13 on the lanes built with `--areas` on the batch's data 0e9adf6d):
  - *A lane is drawn as the build draws it* (`laneSpan`, the JS of `city_lanes.lane_span`): its edge's points between
    its two ends, each moved square to the segment it lies on. The traffic scenes written so (`tools/bench/scenes.js`
    `cityNetwork`) run as on a line's network to the mm at every step: the format changes no rule. On a street whose
    line the build laid on its carriageway (the file's `laid`, #1223) the line is the laid one, a place keeping its
    metres along OSM's line, and a lane of two stations or more runs on past its first and last as through its two
    nearest; the road keeps OSM's line, along which the tiles' heights are stored. A way back round an island's end runs
    through the file's knots (`connectors.k`). Line 17's 8,307 lanes (8,135 on laid lines) are the build's drive lines
    to 1e-12 m (build 080473e6, 2026-12-13).
  - *The lanes are cut at every node*, so a light may stand two lanes on: a car came off a 3.9 m unlit lane onto a
    5.4 m lit one at 6.1 m/s and went in on red (line 17 seed 1). A car heeds the light of the lane after an unlit
    next one within 60 m, and is not put in within 50 m of one that is not green.
  - *Which lanes cars drive*: `drive` only. A bus lane is not a car's (taxis aside, which the traffic has none of); a
    lane used both ways is one lane each way on the same middle. Not the lanes the file keeps for their own places
    (`local`: a car park's aisle, a driveway, a yard; 10,379 lanes): the traffic has no places to go to, so no car
    turns into one, and one whose only way on is into one leaves there, as at the traffic area's edge. Nor the lanes
    of an edge the roads file does not open to cars (`car` 0: a service road, a living street, one for access or
    deliveries only; 22,045 of the other 68,134 driving lanes), as the line network gave its cars only the others: a
    car drove a 12 m service way's lane lying on our track between Malostranská and Malostranské náměstí into our
    standing tram (line 22 seed 3).
  - *Lights*: a lane's group is shown by its junction's controller; the line game runs one for every junction a lane
    within 600 m of its routes has a group of (line 17: 426 lit lanes of 270 groups at 161 junctions, 185 controllers
    with the route's own). An approach without a group into such a junction is an unsignalled side entry (the record's
    §2) and gives way to a car coming on green: taken first come, a car on green standing behind one still in the
    junction lost its turn to each next car of a one-way street without a group, and our tram stood 455 s behind it
    (line 22 seed 3, s 8844).
  - *Heights*: a car on a lane of the ground stands on its edge's stored surface, the tiles' `network` layer
    (`src/roadHeights.js`, the record's §4): the line's height where the wheel's point comes nearest it, plus the cross
    slope on its side times the distance. A point past the edge's ends (a path through a junction), on a station
    without a height, or in a tile whose layer is not held reads the ground's lookup. On line 17 (seed 1, 60 s from
    s 10,183) the layer answered 75 % of the points, within 4 mm of the lookup at the median, 12 cm at p99 and 0.43 m
    at most. The slope is read 3 m from the line, so a kerb or a ridge nearer than that becomes a straight line
    across: the ground drops 0.5 m within 1 m beside edge 58768 at (-658, -2093). The traffic's update costs 15 % less
    (0.57 against 0.67 ms a step).
  - *A way under a bridge* (`_trackCrossings`): a path's stretch near our track is left out only where our track is on
    a bridge where the path comes nearest it and the path is LEVEL_APART off the track's height there. Judged by the
    bridge flag where it first came near (#602's rule), the paths through the junction at the foot of a bridge on line
    17 (s 13165, (-236, 751)) came near within its last metres and were left out at grade: their cars crossed without
    giving way, three of them up to 1.96 m into our tram on #1191's runs. A lane on the rails up onto Most Legií (line 22
    s 9512) is on the bridge with the track and stays. The give-way check's waits in a passing body went 3 → 0 on line
    17 (the two inside that junction among them).
  - *Every pass of the route beside a car* (#1292; `_trackCrossings`, `Route.passes`): a route takes some streets out
    and back, so a car's way can lie by two of its passes at once, one on each track. The nearest point alone saw only
    the nearer: on line 9 (seed 5, s 1173) a car on the rails of the return pass (s 27303), 2.0–2.6 m from the outbound
    pass's centre, turned 28° at the join 30454 > 30456 and its rear corner swung 1.45 m into our tram passing there.
    Each other pass within NEAR is now a stretch of its own, a place where no stretch by the nearer pass takes up that
    pass too (a way across such a street keeps its one place, with a span on each pass).
  - *Where a car is put in* (#1292; `_spawnXing`): not in a place on the tracks, nor with its front within 20 m of one
    (what it needs to stop from 13 m/s), while a tram's body is on it or a tram is within 120 m before it. A car on the
    rails with their trams may be. On line 17 in the rain (seed 1, s 1165) a car came in at 7.9 m/s 3.2 m inside a lane
    laid on our rails towards our trams (the lanes file's, #1223), 30 m before our tram, which hit it at 9 km/h.
  - *Across the strip* (#1191, the record's §1; `src/traffic.js` `carPoint`, `_across`, `_acrossWant`): a car's place is
    its lane's line moved `c.d` m across. Beside a track along its lane (our route's or the opposite one's, within 4.5 m
    and 26 degrees) it keeps its side ACROSS_CLEAR 0.3 m clear of a passing T3's body, as far as its strip lets it (its
    side 0.15 m inside the strip's edge, the lanes file's width), moving 1 m across over 6 m along and none standing, from
    8 m and 2 s before the place. On the rails (a shared lane, within RAILS 1.6 m) it stays on them; where its strip has
    no room the tram and the car take turns as before (#602). On a 3 m lane 2.1 m from the track's centre a car moves
    0.4 m and a tram passes it at speed; on a 2.5 m lane it moves 0.15 m and the tram waits (`besideTrack`). The rules
    read the moved place: the tram's look for cars on its track, the cars' boxes and look ahead, the pose drawn.
  - *Lane changes* (#1191; `_wantChange`, `_changeLane`): to the lane beside it on the same edge and way, left first,
    past a car standing 3 s or more for nothing on its way (broken down) or to turn at its junction, or one 3 m/s
    slower within 30 m where the lane beside leaves more room. Never within 25 m of either lane's end, nor again within
    10 s, nor while it gives way to a tram or stops for a light; where the car ahead there leaves 6 m and a second and
    the one behind 6 m, 1.5 s and 2 s of closing. It moves across as on its strip, 1 m over 8 m along at speed and over
    2.5 m at a crawl, on the next lane from halfway; meanwhile it follows the car ahead on that lane, and its look
    ahead is where it goes. Not into a parking or a bus lane (the traffic drives `drive` lanes only), not over a lane
    used both ways, not onto the oncoming lane (`passStopped`, `changeFaster`).
  - *A tram at the head of the queue past the tracks* (#1191; `_tramInWay`): a car does not go into a track's band
    while an AI tram stands, or will stand at its stop point within 150 m, over its way past the band, closer than its
    length and 11 m (it halts about 8 m short of what stands in its way). `_queueRoom` follows cars only. Not a place
    along the rails with their trams, where cars queue behind them anyway. Line 22 seed 5 at 801585d9: a van turned
    across our track onto the opposite rails behind an oncoming tram waiting at Karmelitská's gauntlet for ours, its
    tail 0.2 m from our track's centre, and our tram, inside the gauntlet, stood behind it for good (main so on seed 2,
    s 8395). The same run with the rule waits 8.7 m off and finishes (`tramAcrossWay`).
  - *Behind a tram at a stop with no platform* (#1191; `_stopGap`): at a Vienna-type stop, where boarders cross the road
    from the sidewalk, a lane going the tram's way beside it holds its cars behind a tram that enters the stop, their
    fronts 1 m short of the stop's area, until the tram moves again (maintainer, #1260). Our tram holds them until it
    moves off served (`departClock`), an AI tram until its dwell is over. Such a lane has its middle over 2.15 m right of
    the track, so a car on it would pass the standing tram. The tram enters from 20 m before the area, heading for a
    stop point by it (up to 40 m past its end). A car already in the area, or too close to stop short of it, drives on.
    A lane on the rails is not held (its cars are behind the tram anyway), nor a lane against the tram (the layer lists
    none). The areas come with the tiles' network layer (`stopLanes`, tools/tile_network.py of #1260; src/roadHeights.js
    `stopLane`) and name the lanes build they are of; a tile of another build holds nobody. With #1260's records handed
    to the page (lanes 080473e6: 40 stops, 36 lanes beside the tram at 29), line 9 held 2-5 cars a run at Orionka,
    U Zvonu and Zborovská, for up to 37 s, and line 17 one at Trojská for 5 s (seeds 1-5; `stopBeside`).
- **Turning loops** (`tools/track_loops.py`, #211): a path from a switch entered by its toe to one left by its toe,
  turning 170°+ street to street, its switches within 150 m, mean radius 18 m+. It finds 47 loops on DI's network,
  all real by the maintainer's review; it names each by its nearest GTFS stop, so Špejchar's loop shows as
  Chotkovy sady. The loops DI does not draw yet (Libuš, Nádraží Holešovice …) are missing
  ([decision record](decisions/2026-11-07-speed-limits-and-signs.md)).
- **Where the timetable's trams rest at a terminus** (#1161; `tools/loop_rests.py` → `data/city.rests.json`,
  `src/cityRuns.js`): the feed has no layover places, and each vehicle's waits between its trips are its own (the
  operator's vehicle schedules: Náměstí Bratří Synků holds five at 22:46, single cars, as a real-time map showed the
  maintainer). A terminus's tracks are those its lines' ways round part over side by side near its stops, each line's
  track the facts' (`loopTracks`) or the maintainer's rule: the room its waiting trams take (waits × a single car's or a
  pair's length, `singleCars`), least on the shortest, most on the longest. A default until reviewed: of the nine
  recorded lines it agrees on two (Spojovací's middle and inner tracks differ by 1 m of room). A fact may name a single
  track of the way round (Bílá labuť's loop, not the street, the maintainer, #1161): its stretch between the crossings
  and the switches to tracks a route runs. A waiting tram stands clear of the roads and footways crossing at grade
  (`city.roads.json` crossings: OSM's shared nodes, so Bílá labuť's flyover is none), each its half width (lanes × 3.25
  m, two where untagged; a footway 2 m) and 1.5 m: a track's room is its first clear stretch from the front back that
  holds a pair (Depo Hostivař's 105 and 93 m to 72 and 68, Březiněveská's outer 86 to 57). The timetable plans trams
  that arrive later to leave first (Nádraží Hostivař 119 such pairs a day, line 22's runs staying 16-27 min, 26's
  6-9), and they do: GTFS-Realtime of 8 Dec 2026 counts as many (Řepy 371 against the plan's 378, Slivenec 168
  against 157, Nádraží Hostivař 112 against 117), with no tram changing its run at a terminus (504 trams: a run stays
  with its tram while it is out of its depot, the maintainer). 769 of the 1,486 overtakes of the plan's day are
  between trams of the same arrival and departure platforms. Before the day is planned the turns are played through
  in arrival order, each onto the track that, with the queues played on until it leaves, holds the fewest behind one
  leaving later; placing it, that track comes before one with room for it (Radlická's long 4/5 behind 4/3, the other
  track for the short 4/1 and 4/4). The maintainer's review of the termini (#1161, 2026-12-09): a loop's tracks may
  part before or after its platforms (Slivenec three, its outer one 23-29 m off the others; Nádraží Podbaba two
  pairs one after the other). Where the turn's own tracks would hold a tram a minute or more it takes a spare
  (`off`): another line's track of the terminus (Vozovna Pankrác, Petřiny), the opposite loop (Ústřední dílny DP's
  11 on 95's), one no line rests on (Nádraží Hostivař's inner loop, its own platform), each passing a platform and run
  the loop's way; its trip in leaves its route after the stop before its last for the spare's platform, its next trip
  starts at the platform it boards at and joins its route at its second stop. On a platform track the first one
  waits behind its platform, its car clear of the switch before it (the placement's rear end, the stop's platform in
  `city.stops.json`, OSM's; a street stop's a tram's length back), and where the queue runs out of room the ones
  waiting pull up onto it, 5 m short of the stop sign or as far as the trams need to fit (the maintainer). A tram
  at its last stop lets its passengers off before it needs its place: choosing a track, one leaving within 2 min does
  not count against the room, the newcomer waiting at its stop for it (Dědina's line 20 kept off 26's track). A track's
  first waiting tram stands where two T3s pass clear of each other, it and one on any other track, and its room begins
  where it is so clear of the one it left, at least 15 m from either switch (#1272, read on the graph: `parting`). Clear
  is each one's half width (1.25 m), what its body sweeps on its curve toward the other (its ends out on a curve's
  outside, its middle in on the inside; the user: on a smaller radius it needs more room, which a railway's námezník
  marks and a tram network seldom does) and 0.1 m between the two; 2.6 m between the centre lines on straight track.
  The 0.1 m is the loops' own: every loop is built for trams side by side (the user, #1272), and where the 60 side-by-
  side resting tracks run parallel their spacing less two bodies and their sweeps leaves 0.13 m at the least
  (Radošovická, 3.73 m apart on a 21 m curve), 0.32 m at Starý Hloubětín, 1.33 m the median. The graph's spacing there
  is the survey's (DTMP's tram axes) within 0.2 m. With 0.25 m a side, a fixed obstacle's clearance, those two loops'
  inner tracks had no point to stand at. Before, both were 15 m from the switch, where 39 of the 62 side-by-side tracks' fronts stood
  under 2.3 m from the next track (Kotlářka's outer 1.07 m, Sídliště Ďáblice's 2.13-2.21 m), so they held the trams
  on it (from 7:00 for 30 min: Sídliště Ďáblice's 30/5 behind 30/10 for 1,216 s, Kotlářka 284 s, Výstaviště 1,457 s,
  Spojovací 4,075 s, where 30/2 and 31/11 waiting on the middle and inner tracks each had the other's body in its way
  and line 37's on the outer track, nothing near it, gave way to them at the merge with their stop free, the user's
  report; none since). Their room is 5,169 m against 5,745; on the graph of 2026-12-13, 592 waits on another track than the
  line's (546 before) and 265 stopping short of a full terminus (222), none late over a minute. Crossings OSM lacks come from
  `loopTracks` (Vozovna Pankrác's zebra). Libuš's dead end lets the last in leave first: a tram that one coming after
  it will overtake goes a pair's length deep. Where a run's next trip leaves from where the last ended (a line's
  number changing at Nádraží Holešovice, Nákladové nádraží Žižkov) it does so at once. On 2026-10-21's feed: 40
  termini, 26 with tracks side by side (61 tracks); 6,077 waits, 546 on another track than the line's, 25 on a spare,
  132 stopping short of a full terminus before their last stop, 436 waiting at it up to 2 min, 1 held behind one
  leaving later (1 min at Vozovna Kobylisy; 48 and 503 min before the review).
  `restStats()`
  and the free ride's console
  give the counts. Whose track a tram stands on (#1608): on the graph of 24 December 107 of the 1,099 waits of lines a fact
  names were on another track, 85 of them on one a fact gives another line (Březiněveská's 17 on line 3's 31 times,
  Spojovací's 30 on line 37's 46 times), for the room alone; since, one is (a single car of line 3 at Březiněveská that
  would else be held), 22 of line 8 on Starý Hloubětín's inner track, no other line's. A track given up for room costs
  nobody a late departure: none is held longer. The player's vehicle keeps to its line's track where a fact names one
  (the maintainer, 2026-12-24); the timetable's may stand on another line's "if it helps to depart in time" (2026-12-29).
  `tools/test_terminus_tracks.py --counts` gives the table per terminus.
- **Vozovna Pankrác's two arrival platforms have codes of their own** (#1608): B (`U866Z2P`) on the inner track, D
  (`U866Z4P`) on the outer, by OSM's platforms, the survey's stop signs and the timetable's points (within 3 m of each
  track), and one departure platform A. Every feed read (21 October 2026 to 11 January 2027) ends all of line 18's trips at
  B and only line 93's at D. The maintainer (2026-12-29) and the city's organiser (April 2024) have line 18 on the outer
  track, the inner its overflow. The tracks part before both platforms, so a tram resting on the outer one ends its trip at
  D: `data/truth.json` `loopTracks` says so (`arrives`, `overflow`). By the graph one pair fits each track (49 and 50 m
  clear of the switches and the zebra), where the organiser counts two on the outer. On the pinned day 57 of line 18's 97
  waits are on the outer track and 40 on the inner, and the trams stopped short of the full loop fall from 85 to 55.
- **A queue across the way out of the ones before it** (#1608): at Vozovna Pankrác a second tram on the inner track stood
  with its tail over the loop's mouth, the first could not leave past it and line 18 stood for good, on
  the pinned day from 15:20, and from 9:18 once the trams kept to their own track (`tools/bench/terminus_tracks.js` `full`, the trams alone, without
  the page's junction rules). A tram waits before that stretch now, and one that would wait in the street for it takes
  another track where one is free (`src/cityRuns.js` `_wayOut`). On the pinned day 16 of 571 vehicles' plans change, all
  at that terminus. A queue also stands over the entry switch of Spojovací's middle track (89 waits, 0.3 m from the outer
  track's way): it keeps one tram out for a minute, none late, and that is left as it is.
- **A late tram out of the player's reach** (`src/cityTrams.js` `away`, #1608) keeps its own time. Put back where the
  timetable has it, it passed the player who had held it up as soon as that one was a headway late: in the notes of 25
  December run 26/19 was 563 s late, line 26 runs every 8 min, and the timetable had 26/20 39 m from it.
- **The player's run over the graph** (#985 step 3; `src/cityRun.js`, `?line=city&trip=…&day=…`): the trip picked
  and its vehicle's next trips, each by its shape's route, joined by the shortest way a one-ended car may drive from
  one trip's end to the next one's start (`forward`: no reversing at a dead end nor in a yard; no terminus track
  chosen: the player's tram is alone on its turn). On 2026-10-21's feed: 571 vehicle stretches, every first trip on the
  graph, 542 chained to their last trip (6,848 of 7,286 trips); 29 end where the track ends for two-way trams, Libuš
  (line 17, 17×) and Pankrác (19, 12×): real single-track ends (maintainer, 2026-12-10, #1185). There the player is
  warned 800 m before the end. Only a trip reaching that end gets the menu's ⚠ and a warning at startup (#1382,
  122 trips to Libuš and 101 to Pankrác). A one-ended car has no way back and driving in reverse is not implemented.
  The city's other trams reverse there as a stand-in (`Ways` `deadEnds`), and
  the shortest way with reversals also turned at Vysočanská (31, 13×), where the forward way round its loop is longer.
  A run is driven by the line game's stop rules (`src/stopRules.js`, #1184): each stop's departure is the feed's call
  matched to the route's stop in order (`callsOn`, as the other trams' times); a trip's last stop is not timed; with
  no passengers yet a request stop is not needed. On the autopilot run 12/1 drives its first three trips (24.7 km,
  Lehovec's and Sídliště Barrandov's turns) with 46 of 46 needed stops served, none early, 4-36 s after the
  timetable, 0 points lost. A contact in the wire counts the switch button's and the heating's current as the line
  game does: the autopilot passes a turn's contact on the button, which the ride did not count before.
- **Walkers on the tiles' footways** (`src/footways.js`, `src/traffic.js` `_ringWalk`, `_groupRed`, #1192; the record of
  #1140 §3): a walk is one run of the tiles' `network` layer, joined to the runs ending on the same point (the footway
  build's mm) and, along one edge cut by a tile's edge, to its run in the neighbour tile at the point they share. On
  line 9's first stop (Sídliště Řepy, 2026-12-14 data) the 21 tiles held 5,150 walks with 19,413 links; the walkers'
  bench (`tools/bench/walkers.js`, 180 s at High) walked 344 m per U-turn against 340 on the line's walks, none left.
  - *How many* (`_density`): the lane-km and footway km within 420 m, each index entry its 20 m or what is left of its
    way (counted as one entry each, the footway km at Řepy read 38.6 km against the record's 27.4 at p90). Řepy: 5.5
    lane-km and 27.1 km of footway, so 55 cars and 800 walkers at High; Újezd on line 22: 6.8 and 26.1.
  - *A crossing's place is the footway node's within 6 mm*: the layer writes it in cm, the runs' points in mm; matched
    exactly, 16 of 384 crossings found their walks, within 6 mm all of them (1,308 walks: the crossing's halves and the
    street's own edges through the node).
  - *A signalled crossing's kerb by its place* (`kerb`: half the lanes it crosses at 3.2 m each, at least two, and
    0.8 m): the walkers wait at the kerb where their step ahead first comes within it. By the lanes, as on the line's
    walks, no walker waited for a light from Újezd to Národní divadlo in 240 s: the city's lanes end at a junction's
    mouth, where most signalled crossings lie, so no step came within 1.6 m of a lane's middle there. With it 6 walkers
    stood for their red and 12 pressed a button in those 240 s.
  - *Where the layer has no word yet*: a run's first point's metres along its edge (its stations' places) are its first
    station's and half a station, so a sidewalk's offset can be read up to 1.5 m off along the street; a run with no
    station's height is walked unseen (`under`: a bridge or a tunnel, the layer does not say which); a platform's walk
    is one whose access lies at 0 cm. A sidewalk on a street's line (`on` 1, 3) with no survey sides was walked on the
    street's line while the layer wrote no `on` (248 km of the 6,319 km walked); the layer gives it `on` and a stand-in
    place since #1303 (see *A street's sidewalk the survey gives no place*), which a walk reads where it has them.
  - **The tiles they walk come at fixed steps** (`src/networkFeed.js`, #1304): the tiles within 700 m of the tram,
    settled at the run's start and between a drive's chunks, also for the lanes' heights. Taken as the scenery's files
    arrived, one seed's run differed from the next: line 22 seed 1 in autumn on the second pack was late 779 s, then
    286 s, its walkers parting at 161-171 s. `tools/test_repeat.py` drives a seed twice and compares every 5 s.
- **Signals**: from OSM `traffic_signals` clusters near the route; never past the crossing they were
  made for (except along platforms, where the platform-head rules decide); two at one stop line are one.
  GO held for a tram in its dilemma zone (15 + v²/1.6 m). Distant signals where R < 110 m within 140 m.
  A tram standing past its signal before the crossing (stopped behind something): the cross street gives
  way whatever its lights show, and the tram waits until the cars already on the crossing are off it; a
  driver past the signal no longer sees it (maintainer, #268).
  **The city's** (`data/city.placement.json`, `tools/city_placement.py`, #1025) are the same rules run along every
  timetable route over the graph (574) and, for the 1,795 edge-directions no route takes, the track through them 300 m
  either way; a signal is one where walks find it on one track within 8 m, and where the walks through it decide
  otherwise (graph 40d6f444: 81 of 745 signals) it lists them by the leg they leave or arrive by. Read so, each route
  gets its own walk's signals back for 99.5 % of its trips' signals (`--check`). Against the five lines' own direction
  (main 6d6ca71): line 17, the one built with OSM's tram crossings (`line17.signals.json`), 43 of 43 signals the same;
  the other lines' differences are those crossings (the city reads them everywhere: placed again without them, the
  walk gives the line's), OSM's signals projected onto the graph's tracks instead of the fitted path (3), and a road
  at a shallow angle the graph's edges never come within 1.2 m of (line 22 s 14347, 14.6 m). Stops keep the city's
  signs (`city.platforms.json` `points`); a terminus's point differs by the line's 2 m before its route's end. OSM
  tags no tram way with `maxspeed:forward`/`:backward` (0 of 2,625, extract 2026-11-04): one speed both ways.
  **Which of OSM's signals stand for a tram's head** (#1068, `tools/placement.py` `guards`, `on_tram`, `raw_signals`,
  `place_signals`). A tram head stands at a platform's end, or at the edge of a junction before the tram enters it;
  inside the junction and at its far end there is none, in any direction: the junction's controller covers it whole,
  with the pedestrians' signals, which don't concern trams (maintainer, #732, #1068). OSM maps the tram's own heads on
  the tram way here and there (`railway=signal`, or a traffic signal on the tram way: 337 nodes, 336 within 1.5 m of the
  graph's track): such a head stands for its own track alone, the way it is tagged to face, where it is mapped
  (`tramHead`; before, a 30 m reach took the loop's head at Královka onto line 22's track). Mostly the junction's car
  signals stand for the heads; one does only where what it guards meets a tram track at the street's level: its road
  ahead (40 m, straight on through the junctions) or a footway or a street meeting its road within 12 m. Not where a
  bridge or tunnel parts them (Modřanská's embankment and bridges on line 17: V Náklích, Komořanská, Československého
  exilu pass under the tram), nor where the crossing it guards on the route's own track lies over 15 m behind it
  (Plzeňská's carriageway signal at Makovského towards Řepy). A car signal on a carriageway beside the track guards
  nothing the tram crosses (Bělohorská where the Královka loop crosses its lane, Pod Krejcárkem). A car signal tagged
  for one way of its road (`traffic_signals:direction`) on a road within 30° of the track stands for the trams going
  that way alone (the city's placement, `road_way`, #1234): in Trojská OSM maps one each way, 52 m apart, where trams
  and cars share one stop line going west and stand apart going east (maintainer, #1234), and both stood for both
  ways. City-wide it took 10 of 605 heads, each the other way's: 3 moved within their junction, 4 left with another
  head of the trams' way, 3 with none (Holešovická tržnice and Kotlářka, where OSM maps the other way's alone;
  Dubečská's fire station, whose signal for the trams' way the rules don't take). The other way's still mark where
  the junction is (`junction_middles`): without them its middle, between its first and last signal, came short on
  165 heads (Nádraží Braník's 19 m, under the railway bridge); with them 11 differ, where the groups changed. A signalled
  pedestrian crossing whose footway meets the track stands for a head where no other signal stands within 45 m (the
  stop's crossing at Bertramka, OSM `highway=crossing` `crossing=traffic_signals`, no `traffic_signals` node); beside a
  junction's signals it is that junction's. A head whose stop line lies before the last conflict of the junction the
  head before it lets the tram into, conflicts chained within 30 m, is dropped (`inJunction`): Balabenka towards Lehovec
  has the platform's head alone (its crossing, Čuprova 24 m on, the branch's crossing 29 m further), the other way
  Českomoravská's alone. The maintainer's word on a head decides over these rules (`data/truth.json` `tramSignals`, by the OSM node and the
  way the tram runs; answered in `reports/review/tram-signals.json`, `tools/signal_review.py`: 10 cards for each class
  of the heads the change moved, the rest following the answers): a head kept or dropped, in one direction or all, and
  one whose stop line is placed on the map has it there (`placedHead`), the head itself placed apart (`pole`: a head
  and its stop line can stand well apart: Erbenova's, from the centre, for cars and trams alike, stand level with the
  middle of the zebra, the stop line before it). OSM can be out of date: Bělohorská's
  junction with Myslbekova (the Královka loop's switch) has had its tram and car signals taken down, the switch lamps
  alone remain (maintainer, #1068), while OSM maps three heads, three car signals and three signalled crossings there. OSM's mapped heads lie 0–6 m before their junction's first conflict at
  67 of 131, 6–15 m at 35 (2026-12-05 extract); Erbenova's, 13 m before it, stands 9 m further on, at the side
  street's corner (maintainer, #1068, a street-view photo), so where a mapped head stands is the review's to settle.
  A head alone on a facing switch's legs within 18 m past its fork, whose routes leave by another of its legs, stands
  1.7 m before the fork as the joined ones do (`one_head`, #1399): 14 heads, among them Olšanské náměstí towards Flora,
  0.3 m past the fork on the straight leg, which showed straight to the trams turning right (the maintainer: straight
  or right by the route). Heads the city page draws within 1 m of each other are drawn once (`one_place`, #1399), the
  others `shownBy` it, which shows each route's aspect: 6, among them OSM's 4415534262 at Flora, whose two records on
  the two legs of a fork stood where the legs cross.
- **A head stands for every tram that passes its stop line** (#1607; the maintainer, 2026-12-24: a tram off any route
  registers at a signal head, also on track no timetabled route uses). A head's `s0` lies past the fork on one leg
  once `one_head` has moved it before the fork, and a route was given its heads by `s0` alone: 36 heads were unknown to
  the trams of a leg, 19 of them on timetabled movements (about 5,700 trips a day), which passed them at stop with no
  call. The page and the tools now read a head by its stop line too (`signalRecords`, `walk_signals`); a leg the build
  says has none (`none`) keeps none. With no contact on its way a tram calls 140 m before the line, F8's signal line says so.
- **Two tracks can join at the very node where a fork begins** (Vinice, Smíchovské nádraží, by Červený Vrch; #1607): the
  graph then has two switches for one set of points. The head goes before the fork on the track of the most trips with a
  stop line on the other (`lines`), and the points have one lamp (`lampOf`); before, the head stood on Vinice's loop
  track while lines 13, 22, 26, 4, 7 and 91 came by the other, and number 639 hung twice with one of the two blinking.
- **Gauntlets**: opposite route < 1.8 m away for ≥ 25 m along one continuous opposing traversal
  (needs exact `Route.nearest`, which refines onto the chords: 4 m samples read 0.3 m tracks as up to
  1.9 m apart).
- **Contacts** at switch − 22 m (real positions unknown), worked by the pantograph, moved out of stop
  zones and signal queues; all switches manual on purpose (driver skill).
- **Catenary poles** march out past tracks and carriageway to the kerb; a building within 5.5 m gets a
  wall rosette, else bracket arms. The build stands them (`tools/catenary.py`, the feature layer's `catenary_pole`
  and `wall_rosette`, `rule:placement`, #14): on lines 9, 17, 22, 23 and 37 its 5,202 supports are the page's own
  to the float. The page still runs the rule for `route.kerbAt`, where the signals and signs mount.
  **The city's** (`city_records`, #973) stand by the same rule along the graph's edges, joined into runs through the
  switches (621 runs of the 2,404 edges, the longest 22 km), a station beside one a longer run carries taking none:
  12,514 supports (10,628 poles, 1,886 rosettes) on 347 km of track, 36 per km. Within 17 m of a line's route they
  are 8 to 35 % more than the line's own on lines 17, 22, 23 and 37 (1,319 to 1,217 on line 17, 753 to 557 on line
  23): the branches, loops and depot tracks a route passes carry theirs too. Line 9's route runs both tracks, so its
  own rule hangs a set of spans over each (1,662 supports to the city's 1,379). A line's support has a city's one 4
  to 9 m away at the median: the spans start elsewhere, so the two sets are not the same places.
  **From the survey** (#277, `catenary.survey_points`, `Rule.supports(survey=…)`): the spans hang from the supports a
  source has, the two sides within 12 m along one span, a centre pole between the tracks too (1 m off a track's axis
  and more); a pole alone within 9 m of the route carries an arm, a rosette or a far pole alone a span to the
  rule's anchor (none found: it carries nothing, as the page draws no arm further); the rule's stations fill a gap over
  1.5 intervals evenly and go on past the survey's ends (`fill`).
  On straight track (R ≥ 200 m) the surveyed spans follow each other at a median of 24–28 m (quartiles 18–35 m), in
  curves under 100 m at 16–17 m: the rule's interval on the straight is 25 m since #277 (it was 32; the maintainer).
  Measured 2026-12-05 along the routes, rule alone → with the survey: line 17 797 → 850 spans, 857 of its poles the
  service's, 183 rosettes the archive's brackets, 299 rule poles left; line 22 750 → 854, 824 / 332 / 324. Of the
  surveyed supports alone on their side, 21 % had one across within 12 m and 52 % none within 60 m.
  **Gates, and supports on bridges** (#1234, `tools/support_fit.py`, 2026-12-23): Barrandov's line has 57 arches over both
  tracks and the bridge below Krejcárek 21 portals; DPP's points are their feet, up to 0.8 m askew, and nothing else stands
  between two (the rule had stood pairs of poles half way). Not every pair there is an arch: straight masts 284 01 and
  283 07/283 08 stand 3 and 9 m from one, told by their shadows on the orthophoto. The orthophoto is set on the ground:
  Krejcárek's deck lies 1–1.5 m aside in it, so feet clicked there are off by as much. A bridge's supports stand in a row
  a fixed way in from the deck's edge, each side its own (0.1–0.4 m on Dvorecký most, 2.0–2.5 m on Čechův). In
  Klapkova and by Palmovka masts carry an arm over both tracks although an old wall bracket or a mast stands across.
  A pole the maintainer placed moves by 1 m at most unseen; eight at Krejcárek's portals that would go farther, or are
  DPP's foot a second time, stay until answered (`tools/gate_feet_review.py`, `reports/review/gate-feet.json`).
  **A support's height on the tiles** (#1174, `tools/tile_features.py` `stand`): the tiles' ground holds one level a
  place, so under a bridge it is the ground below the deck. On batch N's data (2026-12-10) 455 of the city's 11,256
  poles stood more than 2 m under their own rail, from the river or the valley up to the wire (351 by the rule, 94
  surveyed, 10 facts; 144 of them on the two tracks of the Barrandov line's viaducts): they now stand on their track's
  structure, their foot 0.5 m under the rail. 110 stand more than 2 m over their rail (75 surveyed): the ground rises
  from the track to them by 2–10 m, on a slope or a wall's top above the track, or the track runs under a structure
  (no pole drawn there). They keep the ground's height; the build hangs the span 1 m over such a pole's foot where the
  span's own height is not 0.3 m over it (`tools/tile_features.py` `hangs`, the record's `hz`; the page's `anchorZ` before
  #1059), where it started inside the hill. They stay so (maintainer, #1174, 2026-12-11), but only their tops show: a mast on
  ground 3 m or more over its rail ends just over its rope (maintainer, #1234, 2026-12-25; 27 measured by their shadows,
  `docs/research/overhead-supports.md` "Masts on ground above their track").
  In the data of 2026-12-10 they are 103 (77 DPP's, 24 by the rule, 2 facts), each named by its nearest stop: Čechův
  most 19 (2.2–5.8 m over the rail), Michelská 13, Nábřeží Kapitána Jaroše 11 (to 7.9 m), Chotkovy sady 10 (to
  8.9 m), Malostranská 6, Královský letohrádek 5, K Barrandovu 5 (the rule's, 8.2–8.8 m), by Dlouhá třída 5,
  Chaplinovo náměstí 4 (to 10.2 m), Malovanka 4, Těšnov 3, and 18 more over 14 stops. What stands at each (a slope, a
  wall's top, a road above the track) was not looked at pole by pole; the 15 by the rule 5.0 m and more over their
  rail (K Barrandovu, Nábřeží Kapitána Jaroše, Chaplinovo náměstí, Královský letohrádek) are for #1060's corridor step.
- **A centre pole carries an arm to each side** (#1138, `src/catenary.js`): a pole with a track on its outer side gets an
  arm outwards too, 0.8 m past the farthest track there, beside its span or its arm over our track. Before, the outer
  track's hanger hung from nothing: on line 17 at 228 of 838 spans (Trojský most's poles 147 05 to 07 among them; the
  maintainer, #1138); the lint's `catenary` counts a track with no span or arm over it, 0 on the five lines after.
  In a junction's web (#1234) the track beside a rope hangs from other ropes, so there the lint asks each such track for
  a hold of its own within 12.5 m along it, half the rule's spacing on a straight.
  The tiles drew the build's records, which had no such arm: on the line game's default since #1145, Trojský most's
  poles 147 04 to 08 held one track's wire only (the maintainer, 2026-12-10). The build now gives them (#1174,
  `tools/catenary.py` `outer`): a track within 6 m of a pole on its far side from the pole's own track, with no span of
  its own within 1 m along it, takes an arm from the pole, one a track (a switch's edges that run together are one).
  On batch N's data 815 of the city's 11,256 poles take 964 arms.
- **A bridge's poles stand at its parapet** (#1174, `tools/catenary.py` `deck_edge`, `bridge_lamps`): the rule stood
  them 8.4 m from one track (`BRIDGE_LAT`), wherever the deck's edge was. On the eight river bridges with trams 160 of
  196 poles within 20 m of each bridge's road were the rule's; on Mánesův most its 32 stood at 6.9 m (on the sidewalk)
  and 9.9 m from the road's axis, the lamp posts on the parapet at 8.3 m. The survey's decks (`data/city.dtm.json` areas of level 1 and more) measure these
  bridges within 0.5 m of OSM's outlines (15–33 m across): the rule's pole now stands 0.3 m inside the deck's edge,
  walked out from the track. A bridge's lamp posts carry the wire (the maintainer, 2026-12-02, #277), and were no
  support of the build: the archive's lamp posts (plain and decorative) within 12 m of a bridge's track with no support
  of a source within 20 m are now (76 in the city; Trojský most's 104 lamps stay lamps beside its 12 DPP poles). On the
  eight bridges the rule's poles fell from 160 to 115 and 36 lamp posts carry the wire. The pole review made no card on
  a bridge (it counted the lamps as supports known); the maintainer's review of where they stand is
  `tools/bridge_poles_review.py` (`reports/review/bridge-poles.json`, 53 cards over 8.4 km of bridges' track), its
  answers poles in `data/truth.json` `tractionPoles`.
- **The orthophoto shifts a raised deck** (#1234, 2026-12-24): IPR's photo is laid on the ground's height, so a street lamp
  beside the bridge below Krejcárek stands on its surveyed point in both flights, and the deck 9-17 m over the ground does
  not. At 12 surveyed portal feet the April 2026 flight shows them 1.0-2.4 m north of the survey, that of August 2026 1.1-2.4 m
  south, both 0.5-1.3 m east; about 0.11 m a metre of height, more or less with where the camera flew over.
  (The summer flight is that of 12-13 August 2026: the service's own description, 8 June 2024, is stale, #735.) The survey is right: the archive's
  poles of 2022 (606010) and its lamps on them (606560) agree within 0.6 m, and keep one place by the manhole at each
  portal (606081). DPP's records of the poles say "odvozením" (derived), accuracy class 9: they are the archive's points,
  so the record's date says nothing of a rebuilt bridge. **What to anchor to on a bridge**, best first: a surveyed point; for a gate's
  foot without one, the other foot and square across the track (within 0.4 m of the next here); the other foot and the vector between
  the two feet on the photo, both at one height and so shifted alike; a single flight's place never, unless moved back by
  what the nearest surveyed point is shifted. Eight poles placed on the April photo alone at its north end stood 1.3-2.8 m off by this and
  are settled so (`supportGates` `placed`). **The other bridges** (the maintainer's word, 2026-12-24): the 133 placed poles on
  decks over 4 m high with no surveyed overhead-line pole within 3 m were read on both flights. The shift is no one figure: the April flight
  draws most Legií's two halves 1.4 m and 1.7 m towards each other (two exposures meet along the tracks), Hlávkův most 3.2 m
  south, Libeňský most 1.5 m north, and August 2026 moves Libeňský's rails 0.15 m only. So it is measured at each pole, from the
  surveyed rails, gutter inlets (106300) and lamp posts (606560) beside it. 26 poles were a surveyed lamp post placed 0.3-2.0 m off it and
  stand on it now; most Legií's 12 stand where the two flights agree less their shift, 0.3-3.0 m from where they were placed (8.3 m
  either side of the tracks' middle, on the deck's surveyed edge). `poleWas` keeps the maintainer's place, and an answer
  imported again keeps the correction (`tools/pole_review.py` `corrected`). A pole on a surveyed lamp is moved onto no row
  (`tools/support_fit.py`). **Not settled**: along the track Barrandov's western viaduct has nothing surveyed to
  measure by, and its two flights differ by up to 1.6 m there (the eastern one's by 0.2 m); its arches stand 13.0 m
  wide on the parapet's outer face in both flights, 0.5 m a side past the surveyed deck's edge, where the build has
  them 11.2-11.8 m wide on the deck.
  **Where no pole stands** (the maintainer's word, the same day): eight marks of the rule's, confirmed on the cards (Mánesův most 4,
  Palackého most 2, north of Hlávkův most 2 in the roadway), show no pole and no shadow in either flight. A ninth, in the road at Lihovar (the maintainer,
  2026-12-25), is on none of the photos of 2022, 2024, 2025 and 2026; it had pushed DPP's 108 35 out of the build. Taking
  them out is not enough, the rule stands its own there again: `tractionPoles`
  `none` lists them, and the rule stands no span with a pole within 6 m of one (`tools/catenary.py` NONE_NEAR). North of
  Hlávkův most DPP's 039 25 to 039 28 stand in pairs 15 and 17 m askew along the track; there the span goes from pole to
  pole. On Palackého most's west part three pairs of poles stand on the bays, read on both flights.
- **Air nodes between a bridge's poles** (#1174, `tools/catenary.py` `air_nodes`, `src/tileOverhead.js`): a bridge's
  poles may stand farther apart than a span, the spans between them hanging from nodes in the air, each held by a wire
  from the pole or node before it to the one after it (the maintainer's drawing, 2026-12-10). The maintainer's poles
  stand 42–46 m apart on most Legií and 33–36 m on Palackého most (the bridge pole review's first two cards), where the
  rule stood its own every 25 m. A gap between two surveyed stations on one bridge over 1.2 intervals (30 m on the
  straight), with a pole past the outer track at both its ends on both sides, gets evenly spaced nodes, no span over
  1.2 intervals, two at most (a longer gap gets the rule's poles); a node stands a third of the way out from the outer
  track to the poles' line, at least 1 m past the track. Between centre poles (Trojský most's) the wire hangs from their
  arms: no node. The city has 36 nodes, their ties 30–48 m apart; the eight river bridges 34, where the rule's poles fell
  from 115 to 85 (with the 18 poles of those two cards).
  Two nodes in one bay are tied to each other and both record the wire between them (Štefánikův most, six such). The page
  draws each wire once, straight from the height its node is tied at to the height of what it is tied to; drawn level at
  each node's own height they were two wires 23–41 cm apart, and ended up to 1.5 m off a pole's own rope on a slope (the
  maintainer, 2026-12-27, #1234). A record's `ties` have no height: where the far end stands in another tile (8 wires of
  the city's in the published data) the wire goes on at the slope of its node's other one, within 3 cm of the pole at 6
  of the 8; the other 2 belong to a node with both ends in other tiles, level and 12–14 cm off.
  **Air nodes across a street** (#1234, `street_node`, the maintainer, 2026-12-24): where a street has a pole or a
  rosette on one side only, the other end of its span hangs from a node tied to the poles before and after on that
  side. The rule stood its own pole or rosette there. Read on both flights (April 2026, August 2026) at 40 places with
  real poles each way: no pole of the wire's at any mark, the node seen at 6 and likely at 7, up to 4.5 m along from our
  station; most of the others are in shade or under crowns. One of the 40 has masts with arms over both tracks that
  DPP's map lacks (−284, −1114): a node there is as wrong as the pole was. The rule hangs one only between two poles no
  more than 45 m apart, on a straight, with no lamp post or pole of the archive's at or past the mark and no other track
  between them: 83 places. Where both sides are the rule's (a long gap between real supports) no node was seen at 28
  places; at 4 with 38-39 m between real poles, a cross wire shows at each end and nothing between, so what is wrong
  there is the span itself (SURVEY_GAP_CURVE between two walls, #1487).
- **Webs over junctions** (#1234, `tools/overhead_webs.py`, the maintainer, 2026-12-24): a junction's wires hang from ropes tied to
  each other in knots in the air, and IPR's orthophotos of 2022 to 2026 show them ([how they were read, the
  strategies](research/junction-webs-2026-12.md)). The webs read are `data/truth.json` `overheadWebs`: the build puts their ropes
  (`catenary_rope`) in the place of the rule's spans within 10 m along the track of a wire they hold, with every height, and the page
  draws them. The rule goes on at the junctions not read. Traps: a dark line along the track is the contact wire's shadow, no
  rope; a line at one place in years whose photos lean opposite ways is paint; the setts between tall houses hide the ropes
  in every year. DPP's list is all but whole there: 434 of its 501 poles in the squares read carry a rope, 66 of them
  poles our rule had in no use; of the archive's other posts (606010) one in twelve does, of its other lamp posts one in
  fifteen. The archive has most of DPP's poles as posts of its own, so a post within 0.6 m of one is that pole. Three of its poles stand 2 to 6 m from where the list has them (`moved`).
- **A track beside another hangs from its span only where the span crosses it** (#1174, `tools/catenary.py`
  `city_records`): a run's station beside one a run before it carries hung from that one's supports, a span or an arm
  over its own track alone; under the arm the other track's wire hung from nothing. And a run passing a place twice (up
  one track and back down the other round a terminus' loop: Barrandov's line, 8 km apart along it) stood the rule's
  poles on both passes, 1–2 m apart along the track (the maintainer saw them on the viaduct, 2026-12-10). A station now
  hangs from one beside it, of another run or of its own more than 64 m along it, only where that one has a support on
  both sides. Against the rule before: the rule's poles 11,203 → 10,942, rosettes 2,982 → 2,886, pole pairs under
  2.5 m apart 201 → 100, gaps over 45 m between a track's spans outside the tunnels 167 → 46 (131 closed; 10 new, of
  46–55 m on 8 edges).
- **A run that comes by a place twice meets a surveyed support on both passes** (#1174, `tools/catenary.py`
  `Survey.along`, `Rule.supports`): the 10 new gaps had three causes in the rule, none at their places. A support was a
  station at its one nearest point of a run, so the other pass (the other track, more than 64 m further along the run)
  saw none: it stood the rule's pole 1–2 m beside the real one, and where that pass's station was then left out the
  real pole was in no record at all. A surveyed station left out beside a span lost its pole's arm with it, and the
  track under the arm hung from nothing. And a far pole that holds no wire (over 9 m off, no place across) still
  counted as a station, so the rule's own kept away and left two intervals bare, 47–53 m. Now each pass has the
  support; a station left out keeps a pole alone within 9 m as an arm; a support that holds nothing is no station.
  Against the rule before: the map service's poles in the records 6,926 → 7,184, the bridges' lamp posts 48 → 55, the
  maintainer's poles 172 → 183, the rule's poles 3,796 → 3,230, pole pairs under 2.5 m 100 → 63 (a surveyed pole beside a rule's
  46 → 9), air nodes 36 → 42, gaps over 45 m 46 → 37, all of 45–61 m. 8 of the 10 are closed. What is left is not
  looked into: the 37 gaps lie mostly on both tracks of a pair where a station of the rule finds no place for a
  support on either side, and 48 of the 63 pairs are two of the rule's poles, a fan of short tracks round
  (−6340, 1420) among them. One more cause is known and left: surveyed supports on one side within 12 m along are one station, the
  nearest the track carries and the rest stand by (3,274 such in the city, spread evenly from 0 to 12 m, 1,526 of
  them two poles), so a row of poles 5–6 m apart on a tight curve gives one station and the rule's station may fall
  beside one that stands by. **A section insulator's number never goes missing so** (`INSULATOR`, `lost_insulators`,
  #1545, 2026-12-30): an insulator hangs from a support of its own between the others, 7 m from the next by Michelská
  (ÚD 198) and 12 m by U Zvonu (ÚD 108), and where a nearer pole took its place its diamond on the wire went too, at 13
  of DPP's 265 numbers. Such a pole is a station of its own on the tracks beside it; 11 of the 13 are seen on the flights
  of April or August 2026 where DPP's survey has them, ÚD 10 and 29 lie in the shade. The maintainer, 2026-12-30, on both
  places: "we should keep both, the section divider appears as additional span and the regular one should be kept as
  well". It is asked of the whole city, once the tracks have their supports, never of one run of track: a run sees poles
  22 m off, and asked so it hung ÚD 45 from tracks 16–21 m away that another run had 3.5 m off, and two insulators 3 m
  apart where a number has two poles (43, 64, 268; both real at ÚD 64: the second stands by, as before).
- **A cover on a bridge over the water lies on the deck** (#1138, `ground.deckOver`, `src/streets.js`): the archive's
  points have no height, so a cover or hydrant goes onto a surveyed deck only where the ground under it is the water or
  has no surveyed surface; under a viaduct over a street it stays on the street. Trojský most's manholes lay on the
  river, 9 m under the deck. The city's tiles are not covered: their `gz` is the tiles' ground, which has no decks yet.
  They are since #1174 (`tools/tile_features.py` `Decks`, `on_decks`): on batch N's data 1,999 placed records lie
  inside a deck's outline more than 2 m under the deck (the deck a median 8.7 m up). 785 have the water or no surveyed
  surface under the deck and lie on it by the same rule (covers 441, lights 315); 1,214 have a surveyed street under
  the deck too (covers 768, lights 352) and keep the ground's until the maintainer's sample
  (`tools/deck_points_review.py`, `reports/review/deck-points.json`, 76 cards) calibrates their rule; an answer is a fact
  in `data/truth.json` `deckPoints` over any rule.
- **DPP's pole numbers say tram or trolleybus** (#277, measured 2026-12-05): the tram's series are 0xx–2xx (6,572 of the
  archive's 6,609 numbered poles), the trolleybus's 6xx–8xx (832 of the 834 numbered poles along its routes). The map
  service describes both `JDCT (tram)`; `catenary.TROLLEYBUS_SERIES` keeps the trolleybus's from the tram's spans.
- **What the map service's kinds are** (#277, the maintainer's sample review `reports/review/ti-samples.json`, 92 of
  108 cards answered 2026-12-06; `tools/ti_review.py --tally`): THMP's hooks on buildings, 11 of 12 a lamp's span wire
  only (no tram support); the city's "traction poles", 6 of 12 a lamp only (4.2–14.7 m from DPP's nearest pole), 3
  carrying both 2.5–3.4 m from DPP's (the same pole recorded twice), 1 carrying both 27.6 m from any, 2 unsure (so
  `catenary.alone`: one counts only with no DPP pole within 20 m); Správa železnic's traction poles 11 of 12 the
  railway's; DPP's `NB`/`ÚD` 6 of 12 an insulator or a feeder seen, 6 unsure (the trolleybus's too new for Street
  View: accepted as given); the lattice masts the airport's lighting masts (11 of 12) or power pylons (12 of 12); the
  lighting poles lamps. The surveyed supports go 12,583 → 11,246: the 1,285 hooks out, 93 city poles by DPP's.
- **Where the hooks on buildings are** (#277, `tools/ti_scan.py` with its `streets` phase, 2026-12-06): the map
  service drawn in 5,112 windows (117.5 km²): every street within 3 km of Staroměstské náměstí (421 km of OSM's
  residential and larger), 20 % of the city's 6,748 km. 1,569 hooks, by distance from the square: 257 within 1 km,
  905 at 1–2 km, 367 at 2–3 km, 13 at 3–4 km (every street within 4 km drawn), 27 further. They are the old town's:
  a lamp on a span wire between two facing hooks (#734).
- **The archive's one point a wire says how many lamps hang on it** (#1089, 2026-12-27): in the middle for one (Lidická, 5 of 5 wires), at
  about a third for two (Ječná 20 of 20, Spálená 5 of 5, Vodičkova 15 of 17), as the maintainer's photos have them. How a lamp in a
  roadway is told from a column: [street lamps](research/street-lamps.md#lamps-on-wires-over-the-street-and-none-in-the-roadway).
- **The map service knows the street lamps but does not draw them** (#277, 2026-12-06): asked at 40 of the archive's
  lamps (606560), its supports layer answered a public lighting pole at 24 (13 of 20 within 2.5 km of the centre, 11
  of 20 further out), but its drawing round them is blank, and an answer carries no position. So no scan finds them;
  the lamps' positions come from the archive (#734). What an answer says (#1089, 2026-12-06: 372 archive lamps
  sampled by the nearest OSM way's class and three distance bands from the centre): a lighting pole at 183. That is
  72-75 % on primary to residential streets and footways, 47-56 % in parks and on paths and pedestrian streets, 25 %
  on service roads and of the decorative lamps, 0 of 24 lamps on buildings. The material is `kovový` at 178 and
  `nezjištěno` at 5. No pole type, height, arm or luminaire. Kept by Technologie hlavního města Prahy (178) with its
  register number (`evidencnicisloobjektu`), entered 2024-2025. So it confirms that a lamp still stands but cannot
  choose its model.
- **No attribute of the archive's lamps tells a lamp's type or its arm's way** (#1089): the second layer's angle is 0 on all
  39,420 of its points along the network, and the decorative code stands on plain lamps too. What they do tell, the lamps
  shared with overhead masts and the doubled records: [street-lamps.md](research/street-lamps.md#what-the-sources-hold).
- **The archive's lamps over the whole city** (#1089; `tools/city_points.py --prague`, `raw/dtmpoints/prague.json`,
  fetched 2026-12-06: 1,127,491 points of the kept kinds, the server's own count). 222,878 lamps (on poles 220,932,
  decorative 757, on buildings 1,189), 160,907 once the second layer's twins within 1 m of a first-layer lamp are
  dropped. OSM's ways inside Prague cut in 10 m pieces (measured against every lamp, 25 m reach):

  | OSM's ways | km | an archive lamp within 25 m | no archive point of any kind within 30 m | `lit=yes`, no archive lamp |
  |---|---|---|---|---|
  | primary to motorway | 768 | 637 (83 %) | 53 | 39 of 567 |
  | tertiary | 536 | 423 (79 %) | 62 | 16 of 260 |
  | residential, living, unclassified | 2,254 | 1,937 (86 %) | 80 | 95 of 979 |
  | pedestrian | 114 | 79 | 15 | 12 of 55 |
  | service | 1,630 | 799 | 418 | 32 of 157 |
  | footway, steps, cycleway | 4,614 | 3,760 (81 %) | 341 | 144 of 1,566 |
  | path, track | 1,995 | 247 | 1,461 | 1 of 7 |
  | in parks, gardens, cemeteries (OSM's closed ways) | 151 | 95 | 30 | 4 of 41 |

  Where no archive point lies within 30 m the archive never surveyed: 211 km of streets (residential and larger,
  pedestrian) in 1,308 places, 180 of them over 300 m. The largest are at the city's edge (Radonice, Nedvězí,
  Netluky, Kolovraty, Žabovřesky, Baně, Kateřinky, Lochkov, Lipence, Řeporyje: new houses and field roads alike); two
  in the inner city, Holešovice by the river (50.0996, 14.4463, 2.3 km) and Troja (50.1134, 14.4237, 1.3 km). OSM's
  20,651 street lamps: 16,584 have an archive lamp within 5 m (most likely taken from the same survey), 3,399 none within
  15 m, 418 of those where the archive never surveyed. The second layer's dates (`dat_zmena`) are its loads (2018,
  2022), not a lamp's age.
- **The archive's second point layer holds the poles along the tracks** (#973, #277; `tools/city_points.py`, fetched
  for the network 2026-12-02: 396,081 points within 60 m of a track). A line's fetch reads `DTMP_CUR_TMISZNAK_B`
  alone: 3,656 poles (606010) round the city's tracks, 1,363 of them over 25 m from any. `DTMP_CUR_TMISZNAK_ADS_B`
  has 7,593, of them 7,519 within 25 m of a track and 3,963 within 8 m: by where they stand, the overhead line's (the
  layer does not say what a pole carries). With both layers 5,109 poles stand within 8 m of a track's centre, 15 per
  km, and 10,900 poles and lights on poles, 31 per km: the rule's own density (10,628 poles, 31 per km), though only
  597 of the rule's poles have a surveyed pole within 2 m (3,634 within 8 m). The overhead line's wall brackets
  (606031, first layer only): 3,069, of them 2,584 within 15 m of a track, against the rule's 1,886 rosettes (491
  with a bracket within 5 m). The layers repeat each other: of the second's lights on poles 23,101 of 39,420 have a
  first-layer one within 1 m (13,966 within 0.1 m: a light is recorded at its lamp or at its pole), of its manholes
  25,342 of 44,176 within 0.5 m, of its poles 1,202. `features.py` `twins` keeps such an object once (90,946 dropped);
  the city's file holds 317,615 records with both layers (249,094 with the first). The current DTM's own supports
  (DPP's poles by number, the section insulators) are no longer open data (#277).
- **Tram streets**: a road within 2.6 m of a track over 60 % of its length is widened 3.2 m per track.
- **Cars' curve speeds** (`src/traffic.js` Path.curveSpeeds): 2.5 m/s² sideways on the circle through each lane point
  and its neighbours, 1 m apart. A few millimetres of noise reads as a curve there. The lanes' points rounded to the cm
  took the lane points cars drive under 50 km/h on line 22 from 9,161 to 17,206 (5,368 of them slower by over 1 m/s),
  and the seeded trams came later behind them (late 7.6 → 26 s over 15 seeds). The network file keeps its paths in mm:
  9,261, none slower by over 1 m/s (`tools/network.py` path_mm, #658).
- **Pedestrian crossings** (#146): the reported line 17 ZPS sidewalk spans both tracks, 6.3 m along
  and 15.2 m across, with an independently mapped OSM zebra. Its drawn surface was 86–98 mm above
  the rails. Short survey patches crossing track need a nearby transverse mapped pedestrian way or
  an outline spanning the full track ribbon. The latter test matches 30 of 37 independently mapped
  survey crossing sites on lines 17/22; it adds eight sites without mapped footways. Narrow side
  patches stay unchanged. Crossings clear every overlapping same-level track, with refined ribbon
  triangles and survey outlines so their kerb faces also follow the height transition. Downward rays
  miss a vertical kerb: the crossing check intersects its drawn top edge with rail-head chords too.
  Decisions are in `window.game.route.ground.pedestrianCrossings`.
  `--checks crossing` retains raw hits and source IDs, and fails on unexplained crossing obstructions.
  Geometric side-surface classes have separate counts and places for rebuild comparisons. A walkable
  patch over the rail head within 6 m of a track, with no crossing evidence and not spanning the track,
  keeps its survey height (`crossingSurveyReview`). Since #444 (PR #466: the survey's ground-level
  triangles flipped to constrained Delaunay) none of them covers a rail head: on 2026-11-11, line 17 had
  four beside the route's rails (U Libušského potoka, Pobřežní cesta, Nad Trojou twice), line 9 four
  18–22 m from the route on Vozovna Motol's depot track, and the other lines none. #146's queue of six such
  places on line 17 was dropped unanswered: four had stopped being candidates and two cover no rail. A
  patch that covers a rail fails the check as an unexplained section. Overlapping survey slab sides
  remain #166.
- **Vienna-type stops**: carriageway on the doors' side 2.2–3.4 m from the track along the stop (the
  tram bed is not a car lane); facts per stop and direction in `truth.json` `stopTypes`.
- **A stop's platform for any track and direction** (#1058; `tools/stop_platform.py`, written by
  `tools/city_placement.py` into each stop's record of `data/city.placement.json`): what were the page's rules along
  one line's route (`src/platformRules.js`, `src/platforms.js` `buildStop`, with their survey reads in
  `tools/network.py` `Stops`; all three gone since the page reads the records, below), run along the stop's own track: the platform's widths, whether the survey draws it, the Vienna type, the band people
  stand in and the lanes they walk, the sign's pole and a rule's shelter. Measured on graph 5aebb959 (snapshot
  2026-12-09a), 634 stops: 40 Vienna-type, 585 with a platform of their own (14 of them the timetable's point's, no
  OSM platform bound), 9 where the survey alone draws one, no stand-in; the survey draws 602 of them and the page a
  strip at 23; the pole stands at the sign's at 623 and by the rule at 11; a rule's shelter stands at 190: only where
  OSM tags the stop's platform with one and no surveyed shelter stands near (maintainer, PR #1198, 2026-12-10; the
  page's rule for our own stops stood one at every stop, which over the city gave 470, 267 of them where OSM tags none). Against the page's rules on the five lines' files (`stop_platform.py --check`, while both stood), 164 of
  the 173 stops matched are the same to 1 cm and 1 m; the rest: the four lines' first stops whose route begins at
  them (below), three whose stop points the two builds place 1.4-2.8 m apart (#1026), Flora A (OSM draws it as two
  ways, 4.88 and 4.75 m out), and Královka, whose city stop point lies 20 and 57 m before its signs.
  **Whether the survey draws a stop's platform is read along the platform, not at one point** (maintainer, PR #1221,
  2026-12-11): the page's rule reads the survey at the middle of OSM's rectangle, and of the 23 platforms that found
  undrawn (the review's 21 cards and two the timetable alone knows) the survey draws 19: a shelter's roof cuts a hole
  in the survey's area at the middle (Výstaviště B, Kolbenova B, Pankrác B, Větrník B), or OSM's rectangle is wider
  than the platform and its middle lies past it (Lotyšská A: the survey's platform 1.4-3.6 m out, the middle 4.5 m;
  Malostranská A). `drawn_edge` reads 2.5 m right of the track every 2 m along it: a platform, an island or a
  sidewalk at half the places is the survey's platform, its outer edge the median of where the area ends, no further
  than OSM's. Where that finds none, paving along the track counts too: the survey draws some platforms as plain
  paving (Perunova B, a strip 1.3-3.0 m out between the track and the road, as the orthophoto has it; Lihovar A and
  the timetable's Lihovar). 622 of the 634 are drawn by the survey (602 before). **A platform the survey does not draw takes from
  OSM only its ends along the track** (maintainer, #1058, 2026-12-11: OSM's rectangle is not where the edge stands):
  across it is the standard strip, 1.5-4.1 m right (`STAND`), and so are the stop's widths and band. Three are left:
  Hodkovičky A and B (the survey has the track bed to 3.0 m, then grass) and Přístaviště B (a cycle path); the
  timetable's Staroměstská is a temporary stop, a sign on Mánesův most's sidewalk with no platform of its own
  (maintainer, PR #1221; a fact of `stopPlatforms`). The tiles draw them: the `platforms`
  layer of a tile's objects file (`tools/tile_platforms.py`, `src/tileObjects.js`), the page's `platformStrip` run
  in the build, 227 m over 2 tiles. The cards' answers are facts
  (`data/truth.json` `stopPlatforms`: 20 raised, Laurová B the survey's sidewalk, Staroměstská the bridge's). On the five lines 160 of 173 are
  the same as the page's rules; the four more (Hodkovičky A, Výstaviště B, Průběžná B, Malostranská A) are these.
  **A walk that begins at a stop sees nothing behind it**: a stop's record was measured along the route with the most
  trips through it, and where that route starts at the stop (36 stops) the platform and the 30 m before the stop
  point lay before the walk's first metre. There the stop is now measured on the track through it continued 300 m
  behind (`stop_behind`): 33 more stops have their platform's ends (583 → 616), and of the 7 that read as Vienna-type
  with the rule's fallback kerb of 6.0 m, five are none (Karlovo náměstí B, an island; Nádraží Holešovice, Náměstí
  Bratří Synků, Sídliště Ďáblice, Čechovo náměstí) and two have their kerb (Vysočanská 3.4, Vozovna Žižkov 4.8 m).
  **The page reads the records and the tiles draw them, for both directions** (#1058, PR #1301): the tiles'
  `platforms` layer holds, beside the strips, every stop's sign at its pole and its rule's shelter
  (`tools/tile_platforms.py` `furniture`: 634 signs and 190 shelters over 229 tiles, 170 kB, on graph dc3f5662), and
  both games draw them from it (`src/platforms.js` `buildStopFurniture`); the city's page stood signs at its own
  route's stops only, the line game worked the opposite direction's out of its line file at each start.
  `game.platforms` are the stops the route and the back route pass (`src/platformRules.js` `platformsOf`). On the
  five lines all 174 stops keep their kerb, band and walk lanes; of the oncoming trams' 177 stop points 36 move
  1.1-13.3 m, most of them on to 1 m before the stop's own sign where it stands past OSM's platform end (the
  record's `p1`); Lazarská's two pieces of one platform are one stop point (lines 9, 23), Královka has one for line
  23's trams back, and the unnamed platforms that are no stop (one on lines 9, 22, 23) are passed. A stop with no
  platform's ends is 30 m back from 1 m past its sign for them (Staroměstská's sign on the bridge). **A sign stands on the tiles' ground**
  where the survey draws the platform or the stop is Vienna-type: 801 of the 824 things, the ground a median 7 cm
  under 0.18 m over the rail (the middle 90 %: -0.20 to +0.07 m), which is where the page stood them all; 16 on a
  strip's top; 7 where the ground lies over 1 m off (a deck under or over the stop: Lihovar, Hlubočepy,
  Staroměstská, Dědina, K Barrandovu) keep 0.18 m over the rail. **A surveyed shelter's model** (P.3, P.7, P.12, or
  none for a footprint under 1 m long or 1 m wide or less) is the build's too (`tools/features.py` `shelter_model`,
  the page's `shelterOf` rule run once).
  **The maintainer's platforms** (`cityPlatforms`, #967's 12 answers, in since PR #1301): 12 of the 18 stops with no
  platform's ends have them (628 of 634; left: Bílá Hora, Královka, Nádraží Braník, Divoká Šárka, Staroměstská's two).
  A given platform of `type` "platform" is no Vienna-type stop whatever carriageway the survey has beside it
  (`tools/city_placement.py`; Lihovar C and D read as ones, kerbs 4.9 and 5.3 m out, in a survey that still has the
  ground under the bridge's approach there); one of type "street" says only that the stop has no platform strip of
  its own, its kind stays the survey's (maintainer, PR #1301, 2026-12-14: "sidewalk level"; Líbeznická and Pražské
  Jezulátko board from the sidewalk, 1.4 m right of the track in the survey). Lihovar C and D are part of the
  bridge's sidewalk behind a high kerb, shared with cyclists, no strip (maintainer, PR #1301; facts of
  `stopPlatforms`, `ground`). 39 Vienna-type stops, 3 strips then. A stop with a platform bound and no ends gets a
  card of the "stops with no platform" set (`tools/city_stops_review.py`: Bílá Hora C, Divoká Šárka C, Královka G). **A platform is bound to the
  edge it lies beside** where two edges' paths tie (a track's path runs on past its edge's ends,
  `tools/city_platforms.py` `world`): the given platform at Ústřední dílny DP G, beside edge 2390 from its fourth
  metre, went to the edge before it and its stop point to that edge's end, 37 m before the front the maintainer
  gave; 104 of 689 platforms change their edge, the stops' records at three stops. **The survey is out of date at 9 stops** (#894; `tools/roadway_stops.py`
  holds the list against OSM's roads beside the track, the 13 it asked about read on the orthophoto of 2026): seven it has
  as carriageway have a platform (Trojská A and B, Štvanice A and B, Želivského O, U Zvonu B, Vysočanská B), and two it has
  as platforms let one off onto a lane (Holešovická tržnice A, Krymská A, the latter a cycle strip). They are facts of
  `stopPlatforms`, 34 such stops then, in the world from the next rebuild. The announcements say "Výstup do vozovky" at all
  34, raised lane or road level (maintainer, 2026-12-19). Car lanes ran over three of the seven platforms (#556): 3-4 m
  over Trojská A and B, and over Želivského O's strip of concrete slabs; `tools/carriageway.py` `given_platforms` takes a
  platform these facts give out of the road. A strip's far face goes down to
  the tiles' ground only where that lies within 1 m under the rail (a stop on a deck the tiles' ground lies far under).
  A line's file has the same gap at its first stop (Levského, Bílá Hora, Spojovací, Sídliště Řepy: the page finds no
  platform there, the build does). A stop with no platform bound takes its Vienna type over the timetable's
  platform, as a line's does, in place of the 30 m before its stop point (5 stops' kerbs move: Staroměstská's two
  swap; no kerb of the five lines' own stops differs from its line file's).
- **Bridges on the model deck**: on tagged spans with model samples, the model deck is fixed like a
  surveyed bed (floor and ceiling, ±3.3 m sideways search on our own bridges); not on surveyed beds.
- **Tunnel mouths**: chains < 60 m are open roads; longer ones get a portal with a 24 m throat, heights
  from the approach road, the terrain re-covered over it.
- **Trees** ≥ 3.2 m from a track, crowns ≥ 1.9 m, narrowed at facades.
- **Openings through LOD2 buildings** (#199, `tools/tile_passages.py`): IPR's models are closed, without the arch a
  street or a track passes through. A corner within 2.5 m of a track lifted the whole building to 6.3 m until
  2026-12-29: 59 buildings of the city stood without a ground floor, 38 of them beside a track that never enters them
  (the roof's edge dropped to the street stands nearer the track than the wall, #984). Now only what passes through is
  cut out: the trams' space along a track whose axis runs 1 m or more inside the footprint, and OSM's streets tagged
  `tunnel=building_passage`, as high as their `maxheight`. 22 of the 59 needed no cut. A roof over a track
  stays whole where it hangs lower than the wire (a depot's eaves). A depot's doors have one lintel, 5 m over the rails
  before them, and a pier where two tracks lie 4.5 m or more apart, else a slim one every second track (photographs of
  Strašnice, Pankrác and Hloubětín; the tracks inside lie 3.2 m apart). The ceiling inside lies 5 m over the highest rail,
  since the rails as built climb up to 3.3 m in there (Žižkov, #732), or is the roof where that is lower, and a partition
  over the tracks is cut up to it. `tools/bench/buildings_over_rails.py` holds what stands over or across the rails to
  3.2 m, but for three low roofs of the models' own. Six were models of buildings that are no
  more: OSM knows none there and the survey (DTM ZPS `Budova`) neither. A track runs through four, their roof under the
  wire (two at (-1577, 2712) by Podbaba, one in the workshops, one at the Hloubětín depot); two reached into the trams'
  space (by Liboc's station, and in Poděbradská). A building's own yard or walkers' passage stays closed. The walls are set back to the
  survey first (#984), and an opening is cut and lined within the plan they stand on; a roof on posts has no walls to move.
- **What a passage looks like** (#199, `tools/tile_vaults.py`): no source has an arch's shape. Where somebody has looked at the
  place (23 openings, street-level pictures and Wikimedia Commons, December 2026) it is a fact in `data/truth.json`
  `buildingPassages`; its width is mostly the survey's, its height by eye. A passage nobody has looked at stays a flat box.
  Four of OSM's `building_passage` ways or groups are indoors (Václavská pasáž, pasáž Charitas, the ČNB, the western one by Na
  Florenci): `closed`. A house standing on columns has them in the survey as pillars (`018303`) or as small closed lines of the
  building (`031002`), 0.02 to 3 m² each.
- **What carries a roof on posts** (#199, `tools/tile_canopies.py`, `tools/zps_pieces.py`): IPR models a platform's canopy with
  walls to the ground, and the survey has what stands under it: the posts' feet (`018303`; all 24 at the Braník terminal), the low bases
  of a row (`016303`), and the staircase of a metro entrance (`016603`) with the edge one walks in by
  (`030102`: drawn on the open side alone where walls stand on the others, all round where the roof just covers the staircase).
  18 models are such roofs, 17 of them over a metro staircase; the four round Palmovka's junction are no
  `building=roof` in OSM and stood there as small houses. In photographs the posts stand in line with the staircase's wall, never at the platform's edge.
- **A wall's windows turn with its corners' rounding**: the page lays them along each face's own direction, measured
  from the tile's middle (`src/tileObjects.js` buildingArrays), so 2.5 cm across a 5 m face shift them by up to a
  metre. A tool that cuts a wall keeps the model's corners where it can and puts the new ones on the 5 cm grid nearest
  the wall's line (`tile_passages.cut_wall`). In data 2026-12-28, 23,857 of 41,665 buildings have such a joint over 0.5 m.
- **Speed limits** (#211, [the decision](decisions/2026-11-07-speed-limits-and-signs.md)): 50 unless OSM
  posts another (up to the T3's 65), 15 from a facing switch's blades to its frog, and a curve's from
  the radius at each metre, from 5 m before it to its end (`restriction-past`: 0 m, the maintainer: the bogie leaves the
  switch before the car's end, so no margin). The rear still has to leave each restriction. The radius is read over
  16 m of heading, which smears a sharp curve's end by about 12 m each way; most curves here have transitions, so the
  limit climbs along them.
- **A curve's speed** (#451): no sign stands at most curves, and D 1/2 only asks for a speed that suits the curvature (§ 25.7),
  so the limit is √((a + cant · g / 1.5) · R) in whole km/h at a = 1.0 m/s² unbalanced (`curve-lateral-acceleration`), and 15
  under R 25 m, where the "r" sign stands (§ 49.19). Two line 23 rides mapped on our track (6312 on 2026-10-31, 6921 on
  2026-11-08; GPS within 0–3 m of the track there) took the unsigned curves of R 30–60 m at 1.2–1.6 m/s² without cant
  (R 54 m past Pražský hrad and above Chotkova's hairpin at 26–34 km/h), and the signed hairpin at Chotkovy sady (R 24 m, 15)
  at 12–17 km/h, so the drivers keep a signed limit. The old 0.8 m/s² was a design value (0.65 comfortable, about 1.0 the
  upper bound) in 5 km/h steps: 20 km/h for R 45–60 m. At 1.0 the rides go over our limit in no curve on 6312's ride and in
  three on 6921's (4–8 km/h). With it the autopilot's moving time in the stops check fell by 95 s on line 22 and 55 s on line 23,
  with fewer presses and the same energy. Derailment (`src/speedRules.js` `derailRisk`): a second over 2.89 m/s² in a curve, 1.7
  times its limit's speed, or 1.7 times a switch's, crossing's or loop's 15 (maintainer, #451; 1.5 until #1257), in the line game
  and on the city's page alike.
  **On the city's graph** (#1268, from the maintainer's drive north of Okrouhlická):
  - The radius near a node reads 10 m on through each edge straight on, and straight on past a dead end (`tools/cant.py`
    `graph_curvature`). It stopped with the first edge, and a chord past the run's end read 90 degrees, R 10.2 m. A
    0.6 m edge between two straights gave them 15 km/h, and 490 edges had such a spot; none since.
  - An edge's posted speed comes from the OSM way nearest each sample, but a way nearest only by a hair is the edge's
    own (`tools/osm_speeds.py` `own_way`, TIE 0.5 m). At a fork the curve's way converges on the straight's: the
    western curve's 10 km/h lay 0.1 m from the straight there and gave it 10 over 11 m. 168 edges changed, most over
    an edge's first or last 0.5–7.5 m.
- Stop zone −20…+12 m; adhesion dry 0.30, rain 0.17, leaves 0.15; demand peaks 7–9:30 and 15:30–17:30.
- **Traffic**: cars wait at the track only while the tram's body is on the crossing or it is about to
  arrive (16 m / 4 s); AI trams both ways run 0.2 m/s under the limit (the oncoming ones ran at 0.85 of it until
  #242), spawned 700–1300 m ahead, board 6–8 s when ours
  is within 300 m; oncoming trams stop at the far end of their own platform.
  An AI tram ahead goes on at a blinking GO only if its front gets there while the GO lasts: the blinking left plus the hold
  the controller can still give it (10 s, `PHASE_HOLD`), less a second, on its braking curve to its speed at the signal.
  Otherwise, able to stop on full service braking, it stops. Before, it went on at any blinking GO first seen inside its
  comfortable stopping distance; slowing for a junction's 15 km/h past the signal it outlasted the hold and ran the red 1.4 s
  late (line 17 seed 5, line 22 s 4211; #394). A longer hold was turned down: it would slow the cycle and could cause jams (maintainer, 2026-11-10).
- **AI tram gridlocks** (#168): line 37 seed 4 at Balabenka closes an oncoming tram → car 307 →
  car 295 → car 297 → that tram cycle before ours arrives. The #154 recovery covered only a car
  immediately ahead of our tram. Since #560 both are one rule on the waits-for graph (`src/waits.js`):
  `Traffic._tramCircles` finds the circles through a tram, ours or an AI one, and fades the car the tram
  waits for after the same circle has stood 30 s, every agent of it standing. Boarding, a signal wait
  (no `waitFor`) and moving vehicles open the circle. This is recovery for cars that cannot
  reverse out in the present model. `window.game.trafficCycles` records the removed car, cycle and
  reasons; the traffic check retains those events. `tools/bench/stuck.js` names both AI directions
  and the nearby junction cars, including their `why`, `seen`, actual wait chains and chain heads.
- **Circles of cars** (#560): one graph per step over what each car sees, the car it followed and what held it.
  Of each circle of cars only (up to 12), one goes at once (`Traffic._letGo`): of those a rule holds, the one with
  none of the circle coming from its right (the right-hand rule: maintainer, PR #850), else the one that has stood longest. It replaced three walks in which the lowest id went
  (#607 and the lines it cites). A car standing 200 s, no red light holding it, more than 100 m from the focus is
  taken off (`givenUp` in the traffic check), the last net after openOMSI.

## Checks and what they measure

- **No check reads a drawn pixel** (#411): the 75 runs of every check on every line (seeds 1–2) gave the same
  results, field by field, drawn once a second or not at all. Playwright's headless Chromium draws WebGL in
  software (SwiftShader) unless launched on ANGLE D3D11. Once a second it still took 5–12 cores of a page's ~12,
  against the game's ~1, and slowed the game's own thread (line 23's drive 55 → 41 s without it). The 75 runs took
  1633 s drawing at 4 pages, 721 s without at 8, 706 s at 12. The same GPU draws 60 heavy frames in 0.28 s where
  SwiftShader takes 47.5 s (Intel Arc A770, `tools/gpu.py`).

- `tools/lint.js` (page with `?keepgeo`): consist at stops, signals in platforms (exempts island-tip
  poles marked at placement and heads hung over the track), trees in buildings, bridges, invented walls, tram
  envelope, grade separation, railSupport, verticalCurves, terrainOverSurvey, streetWaviness,
  `deckClip` (ray down against drawn buildings and bridges), `underpassClearance`, lanes, street bot,
  `trackRadius` (over 5 m through the build's points, under 18 m; 18-20 m listed as exceptions) and `trackJoins`
  (through tracks breaking over 1° where chains meet, diverging start angles listed; direction from the parabola
  through the first three drawn points),
  `trackCorners` (a vertex turning over 1.5° between neighbours under 1°, segments up to 1.5 m: the corner a held
  heading leaves where the points begin, which `trackRadius` cannot see within 2.5 m of a track's end, #491).
- `lint({ traffic: true })` / `tools/traffic_lint.js`: slide, jump, overlap, walker hits, red runs;
  averages seeds 22, 7, 1234; a run that does not finish is a jam (follow `car.seen.car`).
- `tools/bench/`: u3 (signals, junctions, collisions), redruns, walkers, heads; `batch.html` runs them.
- **`held.signal` counts from moving off** (`--checks stops`, tools/bench/stops.js): a stretch begins when the stop
  before it is served and its time held only once the tram has moved, so a stand at a head hung just past the stop's
  sign, before the tram moves off, is not in it. On line 37's route 7 of 17 heads stand so. The city's page's bench
  counted those stands too (`heldAll` now, tools/bench/city_signals.js): line 37's 146 s against the line game's 17
  (#1197) was 18 s against 21 counted alike (main 407bed3d, seeds 1-5, #1195).
- `--checks stops` counts the drive pedal's presses from 0 (*našlápnutí*), those made rolling (over 1 m/s), the brake's applies
  and coasting of 20 m or more; `--checks autumn` is the same drive on wet leaves (0.15, patches 0.06) with slip, slide (seconds, episodes, and slides
  begun within 30 m of a stop: `slidesAtStops`, #265), sand and the emergency brake, `rain` in rain (0.17 ± 0.02) and `winter` in snow (ice, 0.08, ±4 m at the pedestrian crossings). A press from a stand is one per stand for any driver; the rolling ones tell pulsing from driving and
  coasting. Dry, main pressed 19–24 times a km (70 % rolling), the #351 autopilot 8.4–13 (lines 37 and 23).
- Line 17's full lint after the merge was the pre-rebuild reference (`reports/line17.json`, a local
  report, not in git); regressions compare with main's baseline in the data store.
- **Where a check's time goes** (#205, `tools/profile_check.py`, line 17 seed 1, 2026-11-04, 3 pages at once):
  the page load to the hidden loading screen takes 56-67 s, 78 % of it in `world.js` and `terrain.js`
  (`finesAt` 11 %, `_hitTri` 9 %, `dist` 7 %, garbage collection 7 %, `route.nearest` 6 %). The seeded runs
  take 85 s each (u3, traffic) with the main thread busy 99 % of it, so drawing is not what costs (headless
  draws once a second): traffic.js 40 %, terrain.js 29 % (all of it `_hitTri`, the ground triangle under a car
  or walker: 23 % of the run), route.js 11 % (`nearest` 7 %), three.js 4 %, game.js 3 %. The JS heap is
  1.1 GB after load and 1.3 GB after a run.
  The lint run is 95 % three.js ray casting (`intersectTriangle`, `getVertexPosition`, `fromBufferAttribute`):
  `railSupport`, `cantedRailVisibility` and `deckClip` cast `THREE.Raycaster` rays at whole meshes without a
  spatial index, so every ray tests every triangle of the merged street meshes (537 s with 7 other jobs running;
  #205 measured 254 s mean per lint run).
- **The ground under cars and walkers** (#245, line 17 u3 seed 1): `_hitTri` is called from `carPose` (4 points per
  car per step, ~9 s of a 66 s run), the walkers (~3 s) and `_fitRoad` at traffic set-up (~2 s). Reading the
  triangles from typed arrays once the load is done (`DtmSurface.seal`) took its share from 22 to 13 %, with the
  same counts on all 75 seeded runs. What did not help, measured:
  - reading the lidar height only when two triangles hold the point: most points have two (kerbs, overlapping
    areas), so the reads stayed;
  - `inLane` in 2 m instead of 4 m cells: the same 6.6 s, the cost is the map lookups, not the points;
  - the triangle found last tried first, when it overlaps no other: a triangle spans several 3 m cells holding
    dozens of others, so proving that cost more (14 s) than the lookups it saved, and the four pose points rarely
    share a triangle.
- **The load by part** (#244, idle machine, `window.loadTimes` / `window.worldTimes`, 5 loads each, 2026-11-05):
  line 17 38.9 s on main 14b71c4 (20.8 s on 2026-10-23,
  [PERF-ANALYSIS.md](https://github.com/jnd-cz/prague-transport-sim/blob/35133a2/docs/history/PERF-ANALYSIS.md)), 28.0 s after #244.
  What grew since 10-23 is the part "tracks + tunnel roads" (1.6 -> 11.6 s): the street flush to the rails
  (`flushDtm`, 8 s before #244: `route.nearest` asked about 4 times per vertex, a vertex being listed once per
  triangle around it) and the crossings' split with a full rebuild of the survey index (2.2 s). Not done,
  measured: lowering the terrain once per survey vertex instead of per triangle corner is not exact (the 32-bit
  heights leave a remainder that the repeated calls take off).
- **What the layered ground costs** (#244, 2026-11-05, lines 17 / 22): of the fine terrain's 2 m samples,
  92-94 % within 10 m of a track and 61-78 % at 10-120 m lie under the survey's ground-level areas, lowered
  0.25 m and drawn hidden (line 17 draws ~4.4 M fine triangles). Where it is visible, 2 m against IPR's 1 m
  raster is off by 1.4-2.4 cm on average; the 99th percentile is 36-73 cm within 10 m of the tracks (walls,
  cutting edges) and ~20 cm further out.

  What is left is the number of calls, and the simulation decides that: fewer pose lookups (a car's pitch and roll
  only when it moves a metre) would change the counts, so it is a decision for the traffic work, not a speed-up.
- **Rails under the ground** (`tools/lint.js` `buriedRails`, in `--checks canted`, #548): every 2 m of every drawn
  track, each rail head against the surfaces over it. Before #548: 372-837 places per line, 295-741 of them the
  survey; after: 86-133, mostly another track's bed between a switch's rails (1-5 cm) and OSM road ribbons.
  Its trough measure (the ground 1 m past a bed's edge lower than the edge and the ground 4 m out) is not
  calibrated: its deepest places are real ditches and cuttings (`reports/review/bed-troughs-N.json`).
- **`DownRays` and long slivers:** indexed by its bounding box, a survey sliver lands in thousands of 4 m cells, and
  sampling every drawn track ran for 30 minutes on line 17. A triangle over more than four cells goes only into
  the cells it overlaps (`triInRect`); two indexes of line 17's survey and terrain ran the page out of memory.
- **Probes and screenshots:** `shot.py --view review` colours the surfaces by class and hides the track styles, so
  appearance is judged in `chase` or `cab`. Platforms, stop signs and shelters are added to the scene, not to the
  world group (`window.world`): a probe that walks only the world misses them.

## Czech tram terms

Used in `README.md` and the game's Czech strings (`src/i18n.js`). The maintainer's answers on #330, checked against
D 1/2, the exam sets and the training manual (docs/research/prazsketramvaje/README.md lists them):

| term | means | source |
|---|---|---|
| *rozjezdová výhybka*, pojížděná **proti hrotům** | a facing switch | maintainer; D 1/2 § 2.17 |
| *sjezdová výhybka*, pojížděná **po hrotech** | a trailing switch | D 1/2 § 2.18 |
| *kolejová splítka* | interlaced track | maintainer; D 1/2 § 2.19 |
| *stavěcí klíč* | the switch iron | maintainer, to match D 1/2 |
| *zajišťovací brzda*, *zabrzdit / odbrzdit* | the shoe brake holding a standing car; the pedal's position is *zaparkováno* in D 1/2 and the manual; ČKD's *stanicování* is in neither | maintainer; exam sets |
| *výběh* | coasting; the manual also *setrvačnost* | maintainer; manual p. 4 |
| *našlápnutí* | pressing the drive pedal from 0 | maintainer, 2026-11-07 |
| *spoj* | a trip, which can change its number along the route and at a terminus | maintainer |
| *trolej*; *trolejové vedení* | the contact wire; the wire with its span wires, rosettes, bracket arms and poles | maintainer |
| *průjezdný průřez* | the clearance profile | maintainer; D 1/2 |
| *stanoviště řidiče*, *salón*, *kalorifer* | cab, saloon, cab heater | maintainer, to match D 1/2; manual p. 8 |
| *sběrač*, *zvonec*, *panel řidiče* | pantograph, bell, driver's panel; the 2009 manual alone says *pantograf* and *zvonek* | D 1/2, exam sets |

## Environment (Windows dev machines)

- **The same build on two machines** (#1618; Windows and Linux, one commit, one snapshot: 1,604 of 1,824 files differed).
  What each machine does its own way: the last bit of PROJ's and the maths library's results, the order of equal keys in
  a spatial index (GEOS and scipy pack it with the compiler's sort) and in `np.argsort` with no `kind` (the processor's
  vector instructions), the last bits of BLAS (the processor's kernel), a zip's `create_system`. A last bit reaches the
  data where a value is rounded to a centimetre, meets a threshold or decides between two candidates as good. One such
  number is enough for most of the files: a footway edge 7.889 m long on one machine and 7.888 on the other changed the
  build IDs of `city.footways.json`, `city.roads.json` and `city.lanes.json`, and with them the header of all 865 tiles'
  objects files, 721 of them otherwise the same. So: coordinates from `Frame.xy`, the first of equally near through
  `ties.STRtree` (its hits come in the given order) or `ties.rank`, `kind="stable"`, and the input of a triangulation on
  a grid where its shape is symmetric. A length is `ties.hypot` (a product, a sum and a root, which IEEE 754 rounds one
  way), a square a product and not a number's `**`, which is C's `pow`. A value midway between two steps of its rounding
  goes through `ties.whole`. `tools/other_machine.py` runs a step on a machine made to differ so; its `--versions` prints
  a hash of what each library answers here, to hold against another machine's. Its `--build` tells which of a build's
  differences from the published data are the machine's alone.
- **GEOS lists the parts of a shape in the machine's order** (#1618). Two tracks crossed at two points 0.2 m apart, the
  rail heights took the first as the pin, and the laptop (Linux) got the other one first: 52 heights on 13 edges, up to
  20 mm on edge 252, because the one pin lay 11 cm outside a turnout's zone (radius limit 500 m) and the other inside it
  (1,000 m). No last bit was behind it: eight suspects were tried and ruled out before the order. What an
  intersection, a union or a difference gives in several parts has to be sorted by the rule that reads it, for example
  along the track (`line_heights.junctions`). `other_machine.py --what parts` gives the parts in another order.
- **Python writes text with the system's line ends** unless told (#1618): `lines.json` and the five `line*.validate.json`
  were CRLF from Windows and LF from Linux. `tools/atomic.py` `replacing` writes LF everywhere, and
  `tools/test_atomic.py` holds that a build step writes its text through it.
- **Ties that look like none** (#1618). In a regular ring the vertex right across lies half the outline away both ways:
  the last bit of the summed lengths said left or right, and a tree pit of six sides gave a sidewalk's corner 218.31 m
  on one machine and 218.20 on the other. Two changes of a junction path's curve, (2, 1.4) and (2.8, 1), are the same
  change, and a logarithm's last bit chose between them on 112 of 107,761 paths. Round before comparing, then let the
  given order decide. Two DI paths that leave a switch together turn alike, and `atan2`'s last bit chose which one
  goes on as the track, at two places of the city. Where OSM's node is itself the bend, both segments touch it and 1 mm says which one counts:
  a signalled crossing on a bend of its street lost the walkers' heads on its carriageway (node 244214244), and half a
  weir's bend had its water on the wrong side. Read the direction a little before and after the node, not at it.
  Every point beyond a wall's corner is as near to both of the wall's edges: C's `hypot` chose the edge a sidewalk's
  level was read along, and 34,960 street cells differed between the two machines, by up to 0.74 m.
- **A triangulation's triangles come in the machine's order** (#1618). Sorted by their lowest corner only, those that
  share it stayed as they came: 470 of the 682 ground tiles that differed held the same vertices and the same
  triangles. `ground_mesh.encode` sorts by all three corners.
- **1 mm in `Frame.xy` makes another node rare, not impossible** (#1618): of 1.2 million footway coordinates about 0.7 lie
  so near half a millimetre that the last bit of PROJ rounds them the other way on another machine.
- A built file holds no time of its own build: `counts.seconds` made `city.carriageway.json` and `city.lanes.json` other
  files in every build, on one machine too (#1618). Times go to the log.
- Python `-I` and `-E` ignore `PYTHONIOENCODING`: scripts call `sys.stdout.reconfigure(encoding="utf-8")`, and
  `tools/test_all.py` runs each test with `-X utf8` (#891).
- Shell heredocs with quotes or backticks break: write scripts to a file.
- ES modules are cached hard: the dev server sends `no-store`; import tools with `?v=` + `Date.now()`.
- A full listen backlog refuses connections on Windows (Linux queues them). Python's HTTP server
  defaults to 5, which several pages loading their ~20 modules at once overflow: every page hung on
  "Loading the 3D engine" (`ERR_CONNECTION_REFUSED`). `tools/serve.py` sets 128; a `headless.py --jobs N
  --url` server needs the same. One page is enough by now: a line game asks the server for about 540 files before
  its menu, 300 of them tiles, and a refused tile stops it with "Cannot start". So every tool takes `serve.Server` with its own
  handler (#1590, held by `tools/test_page_server.py`).
- Browser script calls time out at 45 s; a hidden pane throttles `requestAnimationFrame`, so step the
  simulation in JS (`window.headless`) rather than waiting in real time.
- Memory: the whole line is built at load (no streaming).
- The `gh` CLI lives in `C:\Program Files\GitHub CLI` (not always on the Bash PATH).
- numpy's OpenBLAS starts a thread per core in every process. Several processes side by side (a rebuild's
  steps, two jobs at once) then fight over the cores: an ADMM-sized inverse and 300 products (n 1200) took
  5.1 s with the default 24 threads beside a rebuild, 0.14 s with one and 0.08 s with four (#511). Alone,
  4 threads and 24 run about as fast. The thread count changes BLAS results in their last bits (sums split
  differently); the line heights came out byte-identical at 4 and at 24. `tools/rebuild.py` sets
  `OPENBLAS_NUM_THREADS` per step.
- numpy has no banded or triangular solver; SciPy's LAPACK wrappers do: `scipy.linalg.lapack.dpbtrf` factors a
  symmetric positive definite band matrix (upper storage, `ab[u+i-j, j] = A[i, j]`) and `dpbtrs` solves with the
  factor, a 1-d right-hand side included. On the vertical profile's pentadiagonal system (n 3303) a solve took 50 us
  against 1.66 ms for a product with the dense inverse (4 BLAS threads), the factor 0.3 ms against the inverse's 0.87
  s; the answers 2.6e-12 apart, the residual smaller; the heights byte-identical (#516).
- A warm start is not a free speed-up for an iterative solve whose results feed one another: ADMM started from where
  the same solve ended last time stops at another point within its tolerance, and the rounds of meeting half way (one
  chain's heights are another's pins) then ended after 4 rounds instead of 6 and moved one junction's heights by up to
  16 mm (#516).
- Python reuses a module's bytecode while the source keeps its size and the second of its date: a file
  rewritten within the same second at the same size runs the old code (a test that edits a module must
  change its size).
- `np.hypot` and `math.hypot` differ in the last bit in ~17 % of pairs (2 000 000 random pairs, #517), and so does
  `np.sqrt(x*x + y*y)`; numpy's `+ - * /` and Python's floats agree to the bit. A loop moved to numpy keeps its
  results only where it keeps `math.hypot` (`tools/track_curve.py` `misses`: numpy picks, `math.hypot` measures).
  shapely's array functions (`distance`, `line_locate_point`, `line_interpolate_point`, `buffer`, an `STRtree`
  query of many geometries, which lists each one's hits in the order a query of it alone gives) run the same GEOS
  operations as its scalar methods: the same bits.
- `os.replace` onto a file another handle holds open fails on Windows (`PermissionError`, WinError 5), and
  so does opening a file while it is being replaced; POSIX lets both through. Python's `open` does not share
  delete access. Two threads replacing one file at once, or one replacing it while a process reads it,
  stopped a parallel rebuild (#521). A file several threads or processes write needs one writer at a
  time and a retry for the readers (`tools/stepcache.py` `_waiting`).
- A spawned process pool (Windows has no fork) pickles its initializer's arguments for each worker, one after another
  in the parent: the heights' staging gave 12 workers 115 MB that took 2.7 s each to pickle, and its pool came out no
  faster than one process (#516). `tools/sysinfo.py` `pool` pickles them once into a file each worker loads.
- Python's `wave` refuses IEEE float WAVs (format 3, what the maintainer's recorder writes: "unknown format: 3"). Chromium
  decodes them (`decodeAudioData`) and encodes Opus with WebCodecs' `AudioEncoder`, which exists in a secure context
  only (a page on `http://localhost` is one; `about:blank` has no `AudioEncoder`). It gives raw 20 ms packets and an
  `OpusHead` (pre-skip 312) as `decoderConfig.description`; the Ogg pages are ours (`tools/sound_encode.py`). Chromium's
  `decodeAudioData` applies Ogg Opus's pre-skip and end granule: the shipped pack's five files decode to their WAVs'
  length to the sample, with no shift (#636). The same input encodes to the same bytes on this machine.
- lameenc (LAME 3.100) writes MP3 frames without LAME's info frame: Chromium decodes them whole, the sound starting
  1,105 samples late (LAME's encoder delay of 576 and the decoder's 529) and padded at the end to a whole frame. With
  an info frame before them holding the delay (576) and the padding (frames × 1152 − 576 − the master's samples),
  Chromium's `decodeAudioData` trims both: the shipped pack's five MP3s decode to their WAVs' length to the sample,
  with no shift (#636; `tools/sound_encode.py` `lame_info`). Playwright's Firefox 157 decodes them, and the Ogg Opus
  files, to the WAVs' length to the sample as well.
- Playwright's WebKit on Windows (27.2) has no Web Audio (`AudioContext` and `OfflineAudioContext` undefined) and no
  Ogg Opus (`canPlayType` empty; WAV and MP3 "probably"): it cannot play the game's sounds, and it says nothing of
  Safari's own decoders, which are Apple's (#636).
- The Claude desktop app is a packaged (MSIX) Windows app. Playwright's Firefox and WebKit installed from one of its
  sessions landed in the package's private copy of `%LOCALAPPDATA%`
  (`AppData\Local\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Local\ms-playwright\`), which only the app's processes
  see. Firefox then fails to start ("spawn UNKNOWN"; Windows: "side-by-side configuration is incorrect", the
  dependent assembly `mozglue` not found): Windows looks for `mozglue` in the real folder. Chromium, in the real folder,
  runs. Playwright's browsers are installed from a terminal outside the app
  (`python -m playwright install firefox webkit`); pip's user site packages, written from a session, are in the real
  `AppData\Roaming` (2026-11-17, #636).

## The test host

Measured 2026-11-06 with Firefox 159 on the host itself (#275): nginx in front of Apache, PHP as FastCGI.

- **What it compresses by itself.** A request that accepts brotli gets JSON, scripts and HTML as brotli at about quality 6 (`main.js` 16,347 B against 16,352 B locally at 6), and `.bin` not at all. A request without brotli gets scripts and HTML as gzip at level 1 (`main.js` 19,350 B, the size of local `gzip -1`), and JSON and `.bin` not at all. The `mod_deflate` lines our `.htaccess` used to have changed nothing, and line 17's two `.bin` files went out whole: 10.8 MB of the 15.9 MB a game load transferred.
- **`.br` means Breton there.** A file named `x.json.br` comes with `Content-Language: br`, and neither `RemoveLanguage .br` nor `Header unset Content-Language` takes it off. `x.json.brotli` with `AddEncoding br .brotli` comes clean, also with no plain file beside it and from subfolders.
- **A mangled page after changing Firefox's encodings.** With `network.http.accept-encoding.secure` set to leave out `br`, Firefox revalidates a page it cached as brotli, gets a 304 and shows the raw bytes, since it no longer decodes what it no longer accepts. Ctrl+Shift+R shows the page. The host's answer is right, and a visitor does not change this setting between visits.
