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
- **A bus lane by one picture.** The word stands every 50 to 150 m. The first reader wrote a car lane or tracks at 4,
  11, 13, 35 and 36. At 11 and 35 the word stands outside the picture's 112 m of street; at the others it was there, worn, far up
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

| Rule | Rows right in every respect | Cycle lane wrong | Verdict |
|---|---:|---:|---|
| as built on 23 December | 2,238 (26.5 %) | 1,343 | |
| `soft_lane` a dashed strip of its own | 2,551 (30.2 %) | 591 | taken: 330 rows became right, 17 wrong; 56.9 to 85.3 km of cycle strip city-wide, car lanes unchanged (5,369 km) |
| and the city's cycle map where OSM has no lane | 2,548 (30.1 %) | 609 | **not taken**: 29 rows gained the strip, 47 got a wrong one |

The map (`DOP_CUR_DOP_CYKLOTRASY_L`) does lie at most strips the build lacks, but OSM knows nearly all of those too: of the
strips read and not built, some 650 rows have OSM's tag and the build finds no room or another place for them, 57 rows have the
map alone. What is missing there is the place across the street, which neither of the two gives and the picture does.

## The build on the readings

`tools/carriageway.py` `Read` divides a street as it was read. Built from the first readers' records alone and judged by the
second readers', who saw neither the build nor the first record (2,116 rows; 20,000 stations are divided as read):

| Pictures read twice | Rows | Rules, right in every respect | As read |
|---|---:|---:|---:|
| a sample at random | 128 | 48 % | **67 %** |
| hard to read and not as built | 1,208 | 14 % | **35 %** |
| clear and not as built | 652 | 13 % | **44 %** |

The second reader is no truth either: two readers have every strip of a row the same at 61 % of the sample's rows, the lanes at
93 %. Lane counts that differ fall from 837 to 495 rows, bus lanes from 250 to 149, lanes on the rails from 149 to 74, cycle lanes
from 206 to 73. Where two readers differ in the lanes the build keeps the rules' division until a third has read the place.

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
