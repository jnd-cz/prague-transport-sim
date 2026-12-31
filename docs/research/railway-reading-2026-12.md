# Prague's railways read from the orthophoto: platforms, contact wire supports, sleepers, crossings, and how far they can be trusted (#1619)

Records for later, asked by the maintainer on 29 December 2026. **No build reads them yet. An independent blind re-read on 30 December says what is fit to build from: [below](#the-blind-re-read-of-30-december-2026).**
Read from IPR Praha's two flights of 7 and 8 April and 12 and 13 August 2026, by the method of the trolleybus routes ([trolleybus-reading-2026-12.md](trolleybus-reading-2026-12.md), #1543)
and the bus stops ([bus-stop-reading-2026-12.md](bus-stop-reading-2026-12.md), #1603). Tool: `tools/railway_reading.py`. What each reader was told: [railway-reading.md](railway-reading.md).
Where the tracks lie and how high is not read: [railways.md](railways.md) has that from the pinned sources.

**Everything planned is read, nothing is left over.** 122 platforms, 535 pictures of main track, 81 of level crossings and 287 of sidings and yards by one reader, 1,025 in all, and 159 of them by a second one.
The other 14 of the 1,039 pictures show a crossing that the picture beside them has (`same`) and were not given to a reader.
Feet, tracks and the wire are steady between two readers and against OSM; sleepers in yards, dwarf signals and the ways onto a platform are not.

## The set

By the pinned sources inside the city: 625 km of railway track in use, 369 km of it main and branch lines (14 km in tunnels, 21 km on bridges; 312 km under a wire), 77 km of sidings, 103 km of yards, 52 km of spurs and 23 km of crossovers and works' tracks.

| Set | Pictures | What it is |
|---|---:|---|
| platforms | 122 | every platform of local OSM's beside a railway track, 144 ways' parts as one; along its own middle line in rows of 136 m |
| main tracks, tier 1 | 113 | the corridor of the main and branch lines in the open within 200 m of a tram track: 338 rows of 120 by 34 m |
| main tracks, tier 2 | 422 | the rest of it: 1,264 rows |
| level crossings | 95 | on main and branch lines, 60 by 36 m, both flights in one picture; 17 of them are a pavement OSM draws beside a road's crossing and take its record (`same`) |
| sidings and yards | 287 | what no row of the main tracks shows: 859 rows, 183 of them within 200 m of a tram track |

- The rows show 354.2 of the 354.5 km of main and branch track in the open, parallel tracks once.
- **A row shows 120 m at 12 px a metre, not 54 m at 26.** Feet, sleepers and portals can be told at that scale, so the main tracks take 535 pictures and not #1544's 3,790.
- **Why the masts are read at all.** The railway's map service was asked for the whole city in December already (`tools/ti_scan.py`, phase `rail`, 1,870 of 1,870 windows) and has 537 traction poles. With the archive map and OSM a mast is known within 40 m on 30 % of the main track under a wire.

## What was read

| | Main tracks | Sidings and yards |
|---|---:|---:|
| pictures | 535 | 287 |
| rows of 120 m | 1,602 | 859 |
| ... clear, partly, unreadable | 1,335 / 262 / 5 | 528 / 304 / 27 |
| ... from August | 27 | 47 |
| a wire: yes, no, in part, not to be told | 1,133 / 451 / 2 / 16 | 385 / 418 / 8 / 48 |
| places of a track across a row's middle | 4,384 | 3,353 |
| ... on concrete, wood, paved or a slab, not to be told | 3,979 / 306 / 15 / 84 | 1,673 / 1,208 / 150 / 322 |
| ... whose bed is written `low` | 543 | 1,285 |
| ... in use, unused, not to be told | 4,336 / 13 / 35 | 3,085 / 75 / 193 |
| bridges, roofs, tunnels, other things over the row | 115 / 18 / 17 / 6 | 40 / 117 / 0 / 47 |

- **Supports of the wire**: 4,544, each once, 2,385 masts and 2,159 portals; 204 of them are `low`.
- **Platforms**: 118 of 122 read, 87 paved, 15 gravel, 14 asphalt, 2 not to be told; 183 roofs over 82 of them.
- **Level crossings**: 78 of their own and 17 `same`. Of the 78: 39 foot, 37 road; no barrier 46, full 18, half 9, a gate 2, not to be told 3; panels 56, asphalt 8, gravel 7, planks 1, not to be told 6.
- **Signals**: 2,100 of OSM's on the rows, 1,233 of them with a foot, and 276 a reader alone has. **Yellow plates**: 1,531. **Fouling point markers**: 1,140 at 1,222 turnouts.

**Which flight.** April, sharper and with bare trees. August only where April shows works and August the finished state; the record says so (`by`).

**The brief** changed once, after the calibration's first round: sleepers are judged by how even they are and not by their colour (round 1: 81 of 105 alike), a beam with a third foot is two portals, a foot outside the picture is written as such and not guessed,
two masts side by side are one, `by` names the flight, and a pavement beside a road is no crossing of its own. Every record of the set was read with the brief as it stands. The part on sidings and yards came after the main tracks' first 30 pictures, and changed nothing for them.

## How far it can be trusted

### Two readers

Two readers of one model (Opus 5.6, medium effort) on the same picture: agreement, not proof. The calibration, drawn with seed 1619, and a random tenth of the others.

| | Platforms (31) | Main tracks (72) | Yards (38) | Crossings (18) |
|---|---:|---:|---:|---:|
| the quality | 28 of 31 | 201 of 216 rows | 101 of 114 rows | 18 of 18 |
| as many tracks | | 205 of 216 | 101 of 111 | 17 of 18 |
| a track's bed | | 607 of 631 | **347 of 390** | |
| in use or not | | 631 of 631 | 412 of 413 | |
| a wire or none | | 213 of 213 | 105 of 107 | |
| supports' feet both have, of the same kind | | 889, 879 | 317, 307 | |
| feet one alone has (written as sure) | | 40 (11) | 20 (1) | |
| signals both have, of the same kind | | 74, 74 | 106, 106 | |
| signals one alone has (written as sure) | | 33 (4) | 49 (1) | |
| both ends within 2 m | 53 of 54 | | | |
| sides with a track, surface | 29 of 29, 27 of 29 | | | |
| a roof or none, as many roofs | 30 of 30, 28 of 30 | | | |
| road or foot, barrier, deck | | | | 15, 16 of 18, 14 of 15 |

How far apart, median and 90 %, m: a platform's end 0.1 and 0.37, its width 0.1 and 0.4; a track across 0.1 and 0.2 (yards 0.1 and 0.4); a support's foot 0.14 and 0.41 (yards 0.2 and 0.64); a signal's foot 0.17 and 0.42 (yards 0.14 and 0.47); a crossing's width 0.25 and 1.0.
The signals' own second pass over 15 pictures (S and U): 50 both have, all of the same kind, 14 one alone has, none as sure; feet 0.14 and 0.33 m apart.

- **Sleepers are the weak field of the tracks**, most of all in yards, where 1,285 of 3,353 are `low`. Where a reader wrote `low`, take the kind as open.
- **The ways onto a platform were the weak field of the platforms** (as many at 22 of 30), so they are not the readers' any more: OSM is their source, as told below.

### Against what the readers were not shown

| | |
|---|---:|
| a foot within 2 m of OSM's mast | 983 of 1,144 (0.61 m in the middle, 1.63 m at 90 %) |
| a wire where OSM has one, none where it has none | 1,609 of 1,617 rows |
| OSM has a bridge over the row, has none | 109 of 115, 2,283 of 2,314 |
| a platform's length within 5 m of OSM's | 90 of 103 (0.7 m, 6.06 m) |
| OSM's `shelter` yes, no: a roof read | 30 of 35, 0 of 6 |
| a crossing with a barrier or none | 50 of 54 |
| a crossing for the road or on foot | 67 of 76 |

- **OSM's masts that no reader has.** 161 in all. On two rows looked at (1042 c, 1013 c) nothing stands at OSM's places, or a lamp does. On two others (1521 b, 1176 c: 17 masts) stand the **feeder masts of a substation**, in OSM the same `catenary_mast`; the readers saw them, wrote
  them in the row's `note` and left them out, as they carry no wire over a track. Many of the rest lie 2 to 4 m from a foot read, at the row's edge or on another line beside it.
- **A platform's length** differs from OSM's by more than 5 m where its end lies under a bridge or a hall, where a ramp is counted in or not, or where one side goes on as a worn strip nobody can call a platform.

### The ways onto a platform: OSM is the source, the reading the check

The maintainer asked on 29 December 2026 whether OSM's footways help. They do. A platform's `access` is local OSM's: its footways, steps, lifts and subways that touch the platform (`accesses` in the tool), each with what the reader saw at that place (`read`, or null).

- 115 of the 117 platforms read have a way onto them by OSM. A photo shows few of the stairs and lifts, most of which lie under a roof: a reader saw 22 of 176 stairs, 5 of 38 lifts, 47 of 89 ramps and 96 of 104 level ways.
- On the platforms read twice, OSM has 33 of the 43 ways both readers have, and 4 of the 13 one alone has. Ten of those it does not have were looked at on the photo: six are the staff's own (steps or a ramp at a platform's end, a service panel over a track), three are ways OSM has at the same place or a little further on, one cannot be told.
- What the reader alone has is kept apart in `access_read_alone`: mostly such steps for the staff. **It is no list of public ways.**
- Where OSM draws only a path, its kind, level or a ramp, is the reader's.

### Signals: OSM is the source, the photo gives the foot

The maintainer asked for them on 29 December 2026, first as a test and then on every row. Local OSM has 2,120 signals within 9 m of a track in the city, with name, kind and direction, each as a node ON the track. `signals` holds those on the rows read, each with the foot a
reader found (`at`, `k`, `shadow`, `sure`; `at` null where none did), and after them what a reader alone has (no `id`).

- The test: 30 rows of 120 m, four blind readers, two at the rows' 12 px a metre and two at the photo's own 26. They found 26 of OSM's 29 masts, 6 of 6 heads on gantries, 2 of 11 dwarfs; the kind was OSM's 34 times of 34, the side of the track 21 of 23. The full scale gave steadier lists (26 both
  have and 4 one alone, against 41 and 15) but nothing else, so the rows were read as they are.
- Which way a signal faces could not be told at 35 of 41 at the rows' scale. OSM's direction is used; the readers' `faces` is a hint at most.
- What came of it, by OSM's own signals on the rows read:

  | | with a foot | without |
  |---|---:|---:|
  | light signals on masts | 773 | 168 |
  | on gantries | 178 | 15 |
  | dwarfs | 198 | 282 |
  | boards (not asked for, met by chance) | 84 | 402 |

  276 more have no node of OSM's within 6 m, 41 of them written as sure. Eight sure ones were looked at: all are signals.
- OSM's node lies up to 6 m along the track from the foot (9 of 10 within 2 m).
- The main tracks read first (batches CT, T001 to T013) were gone through a second time for the signals alone (G, SG).

### Yellow plates and fouling point markers: found without readers

`tools/railway_marks.py`, asked for by the maintainer on the same day.

- **`plates`**: yellow and orange rectangles between the rails, `plate` about 1.2 by 0.8 m and `small` under 0.5 m2. Most lie in pairs 2.9 to 3.1 m apart, by the signals. **That speaks for balises, but no source says that each is one**; OSM's ETCS tags are no proof either way: 3 of 10 rows it calls
  "no" have plates. In the test two blind readers had the same 69; the detector finds 61, and 4 that are none. What both flights show (`flights` both) was right 47 times of 47: use those, and pairs of one flight with care.
- **`markers`**: the námezník at a turnout, a bar 1.2 m across the gap in white and black. OSM has none. Its place is computed (where the two tracks are 3.9 m apart, `due`) and searched 12 m either way. Two blind readers agreed at 48 of 48 places, less than 0.1 m apart. The limit from which the detector is
  believed was set on those 48, where all 36 over it are right, so that figure is no independent one; on 36 other places an earlier form of the rule gave 30, all of them right by the writer's own look. The rest went to a reader (`by`).
- What came of it: 1,531 plates, each once, 1,052 of them in both flights; 938 markers by the detector and 202 by a reader, none at 55 turnouts, and 27 where something hides the ground (`by` null). A second reader on 48 of the places left open: 47 alike, 35 of them with a marker, 0.0 m apart in the
  middle and 0.14 m at 90 %.
- At three places the marker lies elsewhere in August than in April (the reader of K003 says so): works.

## What could not be read

- **Four platforms** under station halls' roofs (60, 61, 63, 64); one end of 12 more (8, 9, 15, 17, 24, 26, 34, 35, 45, 47, 65, 98) and both of 44 and 53, under a bridge, a hall or crowns, or beyond the picture's edge. 39 is no platform: its row crosses a square and a street.
- **Tracks**: 5 rows of main track (1084 c, 1497 c, 1499 b, 1500 b, 1528 c), all under station halls. 27 rows of sidings: most under the roofs of halls and depots or in their deep shade, three under solar panels, and a few where no track is to be seen though the sources have one (2061 c, 2191 b, 2262 b, 2281 a, 2287).
- **A portal's far foot** where it stands more than 17 m from the row's middle: 981 of 2,159 portals have `half` and one foot. Where another row shows both feet, that record is kept.
- **The wire's height, the masts' height and make, how far an arm reaches**: not asked. Signs and speed boards neither.
- **Six in ten of the dwarf signals**, and which way most signals face: see above.
- **What the maintainer would see on the street and the photo does not show**: a platform's height over the rails, what its edge is made of.

## What a later user must know

1. **A foot is a foot, not where the arm or the beam appears.** The beams lie high and stand aside of their feet by a metre or more on the photo; the readers were told so and the feet agree with OSM's by 0.6 m in the middle.
2. **`low` sleepers, `low` signals and all dwarfs are guesses.** `low` supports turned out better than their readers thought (44 of 49). The rest can be used as the blind re-read's table says.
3. **A pair of records of one portal does not exist**: a support two rows show is kept once (`one_support`), from the row where it stands further from the edge. A portal over three feet is two records that share the middle one.
4. **Do not take a gap between two masts for a missing one.** Readers were told never to write one because it is due; a partly hidden row (`q`, `why`) may lack some.
5. **`tracks` are places at a row's middle**, one cross-section each 115 m. The line between them is OSM's or the archive map's, not this reading's.
6. **Works.** Rows and platforms `by` August had works in April: 74 rows and the platforms 34, 35, 44 and 45. At 34, 35 and 44 a platform was still being built in August.
7. **A crossing whose record is `same`** is a pavement beside the road; the road's record says whether it has a barrier.
8. **A signal's place is its foot, its meaning OSM's.** A signal without a foot is not a signal that is gone: six in ten of OSM's dwarfs have no foot.
9. **`supports` are not all the masts beside a railway.** Feeder masts are left out and stand in the row's `note` only; OSM has them.
10. **The plan holds what OSM has** (`osm`: ends, tags, ids, ways onto the platform) and was made from the pinned extract. A new extract does not change a record.

## The blind re-read of 30 December 2026

**The reading holds, but for four things.** What came of those on 31 December stands in the next section. Not fit to build from: dwarf signals, signals read `low`, sleepers read `low`, and plates only one flight shows. A session that had not seen the first reading had 27 readers (Opus 5.6, medium effort, as the first) read 45 platforms, 75 pictures of main tracks,
30 of yards and 30 crossings again, plates on 45 of these pictures, and 144 turnouts. Seed 1463476039, the first eight digits of the first pack's SHA-256. The package (`tools/railway_blind.py --package`) had no answer, no place and nothing of OSM's in it; the answers were sealed before they were compared (`--compare`).

The bar was [posted](https://github.com/jnd-cz/prague-transport-sim/pull/1621#issuecomment-8217868627) before any answer: fit from 90 %, with a caveat from 80 %, not fit under that, too small to say under 20 cases. The split of the signals by kind was made afterwards.

| | Alike | |
|---|---:|---|
| **Platforms**: both ends within 2 m | 81 of 82 | fit |
| sides with a track; a roof or none; as many roofs; surface | 45, 45, 42 and 41 of 45 | fit |
| as many ways onto it | 29 of 45 | not fit; OSM is the source |
| **Main tracks**: as many tracks; in use; a wire; things over them | 215 of 225; 563 of 563; 224 of 224; 225 of 225 | fit |
| sleepers read `high` or `medium` | 463 of 475 | fit; wood read `medium` 27 of 31, a caveat |
| sleepers read `low` | 55 of 80 | **not fit** |
| **Yards**: as many tracks; things over them | 78 of 88; 77 of 88 | a caveat |
| in use; a wire | 323 of 323; 81 of 83 | fit |
| sleepers read `high` or `medium` | 179 of 196 | fit; wood read `medium` 44 of 52, a caveat |
| sleepers read `low` | 53 of 95 | **not fit** |
| **Crossings**: road or foot; barrier; deck | 29 of 30; 28 of 29; 28 of 29 | fit |
| how many tracks it crosses | 26 of 30 | a caveat: at stations it depends on where the crossing is taken to end |
| **Supports, main tracks**: the blind reader has the first one's foot; the reverse | 658 of 665; 658 of 677 | fit, `low` too (35 of 37) |
| **Supports, yards**: the same | 212 of 219; 212 of 232 | fit; `low` 9 of 12, too small to say |
| **Signals on masts and gantries** read `high` or `medium` | 202 of 205 | fit |
| the reverse | 201 of 207 | fit |
| the same read `low` | 23 of 35 | **not fit** |
| **Dwarf signals** | 11 of 34 | **not fit** |
| **Plates** both flights show | 35 of 35 | fit |
| plates one flight shows | 15 of 19 | too small to say; four of them are trains' roofs: not to be used |
| plates the blind reader has as `high` or `medium`, found | 50 of 60 | a caveat: the detector misses some |
| **Fouling point markers** by the detector | 93 of 96 | fit |
| by a reader | 33 of 35 | fit |
| none by a reader | 7 of 7 | too small to say |

How far apart, median and 90 %, m: a platform's end 0.0 and 0.2; a support's foot 0.14 and 0.42 (yards 0.22 and 0.95); a signal's foot 0.14 and 0.41 (yards 0.22 and 0.58).

**What the photo says of the differences.** Looked at by the first reading's own session, so no independent word:

- The detector's three markers the blind reader lacks are none: a heap, a yellow box, and a blurred spot beside a turnout whose marker stands 16 m further on.
- The four plates of one flight that nobody else has lie on trains' roofs in yards. Of the ten the detector missed nine were looked at, and all are plates: four in deep shade, four narrow and nearly white, one in plain sight.
- **The dwarfs looked at are there.** Eight of those the blind reader lacks, all on picture 1095, show a small pale box with a short dark shadow, and OSM has a signal at 12 of the 13 read `medium`. The blind reader left them out, as the instructions ask for sure ones only. So a dwarf's foot at a dwarf of OSM's is likelier right than 11 of 34 says, but that is not shown by an independent reader.
- At 3095 the first reading has a foot crossing with a gate, the blind one none: a pale strip leads across both tracks in the woods, with no path seen to it.

Two readers of one model agree more easily than two people would. The masts' check against OSM stands beside it.

What came of it, for a tool that reads the records: of 7,737 places of a track 1,828 have a bed read `low`; 412 of 1,509 signals' feet are a dwarf's or `low`; 479 of 1,531 plates are of one flight; 64 supports in yards are `low`.

The answers, the seal, the key and the comparison: `store/handoff/railway-reading-blind-laptop-2026-12-30a.json.gz`, 57,718 bytes, SHA-256 `fe333fe4737374e28290fb64e7583cbac4e9d31059b5c26d1a9ce0d35ba2ff7d`. Readers' tokens: 3.07 million.

## Second and third readers for what was not fit, 31 December 2026

97 more readers (Opus 5.6, medium effort, 12.6 million tokens) had the blind re-read's instructions and nothing of what was read before: a second reader for the 358 pictures of main tracks and yards with a weak record that only one had seen, a third for 132 pictures two had read, and one
for yellow plates on 414 pictures. With those of 30 December every plate kept was asked for. Records only: nothing in `raw/railway-reading/` changed. The rule and the bar were [posted](https://github.com/jnd-cz/prague-transport-sim/pull/1621#issuecomment-8244285311) before any answer.

| Not fit before | Records | Now | How sure |
|---|---:|---|---|
| sleepers read `low` | 1,828 | 1,049 where a second reader says the same: **with a caveat**. 365 where the two differ and 414 nobody could name stay open | a third reader has what two agree on at 218 of 261 (84 %) |
| dwarf signals | 240 | 183 with a signal of OSM's within 4 m: **usable** | by chance 4 or 5 in 100 have one |
| other signals read `low` | 172 | 81 with a signal of OSM's within 4 m: **usable** | by chance 3 to 5 in 100 |
| plates one flight shows | 479 | 240 a reader sees too: **usable**; the other 239 are not | detector and reader; no third |

- **For signals OSM is the better second witness than a second reader.** By the rule as posted a dwarf two readers have is confirmed by the third at 25 of 28 (89 %, a caveat), another signal read `low` at 32 of 45 (71 %, not fit). But readers overlook dwarfs: where the second had none, OSM, which no reader saw, has a
  signal at 136 of 181 (75 %), nearly as often as where the second had one (106 of 131). The same places moved 8 to 20 m aside have one at 4 %. This rule was found after the answers were in; it does not rest on them.
- **57 dwarfs and 91 signals read `low` have no signal of OSM's by them** and stay not fit, seen twice or not.
- **Plates**: a reader sees 1,022 of the 1,052 both flights show and 240 of the 479 one shows (April 203 of 304, August 37 of 175). 24 disputed ones were looked at in both flights: of 18 the reader has not, 16 are wagon loads, engines' roofs, a glinting rail, a digger, a mark on a
  crossing, a cabinet or nothing; two (1503 a, 1075 c) are small orange things between the rails that stay open. All 6 a reader alone has are plates. So the 30 of both flights no reader sees are better left out too.
- **The detector misses few**: a reader alone has 46 plates, `high` or `medium`, half of them the other one of a pair; none on 53 pictures drawn from the 416 where the detector has nothing and nobody had looked. The 50 of 60 above was too dark a picture.
- 46 of OSM's 867 signals without a foot get one from these readers (chance 1 or 2 in 100). They are in the pack, not in `signals`.

`tools/railway_blind.py --confirm` says all this again from the folders. With `--settled` it writes the word on each record to `raw/railway-reading/settled.json.gz`; registered on the maintainer's yes of 31 December with #1650 and pinned in snapshot `2026-12-31a`, with all the answers (`second-readers.json.gz`). All answers, seals, runs and the outcome per record (`weak`, `plates`): `store/handoff/railway-reading-second-laptop-2026-12-31a.json.gz`, 284,470 bytes, SHA-256 `b5218f9b001cfd0f5b4827e54c1eacbc6a68b49bc055611a2b7c9004b9f8e251`.

## How another blind re-read is drawn

`tools/railway_blind.py --package DIR --seed N` makes a folder to hand to a session that has not seen the reading, as on 30 December. By hand, on a machine with the tiles or the right to fetch them:

```
python -P -E tools/railway_reading.py --unpack railway-reading-laptop-2026-12-29a.json.gz --blind   # the plan and the draws, no reading
python -P -E tools/railway_reading.py --sample SEED             # a seed of its own, chosen before it looks at anything
python -P -E tools/railway_reading.py --tiles --fetch --only …  # the numbers it printed
python -P -E tools/railway_reading.py --pictures --only …
```

The sample is 15 platforms, 25 pictures of main tracks, 10 of yards and 10 crossings that neither the calibration nor the second reader had. Its readers get [railway-reading.md](railway-reading.md) and nothing else. Read them, save the reading with its hash, and only then
unpack without `--blind` and compare (`--agree`). The blind unpack still holds the plan's `osm`, which says where OSM has a platform's ends and ways: the session that draws the sample should not open it, and its readers never see it.
It also writes `marks.json`, with the plates and the markers and what a reader said of the unsure ones: whoever re-reads those too leaves it closed until then.

## The files

`store/handoff/railway-reading-laptop-2026-12-29a.json.gz`, 1,018,246 bytes, SHA-256 `573adf475eae2591762e4eb22e2685ae34719d8c266f7d2b32592f5f3df163c5`: all readers' files (the calibration and the signals' and markers' test under `calibration/`), the plan, the draws, the batches, the journal, what the
detectors (`marks.json`) and the marker readers found, and the readings by place. `--same FILE` unpacks it into an empty folder and gets the same readings back; it did so here and again on the copy fetched back from the store. `--unpack`, then `--gather`, make on another machine:

- `raw/railway-reading/readings.json.gz`, city frame, m: `platforms` 122, `rows` 2,461, `supports` 4,544, `over` 360, `crossings` 95, `signals` 2,376, `plates` 1,531, `markers` 1,222, `flights` 22. Each record has its `picture`, `reader` and `model`.
- Registered as `railways-read` in `tools/sources.py` and pinned in snapshot `2026-12-30a` with `readers.json.gz`, the hand-over pack byte for byte, on the maintainer's word of 30 December 2026 (#1641, on main with #1648). What no build should take from it stands in the blind re-read's table; `unfit()` there names it record by record.

Orthophoto: IPR Praha, CC BY 4.0. 5,664 tiles asked for, 4.11 GB, one request at a time under the cache's lock, on 29 December from 16:07 to 22:21; no refusal. They stay in the machine's cache.

| | #1544's estimate | Used |
|---|---|---|
| pictures of main track | 3,790 of 54 m | 535 of three rows of 120 m |
| readers' tokens | 75 million, 54 of them for the main tracks | 18.8 million in 151 runs, and 0.75 million in 6 runs for the test of signals and markers |

Where the tokens went, in millions: main tracks 7.8, sidings and yards 4.5, the signals' own pass over the first rows 2.1, the calibration 1.95, platforms 1.2, crossings 0.65, unsure markers 0.5. A run's tokens are counted as the harness reports them: its last context and answer.
