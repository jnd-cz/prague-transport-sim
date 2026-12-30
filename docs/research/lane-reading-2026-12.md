# The carriageway's division read from the orthophoto (23 December 2026, #556)

How much of a street's division (lanes each way, their widths, parking, cycle and bus lanes, the tram's space) can be
read from IPR's leaf-off orthophoto, how well the build's division (`data/city.carriageway.json`) agrees with it, and
how a reading should become data. Measured at 49 sampled stations of the streets the
timetable's trams run in, with `tools/lane_reading.py`; the readings are in `reports/review/lane-reading.json`.

## In short

- **Readable: 46 of 49 stations.** Where two readers who did not see each other's answer both call the picture clear
  (19 stations), they agree on every lane count, bus lane, cycle lane and parking strip (19 of 19; with so few, the true rate
  may be as low as 85 %), and on 36 of 39 lane widths within 0.5 m. Over all 42 both could judge: lane count 35, bus
  lane 39, cycle lane 41, parking 39, widths 63 of 68.
- **The build is right in every respect at 19 of 46.** Its lane count and which lanes are on the rails are right at 38;
  at 22 of those every lane's width and place are within 0.5 m.
- **Most faults are rules, not places.** One tag the build does not know (`cycleway=soft_lane`) covers 1,582 of the
  15,779 stations. A shoulder of 1.8 m or more is the build's own sign of a strip it lacks: 12 of the 13 in the sample are a
  lane or parking on the photo, and the network has 2,014 such stations in 1,002 stretches.
- **Then every tram street was read** (below): the comparison finds no fault between the division and one more reader at 23 % of a random test's
  rows as built, at 44 % by the readings ([what it looks for, and what not](#what-a-right-row-is)), where one reader agrees with another at 71 %. All of them are the same model; the street itself was not checked.
- **Then the unread street ends at the junctions beside the trams** ([below](#the-street-ends-nobody-had-read)): 24 % right without a reading, 43 % with one.
- **Method**: fix the rules first, then read only where the build shows a sign of a fault, with two readers and the long
  view, and let the maintainer confirm classes by sample cards.

The sample is small: a kind has three to five stations, so a kind's row shows which faults occur, not their rate.
Both readers and the second look are the same model. "Settled" below means a second look, not the truth on the street.

## What the build decides at a station today

| What | From | Where it guesses |
|---|---|---|
| Kerbs | the survey's street surface in 0.5 m cells, a mouth taking its neighbours' median | bridges and junctions: OSM's line at the class's width (427 of the 15,779 stations are bridges) |
| Lanes each way | OSM's `lanes`, raised by `turn:lanes`, then `truth.json` `roadLanes`; one count for a whole edge | no tag: one each way. The paint may add a lane and never takes one away |
| Lane widths | painted lines (`raw/lane-marks`), else even shares up to the class's cap | the cap (3.75 to 4.5 m); the rest becomes a shoulder |
| Tram space | the track graph's axis, 1.75 m a side | whether a car lane fits beside it or goes on the rails, by the room left |
| Parking | the survey's areas, TSK's sections, OSM's areas, OSM's tags, bus stops' bays | no source: a shoulder. The angle goes by the strip's depth |
| Cycle lanes | OSM's `cycleway` tags of the kinds in `tools/street_graph.py` `CYC`, 1.5 m at the kerb | `soft_lane` was not among them until this issue |
| Bus lanes | OSM's `bus:lanes`, `psv:lanes`, `busway`, and busways drawn as ways of their own | no tag: a car lane |

## The build against the readings

A station counts in every column that holds, so a row's faults can exceed its stations.

| Street kind | Stations | Right | Lane count or rails | Bus lane | Strip missing | Width or place | Other |
|---|---:|---:|---:|---:|---:|---:|---:|
| bridge | 4 | 1 | 0 | 1 | 0 | 3 | 0 |
| turn lanes | 5 | 2 | 1 | 0 | 0 | 2 | 0 |
| bus lane | 4 | 1 | 2 | 0 | 2 | 0 | 0 |
| cycle lane (sharrows too) | 5 | 4 | 1 | 0 | 0 | 0 | 0 |
| parking, angled | 4 | 2 | 0 | 0 | 1 | 2 | 1 |
| parking, parallel | 5 | 3 | 0 | 0 | 0 | 2 | 0 |
| one-way | 3 | 2 | 0 | 0 | 0 | 1 | 0 |
| tram bed beside | 4 | 1 | 1 | 2 | 2 | 1 | 0 |
| rails in the road, two car lanes | 4 | 2 | 0 | 0 | 0 | 2 | 0 |
| rails in the road, one lane beside | 4 | 0 | 1 | 0 | 1 | 4 | 0 |
| rails in the road, cars on them | 4 | 1 | 2 | 0 | 2 | 1 | 0 |
| **all** | **46** | **19** | **8** | **3** | **8** | **18** | **1** |

The kind is the build's own, so a kind can itself be wrong (No. 44: "cars on them", and the photo shows a lane beside).

### Which rule makes which fault

| Rule (`tools/carriageway.py`) | Stations | What goes wrong |
|---|---|---|
| no parking source, so a shoulder (3) | 12, 13, 20, 31, 32, 45 | rows of parked cars and bus stops' bays no source has |
| the paint (8) | 30, 37, 39, 40, 41, 47 | a line not seen, or not used (at one station alone; a lane under 2.3 m; any station with a lane on the rails), a bus stop's box taken for a lane's edge, hatching taken for road |
| bus lanes from OSM's tags alone (6) | 4, 10, 13, 32, 34 | BUS on the road and no tag (4, 13, 32, 34); a tag where the lane merges (10) |
| busways drawn over the tracks (4, 6) | 10, 13, 20, 35 | an edge of its own: nominal lanes on the tracks, off the painted ones |
| bridges (2) | 2, 3, 4 | OSM's line and the class's width, 0.6 to 1.0 m off |
| the kerbs' extent (2) | 5, 26, 44 | 44: beside a tram stop the surface has no road at the stations before, and their median cuts off 4.2 m of it |
| OSM's lane count (6) | 9, 18 | a third lane at the stop line drawn as a 4.2 m shoulder; a hatched area drawn as a lane |
| the class's cap (6) | 24, 31 | a 6.8 m lane drawn 3.8 m wide |
| `cycleway=soft_lane` unknown (5) | 39, 44 | the dashed cycle strip is missing |
| beside the rails or on them (4, 6) | 42, 46 | decided by the room beside a 1.75 m half space, where the photo shows the other |
| the parking's angle by its depth (3) | 19 | coaches standing along the kerb drawn as angled parking |

## What can be read, and what cannot

| What | Two readers agree (42 stations) | Both call it clear (19) | Read from the photo? |
|---|---:|---:|---|
| lane count each way | 35 | 19 | yes, where clear |
| lanes on the rails or beside | 42 | 19 | yes; the rails' dark lines tell it in a close-up only |
| bus lane | 39 | 19 | **only on a long view**, below |
| cycle strip | 41 | 19 | yes; its dashes are lost in deep shade |
| parking strip and its angle | 39 | 19 | where cars stand or bays are painted |
| lane width within 0.5 m | 63 of 68 lanes | 36 of 39 | yes |
| every strip and width | 30 | 17 | |

By the first reader 27 pictures are clear, 18 partly read, 4 not (deep shade, road works, a junction's mouth); the
second look settled one of those four. Three stations were passed over for the next of their kind.

What the photo alone does not tell:
- **A bus lane by one picture.** The word stands 20 to 60 m apart on most lanes (measured 28 December over the whole length of the 28
  lanes OSM tags on the streets read, on both flights: `tools/bus_words.py`; this note said 50 to 150 m before), and still 43 of the
  155 pictures of those lanes' roads have none in view: 23 where it stands elsewhere along the lane, 4 on a lane painted after April's
  flight, 16 on three lanes without one. The first reader wrote a car lane or tracks at 4,
  11, 13, 35 and 36. At 35 the word stands outside the picture's 112 m of street; at 11 it stands 39 m before the station, at the edge of
  a building's shade the lane then lies in; at the others it was there, worn, far up
  or half under a tree, and its repeat along 360 m (`--long`) settled it. At 11, 35 and 36 the build had the bus lane right: the
  absence of the word in one picture is no evidence. The second reader found 4 and 13 by itself.
- **The direction of a one-way street without arrows** (19): OSM's `oneway`.
- **Hours and exceptions** of bus lanes and paid parking: the signs, so OSM and TSK.
- **Yellow paint** (4) is a temporary order: true in April 2026, perhaps not now.
- **Kerbs under roofs and crowns**: the survey. Its kerbs stay the frame, and the photo divides what lies between them.
- **Under a bridge** (36): read on either side of it.

A smaller model is not good enough: Sonnet called 19 of the 46 pictures unreadable and agreed with the first reader's lane count
at 19 of the 27 both judged.

## How a reading becomes data

1. **Fix the rules first**, in this order, each scored on this set before and after (`--score`), on all streets:
   1. `soft_lane` as a painted cycle strip (721 OSM ways; 206 of them carry 1,582 of these stations);
   2. the paint read where a lane is on the rails, and hatching (`lane_marks.py` finds it) taken out of the road before the
      lanes are divided;
   3. a lane between a painted line and a kerb with 2.5 m or more: a lane, not a shoulder, near a junction;
   4. a painted bus stop's box as a bay, `bus_bay` read, and a box's line not a lane's edge;
   5. bridges: kerbs from the photo's paint, as the survey has none.
2. **Read where the build shows a sign**, not everywhere: a shoulder of 1.8 m or more, a bridge, an edge whose paint and
   count disagree. After step 1 fewer are left than the 1,002 stretches of today.
3. **Two blind readers.** Both clear and agreeing: a reading. Anything else: a second look with the long view and the
   lifted picture; still open: unread, and the rule stands.
4. **Where it is kept.** A reading is evidence first: it stays in the review set with its readers and its photo's date. It
   becomes a fact in `data/truth.json` only where no rule can make it (a bus lane OSM lacks, a parking row no source has),
   keyed by the OSM way and the metres along it, citing the flight. Such facts need a section of their own: today's
   `roadLanes` can say a way's lanes, not a stretch's parking. A mistake in OSM is better mended in OSM.
5. **Cards confirm classes, not stations.** Per class of fault ten cards (`tools/review_rule.py`), the reading drawn on
   the photo and the build's division in words; the class is taken over when none of the ten is against it.

**No answer can write a wrong fact by default.** In this set no button is chosen beforehand, a card left alone makes no
record, and no answer writes anything: `--score` counts them (`tools/test_lane_reading.py` holds all three). An importer
built later must keep it so: only the explicit "the reading is right" may write, and only what the card draws; "neither",
"unsure" and no answer write nothing. It must also drop an answer whose reading has changed since it was given.

## The rules tried on the whole tram network's reading

After this note's first sample every tram street was read, picture after picture ([instructions](street-reading.md),
`tools/street_reading.py`). On 8,460 rows of the first 3,000 pictures, road works left out:

| Rule | Rows with no fault found | Cycle lane wrong | Verdict |
|---|---:|---:|---|
| as built on 23 December | 2,238 (26.5 %) | 1,343 | |
| `soft_lane` a dashed strip of its own | 2,551 (30.2 %) | 591 | taken: 330 rows became right, 17 wrong; 56.9 to 85.3 km of cycle strip city-wide, car lanes unchanged (5,369 km) |
| and the city's cycle map where OSM has no lane | 2,548 (30.1 %) | 609 | **not taken**: 29 rows gained the strip, 47 got a wrong one |

The map (`DOP_CUR_DOP_CYKLOTRASY_L`) does lie at most strips the build lacks, but OSM knows nearly all of those too: of the
strips read and not built, some 650 rows have OSM's tag and the build finds no room or another place for them, 57 rows have the
map alone. What is missing there is the place across the street, which neither of the two gives and the picture does.

## The build on the readings

Every tram street was read: 3,911 pictures, 178 km. A second reader read 1,969 of them blind (a sample, the ones hard to read
and the ones that differ from the build), a third the 652 where the two had other lanes. `tools/carriageway.py` divides a
street as it was read at 18,411 stations of 2,993 road edges; with the street ends read later, at 24,736 of 4,764.

**The test.** 120 pictures drawn at random from all but the road works (`--draw 120 --seed 1223`), read by one more reader whose
records are in no build (343 rows; [what a right row is](#what-a-right-row-is)). Each build is named by its commit:

| | Right | Width or place | Lane count | Bus lane | Cycle lane | Parking | On the rails |
|---|---:|---:|---:|---:|---:|---:|---:|
| as built on 23 December | 23.0 % (79) | 142 | 92 | 44 | 42 | 42 | 17 |
| the dashed cycle strip alone | 25.1 % (86) | 138 | 92 | 44 | 28 | 42 | 17 |
| by the readings, at `fe402b1a` | 44.3 % (152) | 88 | 83 | 45 | 15 | 14 | 9 |
| **by the readings, at `5e11dc6e`** | **44.0 % (151)** | **88** | **84** | **45** | **13** | **15** | **9** |
| with the street ends, at `af7f2364` and `87c2a8ab` | 43.7 % (150) | | | | | | |
| `5e11dc6e` with `--turn-lanes` | 45.5 % (156) | 90 | 77 | 45 | 13 | 15 | 9 |
| the first reader's own record (286 rows) | 71.3 % (204) | 21 | 43 | 15 | 10 | 7 | 8 |

Row by row against the build of 23 December: at `fe402b1a` 86 rows became right and 13 wrong (79 + 86 - 13 = 152). At `5e11dc6e` one more was wrong
and none more right (86 and 14: 151). At `af7f2364` and `87c2a8ab` it is 150; which rows changed, and the faults of the row above, were not written down. What
came after `87c2a8ab` (Modřanská's two facts, the width kept through the edge's count) is not scored: that needs `raw/street-reading`.

#### What a right row is

One in which `lane_reading.compare` finds none of its nine faults. It is less than "everything is right":

- **Held to the reading**: the number of lanes each way; where that agrees, each lane's width and middle within 0.5 m, and which lanes are on the rails and for
  buses; whether there is a cycle strip of 0.8 m or more; whether each parking strip has one over at least half of it, of the same kind (along or at an angle).
- **Held in part**: a lane with a guessed edge to neither width nor place, a lane on the rails to its place alone. Where the number of lanes
  differs, their widths, places and rails are not looked at and only whether there is a bus lane at all is.
- **Not looked at**: which side the cycle strip is on and which way it goes, the tram's own space, shoulders, islands, and how wide a parking strip is.
  The third review moved a cycle strip to the other side, turned it round and took the tram's bed away, and no fault was found.
- **Not counted**: rows of an unreadable picture, past its length, or with no station of the division within 8 m.
- **The 343 rows are of 120 pictures**, one to a few each, so they are not 343 independent looks: the uncertainty is that of some 120.

- **It measures agreement with another reader, not the street.** The judge is the same model with the same instructions and the
  same pictures, so a mistake both make counts as right. A reviewer's own blind reading of 15 of these pictures (28 rows, again
  the same model) has 5 rows right as built and 6 by the readings, where the judge and the first reader each match the reviewer at 13. On
  so few rows that says little, but it warns: the gain on the street may be smaller than the table's. Nobody has checked a reading on the spot.
- **No constant of this build was chosen on these rows**, though they are not untouched: earlier builds were scored on them, and their faults were
  seen. The constants were set on another set: 5,068 rows of the second reader's
  pictures, the judge's left out, against a build made from the first reader alone. There the build goes from 14.9 to 35.1 % (that set is harder: most of it
  was picked because it was hard to read or differs from the build).
- **Two earlier figures.** 67 % was a change of the test set, not of the scoring: it was the second reader's 5 % sample of
  pictures that were clear and agreed with the build, so too easy. 47.8 % (commit `a1fa1afe`) was on these rows, with the smoothing's
  weight picked on them (41.7 % with the weight left at 1), and with lanes no car could drive (next).

### An edge has one count of lanes

The first build took each station by itself. That scored more, and gave lanes that are none:

| City-wide | As built | Station by station (`a1fa1afe`) | One count (`fe402b1a`) | `5e11dc6e` |
|---|---:|---:|---:|---:|
| count of lanes changes between two stations of an edge | 14 | 733 | 12 | 12 |
| lanes not at every station of their edge | 11 | 851 | 9 | 9 |
| of them at one or two stations | 6 | 444 | 4 | 4 |
| lane stations wider than 7 m | 4 | 94 | 5 | 5 |
| a lane's middle over 2 m aside from one station to the next | 653 | 951 | 713 | 696 |
| `city_lanes.py --areas`: lane stations against a track, moved onto the one beside | 85 | 381 | 97 | 98 |
| kinks | 3,198 | 3,789 | 3,350 | 3,316 |
| paths with no line | 1,151 | 1,358 | 1,196 | 1,186 |
| paths over a cycle strip | 28 | 75 | 76 | 60 |
| approaches with no way out | 149 | 149 | 149 | 149 |

With `--turn-lanes` the count changes 34 times and 31 lanes are not at every station, by 22 lanes that begin before a junction; the other rows are the same within five.

(Of the 45 more paths with no line 44 are between cycle strips; between car lanes there are 1,327 for 1,328, joins included. There are 1,592 cycle strips for 865, so more paths
cross one, and a dashed one may be crossed.)

So (`along_read`): an edge has the count most of its readings have, by their trust, and a lane is a bus lane where most have it one. The rules' count
stays where under a third of the stations were read, or where a station not read has no room for the read count. The maintainer's `roadLanes` go before every reading.

### What it takes to take a lane away

A single station had carried the count of 94 edges. Where one reader's count overrules the rules', a second reader sides with it at 55 edges and with
the rules at 18 when one station carried it, at 131 and 22 when more did. Both are the same model, so twenty such edges were looked at
on the photo, drawn at random. With a lane **more** than the rules the reading was right at all seven clear ones: the tag lags behind the paint. With
a lane **fewer** it was right at three of seven: it had missed a lane in the shade or at the picture's side (Milady Horákové, picture 2286: two
lanes and a cycle lane, one built).

So one station may add a lane. To take away one that OSM tags takes two stations and more than two thirds of the readings (`READ_FEWER`): 66 edges
keep the rules' count. The two thirds are a choice, not a measurement: only eight edges the second reader read lie below them.

### A station not read beside one that was

A station nobody read takes the division of the nearest one read within 30 m, where the road's sides and tracks lie within 0.75 m of where they are
there (`run_on`, 812 stations). Before, its lanes were even shares and stood aside of the read ones. Among the edges read, steps over 2 m
fall from 123 to 108 and over 1 m from 713 to 665 by this alone; the second reader's rows stay as they are (1,800 and 1,804 of 5,066 right).

### At the stop line the junction's reading goes first

The junctions were read from pictures of their own (#1505), and their reading of a street's last metres comes over as `inp["mouths"]`
(`junction_paths.read_mouths`, on that issue's branch: without it the division is built from the streets' readings alone). The order is the
maintainer's fact, the junction's reading, the street's, the rules'.

- **A lane fewer or as many** as the rules have: the station at the stop line takes the junction's reading.
- **A lane more**: the street keeps its count, unless it is no longer than 30 m. Where the junction's reader had a lane more than the rules, the
  street's own readers had it 20 to 50 m back at 34 of 87 edges, 50 to 100 m back at 12 of 61 and further at 2 of 25. With a lane fewer they had
  the same at 15 of 24 and 9 of 15. Such a lane begins before the junction and waits for #1508.
- **Where both agree** to 0.7 m the street's stays: another reader's one station among its neighbours is a step and settles nothing.
- A reading with a guessed lane is not taken.

Of 2,962 street ends handed over 977 are taken, 1,387 agree already and 102 have a lane more. Of the 2,491 that can be compared in the city's
build, 1,665 had the junction's lanes before and 1,882 have them now (15 lost). The random test of the streets hardly moves (151 to 150 of 343
rows), and the lanes get a little less even: steps over 2 m 696 to 709, lanes wider than 5 m 2,144 to 2,433 of 542,000, kinks 3,316 to 3,384.
Paths kept over an obstacle 4,689 to 4,652.

**The 157 arms where both readings stand against the build** (#1505's list): 53 were right in the division, 6 are mended, 98 remain.

| Why an arm remains | Arms |
|---|---:|
| a lane more at the stop line than along the street, for #1508 (at 5 a lane's place too) | 27 |
| OSM has the street one-way and both readings two-way: OSM stands | 27 |
| a lane's place | 18 |
| the arm lies on two of our street ends or more, or on none: nothing is handed over | 17 |
| a lane fewer than OSM tags or the street's other readings | 5 |
| a lane of it is a guess | 4 |

`--turn-lanes` mends one of the 27 more: at the rest no street reading shows where the lane begins.

**By #1505's own check** (`junction_reading.seams`, which looks at the lanes' file) the build has the junction's lanes at 1,661 of 3,361 arms for 1,465
(208 arms gained, 12 lost), and its street's at 628 of 1,098 for 652. Of the 157 it still names 151: four are mended there and two were no longer
off. So 54 arms that are right in the division stay on that list. At 37 a car lane on the rails lies on the track's line by the maintainer's rule
(2026-12-13), 0.7 to 1.5 m beside the strip a reader sees (once 2.2 m). At the other 17 the lanes' file has another lane at the ruler than the
division has on the street that ends there; why is not looked into.

At five of the arms where the place is off (179 A and C, 689 A, 731 B, 946 C) the car lane lies on the rails between two carriageways and the
street's share ends before the track, so the build refuses the reading.

### Lanes that begin before a junction

One count for an edge loses the turn lanes of a junction's last tens of metres. Of the 3,495 directions of an edge that were read, 3,088
have one count all along, 320 change it once and 87 more often. Of the 320 changes 235 have a single station on the shorter side, which is
as good as noise, 58 have two and 27 three or more.

So a count may change once, and only like this (`pocket`): it grows, towards a junction the direction leads to; the lanes that begin are there
for 30 m or more; before them lie 50 m or more of the edge; and on both sides four fifths of the readings, by their trust, have the side's
count. A direction that ends where two edges of one street merely meet (OSM cuts a street where a tag changes) counts too: the lanes run on
into the next edge. The last 20 m are not asked, because a picture shows the junction's mouth there. A change nearer than 50 m to the edge's beginning is
the mouth of the junction behind: there the edge keeps one count, mostly the greater. The maintainer's `roadLanes` still go before.
A lane that runs on keeps its number and its place, and the one that begins is on the side where it was read.

22 edges have such lanes, 13 on the left and 9 on the right, 30 to 210 m long, half of them under 52 m. One more had no room for them.
All ten turn lanes the second review named as missing are among them.

**They are built only with `carriageway.py --turn-lanes`** (the maintainer, 2026-12-24: cars learn to change lane before a junction first,
#1508). A turn goes from the lane that is marked or placed for it, so a turn may belong only to a lane that begins along its edge. The game's
cars change lane to pass a slow or standing car, never to reach a turn (`src/traffic.js` `_wantChange`): such a lane stays empty and its turn
loses its cars (at 22038 the turn onto 39115). Without the switch these edges have one count all along, by the vote of their readings: the
longer at 8 of the 22, the shorter at 14. The build counts them ("not built"), and all else is the same. City-wide 151 of the test's
343 rows are right without them and 156 with them (at `5e11dc6e`). With them 14 turns on 12 edges belong only to a lane that nothing leads into (the lane
graph has 69 such turns without them, main's 72).

The junctions' own reading (#1505) could not use 43 of its 111 arms with an arrow, because the division has another count of lanes there. This
rule was the cause at one of them. At 26 the junction's tool adds up the lanes of two edges or more that lie under one arm, at 12 nobody had
read the street, and at 4 the street's readers have another count at that end too.

### What a reading is not believed in

How often two readers agree on a whole row (4,514 rows) sets it. Over all rows it is 75 %, over the 2,921 with none of these faults 81 %:

| The row has | Rows | Right by the other reader | So |
|---|---:|---:|---|
| a lane under 2.2 m | 213 | 52 % | refused (227 stations) |
| a lane over 7 m | 72 | 33 % | refused (95) |
| a lane of 6 to 7 m | 140 | 41 % | half weight |
| a guessed edge | 1,046 | 64 % | half weight |
| 40 % of its road or more in deep shade | 591 | 66 % | half weight |

Half weight: half a voice in the edge's count, and in the smoothing 3.2 times a ruled station instead of 10 (4,476 stations). It is not zero, because even
such a row is right far more often than a ruled one. Shade can fool all readers alike, though (picture 873, where the readers do not agree whether there is a cycle strip, a lane or nothing beside the tracks), and
this count would not show it. Refused too: a share of road that goes past the picture's side, where every reader misses the lane cut
there (208); a picture that ends in a lane (31); two ways read as one (49). A record not well formed is refused when the file is gathered (0 of
6,532 now).

**One-way streets.** A lane read against OSM's one way was turned round, which put cars on the oncoming track in a one-way street with
tracks both ways (picture 1050). Now that lane is the tram's where a track lies in it, a second lane along only where OSM counts as
many, and otherwise the reading is refused (55 stations). The judge calls such a street two-way, so these rows count as wrong.

**The smoothing** (`tools/street_lay.py`) had given a lane as read the weight of a ruled one and drawn it over the cycle strip beside it. On the
second reader's rows the weights 1, 3, 10, 30 give 33.4, 34.6, 35.1, 35.1 %: taken 10, the lightest that gives it all. A station over
1 m off its lane counts for less on the second pass, as read or not.

**More readers do not raise the score**: one reader's build 44.9 %, all three 44.3 %. They tell how sure a reading is. Where no two of a
picture's readers have the same lanes (367 of 9,432 rows kept) the build keeps its rules.

### The street ends nobody had read

1,552 of the 3,551 street ends at the junctions #1505 read had no reading of the street. On 24 December 1,424 pictures more were read (62 km; up to 50 m from
the junction, and what else lies unread within 15 m of a tram track), with the same instructions: 716 clear, 637 partly readable, 71 not.
129 ends have no picture (96 of them closed to cars), and driveways were left out. A second reader read a random tenth blind (142), a third the
40 of them with a row in dispute; ten still have one, which the build leaves out.

**The test**: the build with the first reader's records alone at the tenth, against the second reader's (338 rows of 136 pictures).

| | Right | Lane count or way | Width | Place | Parking missing | Parking not there | Cycle lane |
|---|---:|---:|---:|---:|---:|---:|---:|
| without the street ends | 24.0 % (81) | 117 | 79 | 21 | 70 | 28 | 15 |
| **with them** | **42.6 % (144)** | **110** | **49** | **9** | **42** | **17** | **9** |
| the first reader's own record (305 rows) | 68.9 % (210) | 70 | 13 | 5 | 7 | 7 | 3 |

- **The lane count hardly gains**: at 46 of the 110 the reader has one lane for both ways where OSM has the street one-way, and OSM's word stands. Readers
  take a narrow street's way from how the parked cars stand, so they differ on it too: 21 of the 142 pictures.
- **Nothing is gained where nobody read**: with the whole tenth left out of the build it is right at the same 81 rows.
- **A road with no line, read as a lane each way, is one lane where OSM has it one-way** with one lane at most. The readers are told to halve such a
  road; the build had refused it and lost its width and its parking (225 stations, now 78 refused for a lane against the one way).
- **A lane read only at the stop line is not carried along a long street**: the edge keeps the rules' count while fewer than READ_COVER of its
  stations are read.

City-wide: parking as read 50 to 126 km; lanes that overlap by over 1.5 m 66 to 60 station pairs; steps over 2 m 696 to 721, kinks 3,316 to 3,361, paths over a
cycle strip 60 to 68, lane stations wider than 7 m 5 to 16. The tram streets' random test hardly moves (151 to 150 of 343). `city.lanes.json` 15.78 to 15.80 MB.

**With the junctions' readings** (#1505's file of `7f2a2c7f`, 3,351 street ends on OSM's lines), its own check of the build's lanes, arms with the lanes
the reading has:

| | The junction's reading (3,454 arms) | The street's reading | Both against the build |
|---|---:|---:|---:|
| before | 1,583 | 652 of 1,098 | 181 |
| the junctions' hand-over alone | 1,814 | 628 of 1,098 | 178 |
| the street ends alone | 1,738 | 1,524 of 2,211 | 255 |
| **both** | **1,866** | **1,464 of 2,211** | **254** |

The arms with both readings went from 1,089 to 2,176, so more of them can stand against the build. The two readings have the same lanes at 1,358 of the 2,176.
With the hand-over steps over 2 m are 735 and kinks 3,449.

### A street with no reading

The rules divide it, as before, but not to the last figure: the dashed cycle strip (`soft_lane`) changes `cyc` on 839 road edges, so the roads' build
id changes, and the division at 3,762 stations of 861 edges, on 3,296 of them a car lane's place, with or without readings. A
`--box` build runs without the readings' file. The city's build refuses to, as it does without the paint or TSK's layers: a city built without them would
look whole and be another one.

What a station was divided by is in the file: an edge's `read`, a digit a station (2 as read, 1 at half weight, 0 the rules'). F8 on the city's
page draws a pink line across each such station, half as long at half weight, and `window.ride.overlay.counts.asRead` counts them. The
provenance has the readings as a source of their own (`streets-read`).

### What is still wrong

A bus road OSM draws on the tracks, laid over the lanes read there: the largest fault among lane counts and bus lanes. A bus lane OSM
knows and the picture shows no word of (OSM's stays: 25 of the 28 tagged lanes have the word somewhere along them. Of the three without one on either
flight Modřanská's is taken away by the maintainer's word, `truth.json` `roadLanes`; two wait for someone to see their signs). A kerb of the survey within 1 m of the read one, which
wins. A junction's mouth and a kerb without paint. The reading is not used at 421 stations where a lane is wider than the share leaves, 1,227 with no lane on the
share and 766 with another count than their edge's. In 196 pictures of road works, closed lanes or yellow paint the strips are not used.

City-wide: cycle strips 56.9 to 90.8 km, bus lanes 52.7 to 59.5 km, the trams' own space 114.0 to 135.5 km, shoulders 433
to 379 km; car lanes 5,369 to 5,362 km. The page's `city.lanes.json` grows from 15.69 to 15.78 MB (4.69 to 4.71 MB as sent).

### Doing it again

`raw/street-reading/readers.json.gz` (2.7 MB) holds every reader's records, the plan, the list of temporary pictures and the judge's draw;
`raw/street-reading/readings.json.gz` (2.3 MB) is what the build reads, gathered from them. Both belong in the snapshot.

```bash
python -P -E tools/street_reading.py --unpack               # the readers' files, into reports/street-reading
python -P -E tools/street_reading.py --gather A B C         # the build's file
python -P -E tools/street_reading.py --score J [--root R]   # a build's division against the judge
python -P -E tools/street_reading.py --score J --of A       # a reader against the judge
```

## What else was read

Kept in the same file with its place, for the tools that draw it; nothing reads these yet. Counted once a picture, so what lies where
two pictures overlap counts twice; those a reader was sure of:

| Mark | Count | |
|---|---:|---|
| bicycle signs | 5,736 | in a strip or in a lane |
| lane arrows | 3,656 | through 1,730, left 956, through and right 666, right 387, left and through 251, merging 274 (all, sure or not) |
| zebras | 2,704 | width 4.1 m in the median, 85 % between 3.5 and 4.5 m |
| hatched areas | 1,790 | |
| red surface | 1,613 | |
| stop lines | 1,547 | |
| words | 1,257 | BUS 727, POZOR TRAM 345, TAXI 144 (all, sure or not) |
| guide strips for the blind | 714 | **a missing one proves nothing**: some readers did not write them down |
| islands in the road | 485 | |
| bus stop boxes, zigzags | 221, 157 | |
| signs painted on the road | 194 | children, disabled, give way |
| yellow boxes, bicycle crossings, rumble strips | 99 each | |

And 18,665 lines of eleven kinds (dashed, solid, a cycle strip's dashes, wide, bay edges, ...) with their place and colour. The file is 1.8 MB
packed; only build tools read it, nothing of it goes to the browser.

## What the whole tram network would cost

| Reading | Stations | Two readers, tokens | One after another | Six at a time |
|---|---:|---:|---:|---:|
| the build's wide shoulders, one a stretch | 1,002 | 11 M | 10 h | 1.7 h |
| every edge, one each 50 m | 4,457 | 49 M | 45 h | 7.5 h |
| every station (10 m) | 15,779 | 174 M | 158 h | 26 h |

By the second reader's own cost: 271,000 tokens and 880 s for 49 stations, 5,500 tokens and 18 s each, looking twice at
half of them. Second looks and cards come on top. The photo is hardly a cost: the network needs 2,446 tiles of 100 m, about 1.7 GB, of which
2,376 are in the machine's cache; 70 are left to fetch, some 50 MB. This study fetched six.

## How a station is read

The instructions both readers had. A picture NNN.jpg shows the surroundings (60 x 112 m) on the left and the close-up (30 x 28 m) on the right,
the street running up it, the ruler in metres across with 0 at the road's line and right positive. The strips are read at the
station's height, the row of ticks across the close-up's middle; where a car or a shadow hides it, from just above and below.

- **From where to where:** the carriageway that holds offset 0, from its left kerb to its right one, both directions where nothing
  raised or green parts them. Level tracks inside it are part of it. A track on its own bed beside it is one strip `tram`,
  and the reading stops there, as at a raised island.
- **Strips**, left to right without gaps, as [kind, direction, from, to, basis]:
  - `drive` a car lane; `bus` a lane marked BUS, on the tracks too; `rails` a car lane where cars must drive on the rails;
  - `tram` tracks no car lane is on (the track's middle and 1.75 m a side where no paint says otherwise), or a bed beside;
  - `parking` cars along the kerb or bays marked for them, a bus stop's marked bay too; `angled` at an angle or square to it;
  - `cycle` a painted cycle strip (a bicycle in the middle of a car lane is none); `shoulder` over 0.8 m of road nobody
    drives on; `median` an island inside the carriageway.
- **Direction** 1 up the picture, -1 down it, 0 both ways or none.
- **Edges** at the middle of a painted line, at the kerb's face, half way where nothing parts two lanes.
- **Basis**, what the edges go by: `paint`, `cars`, `kerb`, `rails`, `guess`. A guessed edge is held to no width.
- **Quality**: `clear` all of it read; `partly` the strips sure and some edge not; `unreadable` a strip or a lane would have to be guessed.
  An unreadable station is a result, and the kind's next is read in its stead.
- **For a bus lane** the long view, always. (The readers did not have it; the second look did.)

The words on bus bays and the long view were added after the reading: the second reader called a bay `bus` at 20, 31 and 40,
which is three of the seven lane counts the two differ in.
