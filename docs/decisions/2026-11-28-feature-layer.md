# The feature layer: one record per placed object (#14)

Status: **accepted** with the maintainer's answers (#905, 2026-11-28): placeholders in the dev overlay only; the covers'
sizes looked up and shown before they went in (#914); the facts and OSM's furniture with the benches' facing rule
(#916, 2026-11-29). The catenary's supports from the build are proposed (#14's fourth PR).

## Why

Placed objects reached the game by five separate ways, none with all of a place, a heading, a source and an identity
(the state on main at 888ad36):

- The archive survey's points (`lineN.dtmpoints.json`) were `{k, x, y}`: the source's object number dropped, no
  heading. Of the 19 kinds on line 17 the page drew 5 (covers, caps, grates, hydrants); lamps, poles, signals and
  sign carriers, 5,117 points, were in the file and drawn by nothing.
- The page worked out at each start what the data could have said: one cover per shaft recorded twice, a grate's turn
  from the nearest street.
- The surveyed shelter footprints (`lineN.dtm.json` `shelters`, #523: 63 on the five lines) were read by nothing.
- Stop posts, tram signals and signs, catenary poles and wall rosettes stand by the game's rules, with no record.
- The prepared shelters, benches and street furniture (#252) have no placement to read (#889 waits for this layer).

## The record

`tools/features.py` writes `data/lineN.features.json`; `src/features.js` reads it.

| field | what |
|---|---|
| `id` | the source's own identity, the same on every line that sees the object: `dtmp:<object number>` for the archive survey's points, `osm:node/<id>` for OSM's; where a source has none, the kind, the source and the place to 2 m in S-JTSK (`shelter:zps:-743932,-1047366`); `truth:<name>` for an object only the maintainer's facts have |
| `kind` | what it is: the vocabulary is the build's (`features.DTMP`'s kinds, `shelter`, `features.OSM_KINDS`); the page draws a kind (`src/streets.js`) or has a placeholder for it (`src/features.js` `PLACEHOLDER`), which `test_features.py` holds |
| `x`, `y` | the city frame, m |
| `heading`, `headingFrom` | compass degrees, clockwise from north: the way the object's front faces, which is its model's +Z (the vehicles' and the furniture pack's convention). `headingFrom` says what decided it: `street` (the nearest carriageway segment), `footprint` (a shelter: across its long side, towards the nearer track), `osm` (the node's `direction`), `way` (towards the nearest footway or carriageway within 15 m), `truth` (a fact). Absent where nothing says: a round cover needs none |
| `mount` | `ground`, `wall` (the survey's "on a building" codes, OSM's `support=wall`) or `pole` (OSM's `support=pole`, `street_lamp`). `span` comes with the signals and signs |
| `source` | a level of `tools/sources.py`'s `furniture` chain: `truth`, `dtmpoints`, `zps`, `osm`, `rule:placement` |
| `z` | a height (m Bpv) only where the source has one (a shelter's footprint). The page stands the rest on its ground |
| `length`, `width`, `stop`, `capacity` | what a kind's source knows beside: a shelter's footprint and its stop's PID id, a bicycle parking's places |
| `variant` | the model where it is not the kind's own: a shelter's type (a fact), a bench without a backrest (`backless`), a bicycle parking's type (OSM's `bicycle_parking`) |
| `fixed` | what a fact set over the source: `place`, `heading`, `drop`, `variant`, or `added` |

The file holds the records in groups, one per kind, source and mount, column by column (`id`, `xy`, and a column per
field any record of the group has): a line has 10,893-28,336 records, and the file is 70-72 % of the points file it
replaces (line 17: 605 kB for 841 kB). `features.records()` and `Features.of(kind)` give the records back.
`python -P -E tools/features.py --line N --geojson OUT` writes them for a review, in S-JTSK as `built.geojson` is.

One file a line for now, like every other built file. The ids are the sources', so the same file cut by tile, or one
for the city, holds the same records: of the 76,142 objects on the five lines, 11,775 are seen by more than one line
under the same id.

## What moved from the page to the build

- **One cover per shaft:** of a ground cover's kind, the first record per 0.3 m each way (304-658 dropped a line,
  the file's `merged`).
- **A grate's turn:** the bearing of the nearest carriageway segment, looked up by 20 m cells. 317-652 grates a line
  have no carriageway in reach and lie as the page laid them, unturned.

The page draws the same: the records of the five drawn kinds are the page's own lists on every line, the grates' turn
within 0.05° (the heading is kept to 0.1°), and pictures of main against the branch at five places are the same pixel
for pixel.

`lineN.dtmpoints.json` is gone: `tools/dtm_points.py` fetches the raw answers, and `tools/registration.py` and
`tools/bench/heads.js` read the layer.

## What the page does with a kind

A kind with a model is drawn (the five in `src/streets.js`, as before). A kind without one has a placeholder, a post
or a box of its usual size, which the dev overlay (F8) shows: 5,125 on line 17, the lamps yellow, poles grey, signals
red, sign carriers blue, stop signs green, the shelters as boxes of their footprints turned by their heading.

## The maintainer's facts over the layer

`data/truth.json` `features` `facts` (reader: `tools/features.py`): a record by its id moved (`x`, `y`), turned
(`heading`), dropped (`drop`) or given its model (`variant`), or an object the sources lack (`truth:<name>` with its
`kind`, `x`, `y`). Each records in `was` what the source gave when it was recorded (its place, its heading), so that
`tools/fact_status.py` can say per build whether a fact holds, matches (the source now gives the fact's value, or has
the added object within 2 m: it can retire) or changed (the record moved or is gone: look again). A fact applies to the
lines whose path passes within 60 m of its place. The first: Palackého náměstí I's shelter is the narrow P.12 (#889,
from #252), holding on line 17.

## OSM for the kinds the survey lacks

The extract's nodes tagged `amenity=bench`, `waste_basket`, `bicycle_parking`, `post_box`, `barrier=bollard` and
`advertising=column`, in the archive survey's corridor (boxes of ~800 m of the route, 60 m around them): 1,808, 1,576,
1,908, 1,275 and 297 on lines 9, 17, 22, 23, 37 (benches 1,032, 803, 1,260, 720, 124). Ways (rows of bollards, guard
rails) are not read yet.

A bench, waste basket or post box without a `direction` faces the nearest footway or carriageway point within 15 m
(`headingFrom` `way`): 77-90 % of a line's benches, 8-23 % none. Measured against the 52 benches along the five lines
that carry a `direction`: 36 within 30° of it, 5 turned away from it (over 120°), the rest across it; the median is
7°. The tag stays first where it is.

## What stands by a rule

The catenary's supports are the first: `tools/catenary.py` runs the rule `src/catenary.js` ran at each load, in the
same arithmetic (`tools/route.py` Route, the page's indexes and its widening of the tram streets), and the layer holds
them as `catenary_pole` and `wall_rosette`, `rule:placement`, each with the span it carries (`span`, `side`, `lat`).
The page hangs its spans from them; on the five lines they are the page's own 5,202 supports to the float. Its id is
the kind and the place to 0.1 m: the rule has no source identity. #277's survey poles and wall brackets replace
these records where they stand, and the debug overlay can then show which came from where.

## Next, in this order

1. **The grates' turn** (#914's open point): the long side along the kerb, once the maintainer's photos of the
   surveyed grates show it.
2. **The rest of what stands by a rule:** stop posts, tram signals and signs with `mount` `pole` and `span`
   (`GameView._mount`, which still asks the page's copy of the catenary rule for the kerb: `route.kerbAt`), until
   #277's data replaces them.
3. Then #889 (the prepared shelters and furniture on these records) and #277 (the second archive layer, the wall
   brackets, section insulators).
